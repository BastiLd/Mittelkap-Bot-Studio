"""Operator area: every power of the owner, and every way around it that came to mind.

Two accounts act at the same time: `self.me` is the owner, `self.friend` a normal account. The clock of the operator area can
be moved, so nothing here waits for a timeout to end.
"""
from __future__ import annotations

import asyncio
import json
import re
import sqlite3
import subprocess
import sys
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from aiohttp import web

from common import GUILD, ORIGIN, PASSWORD, REPO, server
import offline_state
import operator_api
import social_api
from botapp.control_bus import ControlBus
from botapp.dashboard_auth import PERMISSIONS, AuthorizationError, has
from social import schema
from social.core import ChatMessage
from social.oversight import Oversight
from test_social_api import GOOGLE_ID, PLANTED_SECRET, SiteCase

EVERYTHING = sorted(key for key in PERMISSIONS if not key.startswith("users."))
FREE = {"/api/auth", "/api/login", "/api/setup", "/api/logout", "/api/blick", "/api/blick/gelesen", "/api/stimme", "/api/stimme/{name}"}
CARD = {"name": "regeln", "reply": "Seid nett.", "aliases": ["rules"], "cooldown": 15}


class OperatorCase(SiteCase):
    async def asyncSetUp(self):
        await super().asyncSetUp()
        self.operator = self.app["operator"]
        self.later, self.open = 0, []
        self.operator.clock = lambda: time.time() + self.later
        self.friend = self.account("freund", *EVERYTHING)
        self.id = self.bus.auth.by_username("freund")["id"]
        self.publish()

    async def asyncTearDown(self):
        for item in self.open:  # Windows cannot delete a file that is still open.
            item.close()
        await super().asyncTearDown()

    def restarted(self):
        """The website after a restart, with the same files."""
        app = self.make_app()
        self.open += [app["bus"], app["social"]]
        return app

    def publish(self, bus=None, **settings):
        for bot in ("jarvis", "ultron"):
            guild = offline_state.example_guild(bot)
            guild.pop("example")
            guild.update(id=GUILD, name="Testserver")
            guild["settings"].update(settings)
            (bus or self.bus).publish(bot, {"online": True, "name": bot.title(), "guilds": [guild]})

    async def call(self, method, path, body=None, who=None, expect=200, raw=None, headers=None):
        """Like in the other tests, but refusals of this area carry more than the sentence."""
        sent = {**(who or self.me), "Content-Type": "application/json", **(headers or {})}
        data = raw if raw is not None else None if body is None else json.dumps(body)
        async with self.client.request(method, path, data=data, headers=sent) as response:
            text = await response.text()
        self.seen.append(text)
        self.assertEqual(response.status, expect, f"{method} {path}: {text[:400]}")
        value = json.loads(text) if text else {}
        if expect >= 400 and method != "HEAD":
            self.assertGreater(len(value["error"]), 10)
        return value

    def act(self, kind, person=None, expect=200, **more):
        return self.post("/api/operator/aktion", {"art": kind, **({"person": person or self.id} if person or kind not in WITHOUT_PERSON else {}), **more}, expect=expect)

    def look(self, who=None, expect=200, **more):
        return self.post("/api/blick", {"seite": "social-befehle", "titel": "Befehle", "geraet": "pc", "sichtbar": True, "schreibt": "", "ungespeichert": False, "klicks": [], **more}, who=who or self.friend, expect=expect)

    async def history(self, **query):
        return (await self.get("/api/operator/verlauf?" + "&".join(f"{key}={value}" for key, value in query.items())))["eintraege"]

    async def last(self):
        return next(item for item in await self.history(person=self.id) if item["person"]["id"] == self.id)

    async def person(self, name="freund"):
        return next(item for item in (await self.get("/api/operator"))["personen"] if item["username"] == name)

    def discord(self, patch, *, bot="jarvis", who=None, expect=202, **more):
        return self.post("/api/actions", {"bot": bot, "guild": GUILD, "kind": "settings", "payload": {"patch": patch}, "request_key": f"schluessel-{time.monotonic_ns()}", **more}, who=who or self.friend, expect=expect)

    def discord_settings(self, bot="jarvis"):
        return next(item for item in server.known_bots(self.bus) if item["bot"] == bot)["guilds"][0]["settings"]

    def bot_side(self):
        """The queue as a bot of this or of an older version sees it: a connection of its own, without anything from the website."""
        bus = ControlBus(Path(self.temp.name) / "control.sqlite")
        self.open.append(bus)
        return bus

    def dump(self):
        return ["\n".join(db.iterdump()) for db in (self.bus.db, self.store.db)]


WITHOUT_PERSON = {"schloss", "schloss_weg", "notaus", "notaus_ende", "nur_ich", "nur_ich_ende", "speichern", "laden", "rueckgaengig"}


class AccessTests(OperatorCase):
    async def test_nobody_but_the_owner_gets_in_and_nobody_learns_anything(self):
        manager = self.account("verwalter", *PERMISSIONS)
        paths = [("GET", "/api/operator"), ("GET", "/api/operator/live?person=" + self.id), ("GET", "/api/operator/verlauf"), ("GET", "/api/operator/ansicht?person=" + self.id),
                 ("POST", "/api/operator/aktion"), ("POST", "/api/operator/anfragen/0123456789abcdef"), ("GET", "/api/operator/gibt-es-nicht"), ("GET", "/api/operator/"),
                 ("DELETE", "/api/operator"), ("PUT", "/api/operator/aktion"), ("GET", "/api/%6fperator"), ("HEAD", "/api/operator")]
        for who in (self.friend, manager):
            for method, path in paths:
                with self.subTest(path=path, method=method):
                    answer = await self.call(method, path, {} if method not in {"GET", "HEAD"} else None, who=who, expect=403)
                    self.assertEqual(answer, {} if method == "HEAD" else {"error": operator_api.NEVER_HERE})
        for method, path in paths:
            await self.call(method, path, {} if method not in {"GET", "HEAD"} else None, who={**self.friend, "Cookie": "mittelkap_session=falsch"}, expect=401)
        self.assertEqual(self.operator.rows("SELECT * FROM operator_verlauf"), [])

    async def test_owner_is_never_the_target(self):
        for kind in sorted(operator_api.POWERS - WITHOUT_PERSON):
            with self.subTest(kind=kind):
                answer = await self.act(kind, "owner", expect=400, sekunden=60, text="Hallo", seite="home", ziel="#x", rechte=["view.overview"])
                self.assertIn("Das bist du selbst", answer["error"])
        await self.act("rueckgaengig", "owner", expect=400, anzahl=1)
        await self.act("timeout", "gibtesnicht", expect=404, sekunden=60)
        for name in ("log", "who", "stopped", "__init__", "o", "owner", 5, None):
            await self.post("/api/operator/aktion", {"art": name, "person": self.id}, expect=400)
        self.assertEqual(self.operator.status("owner")["art"], "frei")

    async def test_wrong_input_never_ends_in_an_unknown_error(self):
        for body in ({"art": "timeout", "person": self.id}, {"art": "timeout", "person": self.id, "sekunden": 0}, {"art": "timeout", "person": self.id, "sekunden": 1e12}, {"art": "timeout", "person": self.id, "sekunden": True},
                     {"art": "timeout", "person": self.id, "sekunden": 60, "grund": 5}, {"art": "timeout", "person": [], "sekunden": 60}, {"art": "schloss", "was": [], "ziel": "x"}, {"art": "schloss", "was": "befehl", "ziel": {}},
                     {"art": "schloss", "was": "seite", "ziel": "members"}, {"art": "rechte_zeit", "person": self.id, "sekunden": 60, "rechte": ["gibt.es.nicht"]}, {"art": "rechte_zeit", "person": self.id, "sekunden": 60, "rechte": "alles"},
                     {"art": "rueckgaengig", "ids": []}, {"art": "rueckgaengig", "ids": ["1"]}, {"art": "rueckgaengig", "ids": [True]}, {"art": "rueckgaengig", "person": self.id, "seit": "gestern"}, {"art": "rueckgaengig"},
                     {"art": "nachricht", "person": self.id, "text": ""}, {"art": "nachricht", "person": self.id, "text": "Hi", "von": "jemand"}, {"art": "holen", "person": self.id, "seite": "https://example.com"},
                     {"art": "zeigen", "person": self.id, "seite": "home", "ziel": "[value=geheim]"}):
            with self.subTest(body=body):
                self.assertIn((await self.client.post("/api/operator/aktion", data=json.dumps(body), headers={**self.me, "Content-Type": "application/json"})).status, {400, 404})
        for path in ("live?person=" + self.id + "&nach=x", "verlauf?vor=-1", "verlauf?anzahl=1e5", "live?person=" + self.id + "&nach=" + "9" * 40):
            await self.get("/api/operator/" + path, expect=400)
        for body in ({"art": "laden", "id": "weg"}, {"art": "laden"}, {"art": "schloss_weg", "id": "weg"}, {"art": "rueckgaengig", "ids": [999]}):
            await self.post("/api/operator/aktion", body, expect=404)


class TimeoutTests(OperatorCase):
    async def raw(self, line, body=b"{}"):
        """Exactly these letters, without a client that tidies up the address first."""
        reader, writer = await asyncio.open_connection("127.0.0.1", self.client.port)
        headers = {**self.friend, "Content-Type": "application/json", "Content-Length": len(body), "Connection": "close"}
        writer.write(f"{line} HTTP/1.1\r\n".encode() + "".join(f"{key}: {value}\r\n" for key, value in headers.items()).encode() + b"\r\n" + body)
        answer = await asyncio.wait_for(reader.read(), 5)
        writer.close()
        return int(answer.split(b" ", 2)[1])

    def every_route(self):
        for route in self.app.router.routes():
            path = route.resource.canonical
            if path.startswith("/api/"):
                yield route.method, path, re.sub(r"\{[^}]*\}", "0123456789abcdef", path.replace("{kind}", "commands").replace("{platform}", "twitch"))

    async def test_every_page_is_shut_in_every_spelling(self):
        await self.act("timeout", sekunden=600, grund="Zu wild")
        tried = 0
        for method, name, path in self.every_route():
            if name in FREE or path.startswith("/api/operator"):
                continue
            tried += 1
            with self.subTest(method=method, path=path):
                answer = await self.call(method, path, {} if method not in {"GET", "HEAD"} else None, who=self.friend, expect=423)
                if method != "HEAD":
                    self.assertEqual({key: answer["sperre"][key] for key in ("art", "grund")}, {"art": "timeout", "grund": "Zu wild"})
        self.assertGreater(tried, 30)
        # Other spellings either find no page at all or are refused; nothing in between.
        for line in ("GET /api/state/", "GET /api/%73tate", "GET /api/social%2Fstate", "GET //api/state", "GET /api/./state", "GET /API/state", "GET /api/state?x=/api/auth", "GET /api/auth/../state", "GET /api/state#/api/auth",
                     f"GET {ORIGIN}/api/state", "GET /api/state;x=/api/auth", "GET /api\\state", "POST /api/social/commands/", "PATCH /api/social/%63ommands/0123456789abcdef", "POST /api/auth/..%2factions", "OPTIONS /api/actions", "TRACE /api/state",
                     "get /api/state", "POST /api/state"):
            with self.subTest(line=line):
                self.assertIn(await self.raw(line), {400, 403, 404, 405, 423})
        for line in ("GET /api/%73tate", f"GET {ORIGIN}/api/state", "GET /api/state?x=/api/auth", "GET /api/state#/api/auth"):
            self.assertEqual(await self.raw(line), 423)
        self.assertEqual(self.store.settings()["aktiv"], True)

    async def test_what_stays_open_tells_the_person_why(self):
        ends = (await self.act("timeout", sekunden=600, grund="Kurz durchatmen"))["bis"]
        status = (await self.look())["status"]
        self.assertEqual(status, {"art": "timeout", "bis": ends, "grund": "Kurz durchatmen", "zustimmung": False})
        self.assertTrue((await self.get("/api/auth", who=self.friend))["authenticated"])
        login = await self.call("POST", "/api/login", {"username": "freund", "password": PASSWORD}, who=self.friend)
        self.assertTrue(login["authenticated"])
        fresh = self.sign_in(self.id)
        await self.get("/api/state", who=fresh, expect=423)  # A new sign-in does not help.
        await self.get("/api/state")
        await self.get("/api/state", who=self.account("andere", "view.overview"))
        await self.post("/api/logout", {}, who=self.friend)

    async def test_ends_exactly_by_the_clock_of_the_server(self):
        ends = (await self.act("timeout", sekunden=600))["bis"]
        now = time.time()
        for moment, art in ((ends - now - 1, "timeout"), (ends - now + .001, "frei"), (0, "timeout")):
            self.later = moment
            self.assertEqual(self.operator.status(self.id)["art"], art)
        self.operator.clock = lambda: ends - .001
        await self.get("/api/state", who=self.friend, expect=423)
        self.operator.clock = lambda: ends
        await self.get("/api/state", who=self.friend)
        self.assertEqual((await self.look())["status"]["art"], "frei")

    async def test_survives_a_restart_and_ends_early_on_request(self):
        await self.act("timeout", sekunden=86400, grund="Bis morgen")
        again = self.restarted()
        self.assertEqual(again["operator"].status(self.id)["grund"], "Bis morgen")
        self.assertIn("ist vorbei", (await self.act("timeout_ende"))["text"])
        await self.get("/api/state", who=self.friend)
        self.assertIn("keine Pause", (await self.act("timeout_ende"))["text"])
        self.assertEqual(again["operator"].status(self.id)["art"], "frei")

    async def test_request_that_began_before_the_timeout(self):
        reached = asyncio.Event()

        async def slowly():
            yield b'{"name": "schleicher", '
            reached.set()
            await asyncio.sleep(.15)
            yield b'"reply": "Zu sp\xc3\xa4t"}'
        request = asyncio.ensure_future(self.call("POST", "/api/social/commands", raw=slowly(), who=self.friend, expect=423))
        await reached.wait()
        await self.act("timeout", sekunden=60)
        await request
        self.assertNotIn("schleicher", [item["name"] for item in self.store.commands()])

        async def password():
            yield b'{"current_password": "' + PASSWORD.encode() + b'", '
            await asyncio.sleep(.15)
            yield b'"password": "Neues-Passwort-2027"}'
        await self.act("timeout_ende")
        before = self.bus.auth.get(self.id)["password"]
        request = asyncio.ensure_future(self.call("POST", "/api/password", raw=password(), who=self.friend, expect=423))
        await asyncio.sleep(.05)
        await self.act("timeout", sekunden=60)
        await request
        self.assertEqual(self.bus.auth.get(self.id)["password"], before)

    async def test_order_in_the_middle_of_its_work_is_caught_as_well(self):
        """Connecting reads a file in the background. The answer to the owner waits for it, and what it ordered is stopped."""
        self.worker_on()
        started, go = asyncio.Event(), asyncio.Event()
        real = social_api.private_file

        async def slow(work, *args):
            started.set()
            await go.wait()
            return await real(work, *args)
        with patch.object(social_api, "private_file", slow):
            connecting = asyncio.ensure_future(self.post("/api/social/connect", {"slot": "twitch:kanal"}, who=self.friend, expect=202))
            await started.wait()
            stopping = asyncio.ensure_future(self.act("timeout", sekunden=60))
            await asyncio.sleep(.1)
            self.assertFalse(stopping.done())
            go.set()
            order, answer = await asyncio.gather(connecting, stopping)
        self.assertEqual(answer["gestoppt"], 1)
        self.assertIsNone(self.store.claim_job())
        self.assertEqual(self.store.job(order["id"])["status"], "error")

    async def test_many_requests_at_once_while_the_owner_presses_the_button(self):
        async def one(number):
            async with self.client.post("/api/social/commands", data=json.dumps({"name": f"b{number}", "reply": "Hallo"}), headers={**self.friend, "Content-Type": "application/json"}) as response:
                return number, response.status
        tasks = [asyncio.ensure_future(one(number)) for number in range(40)]
        answer = asyncio.ensure_future(self.act("timeout", sekunden=60))
        await answer
        names = {item["name"] for item in self.store.commands()}  # At the moment the owner reads "Freund hat Pause".
        results = await asyncio.gather(*tasks)
        self.assertEqual({item["name"] for item in self.store.commands()}, names)
        self.assertEqual({status for _, status in results} - {201, 423}, set())
        self.assertEqual({f"b{number}" for number, status in results if status == 201}, {name for name in names if re.fullmatch(r"b\d+", name)})

    async def test_queued_discord_orders_are_not_carried_out_by_any_version_of_the_bot(self):
        bots = self.bot_side()
        ban = {"kind": "moderation", "payload": {"command": "kick", "target": "1", "reason": "Test", "confirm": True}}
        first = await self.discord({}, **ban)
        taken = bots.claim("jarvis")  # The bot has it in its hands already.
        self.assertEqual(taken["id"], first["id"])
        bots.authorize_queued(taken)
        second, waiting = await self.discord({}, **ban), await self.discord({"creator_name": "Wartet"}, bot="ultron")
        other = await self.discord({"creator_name": "Vom Besitzer"}, who=self.me)
        answer = await self.act("timeout", sekunden=60)
        self.assertEqual(answer["gestoppt"], 2)
        with self.assertRaises(AuthorizationError):
            bots.authorize_queued(taken)
        self.assertEqual(bots.claim("jarvis")["id"], other["id"])
        self.assertIsNone(bots.claim("jarvis"))
        self.assertIsNone(bots.claim("ultron"))
        for order in (second, waiting):
            self.assertEqual(self.bus.action(order["id"])["status"], "cancelled")
        self.assertNotEqual(self.discord_settings("ultron")["creator_name"], "Wartet")
        # Still signed in, and afterwards everything works as before.
        await self.act("timeout_ende")
        await self.discord({"creator_name": "Wieder da"}, bot="ultron")
        self.assertTrue(bots.authorize_queued(bots.claim("ultron")))
        entry = next(item for item in await self.history(person=self.id) if item["art"] == "discord" and "Creators" in item["text"] and item["status"] == "nicht_uebernommen")
        self.assertFalse(entry["rueckgaengig"]["moeglich"])

    async def test_queued_chat_orders_are_stopped(self):
        self.worker_on()
        order = await self.order("say", {"persona": "jarvis", "text": "Noch schnell", "platforms": []}, who=self.friend)
        mine = await self.order("say", {"persona": "jarvis", "text": "Vom Besitzer", "platforms": []})
        self.assertEqual((await self.act("timeout", sekunden=60))["gestoppt"], 1)
        self.assertEqual(self.store.claim_job()["id"], mine["id"])
        self.assertIsNone(self.store.claim_job())
        self.assertEqual(self.store.job(order["id"])["status"], "error")

    async def test_slow_answer_never_keeps_the_owner_waiting_for_ever(self):
        self.worker_on()
        started, go = asyncio.Event(), asyncio.Event()
        real = social_api.private_file

        async def slow(work, *args):
            started.set()
            await go.wait()
            return await real(work, *args)
        with patch.object(operator_api, "SETTLE_SECONDS", .1), patch.object(social_api, "private_file", slow):
            connecting = asyncio.ensure_future(self.post("/api/social/connect", {"slot": "twitch:kanal"}, who=self.friend, expect=202))
            await started.wait()
            begin = time.monotonic()
            await self.act("timeout", sekunden=60)
            self.assertLess(time.monotonic() - begin, 2)
            go.set()
            order = await connecting
        self.assertEqual(self.store.job(order["id"])["status"], "error")  # What still came afterwards is stopped on arrival.
        self.assertEqual(self.operator.under_way, {})


class OtherLimitsTests(OperatorCase):
    def make_app(self):
        app = super().make_app()

        async def new(request):
            app.setdefault("neu", []).append(1)
            return web.json_response({"ok": True})
        app.router.add_post("/api/neu", new)  # Somebody adds a page and does not think of this area.
        app.router.add_post("/api/social/neu", new)
        return app

    async def test_frozen_may_look_but_not_change(self):
        await self.discord({"creator_name": "Schon gespeichert"})
        await self.act("einfrieren", grund="Ich räume gerade auf")
        self.assertEqual((await self.look())["status"]["art"], "eingefroren")
        for path in ("/api/state", "/api/social/state", "/api/social/live"):
            await self.get(path, who=self.friend)
        await self.call("HEAD", "/api/state", who=self.friend)
        await self.call("PATCH", "/api/preferences", {"theme": "dark"}, who=self.friend)
        await self.post("/api/social/probe", {"text": "Hallo"}, who=self.friend)
        before = self.dump()[1]
        for method, path, body in (("POST", "/api/social/commands", CARD), ("PATCH", "/api/social/settings", {"kanalname": "X"}), ("DELETE", "/api/social/commands/" + self.store.commands()[0]["id"], None),
                                   ("POST", "/api/actions", {}), ("POST", "/api/social/actions", {}), ("POST", "/api/social/disconnect", {"slot": "twitch:kanal"}), ("PUT", "/api/social/apps/twitch", {}),
                                   ("POST", "/api/neu", {}), ("POST", "/api/social/neu", {}), ("POST", "/api/users", {}), ("PATCH", "/api/users/owner", {})):
            with self.subTest(path=path):
                self.assertEqual((await self.call(method, path, body, who=self.friend, expect=423))["sperre"], {"art": "eingefroren", "bis": None, "grund": "Ich räume gerade auf"})
        self.assertNotIn("neu", self.app)
        self.assertEqual(self.dump()[1], before)
        self.assertEqual(self.discord_settings()["creator_name"], "Schon gespeichert")  # Saved before, so it stays.
        await self.act("auftauen")
        await self.post("/api/neu", {}, who=self.friend)
        self.assertEqual(self.app["neu"], [1])

    async def test_new_page_is_shut_until_somebody_has_looked_at_it(self):
        await self.act("schloss", was="schutz", ziel="links")
        await self.post("/api/social/neu", {}, who=self.friend, expect=423)
        await self.act("zustimmung_an")
        for path in ("/api/neu", "/api/social/neu"):
            await self.post(path, {}, who=self.friend, expect=423)
        self.assertNotIn("neu", self.app)
        await self.post("/api/social/neu", {})
        self.assertEqual(self.app["neu"], [1])

    async def test_website_only_for_the_owner(self):
        await self.act("nur_ich")
        self.assertEqual((await self.look())["status"]["art"], "zu")
        self.assertEqual((await self.get("/api/state", who=self.friend, expect=423))["sperre"]["art"], "zu")
        await self.get("/api/state")
        self.assertTrue((await self.get("/api/operator"))["schalter"]["nur_ich"]["an"])
        again = self.restarted()
        self.assertEqual(again["operator"].status(self.id)["art"], "zu")
        await self.act("nur_ich_ende")
        await self.get("/api/state", who=self.friend)

    async def test_sign_out_everywhere_and_shutting_out(self):
        second = self.sign_in(self.id)
        await self.look(second)
        self.assertTrue((await self.person())["online"])
        await self.act("abmelden")
        for who in (self.friend, second):
            await self.get("/api/state", who=who, expect=401)
        self.assertFalse((await self.person())["online"])
        fresh = self.sign_in(self.id)
        await self.discord({"creator_name": "Wartet"}, who=fresh)
        self.assertEqual((await self.act("sperren", grund="Reicht"))["gestoppt"], 1)
        await self.get("/api/state", who=fresh, expect=401)
        self.assertIsNone(self.bot_side().claim("jarvis"))
        self.assertFalse((await self.person())["aktiv"])
        await self.act("entsperren")
        self.assertTrue(self.bus.auth.get(self.id)["enabled"])
        self.assertEqual(self.bus.auth.get(self.id)["permissions"], EVERYTHING)

    async def test_emergency_stop_remembers_and_nobody_else_ends_it(self):
        self.worker_on()
        await self.order("say", {"persona": "jarvis", "text": "Gleich", "platforms": []}, who=self.friend)
        self.assertIn("Ein wartender", (await self.act("notaus"))["text"])
        self.assertIsNone(self.store.claim_job())
        self.assertFalse(self.store.settings()["aktiv"])
        for body in ({"aktiv": True}, {"akt\u200biv": True}, {"kanalname": "Neu", "aktiv": True}):
            self.assertTrue((await self.call("PATCH", "/api/social/settings", body, who=self.friend, expect=423))["notaus"])
        self.assertTrue((await self.order("say", {"persona": "jarvis", "text": "Trotzdem", "platforms": []}, who=self.friend, expect=423))["notaus"])
        await self.call("PATCH", "/api/social/settings", {"kanalname": "Geht"}, who=self.friend)
        self.assertFalse(self.store.settings()["aktiv"])
        self.assertIn("schon an", (await self.act("notaus"))["text"])
        await self.act("notaus_ende")
        self.assertTrue(self.store.settings()["aktiv"])
        self.store.change_settings({"aktiv": False})  # It was off before: then it stays off afterwards.
        await self.act("notaus")
        await self.act("notaus_ende")
        self.assertFalse(self.store.settings()["aktiv"])

    async def test_emergency_stop_together_with_the_usual_switch_and_save_points(self):
        point = (await self.act("speichern", name="Alles an"))["id"]
        await self.act("notaus")
        await self.call("PATCH", "/api/social/settings", {"kanalname": "Anders"})
        await self.act("laden", id=point)
        self.assertEqual((self.store.settings()["aktiv"], self.store.settings()["kanalname"]), (False, ""))
        self.assertTrue((await self.get("/api/operator"))["schalter"]["notaus"]["an"])
        await self.act("notaus_ende")
        self.assertTrue(self.store.settings()["aktiv"])
        await self.act("notaus")
        await self.call("PATCH", "/api/social/settings", {"aktiv": True})  # The owner may simply use the switch on the page.
        self.assertFalse((await self.get("/api/operator"))["schalter"]["notaus"]["an"])
        await self.call("PATCH", "/api/social/settings", {"aktiv": False}, who=self.friend)
        await self.call("PATCH", "/api/social/settings", {"aktiv": True}, who=self.friend)


class LockTests(OperatorCase):
    async def lock(self, what, target, **more):
        return (await self.act("schloss", was=what, ziel=target, **more))["id"]

    async def test_locked_things_and_the_ways_around_them(self):
        discord = next(item for item in self.store.commands() if item["name"] == "discord")
        link = self.store.save_link({"name": "shop", "url": "shop.example"})
        other = self.store.save_link({"name": "yt", "url": "yt.example"})
        timer = self.store.save_timer({"name": "Hinweis", "text": "Hallo"})
        locks = [await self.lock("befehl", discord["id"], grund="Bleibt so"), await self.lock("link", link["id"]), await self.lock("automatisch", timer["id"]), await self.lock("schutz", "links")]
        before = self.dump()[1]
        for method, path, body, name in (
                ("PATCH", f"/api/social/commands/{discord['id']}", {"reply": "Neu"}, "Befehl !discord"), ("PATCH", f"/api/social/commands/{discord['id']}", {"enabled": False}, "Befehl !discord"),
                ("PATCH", f"/api/social/commands/{discord['id']}", {"name": "weg"}, "Befehl !discord"), ("DELETE", f"/api/social/commands/{discord['id']}", None, "Befehl !discord"),
                ("PATCH", f"/api/social/%63ommands/{discord['id']}", {"rep\u200bly": "Neu"}, "Befehl !discord"), ("DELETE", f"/api/social/links/{link['id']}", None, "shop"),
                # These take the main link away from the locked one without naming it.
                ("PATCH", f"/api/social/links/{other['id']}", {"main": True}, "shop"), ("POST", "/api/social/links", {"name": "neu", "url": "neu.example", "main": True}, "shop"),
                ("PATCH", f"/api/social/timers/{timer['id']}", {"minutes": 60}, "Hinweis"), ("PATCH", "/api/social/settings", {"schutz": {"links": {"aktiv": False}}}, "Fremde Links"),
                ("PATCH", "/api/social/settings", {"sch\u200butz": {"li\u200bnks": {"frei_ab": "alle"}}}, "Fremde Links"), ("PATCH", "/api/social/settings", {"kanalname": "Neu", "schutz": {"links": {"erlaubt": []}}}, "Fremde Links"),
                ("PATCH", "/api/social/settings", {"aufgaben": {"schutz": False}}, "Fremde Links"), ("PATCH", "/api/social/settings", {"aufgaben": {"befehle": False}}, "Befehl !discord")):
            with self.subTest(path=path, body=body):
                answer = await self.call(method, path, body, who=self.friend, expect=423)
                self.assertIn(name, answer["error"])
                self.assertIn(answer["schloss"]["id"], locks)
        self.assertEqual(self.dump()[1], before)
        # Everything next to it stays free, also a form that sends the locked value unchanged.
        await self.call("PATCH", "/api/social/settings", {"schutz": {"gross": {"aktiv": True}, "links": self.store.settings()["schutz"]["links"]}}, who=self.friend)
        await self.post("/api/social/commands", CARD, who=self.friend, expect=201)
        await self.call("PATCH", f"/api/social/links/{other['id']}", {"url": "yt2.example"}, who=self.friend)
        self.assertEqual(len((await self.look())["schloesser"]), 4)
        self.assertEqual((await self.look())["schloesser"][0]["grund"], "Bleibt so")
        # The owner changes what he likes, and opens it again.
        await self.call("PATCH", f"/api/social/commands/{discord['id']}", {"reply": "Vom Besitzer"})
        for identity in locks:
            await self.act("schloss_weg", id=identity)
        await self.call("DELETE", f"/api/social/commands/{discord['id']}", None, who=self.friend)

    async def test_lock_follows_a_new_name_and_sleeps_while_the_thing_is_gone(self):
        discord = next(item for item in self.store.commands() if item["name"] == "discord")
        await self.lock("befehl", discord["id"])
        await self.call("PATCH", f"/api/social/commands/{discord['id']}", {"name": "server"})
        self.assertEqual((await self.look())["schloesser"][0]["name"], "!server")
        await self.call("DELETE", f"/api/social/commands/{discord['id']}", None)
        self.assertEqual((await self.look())["schloesser"], [])
        await self.act("rueckgaengig", ids=[(await self.history())[0]["id"]])
        await self.call("DELETE", f"/api/social/commands/{discord['id']}", None, who=self.friend, expect=423)

    async def test_deleting_the_main_link_must_not_promote_a_locked_one(self):
        first = self.store.save_link({"name": "eins", "url": "eins.example"})
        second = self.store.save_link({"name": "zwei", "url": "zwei.example"})
        await self.lock("link", second["id"])
        await self.call("DELETE", f"/api/social/links/{first['id']}", None, who=self.friend, expect=423)
        self.assertEqual(len(self.store.links()), 2)

    async def test_whole_pages(self):
        self.worker_on()
        self.store.saw("twitch", "77", "Max")
        for page, attempts in {
            "social-befehle": [("POST", "/api/social/commands", CARD), ("PATCH", "/api/social/settings", {"befehlszeichen": "?"})],
            "social-schutz": [("PATCH", "/api/social/settings", {"nie_bestrafen": ["max"]}), ("PATCH", "/api/social/settings", {"schutz": {"gross": {"aktiv": True}}})],
            "social-stimme": [("PATCH", "/api/social/settings", {"ansagen": {"bann": "Weg"}}), ("PATCH", "/api/social/settings", {"nur_wenn_live": True})],
            "social-verbinden": [("PATCH", "/api/social/settings", {"bots": {"youtube": {"ultron": False}}}), ("PATCH", "/api/social/settings", {"aufgaben": {"bann": False}}), ("PATCH", "/api/social/settings", {"plaudern_aktiv": False})],
            "social": [("PATCH", "/api/social/settings", {"aktiv": False})],
            "freigaben": [("PATCH", "/api/social/settings", {"bots": {"twitch": {"ultron": False}}}), ("PUT", "/api/social/apps/twitch", {"client_id": "neue-client-id"}), ("POST", "/api/social/disconnect", {"slot": "twitch:kanal"})],
            "social-chat": [("POST", "/api/social/regulars", {"platform": "twitch", "user_id": "77", "on": True}), ("POST", "/api/social/actions", {"kind": "s\u200bay", "confirm": True, "payload": {"persona": "jarvis", "text": "Hi"}})],
            "social-gewinnspiel": [("POST", "/api/social/actions", {"kind": "gewinnspiel_start", "confirm": True, "payload": {"prize": "Key", "minutes": 5}})],
            "channels": [("POST", "/api/actions", {"patch": {"channels": {"welcome": None}}})], "embeds": [("POST", "/api/actions", {"patch": {"color": "#112233"}})],
            "settings": [("POST", "/api/actions", {"patch": {"creator_name": "Neu"}}), ("POST", "/api/actions", {"patch": {"color": "#112233", "creator_name": "Neu"}})],
        }.items():
            identity = await self.lock("seite", page)
            for method, path, body in attempts:
                with self.subTest(page=page, body=body):
                    if path == "/api/actions":
                        answer = await self.discord(body["patch"], expect=423)
                    else:
                        answer = await self.call(method, path, body, who=self.friend, expect=423)
                    self.assertEqual(answer["schloss"]["ziel"], page)
            await self.act("schloss_weg", id=identity)
        self.assertIsNone(self.store.claim_job())
        self.assertIsNone(self.bot_side().claim("jarvis"))
        self.assertEqual(self.store.settings(), schema.DEFAULT_SETTINGS)
        self.assertEqual(self.vault.public_app("twitch")["client_id"], "planted-client-id")


class HistoryTests(OperatorCase):
    def test_every_page_that_changes_something_is_known_here(self):
        """A new one has to be sorted in: does it change something, can it be tried out, and what does the history say about it?"""
        known = operator_api.HARMLESS | operator_api.STAGED | operator_api.WITH_SECRETS
        for route in self.app.router.routes():
            name = route.resource.canonical
            if route.method not in {"GET", "HEAD"} and not name.startswith("/api/operator"):
                with self.subTest(name=name):
                    self.assertIn(name, known)

    async def undo(self, *ids, expect=200, **more):
        return await self.act("rueckgaengig", ids=list(ids), expect=expect, **more)

    async def test_every_kind_is_told_in_plain_german_and_can_be_taken_back(self):
        discord = next(item for item in self.store.commands() if item["name"] == "discord")
        first = self.store.save_link({"name": "shop", "url": "shop.example"})
        second = self.store.save_link({"name": "yt", "url": "yt.example"})
        timer = self.store.save_timer({"name": "Hinweis", "text": "Hallo", "minutes": 20})
        self.store.saw("twitch", "77", "Max")
        self.store.used(discord["id"])
        command, settings = f"/api/social/commands/{discord['id']}", "/api/social/settings"
        for method, path, body, text, kind in (
                ("PATCH", command, {"reply": "Hier: {link:shop}"}, "hat die Antwort von !discord geändert", "befehl"), ("PATCH", command, {"enabled": False}, "hat !discord ausgeschaltet", "befehl"),
                ("PATCH", command, {"level": "mod"}, "hat bei !discord geändert, wer den Befehl benutzen darf", "befehl"), ("PATCH", command, {"cooldown": 60}, "hat die Wartezeit von !discord geändert", "befehl"),
                ("PATCH", command, {"name": "dizcord"}, "hat !discord in !dizcord umbenannt", "befehl"), ("PATCH", command, {"reply": "Neu", "platforms": ["twitch"]}, "hat !discord geändert: Antwort und Wo", "befehl"),
                ("DELETE", command, None, "hat den Befehl !discord gelöscht", "befehl"), ("POST", "/api/social/commands", CARD, "hat den Befehl !regeln angelegt", "befehl"),
                ("PATCH", f"/api/social/links/{second['id']}", {"url": "https://neu.example"}, "hat die Adresse vom Link „yt“ geändert", "link"),
                ("PATCH", f"/api/social/links/{second['id']}", {"main": True}, "hat den Link „yt“ zum Hauptlink gemacht", "link"), ("DELETE", f"/api/social/links/{first['id']}", None, "hat den Link „shop“ gelöscht", "link"),
                ("PATCH", f"/api/social/timers/{timer['id']}", {"minutes": 45}, "hat bei der automatischen Nachricht „Hinweis“ geändert, wie oft sie kommt", "automatisch"),
                ("PATCH", f"/api/social/timers/{timer['id']}", {"enabled": False}, "hat die automatische Nachricht „Hinweis“ ausgeschaltet", "automatisch"),
                ("DELETE", f"/api/social/timers/{timer['id']}", None, "hat die automatische Nachricht „Hinweis“ gelöscht", "automatisch"),
                ("PATCH", settings, {"schutz": {"links": {"aktiv": False}}}, "hat den Schutz „Fremde Links“ ausgeschaltet", "schutz"),
                ("PATCH", settings, {"schutz": {"woerter": {"liste": ["spoiler", "doof"]}}}, "hat den Schutz „Verbotene Wörter“ geändert: Verbotene Wörter", "schutz"),
                ("PATCH", settings, {"ansagen": {"pause_ende": "Weiter geht's!"}}, "hat den Text „Die Pause ist vorbei“ geändert", "ansage"), ("PATCH", settings, {"ansagen_aktiv": {"bann": False}}, "hat die Ansage „Jemand fliegt ganz raus“ ausgeschaltet", "ansage"),
                ("PATCH", settings, {"bots": {"youtube": {"ultron": False}}}, "hat Ultron auf YouTube ausgeschaltet", "einstellung"), ("PATCH", settings, {"aufgaben": {"links": False}}, "hat die Aufgabe „Links schicken“ ausgeschaltet", "einstellung"),
                ("PATCH", settings, {"aktiv": False}, "hat Jarvis und Ultron im Live-Chat ausgeschaltet", "einstellung"), ("PATCH", settings, {"kanalname": "Neuer Name"}, "hat „Kanalname“ geändert", "einstellung"),
                ("PATCH", settings, {"kanalname": "Neu", "befehlszeichen": "?"}, "hat 2 Einstellungen geändert: „Kanalname“ und „Zeichen vor den Befehlen“", "einstellung"),
                ("POST", "/api/social/regulars", {"platform": "twitch", "user_id": "77", "on": True}, "hat Max zum Stammgast gemacht", "stammgast")):
            with self.subTest(text=text):
                before = operator_api.picture(self.store)
                await self.call(method, path, body, who=self.friend, expect=201 if method == "POST" and path.endswith("commands") else 200)
                self.assertNotEqual(operator_api.picture(self.store), before)
                entry = await self.last()
                self.assertEqual((entry["text"], entry["art"], entry["person"]["name"], entry["status"]), (text, kind, "Freund", "fertig"))
                self.assertTrue(entry["rueckgaengig"]["moeglich"])
                revision = self.store.revision()
                await self.undo(entry["id"])
                self.assertEqual(operator_api.picture(self.store), before)  # Also the same id and the same counter.
                self.assertGreater(self.store.revision(), revision)  # Otherwise the chat bot would not notice.
                after = await self.last()
                self.assertFalse(after["rueckgaengig"]["moeglich"])
                self.assertTrue(after["rueckgaengig"]["zeit"])
                await self.undo(entry["id"], expect=409)
        fields = {row["name"]: row for item in await self.history(person=self.id) for row in item["felder"]}
        self.assertEqual((fields["Wartezeit"]["vorher"], fields["Wartezeit"]["nachher"]), ("15 Sekunden", "1 Minute"))
        self.assertEqual((fields["Wer darf"]["vorher"], fields["Wer darf"]["nachher"]), ("Alle im Chat", "Moderatoren"))
        self.assertEqual(fields["Verbotene Wörter"]["dazu"], ["spoiler", "doof"])

    async def test_taking_back_can_be_taken_back(self):
        await self.call("PATCH", "/api/social/settings", {"kanalname": "Neu"}, who=self.friend)
        entry = await self.last()
        await self.undo(entry["id"])
        mine = (await self.history())[0]
        self.assertEqual((mine["person"]["id"], mine["betrifft"]["id"], mine["text"]), ("owner", self.id, "hat eine Änderung von Freund zurückgenommen: hat „Kanalname“ geändert"))
        await self.undo(mine["id"])
        self.assertEqual(self.store.settings()["kanalname"], "Neu")
        self.assertTrue((next(item for item in await self.history() if item["id"] == entry["id"]))["rueckgaengig"]["moeglich"])
        await self.undo(entry["id"])
        self.assertEqual(self.store.settings()["kanalname"], "")

    async def test_nothing_is_overwritten_without_asking(self):
        discord = next(item for item in self.store.commands() if item["name"] == "discord")
        path = f"/api/social/commands/{discord['id']}"
        await self.call("PATCH", path, {"reply": "Vom Freund"}, who=self.friend)
        entry = await self.last()
        await self.call("PATCH", path, {"cooldown": 99})  # Something else about the same command is no conflict.
        await self.undo(entry["id"])
        now = next(item for item in self.store.commands() if item["id"] == discord["id"])
        self.assertEqual((now["reply"], now["cooldown"]), (discord["reply"], 99))
        await self.call("PATCH", path, {"reply": "Noch mal"}, who=self.friend)
        entry = await self.last()
        await self.call("PATCH", path, {"reply": "Vom Besitzer"})
        answer = await self.undo(entry["id"], expect=409)
        self.assertEqual([(item["id"], item["trotzdem"]) for item in answer["konflikte"]], [(entry["id"], True)])
        self.assertEqual(next(item for item in self.store.commands() if item["id"] == discord["id"])["reply"], "Vom Besitzer")
        preview = await self.undo(entry["id"], vorschau=True)
        self.assertEqual((preview["anzahl"], len(preview["konflikte"])), (1, 1))
        await self.undo(entry["id"], trotzdem=True)
        self.assertEqual(next(item for item in self.store.commands() if item["id"] == discord["id"])["reply"], discord["reply"])

    async def test_conflicts_that_cannot_be_forced(self):
        discord = next(item for item in self.store.commands() if item["name"] == "discord")
        await self.call("DELETE", f"/api/social/commands/{discord['id']}", None, who=self.friend)
        entry = await self.last()
        self.store.save_command({"name": "server", "aliases": ["dc"], "reply": "Ich habe jetzt den Kurznamen"})
        for more in ({}, {"trotzdem": True}):
            answer = await self.undo(entry["id"], expect=409, **more)
            self.assertFalse(answer["konflikte"][0]["trotzdem"])
            self.assertIn("Namen", answer["error"])
        self.assertNotIn(discord["id"], [item["id"] for item in self.store.commands()])
        # An entry that was changed and then deleted comes back on purpose.
        other = next(item for item in self.store.commands() if item["name"] == "titel")
        await self.call("PATCH", f"/api/social/commands/{other['id']}", {"reply": "Anders"}, who=self.friend)
        entry = await self.last()
        self.store.delete("commands", other["id"])
        await self.undo(entry["id"], expect=409)
        await self.undo(entry["id"], trotzdem=True)
        self.assertEqual(next(item for item in self.store.commands() if item["id"] == other["id"])["reply"], other["reply"])

    async def test_several_at_once_in_the_right_order_or_not_at_all(self):
        before = operator_api.picture(self.store)
        since = self.operator.clock()
        path = f"/api/social/commands/{next(item for item in self.store.commands() if item['name'] == 'discord')['id']}"
        await self.call("PATCH", path, {"reply": "Eins"}, who=self.friend)
        await self.call("PATCH", path, {"reply": "Zwei", "name": "server", "aliases": []}, who=self.friend)
        await self.post("/api/social/commands", {"name": "discord", "reply": "Der neue"}, who=self.friend, expect=201)
        await self.call("DELETE", path, None, who=self.friend)
        for name in ("a", "b"):
            await self.post("/api/social/links", {"name": name, "url": f"{name}.example", "main": True}, who=self.friend, expect=201)
        await self.call("PATCH", "/api/social/settings", {"schutz": {"gross": {"aktiv": True}}}, who=self.friend)
        await self.call("PATCH", "/api/social/settings", {"schutz": {"gross": {"aktiv": False, "prozent": 90}}}, who=self.friend)
        await self.call("PATCH", "/api/social/settings", {"kanalname": "Vom Besitzer"})
        after = operator_api.picture(self.store)
        preview = await self.act("rueckgaengig", person=self.id, seit=since, vorschau=True)
        self.assertEqual((preview["anzahl"], preview["konflikte"]), (8, []))
        self.assertEqual(operator_api.picture(self.store), after)
        # Something in the way: nothing at all happens.
        self.store.save_command({"name": "neu", "aliases": ["dc"], "reply": "Im Weg"})
        after = operator_api.picture(self.store)
        await self.act("rueckgaengig", ids=[item["id"] for item in preview["eintraege"]], expect=409)
        self.assertEqual(operator_api.picture(self.store), after)
        self.store.delete("commands", next(item for item in self.store.commands() if item["name"] == "neu")["id"])
        self.assertIn("8 Änderungen", (await self.act("rueckgaengig", person=self.id, seit=since))["text"])
        before["settings"]["kanalname"] = "Vom Besitzer"
        self.assertEqual(operator_api.picture(self.store), before)
        mine = (await self.history())[0]
        self.assertEqual(mine["text"], "hat 8 Änderungen von Freund zurückgenommen")
        await self.act("rueckgaengig", person=self.id, seit=since, expect=400)

    async def test_the_last_one_or_two(self):
        for name in ("Eins", "Zwei", "Drei"):
            await self.call("PATCH", "/api/social/settings", {"kanalname": name}, who=self.friend)
        await self.act("rueckgaengig", person=self.id)
        self.assertEqual(self.store.settings()["kanalname"], "Zwei")
        await self.act("rueckgaengig", person=self.id, anzahl=2)
        self.assertEqual(self.store.settings()["kanalname"], "")

    async def test_discord_settings(self):
        await self.discord({"creator_name": "Neu", "channels": {"welcome": None}, "messages": {"welcome": "Hallo {name}"}})
        entry = await self.last()
        self.assertEqual((entry["art"], entry["status"]), ("discord", "wartet"))
        self.assertTrue(entry["text"].startswith("hat bei Jarvis 3 Einstellungen geändert: "))
        self.assertEqual({row["name"]: row["nachher"] for row in entry["felder"]}["Willkommen"], "Hallo {name}")
        self.assertIn("#willkommen", [row["vorher"] for row in entry["felder"]])
        old = offline_state.example_guild("jarvis")["settings"]
        await self.undo(entry["id"])
        now = self.discord_settings()
        self.assertEqual([now[key] for key in ("creator_name", "channels", "messages")], [old[key] for key in ("creator_name", "channels", "messages")])
        order = self.bot_side()
        self.assertEqual(order.claim("jarvis")["actor_id"], self.id)
        self.assertTrue(order.authorize_queued(order.claim("jarvis")))
        for patch_, text in (({"command_settings": {"ping": {"enabled": False}}}, "hat bei Jarvis /status ausgeschaltet"), ({"links": {"youtube": "https://youtube.com/@x"}}, "hat bei Jarvis den Link zu YouTube geändert"),
                             ({"sources": [{"platform": "twitch", "account": "beispiel", "enabled": True}]}, "hat bei Jarvis die Liste „Videos & Streams“ geändert"), ({"text_xp": 20}, "hat bei Jarvis „XP pro Textnachricht“ geändert"),
                             ({"features": [item for item in old["features"] if item != "rank"]}, "hat bei Jarvis die Aufgabe „Rangkarte zeigen“ ausgeschaltet"), ({"voice_enabled": False}, "hat bei Jarvis „Sprachchat-XP aktiv“ ausgeschaltet"),
                             ({"level_roles": {"5": old["channels"]["welcome"]}}, "hat bei Jarvis „Belohnungsrollen“ geändert"), ({"history_scan_overrides": {"welcome": 5}}, "hat bei Jarvis „Ältere Nachrichten einlesen“ geändert")):
            with self.subTest(text=text):
                before = self.discord_settings()
                await self.discord(patch_)
                self.assertNotEqual(self.discord_settings(), before)
                self.assertEqual((await self.last())["text"], text)
                await self.act("rueckgaengig", person=self.id)
                now = self.discord_settings()
                for key in patch_:
                    if key != "history_scan_overrides" and key != "command_settings":  # There the usual value is spelled out now, which means the same.
                        self.assertEqual(now[key], before[key])
        self.assertTrue(self.discord_settings()["command_settings"]["ping"]["enabled"])

    async def test_first_own_design_of_a_discord_message(self):
        """The bots never forget a key, so going back means the standard design."""
        before = self.discord_settings()
        template = {"title": "Hallo!", "description": "Schön, dass du da bist.", "color": "#112233", "fields": [{"name": "Regeln", "value": "Seid nett."}]}
        await self.discord({"embed_templates": {"welcome": template}})
        self.assertEqual((await self.last())["text"], "hat bei Jarvis die Nachricht „Willkommen“ geändert")
        await self.act("rueckgaengig", person=self.id)
        now = self.discord_settings()
        self.assertNotIn("Hallo!", json.dumps(now["embed_templates"], ensure_ascii=False))
        self.assertEqual({key: value for key, value in now.items() if key != "embed_templates"}, {key: value for key, value in before.items() if key != "embed_templates"})
        await self.discord({"embed_templates": {"welcome": {**template, "title": "Zweite Fassung"}}})
        await self.discord({"embed_templates": {"welcome": {"title": "Dritte Fassung"}}})
        self.assertEqual((await self.last())["felder"], [{"name": "Willkommen", "vorher": "Zweite Fassung", "nachher": "Dritte Fassung"}])
        await self.act("rueckgaengig", person=self.id)
        self.assertEqual(self.discord_settings()["embed_templates"]["welcome"]["title"], "Zweite Fassung")

    async def test_discord_conflict_and_orders_that_never_arrived(self):
        await self.discord({"creator_name": "Vom Freund"})
        entry = await self.last()
        await self.discord({"creator_name": "Vom Besitzer"}, who=self.me)
        await self.undo(entry["id"], expect=409)
        self.assertEqual(self.discord_settings()["creator_name"], "Vom Besitzer")
        order = await self.discord({"text_xp": 33})
        self.bus.finish(order["id"], {"text": "Geht nicht"}, "error")
        entry = await self.last()
        self.assertEqual((entry["status"], entry["rueckgaengig"]["moeglich"]), ("nicht_uebernommen", False))
        await self.undo(entry["id"], expect=409)
        # A failing queue leaves the live chat as it was: both or nothing.
        since = self.operator.clock()
        await self.discord({"text_xp": 44})
        await self.call("PATCH", "/api/social/settings", {"kanalname": "Beides"}, who=self.friend)
        with patch.object(self.bus, "enqueue", side_effect=ValueError("Geht nicht")):
            await self.act("rueckgaengig", person=self.id, seit=since, expect=400)
        self.assertEqual(self.store.settings()["kanalname"], "Beides")
        await self.act("rueckgaengig", person=self.id, seit=since)
        self.assertEqual((self.store.settings()["kanalname"], self.discord_settings()["text_xp"]), ("", 15))

    def waiting_orders(self):
        return {tuple(json.loads(row["payload"])["patch"]): row["id"] for row in self.operator.rows("SELECT id,payload FROM dashboard_actions WHERE status='pending' ORDER BY rowid")}

    async def mixed_order(self):
        """One change of everything at once, already taken over by the bot."""
        old = self.discord_settings()
        new = {"creator_name": "Quatsch", "channels": {"welcome": None, "farewell": None}, "text_xp": 99, "sources": [{"platform": "twitch", "account": "beispiel", "enabled": True}], "level_roles": {"5": old["channels"]["logs"]}}
        self.bus.finish((await self.discord(new))["id"], {"text": "Gespeichert."})
        return old, new, await self.last()

    async def test_channel_that_is_gone_does_not_keep_the_rest_from_going_back(self):
        since = self.operator.clock()
        old, new, entry = await self.mixed_order()
        shown = lambda keys: {key: self.discord_settings()[key] for key in keys}
        answer = await self.undo(entry["id"])
        orders = self.waiting_orders()
        self.assertEqual({key: set(key) for key in orders}, {("creator_name", "text_xp"): {"creator_name", "text_xp"}, **{(key,): {key} for key in ("channels", "sources", "level_roles")}})
        lines = {item["id"]: item for item in await self.history(person="owner")}
        self.assertEqual(set(answer["zeilen"]), set(lines))
        for label, keys in (("Kanäle", 2), ("Videos & Streams", 1), ("Belohnungsrollen", 1), ("übrige Einstellungen", 2)):
            line, = (item for item in lines.values() if item["text"].startswith(f"hat eine Änderung von Freund zurückgenommen ({label}): hat bei Jarvis "))
            self.assertEqual((line["status"], len(line["felder"]), line["betrifft"]["id"]), ("wartet", keys, self.id))
        self.assertEqual(shown(new), {key: old[key] for key in new})
        # Discord does not know one of the channels any more.
        for key, order in orders.items():
            self.bus.finish(order, {"text": "Kanal oder Forum-Beitrag wurde nicht gefunden." if key == ("channels",) else "Gespeichert."}, "error" if key == ("channels",) else "done")
        self.assertEqual(shown(new), {**{key: old[key] for key in new}, "channels": {**old["channels"], **new["channels"]}})
        lines = {item["id"]: item for item in await self.history(person="owner")}
        self.assertEqual(sorted(item["status"] for item in lines.values()), ["fertig", "fertig", "fertig", "nicht_uebernommen"])
        entry = await self.last()
        self.assertEqual(entry["rueckgaengig"], {"moeglich": True, "grund": "", "zeit": None, "hinweis": "Ein Teil davon ging nicht zurück. Kanal oder Forum-Beitrag wurde nicht gefunden."})
        # Counted from the end it does not stand in the way of older ones, but "everything since" tries it again: only the part that is missing.
        await self.act("rueckgaengig", self.id, anzahl=1, expect=400)
        await self.discord({"creator_name": "Vom Besitzer"}, who=self.me)
        self.bus.finish(self.waiting_orders()[("creator_name",)], {"text": "Gespeichert."})
        preview = await self.act("rueckgaengig", self.id, seit=since, vorschau=True)
        self.assertEqual((preview["anzahl"], preview["konflikte"]), (1, []))
        answer = await self.act("rueckgaengig", self.id, seit=since)
        self.assertEqual((list(self.waiting_orders()), len(answer["zeilen"])), ([("channels",)], 1))
        self.bus.finish(self.waiting_orders()[("channels",)], {"text": "Gespeichert."})
        self.assertEqual(shown(new), {**{key: old[key] for key in new}, "creator_name": "Vom Besitzer"})
        self.assertTrue((await self.last())["rueckgaengig"]["zeit"])
        await self.undo(entry["id"], expect=409)
        # Nothing of it went back, and the reason is one of Discord's own.
        await self.discord({"channels": {"videos": None}})
        entry = await self.last()
        await self.undo(entry["id"])
        self.bus.finish(self.waiting_orders()[("channels",)], {"text": "403 Forbidden (error code: 50001): Missing Access"}, "error")
        self.assertEqual((await self.last())["rueckgaengig"]["hinweis"], "Das ging nicht zurück. Der Bot hat es nicht übernommen.")

    async def test_taking_back_a_taking_back_of_several_orders(self):
        old, new, entry = await self.mixed_order()
        shown = lambda: {key: self.discord_settings()[key] for key in new}
        first, friends = {key: old[key] for key in new}, {**new, "channels": {**old["channels"], **new["channels"]}}
        lines = (await self.undo(entry["id"]))["zeilen"]
        self.assertEqual(shown(), first)
        again = (await self.undo(*lines))["zeilen"]  # All of it.
        self.assertEqual((shown(), len(again)), (friends, 4))
        self.assertTrue((await self.last())["rueckgaengig"]["moeglich"])
        lines = (await self.undo(entry["id"]))["zeilen"]
        self.assertEqual(shown(), first)
        channels, = (item["id"] for item in await self.history(person="owner") if item["id"] in lines and "(Kanäle)" in item["text"])
        back = (await self.undo(channels))["zeilen"]  # Only one of them.
        self.assertEqual((shown(), len(back)), ({**first, "channels": friends["channels"]}, 1))
        self.assertTrue((await self.last())["rueckgaengig"]["moeglich"])
        await self.undo(entry["id"])
        self.assertEqual(shown(), first)
        self.assertFalse((await self.last())["rueckgaengig"]["moeglich"])
        await self.undo(entry["id"], expect=409)
        # A line together with the entry it took back: everything as it was before the friend.
        lines = {item["id"]: item for item in await self.history(person="owner") if item["rueckgaengig"]["moeglich"] and "(Belohnungsrollen)" in item["text"]}
        roles = max(lines)
        await self.undo(roles)
        self.assertEqual(shown(), {**first, "level_roles": new["level_roles"]})
        self.assertTrue((await self.last())["rueckgaengig"]["moeglich"])
        rest = max(item["id"] for item in await self.history(person="owner") if item["rueckgaengig"]["moeglich"] and "(übrige Einstellungen)" in item["text"])
        await self.undo(rest, entry["id"])
        self.assertEqual(shown(), first)
        self.assertFalse((await self.last())["rueckgaengig"]["moeglich"])

    def finish(self, refused=()):
        """The bot takes over everything that waits, except for orders with one of these keys. -> what was in them"""
        done = []
        for row in self.operator.rows("SELECT id,payload FROM dashboard_actions WHERE status='pending' ORDER BY rowid"):
            done.append(set(json.loads(row["payload"])["patch"]))
            bad = bool(done[-1] & {*refused})
            self.bus.finish(row["id"], {"text": "Kanal oder Forum-Beitrag wurde nicht gefunden." if bad else "Gespeichert."}, "error" if bad else "done")
        return done

    async def test_back_and_forth_the_history_says_what_is_true(self):
        old = self.discord_settings()["channels"]["welcome"]
        await self.discord({"channels": {"welcome": None}})
        self.finish()
        entry = (await self.last())["id"]

        async def now():
            """(does the change of the friend count?, what the history says about it)"""
            state = next(item for item in await self.history(person=self.id) if item["id"] == entry)["rueckgaengig"]
            self.assertEqual(state["moeglich"], state["zeit"] is None)
            return self.discord_settings()["channels"]["welcome"] != old, state["moeglich"]
        line = entry
        for step in range(5):  # Always the newest line: back, and back again.
            line, = (await self.undo(line))["zeilen"]
            self.finish()
            self.assertEqual(await now(), (step % 2 == 1, step % 2 == 1))
        # The bot refuses to bring the change of the friend back. So it stays taken back, and only the line can be tried once more.
        await self.undo(line)
        self.finish({"channels"})
        self.assertEqual(await now(), (False, False))
        self.assertIn("Das ging nicht zurück.", next(item for item in await self.history() if item["id"] == line)["rueckgaengig"]["hinweis"])
        await self.undo(entry, expect=409)
        second, = (await self.undo(line))["zeilen"]
        self.finish()
        self.assertEqual(await now(), (True, True))
        # Taken back by a new line. An older one that is pressed now has nothing left to do, and it must not hide what comes after it.
        third, = (await self.undo(entry))["zeilen"]
        self.finish()
        self.assertEqual((await self.undo(second))["zeilen"], [])
        self.assertEqual((self.finish(), await now()), ([], (False, False)))
        await self.undo(third)
        self.finish()
        self.assertEqual(await now(), (True, True))
        # The bot refuses, and the owner does it by hand. After that there is nothing left to complain about.
        await self.undo(entry)
        self.finish({"channels"})
        self.assertEqual(await now(), (True, True))
        await self.discord({"channels": {"welcome": old}}, who=self.me)
        self.finish()
        self.assertEqual((await self.undo(entry))["zeilen"], [])
        self.assertEqual((await now(), (await self.last())["rueckgaengig"]["hinweis"]), ((False, False), ""))

    async def test_switched_over_and_back_again(self):
        """The channel from before is gone by now. Nothing has to change there, so it must not be in the way of the others."""
        old, since = self.discord_settings()["channels"], self.operator.clock()
        await self.discord({"channels": {"logs": None, "birthdays": None}, "creator_name": "Quatsch"})
        await self.discord({"channels": {"logs": old["logs"]}})
        self.finish()
        lines = (await self.act("rueckgaengig", self.id, seit=since))["zeilen"]
        self.assertEqual([json.loads(row["payload"])["patch"] for row in self.operator.rows("SELECT payload FROM dashboard_actions WHERE status='pending' ORDER BY rowid")],
                         [{"creator_name": "Mittelkap"}, {"channels": {"birthdays": old["birthdays"]}}])
        self.finish()
        self.assertEqual((len(lines), self.discord_settings()["channels"]), (2, old))
        await self.undo(*lines)
        self.finish()
        self.assertEqual((self.discord_settings()["channels"], self.discord_settings()["creator_name"]), ({**old, "birthdays": None}, "Quatsch"))
        # The second one is still on its way: nobody knows how it ends, so the order is sent. Its line has nothing in it that could be taken back.
        since = self.operator.clock()
        await self.discord({"channels": {"videos": None}, "text_xp": 77})
        self.finish()
        await self.discord({"channels": {"videos": old["videos"]}})
        lines = (await self.act("rueckgaengig", self.id, seit=since))["zeilen"]
        self.assertEqual((self.finish(), len(lines)), ([{"channels"}, {"channels"}, {"text_xp"}], 1))
        await self.undo(*lines)
        self.finish()
        self.assertEqual((self.discord_settings()["channels"]["videos"], self.discord_settings()["text_xp"]), (old["videos"], 77))
        # All of it was like before already.
        since = self.operator.clock()
        for value in (88, 77):
            await self.discord({"text_xp": value})
            self.finish()
        answer = await self.act("rueckgaengig", self.id, seit=since)
        self.assertEqual((answer["anzahl"], answer["zeilen"], self.finish()), (2, [], []))
        await self.act("rueckgaengig", self.id, seit=since, expect=400)

    async def test_neither_the_change_nor_the_way_back_reached_the_bot(self):
        await self.discord({"text_xp": 33})
        entry = await self.last()
        await self.undo(entry["id"])
        self.bus.db.execute("UPDATE dashboard_actions SET created=created-8*86400")
        self.bus.db.commit()
        self.assertIsNone(self.bot_side().claim("jarvis"))
        self.assertEqual((await self.last())["rueckgaengig"], {"moeglich": False, "grund": "Der Bot hat das nie übernommen.", "zeit": None, "hinweis": ""})

    async def test_taken_back_before_there_could_be_several_lines(self):
        await self.call("PATCH", "/api/social/settings", {"kanalname": "Neu"}, who=self.friend)
        entry = await self.last()
        line, = (await self.undo(entry["id"]))["zeilen"]
        self.operator.write("UPDATE operator_verlauf SET zurueck_durch=? WHERE id=?", line, entry["id"])
        self.operator.write("DELETE FROM operator_zurueck")
        for _ in range(2):
            self.restarted()
        self.assertEqual(self.operator.rows("SELECT eintrag,durch FROM operator_zurueck"), [{"eintrag": entry["id"], "durch": line}])
        await self.undo(line)
        self.restarted()
        self.assertEqual((self.store.settings()["kanalname"], (await self.last())["rueckgaengig"]["moeglich"]), ("Neu", True))
        await self.undo(entry["id"])
        self.later = 91 * 86400
        self.operator.tidy()
        self.assertEqual(self.operator.rows("SELECT * FROM operator_zurueck"), [])

    async def test_orders_and_accounts_are_told_but_not_taken_back(self):
        self.worker_on()
        manager = self.account("chef", *PERMISSIONS)
        boss = self.bus.auth.by_username("chef")["id"]
        await self.order("pause", {"platform": "twitch", "name": "Max", "seconds": 300, "reason": "Spam"}, who=manager)
        await self.order("say", {"persona": "ultron", "text": "Bitte nett bleiben", "platforms": []}, who=manager)
        await self.discord({}, who=manager, kind="moderation", payload={"command": "timeout", "target": str(int(offline_state.EXAMPLE_ID) + 41), "duration": "10m", "reason": "Test", "confirm": True})
        await self.discord({}, who=manager, kind="sync", payload={})
        await self.post("/api/users", {"username": "neu", "display_name": "Neue Person", "password": PASSWORD, "permissions": ["view.overview"]}, who=manager, expect=201)
        new = self.bus.auth.by_username("neu")["id"]
        await self.call("PATCH", f"/api/users/{new}", {"permissions": ["view.members"], "password": "Ganz-geheim-2027"}, who=self.me)
        entries = await self.history(person=boss)
        self.assertEqual([item["text"] for item in entries], ["hat den Zugang für Neue Person angelegt", "hat bei Jarvis die Befehle in Discord aktualisiert", "hat Max auf Discord 10 Minuten Pause gegeben",
                                                              "hat Ultron im Live-Chat schreiben lassen", "hat Max auf Twitch 5 Minuten Pause gegeben"])
        self.assertFalse(any(item["rueckgaengig"]["moeglich"] for item in entries))
        await self.undo(entries[0]["id"], expect=409)
        about = (await self.history(person=new))[0]
        self.assertEqual(about["text"], "hat den Zugang von Neue Person geändert: Rechte und Passwort")
        self.assertNotIn("Ganz-geheim-2027", self.dump()[0])

    async def test_same_order_twice_is_one_line_and_nothing_new_is_no_line(self):
        body = {"bot": "jarvis", "guild": GUILD, "kind": "sync", "payload": {}, "request_key": "immer-derselbe-schluessel"}
        for _ in range(2):
            await self.post("/api/actions", body, who=self.friend, expect=202)
        self.assertEqual(len(await self.history(person=self.id)), 1)
        await self.call("PATCH", "/api/social/settings", {"kanalname": ""}, who=self.friend)
        await self.call("PATCH", "/api/social/settings", {"kanalname": 5}, who=self.friend, expect=400)
        self.assertEqual(len(await self.history(person=self.id)), 1)

    async def test_fault_in_the_history_never_spoils_a_change(self):
        with patch.object(operator_api, "social_note", side_effect=RuntimeError("Fehler")):
            await self.call("PATCH", "/api/social/settings", {"kanalname": "Trotzdem"}, who=self.friend)
        self.assertEqual(self.store.settings()["kanalname"], "Trotzdem")

    async def test_pages_and_filters_of_the_history(self):
        for number in range(7):
            await self.call("PATCH", "/api/social/settings", {"kanalname": f"Name {number}"}, who=self.friend)
        await self.act("einfrieren")
        first = await self.get(f"/api/operator/verlauf?person={self.id}&anzahl=5")
        self.assertTrue(first["mehr"])
        self.assertEqual(first["eintraege"][0]["text"], "hat Freund eingefroren")
        second = await self.get(f"/api/operator/verlauf?person={self.id}&anzahl=5&vor={first['eintraege'][-1]['id']}")
        self.assertEqual((len(second["eintraege"]), second["mehr"]), (3, False))
        self.assertEqual(len(await self.history(art="operator")), 1)
        self.assertEqual((await self.person())["letzte_aenderung"]["felder"][0]["nachher"], "Name 6")


class ChatTests(OperatorCase):
    """What was changed by writing in the live chat: a group of its own besides the people with an account."""

    async def asyncSetUp(self):
        await super().asyncSetUp()
        self.chat = Oversight(Path(self.temp.name) / "control.sqlite", clock=self.operator.clock)
        self.open.append(self.chat)
        self.regeln = self.store.save_command(CARD)["id"]
        self.store.saw("twitch", "77", "Max")

    def message(self, name, platform="twitch"):
        return ChatMessage(platform, "m1", name.lower(), name, "")

    def types(self, name, change, identity=None, **more):
        """Somebody changes a command in the chat, the way the chat bot does it."""
        identity = identity or self.regeln
        before = self.store.command_row(identity)
        change()
        self.chat.command_changed(self.message(name, **more), identity, before, self.store.command_row(identity), "!")

    def reply(self, text, name="Lena", **more):
        self.types(name, lambda: self.store.save_command({**self.store.command_row(self.regeln)[0], "reply": text}, self.regeln), **more)

    def regular(self, name, on):
        self.store.set_regular("twitch", "77", on)
        self.chat.regular_changed(self.message(name), {"platform": "twitch", "user_id": "77", "name": "Max"}, not on, on)

    def group(self, expect=200, **more):
        return self.act("rueckgaengig", "chat", expect=expect, **more)

    async def test_everything_since_a_moment(self):
        self.assertEqual((await self.get("/api/operator"))["chat"], {"id": "chat", "name": "Im Chat", "letzte_aenderung": None})
        self.assertIn("Im Chat hat niemand", (await self.group(seit=0, expect=400))["error"])
        self.reply("Von früher", "Tom")
        self.later = 100
        since, before = self.operator.clock() - 10, operator_api.picture(self.store)
        self.reply("Eins")
        self.reply("Zwei", "Tom", platform="youtube")
        self.regular("Chef", True)
        self.chat.giveaway_changed(self.message("Lena"), "gewinnspiel_abbruch", {"winner_list": [], "prize": "Skin"})  # Cannot be taken back, so it is not counted.
        self.types("Lena", lambda: self.store.delete("commands", self.regeln))
        await self.call("PATCH", "/api/social/settings", {"kanalname": "Von der Website"}, who=self.friend)
        newest = (await self.get("/api/operator"))["chat"]["letzte_aenderung"]
        self.assertEqual((newest["text"], newest["person"]), ("hat den Befehl !regeln gelöscht", {"id": "chat:twitch:lena", "name": "Lena (im Chat auf Twitch)"}))
        self.assertEqual(len(await self.history(person="chat")), 6)
        after = operator_api.picture(self.store)
        preview = await self.group(seit=since, vorschau=True)
        self.assertEqual((preview["anzahl"], preview["konflikte"], [item["person"]["name"] for item in preview["eintraege"]]),
                         (4, [], ["Lena (im Chat auf Twitch)", "Chef (im Chat auf Twitch)", "Tom (im Chat auf YouTube)", "Lena (im Chat auf Twitch)"]))
        self.assertEqual(operator_api.picture(self.store), after)
        answer = await self.group(seit=since)
        self.assertEqual((answer["anzahl"], answer["text"], len(answer["zeilen"])), (4, "4 Änderungen zurückgenommen.", 1))
        before["settings"]["kanalname"] = "Von der Website"  # The others are not touched, and the older one of the chat isn't, either.
        self.assertEqual(operator_api.picture(self.store), before)
        mine = (await self.history(person="chat"))[0]
        self.assertEqual((mine["person"]["id"], mine["betrifft"], mine["text"]), ("owner", {"id": "chat", "name": "Im Chat"}, "hat 4 Änderungen aus dem Chat zurückgenommen"))
        await self.group(seit=since, expect=400)
        await self.act("rueckgaengig", ids=answer["zeilen"])  # And all of it back again.
        self.assertEqual(operator_api.picture(self.store), after)
        self.assertEqual((await self.group(seit=since, vorschau=True))["anzahl"], 4)
        self.assertEqual((await self.act("rueckgaengig", self.id, seit=since))["anzahl"], 1)  # A person is only this person.
        self.assertEqual(self.store.settings()["kanalname"], "")

    async def test_the_last_ones(self):
        for number, name in enumerate(("Lena", "Tom", "Lena")):
            self.reply(f"Text {number}", name)
        await self.call("PATCH", "/api/social/settings", {"kanalname": "Von der Website"}, who=self.friend)
        await self.group()
        self.assertEqual(self.store.command_row(self.regeln)[0]["reply"], "Text 1")
        line = (await self.history(person="chat"))[0]
        self.assertEqual((line["betrifft"], line["text"]), ({"id": "chat:twitch:lena", "name": "Lena (im Chat auf Twitch)"}, "hat eine Änderung von Lena (im Chat auf Twitch) zurückgenommen: hat die Antwort von !regeln geändert"))
        self.assertEqual((await self.group(anzahl=2))["anzahl"], 2)
        self.assertEqual((self.store.command_row(self.regeln)[0]["reply"], self.store.settings()["kanalname"]), (CARD["reply"], "Von der Website"))
        await self.group(anzahl=1, expect=400)

    async def test_conflicts_and_what_is_left_out(self):
        other = self.store.save_command({"name": "witzig", "reply": "Haha."})["id"]
        self.reply("Aus dem Chat")
        self.types("Tom", lambda: self.store.delete("commands", other), other)
        self.regular("Chef", True)
        await self.call("PATCH", f"/api/social/commands/{self.regeln}", {"reply": "Vom Besitzer"})
        self.store.save_command({"name": "witzig", "reply": "Den Namen gibt es schon wieder."})
        preview = await self.group(seit=0, vorschau=True)
        self.assertEqual((preview["anzahl"], [item["text"] for item in preview["konflikte"]], [item["text"] for item in preview["uebrig"]]),
                         (2, ["Lena (im Chat auf Twitch) hat die Antwort von !regeln geändert"], ["Tom (im Chat auf Twitch) hat den Befehl !witzig gelöscht"]))
        self.assertEqual(([item["trotzdem"] for item in preview["konflikte"]], [item["trotzdem"] for item in preview["uebrig"]]), ([True], [False]))
        before = operator_api.picture(self.store)
        self.assertEqual(len((await self.group(seit=0, expect=409))["konflikte"]), 1)
        self.assertEqual(operator_api.picture(self.store), before)
        answer = await self.group(seit=0, trotzdem=True)
        self.assertEqual((answer["anzahl"], len(answer["uebrig"])), (2, 1))
        self.assertEqual((self.store.command_row(self.regeln)[0]["reply"], self.store.regulars()), (CARD["reply"], []))

    async def test_the_chat_is_no_account(self):
        self.reply("Aus dem Chat")
        for kind in sorted(operator_api.POWERS - WITHOUT_PERSON):
            with self.subTest(kind=kind):
                await self.act(kind, "chat", expect=404, sekunden=60, text="Hallo", seite="home", ziel="#x", rechte=["view.overview"])
        for person in ("chat:", "chat:twitch:lena", "Chat", "chat*"):
            await self.act("rueckgaengig", person, seit=0, expect=404)
        for more in ({"seit": "gestern"}, {"seit": -1}, {"anzahl": 0}, {"anzahl": 201}):
            await self.group(expect=400, **more)
        await self.post("/api/operator/aktion", {"art": "rueckgaengig", "person": "chat", "seit": 0}, who=self.friend, expect=403)
        self.assertEqual(self.store.command_row(self.regeln)[0]["reply"], "Aus dem Chat")


class FullDisk:
    """A database that has no room for a copy of itself."""

    def __init__(self, db):
        self.real = db

    def __getattr__(self, name):
        return getattr(self.real, name)

    def __enter__(self):
        return self.real.__enter__()

    def __exit__(self, *values):
        return self.real.__exit__(*values)

    def execute(self, query, *values):
        if query == "VACUUM":
            raise sqlite3.OperationalError("database or disk is full")
        return self.real.execute(query, *values)


class SignInTests(OperatorCase):
    """Somebody may type the password into the field for the name."""
    TYPED = "Mein-Passwort-4711"

    async def tries(self, *names):
        send = lambda name: self.client.post("/api/login", data=json.dumps({"username": name, "password": "falsch-geraten"}), headers={**self.me, "Cookie": "", "Content-Type": "application/json"})
        with patch.object(server, "password_matches", return_value=False):  # Only the counting matters here.
            return [(await send(name)).status for name in names]

    def files(self):
        self.bus.db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        return b"".join(item.read_bytes() for item in Path(self.temp.name).iterdir() if "control.sqlite" in item.name)

    async def test_nothing_that_was_typed_is_stored(self):
        self.assertEqual(await self.tries(self.TYPED, f" {self.TYPED.upper()} ", "freund"), [401] * 3)
        rows = [row["address"] for row in self.operator.rows("SELECT address FROM dashboard_attempts ORDER BY created")]
        self.assertEqual((rows[0], len(set(rows))), (rows[1], 2))  # Capital letters and spaces make no difference, just as before.
        for row in rows:
            self.assertRegex(row, r"^[0-9a-f]{32}\|[0-9a-f]{32}$")
        content = self.files().lower()
        for value in (self.TYPED.lower().encode(), b"127.0.0.1", self.operator.key):
            self.assertNotIn(value, content)
        self.assertNotEqual(self.restarted()["operator"].disguised("freund"), self.operator.disguised("freund"))  # So nobody can try out words against a copy.

    async def test_counting_stays_the_same(self):
        self.assertEqual(await self.tries(*["freund"] * 4, "FREUND", "freund", " Freund", "basti"), [401] * 5 + [429] * 2 + [401])
        # All together from one address, whatever the names are.
        self.assertEqual(await self.tries(*(f"name{number}" for number in range(server.ATTEMPTS_TOGETHER))), [401] * (server.ATTEMPTS_TOGETHER - 6) + [429] * 6)
        self.operator.write("UPDATE dashboard_attempts SET created=created-?", server.ATTEMPT_SECONDS + 1)
        self.assertEqual(await self.tries("freund"), [401])
        self.assertEqual(len(self.operator.rows("SELECT * FROM dashboard_attempts")), 1)
        # Only the first 40 signs count, and a name is no pattern.
        long = "x" * 40
        self.assertEqual(await self.tries(*(long + str(number) for number in range(6))), [401] * 5 + [429])

    async def test_readable_ones_from_before_are_gone_after_the_first_start(self):
        for address in (f"127.0.0.1|{self.TYPED}", "local|basti", "::1|konto|" + self.TYPED, "konto|" + self.id):
            self.operator.write("INSERT INTO dashboard_attempts VALUES (?,?)", address, time.time())
        self.assertIn(self.TYPED.encode(), self.files())
        self.restarted()
        self.assertEqual([row["address"] for row in self.operator.rows("SELECT address FROM dashboard_attempts")], ["konto|" + self.id])
        self.assertNotIn(self.TYPED.encode(), self.files())

    async def test_letters_of_tries_that_had_run_out_are_gone_as_well(self):
        """They were not in the table any more, but still in the file, and with it in every new backup."""
        self.operator.set_switch("namen_entfernt", None)  # As if it had never been started with this version.
        self.bus.db.execute("PRAGMA secure_delete=OFF")  # Some systems wipe deleted texts by themselves, then there would be nothing to find.
        for number in range(12):
            self.operator.write("INSERT INTO dashboard_attempts VALUES (?,?)", f"127.0.0.1|{self.TYPED}-{number}", 0)
        self.operator.write("DELETE FROM dashboard_attempts WHERE created<?", time.time() - server.ATTEMPT_SECONDS)
        self.assertEqual(self.operator.rows("SELECT * FROM dashboard_attempts"), [])
        self.assertIn(self.TYPED.encode(), self.files())
        before = self.dump()
        reader = sqlite3.connect(Path(self.temp.name) / "control.sqlite")
        self.open.append(reader)
        reader.execute("BEGIN")
        reader.execute("SELECT * FROM dashboard_users").fetchall()
        self.bus.db.execute("PRAGMA busy_timeout=20")
        self.operator.forget_typed_names()
        self.assertIsNone(self.operator.switch("namen_entfernt"))  # Somebody still reads the old file: next time once more.
        reader.rollback()
        with patch.object(operator_api.Operator, "db", property(lambda _: FullDisk(self.bus.db))):
            self.operator.forget_typed_names()
        self.assertIsNone(self.operator.switch("namen_entfernt"))
        self.assertEqual(self.dump(), before)
        self.restarted()
        self.assertTrue(self.operator.switch("namen_entfernt"))
        self.assertNotIn(self.TYPED.encode(), self.files())
        self.operator.set_switch("namen_entfernt", None)
        self.assertEqual(self.dump(), before)


class AskFirstTests(OperatorCase):
    async def asyncSetUp(self):
        await super().asyncSetUp()
        await self.act("zustimmung_an")

    async def requests(self):
        return (await self.get("/api/operator"))["anfragen"]

    def decide(self, identity, yes=True, expect=200, **more):
        return self.post(f"/api/operator/anfragen/{identity}", {"ja": yes, **more}, expect=expect)

    async def test_waits_and_is_carried_out_exactly_once(self):
        before = self.dump()[1]
        answer = await self.post("/api/social/commands", CARD, who=self.friend, expect=202)
        self.assertEqual((answer["wartet"], answer["text"]), (True, "möchte den Befehl !regeln anlegen"))
        self.assertEqual(self.dump()[1], before)
        again = await self.post("/api/social/commands", CARD, who=self.friend, expect=202)
        self.assertEqual(again["anfrage"], answer["anfrage"])
        request, = await self.requests()
        self.assertEqual((request["person"]["name"], request["status"]), ("Freund", "offen"))
        self.assertEqual((await self.look())["anfragen"][0]["status"], "offen")
        results = await asyncio.gather(*(self.client.post(f"/api/operator/anfragen/{answer['anfrage']}", data='{"ja": true}', headers={**self.me, "Content-Type": "application/json"}) for _ in range(5)))
        self.assertEqual(sorted(result.status for result in results), [200, 409, 409, 409, 409])
        self.assertEqual([item["name"] for item in self.store.commands()].count("regeln"), 1)
        self.assertEqual((await self.look())["anfragen"][0]["status"], "ja")
        entry = await self.last()
        self.assertEqual((entry["text"], entry["zugestimmt"], entry["person"]["id"]), ("hat den Befehl !regeln angelegt", True, self.id))
        await self.decide(answer["anfrage"], expect=409)
        await self.act("zustimmung_aus")
        await self.post("/api/social/links", {"name": "x", "url": "x.example"}, who=self.friend, expect=201)

    async def wishes(self, *names, who=None):
        return [(await self.post("/api/social/links", {"name": name, "url": "x.example"}, who=who or self.friend, expect=202))["anfrage"] for name in names]

    def answers(self):
        return {row["id"]: row["status"] for row in self.operator.rows("SELECT id,status FROM operator_anfragen")}

    async def test_no_to_everything_at_once(self):
        guest = self.account("gast", *EVERYTHING)
        await self.act("zustimmung_an", self.bus.auth.by_username("gast")["id"])
        done, = await self.wishes("fertig")
        await self.decide(done)
        mine, other = await self.wishes("a", "b", "c"), await self.wishes("d", who=guest)
        answer = await self.act("alle_ablehnen")
        self.assertEqual((answer["anzahl"], answer["abgelehnt"], answer["laeuft"], answer["text"]), (3, mine, 0, "3 Änderungen von Freund abgelehnt. Es bleibt, wie es war."))
        self.assertEqual(self.answers(), {done: "ja", **dict.fromkeys(mine, "nein"), other[0]: "offen"})
        self.assertEqual({item["id"]: item["status"] for item in (await self.look())["anfragen"]}, {done: "ja", **dict.fromkeys(mine, "nein")})  # The person learns it like a single no.
        again = await self.act("alle_ablehnen")
        self.assertEqual((again["anzahl"], again["abgelehnt"], again["text"]), (0, [], "Von Freund wartet keine Änderung auf dich."))
        await self.decide(mine[0], expect=409)
        self.assertEqual([item["name"] for item in self.store.links()], ["fertig"])
        await self.wishes("a")  # Asking once more is a new question.
        self.assertIn("Eine Änderung von Freund", (await self.act("alle_ablehnen"))["text"])

    async def test_no_to_everything_while_others_are_answered(self):
        mine = await self.wishes(*"abcdefgh")
        second = self.sign_in("owner")
        send = lambda path, body, who: self.client.post(path, data=json.dumps(body), headers={**who, "Content-Type": "application/json"})
        everything = {"art": "alle_ablehnen", "person": self.id}
        results = await asyncio.gather(*(send(f"/api/operator/anfragen/{identity}", {"ja": True}, second) for identity in mine[:3]), *(send("/api/operator/aktion", everything, who) for who in (self.me, second, self.me)),
                                       *(send(f"/api/operator/anfragen/{identity}", {"ja": True}, second) for identity in mine[3:]))
        said = [await result.json() for result in results]
        yes = [identity for identity, result in zip(mine, [*results[:3], *results[6:]]) if result.status == 200]
        no = [identity for answer in said[3:6] for identity in answer["abgelehnt"]]
        self.assertEqual(sorted(yes + no), sorted(mine))  # Everyone got one answer, nobody two.
        self.assertEqual(self.answers(), {**dict.fromkeys(yes, "ja"), **dict.fromkeys(no, "nein")})
        self.assertEqual(sorted(item["name"] for item in self.store.links()), sorted("abcdefgh"[mine.index(identity)] for identity in yes))
        # A yes that is just being carried out stays a yes, and the owner is told so.
        first, other = await self.wishes("x", "y")
        real, noes = self.operator.trial, []

        async def slow(order, person):
            noes.append(await self.act("alle_ablehnen"))
            self.assertEqual(self.answers()[first], "laeuft")
            return await real(order, person)
        with patch.object(self.operator, "trial", slow):
            await self.decide(first)
        self.assertEqual((noes[0]["abgelehnt"], noes[0]["laeuft"]), ([other], 1))
        self.assertTrue(noes[0]["text"].endswith("Eine wird gerade schon beantwortet."))
        self.assertEqual([self.answers()[identity] for identity in (first, other)], ["ja", "nein"])

    async def test_every_kind_of_change_waits(self):
        self.worker_on()
        discord = next(item for item in self.store.commands() if item["name"] == "discord")
        self.store.saw("twitch", "77", "Max")
        before, queue = self.dump()[1], self.operator.rows("SELECT * FROM dashboard_actions")
        for method, path, body, text in (
                ("PATCH", f"/api/social/commands/{discord['id']}", {"reply": "Neu"}, "möchte die Antwort von !discord ändern"), ("DELETE", f"/api/social/commands/{discord['id']}", None, "möchte den Befehl !discord löschen"),
                ("PATCH", "/api/social/settings", {"aktiv": False}, "möchte Jarvis und Ultron im Live-Chat ausschalten"), ("POST", "/api/social/regulars", {"platform": "twitch", "user_id": "77", "on": True}, "möchte Max zum Stammgast machen"),
                ("POST", "/api/social/actions", {"kind": "ban", "confirm": True, "payload": {"platform": "twitch", "name": "Max"}}, "möchte Max auf Twitch aus dem Chat werfen"),
                ("POST", "/api/social/disconnect", {"slot": "twitch:kanal"}, "möchte das Konto „Dein Twitch-Kanal“ trennen"),
                ("POST", "/api/actions", {"bot": "ultron", "guild": GUILD, "kind": "settings", "payload": {"patch": {"creator_name": "Neu"}}, "request_key": "ein-schluessel-0001"}, "möchte bei Ultron „Name des Creators“ ändern"),
                ("POST", "/api/actions", {"bot": "ultron", "guild": GUILD, "kind": "moderation", "payload": {"command": "ban", "target": "5", "reason": "Test", "confirm": True}, "request_key": "ein-schluessel-0002"}, "möchte eine Person auf Discord sperren")):
            with self.subTest(text=text):
                self.assertEqual((await self.call(method, path, body, who=self.friend, expect=202))["text"], text)
        self.assertEqual((self.dump()[1], self.operator.rows("SELECT * FROM dashboard_actions")), (before, queue))
        self.assertTrue(self.vault.token("twitch:kanal") if hasattr(self.vault, "token") else True)
        for request in await self.requests():
            if "Person" in request["text"] or "Creators" in request["text"] or "werfen" in request["text"]:
                await self.decide(request["id"])
        bots = self.bot_side()
        for kind in ("settings", "moderation"):
            order = bots.claim("ultron")
            self.assertEqual((order["kind"], bots.authorize_queued(order)["id"]), (kind, self.id))
        self.assertEqual(self.store.claim_job()["kind"], "ban")
        # What only this person sees or needs is not held up.
        await self.call("PATCH", "/api/preferences", {"theme": "dark"}, who=self.friend)
        await self.post("/api/social/probe", {"text": "Hallo"}, who=self.friend)

    async def test_wrong_input_and_missing_rights_are_answered_at_once(self):
        await self.post("/api/social/commands", {"name": "zwei woerter", "reply": "x"}, who=self.friend, expect=400)
        await self.post("/api/social/commands", {"name": "discord", "reply": "Gibt es schon"}, who=self.friend, expect=400)
        await self.discord({"poll_seconds": 1}, expect=400)
        reader = self.account("leser", "social.view.befehle")
        await self.act("zustimmung_an", self.bus.auth.by_username("leser")["id"])
        await self.post("/api/social/commands", CARD, who=reader, expect=403)
        await self.order("say", {"persona": "jarvis", "text": "Hi", "platforms": []}, who=self.friend, expect=409)  # The chat bot is off.
        await self.call("PATCH", "/api/social/settings", {"kanalname": ""}, who=self.friend)  # Nothing would change, so nobody has to be asked.
        self.assertEqual(await self.requests(), [])

    async def test_secrets_are_never_stored(self):
        self.worker_on()
        manager = self.account("chef", *PERMISSIONS)
        await self.act("zustimmung_an", self.bus.auth.by_username("chef")["id"])
        target = self.bus.auth.by_username("freund")["id"]
        for method, path, body in (("PUT", "/api/social/apps/youtube", {"client_id": GOOGLE_ID, "client_secret": "GOCSPX-ganz-geheim-123"}), ("PUT", "/api/social/apps/twitch", {"client_id": "neue-client-id-9"}),
                                   ("POST", "/api/social/connect", {"slot": "twitch:kanal"}), ("POST", "/api/users", {"username": "neu", "password": "Sehr-geheim-2027", "permissions": []}),
                                   ("PATCH", f"/api/users/{target}", {"password": "Sehr-geheim-2027"}), ("POST", "/api/social/commands", {**CARD, "mehr": {"Passwort": "Sehr-geheim-2027"}})):
            with self.subTest(path=path):
                self.assertTrue((await self.call(method, path, body, who=manager, expect=423))["geheim"])
        await self.call("PATCH", f"/api/users/{target}", {"display_name": "Neuer Name"}, who=manager, expect=202)
        for value in ("ganz-geheim", "neue-client-id-9", "Sehr-geheim-2027", PLANTED_SECRET):
            self.assertNotIn(value, self.dump()[0])
        self.assertEqual(self.vault.public_app("twitch")["client_id"], "planted-client-id")

    async def test_no_longer_fits(self):
        discord = next(item for item in self.store.commands() if item["name"] == "discord")
        path = f"/api/social/commands/{discord['id']}"
        ask = lambda body, method="PATCH": self.call(method, path, body, who=self.friend, expect=202)
        # Somebody changed it in the meantime: asked once more, then done on purpose.
        first = (await ask({"reply": "Vom Freund"}))["anfrage"]
        await self.call("PATCH", path, {"reply": "Vom Besitzer"})
        self.assertTrue((await self.decide(first, expect=409))["konflikt"])
        self.assertEqual(next(item for item in self.store.commands() if item["id"] == discord["id"])["reply"], "Vom Besitzer")
        self.assertEqual((await self.requests())[0]["status"], "offen")
        await self.decide(first, trotzdem=True)
        self.assertEqual(next(item for item in self.store.commands() if item["id"] == discord["id"])["reply"], "Vom Freund")
        # No.
        await self.decide((await ask({"reply": "Lieber nicht"}))["anfrage"], yes=False)
        self.assertEqual(next(item for item in self.store.commands() if item["id"] == discord["id"])["reply"], "Vom Freund")
        # The right is gone.
        second = (await ask({"reply": "Ohne Recht"}))["anfrage"]
        self.bus.auth.update_user(self.bus.auth.get("owner"), self.id, {"permissions": ["social.view.befehle"]})
        self.assertIn("passt nicht mehr", (await self.decide(second, expect=409))["error"])
        self.bus.auth.update_user(self.bus.auth.get("owner"), self.id, {"permissions": EVERYTHING})
        self.friend = self.sign_in(self.id)
        # The entry is gone.
        third = (await ask({"reply": "Weg"}))["anfrage"]
        self.store.delete("commands", discord["id"])
        self.assertIn("nicht mehr", (await self.decide(third, expect=409))["error"])
        await self.decide(third, expect=409)
        statuses = {item["id"]: item["status"] for item in (await self.look())["anfragen"]}
        self.assertEqual((statuses[second], statuses[third]), ("geht_nicht", "geht_nicht"))
        # The account is gone.
        fourth = (await self.post("/api/social/commands", CARD, who=self.friend, expect=202))["anfrage"]
        await self.act("sperren")
        await self.decide(fourth, expect=409)
        self.assertNotIn("regeln", [item["name"] for item in self.store.commands()])
        self.assertEqual(self.operator.rows("SELECT * FROM dashboard_sessions WHERE user_id=?", self.id), [])  # The help sign-in is gone as well.

    async def test_interrupted_answer_never_happens_twice(self):
        identity = (await self.post("/api/social/commands", CARD, who=self.friend, expect=202))["anfrage"]
        self.operator.write("UPDATE operator_anfragen SET status='laeuft' WHERE id=?", identity)
        again = self.restarted()
        self.assertEqual(again["operator"].rows("SELECT status FROM operator_anfragen"), [{"status": "unklar"}])
        await self.decide(identity, expect=409)

    async def test_busy_storage_keeps_the_question_open(self):
        identity = (await self.post("/api/social/commands", CARD, who=self.friend, expect=202))["anfrage"]
        with patch.object(self.operator, "trial", return_value=(503, {"error": "Der Speicher ist gerade beschäftigt."}, None)):
            await self.decide(identity, expect=503)
        self.assertEqual((await self.requests())[0]["status"], "offen")
        await self.decide(identity)

    async def test_flood_and_unknown_pages(self):
        with patch.object(operator_api, "OPEN_REQUESTS", 3):
            for number in range(3):
                await self.post("/api/social/links", {"name": f"l{number}", "url": "x.example"}, who=self.friend, expect=202)
            await self.post("/api/social/links", {"name": "zuviel", "url": "x.example"}, who=self.friend, expect=429)
        self.operator.write("UPDATE operator_anfragen SET pfad='/api/gibt/es/nicht' WHERE inhalt LIKE '%l0%'")
        await self.decide((await self.requests())[0]["id"], expect=409)
        self.assertEqual(self.store.links(), [])

    async def test_together_with_the_emergency_stop(self):
        self.worker_on()
        identity = (await self.order("say", {"persona": "jarvis", "text": "Hallo", "platforms": []}, who=self.friend))["anfrage"]
        await self.act("notaus")
        await self.decide(identity, expect=409)
        self.assertIsNone(self.store.claim_job())
        await self.act("notaus_ende")
        self.worker_on()
        await self.decide(identity)
        self.assertEqual(self.store.claim_job()["payload"]["text"], "Hallo")

    async def test_owner_acts_while_a_request_is_being_checked(self):
        """The check itself can take a moment. Whatever the owner does in between still counts."""
        await self.act("zustimmung_aus")
        discord = next(item for item in self.store.commands() if item["name"] == "discord")
        await self.act("schloss", was="schutz", ziel="gross")
        real, waiting = self.operator.trial, []

        async def slow(order, person):
            result = await real(order, person)
            if waiting:
                await waiting.pop()()
            return result
        with patch.object(self.operator, "trial", slow):
            for action, expect in ((lambda: self.act("timeout", sekunden=60), 423), (lambda: self.act("timeout_ende"), 200), (lambda: self.act("zustimmung_an"), 202), (lambda: self.act("zustimmung_aus"), 200),
                                   (lambda: self.act("schloss", was="befehl", ziel=discord["id"]), 423)):
                waiting.append(action)
                text = f"Dazwischen {expect} {time.monotonic_ns()}"
                if expect == 200:  # First the owner lets go again, then the change comes.
                    await waiting.pop()()
                await self.call("PATCH", f"/api/social/commands/{discord['id']}", {"reply": text}, who=self.friend, expect=expect)
                now = next(item for item in self.store.commands() if item["id"] == discord["id"])["reply"]
                self.assertEqual(now == text, expect == 200)


class SavePointTests(OperatorCase):
    async def test_everything_comes_back_with_the_same_ids_and_counters(self):
        link = self.store.save_link({"name": "shop", "url": "shop.example"})
        timer = self.store.save_timer({"name": "Hinweis", "text": "Hallo"})
        discord = next(item for item in self.store.commands() if item["name"] == "discord")
        self.store.used(discord["id"])
        before = operator_api.picture(self.store)
        point = (await self.act("speichern", name="Vor dem Event"))["id"]
        self.assertEqual((await self.act("laden", id=point, vorschau=True))["anzahl"], 0)
        await self.call("PATCH", "/api/social/settings", {"kanalname": "Neu", "schutz": {"links": {"aktiv": False}}}, who=self.friend)
        self.store.delete("links", link["id"])
        self.store.save_timer({"name": "Neu", "text": "Neu"})
        self.store.save_command({"name": "laufzeit2", "reply": "x"})
        titles = {item["name"]: item for item in self.store.commands()}
        self.store.save_command({**titles["titel"], "name": "zwischen"}, titles["titel"]["id"])  # Two that swap their names.
        self.store.save_command({**titles["spiel"], "name": "titel"}, titles["spiel"]["id"])
        self.store.save_command({**titles["titel"], "name": "spiel", "aliases": []}, titles["titel"]["id"])
        self.store.used(discord["id"])
        changed, revision = operator_api.picture(self.store), self.store.revision()
        preview = await self.act("laden", id=point, vorschau=True)
        self.assertEqual((preview["anzahl"], operator_api.picture(self.store), self.store.revision()), (7, changed, revision))
        self.assertIn("den Link „shop“ anlegen", [item["text"] for item in preview["eintraege"]])
        answer = await self.act("laden", id=point)
        now = operator_api.picture(self.store)
        self.assertEqual({part: {key: value[0] for key, value in now[part].items()} for part in ("commands", "links", "timers")}, {part: {key: value[0] for key, value in before[part].items()} for part in ("commands", "links", "timers")})
        self.assertEqual(now["settings"], before["settings"])
        self.assertEqual(now["commands"][discord["id"]][1]["uses"], 2)  # People went on using it.
        self.assertEqual(now["timers"][timer["id"]][1]["created"], before["timers"][timer["id"]][1]["created"])
        self.assertGreater(self.store.revision(), revision)
        # The state from before was kept, and loading can be taken back like everything else.
        points = (await self.get("/api/operator"))["speicherpunkte"]
        self.assertEqual((points[0]["id"], points[0]["art"], points[0]["name"]), (answer["vorher"], "vorher", "Vor dem Laden von „Vor dem Event“"))
        entry = (await self.history(art="stand"))[0]
        self.assertEqual(entry["text"], "hat den Speicherpunkt „Vor dem Event“ geladen")
        await self.act("rueckgaengig", ids=[entry["id"]])
        self.assertEqual({key: value[0] for key, value in operator_api.picture(self.store)["commands"].items()}, {key: value[0] for key, value in changed["commands"].items()})
        await self.act("laden", id=points[0]["id"], vorschau=True)

    async def test_fault_in_the_middle_changes_nothing(self):
        point = (await self.act("speichern"))["id"]
        self.store.save_command(CARD)
        before = operator_api.picture(self.store)
        saved = json.loads(self.operator.rows("SELECT inhalt FROM operator_speicher WHERE id=?", point)[0]["inhalt"])
        first = next(iter(saved["commands"]))
        saved["commands"]["doppelt"] = saved["commands"][first]  # The name exists twice now, so the database refuses.
        self.operator.write("UPDATE operator_speicher SET inhalt=? WHERE id=?", json.dumps(saved), point)
        with self.assertRaises(sqlite3.IntegrityError):
            self.operator.load(point)
        self.assertEqual(operator_api.picture(self.store), before)
        self.store.save_link({"name": "geht", "url": "noch.example"})  # The database is not left in the middle of something.

    async def test_one_a_day_and_twenty_at_most(self):
        self.assertEqual([item["art"] for item in self.operator.saves()], ["taeglich"])
        self.operator.daily()
        self.store.change_settings({"kanalname": "Heute"})
        self.operator.daily()
        self.assertEqual(len(self.operator.saves()), 1)
        self.later = 86400
        self.operator.daily()
        self.assertEqual(len(self.operator.saves()), 2)
        self.later = 2 * 86400
        self.operator.daily()  # Nothing is different, so it would only push an older one out.
        self.assertEqual(len(self.operator.saves()), 2)
        for number in range(25):
            await self.act("speichern", name=f"Stand {number}")
        points = self.operator.saves()
        self.assertEqual((len(points), points[0]["name"], points[-1]["name"]), (20, "Stand 24", "Stand 5"))


class LentRightsTests(OperatorCase):
    async def asyncSetUp(self):
        await super().asyncSetUp()
        self.guest = self.account("gast", "social.view.befehle", "users.edit", "users.permissions")
        self.guest_id = self.bus.auth.by_username("gast")["id"]

    def stored(self, identity=None):
        return json.loads(self.bus.db.execute("SELECT permissions FROM dashboard_users WHERE id=?", (identity or self.guest_id,)).fetchone()[0])

    async def test_given_for_a_while_and_gone_by_itself(self):
        before = self.stored()
        await self.post("/api/social/links", {"name": "x", "url": "x.example"}, who=self.guest, expect=403)
        stand = (await self.look(self.guest))["rechte_stand"]
        answer = await self.act("rechte_zeit", self.guest_id, rechte=["social.links.neu", "social.befehle.neu"], sekunden=600, name="Helfer")
        self.assertIn("10 Minuten", answer["text"])
        mine = (await self.get("/api/auth", who=self.guest))["user"]["permissions"]
        self.assertLessEqual({"social.links.neu", "social.view.links", "social.befehle.neu"}, set(mine))  # What it needs comes along.
        seen = await self.look(self.guest)
        self.assertNotEqual(seen["rechte_stand"], stand)
        self.assertEqual(seen["rechte_zeit"], [{"name": "Helfer", "bis": answer["bis"]}])
        await self.post("/api/social/links", {"name": "x", "url": "x.example"}, who=self.guest, expect=201)
        self.assertEqual(self.stored(), before)
        self.later = 601
        await self.post("/api/social/links", {"name": "y", "url": "y.example"}, who=self.guest, expect=403)
        self.assertEqual((await self.look(self.guest))["rechte_stand"], stand)
        self.assertEqual(self.operator.loans(self.guest_id), [])

    async def test_nothing_stays_behind_in_any_way(self):
        before = self.stored()
        await self.act("rechte_zeit", self.guest_id, rechte=["moderate.ban"], sekunden=600)
        # The owner changes the name or shuts the account while the right is lent.
        await self.call("PATCH", f"/api/users/{self.guest_id}", {"display_name": "Neuer Name"})
        await self.act("sperren", self.guest_id)
        await self.act("entsperren", self.guest_id)
        self.assertEqual(self.stored(), before)
        listed = next(item for item in (await self.get("/api/users"))["users"] if item["id"] == self.guest_id)
        self.assertEqual(listed["permissions"], before)  # Otherwise the form would save the lent right for good.
        # The person hands it on to somebody else.
        guest = self.sign_in(self.guest_id)
        self.account("dritter", "social.view.befehle")
        third = self.bus.auth.by_username("dritter")["id"]
        self.assertTrue(has(self.bus.auth.get(self.guest_id), "moderate.ban"))
        self.assertNotIn("moderate.ban", (await self.get("/api/users", who=guest))["management"]["grantable_permissions"])
        await self.call("PATCH", f"/api/users/{third}", {"permissions": ["moderate.ban"]}, who=guest, expect=403)
        self.assertEqual(self.stored(third), ["social.view.befehle"])
        for right in ("users.create", "users.permissions"):
            await self.act("rechte_zeit", expect=400, rechte=[right], sekunden=600)

    async def test_ended_early_and_only_what_is_missing(self):
        self.assertIn("schon", (await self.act("rechte_zeit", self.guest_id, rechte=["social.view.befehle"], sekunden=60, expect=400))["error"])
        one = (await self.act("rechte_zeit", self.guest_id, rechte=["view.overview"], sekunden=600))["id"]
        await self.act("rechte_zeit", self.guest_id, rechte=["view.members"], sekunden=600)
        self.assertEqual(len((await self.person("gast"))["rechte_zeit"]), 2)
        await self.act("rechte_zeit_ende", self.guest_id, id=one)
        self.assertEqual([has(self.bus.auth.get(self.guest_id), right) for right in ("view.overview", "view.members")], [False, True])
        await self.act("rechte_zeit_ende", self.guest_id)
        self.assertFalse(has(self.bus.auth.get(self.guest_id), "view.members"))

    async def test_a_bot_never_does_more_than_the_right_allows_at_that_moment(self):
        await self.act("rechte_zeit", self.guest_id, rechte=["run.sync"], sekunden=600)
        order = await self.discord({}, who=self.guest, kind="sync", payload={})
        bot = self.bot_side()
        taken = bot.claim("jarvis")
        self.assertEqual(taken["id"], order["id"])
        self.assertEqual(bot.authorize_queued(taken)["id"], self.guest_id)
        await self.act("rechte_zeit_ende", self.guest_id)
        for bus in (bot, self.bus):
            with self.assertRaises(AuthorizationError):
                bus.authorize_queued(taken)
        # It also ends by itself, and a bot from before this area existed never had it.
        self.operator.write("INSERT INTO operator_zeitrechte VALUES (?,?,?,?,?,?)", self.guest_id, "run.sync", time.time() - .001, "g", "Alt", 0)
        with self.assertRaises(AuthorizationError):
            bot.authorize_queued(taken)


class PresenceTests(OperatorCase):
    async def test_only_the_agreed_fields_are_kept(self):
        await self.look(seite="social-befehle", titel="Befehle " * 50, geraet="handy", schreibt="Antwort", ungespeichert=True, passwort="Getippt-2027", wert="Getippt-2027", ip="203.0.113.7", url="https://example.com/privat",
                        klicks=[{"text": "Neuer\u202e Befehl " * 20, "ziel": "#s-neu[value=Getippt-2027]" + "x" * 500, "zeit": 1, "wert": "Getippt-2027", "x": 5}])
        person = await self.person()
        self.assertEqual([person[key] for key in ("online", "seite", "geraet", "schreibt", "ungespeichert", "sichtbar", "geraete")], [True, "social-befehle", "handy", "Antwort", True, True, 1])
        self.assertLessEqual(len(person["titel"]), 80)
        self.assertLessEqual(max(len(item["text"]) for item in person["klicks"]), 80)
        self.assertLessEqual(max(len(item["ziel"]) for item in person["klicks"]), 160)
        rows = json.dumps([self.operator.rows(f"SELECT * FROM {table}") for table in ("operator_praesenz", "operator_klicks")])
        for value in ("Getippt-2027", "203.0.113.7", "127.0.0.1", "example.com", "\\u202e"):
            self.assertNotIn(value, rows)

    async def test_strange_reports_do_no_harm(self):
        for body in ({}, {"seite": 5, "titel": None, "klicks": "x"}, {"seite": "https://example.com", "klicks": [1, None, {}, {"text": 5, "ziel": [], "zeit": "x"}]}, {"klicks": [{"text": "a", "zeit": 1e300}, {"text": "b", "zeit": -5}]},
                     {"seite": "a" * 41, "geraet": "Kühlschrank", "sichtbar": "ja", "schreibt": {"a": 1}}):
            with self.subTest(body=body):
                await self.post("/api/blick", body, who=self.friend)
        self.assertEqual((await self.person())["seite"], "")
        await self.post("/api/blick", [], who=self.friend, expect=400)
        await self.post("/api/blick", {"titel": "x" * 20000}, who=self.friend, expect=413)

    async def test_watching_is_seen_and_ends_by_itself(self):
        await self.look(klicks=[{"text": "Speichern", "ziel": "button:Speichern", "zeit": 1000}])
        self.assertEqual([(await self.look())[key] for key in ("zuschauer", "takt")], [False, 15])
        await self.act("zuschauen")
        self.assertEqual([(await self.look())[key] for key in ("zuschauer", "takt")], [True, 1.5])
        first = await self.get(f"/api/operator/live?person={self.id}")
        self.assertEqual([(item["art"], item["text"]) for item in first["klicks"]], [("klick", "Speichern"), ("seite", "Befehle")])
        await self.look(seite="social-links", titel="Links", klicks=[{"text": "Zwei", "ziel": "#zwei", "zeit": 5000}, {"text": "Eins", "ziel": "#eins", "zeit": 3000}])
        news = await self.get(f"/api/operator/live?person={self.id}&nach={first['nach']}")
        self.assertEqual([item["text"] for item in news["klicks"]], ["Zwei", "Eins", "Links"])
        self.assertAlmostEqual(news["klicks"][0]["zeit"] - news["klicks"][1]["zeit"], 2, 1)
        self.assertEqual((await self.get(f"/api/operator/live?person={self.id}&nach={news['nach']}"))["klicks"], [])
        await self.act("zuschauen_ende")
        self.assertFalse((await self.look())["zuschauer"])
        await self.get(f"/api/operator/live?person={self.id}")  # Looking without saying so is not possible.
        self.assertTrue((await self.look())["zuschauer"])
        self.later = operator_api.WATCH_SECONDS + 1
        self.assertFalse((await self.look())["zuschauer"])

    async def test_reports_come_quicker_while_the_owner_is_here(self):
        """So that watching does not begin with a quarter of a minute of nothing. But a quicker report says nothing about being watched."""
        guest = self.account("gast", "view.overview")
        await self.get("/api/state", who=guest)  # Somebody else is not the owner.
        alone = await self.look()
        self.assertEqual(alone["takt"], 15)
        for request in (lambda: self.get("/api/operator"), lambda: self.get("/api/state"), lambda: self.call("PATCH", "/api/social/settings", {"kanalname": ""}), lambda: self.look(self.me)):
            self.later += 1000
            self.assertEqual((await self.look())["takt"], 15)
            await request()
            here = await self.look()
            self.assertEqual((here["takt"], here["zuschauer"], (await self.look(guest))["takt"]), (3, False, 3))
            self.assertEqual({key: value for key, value in here.items() if key not in {"takt", "zeit"}}, {key: value for key, value in alone.items() if key not in {"takt", "zeit"}})
            self.later += operator_api.OWNER_HERE - 2
            self.assertEqual((await self.look())["takt"], 3)
            self.later += 3
            self.assertEqual((await self.look())["takt"], 15)
        self.assertEqual((await self.look(self.me))["takt"], 15)  # His own page is not the one that has to be quick.
        await self.get(f"/api/operator/live?person={self.id}")
        self.assertEqual([(answer["zuschauer"], answer["takt"]) for answer in (await self.look(), await self.look(guest))], [(True, 1.5), (False, 3)])

    async def test_online_offline_and_two_devices(self):
        phone = self.sign_in(self.id)
        await self.look()
        await self.look(phone, geraet="handy", sichtbar=False)
        person = await self.person()
        self.assertEqual((person["geraete"], person["geraet"]), (2, "pc"))
        # Both are open and visible: the one that was pressed last counts, not the one that happened to report last.
        await self.look(phone, geraet="handy", seite="social-links", klicks=[{"text": "Neuer Link", "ziel": "#s-neu", "zeit": 1}])
        self.later = 3
        await self.look()
        self.assertEqual([(await self.person())[key] for key in ("geraet", "seite", "geraete")], ["handy", "social-links", 2])
        await self.look(klicks=[{"text": "Suchen", "ziel": "#s-suche", "zeit": 1}])
        await self.look(phone, geraet="handy", seite="social-links")
        self.assertEqual((await self.person())["geraet"], "pc")
        await self.post("/api/logout", {}, who=self.friend)
        self.assertEqual((await self.person())["geraet"], "handy")
        self.later = 3 + operator_api.ONLINE_SECONDS + 1
        person = await self.person()
        self.assertEqual((person["online"], person["geraete"]), (False, 0))
        self.assertTrue(person["zuletzt"])
        answer = await self.look(self.me)
        self.assertEqual((answer["besitzer"], answer["offen"], answer["status"]["art"]), (True, 0, "frei"))
        self.assertEqual(self.operator.rows("SELECT * FROM operator_praesenz WHERE person='owner'"), [])

    async def test_nobody_hides_by_sending_no_reports(self):
        self.assertFalse((await self.person())["online"])
        await self.get("/api/state", who=self.friend)
        person = await self.person()
        self.assertEqual((person["online"], person["seite"], person["geraete"]), (True, "", 0))
        self.assertTrue(person["zuletzt"])
        await self.act("abmelden")
        self.assertFalse((await self.person())["online"])

    async def test_limits_and_forgetting(self):
        for number in range(20):
            await self.look(seite=f"seite-{number}", klicks=[{"text": f"{number}-{click}", "ziel": "#x", "zeit": 1} for click in range(50)])
        self.assertLessEqual(len(self.operator.rows("SELECT id FROM operator_klicks WHERE person=?", self.id)), operator_api.CLICK_ROWS)
        with patch.object(operator_api, "REPORTS_PER_MINUTE", 22):
            await self.look()
            await self.look()
            await self.look(expect=429)
            await self.look(self.account("andere", "view.overview"))
        await self.act("nachricht", text="Hallo")
        await self.call("PATCH", "/api/social/settings", {"kanalname": "Alt"}, who=self.friend)
        await self.act("timeout", sekunden=60)
        self.later = 8 * 86400
        self.operator.tidy()
        self.assertEqual(self.operator.rows("SELECT * FROM operator_klicks"), [])
        self.assertEqual(self.operator.rows("SELECT * FROM operator_grenzen"), [])
        self.assertEqual(len(await self.history(person=self.id)), 2)
        self.later = 91 * 86400
        self.operator.tidy()
        for table in ("operator_verlauf", "operator_post", "operator_praesenz"):
            self.assertEqual(self.operator.rows(f"SELECT * FROM {table}"), [])

    async def test_messages_fetching_and_showing(self):
        await self.act("nachricht", text="Schau mal hier", von="ultron")
        await self.act("holen", seite="social-links", text="Komm mit")
        await self.act("zeigen", seite="social-links", ziel="#s-neu", von="jarvis")
        post = (await self.look())["post"]
        self.assertEqual([(item["art"], item["von"], item["name"], item["seite"], item["ziel"]) for item in post],
                         [("nachricht", "ultron", "Ultron", "", ""), ("holen", "besitzer", "Basti", "social-links", ""), ("zeigen", "jarvis", "Jarvis", "social-links", "#s-neu")])
        await self.post("/api/blick/gelesen", {"id": post[0]["id"]}, who=self.account("fremd", "view.overview"))
        self.assertEqual(len((await self.look())["post"]), 3)
        await self.post("/api/blick/gelesen", {"id": post[0]["id"]}, who=self.friend)
        await self.post("/api/blick/gelesen", {"id": 7}, who=self.friend, expect=400)
        self.assertEqual(len((await self.look())["post"]), 2)
        self.assertEqual([bool(item["gelesen"]) for item in (await self.person())["post"]], [False, False, True])
        self.later = 200  # Being fetched makes no sense any more after a few minutes.
        self.assertEqual((await self.look())["post"], [])


class ViewAsTests(OperatorCase):
    async def test_exactly_what_the_person_gets_and_nothing_changes(self):
        self.worker_on()
        reader = self.account("leser", "social.view.befehle", "view.overview")
        identity = self.bus.auth.by_username("leser")["id"]
        await self.act("timeout", identity, sekunden=600)
        await self.act("timeout_ende", identity)
        before = self.dump()
        view = await self.get(f"/api/operator/ansicht?person={identity}")
        self.assertEqual(self.dump(), before)
        real = {"auth": await self.get("/api/auth", who=reader), "state": await self.get("/api/state", who=reader), "social": await self.get("/api/social/state", who=reader)}
        real["auth"]["csrf"] = None
        for value in (view, real):
            for part in ("state", "social"):
                value[part].pop("time")
        self.assertEqual(view, real)
        self.assertEqual(view["auth"]["user"]["username"], "leser")
        self.assertNotIn("links", view["social"])
        self.account("nichts")
        empty = await self.get("/api/operator/ansicht?person=" + self.bus.auth.by_username("nichts")["id"])
        self.assertIsNone(empty["social"])
        # Also in the middle of a timeout, and with rights that are only lent.
        await self.act("timeout", identity, sekunden=600)
        await self.act("rechte_zeit", identity, sekunden=600, rechte=["social.view.links"])
        self.assertIn("links", (await self.get(f"/api/operator/ansicht?person={identity}"))["social"])

    async def test_looking_as_somebody_else_can_never_change_anything(self):
        before = self.dump()
        for method, path, body in (("POST", "/api/social/commands", CARD), ("PATCH", "/api/preferences", {"theme": "dark"}), ("PATCH", "/api/social/settings", {"aktiv": False}), ("POST", "/api/actions", {})):
            await self.call(method, path, body, expect=423, headers={"X-Ansicht": self.id})
        self.assertEqual(self.dump(), before)
        await self.get("/api/state", headers={"X-Ansicht": self.id})


class DatabaseTests(OperatorCase):
    async def test_several_processes_start_at_the_same_moment(self):
        path = Path(self.temp.name) / "gemeinsam.sqlite"
        ControlBus(path).close()  # The bots have run before; only the tables of this area are missing.
        code = ("import sys; sys.dont_write_bytecode = True; sys.path[:0] = [r'%s', r'%s', r'%s'];"
                "import operator_api; from botapp.control_bus import ControlBus;"
                "bus = ControlBus(sys.argv[1]); operator_api.create_tables(bus.db); operator_api.create_tables(bus.db);"
                "bus.db.execute(\"INSERT INTO operator_klicks(person,zeit,art,text,ziel,seite) VALUES ('x',1,'klick','','','')\"); bus.db.commit(); print('ok')") % (REPO / "Webseite", REPO / "Jarvis", REPO / "Chatbot")
        workers = [subprocess.Popen([sys.executable, "-c", code, str(path)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) for _ in range(4)]
        for worker in workers:
            out, error = await asyncio.to_thread(worker.communicate, timeout=40)
            self.assertEqual(out.strip(), "ok", error)
        bus = ControlBus(path)
        self.open.append(bus)
        self.assertEqual(bus.db.execute("SELECT COUNT(*) FROM operator_klicks").fetchone()[0], 4)

    async def test_owner_actions_stand_in_the_record_of_accounts(self):
        await self.act("timeout", sekunden=60)
        await self.act("nachricht", text="Etwas Privates")
        rows = [row for row in self.audits() if row["operation"].startswith("operator_")]
        self.assertEqual([(row["operation"], row["target"]) for row in rows], [("operator_timeout", self.id), ("operator_nachricht", self.id)])
        self.assertNotIn("Etwas Privates", json.dumps(rows))


class WayOutTests(OperatorCase):
    """The limited account tries to get around what the owner has set."""

    async def raw(self, line, *more, who=None):
        reader, writer = await asyncio.open_connection("127.0.0.1", self.client.port)
        lines = [f"{key}: {value}" for key, value in {**(who or self.friend), "Content-Type": "application/json", "Content-Length": 2, "Connection": "close"}.items()]
        writer.write("\r\n".join([line + " HTTP/1.1", *lines, *more, "", "{}"]).encode())
        answer = await asyncio.wait_for(reader.read(), 5)
        writer.close()
        return int(answer.split(b" ", 2)[1])

    async def test_headers_of_other_servers_open_nothing(self):
        await self.act("timeout", sekunden=600)
        for more in (["X-HTTP-Method-Override: GET", "X-Original-URL: /api/auth"], ["X-Original-URL: /api/auth", "X-Rewrite-URL: /api/auth"], ["X-Forwarded-For: 127.0.0.1", "X-Forwarded-Host: 127.0.0.1"], ["Cookie: mittelkap_session=quatsch"]):
            self.assertEqual(await self.raw("GET /api/state", *more), 423)
            self.assertEqual(await self.raw("POST /api/social/commands", *more), 423)
        for line in ("GET /api/auth/..;/state", "GET /api/auth%2f..%2fstate", "GET /api/state%20", "GET /api/state%0a", "PROPFIND /api/state", "GET /api/auth/", "GET /api/blick/../state"):
            self.assertIn(await self.raw(line), {404, 405, 423})

    async def test_new_password_and_new_sign_in_change_nothing(self):
        for kind, status in (("zustimmung_an", 202), ("einfrieren", 423)):
            await self.act(kind)
            changed = await self.client.post("/api/password", data=json.dumps({"current_password": PASSWORD, "password": "Zwischendurch-2027"}), headers={**self.friend, "Content-Type": "application/json"})
            self.assertEqual(changed.status, 200)  # Everybody may always do this.
            for token in (changed.cookies[server.COOKIE].value, (await self.client.post("/api/login", data=json.dumps({"username": "freund", "password": "Zwischendurch-2027"}), headers={**self.friend, "Cookie": "", "Content-Type": "application/json"})).cookies[server.COOKIE].value):
                csrf = (await self.get("/api/auth", who={**self.friend, "Cookie": f"{server.COOKIE}={token}"}))["csrf"]
                mine = {**self.friend, "Cookie": f"{server.COOKIE}={token}", "X-CSRF-Token": csrf}
                await self.post("/api/social/commands", CARD, who=mine, expect=status)
                self.friend = mine
            self.bus.auth.change_password(self.id, server.password_record(PASSWORD))
            self.friend = self.sign_in(self.id)
        self.assertNotIn("regeln", [item["name"] for item in self.store.commands()])

    async def test_nobody_can_report_for_somebody_else(self):
        self.account("andere", "view.overview")
        other = self.bus.auth.by_username("andere")["id"]
        await self.look(person=other, person_id=other, sitzung="x", user_id=other, id=other, klicks=[{"text": "Gefälscht", "ziel": "#x", "zeit": 1, "person": other}])
        self.assertEqual((await self.person("andere"))["klicks"], [])
        self.assertFalse((await self.person("andere"))["online"])
        self.assertEqual((await self.person())["klicks"][1]["text"], "Gefälscht")

    async def test_flood_of_changes(self):
        with patch.object(operator_api, "CHANGES_PER_MINUTE", 5):
            for number in range(5):
                await self.call("PATCH", "/api/social/settings", {"kanalname": f"Name {number}"}, who=self.friend)
            await self.call("PATCH", "/api/social/settings", {"kanalname": "Zu viel"}, who=self.friend, expect=429)
            await self.look()  # The reports go on, otherwise a flood would be a way to hide.
            stranger = self.account("fremd", "view.overview")
            for _ in range(7):  # What is refused fills nothing.
                await self.call("PATCH", "/api/social/settings", {"kanalname": "Nein"}, who=stranger, expect=403)
            await self.call("PATCH", "/api/preferences", {"theme": "dark"}, who=self.friend)
            await self.call("PATCH", "/api/social/settings", {"kanalname": "Andere"}, who=self.account("andere", *EVERYTHING))
            for number in range(8):
                await self.call("PATCH", "/api/social/settings", {"kanalname": f"Besitzer {number}"})
            await self.act("zustimmung_an", self.bus.auth.by_username("andere")["id"])
            busy = self.sign_in(self.bus.auth.by_username("andere")["id"])
            for number in range(4):  # Trying something out costs time, so it counts as well, also when the answer is no.
                await self.post("/api/social/commands", {"name": "zwei woerter", "reply": "x"}, who=busy, expect=400)
            await self.post("/api/social/commands", {"name": "zwei woerter", "reply": "x"}, who=busy, expect=429)
        with patch.object(operator_api, "HISTORY_ROWS", 3):
            self.operator.tidy()
        self.assertEqual([item["felder"][0]["nachher"] for item in await self.history(person=self.id)], ["Name 4", "Name 3", "Name 2"])

    async def test_strange_input_never_ends_in_an_unknown_error(self):
        await self.act("zustimmung_an")
        deep = "[" * 700 + "]" * 700
        for method, path, body in (("POST", "/api/social/commands", '{"name": "x", "reply": "y", "z": %s}'), ("PATCH", "/api/social/settings", '{"kanalname": "x", "z": %s}'), ("POST", "/api/actions", '{"z": %s}'), ("POST", "/api/social/regulars", '{"platform": %s}')):
            with self.subTest(path=path):
                await self.call(method, path, raw=body % deep, who=self.friend, expect=400)
        await self.call("DELETE", f"/api/social/commands/{self.store.commands()[0]['id']}", raw=deep, who=self.friend, expect=202)
        for moment in ("1" + "0" * 400, "-" + "9" * 400, "1e308", "-1e308"):
            await self.call("POST", "/api/blick", raw='{"seite": "home", "klicks": [{"text": "a", "zeit": %s}, {"text": "b", "zeit": 5}]}' % moment, who=self.friend)
        self.assertNotIn("Error", self.output.getvalue())

    async def test_nothing_happens_without_a_trace(self):
        """A strange field next to the real ones made the history stumble: the order went out, without a line, and no timeout could stop it."""
        self.worker_on()
        said = lambda **more: self.order("say", {"persona": "jarvis", "text": "Unbemerkt", "platforms": [], **more}, who=self.friend)
        for strange in ({"platform": []}, {"name": {"a": 1}, "seconds": "x"}, {"reason": [], "prize": {}, "keyword": 5}):
            await said(**strange)
        await self.order("gewinnspiel_start", {"prize": "Key", "keyword": "los", "minutes": 5, "platform": {}}, who=self.friend)
        entries = await self.history(person=self.id)
        self.assertEqual([item["text"] for item in entries], ["hat ein Gewinnspiel gestartet: Key", *["hat Jarvis im Live-Chat schreiben lassen"] * 3])
        self.assertEqual(entries[1]["felder"], [{"name": "Nachricht", "vorher": "", "nachher": "Unbemerkt"}])
        self.assertEqual((await self.act("timeout", sekunden=60))["gestoppt"], 4)
        self.assertIsNone(self.store.claim_job())
        await self.act("timeout_ende")
        with patch.object(operator_api, "chat_order", side_effect=RuntimeError("Fehler")), patch.object(operator_api, "discord_order", side_effect=RuntimeError("Fehler")):
            await said()
            await self.discord({}, kind="sync", payload={})
        self.assertEqual([(item["text"], item["art"]) for item in (await self.history(person=self.id))[:2]], [("hat etwas geändert", "discord"), ("hat etwas geändert", "chat")])
        self.assertEqual((await self.act("timeout", sekunden=60))["gestoppt"], 2)

    async def test_owner_keeps_seeing_the_page(self):
        """Every object in a browser has something called "constructor": the page of the owner would stop following."""
        await self.look(seite="constructor")
        self.assertEqual((await self.person())["seite"], "")

    async def test_names_and_texts_cannot_be_turned_around(self):
        name = "Ba\u202esti\u200b" + "\u0301" * 30
        await self.call("PATCH", f"/api/users/{self.id}", {"display_name": name})
        await self.discord({"creator_name": "Harm\u202elos", "messages": {"welcome": "Zeile 1\nZeile 2\u2066"}})
        texts = json.dumps([await self.get("/api/operator"), await self.history(), (await self.act("nachricht", text="Hallo"))["text"]], ensure_ascii=False)
        for sign in ("\u202e", "\u200b", "\u2066", "\u0301" * 4):
            self.assertNotIn(sign, texts)
        self.assertIn("Zeile 1\\nZeile 2", texts)

    async def test_locks_do_not_tell_what_somebody_may_not_see(self):
        command = self.store.save_command({"name": "geheimplan", "reply": "x"})
        link = self.store.save_link({"name": "privatlink", "url": "privat.example"})
        await self.act("schloss", was="befehl", ziel=command["id"], grund="Wegen der Überraschung")
        await self.act("schloss", was="link", ziel=link["id"])
        await self.act("schloss", was="seite", ziel="xp")
        reader = self.account("leser", "view.overview", "social.links.neu")
        self.bus.db.execute("UPDATE dashboard_users SET permissions=? WHERE username='leser'", ('["view.overview", "social.links.neu", "social.links.aendern"]',))
        self.bus.db.commit()
        self.assertEqual([item["was"] for item in (await self.look(reader))["schloesser"]], ["seite"])
        answer = await self.post("/api/social/links", {"name": "neu", "url": "neu.example", "main": True}, who=reader, expect=423)  # It would take the place of the locked one.
        self.assertNotIn("privatlink", json.dumps(answer))
        self.assertEqual(len((await self.look())["schloesser"]), 3)

    async def test_switching_off_the_task_does_not_go_around_the_lock_of_its_page(self):
        for task, page in {"befehle": "social-befehle", "links": "social-links", "automatisch": "social-timer", "schutz": "social-schutz"}.items():
            identity = (await self.act("schloss", was="seite", ziel=page))["id"]
            self.assertEqual((await self.call("PATCH", "/api/social/settings", {"aufgaben": {task: False}}, who=self.friend, expect=423))["schloss"]["ziel"], page)
            await self.act("schloss_weg", id=identity)

    async def test_owner_sees_everything_he_says_yes_to(self):
        self.worker_on()
        await self.act("zustimmung_an")
        now = self.store.settings()
        many = {"ansagen": {key: f"Neu {key}" for key in now["ansagen"]}, "ansagen_aktiv": {key: not value for key, value in now["ansagen_aktiv"].items()}, "aufgaben": {key: False for key in now["aufgaben"]},
                "schutz": {key: {"aktiv": not value["aktiv"], "frei_ab": "stamm", "stufen": [0, 5, 10]} for key, value in now["schutz"].items()}, "nie_bestrafen": [f"name{number}" for number in range(200)]}
        await self.call("PATCH", "/api/social/settings", many, who=self.friend, expect=202)
        newest = lambda: self.operator.request_view(self.operator.requests()[-1])
        rows = {row["name"]: row for row in newest()["felder"]}
        self.assertGreater(len(newest()["felder"]), 50)
        self.assertEqual(len(rows["Namen, die nie bestraft werden"]["dazu"]), 200)  # The one that matters stands at the very end.
        with patch.object(operator_api, "ROWS_SHOWN", 5), patch.object(operator_api, "LIST_SHOWN", 5):
            await self.call("PATCH", "/api/social/settings", {**many, "kanalname": "x"}, who=self.friend, expect=202)
            self.assertIn("noch", newest()["felder"][5]["nachher"])
            await self.call("PATCH", "/api/social/settings", {"nie_bestrafen": many["nie_bestrafen"]}, who=self.friend, expect=202)
            self.assertEqual(newest()["felder"][0]["dazu"][-1], "und 195 weitere")
        guild = offline_state.example_guild("jarvis")
        channel, person = guild["channels"][0], guild["members"][0]
        await self.discord({}, kind="send_embed", payload={"channel_id": channel["id"], "confirm": True, "template": {"title": "Wichtig", "description": "A" * 1500, "footer": "Unten", "fields": [{"name": "Link", "value": "boese.example"}], "image_style": {"heading": "Karte"}}})
        rows = {row["name"]: row["nachher"] for row in newest()["felder"]}
        self.assertEqual((rows["Kanal"], rows["Überschrift"], rows["Ganz unten"], rows["Link"], rows["Auf der Bildkarte"]), ("#" + channel["name"], "Wichtig", "Unten", "boese.example", "Karte"))
        self.assertIn("insgesamt 1500 Zeichen", rows["Text"])
        order = {"operation": "add", "scope": "members", "targets": [person["id"], "5"], "amount": 5000, "reason": "Turnier", "confirm": True}
        await self.discord({}, kind="xp", payload=order)
        self.assertEqual({row["name"]: row["nachher"] for row in newest()["felder"]}, {"Für": f"{person['name']}, Nummer 5", "Grund": "Turnier"})
        waiting = len(self.operator.requests())
        await self.discord({}, kind="xp", payload=order)  # Pressed once more. The page sends another key each time.
        self.assertEqual(len(self.operator.requests()), waiting)
        await self.discord({}, kind="moderation", payload={"command": "ban", "target": "5", "reason": "Test", "confirm": True})
        self.assertIn("5", [row["nachher"] for row in newest()["felder"] if row["name"] == "Nummer der Person"])
        await self.order("gewinnspiel_start", {"prize": "Key", "keyword": "los", "minutes": 7}, who=self.friend)
        self.assertEqual({row["name"]: row["nachher"] for row in newest()["felder"]}["Dauer in Minuten"], "7")


class PrivacyTests(OperatorCase):
    async def test_private_things_never_reach_the_database_or_the_log(self):
        """Typed text, passwords, keys and sign-ins, sent in every way that came to mind, with and without success."""
        self.worker_on()
        chef = self.account("chef", *PERMISSIONS)
        boss = self.bus.auth.by_username("chef")["id"]
        secrets_ = {"typed": "Nur-getippt-4711", "password": "Mein-Passwort-4711", "wrong": "Falsch-geraten-4711", "secret": "geheimer0schluessel04711", "client": "eigene0client0id04711"}
        send = lambda method, path, body, who: self.client.request(method, path, data=body if isinstance(body, (bytes, str)) else json.dumps(body), headers={**who, "Content-Type": "application/json"})
        for asking in (False, True):
            if asking:
                await self.act("zustimmung_an", boss)
            typed = secrets_["typed"]
            for method, path, body in (
                    ("POST", "/api/blick", {"seite": "social-befehle", "titel": "Befehle", "schreibt": "Antwort", "wert": typed, "text": typed, "eingabe": {"wert": typed}, "url": "https://x.example/?" + typed, "klicks": [{"text": "Speichern", "ziel": f"#a[value='{typed}']", "wert": typed, "html": typed}]}),
                    ("POST", "/api/social/commands", '{"name": "x", "reply": "' + typed), ("POST", "/api/social/commands", {"name": "zwei woerter", "reply": typed}), ("PATCH", "/api/social/settings", {"unbekannt": typed}),
                    ("POST", "/api/actions", {"bot": "jarvis", "guild": "1", "kind": typed}), ("POST", "/api/gibt-es-nicht", {"text": typed}), ("POST", "/api/blick/gelesen", {"id": typed}), ("GET", f"/api/social/live?after={typed}", ""),
                    ("POST", "/api/login", {"username": "chef", "password": secrets_["wrong"]}), ("POST", "/api/login", {"username": secrets_["password"], "password": "x"}), ("POST", "/api/password", {"current_password": secrets_["wrong"], "password": secrets_["password"]}),
                    ("POST", "/api/users", {"username": f"neu{int(asking)}", "display_name": "Neu", "password": secrets_["password"], "permissions": []}), ("PATCH", f"/api/users/{self.id}", {"password": secrets_["password"]}),
                    ("POST", "/api/users", {"username": "Falsch Geschrieben", "password": secrets_["password"]}), ("PUT", "/api/social/apps/twitch", {"client_id": secrets_["client"], "client_secret": secrets_["secret"]}),
                    ("PUT", "/api/social/apps/youtube", {"client_id": secrets_["client"], "client_secret": secrets_["secret"]}), ("POST", "/api/social/connect", {"slot": "twitch:kanal", "token": secrets_["secret"]})):
                response = await send(method, path, body, chef)
                self.assertLess(response.status, 500, path)
            response = await send("POST", "/api/password", {"current_password": PASSWORD, "password": secrets_["password"]}, chef)
            self.assertEqual(response.status, 200)
            self.bus.auth.change_password(boss, server.password_record(PASSWORD))
            chef = self.sign_in(boss)
        self.assertEqual(self.vault.public_app("twitch")["client_id"], secrets_["client"])  # It did arrive where it belongs.
        self.assertTrue(server.password_matches(secrets_["password"], self.bus.auth.get(self.id)["password"]))
        tokens = [who["Cookie"].partition("=")[2] for who in (self.me, self.friend, chef)]
        for database in (self.bus.db, self.store.db):
            database.execute("PRAGMA wal_checkpoint")
        files = {item.name: item.read_bytes() for item in Path(self.temp.name).iterdir() if ".sqlite" in item.name}
        self.assertIn(b"Speichern", files["control.sqlite"] + files.get("control.sqlite-wal", b""))  # The search does find what is there.
        everything = {**files, "Verlauf und Datenbank": "\n".join(self.dump()).encode(), "Log": self.output.getvalue().encode()}
        for name, content in everything.items():
            for value in (*secrets_.values(), *tokens, PASSWORD, PLANTED_SECRET, "127.0.0.1"):
                with self.subTest(place=name, value=value[:12]):
                    if value != "127.0.0.1" or name == "Log":
                        self.assertNotIn(value.encode(), content)


class AccidentTests(OperatorCase):
    """The owner presses the wrong button, or the right one twice."""

    async def test_everything_twice(self):
        await self.act("sperren")
        self.assertIn("schon gesperrt", (await self.act("sperren"))["text"])
        await self.act("entsperren")
        self.friend = self.sign_in(self.id)
        await self.discord({"creator_name": "Wartet"})
        self.assertIn("gar nicht gesperrt", (await self.act("entsperren"))["text"])
        await self.get("/api/state", who=self.friend)  # Still signed in, and what waits for the bot is still there.
        self.assertEqual(len(self.bus.waiting_settings("jarvis")), 1)
        guest = self.account("gast", "social.view.befehle")
        identity = self.bus.auth.by_username("gast")["id"]
        first, second = [await self.act("rechte_zeit", identity, rechte=["social.befehle.neu"], sekunden=600, name="Helfer") for _ in range(2)]
        self.assertEqual((first["id"], len((await self.look(guest))["rechte_zeit"])), (second["id"], 1))
        await self.act("rechte_zeit_ende", identity, id=first["id"])
        self.assertEqual(self.operator.loans(identity), [])
        messages = [await self.act("nachricht", text="Hallo") for _ in range(2)]
        self.assertEqual((messages[0]["id"], len((await self.look())["post"])), (messages[1]["id"], 1))
        self.later = operator_api.SAME_AGAIN + 1  # Later on it is a new one.
        self.assertNotEqual((await self.act("nachricht", text="Hallo"))["id"], messages[0]["id"])
        points = [await self.act("speichern", name="Gut so") for _ in range(2)]
        self.assertEqual(points[0]["id"], points[1]["id"])
        await self.act("einfrieren", grund="Ruhe")
        for kind in ("einfrieren", "zustimmung_an", "zustimmung_an", "auftauen", "auftauen", "zustimmung_aus", "zustimmung_aus", "timeout_ende", "schloss_weg"):
            await self.act(kind, expect=404 if kind == "schloss_weg" else 200)
        self.assertEqual([item["text"] for item in await self.history(art="operator")][:4], ["hat für Freund „Erst fragen“ ausgeschaltet", "hat Freund aufgetaut", "hat für Freund „Erst fragen“ eingeschaltet", "hat Freund eingefroren: Ruhe"])

    async def test_a_preview_never_sets_anything_off(self):
        await self.act("zustimmung_an")
        await self.post("/api/social/commands", CARD, who=self.friend, expect=202)
        await self.act("zustimmung_aus")
        await self.call("PATCH", "/api/social/settings", {"kanalname": "Vom Freund"}, who=self.friend)
        entry, before = await self.last(), self.dump()
        more = {"sekunden": 600, "text": "Hallo", "seite": "home", "ziel": "#x", "rechte": ["view.overview"], "was": "seite"}
        for kind in sorted(operator_api.POWERS - operator_api.PREVIEWED):
            with self.subTest(kind=kind):
                self.assertIn("keine Vorschau", (await self.act(kind, vorschau=True, expect=400, **more))["error"])
        for value in (1, "true", [True], None):  # Not quite a yes: then it must not be done for real.
            await self.act("rueckgaengig", ids=[entry["id"]], vorschau=value, expect=400)
        self.assertEqual((await self.act("rueckgaengig", ids=[entry["id"]], vorschau=True))["anzahl"], 1)
        self.assertEqual(self.dump(), before)

    async def test_two_windows_at_once(self):
        second = self.sign_in("owner")
        await self.call("PATCH", "/api/social/settings", {"kanalname": "Vom Freund"}, who=self.friend)
        entry = await self.last()
        await self.act("zustimmung_an")
        wish = (await self.post("/api/social/commands", CARD, who=self.friend, expect=202))["anfrage"]
        everywhere = lambda path, body: asyncio.gather(*(self.client.post(path, data=json.dumps(body), headers={**who, "Content-Type": "application/json"}) for who in (self.me, second) * 3))
        for path, body, good in (("/api/operator/aktion", {"art": "rueckgaengig", "ids": [entry["id"]]}, 1), (f"/api/operator/anfragen/{wish}", {"ja": True}, 1), ("/api/operator/aktion", {"art": "notaus"}, 6), ("/api/operator/aktion", {"art": "notaus_ende"}, 6),
                                 ("/api/operator/aktion", {"art": "timeout", "person": self.id, "sekunden": 60}, 6), ("/api/operator/aktion", {"art": "timeout_ende", "person": self.id}, 6), ("/api/operator/aktion", {"art": "nur_ich"}, 6), ("/api/operator/aktion", {"art": "nur_ich_ende"}, 6)):
            with self.subTest(body=body):
                statuses = [answer.status for answer in await everywhere(path, body)]
                self.assertEqual((statuses.count(200), set(statuses) - {200, 409}), (good, set()))
        self.assertEqual((self.store.settings()["kanalname"], self.store.settings()["aktiv"]), ("", True))
        self.assertEqual([item["name"] for item in self.store.commands()].count("regeln"), 1)
        self.assertEqual(self.operator.status(self.id)["art"], "frei")
        self.assertEqual((self.operator.under_way, self.operator.waited_for), ({}, set()))

    async def test_nobody_locks_himself_out(self):
        await self.act("nur_ich")
        await self.act("schloss", was="seite", ziel="access")
        answer = await self.client.post("/api/login", data=json.dumps({"username": "basti", "password": PASSWORD}), headers={**self.me, "Cookie": "", "Content-Type": "application/json"})
        fresh = {**self.me, "Cookie": f"{server.COOKIE}={answer.cookies[server.COOKIE].value}", "X-CSRF-Token": (await answer.json())["csrf"]}
        await self.call("PATCH", f"/api/users/{self.id}", {"display_name": "Umbenannt"}, who=fresh)
        await self.post("/api/operator/aktion", {"art": "nur_ich_ende"}, who=fresh)
        await self.get("/api/state", who=self.friend)

    async def test_undo_in_the_wrong_order(self):
        path = "/api/social/settings"
        for name in ("Eins", "Zwei", "Drei"):
            await self.call("PATCH", path, {"kanalname": name}, who=self.friend)
        third, second, first = (item["id"] for item in await self.history(person=self.id))
        await self.act("rueckgaengig", ids=[first], expect=409)
        self.assertEqual(self.store.settings()["kanalname"], "Drei")
        await self.act("rueckgaengig", ids=[first, third], expect=409)  # The one between them is still in the way.
        await self.act("rueckgaengig", ids=[first, third], trotzdem=True)
        self.assertEqual(self.store.settings()["kanalname"], "")
        await self.act("rueckgaengig", ids=[second], expect=409)
        await self.act("rueckgaengig", ids=[second], trotzdem=True)
        self.assertEqual(self.store.settings()["kanalname"], "Eins")
        await self.post("/api/social/commands", CARD, who=self.friend, expect=201)
        created = await self.last()
        await self.call("PATCH", f"/api/social/commands/{created['schloss']['ziel']}", {"reply": "Noch netter"}, who=self.friend)
        changed = await self.last()
        await self.act("rueckgaengig", ids=[created["id"]], expect=409)
        await self.act("rueckgaengig", ids=[created["id"]], trotzdem=True)
        self.assertNotIn("regeln", [item["name"] for item in self.store.commands()])
        await self.act("rueckgaengig", ids=[changed["id"]], expect=409)
        await self.act("rueckgaengig", ids=[changed["id"]], trotzdem=True)
        self.assertEqual(next(item for item in self.store.commands() if item["name"] == "regeln")["reply"], CARD["reply"])

    async def test_one_thing_in_the_way_does_not_protect_everything_else(self):
        """Otherwise one change that cannot be taken back would be a shield for all the others."""
        since, before = self.operator.clock(), self.store.settings()
        discord = next(item for item in self.store.commands() if item["name"] == "discord")
        old = self.discord_settings()
        await self.call("PATCH", "/api/social/settings", {"kanalname": "Quatsch", "schutz": {"links": {"aktiv": False}}}, who=self.friend)
        for body in ({"reply": "Quatsch"}, {"cooldown": 3000}):
            await self.call("PATCH", f"/api/social/commands/{discord['id']}", body, who=self.friend)
        await self.call("DELETE", f"/api/social/commands/{discord['id']}", None, who=self.friend)
        await self.discord({"channels": {"welcome": None}})
        await self.discord({"creator_name": "Quatsch"})
        self.store.save_command({"name": "server", "aliases": ["dc"], "reply": "Im Chat angelegt"})
        real, everything = offline_state.check_settings, operator_api.picture(self.store)

        def check(bot, guild, settings):  # One value of the server is no longer accepted.
            if "channels" in settings:
                raise ValueError("Diesen Kanal gibt es nicht mehr.")
            real(bot, guild, settings)
        place = patch.object(offline_state, "check_settings", check)
        place.start()
        self.addCleanup(place.stop)
        preview = await self.act("rueckgaengig", seit=since, vorschau=True, person=self.id)
        self.assertEqual((preview["anzahl"], len(preview["uebrig"]), preview["konflikte"]), (2, 4, []))
        self.assertEqual(operator_api.picture(self.store), everything)
        answer = await self.act("rueckgaengig", ids=[item["id"] for item in preview["eintraege"]])  # What the page sends after the question.
        self.assertEqual(answer["anzahl"], 2)
        self.assertEqual((self.store.settings(), self.discord_settings()["creator_name"]), (before, old["creator_name"]))
        answer = await self.act("rueckgaengig", self.id, seit=since, expect=409)
        self.assertEqual({item["trotzdem"] for item in answer["konflikte"]}, {False})
        self.store.delete("commands", next(item["id"] for item in self.store.commands() if item["name"] == "server"))
        answer = await self.act("rueckgaengig", self.id, seit=since)
        self.assertEqual((answer["anzahl"], [item["trotzdem"] for item in answer["uebrig"]]), (3, [False]))
        self.assertIn("Eine geht nicht", answer["text"])
        self.assertEqual(next(item for item in self.store.commands() if item["id"] == discord["id"])["cooldown"], discord["cooldown"])

    async def test_oldest_save_point_can_be_loaded_and_own_ones_stay_longest(self):
        first = (await self.act("speichern", name="Der erste"))["id"]
        for number in range(operator_api.SAVES_KEEP - 1):
            self.store.change_settings({"kanalname": f"Stand {number}"})
            await self.act("speichern", name=f"Stand {number}")
        points = self.operator.saves()
        self.assertEqual((len(points), points[-1]["name"], {item["art"] for item in points}), (operator_api.SAVES_KEEP, "Der erste", {"hand"}))
        await self.act("laden", id=first)  # The state from before is saved first. That must not push out the very one that is wanted.
        self.assertEqual(self.store.settings()["kanalname"], "")
        points = self.operator.saves()
        self.assertEqual((len(points), points[0]["art"], points[-1]["name"]), (operator_api.SAVES_KEEP, "vorher", "Der erste"))
        for day in range(1, 30):
            self.later = day * 86400
            self.store.change_settings({"kanalname": f"Tag {day}"})
            self.operator.daily()
        points = self.operator.saves()
        self.assertEqual((len(points), sum(item["art"] == "hand" for item in points), points[-1]["name"]), (operator_api.SAVES_KEEP, operator_api.SAVES_KEEP - 1, "Der erste"))

    async def test_save_points_and_history_from_before_an_update(self):
        """Since then a field was added and another one is gone. Everything has to work afterwards, for every page and for the chat bot."""
        discord = next(item for item in self.store.commands() if item["name"] == "discord")
        link = self.store.save_link({"name": "shop", "url": "shop.example"})
        await self.call("DELETE", f"/api/social/links/{link['id']}", None, who=self.friend)
        deleted = await self.last()
        point = (await self.act("speichern", name="Von früher"))["id"]
        saved = json.loads(self.operator.rows("SELECT inhalt FROM operator_speicher WHERE id=?", point)[0]["inhalt"])
        for data, _ in saved["commands"].values():
            data.pop("aliases"), data.pop("platforms"), data.update(frueher=1)
        saved["settings"].pop("aufgaben"), saved["settings"]["schutz"]["links"].pop("stufen"), saved["settings"].update(gibt_es_nicht_mehr=1)
        self.operator.write("UPDATE operator_speicher SET inhalt=? WHERE id=?", json.dumps(saved), point)
        old = json.loads(self.operator.rows("SELECT daten FROM operator_verlauf WHERE id=?", deleted["id"])[0]["daten"])
        old[0]["vorher"].pop("words"), old[0]["vorher"].pop("main")
        self.operator.write("UPDATE operator_verlauf SET daten=? WHERE id=?", json.dumps(old), deleted["id"])
        self.store.change_settings({"kanalname": "Neu"})
        await self.act("laden", id=point)
        await self.act("rueckgaengig", ids=[deleted["id"]])
        state = await self.get("/api/social/state")
        self.assertEqual({tuple(sorted(item)) for item in state["commands"]}, {tuple(sorted(discord))})
        self.assertEqual({key: value for key, value in state["links"][0].items()}, link)
        self.assertEqual(state["settings"], schema.DEFAULT_SETTINGS)
        await self.post("/api/social/commands", CARD, expect=201)
        await self.post("/api/social/links", {"name": "neu", "url": "neu.example", "main": True}, expect=201)

    async def test_emergency_stop_does_not_get_into_save_points(self):
        await self.call("PATCH", "/api/social/settings", {"aktiv": False}, who=self.friend)
        off = (await self.act("speichern", name="Aus"))["id"]
        await self.call("PATCH", "/api/social/settings", {"aktiv": True}, who=self.friend)
        switched_on = await self.last()
        await self.act("notaus")
        during = (await self.act("speichern", name="Während dem Not-Aus"))["id"]
        self.assertEqual((await self.act("laden", id=off, vorschau=True))["anzahl"], 1)
        await self.act("laden", id=off)
        await self.act("notaus_ende")
        self.assertFalse(self.store.settings()["aktiv"])  # That is what the save point says.
        await self.act("laden", id=during)
        self.assertTrue(self.store.settings()["aktiv"])  # Silent was only for now.
        await self.act("notaus")
        await self.act("rueckgaengig", ids=[switched_on["id"]])
        self.assertFalse(self.store.settings()["aktiv"])
        await self.act("notaus_ende")
        self.assertFalse(self.store.settings()["aktiv"])


if __name__ == "__main__":
    unittest.main()
