"""Shared SQLite storage. The website writes settings here, the chat worker reads them.

Works while neither Jarvis, Ultron nor the chat worker is running. Access tokens are
never stored in this database; see vault.py.
"""
from __future__ import annotations

import json
import os
import sqlite3
import time
import unicodedata
import uuid
from pathlib import Path

from . import schema

TABLES = """
CREATE TABLE IF NOT EXISTS social_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL, updated REAL NOT NULL);
CREATE TABLE IF NOT EXISTS social_commands (
  id TEXT PRIMARY KEY, name TEXT NOT NULL UNIQUE, data TEXT NOT NULL, uses INTEGER NOT NULL DEFAULT 0,
  created REAL NOT NULL, updated REAL NOT NULL);
CREATE TABLE IF NOT EXISTS social_timers (
  id TEXT PRIMARY KEY, data TEXT NOT NULL, last_run REAL NOT NULL DEFAULT 0, created REAL NOT NULL, updated REAL NOT NULL);
CREATE TABLE IF NOT EXISTS social_links (
  id TEXT PRIMARY KEY, name TEXT NOT NULL UNIQUE, data TEXT NOT NULL, created REAL NOT NULL, updated REAL NOT NULL);
CREATE TABLE IF NOT EXISTS social_giveaways (
  id TEXT PRIMARY KEY, data TEXT NOT NULL, status TEXT NOT NULL, started REAL NOT NULL, ends REAL NOT NULL,
  winners TEXT NOT NULL DEFAULT '[]', created_by TEXT NOT NULL DEFAULT '', updated REAL NOT NULL);
CREATE TABLE IF NOT EXISTS social_entries (
  giveaway TEXT NOT NULL, platform TEXT NOT NULL, user_id TEXT NOT NULL, name TEXT NOT NULL, created REAL NOT NULL,
  PRIMARY KEY (giveaway, platform, user_id));
CREATE TABLE IF NOT EXISTS social_pauses (
  id INTEGER PRIMARY KEY AUTOINCREMENT, platform TEXT NOT NULL, user_id TEXT NOT NULL, name TEXT NOT NULL,
  seconds INTEGER NOT NULL, reason TEXT NOT NULL, actor TEXT NOT NULL, created REAL NOT NULL, ends REAL NOT NULL,
  status TEXT NOT NULL DEFAULT 'laeuft', remote_id TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS social_strikes (
  platform TEXT NOT NULL, user_id TEXT NOT NULL, rule TEXT NOT NULL, count INTEGER NOT NULL, updated REAL NOT NULL,
  PRIMARY KEY (platform, user_id, rule));
CREATE TABLE IF NOT EXISTS social_viewers (
  platform TEXT NOT NULL, user_id TEXT NOT NULL, name TEXT NOT NULL, messages INTEGER NOT NULL DEFAULT 0,
  regular INTEGER NOT NULL DEFAULT 0, last_seen REAL NOT NULL, PRIMARY KEY (platform, user_id));
CREATE TABLE IF NOT EXISTS social_chat (
  id INTEGER PRIMARY KEY AUTOINCREMENT, created REAL NOT NULL, platform TEXT NOT NULL, user_id TEXT NOT NULL,
  name TEXT NOT NULL, level TEXT NOT NULL, text TEXT NOT NULL, note TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS social_log (
  id INTEGER PRIMARY KEY AUTOINCREMENT, created REAL NOT NULL, platform TEXT NOT NULL, kind TEXT NOT NULL,
  persona TEXT NOT NULL DEFAULT '', user TEXT NOT NULL DEFAULT '', text TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS social_connections (
  slot TEXT PRIMARY KEY, status TEXT NOT NULL, account_id TEXT NOT NULL DEFAULT '', account_name TEXT NOT NULL DEFAULT '',
  message TEXT NOT NULL DEFAULT '', details TEXT NOT NULL DEFAULT '{}', updated REAL NOT NULL);
CREATE TABLE IF NOT EXISTS social_jobs (
  id TEXT PRIMARY KEY, kind TEXT NOT NULL, payload TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'pending',
  result TEXT, created REAL NOT NULL, updated REAL NOT NULL, actor TEXT NOT NULL DEFAULT '');
CREATE INDEX IF NOT EXISTS social_chat_time ON social_chat(created);
CREATE INDEX IF NOT EXISTS social_log_time ON social_log(created);
CREATE INDEX IF NOT EXISTS social_pause_status ON social_pauses(status, ends);
"""
# Connection states: getrennt | wartet (code shown, person must confirm) | verbunden | fehler
CHAT_KEEP, LOG_KEEP = 400, 2000
JOB_EXPIRES = 300


def social_path():
    # The home folder is only looked up when needed; a supervised process may not have one.
    folder = Path(os.environ.get("DCBOTS_DASHBOARD_DIR") or Path.home() / ".mittelkap" / "dcbots" / "dashboard")
    if not folder.is_absolute():
        raise ValueError("Die gemeinsame Ablage muss ein absoluter Pfad sein.")
    folder.mkdir(mode=0o700 if os.name == "posix" else 0o777, parents=True, exist_ok=True)  # See control_bus.py.
    return folder / "social.sqlite"


def new_id():
    return uuid.uuid4().hex[:16]


# Letters without any ink. A name made of them looks empty.
BLANK = "\u034f\u115f\u1160\u17b4\u17b5\u2800\u3164\uffa0"


def readable(text):
    """Everybody in a public chat chooses name and text freely, and the website shows them. Without this, signs
    piled on one letter cover the lines below it, and reversed or invisible ones make a person impossible to pick."""
    kept, marks = [], 0
    for char in str(text):
        kind = unicodedata.category(char)
        marks = marks + 1 if kind in {"Mn", "Me"} else 0
        if marks <= 3 and char not in BLANK and (kind != "Cf" or char in "\u200c\u200d"):  # Those two join emoji and letters.
            kept.append(" " if kind == "Cc" else char)
    return "".join(kept)


def shown_name(name, user_id=""):
    return " ".join(readable(name).split())[:100].strip("\u200c\u200d ") or f"Ohne Namen {str(user_id)[-4:]}".strip()


class SocialStore:
    def __init__(self, path=None, *, clock=time.time):
        self.clock = clock
        self.db = sqlite3.connect(str(path or social_path()), timeout=10)
        self.db.row_factory = sqlite3.Row
        if str(path) != ":memory:":
            self._use_wal()
        self.db.executescript(TABLES)
        self._first_start()

    def _use_wal(self):
        # Website and chat worker may create the file at the same moment; this switch does not wait by itself.
        for attempt in range(40):
            try:
                self.db.execute("PRAGMA journal_mode=WAL")
                # Safe together with WAL and much faster on a slow server disk: every chat message is written.
                self.db.execute("PRAGMA synchronous=NORMAL")
                return
            except sqlite3.OperationalError:
                if attempt == 39:
                    raise
                time.sleep(.05)

    def close(self):
        self.db.close()

    # --- small values -----------------------------------------------------
    def meta(self, key, default=None):
        row = self.db.execute("SELECT value FROM social_meta WHERE key=?", (key,)).fetchone()
        return json.loads(row[0]) if row else default

    def set_meta(self, key, value):
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO social_meta VALUES (?,?,?)", (key, json.dumps(value, ensure_ascii=False), self.clock()))

    def _first_start(self):
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            if self.db.execute("SELECT 1 FROM social_meta WHERE key='eingerichtet'").fetchone():
                return
            now = self.clock()
            for entry in schema.STARTER_COMMANDS:
                data = schema.validate_command(entry)
                self.db.execute("INSERT OR IGNORE INTO social_commands VALUES (?,?,?,0,?,?)",
                                (new_id(), data["name"], json.dumps(data, ensure_ascii=False), now, now))
            self.db.execute("INSERT INTO social_meta VALUES ('eingerichtet','true',?)", (now,))
            self.db.execute("INSERT OR IGNORE INTO social_meta VALUES ('revision','1',?)", (now,))

    def _changed(self):
        """Call inside a transaction. The worker reloads when this number changes."""
        self.db.execute("INSERT INTO social_meta VALUES ('revision','1',?) ON CONFLICT(key) DO UPDATE SET value=CAST(value AS INTEGER)+1, updated=excluded.updated", (self.clock(),))

    def revision(self):
        return int(self.meta("revision", 0))

    # --- settings ---------------------------------------------------------
    def settings(self):
        return schema.complete_settings(self.meta("settings", {}))

    def change_settings(self, patch):
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            result = schema.merge_settings(self.settings(), patch)
            self.db.execute("INSERT OR REPLACE INTO social_meta VALUES ('settings',?,?)", (json.dumps(result, ensure_ascii=False), self.clock()))
            self._changed()
        return result

    # --- commands, timers, links -------------------------------------------
    @staticmethod
    def _entry(row, *extra):
        return {"id": row["id"], **json.loads(row["data"]), **{key: row[key] for key in extra}}

    def commands(self):
        return [self._entry(r, "uses") for r in self.db.execute("SELECT * FROM social_commands ORDER BY name")]

    def timers(self):
        return [self._entry(r, "last_run") for r in self.db.execute("SELECT * FROM social_timers ORDER BY created")]

    def links(self):
        rows = [self._entry(r) for r in self.db.execute("SELECT * FROM social_links ORDER BY created")]
        return sorted(rows, key=lambda r: not r["main"])

    def save_command(self, data, identity=None):
        data = schema.validate_command(data)
        wanted = {data["name"], *data["aliases"]}
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            for other in self.commands():
                if other["id"] != identity and wanted.intersection([other["name"], *other["aliases"]]):
                    raise schema.InputError(f"Den Namen gibt es schon beim Befehl !{other['name']}.")
            identity = self._save("social_commands", identity, data, named=True)
        return next(c for c in self.commands() if c["id"] == identity)

    def save_timer(self, data, identity=None):
        data = schema.validate_timer(data)
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            identity = self._save("social_timers", identity, data)
        return next(t for t in self.timers() if t["id"] == identity)

    def save_link(self, data, identity=None):
        data = schema.validate_link(data)
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            others = [l for l in self.links() if l["id"] != identity]
            if any(l["name"] == data["name"] for l in others):
                raise schema.InputError(f"Einen Link mit dem Namen „{data['name']}“ gibt es schon.")
            if not others:
                data["main"] = True
            if data["main"]:
                for other in others:
                    if other["main"]:
                        rest = {k: v for k, v in other.items() if k != "id"}
                        self._save("social_links", other["id"], {**rest, "main": False}, named=True)
            identity = self._save("social_links", identity, data, named=True)
        return next(l for l in self.links() if l["id"] == identity)

    def _save(self, table, identity, data, named=False):
        now, body = self.clock(), json.dumps(data, ensure_ascii=False)
        if identity:
            if not self.db.execute(f"SELECT 1 FROM {table} WHERE id=?", (identity,)).fetchone():
                raise schema.InputError("Diesen Eintrag gibt es nicht mehr. Bitte die Seite neu laden.")
            if named:
                self.db.execute(f"UPDATE {table} SET name=?,data=?,updated=? WHERE id=?", (data["name"], body, now, identity))
            else:
                self.db.execute(f"UPDATE {table} SET data=?,updated=? WHERE id=?", (body, now, identity))
        else:
            if self.db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] >= 300:
                raise schema.InputError("Mehr als 300 Einträge sind nicht möglich.")
            identity = new_id()
            if named:
                self.db.execute(f"INSERT INTO {table}(id,name,data,created,updated) VALUES (?,?,?,?,?)", (identity, data["name"], body, now, now))
            else:
                self.db.execute(f"INSERT INTO {table}(id,data,created,updated) VALUES (?,?,?,?)", (identity, body, now, now))
        self._changed()
        return identity

    def delete(self, kind, identity):
        table = {"commands": "social_commands", "timers": "social_timers", "links": "social_links"}[kind]
        with self.db:
            found = self.db.execute(f"DELETE FROM {table} WHERE id=?", (identity,)).rowcount
            if found and kind == "links":
                rest = self.links()
                if rest and not rest[0]["main"]:  # "Mein Link" must always mean something.
                    self._save("social_links", rest[0]["id"], {**{k: v for k, v in rest[0].items() if k != "id"}, "main": True}, named=True)
            self._changed()
        if not found:
            raise schema.InputError("Diesen Eintrag gibt es nicht mehr. Bitte die Seite neu laden.")

    def command_row(self, identity):
        """(what is stored, counters) for the history of the owner, or None. With both a deleted command can come back exactly as it was."""
        row = self.db.execute("SELECT data,created,uses FROM social_commands WHERE id=?", (identity,)).fetchone()
        return (json.loads(row["data"]), {"created": row["created"], "uses": row["uses"]}) if row else None

    def used(self, identity):
        with self.db:
            self.db.execute("UPDATE social_commands SET uses=uses+1 WHERE id=?", (identity,))
        row = self.db.execute("SELECT uses FROM social_commands WHERE id=?", (identity,)).fetchone()
        return row[0] if row else 0

    def timer_ran(self, identity):
        with self.db:
            self.db.execute("UPDATE social_timers SET last_run=? WHERE id=?", (self.clock(), identity))

    # --- giveaways ----------------------------------------------------------
    def _giveaway(self, row):
        count = self.db.execute("SELECT COUNT(*) FROM social_entries WHERE giveaway=?", (row["id"],)).fetchone()[0]
        return {"id": row["id"], **json.loads(row["data"]), "status": row["status"], "started": row["started"], "ends": row["ends"],
                "winner_list": json.loads(row["winners"]), "created_by": row["created_by"], "entries": count}

    def giveaway(self, identity=None):
        """The running giveaway, or one by id."""
        row = (self.db.execute("SELECT * FROM social_giveaways WHERE id=?", (identity,)) if identity
               else self.db.execute("SELECT * FROM social_giveaways WHERE status='laeuft' ORDER BY started DESC LIMIT 1")).fetchone()
        return self._giveaway(row) if row else None

    def giveaways(self, limit=20):
        return [self._giveaway(r) for r in self.db.execute("SELECT * FROM social_giveaways ORDER BY started DESC LIMIT ?", (limit,))]

    def start_giveaway(self, data, actor=""):
        data = schema.validate_giveaway(data)
        now, identity = self.clock(), new_id()
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            if self.db.execute("SELECT 1 FROM social_giveaways WHERE status='laeuft'").fetchone():
                raise schema.InputError("Es läuft schon ein Gewinnspiel. Bitte zuerst beenden.")
            self.db.execute("INSERT INTO social_giveaways VALUES (?,?,'laeuft',?,?,'[]',?,?)",
                            (identity, json.dumps(data, ensure_ascii=False), now, now + data["minutes"] * 60, actor, now))
        return self.giveaway(identity)

    def enter_giveaway(self, identity, platform, user_id, name):
        with self.db:
            return bool(self.db.execute("INSERT OR IGNORE INTO social_entries SELECT ?,?,?,?,? WHERE EXISTS (SELECT 1 FROM social_giveaways WHERE id=? AND status='laeuft')",
                                        (identity, platform, user_id, shown_name(name, user_id), self.clock(), identity)).rowcount)

    def entries(self, identity):
        return [dict(r) for r in self.db.execute("SELECT platform,user_id,name,created FROM social_entries WHERE giveaway=? ORDER BY created", (identity,))]

    def draw_giveaway(self, identity, rng, *, again=False):
        """End the giveaway and draw. `again` draws one more person who has not won yet."""
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            row = self.db.execute("SELECT * FROM social_giveaways WHERE id=?", (identity,)).fetchone()
            if not row or row["status"] == "abgebrochen":
                raise schema.InputError("Dieses Gewinnspiel gibt es nicht mehr.")
            if row["status"] == "beendet" and not again:
                raise schema.InputError("Dieses Gewinnspiel ist schon beendet.")
            if row["status"] == "laeuft" and again:
                raise schema.InputError("Das Gewinnspiel läuft noch. Bitte zuerst beenden.")
            won = json.loads(row["winners"])
            taken = {(w["platform"], w["user_id"]) for w in won}
            pool = [e for e in self.entries(identity) if (e["platform"], e["user_id"]) not in taken]
            amount = 1 if again else json.loads(row["data"])["winners"]
            fresh = [{k: e[k] for k in ("platform", "user_id", "name")} for e in rng.sample(pool, min(amount, len(pool)))]
            if again and not fresh:
                raise schema.InputError("Es ist niemand mehr übrig, der noch nicht gewonnen hat.")
            self.db.execute("UPDATE social_giveaways SET status='beendet',winners=?,ends=MIN(ends,?),updated=? WHERE id=?",
                            (json.dumps(won + fresh, ensure_ascii=False), self.clock(), self.clock(), identity))
        return self.giveaway(identity), fresh

    def cancel_giveaway(self, identity):
        with self.db:
            if not self.db.execute("UPDATE social_giveaways SET status='abgebrochen',updated=? WHERE id=? AND status='laeuft'", (self.clock(), identity)).rowcount:
                raise schema.InputError("Dieses Gewinnspiel läuft nicht mehr.")

    # --- pauses (timeouts) and strikes ----------------------------------------
    def add_pause(self, platform, user_id, name, seconds, reason, actor, remote_id=""):
        now, name = self.clock(), shown_name(name, user_id)
        with self.db:
            self.db.execute("UPDATE social_pauses SET status='ersetzt' WHERE platform=? AND user_id=? AND status='laeuft'", (platform, user_id))
            return self.db.execute("INSERT INTO social_pauses(platform,user_id,name,seconds,reason,actor,created,ends,remote_id) VALUES (?,?,?,?,?,?,?,?,?)",
                                   (platform, user_id, name, int(seconds), reason, actor, now, now + seconds, remote_id)).lastrowid

    def finish_pause(self, identity, status="vorbei"):
        """Return True only for the first caller, so an announcement is sent once."""
        with self.db:
            return bool(self.db.execute("UPDATE social_pauses SET status=? WHERE id=? AND status='laeuft'", (status, identity)).rowcount)

    def running_pauses(self):
        return [dict(r) for r in self.db.execute("SELECT * FROM social_pauses WHERE status='laeuft' ORDER BY ends")]

    def due_pauses(self):
        return [dict(r) for r in self.db.execute("SELECT * FROM social_pauses WHERE status='laeuft' AND ends<=? ORDER BY ends", (self.clock(),))]

    def find_pause(self, platform, name):
        name = name.lstrip("@").casefold()
        return next((p for p in self.running_pauses() if p["platform"] == platform and p["name"].casefold() == name), None)

    def pauses(self, limit=60):
        return [dict(r) for r in self.db.execute("SELECT * FROM social_pauses ORDER BY id DESC LIMIT ?", (limit,))]

    def strike(self, platform, user_id, rule, forget_after=3600 * 6):
        now = self.clock()
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            row = self.db.execute("SELECT * FROM social_strikes WHERE platform=? AND user_id=? AND rule=?", (platform, user_id, rule)).fetchone()
            count = row["count"] + 1 if row and now - row["updated"] < forget_after else 1
            self.db.execute("INSERT OR REPLACE INTO social_strikes VALUES (?,?,?,?,?)", (platform, user_id, rule, count, now))
        return count

    # --- viewers, chat and log ---------------------------------------------------
    def saw(self, platform, user_id, name):
        with self.db:
            self.db.execute("""INSERT INTO social_viewers(platform,user_id,name,messages,last_seen) VALUES (?,?,?,1,?)
                ON CONFLICT(platform,user_id) DO UPDATE SET name=excluded.name,messages=messages+1,last_seen=excluded.last_seen""",
                            (platform, user_id, shown_name(name, user_id), self.clock()))
        return dict(self.db.execute("SELECT * FROM social_viewers WHERE platform=? AND user_id=?", (platform, user_id)).fetchone())

    def viewer(self, platform, name):
        """Newest match for a name someone typed."""
        row = self.db.execute("SELECT * FROM social_viewers WHERE platform=? AND lower(name)=lower(?) ORDER BY last_seen DESC LIMIT 1", (platform, name.lstrip("@"))).fetchone()
        return dict(row) if row else None

    def recent_viewers(self, platform, limit=200):
        return [dict(r) for r in self.db.execute("SELECT * FROM social_viewers WHERE platform=? ORDER BY last_seen DESC LIMIT ?", (platform, limit))]

    def set_regular(self, platform, user_id, on):
        with self.db:
            if not self.db.execute("UPDATE social_viewers SET regular=? WHERE platform=? AND user_id=?", (int(bool(on)), platform, user_id)).rowcount:
                raise schema.InputError("Diese Person hat noch nie im Chat geschrieben.")

    def is_regular(self, platform, user_id):
        row = self.db.execute("SELECT regular FROM social_viewers WHERE platform=? AND user_id=?", (platform, user_id)).fetchone()
        return bool(row and row["regular"])

    def regulars(self):
        return [dict(r) for r in self.db.execute("SELECT platform,user_id,name,messages,last_seen FROM social_viewers WHERE regular=1 ORDER BY lower(name)")]

    def add_chat(self, platform, user_id, name, level, text, note=""):
        with self.db:
            identity = self.db.execute("INSERT INTO social_chat(created,platform,user_id,name,level,text,note) VALUES (?,?,?,?,?,?,?)",
                                       (self.clock(), platform, user_id, shown_name(name, user_id), level, readable(text)[:600], note)).lastrowid
            if identity % 50 == 0:
                self.db.execute("DELETE FROM social_chat WHERE id<=?", (identity - CHAT_KEEP,))
        return identity

    def note_chat(self, identity, note):
        with self.db:
            self.db.execute("UPDATE social_chat SET note=? WHERE id=?", (note, identity))

    def chat(self, after=0, limit=80):
        rows = self.db.execute("SELECT * FROM social_chat WHERE id>? ORDER BY id DESC LIMIT ?", (after, limit)).fetchall()
        return [dict(r) for r in reversed(rows)]

    def log(self, platform, kind, text, *, persona="", user=""):
        with self.db:
            identity = self.db.execute("INSERT INTO social_log(created,platform,kind,persona,user,text) VALUES (?,?,?,?,?,?)",
                                       (self.clock(), platform, kind, persona, readable(user), readable(text)[:600])).lastrowid
            if identity % 100 == 0:
                self.db.execute("DELETE FROM social_log WHERE id<=?", (identity - LOG_KEEP,))
        return identity

    def logs(self, limit=80):
        return [dict(r) for r in self.db.execute("SELECT * FROM social_log ORDER BY id DESC LIMIT ?", (limit,))]

    # --- connections ----------------------------------------------------------------
    def connections(self):
        """Every slot, also the ones never used. `details` may hold a user code, never a token."""
        rows = {r["slot"]: dict(r) for r in self.db.execute("SELECT * FROM social_connections")}
        result = []
        for slot, (platform, role, label) in schema.SLOTS.items():
            row = rows.get(slot) or {"slot": slot, "status": "getrennt", "account_id": "", "account_name": "", "message": "", "details": "{}", "updated": 0}
            result.append({**row, "details": json.loads(row["details"]), "platform": platform, "role": role, "label": label})
        return result

    def connection(self, slot):
        return next(c for c in self.connections() if c["slot"] == slot)

    def set_connection(self, slot, status, *, account_id=None, account_name=None, message="", details=None):
        if slot not in schema.SLOTS:
            raise schema.InputError("Diese Verbindung gibt es nicht.")
        old = self.connection(slot)
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO social_connections VALUES (?,?,?,?,?,?,?)",
                            (slot, status, old["account_id"] if account_id is None else account_id,
                             old["account_name"] if account_name is None else account_name, message,
                             json.dumps(details or {}, ensure_ascii=False), self.clock()))

    # --- jobs: website -> worker ----------------------------------------------------
    def add_job(self, kind, payload, actor=""):
        now, identity = self.clock(), new_id()
        with self.db:
            self.db.execute("DELETE FROM social_jobs WHERE updated<?", (now - 86400,))
            self.db.execute("INSERT INTO social_jobs(id,kind,payload,created,updated,actor) VALUES (?,?,?,?,?,?)",
                            (identity, kind, json.dumps(payload, ensure_ascii=False), now, now, actor))
        return identity

    def claim_job(self):
        now = self.clock()
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            self.db.execute("UPDATE social_jobs SET status='error',result=?,updated=? WHERE status='pending' AND created<?",
                            (json.dumps({"text": "Der Chat-Bot war nicht erreichbar. Bitte noch einmal versuchen."}), now, now - JOB_EXPIRES))
            row = self.db.execute("SELECT * FROM social_jobs WHERE status='pending' ORDER BY created LIMIT 1").fetchone()
            if not row:
                return None
            self.db.execute("UPDATE social_jobs SET status='running',updated=? WHERE id=?", (now, row["id"]))
            return {**dict(row), "payload": json.loads(row["payload"])}

    def finish_job(self, identity, text, *, ok=True, **extra):
        with self.db:
            self.db.execute("UPDATE social_jobs SET status=?,result=?,updated=? WHERE id=?",
                            ("done" if ok else "error", json.dumps({"text": text, **extra}, ensure_ascii=False), self.clock(), identity))

    def recover_jobs(self):
        """After a crash never repeat a half-finished ban or message."""
        with self.db:
            self.db.execute("UPDATE social_jobs SET status='error',result=?,updated=? WHERE status='running'",
                            (json.dumps({"text": "Der Chat-Bot wurde dabei neu gestartet. Bitte im Chat nachsehen, ob es geklappt hat."}), self.clock()))

    def job(self, identity):
        row = self.db.execute("SELECT id,kind,status,result,created,updated FROM social_jobs WHERE id=?", (identity,)).fetchone()
        return {**dict(row), "result": json.loads(row["result"]) if row["result"] else None} if row else None

    # --- worker heartbeat ---------------------------------------------------------------
    def heartbeat(self, info):
        """info: {"live": {platform: {"live": bool, "title", "game", "viewers", "started"}}, "version": str}"""
        self.set_meta("worker", {**info, "online": True})

    def worker(self):
        row = self.db.execute("SELECT value,updated FROM social_meta WHERE key='worker'").fetchone()
        if not row:
            return {"online": False, "updated": 0, "live": {}}
        value = json.loads(row["value"])
        value["updated"] = row["updated"]
        value["online"] = bool(value.get("online")) and self.clock() - row["updated"] < 25
        return value

    def worker_stopped(self):
        self.set_meta("worker", {**(self.meta("worker", {}) or {}), "online": False, "live": {}})
