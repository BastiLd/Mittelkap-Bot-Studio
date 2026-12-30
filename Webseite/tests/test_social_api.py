from __future__ import annotations

import asyncio
import contextlib
import hashlib
import io
import json
import secrets
import sqlite3
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import aiohttp
from aiohttp.test_utils import TestClient, TestServer

from common import HEADERS, ORIGIN, PASSWORD, server
import social_api
from social import schema

RECORD = server.password_record(PASSWORD)
PLANTED_SECRET = "geheim0planted0secret0twitch01"
PLANTED_TOKENS = ("oauth-planted-access-token", "oauth-planted-refresh-token")
GOOGLE_ID = "1234-abc.apps.googleusercontent.com"


class FakeProbe:
    """Stands in for social.simulator.ProbeChat."""

    def __init__(self):
        self.resets, self.sent, self.closed = 0, [], False

    def reset(self, store):
        self.resets, self.sent, self.settings = self.resets + 1, [], store.settings()

    def send(self, text, name, level, platform):
        self.sent.append(text)
        return {"messages": [{"from": name, "persona": "", "text": text, "kind": "chat"},
                             {"from": "Jarvis", "persona": "jarvis", "text": f"Hallo {name}!", "kind": "say"}], "level": level, "platform": platform}

    def wait(self, seconds):
        return {"messages": [{"from": "Automatik", "persona": "", "text": f"{seconds} Sekunden später", "kind": "wait"}]}

    def close(self):
        self.closed = True


class ProductionServer(TestServer):
    """aiohttp's test server cancels a request when the browser leaves. The real server does not."""

    async def _make_runner(self, **options):
        return await super()._make_runner(**{**options, "handler_cancellation": False})


class SiteCase(unittest.IsolatedAsyncioTestCase):
    """A signed-in website with planted secrets. Every answer of every test is searched for them."""

    async def asyncSetUp(self):
        asyncio.get_running_loop().set_debug(False)  # unittest switches it on, which costs almost half of the time.
        self.temp = tempfile.TemporaryDirectory()
        self.output = io.StringIO()
        self.redirects = [contextlib.redirect_stdout(self.output), contextlib.redirect_stderr(self.output)]
        for redirect in self.redirects:
            redirect.__enter__()
        self.app = self.make_app()
        self.store, self.vault, self.bus = self.app["social"], self.app["vault"], self.app["bus"]
        for database in (self.store.db, self.bus.db):
            database.execute("PRAGMA synchronous=OFF")  # Only faster; nothing here must survive a power cut.
        self.bus.auth.setup_owner(RECORD)
        self.vault.set_app("twitch", "planted-client-id", PLANTED_SECRET)
        self.vault.set_token("twitch:kanal", {"access_token": PLANTED_TOKENS[0], "refresh_token": PLANTED_TOKENS[1]})
        self.client = TestClient(ProductionServer(self.app), cookie_jar=aiohttp.DummyCookieJar())
        await self.client.start_server()
        self.seen = []
        self.me = self.sign_in("owner")

    def make_app(self):
        app = server.create_app(Path(self.temp.name) / "control.sqlite", public_url=ORIGIN, setup_key="")
        app["probe_factory"] = FakeProbe
        return app

    async def asyncTearDown(self):
        await self.client.close()
        for redirect in reversed(self.redirects):
            redirect.__exit__(None, None, None)
        self.temp.cleanup()
        everything = "\n".join(self.seen) + self.output.getvalue()
        for value in (PLANTED_SECRET, *PLANTED_TOKENS):
            self.assertNotIn(value, everything)

    def sign_in(self, identity):
        token, csrf, user = secrets.token_urlsafe(16), secrets.token_urlsafe(16), self.bus.auth.get(identity)
        with self.bus.db:
            self.bus.db.execute("INSERT INTO dashboard_sessions(id,csrf,expires,user_id,user_version) VALUES (?,?,?,?,?)",
                                (hashlib.sha256(token.encode()).hexdigest(), csrf, time.time() + 600, identity, user["auth_version"]))
        return {**HEADERS, "Cookie": f"{server.COOKIE}={token}", "X-CSRF-Token": csrf}

    def account(self, name, *permissions):
        user = self.bus.auth.create_user(self.bus.auth.get("owner"), username=name, display_name=name.title(), record=RECORD, permissions=list(permissions))
        return self.sign_in(user["id"])

    async def call(self, method, path, body=None, who=None, expect=200, raw=None):
        headers = {**(who or self.me), "Content-Type": "application/json"}
        data = raw if raw is not None else None if body is None else json.dumps(body)
        async with self.client.request(method, path, data=data, headers=headers) as response:
            text = await response.text()
        self.seen.append(text)
        self.assertEqual(response.status, expect, text)
        value = json.loads(text)
        if expect >= 400:
            self.assertEqual(list(value), ["error"], text)
            self.assertGreater(len(value["error"]), 10)
        return value

    def get(self, path, **options):
        return self.call("GET", path, **options)

    def post(self, path, body, **options):
        return self.call("POST", path, body, **options)

    def worker_on(self, live=None):
        self.store.heartbeat({"live": live or {}, "version": "test", "intern": "bleibt hier"})

    def order(self, kind, payload, **options):
        return self.post("/api/social/actions", {"kind": kind, "payload": payload, "confirm": True}, **{"expect": 202, **options})

    def audits(self):
        return [dict(row) for row in self.bus.db.execute("SELECT * FROM dashboard_audit ORDER BY id")]


class ReadingTests(SiteCase):
    async def test_state_has_everything_without_a_running_bot(self):
        state = await self.get("/api/social/state")
        self.assertEqual(set(state), {"worker", "connections", "apps", "settings", "commands", "timers", "links", "giveaway", "giveaways",
                                      "entries", "pauses", "regulars", "chat", "log", "catalog", "time"})
        self.assertEqual(state["worker"], {"online": False, "updated": 0, "live": {}})
        self.assertEqual({c["slot"] for c in state["connections"]}, set(schema.SLOTS))
        self.assertEqual(state["connections"][0]["status"], "getrennt")
        self.assertIsNone(state["giveaway"])
        self.assertEqual(state["entries"], [])
        self.assertEqual({c["name"] for c in state["commands"]}, {c["name"] for c in schema.STARTER_COMMANDS})
        self.assertEqual(state["apps"], {"twitch": {"client_id": "planted-client-id", "has_secret": True}, "youtube": {"client_id": "", "has_secret": False}})

    async def test_state_shows_live_worker_running_giveaway_and_old_pauses(self):
        self.worker_on({"twitch": {"live": True, "title": "Bauen", "game": "Minecraft", "viewers": 12, "started": 5}})
        giveaway = self.store.start_giveaway({"prize": "Schlüssel"}, "Basti")
        self.store.enter_giveaway(giveaway["id"], "twitch", "1", "Lena")
        self.store.enter_giveaway(giveaway["id"], "youtube", "2", "Max")
        self.store.add_pause("twitch", "9", "Langzeit", 1000000, "Spam", "Basti", remote_id="intern")
        for number in range(70):
            self.store.finish_pause(self.store.add_pause("twitch", str(100 + number), "X", 5, "", "Automatik"))
        state = await self.get("/api/social/state")
        self.assertEqual(set(state["worker"]), {"online", "updated", "live"})
        self.assertTrue(state["worker"]["online"])
        self.assertEqual(state["worker"]["live"]["twitch"]["viewers"], 12)
        self.assertEqual(state["giveaway"]["prize"], "Schlüssel")
        self.assertEqual(state["giveaway"]["entries"], 2)
        self.assertEqual(state["entries"], ["Lena", "Max"])
        self.assertIn("Langzeit", [p["name"] for p in state["pauses"]])
        self.assertNotIn("remote_id", state["pauses"][0])
        self.assertEqual(state["pauses"], sorted(state["pauses"], key=lambda p: -p["id"]))

    async def test_only_people_who_may_connect_see_codes_and_app_data(self):
        self.store.set_connection("twitch:kanal", "wartet", message="Bitte bestätigen", details={
            "user_code": "ABCD-1234", "verification_url": "https://www.twitch.tv/activate", "expires": 99, "device_code": PLANTED_TOKENS[0]})
        viewer = self.account("zuschauer", "social.view")
        for path in ("/api/social/state", "/api/social/live"):
            mine, theirs = await self.get(path), await self.get(path, who=viewer)
            slot = next(c for c in mine["connections"] if c["slot"] == "twitch:kanal")
            self.assertEqual(slot["details"], {"user_code": "ABCD-1234", "verification_url": "https://www.twitch.tv/activate", "expires": 99})
            self.assertEqual(slot["role"], "kanal")
            self.assertNotIn("ABCD-1234", json.dumps(theirs))
            self.assertNotIn("apps", theirs)
            self.assertNotIn("details", theirs["connections"][0])

    async def test_damaged_private_file_keeps_the_page_readable(self):
        self.vault.path.write_text('{"apps": ' + PLANTED_SECRET, encoding="utf-8")
        state = await self.get("/api/social/state")
        self.assertEqual(state["apps"]["twitch"], {"client_id": "", "has_secret": False})
        await self.call("PUT", "/api/social/apps/twitch", {"client_id": "abcdef12345"}, expect=503)

    async def test_private_file_damaged_in_other_ways(self):
        for content in (b"[]", b'{"apps": 5}', b'{"apps": ["x"]}', b'{"apps": {"twitch": "abc"}}', b'{"tokens": 7}', b"\xff\xfe"):
            with self.subTest(content=content):
                self.vault.path.write_bytes(content)
                self.assertEqual((await self.get("/api/social/state"))["apps"]["twitch"], {"client_id": "", "has_secret": False})
                self.assertIn("beschädigt", (await self.call("PUT", "/api/social/apps/twitch", {"client_id": "abcdef12345"}, expect=503))["error"])
                self.assertEqual(self.vault.path.read_bytes(), content)
        self.assertIn("beschädigt", (await self.post("/api/social/disconnect", {"slot": "twitch:kanal"}, expect=503))["error"])

    async def test_unexpected_problem_is_json_and_leaves_only_the_place_in_the_log(self):
        with patch.object(self.store, "settings", side_effect=ZeroDivisionError("vertraulich")):
            await self.get("/api/social/state", expect=500)
        self.assertIn("ZeroDivisionError in social_api.py, Zeile", self.output.getvalue())
        self.assertNotIn("vertraulich", self.output.getvalue() + "".join(self.seen))

    async def test_live_returns_only_new_chat(self):
        first = self.store.add_chat("twitch", "1", "Lena", "alle", "hallo")
        second = self.store.add_chat("youtube", "2", "Max", "mod", "hey")
        self.assertEqual([c["text"] for c in (await self.get("/api/social/live"))["chat"]], ["hallo", "hey"])
        result = await self.get(f"/api/social/live?after={first}")
        self.assertEqual([c["id"] for c in result["chat"]], [second])
        self.assertEqual(set(result), {"worker", "connections", "chat", "giveaway", "entries", "pauses", "time"})
        self.assertEqual((await self.get("/api/social/live?after=999999999"))["chat"], [])
        for wrong in ("abc", "-1", "9" * 40, "1;2"):
            await self.get("/api/social/live?after=" + wrong, expect=400)


class PermissionTests(SiteCase):
    ROUTES = [
        ("GET", "/api/social/state", None, "social.view"), ("GET", "/api/social/live", None, "social.view"),
        ("PATCH", "/api/social/settings", {"aktiv": False}, "social.anaus"),
        ("POST", "/api/social/commands", {}, "social.befehle.neu"), ("POST", "/api/social/timers", {}, "social.timer.neu"), ("POST", "/api/social/links", {}, "social.links.neu"),
        ("PATCH", "/api/social/links/" + "a" * 16, {}, "social.links.aendern"), ("DELETE", "/api/social/links/" + "a" * 16, None, "social.links.loeschen"),
        ("POST", "/api/social/regulars", {}, "social.stammgaeste"), ("GET", "/api/social/actions/" + "a" * 16, None, "social.view"),
        ("PUT", "/api/social/apps/twitch", {}, "social.zugang"), ("POST", "/api/social/connect", {}, "social.connect"),
        ("POST", "/api/social/disconnect", {}, "social.connect"), ("POST", "/api/social/probe", {}, "social.probe"),
        ("POST", "/api/social/probe/wait", {}, "social.probe"), ("POST", "/api/social/probe/reset", {}, "social.probe"),
        *[("POST", "/api/social/actions", {"kind": kind, "payload": {}, "confirm": True}, permissions[0] if len(permissions) == 1 else "social.moderate")
          for kind, permissions in social_api.ACTIONS.items() if kind not in {"connect", "disconnect"}],
    ]

    async def test_every_route_needs_a_sign_in_and_its_own_permission(self):
        """The exact rights of every single field are in test_rechte.py."""
        stranger = {**HEADERS, "X-CSRF-Token": "x"}
        catalog, parents, who = server.catalog(), server.permission_parents(), {}
        for number, permission in enumerate({p for *_, p in self.ROUTES}):
            who[permission] = self.account(f"ohne-{number}")
            rights = [c["id"] for c in catalog if c["id"] not in {permission, *parents.get(permission, [])}]
            with self.bus.db:  # Past the check, which would add the matching view rights.
                self.bus.db.execute("UPDATE dashboard_users SET permissions=? WHERE username=?", (json.dumps(sorted(rights)), f"ohne-{number}"))
        for method, path, body, permission in self.ROUTES:
            with self.subTest(path=path, body=body):
                await self.call(method, path, body, who=stranger, expect=401)
                error = await self.call(method, path, body, who=who[permission], expect=403)
                self.assertTrue(any(c["label"] in error["error"] for c in catalog if c["id"] in {permission, *parents.get(permission, [])})
                                or "Den Bereich Social Media ansehen" in error["error"], error)
        self.assertEqual(self.store.settings()["aktiv"], True)

    async def test_missing_csrf_and_foreign_origin_are_refused(self):
        without = {key: value for key, value in self.me.items() if key != "X-CSRF-Token"}
        await self.post("/api/social/links", {"name": "discord", "url": "discord.gg/abc"}, who=without, expect=403)
        await self.post("/api/social/links", {"name": "discord", "url": "discord.gg/abc"}, who={**self.me, "Origin": "https://evil.example"}, expect=403)
        self.assertEqual(self.store.links(), [])

    async def test_account_locked_while_its_request_is_still_arriving(self):
        self.worker_on()
        owner = self.bus.auth.get("owner")
        user = self.bus.auth.create_user(owner, username="gesperrt", display_name="Gesperrt", record=RECORD, permissions=["social.moderate"])
        who = self.sign_in(user["id"])

        async def slowly():
            yield b'{"kind": "ban", "confirm": true, '
            await asyncio.sleep(.1)
            self.bus.auth.update_user(owner, user["id"], {"enabled": False})
            yield b'"payload": {"platform": "twitch", "name": "Max"}}'
        await self.call("POST", "/api/social/actions", raw=slowly(), who=who, expect=403)
        self.assertIsNone(self.store.claim_job())

    async def test_moderator_without_view_may_read_the_result_of_an_order_but_never_a_connection(self):
        self.worker_on()
        moderator = self.account("moderator", "social.moderate")
        order = await self.order("pause", {"platform": "twitch", "name": "Max", "seconds": 60}, who=moderator)
        self.assertEqual((await self.get("/api/social/actions/" + order["id"], who=moderator))["status"], "pending")
        private = await self.post("/api/social/connect", {"slot": "twitch:kanal"}, expect=202)
        await self.get("/api/social/actions/" + private["id"], who=moderator, expect=403)
        await self.get("/api/social/actions/" + private["id"], who=self.account("leser", "social.view"), expect=403)


class EditingTests(SiteCase):
    async def test_settings_are_merged_checked_and_audited(self):
        revision = self.store.revision()
        result = await self.call("PATCH", "/api/social/settings", {"kanalname": "Beispiel", "schutz": {"links": {"stufen": [0, 30, 60]}}})
        self.assertEqual(result["settings"]["kanalname"], "Beispiel")
        self.assertEqual(result["settings"]["schutz"]["links"]["stufen"], [0, 30, 60])
        self.assertTrue(result["settings"]["schutz"]["links"]["aktiv"])
        self.assertGreater(self.store.revision(), revision)
        self.assertEqual(json.loads(self.audits()[-1]["details"]), {"fields": ["kanalname", "schutz"]})
        for wrong in ({}, {"unbekannt": 1}, {"aktiv": "ja"}, {"befehlszeichen": ["!"]}, {"schutz": {"links": {"stufen": [1]}}}):
            with self.subTest(wrong=wrong):
                await self.call("PATCH", "/api/social/settings", wrong, expect=400)

    async def test_long_word_list_fits_but_huge_body_does_not(self):
        words = [f"wörter-{number}-" + "ä" * 60 for number in range(500)]
        await self.call("PATCH", "/api/social/settings", {"schutz": {"woerter": {"liste": words}}})
        self.assertEqual(len(self.store.settings()["schutz"]["woerter"]["liste"]), 500)
        await self.call("PATCH", "/api/social/settings", {"kanalname": "x" * 210_000}, expect=413)
        await self.call("PATCH", "/api/social/settings", {"kanalname": "x" * 400_000}, expect=413)
        await self.post("/api/social/commands", {"name": "lang", "reply": "x" * 20_000}, expect=413)

    async def test_broken_json_gets_a_german_answer(self):
        for raw in ("", "{", "[]", "null", '{"kanalname": NaN}', '{"stammgast_ab_nachrichten": 1e999}', '{"kanalname": "\\ud800"}', "[" * 5000):
            with self.subTest(raw=raw[:30]):
                error = await self.call("PATCH", "/api/social/settings", raw=raw, expect=400)
                self.assertNotRegex(error["error"], r"Expecting|object|surrogate|line \d")
        await self.call("PATCH", "/api/social/settings", raw=b'{"kanalname": "\xff"}', expect=400)

    async def test_command_is_created_partly_changed_and_deleted(self):
        item = (await self.post("/api/social/commands", {"name": "!Regeln", "aliases": ["rules"], "reply": "Seid nett."}, expect=201))["item"]
        self.assertEqual(item["name"], "regeln")
        self.assertRegex(item["id"], r"^[0-9a-f]{16}$")
        changed = (await self.call("PATCH", "/api/social/commands/" + item["id"], {"enabled": False}))["item"]
        self.assertEqual({**changed, "enabled": True}, item)
        whole = (await self.call("PATCH", "/api/social/commands/" + item["id"], {**changed, "enabled": True, "id": "b" * 16}))["item"]
        self.assertEqual(whole, item)
        self.assertEqual(await self.call("DELETE", "/api/social/commands/" + item["id"]), {"ok": True})
        await self.call("DELETE", "/api/social/commands/" + item["id"], expect=404)
        self.assertEqual([a["operation"] for a in self.audits()[-4:]],
                         ["social_commands_create", "social_commands_update", "social_commands_update", "social_commands_delete"])

    async def test_command_errors_are_understandable(self):
        error = await self.post("/api/social/commands", {"name": "discord", "reply": "Hallo"}, expect=400)
        self.assertIn("!discord", error["error"])
        for wrong in ({"name": "zwei wörter", "reply": "x"}, {"name": "ban", "reply": "x"}, {"name": "ok", "reply": ""}, {"name": "ok", "reply": "x", "persona": ["jarvis"]},
                      {"name": "ok", "reply": "x", "aliases": ["a"] * 11}, {"name": "ok", "reply": "x", "platforms": [["twitch"]]}):
            with self.subTest(wrong=wrong):
                error = await self.post("/api/social/commands", wrong, expect=400)
                self.assertNotIn("unhashable", error["error"])

    async def test_timers_and_links(self):
        timer = (await self.post("/api/social/timers", {"name": "Discord", "text": "Kommt in den Discord!", "minutes": 30}, expect=201))["item"]
        self.assertEqual((await self.call("PATCH", "/api/social/timers/" + timer["id"], {"minutes": 45}))["item"]["minutes"], 45)
        await self.call("PATCH", "/api/social/timers/" + timer["id"], {"minutes": 1}, expect=400)
        first = (await self.post("/api/social/links", {"name": "discord", "url": "discord.gg/abc"}, expect=201))["item"]
        self.assertTrue(first["main"])
        self.assertEqual(first["url"], "https://discord.gg/abc")
        second = (await self.post("/api/social/links", {"name": "shop", "url": "https://shop.example", "main": True}, expect=201))["item"]
        links = (await self.get("/api/social/state"))["links"]
        self.assertEqual([(l["name"], l["main"]) for l in links], [("shop", True), ("discord", False)])
        await self.post("/api/social/links", {"name": "bad", "url": "javascript:alert(1)"}, expect=400)
        await self.call("DELETE", "/api/social/links/" + second["id"])
        await self.call("DELETE", "/api/social/timers/" + timer["id"])

    async def test_odd_addresses_get_a_german_answer(self):
        for url in ("https://[abc", "https://example.com\u2100foo.de"):
            error = await self.post("/api/social/links", {"name": "shop", "url": url}, expect=400)
            self.assertNotRegex(error["error"], "Invalid|netloc|characters")

    async def test_invisible_characters_from_copying_disappear(self):
        link = (await self.post("/api/social/links", {"name": "dis\u200bcord", "url": "\u200ehttps://discord.gg/\u2060abc\ufeff", "words": ["ser\u00adver"]}, expect=201))["item"]
        self.assertEqual((link["name"], link["url"], link["words"]), ("discord", "https://discord.gg/abc", ["server"]))
        timer = (await self.post("/api/social/timers", {"name": "Familie", "text": "\u202e👨\u200d👩\u200d👧 {link:discord}"}, expect=201))["item"]
        self.assertEqual(timer["text"], "👨\u200d👩\u200d👧 {link:discord}")
        self.worker_on()
        await self.order("say", {"text": "\u200b \u2066"}, expect=400)
        await self.order("ban", {"platform": "twitch", "name": "\u200b"}, expect=400)

    async def test_wrong_and_unknown_ids(self):
        for identity in ("1", "A" * 16, "g" * 16, "a" * 17, "%27%20OR%201=1"):
            await self.call("PATCH", "/api/social/commands/" + identity, {"enabled": True}, expect=400)
            await self.get("/api/social/actions/" + identity, expect=400)
        for kind in ("commands", "timers", "links"):
            await self.call("PATCH", f"/api/social/{kind}/" + "a" * 16, {"enabled": True}, expect=404)
        await self.get("/api/social/actions/" + "a" * 16, expect=404)

    async def test_regulars(self):
        self.store.saw("twitch", "77", "Lena")
        result = await self.post("/api/social/regulars", {"platform": "twitch", "user_id": "77", "on": True})
        self.assertEqual([r["name"] for r in result["regulars"]], ["Lena"])
        await self.post("/api/social/regulars", {"platform": "twitch", "user_id": "77", "on": False})
        self.assertEqual(self.store.regulars(), [])
        for wrong in ({"platform": "twitch", "user_id": "1", "on": True}, {"platform": "kick", "user_id": "77", "on": True},
                      {"platform": "twitch", "user_id": 77, "on": True}, {"platform": "twitch", "user_id": "77", "on": 1}):
            await self.post("/api/social/regulars", wrong, expect=400)


class OrderTests(SiteCase):
    async def test_offline_worker_gives_409_and_stores_nothing(self):
        for kind, payload in (("say", {"text": "Hallo"}), ("pause", {"platform": "twitch", "name": "Max", "seconds": 60}),
                              ("unban", {"platform": "twitch", "name": "Max"}), ("gewinnspiel_start", {"prize": "Mütze"})):
            error = await self.order(kind, payload, expect=409)
            self.assertTrue(error["error"].startswith("Der Chat-Bot läuft gerade nicht."))
        self.assertEqual(self.store.db.execute("SELECT COUNT(*) FROM social_jobs").fetchone()[0], 0)

    async def test_orders_reach_the_worker_cleaned_and_with_the_person(self):
        self.worker_on()
        friend = self.account("freund", "social.view", "social.moderate", "social.edit", "social.giveaway")
        cases = [
            ("say", {"persona": "ultron", "text": " Hallo\n zusammen ", "platforms": ["youtube"], "extra": 1}, {"persona": "ultron", "text": "Hallo zusammen", "platforms": ["youtube"]}),
            ("pause", {"platform": "twitch", "name": "@Max", "seconds": 300, "reason": "Spam"}, {"platform": "twitch", "name": "Max", "seconds": 300, "reason": "Spam"}),
            ("unpause", {"platform": "twitch", "name": "Max", "reason": "egal"}, {"platform": "twitch", "name": "Max"}),
            ("ban", {"platform": "youtube", "name": "Max Muster", "reason": None}, {"platform": "youtube", "name": "Max Muster", "reason": ""}),
            ("unban", {"platform": "youtube", "name": "Max Muster"}, {"platform": "youtube", "name": "Max Muster"}),
            ("gewinnspiel_start", {"prize": "Mütze", "minutes": 10}, schema.validate_giveaway({"prize": "Mütze", "minutes": 10})),
        ]
        for kind, sent, expected in cases:
            identity = (await self.order(kind, sent, who=friend))["id"]
            job = self.store.claim_job()
            self.assertEqual((job["id"], job["kind"], job["payload"], job["actor"]), (identity, kind, expected, "Freund"))
        self.assertEqual(sum(a["operation"] == "social_action" for a in self.audits()), len(cases))

    async def test_result_of_an_order_can_be_followed(self):
        self.worker_on()
        identity = (await self.order("say", {"text": "Hallo"}))["id"]
        path = "/api/social/actions/" + identity
        self.assertEqual(await self.get(path), {"id": identity, "status": "pending", "result": None})
        self.store.claim_job()
        self.assertEqual((await self.get(path))["status"], "running")
        self.store.finish_job(identity, "Gesendet.", intern="nur für den Bot")
        self.assertEqual(await self.get(path), {"id": identity, "status": "done", "result": {"text": "Gesendet."}})

    async def test_waiting_order_ends_with_an_error_when_the_worker_disappears(self):
        self.worker_on()
        identity = (await self.order("say", {"text": "Hallo"}))["id"]
        self.store.clock = lambda: time.time() + 400
        result = await self.get("/api/social/actions/" + identity)
        self.assertEqual(result["status"], "error")
        self.assertIn("nicht erreichbar", result["result"]["text"])

    async def test_started_order_ends_with_an_error_when_the_worker_dies(self):
        self.worker_on()
        identity = (await self.order("say", {"text": "Hallo"}))["id"]
        self.store.claim_job()
        self.assertEqual((await self.get("/api/social/actions/" + identity))["status"], "running")
        self.store.clock = lambda: time.time() + 30
        result = await self.get("/api/social/actions/" + identity)
        self.assertEqual(result["status"], "error")
        self.assertIn("Schau bitte im Chat nach", result["result"]["text"])

    async def test_unconfirmed_and_wrong_orders_are_refused(self):
        self.worker_on()
        await self.post("/api/social/actions", {"kind": "say", "payload": {"text": "Hallo"}}, expect=400)
        await self.post("/api/social/actions", {"kind": "say", "payload": {"text": "Hallo"}, "confirm": "true"}, expect=400)
        wrong = [("say", {"text": ""}), ("say", {"text": "x" * 451}), ("say", {"text": "x", "persona": "vision"}), ("say", {"text": "x", "platforms": ["kick"]}),
                 ("pause", {"platform": "twitch", "name": "Max"}), ("pause", {"platform": "twitch", "name": "Max", "seconds": 0}), ("pause", {"platform": "twitch", "name": "Max", "seconds": True}),
                 ("pause", {"platform": "twitch", "name": "Max", "seconds": 1209601}), ("ban", {"platform": "twitch", "name": "@"}), ("ban", {"platform": {}, "name": "Max"}),
                 ("ban", {"platform": "twitch", "name": "x" * 101}), ("ban", {"platform": "twitch", "name": "Max", "reason": "x" * 201}),
                 ("gewinnspiel_start", {"prize": ""}), ("gewinnspiel_ende", {}), ("connect", {"slot": "twitch:kanal"}), ("shutdown", {}), ([], {}), ("say", [])]
        for kind, payload in wrong:
            with self.subTest(kind=kind, payload=payload):
                await self.order(kind, payload, expect=400)
        self.assertIsNone(self.store.claim_job())

    async def test_giveaway_orders_check_the_current_state(self):
        self.worker_on()
        running = self.store.start_giveaway({"prize": "Mütze"})
        await self.order("gewinnspiel_start", {"prize": "Noch eine"}, expect=409)
        await self.order("gewinnspiel_neu", {"id": running["id"]}, expect=409)
        await self.order("gewinnspiel_ende", {"id": "a" * 16}, expect=404)
        await self.order("gewinnspiel_ende", {"id": running["id"]})
        self.assertEqual(self.store.claim_job()["payload"], {"id": running["id"]})
        self.store.cancel_giveaway(running["id"])
        await self.order("gewinnspiel_abbruch", {"id": running["id"]}, expect=409)

    async def test_giveaway_can_be_cancelled_without_the_worker(self):
        running = self.store.start_giveaway({"prize": "Mütze"})
        await self.order("gewinnspiel_ende", {"id": running["id"]}, expect=409)
        order = await self.order("gewinnspiel_abbruch", {"id": running["id"]})
        self.assertEqual((await self.get("/api/social/actions/" + order["id"]))["status"], "done")
        state = await self.get("/api/social/state")
        self.assertIsNone(state["giveaway"])
        self.assertEqual(state["giveaways"][0]["status"], "abgebrochen")
        self.assertIn("Basti", state["log"][0]["text"])
        self.assertIsNone(self.store.claim_job())


class ConnectionTests(SiteCase):
    async def test_app_keys_are_saved_and_the_secret_never_returned(self):
        result = await self.call("PUT", "/api/social/apps/twitch", {"client_id": "  neue-client-id\n", "client_secret": f" {PLANTED_SECRET}\t"})
        self.assertEqual(result, {"client_id": "neue-client-id", "has_secret": True})
        self.assertEqual(self.vault.app("twitch"), {"client_id": "neue-client-id", "client_secret": PLANTED_SECRET})
        kept = await self.call("PUT", "/api/social/apps/twitch", {"client_id": "neue-client-id", "client_secret": ""})
        self.assertTrue(kept["has_secret"])
        other = await self.call("PUT", "/api/social/apps/twitch", {"client_id": "andere-client-id"})
        self.assertFalse(other["has_secret"])
        self.assertEqual(json.loads(self.audits()[-1]["details"]), {"secret_changed": False})
        self.assertNotIn(PLANTED_SECRET, json.dumps(self.audits()))
        await self.call("PUT", "/api/social/apps/kick", {"client_id": "neue-client-id"}, expect=404)

    async def test_pasting_the_wrong_thing_is_explained(self):
        cases = [
            ("twitch", {"client_id": "https://dev.twitch.tv/console"}, "Internetadresse"), ("twitch", {"client_id": "jemand@example.com"}, "E-Mail"),
            ("twitch", {"client_id": "abc"}, "kurz"), ("twitch", {"client_id": "a" * 201}, "lang"), ("twitch", {"client_id": "Client ID: abcdef"}, "Leerzeichen"),
            ("twitch", {"client_id": '{"id":"abcdef"}'}, "Zeichen"), ("twitch", {"client_id": "abcdeü"}, "Zeichen"), ("twitch", {}, "leer"), ("twitch", {"client_id": 12345}, "leer"),
            ("twitch", {"client_id": GOOGLE_ID}, "YouTube"), ("youtube", {"client_id": "abcdef12345"}, "googleusercontent"), ("youtube", {"client_id": "GOCSPX-abcdefg"}, "geheime"),
            ("youtube", {"client_id": GOOGLE_ID, "client_secret": GOOGLE_ID}, "Client-ID"), ("youtube", {"client_id": GOOGLE_ID, "client_secret": "AIzaSyabcdef"}, "API-Schlüssel"),
            ("twitch", {"client_id": "abcdef12345", "client_secret": "abcdef12345"}, "dasselbe"), ("twitch", {"client_id": "abcdef12345", "client_secret": "•••••••••"}, "Punkte"),
            ("twitch", {"client_id": "abcdef12345", "client_secret": PLANTED_SECRET + " x"}, "Leerzeichen"),
        ]
        for platform, body, word in cases:
            with self.subTest(body=body):
                self.assertIn(word, (await self.call("PUT", "/api/social/apps/" + platform, body, expect=400))["error"])
        self.assertEqual(self.vault.app("twitch")["client_id"], "planted-client-id")
        good = await self.call("PUT", "/api/social/apps/youtube", {"client_id": GOOGLE_ID, "client_secret": "GOCSPX-abcdefg"})
        self.assertEqual(good, {"client_id": GOOGLE_ID, "has_secret": True})

    async def test_connect_needs_app_data_and_a_running_worker(self):
        self.assertIn("YouTube", (await self.post("/api/social/connect", {"slot": "youtube:kanal"}, expect=409))["error"])
        self.vault.set_app("youtube", GOOGLE_ID)
        await self.post("/api/social/connect", {"slot": "youtube:kanal"}, expect=409)
        self.assertIn("Chat-Bot", (await self.post("/api/social/connect", {"slot": "twitch:jarvis"}, expect=409))["error"])
        self.worker_on()
        order = await self.post("/api/social/connect", {"slot": "twitch:jarvis"}, expect=202)
        job = self.store.claim_job()
        self.assertEqual((job["id"], job["kind"], job["payload"]), (order["id"], "connect", {"slot": "twitch:jarvis"}))
        for slot in ("twitch:vision", "", None, ["twitch:kanal"]):
            await self.post("/api/social/connect", {"slot": slot}, expect=400)

    async def test_disconnect_through_the_worker_or_without_it(self):
        self.store.set_connection("twitch:kanal", "verbunden", account_id="1", account_name="beispiel")
        self.worker_on()
        await self.post("/api/social/disconnect", {"slot": "twitch:kanal"}, expect=202)
        self.assertEqual(self.store.claim_job()["kind"], "disconnect")
        self.assertTrue(self.vault.token("twitch:kanal"))
        self.store.worker_stopped()
        order = await self.post("/api/social/disconnect", {"slot": "twitch:kanal"}, expect=202)
        self.assertEqual((await self.get("/api/social/actions/" + order["id"]))["status"], "done")
        self.assertEqual(self.vault.token("twitch:kanal"), {})
        self.assertEqual(self.vault.app("twitch")["client_secret"], PLANTED_SECRET)
        slot = self.store.connection("twitch:kanal")
        self.assertEqual((slot["status"], slot["account_name"]), ("getrennt", ""))
        self.assertIsNone(self.store.claim_job())

    async def test_no_route_ever_returns_the_secret(self):
        """asyncTearDown also searches every other test. This one walks through all routes at once."""
        self.worker_on()
        self.store.finish_job(self.store.add_job("connect", {"slot": "twitch:kanal"}), "Fertig.", access_token=PLANTED_TOKENS[0])
        done = self.store.db.execute("SELECT id FROM social_jobs").fetchone()[0]
        for method, path, body, _ in PermissionTests.ROUTES + [("GET", "/api/social/actions/" + done, None, ""), ("PUT", "/api/social/apps/twitch", {"client_id": "planted-client-id"}, "")]:
            headers = {**self.me, "Content-Type": "application/json"}
            async with self.client.request(method, path, data=json.dumps(body), headers=headers) as response:
                self.seen.append(await response.text() + str(response.headers))
                self.assertLess(response.status, 500)
        self.assertGreater(len(self.seen), 20)
        text = "\n".join(self.seen)
        self.assertIn('"has_secret": true', text)
        self.assertNotIn(PLANTED_SECRET, text)
        self.assertNotIn(PLANTED_TOKENS[0], text)

    async def test_busy_storage_is_reported_without_details(self):
        with patch.object(self.store, "settings", side_effect=sqlite3.OperationalError("database is locked")):
            error = await self.get("/api/social/state", expect=503)
        self.assertNotIn("locked", error["error"])


class ProbeTests(SiteCase):
    async def test_send_wait_and_reset(self):
        result = await self.post("/api/social/probe", {"text": "!discord", "name": "@Lena", "level": "mod", "platform": "youtube"})
        self.assertEqual([m["from"] for m in result["messages"]], ["Lena", "Jarvis"])
        self.assertEqual((result["level"], result["platform"], result["reloaded"]), ("mod", "youtube", False))
        self.assertIn("60 Sekunden", (await self.post("/api/social/probe/wait", {"seconds": 60}))["messages"][0]["text"])
        chat = next(iter(self.app["probe"].values()))
        self.assertEqual((chat.resets, chat.sent), (1, ["!discord"]))
        self.assertEqual(await self.post("/api/social/probe/reset", {}), {"ok": True, "messages": []})
        self.assertEqual((chat.resets, chat.sent), (2, []))
        for wrong in ({}, {"text": "x" * 501}, {"text": "x", "level": "chef"}, {"text": "x", "platform": "kick"}, {"text": "x", "name": "y" * 61}):
            await self.post("/api/social/probe", wrong, expect=400)
        for seconds in (0, -5, 86401, "10", None):
            await self.post("/api/social/probe/wait", {"seconds": seconds}, expect=400)

    async def test_crash_in_the_test_chat_is_no_input_error_and_starts_a_new_one(self):
        for problem in (TypeError("intern"), RuntimeError("intern"), ValueError("intern")):
            await self.post("/api/social/probe", {"text": "hallo"})
            broken = next(iter(self.app["probe"].values()))
            with patch.object(broken, "send", side_effect=problem):
                error = await self.post("/api/social/probe", {"text": "hallo"}, expect=500)
            self.assertNotIn("intern", error["error"])
            self.assertTrue(broken.closed)
            self.assertEqual(self.app["probe"], {})
        self.assertFalse((await self.post("/api/social/probe", {"text": "hallo"}))["reloaded"])
        with patch.object(next(iter(self.app["probe"].values())), "send", side_effect=schema.InputError("Bitte kürzer schreiben.")):
            self.assertEqual((await self.post("/api/social/probe", {"text": "hallo"}, expect=400))["error"], "Bitte kürzer schreiben.")

    async def test_changed_settings_arrive_in_the_test_chat(self):
        await self.post("/api/social/probe", {"text": "hallo"})
        await self.call("PATCH", "/api/social/settings", {"kanalname": "Neuer Name"})
        result = await self.post("/api/social/probe", {"text": "hallo"})
        self.assertTrue(result["reloaded"])
        self.assertEqual(next(iter(self.app["probe"].values())).settings["kanalname"], "Neuer Name")
        self.assertFalse((await self.post("/api/social/probe", {"text": "hallo"}))["reloaded"])

    async def test_each_sign_in_has_its_own_chat_and_old_ones_disappear(self):
        other = self.sign_in("owner")
        await self.post("/api/social/probe", {"text": "eins"})
        await self.post("/api/social/probe", {"text": "zwei"}, who=other)
        first, second = self.app["probe"].values()
        self.assertEqual((first.sent, second.sent), (["eins"], ["zwei"]))
        self.store.clock = lambda: time.time() + 3700
        await self.get("/api/social/live")
        self.assertEqual((self.app["probe"], self.app["probe_used"]), ({}, {}))
        self.assertTrue(first.closed and second.closed)

    async def test_at_most_one_hundred_chats(self):
        now = time.time()
        for number in range(100):
            self.app["probe"][f"s{number}"] = FakeProbe()
            self.app["probe_used"][f"s{number}"] = (now - 1000 + number, 0)
        await self.post("/api/social/probe", {"text": "hallo"})
        self.assertEqual(len(self.app["probe"]), 100)
        self.assertNotIn("s0", self.app["probe"])
        self.assertIn("s1", self.app["probe"])
        await self.post("/api/social/probe", {"text": "hallo"})
        self.assertIn("s1", self.app["probe"])


class MissingSimulatorTests(SiteCase):
    def make_app(self):
        app = super().make_app()

        def missing():
            raise ImportError("social.simulator")
        app["probe_factory"] = missing
        return app

    async def test_missing_simulator_is_a_friendly_answer(self):
        await self.post("/api/social/probe", {"text": "hallo"}, expect=503)
        self.assertEqual(self.app["probe"], {})


class RealSimulatorTests(SiteCase):
    def make_app(self):
        return server.create_app(Path(self.temp.name) / "control.sqlite", public_url=ORIGIN, setup_key="")

    async def test_real_test_chat_never_changes_the_real_store(self):
        try:
            from social.simulator import ProbeChat  # noqa: F401
        except ImportError:
            self.skipTest("social.simulator gibt es noch nicht")
        await self.call("PATCH", "/api/social/settings", {"kanalname": "Beispiel"})
        before = list(self.store.db.iterdump())
        result = await self.post("/api/social/probe", {"text": "!discord", "name": "Lena", "level": "alle", "platform": "twitch"})
        self.assertTrue(result["messages"])
        await self.post("/api/social/probe/wait", {"seconds": 30})
        await self.post("/api/social/probe/reset", {})
        self.assertEqual(list(self.store.db.iterdump()), before)


class SetupTests(unittest.TestCase):
    def test_first_start_together_with_the_chat_worker(self):
        """SQLite reports a lock at once while the other process creates the same new file."""
        locked, store = sqlite3.OperationalError("database is locked"), object()
        with patch.object(social_api, "SocialStore", side_effect=[locked, locked, store]) as opened:
            self.assertIs(social_api.open_store("x"), store)
        self.assertEqual(opened.call_count, 3)
        with patch.object(social_api, "SocialStore", side_effect=sqlite3.OperationalError("unable to open database file")), self.assertRaises(sqlite3.OperationalError):
            social_api.open_store("x")

    def test_test_path_uses_neighbours_of_the_control_database(self):
        with tempfile.TemporaryDirectory() as folder:
            app = server.create_app(Path(folder) / "abc.sqlite", public_url=ORIGIN, setup_key="")
            try:
                self.assertTrue((Path(folder) / "abc-social.sqlite").is_file())
                self.assertEqual(app["vault"].path, Path(folder) / "abc-zugang.json")
            finally:
                asyncio.run(server.close(app))


if __name__ == "__main__":
    unittest.main()
