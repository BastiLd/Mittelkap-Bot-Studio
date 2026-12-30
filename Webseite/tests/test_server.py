from __future__ import annotations

import asyncio
import hashlib
import io
import json
import sqlite3
import tempfile
import time
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import aiohttp
from aiohttp.test_utils import TestClient, TestServer

from common import GUILD, ORIGIN, PASSWORD, server


class DashboardHTTPTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.clients = []
        self.client, self.app = await self.make_client()
        self.headers = {"Host": "dashboard.test", "Origin": ORIGIN}

    async def make_client(self, setup_key="", public_url=ORIGIN):
        app = server.create_app(Path(self.temp.name) / f"control-{len(self.clients)}.sqlite", public_url=public_url, setup_key=setup_key)
        client = TestClient(TestServer(app), cookie_jar=aiohttp.CookieJar(unsafe=True))
        self.clients.append(client)
        await client.start_server()
        return client, app

    async def asyncTearDown(self):
        for client in reversed(self.clients):
            await client.close()
        self.temp.cleanup()

    async def setup_password(self, client=None, extra=None):
        client = client or self.client
        response = await client.post("/api/setup", headers=self.headers, json={"password": PASSWORD, **(extra or {})})
        self.assertEqual(response.status, 200, await response.text())
        return (await response.json())["csrf"], response.cookies[server.COOKIE].value

    async def post(self, path, data, csrf=None, **headers):
        request_headers = {**self.headers, **headers}
        if csrf is not None:
            request_headers["X-CSRF-Token"] = csrf
        return await self.client.post(path, json=data, headers=request_headers)

    def publish_bot(self, online=True):
        self.app["bus"].publish("jarvis", {"online": online, "guilds": [{"id": GUILD}]})

    def action_payload(self, key="request-key-12345678", **changes):
        return {"bot": "jarvis", "guild": GUILD, "kind": "settings", "payload": {"patch": {"birthday_time": "00:00"}}, "request_key": key, **changes}

    async def test_xp_requires_confirmation_and_queues_authenticated_actor(self):
        csrf, _ = await self.setup_password()
        self.publish_bot()
        payload = self.action_payload(kind="xp", payload={"operation":"add","scope":"all","amount":100,"reason":"Test event"})
        denied = await self.post("/api/actions", payload, csrf)
        self.assertEqual(denied.status, 400)
        payload["payload"]["confirm"] = True
        response = await self.post("/api/actions", payload, csrf)
        self.assertEqual(response.status, 202, await response.text())
        row = self.app["bus"].action((await response.json())["id"])
        self.assertEqual(row["actor_id"], "owner")
        self.assertEqual(row["kind"], "xp")

    async def test_first_setup_hashes_password_and_session_and_refuses_second_setup(self):
        response = await self.client.get("/api/auth", headers=self.headers)
        info = await response.json()
        self.assertFalse(info["configured"])
        self.assertFalse(info["authenticated"])
        self.assertIsNone(info["user"])
        self.assertTrue(info["permission_catalog"])
        invalid = await self.post("/api/setup", {"password": "short"})
        self.assertEqual(invalid.status, 400)
        self.assertIsNone(self.app["bus"].meta("password"))
        csrf, cookie = await self.setup_password()
        stored = self.app["bus"].meta("password")
        self.assertNotIn(PASSWORD, stored)
        self.assertTrue(server.password_matches(PASSWORD, stored))
        self.assertFalse(server.password_matches("anderes-passwort", stored))
        sessions = list(self.app["bus"].db.execute("SELECT * FROM dashboard_sessions"))
        self.assertEqual(len(sessions), 1)
        self.assertEqual(sessions[0]["id"], hashlib.sha256(cookie.encode()).hexdigest())
        self.assertEqual(sessions[0]["csrf"], csrf)
        second = await self.post("/api/setup", {"password": "Ein-anders-Passwort-2026"})
        self.assertEqual(second.status, 409)
        self.assertEqual(self.app["bus"].meta("password"), stored)

    async def test_missing_authentication_and_csrf_are_rejected(self):
        response = await self.client.get("/api/state", headers=self.headers)
        self.assertEqual(response.status, 401)
        response = await self.post("/api/actions", self.action_payload())
        self.assertEqual(response.status, 401)
        csrf, _ = await self.setup_password()
        self.publish_bot()
        for token in (None, "not-the-session-token"):
            response = await self.post("/api/actions", self.action_payload(), token)
            self.assertEqual(response.status, 403)
        valid = await self.post("/api/actions", self.action_payload(), csrf)
        self.assertEqual(valid.status, 202)

    async def test_foreign_host_origin_missing_origin_and_form_requests_rejected(self):
        csrf, _ = await self.setup_password()
        foreign_host = await self.client.get("/api/auth", headers={"Host": "evil.example"})
        self.assertEqual(foreign_host.status, 403)
        foreign = await self.post("/api/logout", {}, csrf, Origin="https://evil.example")
        self.assertEqual(foreign.status, 403)
        missing = await self.client.post("/api/logout", json={}, headers={"Host": "dashboard.test", "X-CSRF-Token": csrf})
        self.assertEqual(missing.status, 403)
        form = await self.client.post("/api/logout", data="anything", headers={**self.headers, "X-CSRF-Token": csrf})
        self.assertEqual(form.status, 415)
        self.assertEqual(self.app["bus"].db.execute("SELECT COUNT(*) FROM dashboard_sessions").fetchone()[0], 1)

    async def test_concurrent_failed_logins_reserve_rate_limit_before_password_work(self):
        await self.setup_password()
        self.client.session.cookie_jar.clear()
        def slow_failed_password(*_):
            time.sleep(.05)
            return False
        with patch.object(server, "password_matches", side_effect=slow_failed_password) as verify:
            results = await asyncio.gather(*(self.post("/api/login", {"password": "invalid-password"}) for _ in range(12)))
        statuses = [r.status for r in results]
        for response in results:
            await response.read()
        self.assertEqual(statuses.count(401), 5)
        self.assertEqual(statuses.count(429), 7)
        self.assertEqual(verify.call_count, 5)

    async def test_correct_login_logout_and_security_headers(self):
        csrf, _ = await self.setup_password()
        logout = await self.post("/api/logout", {}, csrf)
        self.assertEqual(logout.status, 200)
        self.assertEqual(self.app["bus"].db.execute("SELECT COUNT(*) FROM dashboard_sessions").fetchone()[0], 0)
        login = await self.post("/api/login", {"password": PASSWORD})
        self.assertEqual(login.status, 200)
        cookie = login.cookies[server.COOKIE]
        self.assertTrue(cookie["httponly"])
        self.assertEqual(cookie["samesite"], "Strict")
        self.assertEqual(login.headers["Cache-Control"], "no-store")
        self.assertEqual(login.headers["X-Frame-Options"], "DENY")
        self.assertIn("frame-ancestors 'none'", login.headers["Content-Security-Policy"])
        state = await self.client.get("/api/state", headers=self.headers)
        self.assertEqual(state.status, 200)
        self.assertEqual((await state.json())["owner_id"], "965593518745731152")

    async def test_password_change_invalidates_previous_session(self):
        csrf, old_cookie = await self.setup_password()
        denied = await self.post("/api/password", {"current_password": "wrong", "password": "Ein-neues-Passwort-2026"}, csrf)
        self.assertEqual(denied.status, 403)
        changed = await self.post("/api/password", {"current_password": PASSWORD, "password": "Ein-neues-Passwort-2026"}, csrf)
        self.assertEqual(changed.status, 200)
        self.assertNotEqual(changed.cookies[server.COOKIE].value, old_cookie)
        self.assertEqual(self.app["bus"].db.execute("SELECT COUNT(*) FROM dashboard_sessions").fetchone()[0], 1)
        async with aiohttp.ClientSession(cookie_jar=aiohttp.DummyCookieJar()) as stale:
            response = await stale.get(self.client.make_url("/api/state"), headers={**self.headers, "Cookie": f"{server.COOKIE}={old_cookie}"})
            self.assertEqual(response.status, 401)
            await response.read()
        self.assertFalse(server.password_matches(PASSWORD, self.app["bus"].meta("password")))

    async def test_setup_key_is_required_and_https_cookie_is_secure(self):
        secure, app = await self.make_client(setup_key="one-time-setup-test-key", public_url="https://dashboard.test")
        headers = {"Host": "dashboard.test", "Origin": "https://dashboard.test"}
        info = await secure.get("/api/auth", headers=headers)
        self.assertTrue((await info.json())["setup_key_required"])
        for key in (None, "incorrect"):
            denied = await secure.post("/api/setup", headers=headers, json={"password": PASSWORD, "setup_key": key})
            self.assertEqual(denied.status, 403)
        accepted = await secure.post("/api/setup", headers=headers, json={"password": PASSWORD, "setup_key": "one-time-setup-test-key"})
        self.assertEqual(accepted.status, 200)
        self.assertTrue(accepted.cookies[server.COOKIE]["secure"])
        self.assertNotIn("one-time-setup-test-key", app["bus"].meta("password"))

    async def test_additional_https_address_keeps_lan_and_rejects_other_origins(self):
        with patch.dict(server.os.environ, {'DASHBOARD_ADDITIONAL_URLS': 'https://studio.example.test'}):
            client, app = await self.make_client()
        for host in ('dashboard.test', 'studio.example.test'):
            response = await client.get('/api/auth', headers={'Host': host})
            self.assertEqual(response.status, 200)
        response = await client.get('/api/auth', headers={'Host': 'unapproved.example.test'})
        self.assertEqual(response.status, 403)
        await self.setup_password(client=client)
        for origin, host, secure in [('https://studio.example.test', 'studio.example.test', True), (ORIGIN, 'dashboard.test', False)]:
            response = await client.post('/api/login', headers={'Host': host, 'Origin': origin}, json={'password': PASSWORD})
            self.assertEqual(response.status, 200)
            self.assertEqual(bool(response.cookies[server.COOKIE]['secure']), secure)
        response = await client.post('/api/login', headers={'Host': 'studio.example.test', 'Origin': 'https://evil.example.test'}, json={'password': PASSWORD})
        self.assertEqual(response.status, 403)

    async def test_idempotent_http_queue_is_consumed_once_and_status_returns_result(self):
        csrf, _ = await self.setup_password()
        self.publish_bot()
        first = await self.post("/api/actions", self.action_payload(), csrf)
        second = await self.post("/api/actions", self.action_payload(), csrf)
        self.assertEqual(first.status, 202)
        self.assertEqual(second.status, 202)
        identity = (await first.json())["id"]
        self.assertEqual((await second.json())["id"], identity)
        changed = await self.post("/api/actions", self.action_payload(payload={"patch": {"birthday_time": "09:00"}}), csrf)
        self.assertEqual(changed.status, 400)
        task = self.app["bus"].claim("jarvis")
        self.assertEqual(task["id"], identity)
        self.assertEqual(task["payload"]["patch"]["birthday_time"], "00:00")
        self.assertIsNone(self.app["bus"].claim("jarvis"))
        self.app["bus"].finish(identity, {"text": "Gespeichert"})
        status = await self.client.get("/api/actions/" + identity, headers=self.headers)
        body = await status.json()
        self.assertEqual(body["status"], "done")
        self.assertEqual(body["result"]["text"], "Gespeichert")

    async def test_unknown_guild_offline_stale_bot_and_unconfirmed_action_are_rejected(self):
        csrf, _ = await self.setup_password()
        ban = {"kind": "moderation", "payload": {"target": "123", "command": "ban", "confirm": True}}
        self.publish_bot(online=False)
        offline = await self.post("/api/actions", self.action_payload(**ban), csrf)
        self.assertEqual(offline.status, 400)
        self.assertIn("aus", (await offline.json())["error"])
        self.publish_bot()
        unknown = await self.post("/api/actions", self.action_payload(guild="999"), csrf)
        self.assertEqual(unknown.status, 400)
        unconfirmed = await self.post("/api/actions", self.action_payload(kind="moderation", payload={"target": "123", "command": "ban"}), csrf)
        self.assertEqual(unconfirmed.status, 400)
        # A bot that crashed never says goodbye. Its last report is simply too old.
        with self.app["bus"].db:
            self.app["bus"].db.execute("UPDATE dashboard_snapshots SET updated=?", (time.time()-60,))
        stale = await self.post("/api/actions", self.action_payload(**ban), csrf)
        self.assertEqual(stale.status, 400)
        unknown = await self.post("/api/actions", self.action_payload(guild="999"), csrf)
        self.assertEqual(unknown.status, 400)
        self.assertEqual(self.app["bus"].db.execute("SELECT COUNT(*) FROM dashboard_actions").fetchone()[0], 0)

    async def test_settings_may_wait_while_the_bot_is_off(self):
        csrf, _ = await self.setup_password()
        self.publish_bot()
        running = await (await self.post("/api/actions", self.action_payload(key="request-key-running1"), csrf)).json()
        self.assertIs(running["waiting"], False)
        self.publish_bot(online=False)
        response = await self.post("/api/actions", self.action_payload(key="request-key-waiting1"), csrf)
        self.assertEqual(response.status, 202, await response.text())
        self.assertIs((await response.json())["waiting"], True)

    async def test_unreadable_requests_get_one_plain_sentence(self):
        csrf, _ = await self.setup_password()
        self.publish_bot()
        order = json.dumps(self.action_payload(payload={"patch": {"messages": {"welcome": "HIER"}}}))
        bodies = {
            "empty": b"", "broken": b"{", "list": b"[]", "null": b"null", "not UTF-8": b'{"a":"\xff"}', "UTF-16": '{"a":1}'.encode("utf-16"),
            "endless brackets": b"[" * 100_000, "huge number": b'{"password":' + b"9" * 5000 + b"}",
            # Accepted, these would break the reports of the bot or the page of everyone.
            "half character": order.replace("HIER", "\\ud800").encode(), "endless value": order.replace('"HIER"', "1e999").encode(),
            "no number": order.replace('"HIER"', "NaN").encode(), "deep nesting": order.replace('"HIER"', '{"a":' * 400 + "1" + "}" * 400).encode()}
        for path in ("/api/actions", "/api/password", "/api/login"):
            for name, body in bodies.items():
                with self.subTest(path=path, body=name):
                    response = await self.client.post(path, data=body, headers={**self.headers, "X-CSRF-Token": csrf, "Content-Type": "application/json"})
                    self.assertEqual(response.status, 400, await response.text())
                    self.assertEqual((await response.json())["error"], server.UNREADABLE)
                with self.app["bus"].db:
                    self.app["bus"].db.execute("DELETE FROM dashboard_attempts")
        self.assertEqual(self.app["bus"].db.execute("SELECT COUNT(*) FROM dashboard_actions").fetchone()[0], 0)
        strange = await self.client.post("/api/logout", data=b"{}", headers={**self.headers, "X-CSRF-Token": csrf, "Content-Type": "application/json; charset=foo"})
        self.assertEqual(strange.status, 200)

    async def test_too_long_request_is_explained(self):
        csrf, _ = await self.setup_password()
        response = await self.post("/api/card-preview", {"title": "x" * server.BODY_LIMIT}, csrf)
        self.assertEqual(response.status, 413)
        self.assertIn("zu viel Text", (await response.json())["error"])

    async def test_wrong_types_never_show_the_words_of_python(self):
        csrf, _ = await self.setup_password()
        self.publish_bot()
        cases = [("/api/actions", self.action_payload(**change)) for change in ({"bot": []}, {"bot": None}, {"kind": {}}, {"request_key": 5}, {"request_key": None}, {"guild": []}, {"payload": []},
                                                                               {"kind": "moderation", "payload": {"confirm": True, "command": []}})]
        cases += [("/api/actions", {}), ("/api/password", {"current_password": PASSWORD}), ("/api/users", {}), ("/api/users", {"username": [], "password": PASSWORD}),
                  ("/api/card-preview", {"kind": []}), ("/api/card-preview", {"kind": "welcome", "style": {"font": []}}), ("/api/card-preview", {"kind": "welcome", "style": {"heading": "Hallo {name"}})]
        for path, data in cases:
            with self.subTest(path=path, data=data):
                response = await self.post(path, data, csrf)
                self.assertEqual(response.status, 400, await response.text())
                self.assertNotRegex((await response.json())["error"], "expected|unhashable|argument|string|object|must|^'")

    async def test_umlauts_and_spaces_in_secrets(self):
        client, _ = await self.make_client(setup_key=" Schlüssel-für-den-Test \n")
        wrong = await client.post("/api/setup", headers=self.headers, json={"password": PASSWORD, "setup_key": "Schlussel"})
        self.assertEqual(wrong.status, 403)
        await self.setup_password(client, {"setup_key": "Schlüssel-für-den-Test "})
        await self.setup_password()
        response = await self.post("/api/logout", {}, "ü")
        self.assertEqual(response.status, 403)

    async def test_own_login_does_not_reset_the_limit_for_guessing_another_password(self):
        await self.setup_password()
        bus = self.app["bus"]
        bus.auth.create_user(bus.auth.get("owner"), username="helferin", display_name="Helferin", record=server.password_record(PASSWORD), permissions=[])
        statuses = []
        for number in range(8):
            statuses.append((await self.post("/api/login", {"username": "basti", "password": f"geraten-{number}-geraten"})).status)
            if number < 4:
                own = await self.post("/api/login", {"username": "helferin", "password": PASSWORD})
                self.assertEqual(own.status, 200)
        self.assertEqual(statuses, [401] * 5 + [429] * 3)

    async def test_many_correct_logins_are_never_blocked(self):
        await self.setup_password()
        for _ in range(7):
            self.assertEqual((await self.post("/api/login", {"password": PASSWORD})).status, 200)

    async def test_busy_storage_is_explained(self):
        csrf, _ = await self.setup_password()
        self.app["bus"].db.execute("PRAGMA busy_timeout=20")
        other = sqlite3.connect(Path(self.temp.name) / "control-0.sqlite")
        try:
            other.execute("BEGIN IMMEDIATE")
            with redirect_stdout(io.StringIO()):
                response = await self.post("/api/logout", {}, csrf)
            self.assertEqual(response.status, 503)
            self.assertIn("gleich noch einmal", (await response.json())["error"])
            other.rollback()
            self.assertEqual((await self.post("/api/logout", {}, csrf)).status, 200)
        finally:
            other.close()

    async def test_address_written_with_capital_letters_works(self):
        client, _ = await self.make_client(public_url="http://Dashboard.TEST")
        await self.setup_password(client)

    async def test_unknown_order_number_is_explained(self):
        await self.setup_password()
        response = await self.client.get("/api/actions/gibt-es-nicht", headers=self.headers)
        self.assertEqual(response.status, 404)
        self.assertIn("nicht gefunden", (await response.json())["error"])

    async def test_expired_session_is_not_accepted(self):
        await self.setup_password()
        with self.app["bus"].db:
            self.app["bus"].db.execute("UPDATE dashboard_sessions SET expires=?", (time.time()-1,))
        expired = await self.client.get("/api/state", headers=self.headers)
        self.assertEqual(expired.status, 401)
        info = await self.client.get("/api/auth", headers=self.headers)
        self.assertFalse((await info.json())["authenticated"])

    # --- the owner signs somebody out
    UNKNOWN = {"error": "Bitte melde dich zuerst an."}
    GONE = {"error": "Du wurdest abgemeldet. Melde dich einfach wieder an.", "signed_out": True}

    async def somebody(self, name="freund"):
        """A second person with two browsers. -> (csrf of the owner, id, [cookie, cookie])"""
        csrf, _ = await self.setup_password()
        auth = self.app["bus"].auth
        user = auth.create_user(auth.get("owner"), username=name, display_name="Freund", record=server.password_record(PASSWORD), permissions=["social.view.chat"])
        return csrf, user["id"], [await self.sign_in(name), await self.sign_in(name)]

    async def sign_in(self, name):
        async with aiohttp.ClientSession(cookie_jar=aiohttp.DummyCookieJar()) as browser:
            answer = await browser.post(self.client.make_url("/api/login"), json={"username": name, "password": PASSWORD}, headers=self.headers)
            self.assertEqual(answer.status, 200, await answer.text())
            return answer.cookies[server.COOKIE].value

    async def look(self, cookie, path="/api/state"):
        async with aiohttp.ClientSession(cookie_jar=aiohttp.DummyCookieJar()) as browser:
            answer = await browser.get(self.client.make_url(path), headers={**self.headers, **({"Cookie": f"{server.COOKIE}={cookie}"} if cookie else {})})
            return answer.status, await answer.json()

    async def test_signed_out_by_the_owner_says_so(self):
        csrf, person, browsers = await self.somebody()
        before = await self.look("ausgedacht", "/api/auth")
        self.assertEqual((await self.post("/api/operator/aktion", {"art": "abmelden", "person": person}, csrf)).status, 200)
        for cookie in browsers:
            self.assertEqual(await self.look(cookie), (401, self.GONE))
            status, info = await self.look(cookie, "/api/auth")
            self.assertEqual((status, info["authenticated"], info["user"], info["signed_out"]), (200, False, None, True))
        # A stranger learns nothing: same answers as before, with and without a cookie.
        for cookie in ("", "ausgedacht", browsers[0] + "x", hashlib.sha256(browsers[0].encode()).hexdigest()):
            self.assertEqual(await self.look(cookie), (401, self.UNKNOWN))
            self.assertEqual(await self.look(cookie, "/api/auth"), before)
        self.assertNotIn("signed_out", before[1])
        # Signed in again everything is as always, and the owner himself was never touched.
        again = await self.sign_in("freund")
        self.assertEqual((await self.look(again))[0], 200)
        self.assertEqual((await self.client.get("/api/state", headers=self.headers)).status, 200)

    async def test_only_the_owner_signing_out_counts(self):
        csrf, person, (first, second) = await self.somebody()
        bus = self.app["bus"]
        with bus.db:  # The time ran out.
            bus.db.execute("UPDATE dashboard_sessions SET expires=? WHERE id=?", (time.time() - 1, hashlib.sha256(first.encode()).hexdigest()))
        self.assertEqual((await self.post("/api/operator/aktion", {"art": "abmelden", "person": person}, csrf)).status, 200)
        self.assertEqual(await self.look(first), (401, self.UNKNOWN))
        self.assertEqual(await self.look(second), (401, self.GONE))
        third = await self.sign_in("freund")  # New rights end a sign-in, too, but that is something else.
        self.assertEqual((await self.client.patch(f"/api/users/{person}", json={"permissions": ["social.view.chat", "social.probe"]}, headers={**self.headers, "X-CSRF-Token": csrf})).status, 200)
        self.assertEqual(await self.look(third), (401, self.UNKNOWN))
        fourth = await self.sign_in("freund")
        self.assertEqual((await self.post("/api/operator/aktion", {"art": "abmelden", "person": "gibt-es-nicht"}, csrf)).status // 100, 4)
        self.assertEqual((await self.look(fourth))[0], 200)
        self.assertEqual((await self.post("/api/operator/aktion", {"art": "sperren", "person": person}, csrf)).status, 200)
        # With a closed account "sign in again" would be wrong, also for whoever was signed out before.
        for cookie in (second, fourth):
            self.assertEqual(await self.look(cookie), (401, self.UNKNOWN))

    async def test_signing_oneself_out_is_nothing_special(self):
        _, cookie = await self.setup_password()
        csrf = (await (await self.client.get("/api/auth", headers=self.headers)).json())["csrf"]
        self.assertEqual((await self.post("/api/logout", {}, csrf)).status, 200)
        self.assertEqual(await self.look(cookie), (401, self.UNKNOWN))

    async def test_broken_orders_of_the_owner_are_explained_as_before(self):
        csrf, _ = await self.setup_password()
        answer = await self.client.post("/api/operator/aktion", data=b"{kaputt", headers={**self.headers, "Content-Type": "application/json", "X-CSRF-Token": csrf})
        self.assertEqual(answer.status, 400)
        self.assertTrue((await answer.json())["error"])


if __name__ == "__main__":
    unittest.main()
