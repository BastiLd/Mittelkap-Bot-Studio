from __future__ import annotations

import hashlib
import json
import sqlite3
import tempfile
import time
import unittest
from pathlib import Path

import aiohttp
from aiohttp.test_utils import TestClient, TestServer

from common import GUILD, HEADERS, PASSWORD, server
from botapp.control_bus import ControlBus
from botapp.dashboard_auth import AuthorizationError, password_record, password_matches


class AuthMigrationTests(unittest.TestCase):
    def test_legacy_password_is_preserved_exactly_and_old_sessions_are_discarded_once(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "control.sqlite"
            record = password_record(PASSWORD)
            old = sqlite3.connect(path)
            old.executescript("CREATE TABLE dashboard_meta(key TEXT PRIMARY KEY,value TEXT NOT NULL); CREATE TABLE dashboard_sessions(id TEXT PRIMARY KEY,csrf TEXT NOT NULL,expires REAL NOT NULL);")
            old.execute("INSERT INTO dashboard_meta VALUES ('password',?)", (record,))
            old.execute("INSERT INTO dashboard_sessions VALUES ('old','csrf',?)", (time.time()+600,))
            old.commit()
            old.close()
            first = ControlBus(path)
            try:
                owner = first.auth.get("owner")
                self.assertEqual(owner["username"], "basti")
                self.assertEqual(owner["password"], record)
                self.assertEqual(first.meta("password"), record)
                self.assertTrue(password_matches(PASSWORD, owner["password"]))
                self.assertEqual(first.db.execute("SELECT COUNT(*) FROM dashboard_sessions").fetchone()[0], 0)
                first.db.execute("INSERT INTO dashboard_sessions VALUES ('new','csrf',?,'owner',1)", (time.time()+600,))
                first.db.commit()
                second = ControlBus(path)
                try:
                    self.assertEqual(second.db.execute("SELECT COUNT(*) FROM dashboard_sessions").fetchone()[0], 1)
                finally:
                    second.close()
            finally:
                first.close()


class MultiuserHTTPTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.app = server.create_app(Path(self.temp.name)/"control.sqlite", public_url="http://dashboard.test")
        self.client = TestClient(TestServer(self.app), cookie_jar=aiohttp.DummyCookieJar())
        await self.client.start_server()
        response = await self.request("POST", "/api/setup", {"password": PASSWORD})
        self.owner = await self.identity(response)
        self.app["bus"].publish("jarvis", {"online": True, "name": "Jarvis", "schema": {"birthday_time": {"label": "Uhrzeit"}}, "template_labels": {"welcome": "Willkommen"}, "command_defaults": {"help": ["hilfe", "Hilfe öffnen"]}, "guilds": [{
            "id": GUILD, "name": "Server", "icon": None, "owner_present": True,
            "settings": {"birthday_time": "00:00", "admin_role_ids": ["123"], "embed_templates": {"welcome": {"title": "Hallo"}}},
            "stats": {"members": 4, "active_members": 2, "messages": 999},
            "members": [{"id": "123", "name": "Privater Name"}], "roles": [{"id": "77", "name": "Mod"}],
            "channels": [{"id": "456", "name": "logs"}], "events": [{"text": "Vertraulicher Inhalt"}],
            "moderation": [{"reason": "Vertraulicher Grund"}], "leaders": [{"name": "Mitglied", "xp": 1}], "index_count": 2, "scans": []}]})

    async def asyncTearDown(self):
        await self.client.close()
        self.temp.cleanup()

    async def request(self, method, path, data=None, auth=None):
        headers = dict(HEADERS)
        if auth:
            headers.update({"Cookie": server.COOKIE+"="+auth["cookie"], "X-CSRF-Token": auth["csrf"]})
        return await self.client.request(method, path, json=data, headers=headers)

    async def identity(self, response):
        self.assertEqual(response.status, 200, await response.text())
        data = await response.json()
        return {**data, "cookie": response.cookies[server.COOKIE].value}

    async def create_user(self, permissions, username="moderator"):
        response = await self.request("POST", "/api/users", {"username": username, "display_name": "Test Moderator", "password": PASSWORD, "permissions": permissions}, self.owner)
        self.assertEqual(response.status, 201, await response.text())
        user = (await response.json())["user"]
        auth = await self.identity(await self.request("POST", "/api/login", {"username": username, "password": PASSWORD}))
        return user, auth

    def action(self, kind="settings", payload=None, key="request-1234567890"):
        return {"bot": "jarvis", "guild": GUILD, "kind": kind, "payload": payload or {"patch": {"embed_templates": {"welcome": {"title": "Neu"}}}}, "request_key": key}

    async def test_ordinary_user_cannot_manage_accounts_and_owner_cannot_be_disabled(self):
        user, auth = await self.create_user(["view.overview"])
        for method, path, data in (("GET", "/api/users", None), ("POST", "/api/users", {"username": "newuser"}),
                                   ("PATCH", "/api/users/"+user["id"], {"permissions": ["moderate.ban"]})):
            response = await self.request(method, path, data, auth)
            self.assertEqual(response.status, 403)
        for patch in ({"enabled": False}, {"permissions": []}, {"username": "other"}, {"is_owner": False}):
            response = await self.request("PATCH", "/api/users/owner", patch, self.owner)
            self.assertEqual(response.status, 400)
        response = await self.request("GET", "/api/users", auth=self.owner)
        body = await response.json()
        self.assertEqual(len(body["users"]), 2)
        self.assertEqual(sum(u["is_owner"] for u in body["users"]), 1)
        self.assertTrue(all("password" not in u for u in body["users"]))
        self.assertNotIn(PASSWORD, json.dumps(body))

    async def test_overview_does_not_leak_settings_logs_members_or_activity(self):
        _, auth = await self.create_user(["view.overview"])
        response = await self.request("GET", "/api/state", auth=auth)
        body = await response.json()
        guild = body["bots"][0]["guilds"][0]
        for key in ("settings", "events", "moderation", "members", "roles", "leaders", "channels", "scans"):
            self.assertNotIn(key, guild)
        self.assertNotIn("messages", guild["stats"])
        self.assertNotIn("Vertraulich", json.dumps(body))
        self.assertEqual(guild["stats"]["members"], 4)

    async def test_editor_sees_only_editable_settings_and_cannot_mix_in_privileged_changes(self):
        _, auth = await self.create_user(["edit.embeds"])
        response = await self.request("GET", "/api/state", auth=auth)
        c = (await response.json())["bots"][0]["guilds"][0]["settings"]
        self.assertEqual(set(c), {"embed_templates"})
        for patch in ({"admin_role_ids": ["1"]}, {"embed_templates": {}, "channels": {"logs": "456"}}):
            result = await self.request("POST", "/api/actions", self.action(payload={"patch": patch}), auth)
            self.assertEqual(result.status, 403)
        result = await self.request("POST", "/api/actions", self.action(), auth)
        self.assertEqual(result.status, 202)

    async def test_action_author_comes_from_session_and_other_accounts_cannot_read_result(self):
        user, auth = await self.create_user(["edit.embeds"])
        data = self.action()
        data["actor_id"] = "owner"
        data["payload"]["actor_id"] = "owner"
        response = await self.request("POST", "/api/actions", data, auth)
        self.assertEqual(response.status, 202)
        ident = (await response.json())["id"]
        queued = self.app["bus"].claim("jarvis")
        self.assertEqual(queued["actor_id"], user["id"])
        self.assertEqual(queued["actor_username"], "moderator")
        self.app["bus"].finish(ident, {"text": "Fertig"})
        _, outsider = await self.create_user(["view.overview"], "outsider")
        denied = await self.request("GET", "/api/actions/"+ident, auth=outsider)
        self.assertEqual(denied.status, 403)
        owner = await self.request("GET", "/api/actions/"+ident, auth=self.owner)
        self.assertEqual(owner.status, 200)

    async def test_revocation_invalidates_sessions_and_already_queued_work(self):
        user, auth = await self.create_user(["edit.embeds"])
        queued = await self.request("POST", "/api/actions", self.action(), auth)
        self.assertEqual(queued.status, 202)
        action = self.app["bus"].claim("jarvis")
        change = await self.request("PATCH", "/api/users/"+user["id"], {"permissions": ["view.overview"]}, self.owner)
        self.assertEqual(change.status, 200)
        expired = await self.request("GET", "/api/state", auth=auth)
        self.assertEqual(expired.status, 401)
        with self.assertRaises(AuthorizationError):
            self.app["bus"].authorize_queued(action)
        fresh = await self.identity(await self.request("POST", "/api/login", {"username": user["username"], "password": PASSWORD}))
        denied = await self.request("POST", "/api/actions", self.action(key="request-9876543210"), fresh)
        self.assertEqual(denied.status, 403)

    async def test_disabling_account_blocks_login_and_queued_execution(self):
        user, auth = await self.create_user(["run.scan"])
        response = await self.request("POST", "/api/actions", self.action(kind="scan", payload={}), auth)
        self.assertEqual(response.status, 202)
        action = self.app["bus"].claim("jarvis")
        disabled = await self.request("PATCH", "/api/users/"+user["id"], {"enabled": False}, self.owner)
        self.assertEqual(disabled.status, 200)
        response = await self.request("POST", "/api/login", {"username": user["username"], "password": PASSWORD})
        self.assertEqual(response.status, 401)
        with self.assertRaises(AuthorizationError):
            self.app["bus"].authorize_queued(action)

    async def test_own_password_change_preserves_owner_password_and_owner_can_reset_other(self):
        user, auth = await self.create_user(["view.overview"])
        owner_record = self.app["bus"].auth.get("owner")["password"]
        changed = await self.request("POST", "/api/password", {"current_password": PASSWORD, "password": "Changed-test-password-2026"}, auth)
        self.assertEqual(changed.status, 200)
        self.assertEqual(self.app["bus"].auth.get("owner")["password"], owner_record)
        self.assertTrue(password_matches("Changed-test-password-2026", self.app["bus"].auth.get(user["id"])["password"]))
        old = await self.request("GET", "/api/state", auth=auth)
        self.assertEqual(old.status, 401)
        reset = await self.request("PATCH", "/api/users/"+user["id"], {"password": "Reset-test-password-2026"}, self.owner)
        self.assertEqual(reset.status, 200)
        self.assertTrue(password_matches("Reset-test-password-2026", self.app["bus"].auth.get(user["id"])["password"]))

    async def test_preferences_are_personal_and_auth_exposes_no_password_or_session_hash(self):
        _, auth = await self.create_user(["view.overview"])
        result = await self.request("PATCH", "/api/preferences", {"theme": "paper", "identity_order": "id", "reduced_motion": True}, auth)
        self.assertEqual(result.status, 200)
        self.assertEqual((await result.json())["preferences"], {"theme": "paper", "identity_order": "id", "reduced_motion": True, "tours": []})
        owner = await self.request("GET", "/api/auth", auth=self.owner)
        self.assertEqual((await owner.json())["user"]["preferences"]["theme"], "retro")
        response = await self.request("GET", "/api/auth", auth=auth)
        body = await response.json()
        self.assertNotIn("password", body["user"])
        self.assertNotIn(PASSWORD, json.dumps(body))
        self.assertNotIn(hashlib.sha256(auth["cookie"].encode()).hexdigest(), json.dumps(body))
        self.assertEqual(body["user"]["preferences"]["theme"], "paper")

    async def test_seen_tours_are_remembered_per_account_and_validated(self):
        _, auth = await self.create_user(["social.view"])
        fresh = await (await self.request("GET", "/api/auth", auth=auth)).json()
        self.assertEqual(fresh["user"]["preferences"]["tours"], [])
        seen = await self.request("PATCH", "/api/preferences", {"tours": ["social", "social", "discord"]}, auth)
        self.assertEqual(seen.status, 200)
        self.assertEqual((await seen.json())["user"]["preferences"]["tours"], ["social", "discord"])
        for bad in ("social", None, {"social": True}, [1], [""], ["Social Media"], ["a" * 41], ["../x"], ["social\n"], ["x"] * 51):
            refused = await self.request("PATCH", "/api/preferences", {"tours": bad}, auth)
            self.assertEqual(refused.status, 400, bad)
        # Another setting must not wipe the list, and nobody else gets it.
        await self.request("PATCH", "/api/preferences", {"theme": "dark"}, auth)
        body = await (await self.request("GET", "/api/auth", auth=auth)).json()
        self.assertEqual((body["user"]["preferences"]["tours"], body["user"]["preferences"]["theme"]), (["social", "discord"], "dark"))
        owner = await (await self.request("GET", "/api/auth", auth=self.owner)).json()
        self.assertEqual(owner["user"]["preferences"]["tours"], [])

    async def test_moderation_permissions_are_specific_and_owner_target_remains_protected(self):
        _, auth = await self.create_user(["moderate.timeout"])
        payload = {"command": "ban", "target": "123", "reason": "Test", "confirm": True}
        denied = await self.request("POST", "/api/actions", self.action(kind="moderation", payload=payload), auth)
        self.assertEqual(denied.status, 403)
        payload["command"] = "timeout"
        accepted = await self.request("POST", "/api/actions", self.action(kind="moderation", payload=payload), auth)
        self.assertEqual(accepted.status, 202)

    async def test_card_preview_is_private_png_and_requires_design_or_send_permission(self):
        _, viewer = await self.create_user(["view.overview"])
        payload = {"kind": "welcome", "title": "Willkommen", "name": "Beispiel", "style": {"preset": "terminal"}}
        denied = await self.request("POST", "/api/card-preview", payload, viewer)
        self.assertEqual(denied.status, 403)
        preview = await self.request("POST", "/api/card-preview", payload, self.owner)
        self.assertEqual(preview.status, 200, await preview.text() if preview.status != 200 else "")
        self.assertEqual(preview.content_type, "image/png")
        self.assertTrue((await preview.read()).startswith(b"\x89PNG"))
        self.assertIn("blob:", preview.headers["Content-Security-Policy"])
        payload["title"] = None
        default_heading = await self.request("POST", "/api/card-preview", payload, self.owner)
        self.assertEqual(default_heading.status, 200)
        self.assertTrue((await default_heading.read()).startswith(b"\x89PNG"))

    async def test_send_and_sync_rights_include_public_metadata_without_settings(self):
        _, sender = await self.create_user(["send.messages"])
        response = await self.request("GET", "/api/state", auth=sender)
        bot = (await response.json())["bots"][0]
        self.assertEqual(bot["template_labels"], {"welcome": "Willkommen"})
        self.assertNotIn("settings", bot["guilds"][0])
        _, syncer = await self.create_user(["run.sync"], "syncuser")
        response = await self.request("GET", "/api/state", auth=syncer)
        bot = (await response.json())["bots"][0]
        self.assertEqual(bot["command_defaults"]["help"][0], "hilfe")
        self.assertNotIn("settings", bot["guilds"][0])


if __name__ == "__main__":
    unittest.main()
