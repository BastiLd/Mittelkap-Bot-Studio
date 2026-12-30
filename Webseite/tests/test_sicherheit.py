"""What strangers can try: guessing passwords, odd names in the public chat, private data in the public repository."""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import aiohttp
from aiohttp.test_utils import TestClient, TestServer
from yarl import URL

from common import HEADERS, ORIGIN, PASSWORD, REPO, server

sys.path.insert(0, str(REPO / "Allgemein"))
from social import schema  # noqa: E402
from social.core import ChatMessage, StreamInfo  # noqa: E402
from social.engine import Engine  # noqa: E402
from social.store import SocialStore, readable, shown_name  # noqa: E402
import social_api  # noqa: E402


class PasswordGuessingTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.app = server.create_app(Path(self.temp.name) / "control.sqlite", public_url=ORIGIN, setup_key="")
        self.client = TestClient(TestServer(self.app), cookie_jar=aiohttp.CookieJar(unsafe=True))
        await self.client.start_server()
        response = await self.client.post("/api/setup", headers=HEADERS, json={"password": PASSWORD})
        self.csrf = (await response.json())["csrf"]

    async def asyncTearDown(self):
        await self.client.close()
        self.temp.cleanup()

    async def post(self, path, data):
        return await self.client.post(path, json=data, headers={**HEADERS, "X-CSRF-Token": self.csrf})

    async def test_unknown_names_cost_the_same_work_as_known_ones(self):
        """Otherwise the waiting time tells which accounts exist."""
        bus = self.app["bus"]
        bus.auth.create_user(bus.auth.get("owner"), username="gesperrt", display_name="G", record=server.password_record(PASSWORD), permissions=[], enabled=False)
        with patch.object(server, "password_matches", wraps=server.password_matches) as work:
            for name in ("basti", "niemand", "gesperrt"):
                self.assertEqual((await self.post("/api/login", {"username": name, "password": "falsches-passwort"})).status, 401)
            self.assertEqual((await self.post("/api/login", {"username": "gesperrt", "password": PASSWORD})).status, 401)
        self.assertEqual(work.call_count, 4)
        self.assertTrue(all(call.args[1] for call in work.call_args_list))

    async def test_own_password_cannot_be_guessed_without_end(self):
        statuses = [(await self.post("/api/password", {"current_password": f"geraten-{n}-geraten", "password": PASSWORD + "2"})).status for n in range(7)]
        self.assertEqual(statuses, [403] * 5 + [429] * 2)
        # Signing in has a counter of its own.
        self.assertEqual((await self.post("/api/login", {"password": PASSWORD})).status, 200)

    async def test_setup_does_no_password_work_once_there_is_an_owner(self):
        with patch.object(server, "password_record") as work:
            response = await self.post("/api/setup", {"password": PASSWORD})
        self.assertEqual(response.status, 409)
        work.assert_not_called()


class AddressTests(unittest.IsolatedAsyncioTestCase):
    async def test_impossible_file_names_end_quietly(self):
        with tempfile.TemporaryDirectory() as folder:
            client = TestClient(TestServer(server.create_app(Path(folder) / "control.sqlite", public_url=ORIGIN, setup_key="")))
            await client.start_server()
            try:
                with self.assertNoLogs("aiohttp", "WARNING"):
                    for name in ("a" * 300, "a/" * 2000, "x%00", "%C3%A4" * 200):
                        response = await client.get(URL("/static/" + name, encoded=True), headers=HEADERS)
                        self.assertEqual(response.status, 404)
                        self.assertIn("gibt es nicht", (await response.json())["error"])
            finally:
                await client.close()


class StrangeNameTests(unittest.TestCase):
    NAMES = {"Ma\u00adx": "Max", "Tr\u200boll": "Troll", "\u202eevil": "evil", "Z" + "\u0300" * 60 + "a": "Z\u0300\u0300\u0300a", "\u3164\u2800": "Ohne Namen 4711",
             "Ben\u3164": "Ben", "Zoë": "Zoë", "Ali\u200cReza": "Ali\u200cReza", "日本": "日本", "Tag\U000e0041": "Tag"}

    def test_names_stay_readable(self):
        for name, wanted in self.NAMES.items():
            self.assertEqual(shown_name(name, "UC4711"), wanted)
        self.assertEqual(readable("1\ufe0f\u20e3 👨\u200d👩\u200d👧 ❤\ufe0f"), "1\ufe0f\u20e3 👨\u200d👩\u200d👧 ❤\ufe0f")

    def test_everybody_shown_on_the_page_can_be_paused_from_there(self):
        for name in self.NAMES:
            store = SocialStore(":memory:")
            engine = Engine(store)
            engine.handle(ChatMessage("youtube", "1", "UC4711", name, "hallo"), StreamInfo(live=True))
            shown = social_api.INVISIBLE.sub("", store.chat()[-1]["name"])  # The website removes these from every request.
            actions = engine.web_action("pause", {"platform": "youtube", "name": shown, "seconds": 60}, "Basti")
            self.assertEqual((actions[0].kind, actions[0].user_id), ("pause", "UC4711"), ascii(name))
            self.assertEqual(store.running_pauses()[0]["name"], shown_name(store.chat()[0]["name"]))
            store.close()

    def test_every_place_with_a_name_or_text_is_covered(self):
        store, bad = SocialStore(":memory:"), "A\u202e" + "\u0300" * 50
        giveaway = store.start_giveaway({"prize": "x"})
        store.saw("youtube", "1", bad)
        store.set_regular("youtube", "1", True)
        store.enter_giveaway(giveaway["id"], "youtube", "1", bad)
        store.add_pause("youtube", "1", bad, 5, "", "Automatik")
        store.add_chat("youtube", "1", bad, "alle", bad)
        store.log("youtube", "schutz", bad, user=bad)
        found = [store.regulars()[0]["name"], store.entries(giveaway["id"])[0]["name"], store.pauses()[0]["name"],
                 store.chat()[0]["name"], store.chat()[0]["text"], store.logs()[0]["text"], store.logs()[0]["user"]]
        self.assertEqual({len(text) for text in found}, {4}, [ascii(text) for text in found])
        store.close()


class PublicRepositoryTests(unittest.TestCase):
    def test_private_data_is_found_before_it_is_published(self):
        import export_repository
        letters = "abcdefghijklmnopqrstuvwxyz0123"
        bad = {"Chatbot/a.json": '{"client_' + 'secret": "' + letters + '"}', "Chatbot/b.json": '{"refresh_' + 'token": "' + letters + '"}',
               "Chatbot/c.md": ".".join(("100", "101", "102", "103")), "Chatbot/d.md": ".".join(("172", "20", "1", "2")), "Chatbot/e.py": "GOCSPX" + "-" + letters}
        report = export_repository.scan({name: text.encode() for name, text in bad.items()})
        self.assertEqual({entry["path"] for entry in report["potential_secrets"]}, set(bad))
        report = export_repository.scan({"Chatbot/social-zugang.json": b"{}", "Chatbot/gut.md": b"100.10.2.3 172.15.1.1 GOCSPX-..."})
        self.assertEqual((report["blocked_paths"], report["potential_secrets"]), (["Chatbot/social-zugang.json"], []))

    def test_account_names_come_from_the_private_configuration(self):
        import export_repository
        config = {"creator_name": "Beispielheld", "sources": [{"account": "@heldenkanal"}, {"account": None}, "x"], "links": {"twitch": "https://twitch.tv/HeldLive/?a=1", "leer": ""}}
        self.assertEqual(set(export_repository.local_handles(config)), {"Beispielheld", "heldenkanal", "HeldLive"})
        self.assertEqual(export_repository.local_handles({"creator_name": "Mittelkap", "links": None, "sources": None}), [])


if __name__ == "__main__":
    unittest.main()
