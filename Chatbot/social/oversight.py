"""What the owner of the website has decided also counts in the chat: locks, limits and the history of all changes.

The website keeps them in its own database next to ours (tables operator_*, see Webseite/operator_api.py). This file reads the
locks and limits and adds lines to the history, nothing else. Without that database or without these tables nothing is
forbidden and nothing is written down. The chat always comes first: a fault here is written to the program log and never
reaches the rules, and nobody waits longer than a moment for a busy database.

Nobody knows which web account belongs to a name in the chat. So a limit of one account counts for the whole chat, but only
for what is stored for good. Pauses, bans and removed messages always work.
"""
from __future__ import annotations

import functools
import json
import logging
import sqlite3
import time
from collections import deque
from pathlib import Path

from . import schema
from .store import shown_name

log = logging.getLogger("chatbot")

BUSY = .1        # seconds the chat waits for the other database; the system may stretch that to about half a second
REFRESH = 2      # how old the last known state may be when that database suddenly does not answer
REST = 2         # after a fault nobody tries the same again for so long
WAITING = 200    # lines of the history that are kept until they can be written

LIMITS = "SELECT bis FROM operator_grenzen WHERE art IN ('timeout','eingefroren','zustimmung') AND (bis IS NULL OR bis>?)"
LOCKS = "SELECT was,ziel FROM operator_schloesser WHERE was IN ('befehl','seite')"
INSERT = """INSERT INTO operator_verlauf(zeit,person,name,art,vorgang,text,ziel,felder,daten)
    VALUES (:zeit,:person,:name,:art,:vorgang,:text,:ziel,:felder,:daten)"""

# What somebody wants in the chat -> (page of the website it belongs to, sentence for a lock, sentence while an account is limited).
# Links, automatic messages and the rules of the protection cannot be changed from the chat at all.
_COMMANDS = ("social-befehle", "Befehle kann gerade nur der Besitzer der Webseite ändern.", "Befehle ändern geht gerade nur auf der Webseite.")
_REGULARS = ("social-schutz", "Stammgäste kann gerade nur der Besitzer der Webseite ändern.", "Stammgäste ändern geht gerade nur auf der Webseite.")
_GIVEAWAYS = ("social-gewinnspiel", "Um Gewinnspiele kümmert sich gerade nur der Besitzer der Webseite.", "Gewinnspiele gehen gerade nur auf der Webseite.")
CHANGES = {
    "befehl_neu": _COMMANDS, "befehl_weg": _COMMANDS, "stammgast": _REGULARS, "stammgast_weg": _REGULARS,
    **{f"gewinnspiel_{step}": _GIVEAWAYS for step in ("start", "ende", "neu", "abbruch")},
    "sagen": ("social-chat", "Uns etwas schreiben lassen kann gerade nur der Besitzer der Webseite.", ""),  # Nothing is stored, so only the lock counts.
}

# The same names as in the forms of the website.
FIELDS = {"reply": "Antwort", "aliases": "Andere Namen", "cooldown": "Wartezeit", "persona": "Wer antwortet", "level": "Wer darf", "platforms": "Wo", "enabled": "Eingeschaltet"}
ORDERS = {  # kind of the action -> what happened, what somebody wanted
    "pause": ("hat {n} {dauer} Pause gegeben", "wollte {n} {dauer} Pause geben"), "unpause": ("hat die Pause von {n} beendet", "wollte die Pause von {n} beenden"),
    "ban": ("hat {n} aus dem Chat geworfen", "wollte {n} aus dem Chat werfen"), "unban": ("hat {n} wieder hereingelassen", "wollte {n} wieder hereinlassen"),
}


def shown(field, value):
    """A stored value of a command the way it stands on the website."""
    if value is None or value == "" or value == [] and field != "platforms":
        return "leer"
    if isinstance(value, bool):
        return "an" if value else "aus"
    if field == "platforms":
        return " und ".join(schema.PLATFORMS.get(item, item) for item in value) or "überall"
    if field == "cooldown":
        return schema.duration_text(value)
    if isinstance(value, list):
        return ", ".join(map(str, value))[:500]
    return {"level": schema.LEVEL_LABELS, "persona": schema.PERSONAS}.get(field, {}).get(value, str(value)[:500])


def row(name, before="", after="", **more):
    return {"name": name, "vorher": before, "nachher": after, **more}


def compared(field, before, after):
    result = row(FIELDS.get(field, field), shown(field, before), shown(field, after))
    if field == "aliases":
        old, new = before or [], after or []
        result.update(dazu=[item for item in new if item not in old], weg=[item for item in old if item not in new])
    return result


def quietly(work):
    """The history is an extra. A fault in it must never spoil what somebody does in the chat."""
    @functools.wraps(work)
    def wrapped(self, *values):
        try:
            return work(self, *values)
        except Exception as exc:
            self._report(exc)
            return None
    return wrapped


class Oversight:
    def __init__(self, path=None, *, clock=time.time):
        """path: the database of the website. None: nothing is limited, nothing is written down (tests, test chat)."""
        self.path, self.clock = path and Path(path).absolute(), clock
        self.db, self.limits, self.locks = None, [], set()
        self.looked = self.reported = float("-inf")
        self.blind = self.rest = float("-inf")  # Until then nothing is read / nothing is written.
        self.waiting, self.orders = deque(maxlen=WAITING), deque(maxlen=50)

    # --- the database of the website ---------------------------------------------------------------
    def _open(self):
        """The connection, or None if there is no such database. It is never created from here."""
        if self.db is None and self.path and self.path.is_file():
            self.db = sqlite3.connect(self.path.as_uri() + "?mode=rw", uri=True, timeout=BUSY)
        return self.db

    def _report(self, exc):
        """Never the text of a fault: it could contain chat."""
        if time.monotonic() - self.reported >= 60:
            self.reported = time.monotonic()
            log.warning("Die Einstellungen des Besitzers sind gerade nicht erreichbar (%s). Der Chat läuft weiter.", type(exc).__name__)

    def _trouble(self, exc, *, writing=False):
        """-> True if only the tables are missing. Everything else is a fault and gets a moment of rest.

        While somebody else writes, reading still works. So a line of the history that has to wait must not hide a new lock."""
        if isinstance(exc, sqlite3.OperationalError) and "no such table" in str(exc):
            return True
        self._report(exc)
        self.rest = time.monotonic() + REST
        if not writing:
            self.blind = self.rest
        self._disconnect()
        return False

    def _disconnect(self):
        db, self.db = self.db, None
        if db:
            try:
                db.close()
            except sqlite3.Error:
                pass

    def _look(self, age=0):
        """Read locks and limits again, unless they are younger than `age` seconds. After a fault the last known ones still count."""
        now = time.monotonic()
        if not self.path or now < self.blind or now - self.looked < age:
            return
        limits, locks = [], set()
        try:
            if db := self._open():
                limits = [found[0] for found in db.execute(LIMITS, (self.clock(),))]
                locks = {tuple(found) for found in db.execute(LOCKS)}
        except (sqlite3.Error, OSError) as exc:
            if not self._trouble(exc):
                return
        self.limits, self.locks, self.looked = limits, locks, now

    @quietly
    def tick(self):
        """Once per second: stay up to date in case the database does not answer later, and write down what had to wait."""
        self._look(REFRESH)
        self._deliver()

    @quietly
    def close(self):
        self.rest = 0
        self._deliver()
        self._disconnect()

    # --- what must not be changed right now -----------------------------------------------------------
    @quietly
    def refusal(self, intent, identity="", name=""):
        """A sentence for the chat if this must not be changed right now, else nothing. Always asks again: what the owner has just locked is locked."""
        if intent not in CHANGES:
            return ""
        page, locked, limited = CHANGES[intent]
        self._look()
        if identity and ("befehl", identity) in self.locks:
            return f"Den Befehl {name} kann gerade nur der Besitzer der Webseite ändern."
        if ("seite", page) in self.locks:
            return locked
        now = self.clock()
        return limited if any(until is None or until > now for until in self.limits) else ""

    # --- history ------------------------------------------------------------------------------------------
    def _deliver(self):
        """In the order in which it happened."""
        while self.waiting and time.monotonic() >= self.rest:
            work = self.waiting.popleft()
            try:
                db = self._open()
                if db is None:
                    self.waiting.clear()
                    return
                with db:
                    work(db)
            except (sqlite3.Error, OSError) as exc:
                if self._trouble(exc, writing=True):
                    self.waiting.clear()  # A website without this area has no history either.
                else:
                    self.waiting.appendleft(work)

    def _write(self, message, kind, step, text, rows=(), changes=(), target=""):
        entry = {"zeit": self.clock(), "person": f"chat:{message.platform}:{message.user_id}",
                 "name": f"{shown_name(message.name, message.user_id)[:60]} (im Chat auf {schema.PLATFORMS[message.platform]})", "art": kind, "vorgang": step, "text": text[:300], "ziel": target,
                 "felder": json.dumps(list(rows), ensure_ascii=False), "daten": json.dumps(list(changes), ensure_ascii=False)}
        if self.path:
            self.waiting.append(lambda db: entry.update(id=db.execute(INSERT, entry).lastrowid))
            self._deliver()
        return entry

    @quietly
    def command_changed(self, message, identity, before, after, sign):
        """before and after: (what is stored, counters) or None, see SocialStore.command_row()."""
        old, new = before and before[0], after and after[0]
        if old == new:
            return
        name, fields = sign + (new or old)["name"], [key for key in {**(old or {}), **(new or {})} if key != "name"]
        if old and new:
            fields = [key for key in fields if old.get(key) != new.get(key)]
            step, text = "geaendert", f"hat die Antwort von {name} geändert" if fields == ["reply"] else f"hat {name} geändert"
        else:
            fields = [key for key in fields if (new or old)[key] not in ([], "")]
            step, text = ("neu", f"hat den Befehl {name} angelegt") if new else ("geloescht", f"hat den Befehl {name} gelöscht")
        self._write(message, "befehl", step, text, [compared(key, (old or {}).get(key), (new or {}).get(key)) for key in fields],
                    [{"wo": "commands", "id": identity, "vorher": old, "nachher": new, "zeile": (before or after)[1]}], f"befehl:{identity}")

    @quietly
    def regular_changed(self, message, person, before, after):
        if before != after:
            text = f"hat {person['name']} zum Stammgast gemacht" if after else f"hat {person['name']} von den Stammgästen entfernt"
            self._write(message, "stammgast", "geaendert", text,
                        changes=[{"wo": "regulars", "id": f"{person['platform']}:{person['user_id']}", "name": person["name"], "vorher": before, "nachher": after}])

    @quietly
    def giveaway_changed(self, message, intent, giveaway):
        winners = [winner["name"] for winner in giveaway["winner_list"]]
        text, *rows = {
            "gewinnspiel_start": lambda: (f"hat ein Gewinnspiel gestartet: {giveaway['prize']}", row("Gewinn", after=giveaway["prize"]), row("Dauer", after=schema.duration_text(giveaway["minutes"] * 60))),
            "gewinnspiel_ende": lambda: ("hat den Gewinner gezogen", row("Gewinn", after=giveaway["prize"]), row("Gewonnen", after=", ".join(winners) or "niemand")),
            "gewinnspiel_neu": lambda: ("hat noch einen Gewinner gezogen", row("Gewinn", after=giveaway["prize"]), row("Gewonnen", ", ".join(winners[:-1]), ", ".join(winners))),
            "gewinnspiel_abbruch": lambda: ("hat das Gewinnspiel abgebrochen", row("Gewinn", giveaway["prize"]))}[intent]()
        self._write(message, "chat", "getan", text, rows)

    @quietly
    def ordered(self, message, action):
        """A pause or a ban somebody ordered in the chat."""
        texts = [text.format(n=f"{action.user_name} auf {schema.PLATFORMS[action.platform]}", dauer=schema.duration_text(action.seconds)) for text in ORDERS[action.kind]]
        self.orders.append((action, self._write(message, "chat", "getan", texts[0], [row("Grund", after=action.reason)] if action.reason else []), texts[1]))

    @quietly
    def failed(self, action):
        """The platform refused it: then the history must not say that it happened."""
        for known, entry, wish in self.orders:
            if known is action:
                text = f"{wish}. Das hat nicht geklappt"[:300]
                self.waiting.append(lambda db: db.execute("UPDATE operator_verlauf SET text=? WHERE id=?", (text, entry.get("id"))))
                self._deliver()
                return
