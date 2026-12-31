"""Operator area: the owner of the website sees, helps, slows down and takes back. Nobody else gets in here.

All times are seconds since 1970 by the clock of the server; every answer carries "zeit", so a countdown never
depends on the clock of the phone. Every answer to an action is {ok, text, ...}, every error {error: "Satz"}.

EVERY SIGNED-IN ACCOUNT
POST /api/blick {seite, titel, geraet:"handy"|"pc", sichtbar, schreibt, ungespeichert, klicks:[{text, ziel, zeit}]}
    `zeit` of a click is Date.now() of the browser. At most 20 clicks per report, only ids and labels, never a value.
    -> {status:{art:"frei"|"timeout"|"zu"|"eingefroren", bis, grund, zustimmung}, zuschauer, takt, zeit,
        post:[{id, art:"nachricht"|"holen"|"zeigen", text, von:"jarvis"|"ultron"|"besitzer", name, seite, ziel, zeit}],
        schloesser:[SCHLOSS], anfragen:[{id, text, status:"offen"|"ja"|"nein"|"geht_nicht"|"unklar", antwort, zeit}],
        rechte_zeit:[{name, bis}], rechte_stand, besitzer: name of the owner}
    takt is the time until the next report in seconds: 1.5 while somebody watches, 3 while the website of the owner is open in front of him (he could
    start to watch any moment), else 15. Only `zuschauer` says that somebody watches, never the takt.
    rechte_stand changes when the rights change: then read /api/auth again. All texts may contain what people typed: escape them.
    For the owner nothing is recorded; there `besitzer` is true, and {offen} is the number of open requests.
POST /api/blick/gelesen {id}

OWNER ONLY (everybody else: 403)
GET  /api/operator -> {zeit, personen:[PERSON], anfragen:[ANFRAGE] (open ones), schloesser:[SCHLOSS],
        schalter:{notaus:{an, seit}, nur_ich:{an, seit}}, speicherpunkte:[{id, name, art:"hand"|"taeglich"|"vorher", zeit,
        anzahl:{befehle, links, automatisch}}], chat:{id:"chat", name:"Im Chat", letzte_aenderung:EINTRAG|null}}
        `chat` stands for everybody who changes something by writing in the live chat. They have no account, so of all the powers only
        `rueckgaengig` takes "chat" as a person, and so does the history: verlauf?person=chat.
GET  /api/operator/live?person=ID&nach=N -> {person:PERSON, klicks:[KLICK] (oldest first), nach, zeit}
        This call is what makes the eye appear on the person's screen. Without `nach`: the last 30.
GET  /api/operator/verlauf?person=&vor=&art=&anzahl= -> {eintraege:[EINTRAG] (newest first), mehr, zeit}
GET  /api/operator/ansicht?person=ID -> {auth, state, social} (state or social is null when the person may not see it)
POST /api/operator/anfragen/{id} {ja, trotzdem?} -> {ok, text}, or 409 {error, konflikt:true} when something changed since
POST /api/operator/aktion {art, person?, ...}
    timeout {sekunden, grund?} · timeout_ende · einfrieren {grund?} · auftauen · abmelden · sperren · entsperren
    nachricht {text, von:"jarvis"|"ultron"|"besitzer"} · holen {seite, text?, von?} · zeigen {seite, ziel, text?, von?}
    zustimmung_an · zustimmung_aus · zuschauen · zuschauen_ende
    alle_ablehnen -> {anzahl, abgelehnt:[ids], laeuft}   No to every open request of this person. `laeuft`: how many are being answered at this very moment
        (another window said yes); these are left alone.
    rechte_zeit {rechte:[ids], sekunden, name?} · rechte_zeit_ende {id?}
    schloss {was:"befehl"|"link"|"automatisch"|"schutz"|"seite", ziel, grund?} · schloss_weg {id}
    notaus · notaus_ende · nur_ich · nur_ich_ende · speichern {name?} · laden {id, vorschau?}
    rueckgaengig {ids:[...]} or {person, seit} or {person, anzahl}, each with {vorschau?, trotzdem?}
        409 {error, konflikte:[{id, text, grund, trotzdem:bool}]}: nothing was changed; trotzdem:true does it anyway.
        With {person, ...} those that cannot be taken back at all are left out instead of stopping the rest, also in the preview: uebrig:[the same].
        person:"chat" means everything that was changed in the live chat, whoever wrote it.
        zeilen:[ids] are the new lines in the history that changed something, [] if all of it was like before already. {ids:zeilen} takes all of it back again.
        For Discord there may be up to four for each bot: channels, sources and level_roles are orders of their own, so that a channel that is gone does not
        keep the rest from going back.
    `vorschau:true` only answers {ok, text, anzahl, eintraege, konflikte, uebrig?} and changes nothing. More than 200 entries: `eintraege` is only a part
        of them, then send {person, seit} again instead of the ids. Only `rueckgaengig` and `laden` have a preview. Everything else answers 400 and does nothing.
    Pressing twice does the same as pressing once.

PERSON  {id, name, username, aktiv, online, zuletzt, seite, titel, seit, geraet, sichtbar, schreibt, ungespeichert, geraete,
         status, zugeschaut, klicks:[KLICK] (last 5, newest first), letzte_aenderung:EINTRAG|null, offen, wartend,
         rechte_zeit:[{id, name, rechte, bis}], post:[{id, art, text, zeit, gelesen}] (last 5)}
KLICK   {id, zeit, art:"klick"|"seite", text, ziel, seite}
SCHLOSS {id, was, ziel, name, text, grund, zeit}          only those the person may see; a lock on something else has no name and no reason
ANFRAGE {id, zeit, person:{id, name}, text, felder, status, antwort}
EINTRAG {id, zeit, person:{id, name}, betrifft:{id, name}|null, art:"befehl"|"link"|"automatisch"|"schutz"|"einstellung"|"ansage"|
         "stammgast"|"discord"|"chat"|"konto"|"zugang"|"operator"|"stand", vorgang:"neu"|"geaendert"|"geloescht"|"getan", text,
         felder:[{name, vorher, nachher, dazu?, weg?}], schloss:{was, ziel}|null, zugestimmt, status:"fertig"|"wartet"|"nicht_uebernommen",
         rueckgaengig:{moeglich, grund, zeit, hinweis}} zeit: when it was taken back, else null
    hinweis: "" or a sentence: it should have been taken back, but the bot refused that, or a part of it. Then it is possible once more, and only what is
    still missing is sent.
    `text` continues the name: "hat die Antwort von !discord geändert", for a request "möchte die Antwort von !discord ändern".

REFUSED REQUESTS (accounts that are not the owner)
    423 {error, sperre:{art, bis, grund}}   timeout, website closed or frozen
    423 {error, schloss:SCHLOSS}            the owner locked this thing
    423 {error, notaus:true}                emergency stop
    202 {wartet:true, anfrage:id, text}     stored, waits for the owner ("Erst fragen"). Secrets are never stored: 423 {error, geheim:true}
    429 {error}                             more than 300 changes in a minute
    A request with the header X-Ansicht (the owner looks at the site as somebody else) can never change anything: 423.
"""
from __future__ import annotations

import asyncio
import contextlib
import contextvars
import hashlib
import json
import re
import secrets
import sqlite3
import time
from collections import ChainMap, deque
from itertools import islice
from typing import NamedTuple

from aiohttp import web
from multidict import CIMultiDict
from yarl import URL

import offline_state
import social_api
from botapp.config import merge
from botapp.control_bus import ControlBus, wire
from botapp.dashboard_auth import AuthorizationError, catalog, has, needed, validate_permissions
from botapp.settings_schema import CHANNEL_LABELS, SCHEMA
from social import schema
from social.store import SocialStore, readable

NEVER_HERE = "Das geht hier nicht."
MINUTE, DAY = 60, 86400
LONGEST = 30 * DAY
WATCH_SECONDS, ONLINE_SECONDS = 12, 45      # how long one look counts; when somebody counts as gone
CALM, NEAR, CLOSE = 15, 3, 1.5              # seconds between two reports: normally, while the owner is here, while watched
OWNER_HERE = 60                             # so long after his last request the owner counts as here. A page in the background asks for nothing.
REPORTS_PER_MINUTE, CHANGES_PER_MINUTE = 240, 300    # for each account; more is a mistake or a flood
CLICKS_KEEP, CLICK_ROWS, HISTORY_KEEP = 7 * DAY, 300, 90 * DAY
SAVES_KEEP, OPEN_REQUESTS, HISTORY_ROWS = 20, 40, 50_000
ROWS_SHOWN, LIST_SHOWN, TEXT_SHOWN = 200, 500, 1000     # of one change. What is left out is always said, see cut().
SAME_AGAIN = 10                             # seconds in which the same message counts as the same press of a button
SETTLE_SECONDS = 8                          # how long a timeout waits for a change that has already begun
CHAT, CHAT_NAME = "chat", "Im Chat"         # everybody who changes something in the live chat. In the history they are "chat:twitch:name", see Chatbot/social/oversight.py.

READING = {"GET", "HEAD"}
# These answer during a timeout, too. Signing in and setting up need no account yet.
ALWAYS = {"/api/auth", "/api/login", "/api/setup", "/api/logout", "/api/blick", "/api/blick/gelesen",
          "/api/stimme", "/api/stimme/{name}"}
# These change nothing that others share. Every address that is not listed counts as a change, also one that is added later.
TRYING = {"/api/social/probe", "/api/social/probe/wait", "/api/social/probe/reset"}
FROZEN_OK = ALWAYS | TRYING | {"/api/preferences", "/api/password"}
HARMLESS = FROZEN_OK | {"/api/card-preview", "/api/helper/fragen", "/api/helper/verbessern"}
WITH_SECRETS = {"/api/social/apps/{platform}", "/api/social/connect"}
SECRET_NAME = re.compile(r"(?i)passw|secret|geheim|token|api.?key")

TABLES = (
    "CREATE TABLE IF NOT EXISTS operator_stand (name TEXT PRIMARY KEY, wert TEXT NOT NULL, zeit REAL NOT NULL)",
    "CREATE TABLE IF NOT EXISTS operator_grenzen (person TEXT NOT NULL, art TEXT NOT NULL, bis REAL, grund TEXT NOT NULL DEFAULT '', seit REAL NOT NULL, PRIMARY KEY (person, art))",
    "CREATE TABLE IF NOT EXISTS operator_zeitrechte (person TEXT NOT NULL, recht TEXT NOT NULL, bis REAL NOT NULL, gruppe TEXT NOT NULL, name TEXT NOT NULL, seit REAL NOT NULL)",
    """CREATE TABLE IF NOT EXISTS operator_praesenz (sitzung TEXT PRIMARY KEY, person TEXT NOT NULL, seite TEXT NOT NULL, titel TEXT NOT NULL, geraet TEXT NOT NULL,
        sichtbar INTEGER NOT NULL, schreibt TEXT NOT NULL, ungespeichert INTEGER NOT NULL, seit REAL NOT NULL, zuletzt REAL NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS operator_klicks (id INTEGER PRIMARY KEY AUTOINCREMENT, person TEXT NOT NULL, zeit REAL NOT NULL, art TEXT NOT NULL,
        text TEXT NOT NULL, ziel TEXT NOT NULL, seite TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS operator_post (id TEXT PRIMARY KEY, person TEXT NOT NULL, art TEXT NOT NULL, text TEXT NOT NULL, von TEXT NOT NULL,
        seite TEXT NOT NULL, ziel TEXT NOT NULL, zeit REAL NOT NULL, bis REAL NOT NULL, gelesen REAL)""",
    """CREATE TABLE IF NOT EXISTS operator_schloesser (id TEXT PRIMARY KEY, was TEXT NOT NULL, ziel TEXT NOT NULL, name TEXT NOT NULL, grund TEXT NOT NULL,
        zeit REAL NOT NULL, UNIQUE (was, ziel))""",
    """CREATE TABLE IF NOT EXISTS operator_verlauf (id INTEGER PRIMARY KEY AUTOINCREMENT, zeit REAL NOT NULL, person TEXT NOT NULL, name TEXT NOT NULL,
        betrifft TEXT NOT NULL DEFAULT '', art TEXT NOT NULL, vorgang TEXT NOT NULL, text TEXT NOT NULL, ziel TEXT NOT NULL DEFAULT '', felder TEXT NOT NULL,
        daten TEXT NOT NULL, auftrag TEXT NOT NULL DEFAULT '', zugestimmt INTEGER NOT NULL DEFAULT 0, zurueck REAL, zurueck_durch INTEGER)""",
    """CREATE TABLE IF NOT EXISTS operator_anfragen (id TEXT PRIMARY KEY, person TEXT NOT NULL, zeit REAL NOT NULL, methode TEXT NOT NULL, pfad TEXT NOT NULL,
        inhalt TEXT NOT NULL, text TEXT NOT NULL, felder TEXT NOT NULL, stand TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'offen', antwort TEXT NOT NULL DEFAULT '', entschieden REAL)""",
    """CREATE TABLE IF NOT EXISTS operator_speicher (id TEXT PRIMARY KEY, name TEXT NOT NULL, art TEXT NOT NULL, zeit REAL NOT NULL, inhalt TEXT NOT NULL,
        anzahl TEXT NOT NULL, abdruck TEXT NOT NULL)""",
    # Which lines took an entry back, and which part of it each of them took (see way_of).
    "CREATE TABLE IF NOT EXISTS operator_zurueck (eintrag INTEGER NOT NULL, durch INTEGER NOT NULL, weg TEXT NOT NULL DEFAULT '', PRIMARY KEY (eintrag, durch))",
    "CREATE INDEX IF NOT EXISTS operator_zurueck_durch ON operator_zurueck (durch)",
    "CREATE INDEX IF NOT EXISTS operator_klicks_person ON operator_klicks (person, id)",
    "CREATE INDEX IF NOT EXISTS operator_verlauf_person ON operator_verlauf (person, id)",
    "CREATE INDEX IF NOT EXISTS operator_verlauf_auftrag ON operator_verlauf (auftrag)",
    "CREATE INDEX IF NOT EXISTS operator_verlauf_zurueck ON operator_verlauf (zurueck_durch)",
    # Before there could be several of them, the line stood in the entry itself.
    "INSERT OR IGNORE INTO operator_zurueck(eintrag,durch) SELECT id,zurueck_durch FROM operator_verlauf WHERE zurueck_durch IS NOT NULL",
    "UPDATE operator_verlauf SET zurueck_durch=NULL WHERE zurueck_durch IS NOT NULL",
)
# The lines that took an entry back, and the lines that took those back, and so on.
LINKS = """WITH RECURSIVE kette(id) AS (SELECT ? UNION SELECT z.durch FROM operator_zurueck z JOIN kette k ON z.eintrag=k.id)
    SELECT z.eintrag,z.durch,z.weg,a.status,a.result FROM kette k JOIN operator_zurueck z ON z.eintrag=k.id
    LEFT JOIN operator_verlauf l ON l.id=z.durch LEFT JOIN dashboard_actions a ON a.id=l.auftrag ORDER BY z.durch,z.eintrag"""
TAKEN = {None, "pending", "running", "done", "unknown"}     # state of an order that was not refused; None: there was none


@contextlib.contextmanager
def changing(db):
    """One transaction, also against other processes: all of it or nothing."""
    db.execute("BEGIN IMMEDIATE")
    try:
        yield db
    except BaseException:
        db.rollback()
        raise
    db.commit()


def create_tables(db):
    with changing(db):
        for statement in TABLES:
            db.execute(statement)


def packed(value):
    return json.dumps(value, ensure_ascii=False)


# --- lent rights ----------------------------------------------------------------------------------------------
# True while accounts are managed: a right that is only lent must never be saved into an account or handed on.
STORED_ONLY = contextvars.ContextVar("operator_stored_only", default=False)


@contextlib.contextmanager
def stored_rights():
    token = STORED_ONLY.set(True)
    try:
        yield
    finally:
        STORED_ONLY.reset(token)


def lend(bus, clock=time.time):
    """Rights for a limited time are added when an account is read. The stored list stays as it is, so nothing can be left behind."""
    auth, plain = bus.auth, bus.auth.get

    def get(identity):
        user = plain(identity)
        if user and not user["is_owner"] and not STORED_ONLY.get():
            lent = [row[0] for row in bus.db.execute("SELECT recht FROM operator_zeitrechte WHERE person=? AND bis>?", (identity, clock()))]
            if lent:
                user["permissions"] = sorted({*user["permissions"], *lent})
        return user

    def managing(work):
        def wrapped(*args, **options):
            with stored_rights():
                return work(*args, **options)
        return wrapped

    auth.get = get
    for name in ("users", "create_user", "update_user"):
        setattr(auth, name, managing(getattr(auth, name)))


# --- before and after -------------------------------------------------------------------------------------------
ENTRIES = {"commands": "social_commands", "links": "social_links", "timers": "social_timers"}
MISSING = object()


def picture(store, parts=("settings", *ENTRIES, "regulars")):
    """Everything somebody can change in the live chat area: {part: ...}. The counters next to an entry do not count as a change."""
    result = {}
    for part in parts:
        if part == "settings":
            result[part] = store.settings()
        elif part == "regulars":
            result[part] = {f"{row['platform']}:{row['user_id']}": row["name"] for row in store.regulars()}
        else:
            result[part] = {row["id"]: (json.loads(row["data"]), {key: row[key] for key in ("created", "uses", "last_run") if key in row.keys()})
                            for row in store.db.execute(f"SELECT * FROM {ENTRIES[part]}")}
    return result


CHECKS = {"commands": (schema.validate_command, {"name": "x", "reply": "x"}), "links": (schema.validate_link, {"name": "x", "url": "x.example"}), "timers": (schema.validate_timer, {"name": "x", "text": "x"})}


def completed(part, data):
    """An entry out of the history or a save point may be older than the last update. What was added since then gets its usual value,
    otherwise every page and the chat bot would stumble over the gap."""
    check, example = CHECKS[part]
    return {key: data.get(key, value) for key, value in check(example).items()}


def same(one, two):
    return one == two and isinstance(one, bool) == isinstance(two, bool)


def differences(old, new, path=()):
    """(way, before, after) of every single value that is not the same any more."""
    if isinstance(old, dict) and isinstance(new, dict) and path[:1] != ("level_roles",):
        for key in dict.fromkeys([*old, *new]):
            yield from differences(old.get(key, MISSING), new.get(key, MISSING), (*path, key))
    elif old is MISSING or new is MISSING or not same(old, new):
        yield path, old, new


def step(where, path, old, new, **more):
    result = {"wo": where, "pfad": list(path), **more}
    if old is not MISSING:
        result["vorher"] = old
    if new is not MISSING:
        result["nachher"] = new
    return result


def changes_between(before, after):
    result = [step("settings", *found) for found in differences(before.get("settings", {}), after.get("settings", {}))]
    for part in ENTRIES:
        old, new = before.get(part, {}), after.get(part, {})
        for identity in dict.fromkeys([*old, *new]):
            one, two = old.get(identity), new.get(identity)
            if not one or not two or one[0] != two[0]:
                result.append({"wo": part, "id": identity, "vorher": one[0] if one else None, "nachher": two[0] if two else None, "zeile": (one or two)[1]})
    old, new = before.get("regulars", {}), after.get("regulars", {})
    result += [{"wo": "regulars", "id": key, "name": new.get(key, old.get(key)), "vorher": key in old, "nachher": key in new}
               for key in dict.fromkeys([*old, *new]) if (key in old) != (key in new)]
    return result


def at(value, path):
    for key in path:
        value = value.get(key, MISSING) if isinstance(value, dict) else MISSING
    return value


def put(value, path, new):
    for key in path[:-1]:
        if not isinstance(value.get(key), dict):
            value[key] = {}
        value = value[key]
    value[path[-1]] = new


# The bot looks up these channels and roles in Discord before it saves anything, and refuses the whole order if one is gone. So they travel alone.
ALONE = {"channels": "Kanäle", "sources": "Videos & Streams", "level_roles": "Belohnungsrollen"}


def part_of(path):
    return path[0] if path[0] in ALONE else ""


def way_of(change):
    """What goes back together: the live chat in one step, Discord in one order for each of these."""
    return f"{change['bot']}:{change['server']}:{part_of(change['pfad'])}" if change["wo"] == "discord" else CHAT


def by_part(patch):
    result = {}
    for key, value in patch.items():
        result.setdefault(part_of([key]), {})[key] = value
    return result


# --- plain German ------------------------------------------------------------------------------------------------
PAST = {
    "ändern": "geändert", "anlegen": "angelegt", "löschen": "gelöscht", "einschalten": "eingeschaltet", "ausschalten": "ausgeschaltet",
    "umbenennen": "umbenannt", "machen": "gemacht", "entfernen": "entfernt", "geben": "gegeben", "beenden": "beendet", "sperren": "gesperrt",
    "freigeben": "freigegeben", "aufheben": "aufgehoben", "werfen": "geworfen", "einladen": "eingeladen", "starten": "gestartet", "auslosen": "ausgelost",
    "abbrechen": "abgebrochen", "schicken": "geschickt", "nachladen": "nachgeladen", "aktualisieren": "aktualisiert", "vergeben": "vergeben",
    "abziehen": "abgezogen", "festlegen": "festgelegt", "verbinden": "verbunden", "trennen": "getrennt", "neu setzen": "neu gesetzt",
    "laden": "geladen", "zurücknehmen": "zurückgenommen", "abmelden": "abgemeldet", "anhalten": "angehalten", "schreiben lassen": "schreiben lassen",
    "schreiben": "geschrieben", "einfrieren": "eingefroren", "auftauen": "aufgetaut", "leihen": "geliehen", "zurückholen": "zurückgeholt",
    "ziehen": "gezogen", "wieder hereinlassen": "wieder hereingelassen", "schließen": "geschlossen", "öffnen": "geöffnet",
}


def clean(text):
    """Names and texts come from other people. Invisible and reversed signs could make a line say something else than it does."""
    return "\n".join(readable(part) for part in str(text).split("\n"))


def cut(text, limit=TEXT_SHOWN):
    """Whoever decides by this text has to know that it goes on."""
    text = clean(text)
    return text if len(text) <= limit else f"{text[:limit]} … (hier abgeschnitten, insgesamt {len(text)} Zeichen)"


def rows_shown(rows):
    """So many small things in one change that they do not fit: the important one could be hidden among those that are missing."""
    return rows if len(rows) <= ROWS_SHOWN else [*rows[:ROWS_SHOWN], {"name": "Achtung", "vorher": "", "nachher": f"Es sind noch {len(rows) - ROWS_SHOWN} Änderungen mehr. Sie passen hier nicht hin."}]


class Sentence(NamedTuple):
    """One change, once as "hat ... geändert" and once as "möchte ... ändern"."""
    thing: str
    verb: str = "ändern"
    rest: str = ""

    def done(self):
        return clean(f"hat {self.thing} {PAST[self.verb]}{self.rest}")[:300]

    def wish(self):
        return clean(f"möchte {self.thing} {self.verb}{self.rest}")[:300]


def listed(words):
    words = list(dict.fromkeys(words))
    if len(words) > 4:
        words = [*words[:3], f"{len(words) - 3} weitere"]
    return words[0] if len(words) == 1 else ", ".join(words[:-1]) + " und " + words[-1]


ON_OFF = {True: "an", False: "aus"}
NAMES_SHOWN = {"auto": "wenn nötig", "immer": "immer", "nie": "nie"}


def shown(field, value):
    """A stored value the way it stands on the page."""
    if value is MISSING or value is None or value == "" or value == [] and field != "platforms":
        return "leer"
    if isinstance(value, bool):
        return ON_OFF[value]
    if field in {"level", "frei_ab", "zuruf_stufe"}:
        return schema.LEVEL_LABELS.get(value, str(value))
    if field == "persona":
        return schema.PERSONAS.get(value, str(value))
    if field == "platforms":
        return " und ".join(schema.PLATFORMS.get(item, item) for item in value) or "überall"
    if field in {"cooldown", "sekunden"} and isinstance(value, int):
        return schema.duration_text(value)
    if field == "minutes":
        return f"alle {value} Minuten"
    if field == "prozent":
        return f"{value} %"
    if field == "namen_zeigen":
        return NAMES_SHOWN.get(value, str(value))
    if field == "stufen":
        return ", ".join(schema.duration_text(item) if item else "nur löschen" for item in value)
    if isinstance(value, dict):
        return listed(value) if value else "leer"
    if isinstance(value, list):
        return cut(", ".join(str(item) if not isinstance(item, (dict, list)) else "…" for item in value))
    return cut(value)


def line(name, field, old, new, show=shown):
    """One row of the comparison. For a list also what came in and what went out."""
    result = {"name": name, "vorher": show(field, old), "nachher": show(field, new)}
    if field not in {"platforms", "stufen"} and all(value is MISSING or value is None or isinstance(value, list) and not any(isinstance(item, (dict, list)) for item in value) for value in (old, new)) and (
            isinstance(old, list) or isinstance(new, list)):
        first, second = ([cut(item, 120) for item in value] if isinstance(value, list) else [] for value in (old, new))
        some = lambda items: items if len(items) <= LIST_SHOWN else [*items[:LIST_SHOWN], f"und {len(items) - LIST_SHOWN} weitere"]
        one, two = set(first), set(second)
        result.update(dazu=some([item for item in second if item not in one]), weg=some([item for item in first if item not in two]))
    return result


def told(name, value):
    """One row for something that has no state before it."""
    return [{"name": name, "vorher": "", "nachher": cut(value)}] if value not in (None, "", [], {}) else []


NOUNS = {  # part -> (kind, new and gone, as an object, "von ...", "bei ...")
    "commands": ("befehl", "den Befehl {n}", "{n}", "von {n}", "bei {n}"),
    "links": ("link", "den Link „{n}“", "den Link „{n}“", "vom Link „{n}“", "beim Link „{n}“"),
    "timers": ("automatisch", "die automatische Nachricht „{n}“", "die automatische Nachricht „{n}“", "von der automatischen Nachricht „{n}“", "bei der automatischen Nachricht „{n}“"),
}
FIELDS = {  # field -> (label, thing with {v} or {b}, rest)
    "commands": {"name": ("Name",), "reply": ("Antwort", "die Antwort {v}"), "aliases": ("Andere Namen", "die anderen Namen {v}"), "cooldown": ("Wartezeit", "die Wartezeit {v}"),
                 "persona": ("Wer antwortet", "{b}", ", wer antwortet"), "level": ("Wer darf", "{b}", ", wer den Befehl benutzen darf"), "platforms": ("Wo", "{b}", ", wo der Befehl gilt"),
                 "enabled": ("Eingeschaltet",)},
    "links": {"name": ("Name",), "url": ("Adresse", "die Adresse {v}"), "words": ("Andere Wörter", "die anderen Wörter {v}"), "main": ("Hauptlink",)},
    "timers": {"name": ("Name",), "text": ("Text", "den Text {v}"), "minutes": ("Wie oft", "{b}", ", wie oft sie kommt"), "enabled": ("Eingeschaltet",),
               "min_messages": ("Nachrichten dazwischen", "{b}", ", wie viele Nachrichten dazwischen kommen"), "persona": ("Wer schreibt", "{b}", ", wer sie schreibt"),
               "platforms": ("Wo", "{b}", ", wo sie kommt")},
}
ANNOUNCEMENTS = {
    "pause_start": "Jemand bekommt eine Pause", "pause_ende": "Die Pause ist vorbei", "pause_aufgehoben": "Eine Pause wird früher beendet",
    "geloescht": "Eine Nachricht wurde gelöscht", "bann": "Jemand fliegt ganz raus", "entbannt": "Jemand darf wieder rein",
    "gewinnspiel_start": "Ein Gewinnspiel fängt an", "gewinnspiel_ende": "Jemand hat gewonnen", "gewinnspiel_leer": "Niemand hat mitgemacht",
    "live_start": "Dein Stream fängt an", "shoutout": "Jemanden vorstellen (Shoutout)",
}
RULE_FIELDS = {"aktiv": "Eingeschaltet", "frei_ab": "Gilt nicht für", "erlaubt": "Erlaubte Seiten", "stufen": "Was passiert", "liste": "Verbotene Wörter", "ab_zeichen": "Ab wie vielen Zeichen",
               "prozent": "Anteil", "hoechstens": "Höchstens", "anzahl": "Wie oft", "sekunden": "In welcher Zeit"}
CHAT_SETTINGS = {"kanalname": "Kanalname", "befehlszeichen": "Zeichen vor den Befehlen", "zuruf_aktiv": "Auf Zuruf hören", "zuruf_stufe": "Wer den beiden etwas sagen darf",
                 "plaudern_aktiv": "Plaudern", "namen_zeigen": "Name vor der Nachricht", "nur_wenn_live": "Nur wenn du live bist", "stammgast_ab_nachrichten": "Ab wann jemand Stammgast ist",
                 "nie_bestrafen": "Namen, die nie bestraft werden"}
BOTS = offline_state.BOTS
SITES = {"youtube": "YouTube", "twitch": "Twitch", "tiktok": "TikTok", "instagram": "Instagram", "twitter": "X", "facebook": "Facebook", "discord": "Discord",
         "playstation": "PlayStation", "xbox": "Xbox", "nintendo": "Nintendo", "linktree": "Linktree"}
DUTIES = {"join_log": "Neue Leute begrüßen", "birthdays": "Zum Geburtstag gratulieren", "notifications": "Videos und Streams melden", "activity": "Punkte (XP) zählen", "rank": "Rangkarte zeigen",
          "links": "Links zeigen", "message_logs": "Nachrichten im Blick behalten", "server_logs": "Änderungen am Server notieren", "untimeout": "Pausen beenden", "unban": "Sperren aufheben",
          "reinvite": "Wieder einladen", "timeout": "Pausen geben", "kick": "Leute rauswerfen", "ban": "Leute sperren", "leave_log": "Tschüss sagen"}
DISCORD_SETTINGS = {"sources": "Videos & Streams", "features": "Aufgaben", "level_roles": "Belohnungsrollen", "leap_day": "Geburtstage am 29. Februar", "history_scan_overrides": "Ältere Nachrichten einlesen",
                    "admin_role_ids": "Rollen für die Verwaltung", "moderator_role_ids": "Rollen für die Moderation", "protected_role_ids": "Geschützte Rollen"}
COMMAND_PARTS = {"enabled": "Eingeschaltet", "ephemeral": "Nur für die Person sichtbar", "allowed_channel_ids": "Erlaubte Kanäle", "name": "Name", "description": "Beschreibung"}


def called(part, name, sign="!"):
    return (sign if part == "commands" else "") + name


def entry_sentence(change, sign="!"):
    """(Sentence, rows) for one command, link or automatic message."""
    part, old, new = change["wo"], change["vorher"], change["nachher"]
    kind, whole, thing, of, beside = NOUNS[part]
    fields, name = FIELDS[part], called(part, (new or old)["name"], sign)
    if old is None or new is None:
        rows = [line(fields[key][0], key, MISSING if old is None else value, MISSING if new is None else value) for key, value in (new or old).items() if key in fields and key != "name" and value not in ([], "")]
        return Sentence(whole.format(n=name), "anlegen" if old is None else "löschen"), rows
    keys = [key for key in dict.fromkeys([*old, *new]) if not same(old.get(key), new.get(key))]
    rows = [line(fields.get(key, (key,))[0], key, old.get(key), new.get(key)) for key in keys]
    if keys == ["enabled"]:
        return Sentence(thing.format(n=name), "einschalten" if new["enabled"] else "ausschalten"), rows
    if keys == ["name"]:
        return Sentence(f"{thing.format(n=called(part, old['name'], sign))} in {name}", "umbenennen"), rows
    if keys == ["main"]:
        return (Sentence(f"{thing.format(n=name)} zum Hauptlink", "machen") if new["main"] else Sentence(beside.format(n=name), rest=", dass er der Hauptlink ist")), rows
    if len(keys) == 1 and len(fields.get(keys[0], ())) > 1:
        _, text, *rest = fields[keys[0]]
        return Sentence(text.format(v=of.format(n=name), b=beside.format(n=name)), rest="".join(rest)), rows
    return Sentence(thing.format(n=name), rest=": " + listed(row["name"] for row in rows)), rows


def setting_sentence(change):
    """(kind, name for a summary, Sentence, row, lock) for one value of the chat settings."""
    path, old, new = change["pfad"], change.get("vorher", MISSING), change.get("nachher", MISSING)
    switch = "einschalten" if new is True else "ausschalten"
    if path[0] == "schutz":
        title = schema.FILTERS.get(path[1], (path[1],))[0]
        text = Sentence(f"den Schutz „{title}“", switch if path[-1] == "aktiv" else "ändern", "" if path[-1] == "aktiv" else f": {RULE_FIELDS.get(path[-1], 'Einstellung')}")
        return "schutz", f"Schutz „{title}“", text, line(RULE_FIELDS.get(path[-1], title), path[-1], old, new), ("schutz", path[1])
    if path[0] in {"ansagen", "ansagen_aktiv"} and len(path) > 1:
        title = ANNOUNCEMENTS.get(path[1], "Ansage")
        text = Sentence(f"die Ansage „{title}“", switch) if path[0] == "ansagen_aktiv" else Sentence(f"den Text „{title}“")
        return "ansage", f"„{title}“", text, line(title, path[0], old, new), None
    if path == ["aktiv"]:
        return "einstellung", "Jarvis und Ultron", Sentence("Jarvis und Ultron im Live-Chat", switch), line("Jarvis und Ultron im Live-Chat", "aktiv", old, new), None
    if path[0] == "bots" and len(path) == 3:
        title = f"{schema.PERSONAS.get(path[2], path[2])} auf {schema.PLATFORMS.get(path[1], path[1])}"
        return "einstellung", title, Sentence(title, switch), line(title, path[2], old, new), None
    if path[0] == "aufgaben" and len(path) == 2:
        title = next((task["label"] for task in schema.catalog().get("aufgaben", []) if task["id"] == path[1]), "Aufgabe")
        return "einstellung", f"„{title}“", Sentence(f"die Aufgabe „{title}“", switch), line(title, path[1], old, new), None
    title = CHAT_SETTINGS.get(path[0], "Einstellung")
    kind = "schutz" if path[0] in {"nie_bestrafen", "stammgast_ab_nachrichten"} else "einstellung"
    return kind, f"„{title}“", Sentence(f"„{title}“", switch if isinstance(new, bool) else "ändern"), line(title, path[0], old, new), None


def social_note(changes, sign="!"):
    """What the history says about one request in the live chat area. None: nothing is different."""
    if not changes:
        return None
    note = {"vorgang": "geaendert", "ziel": "", "daten": changes, "auftrag": ""}
    entries = [change for change in changes if change["wo"] in ENTRIES]
    if entries:
        # A new main link also changes the old one: the one the person meant comes first.
        weight = lambda change: (change["vorher"] is None or change["nachher"] is None, not (change["nachher"] or {}).get("main") is False,
                                 sum(1 for _ in differences(change["vorher"] or {}, change["nachher"] or {})))
        first = max(entries, key=weight)
        sentence, rows = entry_sentence(first, sign)
        for other in entries:
            if other is not first:
                text, more = entry_sentence(other, sign)
                rows += [{**row, "name": f"{other_name(other, sign)}: {row['name']}"} for row in more]
        kind = NOUNS[first["wo"]][0]
        return {**note, "art": kind, "vorgang": "neu" if first["vorher"] is None else "geloescht" if first["nachher"] is None else "geaendert",
                "ziel": f"{kind}:{first['id']}", "satz": sentence, "felder": rows}
    if changes[0]["wo"] == "regulars":
        change = changes[0]
        satz = Sentence(f"{change['name']} zum Stammgast", "machen") if change["nachher"] else Sentence(f"{change['name']} von den Stammgästen", "entfernen")
        return {**note, "art": "stammgast", "satz": satz, "felder": []}
    found = [setting_sentence(change) for change in changes]
    kinds, locks, titles = {item[0] for item in found}, {item[4] for item in found}, [item[1] for item in found]
    if len(found) == 1:
        sentence = found[0][2]
    elif len(set(titles)) == 1:
        sentence = Sentence(f"den {titles[0]}" if titles[0].startswith("Schutz") else titles[0], rest=": " + listed(item[3]["name"] for item in found))
    else:
        sentence = Sentence(f"{len(found)} Einstellungen", rest=": " + listed(titles))
    lock = locks.pop() if len(locks) == 1 else None
    return {**note, "art": kinds.pop() if len(kinds) == 1 else "einstellung", "ziel": ":".join(lock) if lock else "", "satz": sentence, "felder": [item[3] for item in found]}


def other_name(change, sign):
    return called(change["wo"], (change["nachher"] or change["vorher"])["name"], sign)


def plain_label(text):
    """Without the picture in front, which belongs into Discord."""
    return re.sub(r"^[^\wÄÖÜäöü]+", "", text)


def discord_note(bot, guild, before, after, order):
    """The same for the settings of one Discord server."""
    changes = [step("discord", path, old, new, bot=bot, server=str(guild["id"])) for path, old, new in differences(before, after)]
    if not changes:
        return None
    channels = {str(item["id"]): "#" + str(item["name"]) for item in guild.get("channels", [])}
    roles = {str(item["id"]): str(item["name"]) for item in guild.get("roles", [])}
    commands = before.get("command_settings", {})

    def show(field, value):
        if field in {"channels", "allowed_channel_ids"}:
            many = value if isinstance(value, list) else [value]
            return ", ".join(channels.get(str(item), "ein Kanal") for item in many if item not in (None, MISSING)) or ("überall" if field == "allowed_channel_ids" else "kein Kanal")
        if field in {"admin_role_ids", "moderator_role_ids", "protected_role_ids"} and isinstance(value, list):
            return ", ".join(roles.get(str(item), "eine Rolle") for item in value) or "leer"
        if field == "level_roles" and isinstance(value, dict):
            return ", ".join(f"Stufe {level}: {roles.get(str(role), 'eine Rolle')}" for level, role in value.items()) or "leer"
        if field == "sources" and isinstance(value, list):
            return ", ".join(sources(value)) or "leer"
        if field == "features" and isinstance(value, list):
            return ", ".join(DUTIES.get(item, item) for item in value) or "leer"
        return shown("", value)

    def sources(value):
        return [f"{SITES.get(item.get('platform'), 'Seite')}: {item.get('account', '')}{'' if item.get('enabled', True) else ' (aus)'}" for item in value if isinstance(item, dict)]

    found = []
    for change in changes:
        path, old, new = change["pfad"], change.get("vorher", MISSING), change.get("nachher", MISSING)
        key, inside = path[0], path[1] if len(path) > 1 else ""
        switch = "einschalten" if new is True else "ausschalten"
        if key == "channels" and inside:
            title = plain_label(CHANNEL_LABELS.get(inside, "Kanal"))
            found.append((f"Kanal für „{title}“", Sentence(f"den Kanal für „{title}“"), line(title, key, old, new, show)))
        elif key == "links" and inside:
            title = SITES.get(inside, inside)
            found.append((f"Link zu {title}", Sentence(f"den Link zu {title}"), line(title, key, old, new, show)))
        elif key == "command_settings" and len(path) == 3:
            name = "/" + str(commands.get(inside, {}).get("name", inside))
            title = COMMAND_PARTS.get(path[2], "Einstellung")
            text = Sentence(name, switch) if path[2] == "enabled" else Sentence(name, rest=f": {title}")
            found.append((name, text, line(title, path[2], old, new, show)))
        elif key in {"messages", "embed_templates"} and inside:
            title = offline_state.template_labels().get(inside, "Nachricht")
            found.append((f"„{title}“", Sentence(f"den Text „{title}“" if key == "messages" else f"die Nachricht „{title}“"), line(title, "", old, new, show)))
        elif key == "features" and isinstance(new, list):
            row = line("Aufgaben", key, old, new, show)
            row.update({part: [DUTIES.get(item, item) for item in row.get(part, [])] for part in ("dazu", "weg")})
            one = [*row["dazu"], *row["weg"]]
            found.append(("Aufgaben", Sentence(f"die Aufgabe „{one[0]}“", "einschalten" if row["dazu"] else "ausschalten") if len(one) == 1 else Sentence("die Aufgaben"), row))
        elif key == "sources":
            row = line("Videos & Streams", key, old, new, show)
            first, second = (sources(value) if isinstance(value, list) else [] for value in (old, new))
            row.update(dazu=[item for item in second if item not in first], weg=[item for item in first if item not in second])
            found.append(("Videos & Streams", Sentence("die Liste „Videos & Streams“"), row))
        else:
            title = DISCORD_SETTINGS.get(key) or SCHEMA.get(key, {}).get("label", "Einstellung")
            row = line(title, key, old, new, show)
            row.pop("dazu", None), row.pop("weg", None)
            found.append((f"„{title}“", Sentence(f"„{title}“", switch if isinstance(new, bool) else "ändern"), row))
    where = f"bei {BOTS[bot]} "
    titles = [item[0] for item in found]
    sentence = found[0][1] if len(found) == 1 else Sentence(titles[0], rest=": " + listed(item[2]["name"] for item in found)) if len(set(titles)) == 1 else (
        Sentence(f"{len(found)} Einstellungen", rest=": " + listed(titles)))
    return {"art": "discord", "vorgang": "geaendert", "ziel": "", "satz": sentence._replace(thing=where + sentence.thing), "felder": [item[2] for item in found],
            "daten": changes, "auftrag": order}


def span(text):
    """10m, 2h or 1d the way people say it."""
    match = re.fullmatch(r"\s*(\d{1,6})\s*([smhd]?)\s*", str(text))
    return schema.duration_text(int(match[1]) * {"s": 1, "": 60, "m": 60, "h": 3600, "d": 86400}[match[2]]) if match else str(text)[:20]


MESSAGE_PARTS = {"author": "Ganz oben", "title": "Überschrift", "description": "Text", "footer": "Ganz unten", "image_url": "Bild", "thumbnail_url": "Kleines Bild"}


def message_rows(payload, guild):
    """Everything people will read in Discord, and where."""
    template = payload.get("template") if isinstance(payload.get("template"), dict) else {}
    style = template.get("image_style") if isinstance(template.get("image_style"), dict) else {}
    where = next((str(item.get("name")) for item in guild.get("channels", []) if str(item["id"]) == str(payload.get("channel_id"))), None)
    rows = told("Kanal", "#" + where if where else f"unbekannt (Nummer {str(payload.get('channel_id'))[:30]})")
    for key, name in MESSAGE_PARTS.items():
        rows += told(name, template.get(key))
    for item in template.get("fields") if isinstance(template.get("fields"), list) else ():
        if isinstance(item, dict):
            rows += told(cut(item.get("name") or "Abschnitt", 120), item.get("value"))
    return rows + told("Auf der Bildkarte", "\n".join(str(style[key]) for key in ("heading", "subtitle") if style.get(key)))


def points_rows(payload, guild):
    """Who gets the points, and why."""
    names = {str(item["id"]): str(item.get("name")) for item in guild.get("roles" if payload.get("scope") == "roles" else "members", [])}
    targets = payload.get("targets") if isinstance(payload.get("targets"), list) else []
    moment = lambda value: time.strftime("%d.%m.%Y, %H:%M", time.localtime(value)) if type(value) in (int, float) and 0 < value < 4e9 else None
    many = f" und {len(targets) - 50} weitere" if len(targets) > 50 else ""
    factor = payload.get("factor")
    return [*told("Für", None if payload.get("operation") == "cancel_boost" else "alle auf dem Server" if payload.get("scope") == "all" else ", ".join(names.get(str(item), f"Nummer {str(item)[:30]}") for item in targets[:50]) + many),
            *told("Name", payload.get("name")), *told("Punkte", f"{factor}-mal so viele" if type(factor) in (int, float) else None), *told("Ab", moment(payload.get("starts"))), *told("Bis", moment(payload.get("ends"))),
            *told("Grund", str(payload.get("reason") or "").strip())]


def discord_order(kind, payload, bot, guild):
    """The sentence for an order that is carried out at once in Discord."""
    people = {str(person["id"]): person.get("name") for person in guild.get("members", [])}
    name = people.get(str(payload.get("target"))) or "eine Person"
    where = f"bei {BOTS[bot]} "
    if kind == "moderation":
        command = payload.get("command", payload.get("action"))
        reason = str(payload.get("reason") or "").strip()[:200]
        sentence = {
            "ban": Sentence(f"{name} auf Discord", "sperren"), "unban": Sentence(f"die Sperre von {name} auf Discord", "aufheben"), "kick": Sentence(f"{name} vom Discord-Server", "werfen"),
            "timeout": Sentence(f"{name} auf Discord {span(payload.get('duration', '10m'))} Pause", "geben"), "untimeout": Sentence(f"die Pause von {name} auf Discord", "beenden"),
            "reinvite": Sentence(f"{name} wieder auf den Discord-Server", "einladen")}.get(command, Sentence("etwas auf Discord"))
        unknown = None if people.get(str(payload.get("target"))) else str(payload.get("target"))[:30]
        return sentence, [*told("Nummer der Person", unknown), *told("Grund", reason), *told("Bekommt eine Nachricht", "ja" if payload.get("notify") is True else None)]
    if kind == "xp":
        operation, amount = payload.get("operation"), payload.get("amount")
        many = f"{amount} Punkte (XP)" if isinstance(amount, int) else "Punkte (XP)"
        return {"add": Sentence(many, "vergeben"), "remove": Sentence(many, "abziehen"), "set": Sentence("Punkte (XP)", "festlegen", f": {amount}"),
                "boost": Sentence("ein XP-Event", "starten"), "cancel_boost": Sentence("ein XP-Event", "beenden")}.get(operation, Sentence("Punkte (XP)")), points_rows(payload, guild)
    return {"sync": Sentence(where + "die Befehle in Discord", "aktualisieren"), "scan": Sentence(where + "ältere Nachrichten", "nachladen"),
            "send_embed": Sentence(where + "eine Nachricht auf Discord", "schicken")}.get(kind, Sentence("etwas auf Discord")), message_rows(payload, guild) if kind == "send_embed" else []


def chat_order(kind, payload):
    """The same for the live chat."""
    name, where = str(payload.get("name") or "jemand").lstrip("@ ")[:60], schema.PLATFORMS.get(payload.get("platform"), "")
    where = f" auf {where}" if where else ""
    seconds = payload.get("seconds")
    if kind == "say":
        who = schema.PERSONAS.get(payload.get("persona"), "Jarvis")
        return Sentence(f"{who} im Live-Chat", "schreiben lassen"), told("Nachricht", payload.get("text"))
    sentence = {
        "pause": Sentence(f"{name}{where} {schema.duration_text(seconds) if isinstance(seconds, int) else 'eine'} Pause", "geben"), "unpause": Sentence(f"die Pause von {name}{where}", "beenden"),
        "ban": Sentence(f"{name}{where} aus dem Chat", "werfen"), "unban": Sentence(f"{name}{where}", "wieder hereinlassen"),
        "gewinnspiel_start": Sentence("ein Gewinnspiel", "starten", f": {str(payload.get('prize') or '')[:100]}"), "gewinnspiel_ende": Sentence("den Gewinner", "ziehen"),
        "gewinnspiel_neu": Sentence("noch einen Gewinner", "ziehen"), "gewinnspiel_abbruch": Sentence("das Gewinnspiel", "abbrechen")}.get(kind, Sentence("etwas im Live-Chat"))
    if kind == "gewinnspiel_start":
        return sentence, [*told("Preis", payload.get("prize")), *told("Stichwort", payload.get("keyword")), *told("Dauer in Minuten", payload.get("minutes")), *told("Gewinner", payload.get("winners"))]
    return sentence, told("Grund", str(payload.get("reason") or "").strip()[:200])


class Order(NamedTuple):
    """A request that changes something, reduced to what counts."""
    method: str
    path: str       # as it came in
    name: str       # the address it belongs to, for example /api/social/{kind}/{identity}
    match: dict
    body: bytes
    data: dict
    handler: object


# Here a missing difference really means that nothing would change.
COMPARED = {"/api/actions", "/api/social/settings", "/api/social/{kind}", "/api/social/{kind}/{identity}", "/api/social/regulars", "/api/users/{identity}"}
# These may be tried out on the stage: everything they touch exists there as a copy. A new page belongs in here only after somebody has checked that.
# Until then it is refused whenever a lock, the emergency stop or "Erst fragen" would have to look inside.
STAGED = COMPARED | {"/api/social/actions", "/api/social/disconnect", "/api/users"}


def address(request):
    """Decided by the page that would really answer, never by the text of the address: so no other spelling slips through."""
    resource = request.match_info.route.resource
    return resource.canonical if resource else request.path


def too_deep(value, limit=20):
    level = [value]
    for _ in range(limit):
        level = [item for part in level if isinstance(part, (dict, list)) for item in (part.values() if isinstance(part, dict) else part)]
    return bool(level)


async def read_order(request):
    """Read with the reader of the page itself. What it does not accept is refused here as well."""
    body = await request.read()
    name = address(request)
    if request.method == "DELETE":  # These pages do not look at what was sent along, so it does not have to be readable.
        try:
            data = json.loads(body or b"{}")
        except (ValueError, RecursionError):
            data = {}
        data = data if isinstance(data, dict) else {}
    elif name.startswith("/api/social/"):
        data = await social_api.read_json(request, social_api.SETTINGS_BODY)
    else:
        data = await social_api.web_server().json_object(request)
    if too_deep(data):  # No page here needs boxes in boxes in boxes. Going through them would end in an unknown error.
        raise schema.InputError(social_api.web_server().UNREADABLE)
    return Order(request.method, request.rel_url.raw_path, name, dict(request.match_info), body, data, request.match_info.handler)


class Replay(dict):
    """Stands in for the request of a person: on the stage, and later when the owner has said yes."""

    def __init__(self, order, app, token):
        super().__init__()
        self.app, self.method, self.match_info, self.body = app, order.method, order.match, order.body
        self.rel_url = URL(order.path, encoded=True)
        self.path, self.query, self.cookies = self.rel_url.path, self.rel_url.query, {social_api.web_server().COOKIE: token}
        self.headers, self.content_type, self.remote, self.host = CIMultiDict({"Content-Type": "application/json"}), "application/json", None, ""

    async def read(self):
        return self.body


async def resolved(app, method, path, body=b"{}"):
    """The page behind a stored address, or None if this version of the website does not have it any more."""
    probe = Order(method, path, "", {}, body, {}, None)
    match = await app.router.resolve(Replay(probe, app, ""))
    resource = match.route.resource
    if match.http_exception or not resource:
        return None
    try:
        data = json.loads(body or b"{}")
    except ValueError:
        return None
    return probe._replace(name=resource.canonical, match=dict(match), data=data, handler=match.handler)


async def answered(handler, request):
    """(status, answer) without the guard around it, with the same sentences."""
    try:
        response = await handler(request)
    except AuthorizationError as exc:
        return 403, {"error": str(exc)}
    except web.HTTPException as exc:
        return exc.status, {"error": "Diese Seite gibt es nicht mehr. Bitte lade die Seite neu."}
    except sqlite3.OperationalError:
        return 503, {"error": "Der Speicher ist gerade beschäftigt. Bitte versuch es gleich noch einmal."}
    except (ValueError, KeyError, TypeError) as exc:
        return 400, {"error": social_api.web_server().readable(exc)}
    return response.status, content(response)


def content(response):
    body = getattr(response, "body", None)
    if not isinstance(body, (bytes, bytearray)) or response.content_type != "application/json":
        return {}
    value = json.loads(body)
    return value if isinstance(value, dict) else {}


class Look:
    """Compares the state before and after one request, without knowing how the page behind it works."""

    def __init__(self, app, order):
        self.app, self.order, self.place, self.before, self.parts, self.account = app, order, None, None, (), None
        name = order.name
        if name == "/api/social/settings":
            self.parts = ("settings",)
        elif name.startswith("/api/social/{kind}"):
            self.parts = (order.match["kind"],)
        elif name == "/api/social/regulars":
            self.parts = ("regulars",)
        elif name.startswith("/api/social/") and not name.startswith("/api/social/actions") and name not in {*WITH_SECRETS, "/api/social/disconnect"}:
            self.parts = ("settings", *ENTRIES, "regulars")
        if self.parts:
            self.before = picture(app["social"], self.parts)
        elif name == "/api/actions":
            self.place = self.find_place()
            if self.place and order.data.get("kind") == "settings":
                self.before = wire(offline_state.effective_settings(self.place[0], self.place[1]))
        elif name == "/api/users/{identity}":
            self.account = self.stored_account(order.match["identity"])

    def find_place(self):
        bot, guild = self.order.data.get("bot"), str(self.order.data.get("guild"))
        if bot not in BOTS:
            return None
        entry = next(item for item in social_api.web_server().known_bots(self.app["bus"]) if item["bot"] == bot)
        place = next((item for item in entry["guilds"] if str(item["id"]) == guild), None)
        return (bot, place) if place else None

    def stored_account(self, identity):
        with stored_rights():
            return self.app["bus"].auth.get(identity)

    def note(self, answer):
        """What happened, or None if nothing is different now. `answer` is empty when the page ended with an error."""
        order, data, name = self.order, self.order.data, self.order.name
        done = lambda art, sentence, rows=(), ziel="", **more: {"art": art, "vorgang": "getan", "satz": sentence, "ziel": ziel, "felder": list(rows), "daten": [], "auftrag": "", **more}
        if self.parts:
            store = self.app["social"]
            return social_note(changes_between(self.before, picture(store, self.parts)), store.settings()["befehlszeichen"])
        if not answer:
            return None
        job = str(answer.get("id") or "")
        if name == "/api/actions":
            if not self.place or not job:
                return None
            bot, guild = self.place
            row = self.app["bus"].db.execute("SELECT kind,payload FROM dashboard_actions WHERE id=?", (job,)).fetchone()
            payload = json.loads(row["payload"]) if row else {}
            if row and row["kind"] == "settings":  # What was really stored: the page may have left out a part.
                return discord_note(bot, guild, self.before, wire(merge(self.before, payload["patch"])), job)
            sentence, rows = discord_order(data.get("kind"), payload, bot, guild)
            return done("discord", sentence, rows, auftrag=job)
        if name == "/api/social/actions":
            row = self.app["social"].db.execute("SELECT kind,payload FROM social_jobs WHERE id=?", (job,)).fetchone()
            sentence, rows = chat_order(row["kind"], json.loads(row["payload"]))  # What was really ordered, not everything that was sent along.
            return done("chat", sentence, rows, auftrag=job)
        if name in {"/api/social/connect", "/api/social/disconnect"}:
            label = schema.SLOTS.get(data.get("slot"), ("", "", "ein Konto"))[2]
            return done("konto", Sentence(f"das Konto „{label}“", "verbinden" if name.endswith("/connect") else "trennen"), auftrag=job)
        if name == "/api/social/apps/{platform}":
            return done("konto", Sentence(f"die Zugangsdaten für {schema.PLATFORMS.get(order.match['platform'], 'eine Seite')}"))
        if name == "/api/users":
            user = answer.get("user") or {}
            return done("zugang", Sentence(f"den Zugang für {user.get('display_name', 'jemanden')}", "anlegen"), [self.rights_row([], user.get("permissions", []))], vorgang="neu")
        if name == "/api/users/{identity}":
            return self.account_note(done, self.stored_account(order.match["identity"]))
        return done("einstellung", Sentence("etwas"))

    @staticmethod
    def unknown(order, answer):
        """Something happened, but it could not be put into words. It still gets a line, otherwise there would be a way to act without a trace,
        and a timeout could not stop what was ordered."""
        art = {"/api/actions": "discord", "/api/social/actions": "chat", "/api/social/connect": "konto", "/api/social/disconnect": "konto"}.get(order.name, "einstellung")
        return {"art": art, "vorgang": "getan", "satz": Sentence("etwas"), "ziel": "", "felder": [], "daten": [], "auftrag": str(answer.get("id") or "") if art != "einstellung" else ""}

    @staticmethod
    def rights_row(old, new):
        labels = {item["id"]: item["label"] for item in catalog()}
        first, second = ([labels.get(key, key) for key in part] for part in (old, new))
        count = lambda rights: "keine" if not rights else "1 Recht" if len(rights) == 1 else f"{len(rights)} Rechte"
        return {"name": "Rechte", "vorher": count(old), "nachher": count(new),
                "dazu": [label for label in second if label not in first], "weg": [label for label in first if label not in second]}

    def account_note(self, done, now):
        old, found, rows = self.account, [], []
        if not old or not now:
            return None
        if old["display_name"] != now["display_name"]:
            found.append(("Name", Sentence(f"den Namen von {old['display_name']} in {now['display_name']}")))
            rows.append({"name": "Name", "vorher": clean(old["display_name"]), "nachher": clean(now["display_name"])})
        if old["enabled"] != now["enabled"]:
            found.append(("Zugang", Sentence(f"den Zugang von {now['display_name']}", "freigeben" if now["enabled"] else "sperren")))
            rows.append({"name": "Zugang", "vorher": "frei" if old["enabled"] else "gesperrt", "nachher": "frei" if now["enabled"] else "gesperrt"})
        if old["permissions"] != now["permissions"]:
            found.append(("Rechte", Sentence(f"die Rechte von {now['display_name']}")))
            rows.append(self.rights_row(old["permissions"], now["permissions"]))
        if old["password"] != now["password"]:
            found.append(("Passwort", Sentence(f"das Passwort von {now['display_name']}", "neu setzen")))
        if not found:
            return None
        sentence = found[0][1] if len(found) == 1 else Sentence(f"den Zugang von {now['display_name']}", rest=": " + listed(item[0] for item in found))
        return done("zugang", sentence, rows, vorgang="geaendert", betrifft=now["id"])


# --- which lock a change runs into ---------------------------------------------------------------------------------
PAGES = {
    "freigaben": "Freigaben", "access": "Zugänge", "channels": "Kanäle", "sources": "Videos & Streams", "commands": "Befehle in Discord", "embeds": "Nachrichten gestalten",
    "settings": "Einstellungen", "moderation": "Moderation", "xp": "XP & Events", "logs": "Protokoll", "social": "Übersicht im Live-Chat", "social-verbinden": "Verbinden",
    "social-befehle": "Befehle im Live-Chat", "social-links": "Links", "social-timer": "Automatische Nachrichten", "social-schutz": "Schutz", "social-stimme": "Was sie sagen",
    "social-chat": "Chat & Pausen", "social-gewinnspiel": "Gewinnspiel",
}
ENTRY_PAGE = {"commands": "social-befehle", "links": "social-links", "timers": "social-timer", "regulars": "social-schutz"}
CHAT_PAGES = {"schutz": ("social-schutz",), "nie_bestrafen": ("social-schutz",), "stammgast_ab_nachrichten": ("social-schutz",), "ansagen": ("social-stimme",), "ansagen_aktiv": ("social-stimme",),
              "zuruf_aktiv": ("social-stimme", "freigaben", "social-verbinden"), "zuruf_stufe": ("social-stimme",), "namen_zeigen": ("social-stimme",), "plaudern_aktiv": ("social-stimme", "freigaben", "social-verbinden"),
              "befehlszeichen": ("social-befehle",), "kanalname": ("social-befehle",), "bots": ("freigaben", "social", "social-verbinden"),
              "aufgaben": ("freigaben", "social", "social-verbinden"), "nur_wenn_live": ("social-stimme",)}
DISCORD_PAGES = {"channels": "channels", "links": "sources", "sources": "sources", "stream_delay_seconds": "sources", "command_settings": "commands", "embed_templates": "embeds", "color": "embeds",
                 "history_scan_limit": "logs", "history_scan_overrides": "logs"}
ORDER_PAGES = {"moderation": "moderation", "sync": "commands", "scan": "logs", "send_embed": "embeds", "xp": "xp"}
TASK_LOCKS = {"befehle": ("befehl", "social-befehle"), "links": ("link", "social-links"), "automatisch": ("automatisch", "social-timer"), "schutz": ("schutz", "social-schutz")}
# Whoever may not see a thing does not learn from its lock that it exists, how it is called and why it is locked.
LOCK_VIEWS = {"befehl": "social.view.befehle", "link": "social.view.links", "automatisch": "social.view.timer", "schutz": "social.view.schutz"}
LOCK_WORDS = {"befehl": "der Befehl {n}", "link": "der Link „{n}“", "automatisch": "die automatische Nachricht „{n}“", "schutz": "der Schutz „{n}“", "seite": "die Seite „{n}“"}
LOCK_THINGS = {"befehl": "den Befehl {n}", "link": "den Link „{n}“", "automatisch": "die automatische Nachricht „{n}“", "schutz": "den Schutz „{n}“", "seite": "die Seite „{n}“"}


def touched(order, note):
    """Every lock this change would run into: {("befehl", ID), ("seite", "social-befehle"), ("alle", "schutz"), ...}."""
    found = set()
    for change in note["daten"] if note else ():
        where = change["wo"]
        if where in ENTRIES:
            found |= {(NOUNS[where][0], change["id"]), ("seite", ENTRY_PAGE[where])}
        elif where == "regulars":
            found |= {("seite", ENTRY_PAGE[where]), ("seite", "social-chat")}  # The button is on both pages.
        elif where == "settings":
            path = change["pfad"]
            found |= {("seite", page) for page in CHAT_PAGES.get(path[0], ("social",))}
            if path[0] == "schutz":
                found.add(("schutz", path[1]))
            if path[0] == "aufgaben" and change.get("nachher") is False and path[1] in TASK_LOCKS:  # Switching the whole task off would go around the lock of a single one or of its page.
                found |= {("alle", TASK_LOCKS[path[1]][0]), ("seite", TASK_LOCKS[path[1]][1])}
    if order.name == "/api/actions":
        kind, payload = order.data.get("kind"), order.data.get("payload")
        patch = payload.get("patch") if isinstance(payload, dict) else None
        if kind == "settings" and isinstance(patch, dict):
            found |= {("seite", DISCORD_PAGES.get(key, "settings")) for key in patch}
        elif isinstance(kind, str) and kind in ORDER_PAGES:
            found.add(("seite", ORDER_PAGES[kind]))
    elif order.name == "/api/social/actions":
        found.add(("seite", "social-gewinnspiel" if str(order.data.get("kind")).startswith("gewinnspiel") else "social-chat"))
    elif order.name in {"/api/social/connect", "/api/social/disconnect", "/api/social/apps/{platform}"}:
        found |= {("seite", "social-verbinden"), ("seite", "freigaben")}
    elif order.name.startswith("/api/users"):
        found.add(("seite", "access"))
    return found


# --- the memory of the operator area ----------------------------------------------------------------------------------
class Problem(NamedTuple):
    row: dict
    reason: str
    final: bool = False     # True: cannot be done, not even on purpose


class Part(NamedTuple):
    """What became of one part of an entry that somebody wanted to take back."""
    back: bool
    refusal: str = ""       # what the bot answered when it refused that


class Conflict(Exception):
    def __init__(self, problems):
        super().__init__("conflict")
        self.problems = problems


class QuietVault:
    """Keys of the platforms stay where they are: on the stage they can be asked about, but not changed."""

    def __init__(self, vault):
        self.public_app = vault.public_app

    def __getattr__(self, name):
        return lambda *_: None


def short(value, limit):
    return " ".join(readable(value).split())[:limit] if isinstance(value, str) else ""


def page_id(value):
    """"constructor" is no page, but every list in a browser has something of that name: with it, looking on would stop working."""
    return value if isinstance(value, str) and re.fullmatch(r"[a-z0-9-]{1,40}", value) and value != "constructor" else ""


def sees_lock(user, row):
    return row["was"] not in LOCK_VIEWS or has(user, LOCK_VIEWS[row["was"]])


def refused(text, status=423, **more):
    return web.json_response({"error": text, **more}, status=status)


class Operator:
    def __init__(self, app, *, clock=time.time):
        self.app, self.clock = app, clock
        self.watched, self.reports = {}, {}             # person -> until when somebody looks / (person, kind) -> times in the last minute
        self.heard = {}                                 # sign-in -> (person, time) of the last request of any kind
        self.used = {}  # session -> when somebody last pressed, typed or changed the page there
        self.under_way, self.waited_for = {}, set()     # person -> changes that have begun and are not finished / the owner waits for these
        self.version = 0                                # goes up with everything the owner does here
        self.owner_seen = 0                             # his last request of any kind
        self.key = secrets.token_bytes(32)              # see disguised()
        create_tables(self.db)
        self.forget_typed_names()
        lend(self.bus, lambda: self.clock())
        with changing(self.db):  # Interrupted by a restart. Nobody knows whether it happened, so it never happens a second time.
            self.db.execute("UPDATE operator_anfragen SET status='unklar',antwort=?,entschieden=? WHERE status='laeuft'",
                            ("Die Website wurde dabei neu gestartet. Bitte schau nach, ob es geklappt hat.", self.clock()))

    bus = property(lambda self: self.app["bus"])
    db = property(lambda self: self.app["bus"].db)
    store = property(lambda self: self.app["social"])

    def rows(self, query, *values):
        return [dict(row) for row in self.db.execute(query, values)]

    def write(self, query, *values):
        with self.db:
            return self.db.execute(query, values)

    # --- signing in --------------------------------------------------------------------------------------------------
    def disguised(self, text):
        """For counting tries: the same text gives the same signs, but nobody can read them. The key is only in memory, so not even somebody
        with a copy of the database can find out by trying whether a certain password was typed into the wrong field."""
        return hashlib.blake2b(text.encode(), key=self.key, digest_size=16).hexdigest()

    def forget_typed_names(self):
        """Up to now every name somebody typed when signing in was stored readable. What an earlier start has disguised counts for nobody any more, either.
        Tries at the own password ("konto|") contain nothing that was typed.

        Tries that had run out were taken out of the list, but their letters stayed in the file, and every backup copies them along. Only writing the
        whole file anew gets rid of them. Once is enough, unless an older version has been running again in between."""
        if self.rows("SELECT 1 FROM dashboard_attempts WHERE address NOT GLOB 'konto|*' AND address GLOB '*[^0-9a-f|]*' LIMIT 1"):
            self.set_switch("namen_entfernt", None)
        self.write("DELETE FROM dashboard_attempts WHERE address NOT GLOB 'konto|*'")
        if self.switch("namen_entfernt"):
            return
        try:
            self.db.execute("VACUUM")
            if not self.db.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()[0]:  # 1: somebody else is still reading the old file.
                self.set_switch("namen_entfernt", {})
        except sqlite3.Error as exc:  # Busy, or no room for the copy. The website starts anyway and tries again next time.
            print(f"Alte Anmeldeversuche noch nicht ganz entfernt ({type(exc).__name__}).", flush=True)

    # --- people ------------------------------------------------------------------------------------------------------
    def person(self, identity):
        """The account an action is meant for. The owner can never be it."""
        user = self.bus.auth.get(identity) if isinstance(identity, str) else None
        if not user:
            raise social_api.ApiError(404, "Dieses Konto gibt es nicht. Bitte lade die Seite neu.")
        if user["is_owner"]:
            raise schema.InputError("Das bist du selbst. Dein eigenes Konto kannst du hier nicht auswählen.")
        return user

    def name(self, identity, fallback=""):
        user = self.bus.auth.get(identity)
        if user:
            return clean(user["display_name"]).strip() or "Ohne Namen"
        if identity == CHAT:
            return CHAT_NAME
        if not fallback and identity.startswith("chat:"):
            found = self.db.execute("SELECT name FROM operator_verlauf WHERE person=? ORDER BY id DESC LIMIT 1", (identity,)).fetchone()
            fallback = found["name"] if found else ""
        return fallback or "Jemand"

    # --- limits --------------------------------------------------------------------------------------------------------
    def switch(self, name):
        row = self.db.execute("SELECT wert,zeit FROM operator_stand WHERE name=?", (name,)).fetchone()
        return {**json.loads(row["wert"]), "seit": row["zeit"]} if row else None

    def set_switch(self, name, value):
        if value is None:
            self.write("DELETE FROM operator_stand WHERE name=?", name)
        else:
            self.write("INSERT OR REPLACE INTO operator_stand VALUES (?,?,?)", name, packed(value), self.clock())

    def halted(self):
        """The emergency stop, as long as nobody has switched the two on again."""
        found = self.switch("notaus")
        if found and self.store.settings()["aktiv"]:  # The owner may also use the usual switch. Then it is over for good.
            self.set_switch("notaus", None)
            found = None
        return found

    def meant(self, parts=("settings", *ENTRIES, "regulars"), *, talk=None):
        """picture() of the live chat. During the emergency stop the two are only silent for now; what counts is how it was before, or `talk`."""
        result, stopped = picture(self.store, parts), self.halted()
        if stopped:
            result["settings"]["aktiv"] = stopped["vorher"] if talk is None else talk
        return result

    def limits(self, person):
        return {row["art"]: row for row in self.rows("SELECT * FROM operator_grenzen WHERE person=? AND (bis IS NULL OR bis>?)", person, self.clock())}

    def status(self, person):
        found = self.limits(person)
        result = {"art": "frei", "bis": None, "grund": "", "zustimmung": "zustimmung" in found}
        if "timeout" in found:
            result.update(art="timeout", bis=found["timeout"]["bis"], grund=found["timeout"]["grund"])
        elif self.switch("nur_ich"):
            result.update(art="zu")
        elif "eingefroren" in found:
            result.update(art="eingefroren", grund=found["eingefroren"]["grund"])
        return result

    def limit(self, person, kind, *, until=None, reason=""):
        self.write("INSERT OR REPLACE INTO operator_grenzen VALUES (?,?,?,?,?)", person, kind, until, reason, self.clock())

    def free(self, person, kind):
        return bool(self.write("DELETE FROM operator_grenzen WHERE person=? AND art=? AND (bis IS NULL OR bis>?)", person, kind, self.clock()).rowcount)

    def refusal(self, user, method, name):
        """The answer for somebody who may not do this right now, or None."""
        status = self.status(user["id"])
        kind = status["art"]
        if kind == "frei" or name in ALWAYS:
            return None
        lock = {key: status[key] for key in ("art", "bis", "grund")}
        if kind == "timeout":
            return refused(f"Du hast gerade Pause (Timeout). Sie dauert noch {schema.duration_text(max(1, round(status['bis'] - self.clock())))}.", sperre=lock)
        if kind == "zu":
            return refused("Die Website ist gerade geschlossen. Nur der Besitzer kann im Moment herein.", sperre=lock)
        if method in READING or name in FROZEN_OK:
            return None
        return refused("Du kannst gerade nur schauen, nichts ändern. Das hat der Besitzer so eingestellt.", sperre=lock)

    # --- lent rights ----------------------------------------------------------------------------------------------------
    def loans(self, person):
        result = {}
        for row in self.rows("SELECT * FROM operator_zeitrechte WHERE person=? AND bis>? ORDER BY bis,recht", person, self.clock()):
            entry = result.setdefault(row["gruppe"], {"id": row["gruppe"], "name": row["name"], "rechte": [], "bis": row["bis"]})
            entry["rechte"].append(row["recht"])
        return list(result.values())

    # --- presence ---------------------------------------------------------------------------------------------------------
    def room(self, person, limit, kind="blick", *, count=True):
        """Is there still room in this minute?"""
        now, times = time.monotonic(), self.reports.setdefault((person, kind), deque())
        while times and now - times[0] > 60:
            times.popleft()
        if len(times) >= limit:
            return False
        if count:
            times.append(now)
        return True

    def saw(self, session, person, data):
        """Only these fields, each with a short limit. Everything else in the report is dropped unread."""
        now = self.clock()
        page, title, device = page_id(data.get("seite")), short(data.get("titel"), 80), "handy" if data.get("geraet") == "handy" else "pc"
        clicks = [item for item in data.get("klicks", []) if isinstance(item, dict)][-20:] if isinstance(data.get("klicks"), list) else []
        times = [min(10**15, max(0, item["zeit"])) if type(item.get("zeit")) in (int, float) else 0 for item in clicks]
        new = [(person, now - min(60, max(0, (max(times) - when) / 1000)), "klick", short(item.get("text"), 80), self.spot(item.get("ziel")), page)
               for item, when in zip(clicks, times)]
        with changing(self.db):
            old = self.db.execute("SELECT * FROM operator_praesenz WHERE sitzung=? AND person=?", (session, person)).fetchone()
            moved = not old or old["seite"] != page or now - old["zuletzt"] > 10 * MINUTE
            if moved and page:
                new.append((person, now, "seite", title, "", page))
            if clicks or not old or old["seite"] != page or short(data.get("schreibt"), 60) not in ("", old["schreibt"]):
                self.used.pop(session, None)
                self.used[session] = now
                while len(self.used) > 500:
                    del self.used[next(iter(self.used))]
            self.db.execute("INSERT OR REPLACE INTO operator_praesenz VALUES (?,?,?,?,?,?,?,?,?,?)",
                            (session, person, page, title, device, int(data.get("sichtbar") is not False), short(data.get("schreibt"), 60), int(data.get("ungespeichert") is True), now if moved else old["seit"], now))
            if new:
                self.db.executemany("INSERT INTO operator_klicks(person,zeit,art,text,ziel,seite) VALUES (?,?,?,?,?,?)", new)
                self.db.execute("DELETE FROM operator_klicks WHERE person=? AND id<=(SELECT id FROM operator_klicks WHERE person=? ORDER BY id DESC LIMIT 1 OFFSET ?)", (person, person, CLICK_ROWS))
            self.db.execute("DELETE FROM operator_praesenz WHERE person=? AND sitzung NOT IN (SELECT sitzung FROM operator_praesenz WHERE person=? ORDER BY zuletzt DESC LIMIT 10)", (person, person))

    @staticmethod
    def spot(value):
        """The description of an element. A value of a field never belongs into it."""
        return re.sub(r"\[\s*value[^\]]*\]?", "", short(value, 160), flags=re.I)

    def about(self, person):
        """Somebody whose browser sends no reports is here all the same. The page is just not known then."""
        now = self.clock()
        self.heard = {key: value for key, value in self.heard.items() if now - value[1] < ONLINE_SECONDS}
        alive = {row[0] for row in self.db.execute("SELECT id FROM dashboard_sessions WHERE user_id=? AND expires>?", (person, now))}
        return [value[1] for key, value in self.heard.items() if value[0] == person and key in alive]

    def forget_session(self, session):
        self.heard.pop(session, None)
        self.used.pop(session, None)
        self.write("DELETE FROM operator_praesenz WHERE sitzung=?", session)

    def watching(self, person):
        return self.watched.get(person, 0) > self.clock()

    def look_at(self, person, seconds=WATCH_SECONDS):
        self.watched[person] = self.clock() + seconds

    def takt(self, person):
        """Watching begins with the next report. While the owner is here, that must not take a quarter of a minute."""
        return CLOSE if self.watching(person) else NEAR if self.clock() - self.owner_seen < OWNER_HERE else CALM

    # --- what lies on the screen of a person -------------------------------------------------------------------------------
    def send(self, person, kind, *, text="", sender="besitzer", page="", spot="", seconds=7 * DAY):
        identity, now = secrets.token_hex(8), self.clock()
        same_one = self.db.execute("SELECT id FROM operator_post WHERE person=? AND art=? AND text=? AND von=? AND seite=? AND ziel=? AND gelesen IS NULL AND zeit>?",
                                   (person, kind, text, sender, page, spot, now - SAME_AGAIN)).fetchone()
        if same_one:  # Pressed twice.
            return same_one["id"]
        self.write("INSERT INTO operator_post VALUES (?,?,?,?,?,?,?,?,?,NULL)", identity, person, kind, text, sender, page, spot, now, now + seconds)
        return identity

    def mail(self, person):
        names = {**schema.PERSONAS, "besitzer": self.name("owner")}
        return [{**{key: row[key] for key in ("id", "art", "text", "von", "seite", "ziel", "zeit")}, "name": names.get(row["von"], "")}
                for row in self.rows("SELECT * FROM operator_post WHERE person=? AND gelesen IS NULL AND bis>? ORDER BY zeit LIMIT 5", person, self.clock())]

    # --- locks ----------------------------------------------------------------------------------------------------------------
    def locks(self):
        """With the name of today. A lock whose thing is gone stays silent and counts again when the thing comes back."""
        result = []
        for row in self.rows("SELECT * FROM operator_schloesser ORDER BY zeit"):
            try:
                result.append({**row, "name": self.lock_target(row["was"], row["ziel"])})
            except schema.InputError:
                continue
        return result

    @staticmethod
    def lock_view(row):
        return {**{key: row[key] for key in ("id", "was", "ziel", "name", "grund", "zeit")}, "text": f"Der Besitzer hat {LOCK_THINGS[row['was']].format(n=row['name'])} gesperrt."}

    def lock_target(self, what, target):
        """The name of the thing. It has to exist."""
        parts = {"befehl": "commands", "link": "links", "automatisch": "timers"}
        if what in parts and isinstance(target, str):
            found = self.store.db.execute(f"SELECT data FROM {ENTRIES[parts[what]]} WHERE id=?", (target,)).fetchone()
            if found:
                return clean(called(parts[what], json.loads(found["data"])["name"], self.store.settings()["befehlszeichen"]))
        if what == "schutz" and isinstance(target, str) and target in schema.FILTERS:
            return schema.FILTERS[target][0]
        if what == "seite" and isinstance(target, str):
            if target in PAGES:
                return PAGES[target]
            raise schema.InputError("Auf dieser Seite kann man nichts ändern. Wenn jemand sie nicht sehen soll, nimm das Recht dafür weg.")
        raise schema.InputError("Das wurde nicht gefunden. Bitte lade die Seite neu.")

    def locked(self, order, note):
        """The lock that stands in the way, or None."""
        locks = self.locks()
        ways = touched(order, note) if locks else ()
        return next((row for row in locks if (row["was"], row["ziel"]) in ways or ("alle", row["was"]) in ways), None)

    # --- history ----------------------------------------------------------------------------------------------------------------
    def remember(self, person, note, *, agreed=False, about=""):
        """One line of the history. The same order twice, sent again by a bad connection, stays one line."""
        if not note:
            return None
        user = self.bus.auth.get(person) or {"display_name": "Jemand"}
        with changing(self.db):
            if note["auftrag"] and self.db.execute("SELECT 1 FROM operator_verlauf WHERE auftrag=?", (note["auftrag"],)).fetchone():
                return None
            return self.db.execute("INSERT INTO operator_verlauf(zeit,person,name,betrifft,art,vorgang,text,ziel,felder,daten,auftrag,zugestimmt) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                                   (self.clock(), person, user["display_name"], about or note.get("betrifft", ""), note["art"], note["vorgang"], note["satz"].done(), note["ziel"],
                                    packed(rows_shown(note["felder"])), packed(note["daten"]), note["auftrag"], int(agreed))).lastrowid

    def order_state(self, row):
        """Has the bot taken it over? An order that was refused never changed anything."""
        if not row["auftrag"]:
            return "fertig"
        if row["art"] == "discord":
            found = self.db.execute("SELECT status FROM dashboard_actions WHERE id=?", (row["auftrag"],)).fetchone()
            state = found["status"] if found else "done"
            return "wartet" if state in {"pending", "running"} else "fertig" if state in {"done", "unknown"} else "nicht_uebernommen"
        job = self.store.job(row["auftrag"])
        return "fertig" if not job or job["status"] == "done" else "nicht_uebernommen" if job["status"] == "error" else "wartet"

    def entry(self, row):
        state, about = self.order_state(row), row["betrifft"]
        changed, parts = row["daten"] != "[]", self.parts(row["id"]).values() if row["zurueck"] else ()
        back, failed = row["zurueck"] if all(part.back for part in parts) else None, [part.refusal for part in parts if part.refusal]
        reason = ("" if changed and not back and state != "nicht_uebernommen" else "Das ist schon zurückgenommen." if back else
                  "Der Bot hat das nie übernommen." if state == "nicht_uebernommen" else "Das ist sofort passiert und lässt sich nicht zurücknehmen.")
        what, _, target = row["ziel"].partition(":")
        return {"id": row["id"], "zeit": row["zeit"], "person": {"id": row["person"], "name": self.name(row["person"], row["name"])},
                "betrifft": {"id": about, "name": self.name(about)} if about else None, "art": row["art"], "vorgang": row["vorgang"], "text": row["text"], "felder": json.loads(row["felder"]),
                "schloss": {"was": what, "ziel": target} if target else None, "zugestimmt": bool(row["zugestimmt"]), "status": state,
                "rueckgaengig": {"moeglich": not reason, "grund": reason, "zeit": back, "hinweis": self.failure(failed[0], some=any(part.back for part in parts)) if failed and state != "nicht_uebernommen" else ""}}

    def parts(self, identity, without=()):
        """{part: Part} of this entry, as far as somebody has taken it back. A line of the history turns round what it took back, a line that takes back this
        one turns it round again, and so on. The newest one that the bot has not refused decides. The lines in `without` are treated as if they were not there."""
        turned, result = {identity: False}, {}  # line -> does it bring back what was before the entry?
        for link in self.rows(LINKS, identity):  # A line is always newer than what it takes back. Of several things the oldest is done last, so that one counts.
            line, old = link["durch"], result.get(link["weg"], Part(False))
            if line in turned:
                continue
            turned[line] = not turned[link["eintrag"]]
            if line in without:
                result[link["weg"]] = old
            elif link["status"] in TAKEN:
                result[link["weg"]] = Part(turned[line])
            else:
                result[link["weg"]] = Part(old.back, "" if old.back or not turned[line] else link["result"] or "{}")
        return result

    @staticmethod
    def failure(result, *, some):
        """Why an entry is not taken back although the owner wanted it."""
        said = short(json.loads(result).get("text"), 200)
        why = f" {said}" if said and not re.match(r"\d{3} ", said) else ""  # Discord's own errors are English and begin with a number.
        return ("Ein Teil davon ging nicht zurück." if some else "Das ging nicht zurück.") + (why or " Der Bot hat es nicht übernommen.")

    def history(self, *, person="", before=0, kind="", amount=50):
        query, values = "SELECT * FROM operator_verlauf WHERE 1=1", []
        who = (" AND (person GLOB 'chat:*' OR betrifft=? OR betrifft GLOB 'chat:*')", [person]) if person == CHAT else (" AND (person=? OR betrifft=?)", person and [person, person])
        for part, value in (who, (" AND id<?", before and [before]), (" AND art=?", kind and [kind])):
            if value:
                query, values = query + part, values + value
        found = self.rows(query + " ORDER BY id DESC LIMIT ?", *values, amount + 1)
        return [self.entry(row) for row in found[:amount]], len(found) > amount

    # --- taking back --------------------------------------------------------------------------------------------------------------
    def chosen(self, data):
        """The rows somebody wants to take back, newest first."""
        ids = data.get("ids")
        if ids is not None:
            if not isinstance(ids, list) or not 1 <= len(ids) <= 200 or any(type(item) is not int or not 0 < item < 2**62 for item in ids):
                raise schema.InputError("Bitte wähle aus, was zurückgenommen werden soll.")
            found = self.rows(f"SELECT * FROM operator_verlauf WHERE id IN ({','.join('?' * len(ids))}) ORDER BY id DESC", *ids)
            if len(found) != len(set(ids)):
                raise social_api.ApiError(404, "Diesen Eintrag gibt es nicht mehr. Bitte lade die Seite neu.")
            for row in found:
                state = self.entry(row)["rueckgaengig"]
                if not state["moeglich"]:
                    raise social_api.ApiError(409, state["grund"])
            return found
        person = CHAT if data.get("person") == CHAT else self.person(data.get("person"))["id"]
        query, who = "SELECT * FROM operator_verlauf WHERE daten!='[]' AND " + ("person GLOB 'chat:*'" if person == CHAT else "person=?"), [] if person == CHAT else [person]
        query += " AND (zurueck IS NULL OR id IN (SELECT eintrag FROM operator_zurueck))"
        # What a bot refused to take back is tried again with "everything since". Counted from the end it would stand in the way of everything older.
        there = lambda row: row["zurueck"] is None or any(not part.back and ("seit" in data or not part.refusal) for part in self.parts(row["id"]).values())
        if "seit" in data:
            since = data["seit"]
            if type(since) not in (int, float) or not 0 <= since < 1e12:
                raise schema.InputError("Bitte wähle aus, ab wann.")
            found = self.rows(f"{query} AND zeit>=? ORDER BY id DESC", *who, since)
        else:
            amount = schema.whole(data.get("anzahl", 1), "Wie viele", 1, 200)
            found = (dict(row) for row in self.db.execute(query + " ORDER BY id DESC", who))
        taken_over = (row for row in found if there(row) and self.order_state(row) != "nicht_uebernommen")
        found = list(taken_over if "seit" in data else islice(taken_over, amount))
        if not found:
            raise schema.InputError("Im Chat hat niemand etwas geändert, was man zurücknehmen kann." if person == CHAT else f"Von {self.name(person)} gibt es nichts zum Zurücknehmen.")
        return found

    def take_back(self, rows, owner, *, force=False, preview=False):
        """All or nothing, newest first. A value that was changed again since then stops everything, unless the owner insists. -> ids of the new lines"""
        problems, sites, store = [], {}, self.store
        already = self.ways_back(rows)
        steps = [(row, change) for row in rows for change in reversed(json.loads(row["daten"])) if way_of(change) not in already[row["id"]]]
        for row, change in steps:
            if change["wo"] == "discord":
                self._discord_back(row, change, sites, problems)
        self._check_sites(sites, problems)
        chat = [(row, change) for row, change in steps if change["wo"] != "discord"]
        changes, orders, resume = [], [], None
        try:
            with changing(store.db):
                if chat:
                    before = self.meant()
                    resume = self._chat_back(chat, before, problems)
                    changes = changes_between(before, self.meant(talk=resume))
                if problems and (not force or any(item.final for item in problems)):
                    raise Conflict(problems)
                if preview:
                    store.db.rollback()
                    return []
                if changes:
                    store._changed()
                for (bot, server), site in sites.items():  # Still inside: if the queue refuses, the chat stays as it was, too.
                    for part, patch in by_part(site["patch"]).items():
                        orders.append((f"{bot}:{server}:{part}", self._discord_order(bot, site, patch, owner)))
        except BaseException:
            for _, order in orders:
                self.write("UPDATE dashboard_actions SET status='cancelled',result=?,updated=? WHERE id=? AND status='pending'", packed({"text": "Zurückgenommen."}), self.clock(), order["auftrag"])
            raise
        if resume is not None:
            self.set_switch("notaus", {"vorher": resume})
        return self._write_down(rows, owner, changes, orders, already)

    def ways_back(self, rows):
        """{id: the parts of this entry that are taken back already}. What the bot refused does not count, nor what is just being undone itself."""
        undone = {row["id"] for row in rows}
        return {entry: {way for way, part in self.parts(entry, undone).items() if part.back} for entry in undone}

    def _write_down(self, rows, owner, changes, orders, already):
        """What was taken back is a change of its own, so it can be taken back as well. One line for each order: they may end differently."""
        authors = {(row["person"], row["name"]) for row in rows}
        people, chat = {self.name(*one) for one in authors}, all(person.startswith("chat:") for person, _ in authors)
        whose = f" von {people.pop()}" if len(people) == 1 else " aus dem Chat" if chat else ""
        thing, rest = (f"{len(rows)} Änderungen{whose}", "") if len(rows) > 1 else (f"eine Änderung{whose}", f": {rows[0]['text']}")
        about = "" if rows[0]["person"] == owner["id"] else CHAT if chat and len({person for person, _ in authors}) > 1 else rows[0]["person"]
        written, lines, sites = {}, [], [way.rpartition(":")[0] for way, _ in orders]
        for way, note in [(CHAT, social_note(changes, self.store.settings()["befehlszeichen"])), *orders]:
            site, _, part = way.rpartition(":")
            label = f" ({ALONE.get(part, 'übrige Einstellungen')})" if sites.count(site) > 1 else ""
            if note:
                written[way] = self.remember(owner["id"], {**note, "satz": Sentence(thing, "zurücknehmen", label + rest)}, about=about)
                lines += [written[way]] if written[way] and note["daten"] else []
        with changing(self.db):
            for row in rows:
                # Taking back a "taking back" brings the first change to life again, or the part of it that this line took: see parts().
                for way in {way_of(change) for change in json.loads(row["daten"])} - already[row["id"]]:
                    if written.get(way):
                        self.db.execute("INSERT INTO operator_zurueck VALUES (?,?,?)", (row["id"], written[way], way))
                    else:  # It was like before already. So there is no line, and what earlier ones did or could not do does not matter any more.
                        self.db.execute("DELETE FROM operator_zurueck WHERE eintrag=? AND weg=?", (row["id"], way))
                self.db.execute("UPDATE operator_verlauf SET zurueck=? WHERE id=?", (self.clock(), row["id"]))
        return lines

    def _chat_back(self, steps, before, problems):
        """Inside a transaction. -> see _save_settings()"""
        settings, patch = json.loads(packed(before["settings"])), {}
        entries, last, wanted = {part: dict(before[part]) for part in ENTRIES}, {}, []
        for row, change in steps:
            part = change["wo"]
            if part == "settings":
                path, now = change["pfad"], at(settings, change["pfad"])
                old, new = change.get("vorher", MISSING), change.get("nachher", MISSING)
                if old is MISSING:
                    old = at(schema.DEFAULT_SETTINGS, path)
                if now is MISSING or old is MISSING:
                    problems.append(Problem(row, "Diese Einstellung gibt es nicht mehr.", True))
                elif not same(now, old):
                    if not same(now, new):
                        problems.append(Problem(row, "Das wurde danach noch einmal geändert."))
                    put(settings, path, old)
                    put(patch, path, old)
            elif part == "regulars":
                platform, _, person = change["id"].partition(":")
                self.store.db.execute("UPDATE social_viewers SET regular=? WHERE platform=? AND user_id=?", (int(change["vorher"]), platform, person))
            else:
                self._entry_back(row, change, entries[part], problems)
                last.setdefault(change["id"], []).append(row)
                if part == "links" and (change["vorher"] or {}).get("main"):
                    wanted.append(change["id"])
        if any(change["wo"] == "links" for _, change in steps):
            self._one_main_link(entries["links"], wanted)
        if self._names_free(entries, before, last, problems):
            self._write_entries(before, entries)
        if not patch:
            return None
        try:
            return self._save_settings(schema.merge_settings(before["settings"], patch))
        except schema.InputError as exc:
            problems.append(Problem(steps[0][0], str(exc), True))
            return None

    @staticmethod
    def _names_free(entries, before, last, problems):
        """Somebody else may have taken a name in the meantime."""
        good = True
        for part in ("commands", "links"):
            taken = {}
            for identity, (data, _) in sorted(entries[part].items(), key=lambda item: item[0] in last):
                for name in dict.fromkeys([data["name"], *data.get("aliases", [])]):
                    if taken.setdefault(name, identity) != identity and (identity in last or taken[name] in last):
                        text = f"Den Namen „{name}“ benutzt jetzt ein anderer Eintrag. Benenne ihn zuerst um."
                        problems += [Problem(row, text, True) for row in last.get(identity) or last[taken[name]]]
                        good = False
        for part in ENTRIES:
            if len(entries[part]) > max(300, len(before[part])):
                problems.append(Problem(next(iter(last.values()))[-1], "Es gibt schon 300 Einträge. Lösche zuerst einen.", True))
        return good

    def _save_settings(self, settings):
        """Inside a transaction. During the emergency stop the two stay silent. -> whether they shall talk again after it, None without a stop."""
        stopped = bool(self.halted())
        self.store.db.execute("INSERT OR REPLACE INTO social_meta VALUES ('settings',?,?)", (packed({**settings, "aktiv": settings["aktiv"] and not stopped}), self.clock()))
        return settings["aktiv"] if stopped else None

    def _entry_back(self, row, change, now, problems):
        """`now` is {id: (data, counters)} of one part. Written only at the end, so two entries can also swap their names."""
        identity, old, new = change["id"], change["vorher"], change["nachher"]
        data, counters = now.get(identity, (None, change.get("zeile", {})))
        if old is None:
            if data is not None and data != new:
                problems.append(Problem(row, "Der Eintrag wurde danach noch geändert."))
            now.pop(identity, None)
            return
        result = old
        if data is None:
            if new is not None:
                problems.append(Problem(row, "Den Eintrag gibt es nicht mehr. Er wurde danach gelöscht."))
        elif new is None:
            if data != old:
                problems.append(Problem(row, "Den Eintrag gibt es schon wieder, aber anders."))
        else:
            fields = [key for key in dict.fromkeys([*old, *new]) if not same(old.get(key), new.get(key))]
            if any(not same(data.get(key), new.get(key)) and not same(data.get(key), old.get(key)) for key in fields):
                problems.append(Problem(row, "Das wurde danach noch einmal geändert."))
            result = {**data, **{key: old[key] for key in fields if key in old}}
        now[identity] = (result, counters)

    @staticmethod
    def _one_main_link(links, wanted):
        """"Mein Link" must always mean exactly one."""
        mains = [identity for identity, (data, _) in links.items() if data.get("main")]
        if len(mains) == 1 or not links:
            return
        chosen = next((identity for identity in reversed(wanted) if identity in mains), None) or min(mains or links, key=lambda identity: links[identity][1].get("created", 0))
        for identity, (data, counters) in links.items():
            links[identity] = ({**data, "main": identity == chosen}, counters)

    def _write_entries(self, before, after):
        """Inside a transaction. Every changed entry goes out first and comes back with the same id: so no order of names can be wrong."""
        now = self.clock()
        for part, table in ENTRIES.items():
            old = before[part]
            new = {key: entry if entry == old.get(key) else (completed(part, entry[0]), entry[1]) for key, entry in after[part].items()}
            changed = [key for key in dict.fromkeys([*old, *new]) if key not in old or key not in new or old[key][0] != new[key][0]]
            self.store.db.executemany(f"DELETE FROM {table} WHERE id=?", [(key,) for key in changed])
            for key in changed:
                if key in new:
                    data, counters = new[key]
                    values = {"id": key, **({"name": data["name"]} if part != "timers" else {}), "data": packed(data), "created": now, **counters, "updated": now}
                    self.store.db.execute(f"INSERT INTO {table}({','.join(values)}) VALUES ({','.join('?' * len(values))})", tuple(values.values()))

    def _discord_back(self, row, change, sites, problems):
        bot, server, path = change["bot"], change["server"], change["pfad"]
        site = sites.get((bot, server))
        if site is None:
            entry = next(item for item in social_api.web_server().known_bots(self.bus) if item["bot"] == bot)
            place = next((item for item in entry["guilds"] if str(item["id"]) == server and not item.get("example")), None)
            settings = wire(offline_state.effective_settings(bot, place)) if place else {}
            site = sites[bot, server] = {"place": place, "before": json.loads(packed(settings)), "settings": settings, "patch": {}, "rows": []}
        if not site["place"]:
            problems.append(Problem(row, "Dieser Discord-Server ist gerade nicht bekannt.", True))
            return
        now, old = at(site["settings"], path), change.get("vorher", MISSING)
        if old is MISSING:
            old = self._neutral(path, site["settings"])
        if old is MISSING:
            problems.append(Problem(row, "Vorher gab es das noch nicht. Stell es bitte auf der Seite selbst zurück.", True))
        elif not same(now, old):
            if not same(now, change.get("nachher", MISSING)):
                problems.append(Problem(row, "Das wurde danach noch einmal geändert."))
            put(site["settings"], path, old)
            put(site["patch"], path, old)
            site["rows"].append((row, path, old))

    @staticmethod
    def _neutral(path, settings):
        """The bots only add to their settings and never forget a key. So something new goes back to what means "nothing special"."""
        if path[0] == "channels":
            return None
        if path[0] == "links":
            return ""
        if path[0] == "history_scan_overrides":
            return settings.get("history_scan_limit", 50)
        if path[0] == "embed_templates":
            try:
                from botapp.presentation import template_defaults
                return at(template_defaults(path[1], settings), path[2:])
            except (ImportError, KeyError):
                return MISSING
        return SCHEMA.get(path[0], {}).get("default", MISSING) if len(path) == 1 else MISSING

    def _check_sites(self, sites, problems):
        for key, site in list(sites.items()):
            if site["patch"]:
                site["patch"] = self._needed(key, site)
            if not site["place"] or not site["patch"]:
                del sites[key]
                continue
            for part, patch in by_part(site["patch"]).items():
                wrong = self._refused_by(key[0], site["place"], patch)
                if not wrong:
                    continue
                found, mine = [], [item for item in site["rows"] if part_of(item[1]) == part]
                for row, path, old in mine:  # For example a value that is not allowed any more. The rest of the server may still go back.
                    put(alone := {}, path, old)
                    text = self._refused_by(key[0], site["place"], alone)
                    if text:
                        found.append(Problem(row, text, True))
                problems += found or [Problem(row, wrong, True) for row, *_ in mine]

    def _needed(self, key, site):
        """Somebody switched a thing over and back again: then there is nothing to do, and a channel that is gone by now must not stop the others.
        Only while an order for it is still on its way, nobody knows yet how it ends."""
        waiting = [json.loads(row["payload"])["patch"] for row in self.rows("SELECT payload FROM dashboard_actions WHERE bot=? AND guild=? AND kind='settings' AND status IN ('pending','running')", *key)]
        patch = {}
        for _, path, _ in site["rows"]:
            value = at(site["settings"], path)
            if value is not MISSING and (not same(at(site["before"], path), value) or any(at(other, path) is not MISSING for other in waiting)):
                put(patch, path, json.loads(packed(value)))
        return patch

    @staticmethod
    def _refused_by(bot, place, patch):
        try:
            offline_state.check_settings(bot, place, patch)
        except ValueError as exc:
            return social_api.web_server().readable(exc)
        return ""

    def _discord_order(self, bot, site, patch, owner):
        job = self.bus.enqueue(bot, str(site["place"]["id"]), "settings", {"patch": patch}, secrets.token_urlsafe(24), actor_id=owner["id"], actor_version=owner["auth_version"])
        return discord_note(bot, site["place"], site["before"], wire(merge(site["before"], patch)), job) or {"auftrag": job, "art": "discord", "vorgang": "geaendert", "ziel": "", "felder": [], "daten": []}

    # --- save points -----------------------------------------------------------------------------------------------------------------
    def save(self, name, kind, *, keep=""):
        """Everything of the live chat area as it is now. Twenty are kept: automatic ones go first, and never the one in `keep` that is just being loaded."""
        state = self.meant(("settings", *ENTRIES))
        core = {"settings": state["settings"], **{part: {key: entry[0] for key, entry in state[part].items()} for part in ENTRIES}}
        mark = hashlib.sha256(json.dumps(core, sort_keys=True).encode()).hexdigest()
        identity, now = secrets.token_hex(8), self.clock()
        amount = {"befehle": len(state["commands"]), "links": len(state["links"]), "automatisch": len(state["timers"])}
        with changing(self.db):
            last = self.db.execute("SELECT id,name,art,abdruck FROM operator_speicher ORDER BY zeit DESC,rowid DESC LIMIT 1").fetchone()
            if last and last["abdruck"] == mark and (kind == "taeglich" or (last["art"], last["name"]) == (kind, name)):
                return None if kind == "taeglich" else last["id"]  # A day without a change, or pressed twice: it would only push an older one out.
            self.db.execute("INSERT INTO operator_speicher VALUES (?,?,?,?,?,?,?)", (identity, name, kind, now, packed(state), packed(amount), mark))
            self.db.execute("""DELETE FROM operator_speicher WHERE id IN (SELECT id FROM operator_speicher WHERE id NOT IN (?,?)
                ORDER BY art='hand',zeit,rowid LIMIT MAX(0,(SELECT COUNT(*) FROM operator_speicher)-?))""", (identity, keep, SAVES_KEEP))
        return identity

    def saves(self):
        return [{**row, "anzahl": json.loads(row["anzahl"])} for row in self.rows("SELECT id,name,art,zeit,anzahl FROM operator_speicher ORDER BY zeit DESC,rowid DESC")]

    def load(self, identity, *, preview=False):
        """Back to a save point, in one step. Entries keep their ids and their counters. -> (name, what is different now)"""
        row = self.db.execute("SELECT * FROM operator_speicher WHERE id=?", (identity,)).fetchone() if isinstance(identity, str) else None
        if not row:
            raise social_api.ApiError(404, "Diesen Speicherpunkt gibt es nicht mehr. Bitte lade die Seite neu.")
        saved, store = json.loads(row["inhalt"]), self.store
        with changing(store.db) as db:
            before = self.meant(("settings", *ENTRIES))
            resume = self._save_settings(schema.complete_settings(saved["settings"]))
            self._write_entries(before, {part: {key: (data, before[part][key][1] if key in before[part] else counters) for key, (data, counters) in saved[part].items()} for part in ENTRIES})
            changes = changes_between(before, self.meant(("settings", *ENTRIES), talk=resume))
            if preview or not changes:
                db.rollback()
            else:
                store._changed()
        if resume is not None and not preview:
            self.set_switch("notaus", {"vorher": resume})
        return row["name"], changes

    # --- orders that are still waiting --------------------------------------------------------------------------------------------------
    def stop_orders(self, person, *, everything=True):
        """Nothing this person has ordered is carried out any more. -> how many orders that were.

        The number of the account goes up together with its sign-ins: the person stays signed in, but every bot, also an older one, refuses an
        order it has already taken, because it compares that number again right before it acts."""
        text, now = packed({"text": "Nicht ausgeführt: Der Besitzer hat dieses Konto gerade angehalten."}), self.clock()
        with changing(self.db):
            stopped = self.db.execute("UPDATE dashboard_actions SET status='cancelled',result=?,updated=? WHERE actor_id=? AND status='pending'" + ("" if everything else " AND kind!='settings'"),
                                      (text, now, person)).rowcount
            jobs = [row[0] for row in self.db.execute("SELECT auftrag FROM operator_verlauf WHERE person=? AND auftrag!='' AND art IN ('chat','konto') AND zeit>?", (person, now - 15 * MINUTE))]
            if everything:
                version = self.db.execute("SELECT auth_version FROM dashboard_users WHERE id=?", (person,)).fetchone()[0]
                self.db.execute("UPDATE dashboard_users SET auth_version=auth_version+1 WHERE id=?", (person,))
                self.db.execute("UPDATE dashboard_sessions SET user_version=? WHERE user_id=? AND user_version=?", (version + 1, person, version))
        with changing(self.store.db) as db:
            for job in jobs:
                stopped += db.execute("UPDATE social_jobs SET status='error',result=?,updated=? WHERE id=? AND status='pending'", (text, now, job)).rowcount
        return stopped

    async def settled(self, person):
        """Changes that began before the owner pressed the button are finished first. So nothing can arrive after the answer to the owner."""
        until = time.monotonic() + SETTLE_SECONDS
        self.waited_for.add(person)
        try:
            while self.under_way.get(person) and time.monotonic() < until:
                await asyncio.sleep(.02)
        finally:
            self.waited_for.discard(person)

    # --- stage: trying a request out without any effect ------------------------------------------------------------------------------------
    def sign_in(self, bus, person, seconds=60):
        user, token = bus.auth.get(person), secrets.token_urlsafe(32)
        with bus.db:
            bus.db.execute("INSERT INTO dashboard_sessions(id,csrf,expires,user_id,user_version) VALUES (?,?,?,?,?)",
                           (hashlib.sha256(token.encode()).hexdigest(), secrets.token_urlsafe(8), time.time() + seconds, person, user["auth_version"]))
        return token

    @contextlib.contextmanager
    def stage(self, person):
        """The whole website with copies of both databases in memory, seen by this person. Nothing done here leaves it."""
        bus, store = ControlBus(":memory:"), SocialStore(":memory:", clock=self.store.clock)
        try:
            create_tables(bus.db)
            with bus.db:
                for table, where, values in (("dashboard_meta", "", ()), ("dashboard_users", "", ()), ("dashboard_snapshots", "", ()), ("operator_zeitrechte", "", ()),
                                             ("dashboard_actions", " WHERE status IN ('pending','running') OR updated>?", (time.time() - 3600,))):
                    for row in self.db.execute(f"SELECT * FROM {table}{where}", values):
                        bus.db.execute(f"INSERT OR REPLACE INTO {table}({','.join(row.keys())}) VALUES ({','.join('?' * len(row))})", tuple(row))
            self.store.db.backup(store.db)
            lend(bus, lambda: self.clock())
            app = ChainMap({"bus": bus, "social": store, "vault": QuietVault(self.app["vault"]), "probe": {}, "probe_used": {}}, self.app)
            yield app, self.sign_in(bus, person)
        finally:
            store.close()
            bus.close()

    async def trial(self, order, person):
        """(status, answer, note): what would happen, checked by the page itself."""
        with self.stage(person) as (app, token):
            look = Look(app, order)
            status, answer = await answered(order.handler, Replay(order, app, token))
            return status, answer, look.note(answer) if status < 400 else None

    # --- asking first -------------------------------------------------------------------------------------------------------------------------
    def requests(self, person=None, *, recent=False):
        query, values = "SELECT * FROM operator_anfragen WHERE (status IN ('offen','laeuft')" + (" OR entschieden>?)" if recent else ")"), [self.clock() - 10 * MINUTE] if recent else []
        if person:
            query, values = query + " AND person=?", [*values, person]
        return self.rows(query + " ORDER BY zeit", *values)

    def ask(self, order, person, note):
        """Store a checked request. Pressing twice asks once."""
        meant = lambda data: {key: value for key, value in data.items() if key != "request_key"}  # The page makes a new one for each press.
        with changing(self.db):
            waiting = self.db.execute("SELECT id,text,inhalt FROM operator_anfragen WHERE person=? AND status='offen' AND methode=? AND pfad=?", (person, order.method, order.path)).fetchall()
            old = next((row for row in waiting if meant(json.loads(row["inhalt"])) == meant(order.data)), None)
            if not old:
                if self.db.execute("SELECT COUNT(*) FROM operator_anfragen WHERE person=? AND status='offen'", (person,)).fetchone()[0] >= OPEN_REQUESTS:
                    return refused("Es warten schon sehr viele Änderungen auf ein Ja. Bitte warte, bis der Besitzer sie angesehen hat.", 429)
                identity = secrets.token_hex(8)
                self.db.execute("INSERT INTO operator_anfragen(id,person,zeit,methode,pfad,inhalt,text,felder,stand) VALUES (?,?,?,?,?,?,?,?,?)",
                                (identity, person, self.clock(), order.method, order.path, packed(order.data), note["satz"].wish(), packed(rows_shown(note["felder"])), self.basis(note)))
        return web.json_response({"wartet": True, "anfrage": old["id"] if old else identity, "text": old["text"] if old else note["satz"].wish()}, status=202)

    @staticmethod
    def basis(note):
        """What the change starts from. If this is different later, the owner is asked once more."""
        return hashlib.sha256(json.dumps([[change.get(key) for key in ("wo", "pfad", "vorher")] + ([change["id"]] if change.get("vorher") is not None and "id" in change else [])
                                          for change in note["daten"]], sort_keys=True).encode()).hexdigest()

    def request_view(self, row):
        return {"id": row["id"], "zeit": row["zeit"], "person": {"id": row["person"], "name": self.name(row["person"])}, "text": row["text"], "felder": json.loads(row["felder"]),
                "status": "offen" if row["status"] == "laeuft" else row["status"], "antwort": row["antwort"]}

    def close_request(self, identity, status, answer=""):
        self.write("UPDATE operator_anfragen SET status=?,antwort=?,entschieden=? WHERE id=?", status, answer[:400], None if status == "offen" else self.clock(), identity)

    def refuse_all(self, person):
        """One single step, so each request gets exactly one answer: this one or the one somebody is giving at the same moment. -> (ids, how many are being answered)"""
        with changing(self.db):
            waiting = self.db.execute("SELECT id,status FROM operator_anfragen WHERE person=? AND status IN ('offen','laeuft') ORDER BY zeit", (person,)).fetchall()
            self.db.execute("UPDATE operator_anfragen SET status='nein',antwort='',entschieden=? WHERE person=? AND status='offen'", (self.clock(), person))
        return [row["id"] for row in waiting if row["status"] == "offen"], sum(row["status"] == "laeuft" for row in waiting)

    async def decide(self, identity, yes, force=False):
        """Exactly once: only the first answer gets past the first line."""
        if not self.write("UPDATE operator_anfragen SET status='laeuft',entschieden=? WHERE id=? AND status='offen'", self.clock(), identity).rowcount:
            raise social_api.ApiError(409, "Das ist schon entschieden. Bitte lade die Seite neu.")
        row = self.rows("SELECT * FROM operator_anfragen WHERE id=?", identity)[0]
        status, answer = "unklar", "Dabei ist etwas schiefgelaufen. Bitte schau nach, ob es geklappt hat."
        try:
            if not yes:
                status, answer = "nein", ""
                return web.json_response({"ok": True, "text": "Abgelehnt. Es bleibt, wie es war."})
            user, order = self.bus.auth.get(row["person"]), await resolved(self.app, row["methode"], row["pfad"], row["inhalt"].encode())
            if not user or not user["enabled"] or not order:
                status, answer = "geht_nicht", "Das Konto ist gesperrt." if order else "Diese Seite gibt es nicht mehr."
                raise social_api.ApiError(409, f"Das geht nicht mehr. {answer}")
            if self.halted() and (order.name == "/api/social/actions"):
                status, answer = "offen", ""
                raise social_api.ApiError(409, "Gerade ist alles angehalten (Not-Aus). Beende ihn zuerst, dann kannst du Ja sagen.")
            code, said, note = await self.trial(order, user["id"])
            if code == 503:  # Nothing has happened yet, so it can be tried again.
                status, answer = "offen", ""
                raise social_api.ApiError(503, said["error"])
            if code >= 400:
                status, answer = "geht_nicht", f"{user['display_name']} darf das nicht mehr." if code == 403 else said.get("error", "")
                raise social_api.ApiError(409, f"Das passt nicht mehr. {answer}")
            if note and self.basis(note) != row["stand"] and not force:
                status, answer = "offen", ""
                return refused("Das wurde inzwischen geändert. Willst du es trotzdem übernehmen?", 409, konflikt=True, felder=note["felder"])
            token = self.sign_in(self.bus, user["id"])
            try:
                look = Look(self.app, order)
                code, said = await answered(order.handler, Replay(order, self.app, token))
                self.quietly(lambda: self.write_down(user["id"], order, look, said if code < 400 else {}, code < 400, agreed=True))
            finally:
                self.write("DELETE FROM dashboard_sessions WHERE id=?", hashlib.sha256(token.encode()).hexdigest())
            if code != 503:  # Otherwise it stays unclear: a part may already have been saved.
                status, answer = ("ja", "") if code < 400 else ("geht_nicht", said.get("error", ""))
            if code >= 400:
                raise social_api.ApiError(409, f"Das passt nicht mehr. {answer}" if code != 503 else answer)
            return web.json_response({"ok": True, "text": f"Erledigt: {self.name(user['id'])} {row['text'].replace('möchte', 'wollte', 1)}."})
        finally:
            self.close_request(identity, status, answer)

    # --- every change of everybody ----------------------------------------------------------------------------------------------------------------
    async def examine(self, order, user):
        """The answer that keeps this change from happening, or None. Trying it out may take a moment; if the owner did something meanwhile, all of it counts from the beginning."""
        version, blocked = self.version, self.refusal(user, order.method, order.name)
        if blocked:
            return blocked
        asking, halted, locks = "zustimmung" in self.limits(user["id"]), self.halted(), self.locks()
        if halted and order.name == "/api/social/actions":
            return refused("Der Besitzer hat gerade alles angehalten (Not-Aus). Bitte warte kurz.", notaus=True)
        if asking and (order.name in WITH_SECRETS or has_secret(order.data)):
            return refused("Das kann gerade nur der Besitzer machen. Hier geht es um Zugangsdaten, und die werden nicht zwischengespeichert.", geheim=True)
        note, chat = None, order.name.startswith("/api/social/")
        if order.name not in STAGED | WITH_SECRETS and (asking or (locks or halted) and chat):
            return refused("Das kann gerade nur der Besitzer machen.")
        if asking or (locks or halted) and chat and order.name in COMPARED:
            self.room(user["id"], CHANGES_PER_MINUTE, "aendern")
            status, answer, note = await self.trial(order, user["id"])
            if version != self.version:
                return await self.examine(order, user)
            if status >= 400:
                return web.json_response(answer, status=status)
        lock = self.locked(order, note)
        if lock and not sees_lock(user, lock):
            return refused("Das ist gesperrt. Nur der Besitzer kann das ändern.", schloss={**self.lock_view(lock), "name": "", "grund": "", "text": "Der Besitzer hat etwas gesperrt."})
        if lock:
            words = LOCK_WORDS[lock["was"]].format(n=lock["name"])
            return refused(f"{words[0].upper()}{words[1:]} ist gesperrt. Nur der Besitzer kann das ändern.", schloss=self.lock_view(lock))
        if halted and note and any(change["wo"] == "settings" and change["pfad"] == ["aktiv"] and change.get("nachher") for change in note["daten"]):
            return refused("Der Besitzer hat Jarvis und Ultron angehalten (Not-Aus). Nur er kann sie wieder einschalten.", notaus=True)
        return self.ask(order, user["id"], note) if asking and note else None  # Without a difference there is nothing to ask about.

    async def change(self, request, handler, user):
        owner = user["is_owner"]
        # Counted is what goes through or has to be tried out first. Otherwise the history could be filled until nobody finds anything in it.
        if not owner and not self.room(user["id"], CHANGES_PER_MINUTE, "aendern", count=False):
            return refused("Das waren sehr viele Änderungen auf einmal. Bitte warte eine Minute.", 429)
        order = await read_order(request)
        if not owner:
            if not social_api.web_server().session(request):  # Sending may have taken a while.
                raise AuthorizationError("Bitte melde dich neu an.")
            stopped = await self.examine(order, user)
            if stopped:
                return stopped
        # From here to the first line of the page nothing else can run, so what was just checked still holds.
        person = user["id"]
        self.under_way[person] = self.under_way.get(person, 0) + 1
        response = None
        look = self.quietly(Look, self.app, order)
        try:
            response = await handler(request)
            return response
        finally:
            good = response is not None and response.status < 400
            if good and not owner:
                self.room(person, CHANGES_PER_MINUTE, "aendern")
            self.quietly(self.write_down, person, order, look, content(response) if good else {}, good)
            self.quietly(self.halted if owner else self.too_late, *([] if owner else [person]))
            self.under_way[person] -= 1
            if not self.under_way[person]:
                del self.under_way[person]

    def write_down(self, person, order, look, answer, good, *, agreed=False):
        try:
            note = look.note(answer)
        except Exception as exc:
            social_api.note(exc)
            note = Look.unknown(order, answer) if good else None
        self.remember(person, note, agreed=agreed)

    def too_late(self, person):
        """A change that came in time but took longer than the owner could wait: what it ordered is stopped on arrival."""
        if person not in self.waited_for and self.status(person)["art"] == "timeout":
            self.stop_orders(person)

    @staticmethod
    def quietly(work, *args):
        """The history is an extra. A fault in it must never spoil a change that has already been saved."""
        try:
            return work(*args)
        except Exception as exc:
            social_api.note(exc)
            return None

    # --- cleaning up ---------------------------------------------------------------------------------------------------------------------------------
    def tidy(self):
        now = self.clock()
        with changing(self.db) as db:
            for query, value in (("DELETE FROM operator_grenzen WHERE bis<?", now - DAY), ("DELETE FROM operator_zeitrechte WHERE bis<?", now - DAY),
                                 ("DELETE FROM operator_praesenz WHERE zuletzt<?", now - HISTORY_KEEP), ("DELETE FROM operator_klicks WHERE zeit<?", now - CLICKS_KEEP),
                                 ("DELETE FROM operator_post WHERE bis<?", now - 7 * DAY), ("DELETE FROM operator_verlauf WHERE zeit<?", now - HISTORY_KEEP),
                                 ("DELETE FROM operator_anfragen WHERE entschieden<?", now - HISTORY_KEEP)):
                db.execute(query, (value,))
            db.execute("DELETE FROM operator_zurueck WHERE eintrag NOT IN (SELECT id FROM operator_verlauf)")
            for person, _ in db.execute("SELECT person,COUNT(*) FROM operator_verlauf GROUP BY person HAVING COUNT(*)>?", (HISTORY_ROWS,)).fetchall():
                db.execute("DELETE FROM operator_verlauf WHERE person=? AND id<=(SELECT id FROM operator_verlauf WHERE person=? ORDER BY id DESC LIMIT 1 OFFSET ?)", (person, person, HISTORY_ROWS))
        self.heard = {key: value for key, value in self.heard.items() if now - value[1] < ONLINE_SECONDS}

    def daily(self):
        today = time.strftime("%Y-%m-%d", time.localtime(self.clock()))
        last = self.db.execute("SELECT MAX(zeit) FROM operator_speicher WHERE art='taeglich'").fetchone()[0]
        if not last or time.strftime("%Y-%m-%d", time.localtime(last)) != today:
            self.save(f"Automatisch am {time.strftime('%d.%m.%Y', time.localtime(self.clock()))}", "taeglich")


def has_secret(value):
    if isinstance(value, dict):
        return any(SECRET_NAME.search(str(key)) or has_secret(item) for key, item in value.items())
    return isinstance(value, list) and any(has_secret(item) for item in value)


# --- the guard inside the guard ----------------------------------------------------------------------------------------
@web.middleware
async def watch(request, handler):
    """Runs after sign-in, address and origin have been checked. Every request of every page goes through here."""
    if not request.path.startswith("/api/"):
        return await handler(request)
    server, name = social_api.web_server(), address(request)
    auth = server.session(request)
    if not auth:
        return await handler(request)  # Only the addresses that are open to everybody get this far.
    operator, user, session = request.app["operator"], auth["user"], auth["id"]
    if user["is_owner"]:
        operator.owner_seen = operator.clock()
    if request.path.startswith("/api/operator") or name.startswith("/api/operator"):
        return await handler(request) if user["is_owner"] else refused(NEVER_HERE, 403)
    changes = request.method not in READING and name not in HARMLESS
    if request.method not in READING and name not in ALWAYS and "X-Ansicht" in request.headers:
        return refused("Du schaust dir gerade nur an, was jemand anderes sieht. Beende das zuerst.")
    if not user["is_owner"]:
        operator.heard[session] = (user["id"], operator.clock())
        blocked = operator.refusal(user, request.method, name)
        if blocked:
            return blocked
    with stored_rights() if name.startswith("/api/users") else contextlib.nullcontext():
        try:
            if changes:
                return await operator.change(request, handler, user)
            if request.method not in READING and not user["is_owner"]:
                await request.read()  # Whoever is slow at sending must not use the time from before.
                blocked = operator.refusal(user, request.method, name)
                if blocked:
                    return blocked
            response = await handler(request)
        except social_api.ApiError as exc:
            return refused(exc.text, exc.status)
    if name == "/api/logout":
        operator.forget_session(session)
    return response


# --- what every account may ask -----------------------------------------------------------------------------------------
def signed_in(request):
    auth = social_api.web_server().session(request)
    if not auth:
        raise AuthorizationError("Bitte melde dich neu an.")
    return auth


@social_api.route
async def report(request):
    auth, operator = signed_in(request), request.app["operator"]
    data, person = await social_api.read_json(request), auth["user"]["id"]
    now = operator.clock()
    if auth["user"]["is_owner"]:
        return web.json_response({"status": {"art": "frei", "bis": None, "grund": "", "zustimmung": False}, "zuschauer": False, "post": [], "schloesser": [], "anfragen": [], "rechte_zeit": [],
                                  "rechte_stand": "", "takt": CALM, "zeit": now, "besitzer": True, "offen": len(operator.requests())})
    if not operator.room(person, REPORTS_PER_MINUTE):
        return web.json_response({"error": "Das waren zu viele Meldungen auf einmal. Bitte lade die Seite neu.", "takt": CALM}, status=429)
    operator.saw(auth["id"], person, data)
    watched, user = operator.watching(person), operator.bus.auth.get(person)
    return web.json_response({
        "status": operator.status(person), "zuschauer": watched, "post": operator.mail(person), "schloesser": [operator.lock_view(row) for row in operator.locks() if sees_lock(user, row)],
        "anfragen": [{key: value for key, value in operator.request_view(row).items() if key in {"id", "text", "status", "antwort", "zeit"}} for row in operator.requests(person, recent=True)],
        "rechte_zeit": [{"name": entry["name"], "bis": entry["bis"]} for entry in operator.loans(person)],
        "besitzer": operator.name("owner"), "rechte_stand": hashlib.sha256(",".join(user["permissions"]).encode()).hexdigest()[:12], "takt": operator.takt(person), "zeit": now})


@social_api.route
async def read_mail(request):
    auth, operator = signed_in(request), request.app["operator"]
    identity = (await social_api.read_json(request)).get("id")
    if not isinstance(identity, str):
        raise schema.InputError("Diese Nachricht gibt es nicht.")
    operator.write("UPDATE operator_post SET gelesen=? WHERE id=? AND person=? AND gelesen IS NULL", operator.clock(), identity, auth["user"]["id"])
    return web.json_response({"ok": True})


# --- what only the owner may ask -----------------------------------------------------------------------------------------
def owner_only(handler):
    """The middleware has already refused everybody else. This stays shut even if somebody takes the middleware out."""
    @social_api.route
    async def wrapped(request):
        user = signed_in(request)["user"]
        if not user["is_owner"]:
            return refused(NEVER_HERE, 403)
        return await handler(request, request.app["operator"], user)
    return wrapped


def click_view(row):
    return {key: row[key] for key in ("id", "zeit", "art", "text", "ziel", "seite")}


def person_view(operator, user):
    person, now = user["id"], operator.clock()
    devices = operator.rows("SELECT p.* FROM operator_praesenz p JOIN dashboard_sessions s ON s.id=p.sitzung WHERE p.person=? AND s.expires>? ORDER BY p.sichtbar DESC,p.zuletzt DESC", person, now)
    here = [row for row in devices if now - row["zuletzt"] < ONLINE_SECONDS]
    # Phone and PC open at once: the one in use counts, not the one that happened to report last.
    here.sort(key=lambda row: (row["sichtbar"], operator.used.get(row["sitzung"], 0), row["zuletzt"]), reverse=True)
    last = operator.db.execute("SELECT MAX(zuletzt) FROM operator_praesenz WHERE person=?", (person,)).fetchone()[0]
    heard = operator.about(person)
    last = max([last or 0, *heard]) or None
    first = here[0] if here else {"seite": "", "titel": "", "seit": None, "geraet": "", "sichtbar": 0, "schreibt": "", "ungespeichert": 0}
    change = operator.rows("SELECT * FROM operator_verlauf WHERE person=? ORDER BY id DESC LIMIT 1", person)
    return {
        "id": person, "name": operator.name(person), "username": user["username"], "aktiv": user["enabled"], "online": bool(here or heard), "zuletzt": last,
        **{key: first[key] for key in ("seite", "titel", "seit", "geraet", "schreibt")}, "sichtbar": bool(first["sichtbar"]), "ungespeichert": bool(first["ungespeichert"]), "geraete": len(here),
        "status": operator.status(person), "zugeschaut": operator.watching(person),
        "klicks": [click_view(row) for row in operator.rows("SELECT * FROM operator_klicks WHERE person=? ORDER BY id DESC LIMIT 5", person)],
        "letzte_aenderung": operator.entry(change[0]) if change else None,
        "offen": operator.db.execute("SELECT COUNT(*) FROM operator_anfragen WHERE person=? AND status='offen'", (person,)).fetchone()[0],
        "wartend": operator.db.execute("SELECT COUNT(*) FROM dashboard_actions WHERE actor_id=? AND status='pending'", (person,)).fetchone()[0],
        "rechte_zeit": operator.loans(person),
        "post": operator.rows("SELECT id,art,text,zeit,gelesen FROM operator_post WHERE person=? ORDER BY zeit DESC LIMIT 5", person)}


@owner_only
async def overview(request, operator, owner):
    people = [operator.bus.auth.get(row["id"]) for row in operator.rows("SELECT id FROM dashboard_users WHERE is_owner=0 ORDER BY display_name COLLATE NOCASE")]
    stop, alone = operator.halted(), operator.switch("nur_ich")
    chat = operator.rows("SELECT * FROM operator_verlauf WHERE person GLOB 'chat:*' ORDER BY id DESC LIMIT 1")
    return web.json_response({
        "zeit": operator.clock(), "personen": [person_view(operator, user) for user in people], "anfragen": [operator.request_view(row) for row in operator.requests()],
        "schloesser": [operator.lock_view(row) for row in operator.locks()], "speicherpunkte": operator.saves(),
        "chat": {"id": CHAT, "name": CHAT_NAME, "letzte_aenderung": operator.entry(chat[0]) if chat else None},
        "schalter": {"notaus": {"an": bool(stop), "seit": stop["seit"] if stop else None}, "nur_ich": {"an": bool(alone), "seit": alone["seit"] if alone else None}}})


def number_from(request, name, default=0):
    value = request.query.get(name) or str(default)
    if not re.fullmatch(r"[0-9]{1,15}", value):
        raise schema.InputError("Das konnte nicht geladen werden. Bitte lade die Seite neu.")
    return int(value)


@owner_only
async def live(request, operator, owner):
    after, wanted = number_from(request, "nach"), request.query.get("person")
    if not wanted:
        return web.json_response({"person": None, "klicks": [], "nach": after, "zeit": operator.clock()})
    user = operator.person(wanted)
    operator.look_at(user["id"])
    if after:
        found = operator.rows("SELECT * FROM operator_klicks WHERE person=? AND id>? ORDER BY id LIMIT 200", user["id"], after)
    else:
        found = operator.rows("SELECT * FROM operator_klicks WHERE person=? ORDER BY id DESC LIMIT 30", user["id"])[::-1]
    return web.json_response({"person": person_view(operator, user), "klicks": [click_view(row) for row in found], "nach": found[-1]["id"] if found else after, "zeit": operator.clock()})


@owner_only
async def history(request, operator, owner):
    amount = min(100, max(1, number_from(request, "anzahl", 50)))
    entries, more = operator.history(person=request.query.get("person", ""), before=number_from(request, "vor"), kind=request.query.get("art", ""), amount=amount)
    return web.json_response({"eintraege": entries, "mehr": more, "zeit": operator.clock()})


@owner_only
async def view_as(request, operator, owner):
    """The real pages answer, on a stage in memory with this person signed in. So it is exactly what the person gets, and nothing can be changed by looking."""
    wanted, result = request.query.get("person"), {}
    user = operator.person(wanted) if wanted else owner
    if not user["enabled"]:
        raise schema.InputError(f"Der Zugang von {user['display_name']} ist gesperrt. Darum gibt es nichts zu sehen.")
    with operator.stage(user["id"]) as (app, token):
        for key, path in (("auth", "/api/auth"), ("state", "/api/state"), ("social", "/api/social/state")):
            order = await resolved(operator.app, "GET", path)
            status, answer = await answered(order.handler, Replay(order, app, token))
            if status not in {200, 403}:
                raise social_api.ApiError(status, answer.get("error", "Das hat nicht geklappt."))
            result[key] = answer if status == 200 else None
    result["auth"]["csrf"] = None
    return web.json_response(result)


@owner_only
async def decide(request, operator, owner):
    data = await social_api.read_json(request)
    yes = schema.flag(data.get("ja"), "Ja oder Nein")
    operator.version += 1
    response = await operator.decide(social_api.checked_id(request.match_info["identity"]), yes, data.get("trotzdem") is True)
    operator.bus.auth.audit(owner, "operator_anfrage", request.match_info["identity"], {"ja": yes, "status": response.status})
    return response


# --- the powers ---------------------------------------------------------------------------------------------------------
def reason_of(data):
    return social_api.one_line(data.get("grund") or "", "Grund", 200, empty=True)


def seconds_of(data):
    return schema.whole(data.get("sekunden"), "Dauer", 5, LONGEST)


def sender_of(data):
    return schema.choice(data.get("von", "besitzer"), "Wer schreibt", {*schema.PERSONAS, "besitzer"})


def page_of(data):
    page = page_id(data.get("seite"))
    if not page:
        raise schema.InputError("Bitte wähle eine Seite aus.")
    return page


class Powers:
    """One method for each `art`. The name of the method is what the page sends; -> (sentence for the owner, more for the answer)."""

    def __init__(self, operator, owner, data):
        self.o, self.owner, self.data, self.lines = operator, owner, data, []

    def log(self, sentence, about="", *, kind="operator", **more):
        self.o.remember(self.owner["id"], {"art": kind, "vorgang": "getan", "satz": sentence, "ziel": "", "felder": [], "daten": [], "auftrag": "", **more}, about=about)

    def who(self):
        user = self.o.person(self.data.get("person"))
        return user["id"], self.o.name(user["id"])

    @staticmethod
    def stopped(count):
        return "" if not count else " Ein wartender Auftrag wurde gestoppt." if count == 1 else f" {count} wartende Aufträge wurden gestoppt."

    async def timeout(self):
        (person, name), seconds, reason = self.who(), seconds_of(self.data), reason_of(self.data)
        until, long = self.o.clock() + seconds, schema.duration_text(seconds)
        self.o.limit(person, "timeout", until=until, reason=reason)
        await self.o.settled(person)
        count = self.o.stop_orders(person)
        self.log(Sentence(f"{name} {long} Pause", "geben", f": {reason}" if reason else ""), person)
        return f"{name} hat jetzt {long} Pause.{self.stopped(count)}", {"bis": until, "gestoppt": count}

    async def timeout_ende(self):
        person, name = self.who()
        if not self.o.free(person, "timeout"):
            return f"{name} hat gerade keine Pause.", {}
        self.log(Sentence(f"die Pause von {name}", "beenden"), person)
        return f"Die Pause von {name} ist vorbei.", {}

    async def einfrieren(self):
        (person, name), reason = self.who(), reason_of(self.data)
        old = self.o.limits(person).get("eingefroren")
        self.o.limit(person, "eingefroren", reason=reason or (old["grund"] if old else ""))
        await self.o.settled(person)
        count = self.o.stop_orders(person, everything=False)
        if not old or reason and reason != old["grund"]:
            self.log(Sentence(name, "einfrieren", f": {reason}" if reason else ""), person)
        return f"{name} kann jetzt nur noch schauen, nichts mehr ändern.{self.stopped(count)}", {"gestoppt": count}

    async def auftauen(self):
        person, name = self.who()
        if self.o.free(person, "eingefroren"):
            self.log(Sentence(name, "auftauen"), person)
        return f"{name} kann wieder etwas ändern.", {}

    async def abmelden(self):
        person, name = self.who()
        count = self.o.write("DELETE FROM dashboard_sessions WHERE user_id=?", person).rowcount
        self.log(Sentence(f"{name} überall", "abmelden"), person)
        return f"{name} ist jetzt auf allen Geräten abgemeldet." if count else f"{name} war nirgends angemeldet.", {}

    async def sperren(self):
        (person, name), reason = self.who(), reason_of(self.data)
        if not self.o.person(person)["enabled"]:
            return f"Der Zugang von {name} ist schon gesperrt.", {"gestoppt": 0}
        self.o.bus.auth.update_user(self.owner, person, {"enabled": False})
        await self.o.settled(person)
        count = self.o.stop_orders(person)
        self.log(Sentence(f"den Zugang von {name}", "sperren", f": {reason}" if reason else ""), person)
        return f"{name} kommt jetzt nicht mehr herein.{self.stopped(count)}", {"gestoppt": count}

    async def entsperren(self):
        person, name = self.who()
        if self.o.person(person)["enabled"]:  # Saving it once more would sign the person out and throw away what still waits for a bot.
            return f"Der Zugang von {name} ist gar nicht gesperrt.", {}
        self.o.bus.auth.update_user(self.owner, person, {"enabled": True})
        self.log(Sentence(f"den Zugang von {name}", "freigeben"), person)
        return f"{name} kann sich wieder anmelden.", {}

    async def nachricht(self):
        (person, name), text = self.who(), social_api.one_line(self.data.get("text"), "Nachricht", 500)
        return f"Die Nachricht ist bei {name}.", {"id": self.o.send(person, "nachricht", text=text, sender=sender_of(self.data))}

    async def holen(self):
        (person, name), page = self.who(), page_of(self.data)
        text = social_api.one_line(self.data.get("text") or "", "Nachricht", 300, empty=True)
        return f"{name} wird gleich gefragt und kommt dann dorthin.", {"id": self.o.send(person, "holen", text=text, sender=sender_of(self.data), page=page, seconds=3 * MINUTE)}

    async def zeigen(self):
        (person, name), page, spot = self.who(), page_of(self.data), self.o.spot(self.data.get("ziel"))
        if not spot:
            raise schema.InputError("Bitte wähle aus, was du zeigen willst.")
        text = social_api.one_line(self.data.get("text") or "", "Nachricht", 300, empty=True)
        return f"{name} sieht es gleich.", {"id": self.o.send(person, "zeigen", text=text, sender=sender_of(self.data), page=page, spot=spot, seconds=3 * MINUTE)}

    async def zustimmung_an(self):
        person, name = self.who()
        old = "zustimmung" in self.o.limits(person)
        self.o.limit(person, "zustimmung")
        await self.o.settled(person)
        if not old:
            self.log(Sentence(f"für {name} „Erst fragen“", "einschalten"), person)
        return f"Ab jetzt wartet jede Änderung von {name}, bis du Ja sagst.", {}

    async def zustimmung_aus(self):
        person, name = self.who()
        if self.o.free(person, "zustimmung"):
            self.log(Sentence(f"für {name} „Erst fragen“", "ausschalten"), person)
        return f"{name} muss nicht mehr fragen.", {}

    async def alle_ablehnen(self):
        person, name = self.who()
        refused_now, busy = self.o.refuse_all(person)
        count = len(refused_now)
        text = f"{'Eine Änderung' if count == 1 else f'{count} Änderungen'} von {name} abgelehnt. Es bleibt, wie es war." if count else f"Von {name} wartet keine Änderung auf dich."
        return text + ("" if not busy else " Eine wird gerade schon beantwortet." if busy == 1 else f" {busy} werden gerade schon beantwortet."), {"anzahl": count, "abgelehnt": refused_now, "laeuft": busy}

    async def zuschauen(self):
        person, name = self.who()
        self.o.look_at(person, CALM + WATCH_SECONDS)
        return f"Du siehst jetzt, was {name} macht. {name} weiß das.", {}

    async def zuschauen_ende(self):
        person, _ = self.who()
        self.o.watched.pop(person, None)
        return "Du schaust nicht mehr zu.", {}

    async def rechte_zeit(self):
        (person, name), seconds, wanted = self.who(), seconds_of(self.data), self.data.get("rechte")
        rights = validate_permissions(wanted)
        rights = sorted({*rights, *needed(rights)})
        if not rights:
            raise schema.InputError("Bitte wähle aus, was die Person kurz darf.")
        if any(right.startswith("users.") for right in rights):
            raise schema.InputError("Rechte zum Verwalten von Zugängen kann man nicht nur kurz geben. Damit könnte etwas für immer bleiben.")
        with stored_rights():
            own = set(self.o.bus.auth.get(person)["permissions"])
        rights = [right for right in rights if right not in own]
        if not rights:
            raise schema.InputError(f"Das darf {name} schon.")
        labels = {item["id"]: item["label"] for item in catalog()}
        label = short(self.data.get("name"), 60) or (f"„{labels[rights[0]]}“" if len(rights) == 1 else f"{len(rights)} Rechte")
        # The same once more means "from now on", not a second loan that would stay when the first one is ended.
        old = next((entry["id"] for entry in self.o.loans(person) if entry["name"] == label and entry["rechte"] == rights), None)
        group, now, long = old or secrets.token_hex(8), self.o.clock(), schema.duration_text(seconds)
        with changing(self.o.db) as db:
            db.execute("DELETE FROM operator_zeitrechte WHERE person=? AND gruppe=?", (person, group))
            db.executemany("INSERT INTO operator_zeitrechte VALUES (?,?,?,?,?,?)", [(person, right, now + seconds, group, label, now) for right in rights])
        self.log(Sentence(f"{name} für {long} {label}", "leihen"), person, felder=[{"name": "Rechte", "vorher": "", "nachher": f"{len(rights)}", "dazu": [labels[right] for right in rights], "weg": []}])
        return f"{name} darf das jetzt {long} lang: {label}. Danach ist es von selbst wieder weg.", {"id": group, "bis": now + seconds}

    async def rechte_zeit_ende(self):
        (person, name), group = self.who(), self.data.get("id")
        if group is not None and not isinstance(group, str):
            raise schema.InputError("Das gibt es nicht mehr.")
        count = self.o.write("DELETE FROM operator_zeitrechte WHERE person=? AND bis>?" + (" AND gruppe=?" if group else ""), person, self.o.clock(), *([group] if group else [])).rowcount
        if not count:
            return f"{name} hat gerade keine geliehenen Rechte.", {}
        self.log(Sentence(f"geliehene Rechte von {name}", "zurückholen"), person)
        return f"{name} hat wieder nur die eigenen Rechte.", {}

    async def schloss(self):
        what, target, reason = self.data.get("was"), self.data.get("ziel"), reason_of(self.data)
        what = schema.choice(what if isinstance(what, str) else "", "Was gesperrt werden soll", LOCK_THINGS)
        name = self.o.lock_target(what, target)
        old = self.o.db.execute("SELECT id FROM operator_schloesser WHERE was=? AND ziel=?", (what, target)).fetchone()
        identity = old["id"] if old else secrets.token_hex(8)
        self.o.write("INSERT OR REPLACE INTO operator_schloesser VALUES (?,?,?,?,?,?)", identity, what, target, name, reason, self.o.clock())
        for person in list(self.o.under_way):
            await self.o.settled(person)
        thing = LOCK_THINGS[what].format(n=name)
        self.log(Sentence(thing, "sperren", f": {reason}" if reason else ""), ziel=f"{what}:{target}")
        return f"Ab jetzt kannst nur du {thing} ändern.", {"id": identity}

    async def schloss_weg(self):
        identity = self.data.get("id")
        row = self.o.db.execute("SELECT * FROM operator_schloesser WHERE id=?", (identity,)).fetchone() if isinstance(identity, str) else None
        if not row:
            raise social_api.ApiError(404, "Dieses Schloss gibt es nicht mehr. Bitte lade die Seite neu.")
        self.o.write("DELETE FROM operator_schloesser WHERE id=?", identity)
        thing = LOCK_THINGS[row["was"]].format(n=row["name"])
        self.log(Sentence(thing, "freigeben"), ziel=f"{row['was']}:{row['ziel']}")
        return f"Andere können {thing} jetzt wieder ändern.", {}

    async def notaus(self):
        if self.o.halted():
            return "Der Not-Aus ist schon an.", {}
        before = self.o.store.settings()["aktiv"]
        self.o.set_switch("notaus", {"vorher": before})
        self.o.store.change_settings({"aktiv": False})
        text, now = packed({"text": "Nicht ausgeführt: Der Besitzer hat gerade alles angehalten."}), self.o.clock()
        with changing(self.o.store.db) as db:  # Also what was ordered a moment ago. Signing in and out of accounts is not talking.
            count = db.execute("UPDATE social_jobs SET status='error',result=?,updated=? WHERE status='pending' AND kind NOT IN ('connect','disconnect')", (text, now)).rowcount
        self.log(Sentence("alles", "anhalten", " (Not-Aus)"))
        return f"Jarvis und Ultron sind im Live-Chat jetzt still.{self.stopped(count)}", {"vorher": before}

    async def notaus_ende(self):
        found = self.o.halted()
        self.o.set_switch("notaus", None)
        if not found:
            return "Der Not-Aus ist nicht an.", {}
        if found["vorher"]:
            self.o.store.change_settings({"aktiv": True})
        self.log(Sentence("den Not-Aus", "beenden"))
        return "Jarvis und Ultron sind wieder da." if found["vorher"] else "Der Not-Aus ist vorbei. Jarvis und Ultron waren vorher auch schon ausgeschaltet.", {}

    async def nur_ich(self):
        if not self.o.switch("nur_ich"):
            self.o.set_switch("nur_ich", {"an": True})
            self.log(Sentence("die Website für alle anderen", "schließen"))
        for person in list(self.o.under_way):
            await self.o.settled(person)
        return "Die Website ist jetzt nur noch für dich offen.", {}

    async def nur_ich_ende(self):
        if self.o.switch("nur_ich"):
            self.o.set_switch("nur_ich", None)
            self.log(Sentence("die Website wieder für alle", "öffnen"))
        return "Die Website ist wieder für alle offen.", {}

    async def speichern(self):
        name = social_api.one_line(self.data.get("name") or "", "Name", 60, empty=True) or f"Stand vom {time.strftime('%d.%m.%Y, %H:%M', time.localtime(self.o.clock()))}"
        return f"Gespeichert: {name}.", {"id": self.o.save(name, "hand")}

    async def laden(self):
        identity = self.data.get("id")
        name, changes = self.o.load(identity, preview=True)
        note = social_note(changes, self.o.store.settings()["befehlszeichen"])
        entries = [{"text": part["satz"].wish().removeprefix("möchte ")} for part in (social_note([change], self.o.store.settings()["befehlszeichen"]) for change in changes[:50])]
        if self.data.get("vorschau") is True:
            text = f"„{name}“ laden ändert {len(changes)} {'Sache' if len(changes) == 1 else 'Sachen'}." if changes else f"Es ist schon alles so wie in „{name}“."
            return text, {"anzahl": len(changes), "eintraege": entries, "konflikte": []}
        if not changes:
            return f"Es ist schon alles so wie in „{name}“.", {"anzahl": 0}
        before = self.o.save(f"Vor dem Laden von „{name}“"[:80], "vorher", keep=identity)
        self.o.load(identity)
        self.log(Sentence(f"den Speicherpunkt „{name}“", "laden"), kind="stand", daten=changes, felder=note["felder"], vorgang="geaendert")
        return f"„{name}“ ist geladen. Der Stand von davor ist auch gespeichert.", {"anzahl": len(changes), "vorher": before}

    async def rueckgaengig(self):
        rows, force, preview = self.o.chosen(self.data), self.data.get("trotzdem") is True, self.data.get("vorschau") is True
        left, conflicts = {}, []
        for _ in range(30):
            conflicts = self.conflicts(rows, force=force, preview=preview)
            stuck = {item["id"]: item for item in conflicts if not item["trotzdem"]}
            rest = [row for row in rows if row["id"] not in stuck]
            if "ids" in self.data or not stuck or not rest:
                break
            left.update(stuck)  # One single thing must not protect everything else from being taken back.
            rows = rest
        many, one = "1 Änderung" if len(rows) == 1 else f"{len(rows)} Änderungen", next(iter(left.values()), None)
        missing = f" {'Eine geht' if len(left) == 1 else f'{len(left)} gehen'} nicht. {one['text'][:120]}: {one['grund']}" if one else ""
        more = {"anzahl": len(rows), **({"uebrig": list(left.values())[:200]} if left else {})}
        if preview:
            text = f"{many} zurücknehmen." + (f" Bei {len(conflicts)} davon hat sich danach noch etwas geändert." if conflicts else "") + missing
            return text, {**more, "eintraege": [self.o.entry(row) for row in rows[:300]], "konflikte": conflicts}
        if conflicts:
            return None, {"error": conflicts[0]["grund"] if len(conflicts) == 1 else f"Bei {len(conflicts)} Änderungen passt es nicht mehr. Es wurde nichts zurückgenommen.", "konflikte": conflicts}
        return f"{many} zurückgenommen.{missing}", {**more, "zeilen": self.lines}

    def conflicts(self, rows, *, force, preview):
        """Take back, or say what stands in the way: one line for each entry; what cannot be done at all is more important."""
        try:
            self.lines = self.o.take_back(rows, self.owner, force=force, preview=preview)
        except Conflict as conflict:
            found = {}
            for problem in conflict.problems:
                if problem.row["id"] not in found or problem.final:
                    found[problem.row["id"]] = {"id": problem.row["id"], "text": f"{self.o.name(problem.row['person'], problem.row['name'])} {problem.row['text']}", "grund": problem.reason, "trotzdem": not problem.final}
            return list(found.values())
        return []


POWERS = {name for name in vars(Powers) if not name.startswith("_")} - {"log", "who", "stopped", "conflicts"}
PREVIEWED = {"rueckgaengig", "laden"}


@owner_only
async def act(request, operator, owner):
    data = await social_api.read_json(request)
    kind = data.get("art")
    if not isinstance(kind, str) or kind not in POWERS:
        raise schema.InputError("Das gibt es hier nicht. Bitte lade die Seite neu.")
    preview = schema.flag(data.get("vorschau", False), "Vorschau")
    if preview and kind not in PREVIEWED:  # Whoever only wants to look must never set something off.
        raise schema.InputError("Dafür gibt es keine Vorschau. Es wurde nichts gemacht.")
    operator.version += 1
    try:
        text, more = await getattr(Powers(operator, owner, data), kind)()
    finally:
        operator.version += 1
    if text is None:
        return web.json_response(more, status=409)
    if kind not in {"zuschauen", "zuschauen_ende"} and not preview:
        operator.bus.auth.audit(owner, f"operator_{kind}", data["person"] if isinstance(data.get("person"), str) else None, {key: data[key] for key in ("sekunden", "was", "ziel", "id", "ids", "rechte") if key in data})
    return web.json_response({"ok": True, "text": text, **more})


async def housekeeping(app):
    async def loop():
        while True:
            try:
                app["operator"].tidy()
                app["operator"].daily()
            except (OSError, sqlite3.Error) as exc:
                print(f"Aufräumen im Operator-Bereich nicht möglich ({type(exc).__name__}).", flush=True)
            await asyncio.sleep(1800)
    task = asyncio.create_task(loop(), name="operator")
    yield
    task.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await task


def setup(app):
    """After social_api.setup(): needs app["bus"] and app["social"]. `watch` has to be a middleware inside the guard."""
    app["operator"] = Operator(app)
    router = app.router
    router.add_post("/api/blick", report)
    router.add_post("/api/blick/gelesen", read_mail)
    router.add_get("/api/operator", overview)
    router.add_get("/api/operator/live", live)
    router.add_get("/api/operator/verlauf", history)
    router.add_get("/api/operator/ansicht", view_as)
    router.add_post("/api/operator/anfragen/{identity}", decide)
    router.add_post("/api/operator/aktion", act)
    app.cleanup_ctx.append(housekeeping)
