"""Machine-local dashboard state. No bot tokens enter this database."""
from __future__ import annotations

import json
import os
import sqlite3
import time
import uuid
from pathlib import Path

from .dashboard_auth import DashboardAuth, AuthorizationError, authorize_action, small_permissions

OWNER_ID = 965593518745731152
# Settings wait until the bot is back. Everything else (moderation, sending, XP) must happen now or not at all.
ACTION_EXPIRES, SETTINGS_EXPIRE = 300, 7 * 24 * 3600


def control_path():
    # The home folder is only looked up when needed; a supervised process may not have one.
    folder = Path(os.environ.get("DCBOTS_DASHBOARD_DIR") or Path.home() / ".mittelkap" / "dcbots" / "dashboard")
    if not folder.is_absolute():
        raise ValueError("Dashboard-Ablage muss ein absoluter Pfad sein.")
    # Passwords (as hashes) and sessions live here: other accounts of the same Linux computer stay outside.
    folder.mkdir(mode=0o700 if os.name == "posix" else 0o777, parents=True, exist_ok=True)
    return folder / "control.sqlite"


def wire(value):
    """Discord snowflakes must not be rounded by JavaScript."""
    if isinstance(value, dict):
        return {str(k): wire(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [wire(v) for v in value]
    if isinstance(value, int) and not isinstance(value, bool) and abs(value) > 2**53 - 1:
        return str(value)
    return value


class ControlBus:
    def __init__(self, path=None):
        self.db = sqlite3.connect(str(path or control_path()), timeout=10)
        self.db.row_factory = sqlite3.Row
        # The very first start: several programs create the file at once, and this switch does not wait by itself.
        for left in range(50, -1, -1):
            try:
                self.db.execute("PRAGMA journal_mode=WAL")
                break
            except sqlite3.OperationalError:
                if not left:
                    raise
                time.sleep(.1)
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS dashboard_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS dashboard_sessions (id TEXT PRIMARY KEY, csrf TEXT NOT NULL, expires REAL NOT NULL);
        CREATE TABLE IF NOT EXISTS dashboard_attempts (address TEXT NOT NULL, created REAL NOT NULL);
        CREATE TABLE IF NOT EXISTS dashboard_snapshots (bot TEXT PRIMARY KEY, updated REAL NOT NULL, payload TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS dashboard_actions (
          id TEXT PRIMARY KEY, bot TEXT NOT NULL, guild TEXT NOT NULL, kind TEXT NOT NULL,
          payload TEXT NOT NULL, created REAL NOT NULL, updated REAL NOT NULL,
          status TEXT NOT NULL DEFAULT 'pending', result TEXT, request_key TEXT UNIQUE NOT NULL);
        """)
        self.auth = DashboardAuth(self.db)

    def close(self):
        self.db.close()

    def meta(self, key):
        row = self.db.execute("SELECT value FROM dashboard_meta WHERE key=?", (key,)).fetchone()
        return row[0] if row else None

    def publish(self, bot, payload):
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO dashboard_snapshots VALUES (?,?,?)", (bot, time.time(), json.dumps(wire(payload), ensure_ascii=False)))

    def mark_offline(self, bot):
        """Keep the last known servers and settings, so the website stays readable while a bot is off."""
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            row = self.db.execute("SELECT payload FROM dashboard_snapshots WHERE bot=?", (bot,)).fetchone()
            payload = {**(json.loads(row[0]) if row else {"guilds": []}), "online": False}
            self.db.execute("INSERT OR REPLACE INTO dashboard_snapshots VALUES (?,?,?)", (bot, time.time(), json.dumps(payload, ensure_ascii=False)))

    def waiting_settings(self, bot):
        """(guild, patch) of every saved change the bot still has to take over, oldest first."""
        result = []
        for row in self.db.execute("SELECT bot,guild,kind,payload,actor_id,actor_version FROM dashboard_actions WHERE bot=? AND kind='settings' AND status='pending' AND created>=? ORDER BY rowid",
                                   (bot, time.time()-SETTINGS_EXPIRE)).fetchall():
            action = {**dict(row), "payload": json.loads(row["payload"])}
            try:
                self.authorize_queued(action)
            except ValueError:
                continue  # The bot will refuse this one, so nobody should see it as saved.
            result.append((action["guild"], action["payload"]["patch"]))
        return result

    def snapshots(self):
        return [{"bot": r["bot"], "updated": r["updated"], **json.loads(r["payload"])} for r in self.db.execute("SELECT * FROM dashboard_snapshots ORDER BY bot")]

    def enqueue(self, bot, guild, kind, payload, request_key, *, actor_id=None, actor_version=None):
        actor = self.auth.get(actor_id) if actor_id else None
        if actor_id:
            if not actor or not actor["enabled"] or actor["auth_version"] != actor_version:
                raise AuthorizationError("Das Webkonto wurde geändert. Bitte erneut anmelden.")
            authorize_action(actor, kind, payload, bot)
        identity = uuid.uuid4().hex
        now = time.time()
        with self.db:
            inserted = self.db.execute("INSERT OR IGNORE INTO dashboard_actions(id,bot,guild,kind,payload,created,updated,request_key,actor_id,actor_version,actor_username) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                            (identity, bot, str(guild), kind, json.dumps(payload), now, now, request_key, actor_id, actor_version or 0, actor["username"] if actor else None)).rowcount
        row = self.db.execute("SELECT * FROM dashboard_actions WHERE request_key=?", (request_key,)).fetchone()
        if (row["bot"], row["guild"], row["kind"], json.loads(row["payload"]), row["actor_id"]) != (bot, str(guild), kind, payload, actor_id):
            raise ValueError("Diese Anfragekennung wurde bereits für andere Daten verwendet.")
        if inserted:
            self.auth.audit(actor, "action_enqueued", row["id"], {"bot": bot, "guild": str(guild), "kind": kind})
        return row["id"]

    def lent_rights(self, identity):
        """Rights the owner gave for a limited time, see operator_api.py of the website. They count until the very end, also for an order that waited."""
        try:
            rows = self.db.execute("SELECT recht FROM operator_zeitrechte WHERE person=? AND bis>?", (identity, time.time())).fetchall()
        except sqlite3.OperationalError as exc:
            if "no such table" not in str(exc):
                raise
            return []  # The website makes this table when it starts.
        return small_permissions([row[0] for row in rows])[0]

    def authorize_queued(self, action):
        actor = self.auth.get(action.get("actor_id"))
        if not actor or not actor["enabled"] or actor["auth_version"] != action.get("actor_version"):
            raise AuthorizationError("Auftrag verworfen: Das Webkonto oder seine Rechte wurden seit der Beauftragung geändert.")
        if not actor["is_owner"]:
            actor["permissions"] = sorted({*actor["permissions"], *self.lent_rights(actor["id"])})
        authorize_action(actor, action["kind"], action["payload"], action.get("bot"))
        return actor

    def claim(self, bot):
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            self.db.execute("UPDATE dashboard_actions SET status='expired',result=?,updated=? WHERE status='pending' AND created<CASE kind WHEN 'settings' THEN ? ELSE ? END",
                            (json.dumps({"text": "Auftrag abgelaufen. Bot war nicht rechtzeitig verfügbar."}), time.time(), time.time()-SETTINGS_EXPIRE, time.time()-ACTION_EXPIRES))
            # Order of arrival, not the clock: two changes may share a time stamp and the clock may be set back.
            row = self.db.execute("SELECT * FROM dashboard_actions WHERE bot=? AND status='pending' ORDER BY rowid LIMIT 1", (bot,)).fetchone()
            if row:
                self.db.execute("UPDATE dashboard_actions SET status='running',updated=? WHERE id=?", (time.time(), row["id"]))
                return {**dict(row), "payload": json.loads(row["payload"])}

    def recover(self, bot):
        # Never replay moderation after a crash with an ambiguous result.
        with self.db:
            self.db.execute("UPDATE dashboard_actions SET status='unknown',result=?,updated=? WHERE bot=? AND status='running'",
                            (json.dumps({"text": "Bot wurde während der Bearbeitung beendet. Serverzustand prüfen; keine automatische Wiederholung."}), time.time(), bot))

    def finish(self, identity, result, status="done"):
        row = self.db.execute("SELECT actor_id,actor_username FROM dashboard_actions WHERE id=?", (identity,)).fetchone()
        with self.db:
            self.db.execute("UPDATE dashboard_actions SET status=?,result=?,updated=? WHERE id=?", (status, json.dumps(wire(result)), time.time(), identity))
        if row:
            self.auth.audit({"id": row["actor_id"], "username": row["actor_username"]}, "action_" + status, identity)

    def action(self, identity):
        row = self.db.execute("SELECT id,bot,guild,kind,status,result,created,updated,actor_id,actor_username FROM dashboard_actions WHERE id=?", (identity,)).fetchone()
        return {**dict(row), "result": json.loads(row["result"]) if row["result"] else None} if row else None
