"""YouTube connector against the made-up YouTube of fake_youtube.py. No internet, made-up time.

Start from the repository root:  python -m unittest discover -s Chatbot/tests -p "test_youtube.py"
"""
from __future__ import annotations

import asyncio
import json
import logging
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
for folder in (HERE, HERE.parent):
    sys.path.insert(0, str(folder))

from fake_youtube import CLIENT_ID, CLIENT_SECRET, FakeClock, FakeYouTube, iso  # noqa: E402
from social import youtube  # noqa: E402
from social.core import Action  # noqa: E402
from social.engine import Engine  # noqa: E402
from social.store import SocialStore  # noqa: E402
from social.vault import Vault  # noqa: E402
from social.worker import Worker  # noqa: E402
from social.youtube import Budget, JsonPieces, YouTubeConnector, YouTubeError, shorten, units  # noqa: E402

KANAL, JARVIS, ULTRON = "youtube:kanal", "youtube:jarvis", "youtube:ultron"
LOOK, STREAM = ("GET", "liveChat/messages"), ("GET", "liveChat/messages/stream")


def at(text):
    return datetime.fromisoformat(text).timestamp()


class Small(unittest.TestCase):
    def test_stream_in_any_pieces(self):
        pages = [{"items": [{"text": "Grüße } ] , { \" \\ 😀"}], "n": 1}, {"items": [], "n": 2}, {"n": 3}]
        raw = ("[" + json.dumps(pages[0], ensure_ascii=False, indent=2) + "\r\n," + json.dumps(pages[1]) + "\r\n,\r\n" + json.dumps(pages[2]) + "]").encode()
        for size in (1, 2, 3, 7, 50, 5000):
            parser, found = JsonPieces(), []
            for start in range(0, len(raw), size):
                found += parser.feed(raw[start:start + size])
            self.assertEqual(found, pages, size)
        parser = JsonPieces()
        self.assertEqual(parser.feed(raw[:-10])[:1], pages[:1], "Ein fertiger Teil kommt sofort an.")
        self.assertEqual(JsonPieces().feed(b"<html>Fehler {}</html>"), [])

    def test_shorten(self):
        self.assertEqual(shorten("kurz"), "kurz")
        self.assertEqual(shorten("a" * 200), "a" * 200)
        long = "Hier ist mein Link " * 9 + "https://beispiel.de/" + "x" * 60
        self.assertLessEqual(units(shorten(long)), 200)
        self.assertNotIn("https://", shorten(long), "Ein halber Link ist schlimmer als keiner.")
        self.assertEqual(units(shorten("😀" * 150)), 199)
        self.assertEqual(units(shorten("x" * 300)), 200)

    def test_error_shapes(self):
        body = {"error": {"code": 403, "message": "geheim", "errors": [{"reason": "liveChatEnded"}], "status": "PERMISSION_DENIED"}}
        for shape in (body, [body]):
            error = YouTubeError.read(403, shape)
            self.assertTrue(error.has("liveChatEnded"))
            self.assertNotIn("geheim", str(error))
        self.assertTrue(YouTubeError.read(400, {"error": {"details": [{"reason": "INVALID_REQUEST_METADATA"}]}}).has("invalidRequestMetadata"))
        day = {"error": {"status": "RESOURCE_EXHAUSTED", "details": [{"reason": "RATE_LIMIT_EXCEEDED", "metadata": {"quota_limit": "defaultPerDayPerProject"}}]}}
        self.assertTrue(YouTubeError.read(429, day).has("quotaExceeded"))
        for odd in ([], {}, None, "x", {"error": "invalid"}, {"error": {"errors": None}}):
            self.assertFalse(YouTubeError.read(500, odd).has("quotaExceeded"))


class BudgetTest(unittest.TestCase):
    def setUp(self):
        self.clock = FakeClock("2026-12-30T20:00:00+01:00")
        self.store = SocialStore(":memory:", clock=self.clock)
        self.addCleanup(self.store.close)
        self.budget = Budget(self.store, self.clock)

    def test_day_starts_at_midnight_in_california(self):
        self.budget.spend(300)
        self.assertEqual(self.budget.back_at(), "9 Uhr")
        self.clock.now = at("2026-12-31T08:59:59+01:00")
        self.assertEqual(self.budget.left(), 9700)
        self.clock.now = at("2026-12-31T09:00:01+01:00")
        self.assertEqual(self.budget.left(), 10_000)
        for moment, back in (("2027-03-14T00:30:00-08:00", "8 Uhr"), ("2027-03-20T12:00:00+01:00", "8 Uhr"), ("2027-07-01T12:00:00+02:00", "9 Uhr"), ("2027-11-07T00:10:00-07:00", "9 Uhr")):
            self.clock.now = at(moment)
            self.assertEqual(self.budget.back_at(), back, moment)
            self.assertLessEqual(self.budget.next_reset - self.clock.now, 25 * 3600)

    def test_survives_a_restart(self):
        self.budget.spend(1234)
        self.budget.watched(3600)
        self.budget.spend(1)
        again = Budget(self.store, self.clock)
        self.assertEqual((again.left(), again.day["live"]), (8765, 3600))
        again.exhausted()
        self.assertEqual(Budget(self.store, self.clock).left(), 0)

    def test_own_limit(self):
        for value, limit in ((50_000, 50_000), (0, 10_000), ("viel", 10_000), (True, 10_000), (None, 10_000), (2000.0, 2000)):
            self.store.set_meta("youtube_kontingent", value)
            self.assertEqual(self.budget.limit(), limit)
        self.store.set_meta("youtube_kontingent", 1_000_000)
        self.assertEqual(self.budget.pace(), youtube.FASTEST)

    def test_floors(self):
        self.budget.spend(9000)
        self.assertIsNotNone(self.budget.pace())
        self.budget.spend(200)
        self.assertIsNone(self.budget.pace(), "Lesen hört auf, der Rest ist zum Schreiben da.")
        self.assertTrue(self.budget.allows(20, youtube.FLOOR_SAY))
        self.budget.spend(400)
        self.assertFalse(self.budget.allows(20, youtube.FLOOR_SAY))
        self.assertTrue(self.budget.allows(200), "Pausen von Hand gehen bis zuletzt.")

    def test_learns_when_youtube_counts_more_than_we_do(self):
        self.budget.spend(6000)
        self.budget.exhausted()
        self.assertEqual(self.budget.day["grenze"], 0, "Am ersten Tag haben wir vielleicht nicht alles gezählt.")
        self.clock.now += 86400
        normal = self.budget.pace()
        self.budget.spend(6000)
        self.budget.exhausted()
        self.assertEqual(self.budget.left(), 0)
        self.clock.now += 86400
        self.assertEqual(self.budget.left(), 10_000)
        self.assertGreater(self.budget.pace(), normal * 1.5, "Danach wird vorsichtiger geplant.")
        self.assertLess(self.budget.pace(), 60)
        self.budget.spend(6700)
        self.assertEqual(self.budget.day["grenze"], 0, "Es geht doch mehr, also wieder normal planen.")

    def live(self, hours, *, writing=0, start="2026-12-30T20:00:00+01:00", idle=0):
        """A stream without a server. -> seconds between two looks, one entry per look"""
        self.clock.now = at(start)
        self.budget.spend(idle)
        gaps, end, written = [], self.clock.now + hours * 3600, 0
        begin = self.clock.now
        while self.clock.now < end:
            gap = self.budget.pace()
            if gap is None:
                gaps.append(None)
                gap = 120
            else:
                gaps.append(gap)
                self.budget.spend(5)
            due = writing * (self.clock.now - begin) / 3600
            while written + 20 <= due and self.budget.allows(20, youtube.FLOOR_SAY):
                self.budget.spend(20, writing=True)
                written += 20
            self.budget.spend(gap / 120)
            self.budget.watched(gap)
            self.clock.now += gap
        return gaps

    def test_six_hours_with_different_amounts_of_writing(self):
        for messages, slowest in ((5, 22), (17, 22), (25, 28), (45, 91)):
            with self.subTest(messages_per_hour=messages):
                self.budget.day.update(benutzt=0, geschrieben=0, live=0)
                gaps = self.live(6, writing=messages * 20, idle=440)
                self.assertNotIn(None, gaps)
                self.assertLess(max(gaps), slowest)

    def test_a_flood_does_not_cost_the_whole_day(self):
        automatic, by_hand = Action("say", "youtube", actor="Automatik"), Action("pause", "youtube", actor="Mia")
        written = sum(20 for _ in range(1000) if not self.budget.flooded(automatic, 20))
        self.assertEqual(written, 1500)
        self.assertFalse(self.budget.flooded(by_hand, 200))
        self.clock.now += 3601
        self.assertFalse(self.budget.flooded(automatic, 20))
        self.budget.watched(3600)
        self.budget.spend(written + 900, writing=True)
        self.assertLess(self.budget.pace(), 43, "Nach einer Flut in der ersten Stunde wird weiter gelesen.")

    def test_long_day_slows_down_softly(self):
        gaps = self.live(12, writing=250, idle=440)
        usable = [g for g in gaps if g]
        self.assertTrue(all(b < a * 1.3 for a, b in zip(usable, usable[1:])), "Kein plötzlicher Sprung.")
        self.assertGreater(sum(usable), 8 * 3600, "Auch nach acht Stunden wird noch gelesen.")
        self.assertTrue(self.budget.allows(200), "Für eine Pause reicht es am Ende immer noch.")


class Case(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        loop = asyncio.get_running_loop()
        loop.set_debug(False)      # much faster
        loop.slow_callback_duration = 10
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.clock = FakeClock()
        self.store = SocialStore(self.folder / "social.sqlite", clock=self.clock)
        self.store.db.execute("PRAGMA synchronous=OFF")
        self.addCleanup(self.store.close)
        self.vault = Vault(self.folder / "zugang.json")
        self.vault.set_app("youtube", CLIENT_ID, CLIENT_SECRET)
        self.fake = await FakeYouTube(self.clock).__aenter__()
        self.addAsyncCleanup(self.fake.__aexit__)
        self.messages, self.pauses, self.bot = [], [], None
        self.logged = self.enterContext(self.assertLogs("chatbot.youtube", "DEBUG"))
        logging.getLogger("chatbot.youtube").debug("Start")

    async def asyncTearDown(self):
        if self.bot:
            await self.bot.stop()
        # Nothing private in the log or in the database, whatever the test did.
        lines = "\n".join(self.logged.output)
        self.store.db.commit()
        stored = b"".join(p.read_bytes() for p in self.folder.glob("social.sqlite*"))
        for secret in ("geheim", CLIENT_SECRET, "geraet-"):
            self.assertNotIn(secret, lines)
            self.assertNotIn(secret.encode(), stored)
        self.assertNotIn("streng privat", lines)
        self.assertNotIn("unerwarteter Fehler", lines)

    def make(self):
        self.bot = YouTubeConnector(self.store, self.vault, on_message=self.messages.append, on_pause_seen=lambda *v: self.pauses.append(v),
                                    clock=self.clock, sleep=self.clock.sleep, api=self.fake.api, auth=self.fake.auth)
        return self.bot

    async def signed_in(self, *slots):
        for slot in slots or (KANAL,):
            account = {"youtube:kanal": "streamer"}.get(slot) or slot.split(":")[1]
            self.vault.set_token(slot, self.fake.tokens_for(account))
        await self.make().start()
        await self.clock.quiet()
        return self.bot

    async def on_air(self, *slots, **live):
        self.fake.go_live(**live)
        bot = await self.signed_in(*slots)
        await self.clock.run(20)
        self.assertTrue(bot.stream.live and bot.connected)
        return bot

    def row(self, slot=KANAL):
        return self.store.connection(slot)

    async def later(self, days):
        """Skip whole days without playing every single minute."""
        self.clock.now += days * 86400 - 200
        await self.clock.run(200)

    async def do(self, kind, persona="jarvis", seconds=0, sleepers=0, **values):
        """Carry out one action; time only passes if the connector waits."""
        task = asyncio.ensure_future(self.bot.attempt(Action(kind, "youtube", persona, seconds=seconds, **values)))
        for _ in range(3000):
            if task.done():
                break
            await asyncio.sleep(.001)
            if sleepers and len(self.clock.sleepers) > 1:
                await self.clock.run(1)
        return await task


class SigningIn(Case):
    async def start_login(self, slot=KANAL):
        await self.make().start()
        await self.clock.quiet()
        self.clock.actors = 2
        self.login = asyncio.ensure_future(self.bot.connect(slot))
        await self.clock.quiet()

    async def finish(self, seconds=20):
        self.clock.actors = 1
        for _ in range(seconds):
            await self.clock.run(1)
            await asyncio.sleep(.002)
            if self.login.done():
                break
        result = await asyncio.wait_for(self.login, 3)
        await self.clock.quiet()
        return result

    async def test_with_a_code(self):
        await self.start_login()
        row = self.row()
        self.assertEqual(row["status"], "wartet")
        self.assertRegex(row["details"]["user_code"], r"^WWWW-\d{4}$")
        self.assertEqual(row["details"]["verification_url"], "https://www.google.com/device")
        self.assertEqual(row["details"]["expires"], self.clock() + 1800)
        await self.clock.run(30)
        self.assertEqual(self.row()["status"], "wartet")
        self.fake.answer("streamer")
        self.assertTrue(await self.finish())
        row = self.row()
        self.assertEqual((row["status"], row["account_id"], row["account_name"], row["message"], row["details"]), ("verbunden", "UCstreamer", "Beispielkanal", "", {}))
        self.assertEqual(self.vault.token(KANAL)["account_id"], "UCstreamer")
        self.assertFalse(self.bot.connected, "Ohne Stream gibt es keinen Chat.")
        self.fake.go_live()
        await self.clock.run(100)
        self.assertTrue(self.bot.connected)

    async def test_second_click_keeps_the_code(self):
        await self.start_login()
        code = self.row()["details"]["user_code"]
        second = asyncio.ensure_future(self.bot.connect(KANAL))
        await asyncio.sleep(.02)
        self.assertEqual(self.row()["details"]["user_code"], code)
        self.fake.answer("streamer")
        self.assertTrue(await self.finish())
        self.assertTrue(await second)

    async def test_too_many_questions_slow_down(self):
        self.fake.interval = 5
        await self.start_login()
        next(iter(self.fake.codes.values()))["slow"] = self.clock() + 6
        await self.clock.run(25)
        self.assertEqual(self.row()["status"], "wartet")
        self.fake.answer("streamer")
        self.assertTrue(await self.finish(30))

    async def test_refused_and_expired(self):
        await self.start_login()
        self.fake.answer("streamer", yes=False)
        self.assertFalse(await self.finish())
        self.assertEqual(self.row()["status"], "fehler")
        self.assertIn("abgebrochen", self.row()["message"])
        self.clock.actors = 2
        self.login = asyncio.ensure_future(self.bot.connect(KANAL))
        await self.clock.quiet()
        await self.clock.run(1790)
        self.assertEqual(self.row()["status"], "wartet")
        self.assertFalse(await self.finish())
        self.assertIn("abgelaufen", self.row()["message"])

    async def test_missing_or_wrong_keys(self):
        await self.make().start()
        self.vault.set_app("youtube", CLIENT_ID, "GOCSPX-falsch")
        self.clock.actors = 2
        self.login = asyncio.ensure_future(self.bot.connect(KANAL))
        await self.clock.quiet()
        self.assertFalse(await self.finish())
        self.assertIn("TVs and Limited Input devices", self.row()["message"])
        self.vault.set_app("youtube", "falsch.apps.googleusercontent.com", "GOCSPX-falsch")
        self.assertFalse(await self.bot.connect(KANAL))
        self.vault.set_app("youtube", "leer.apps.googleusercontent.com", None)
        self.assertFalse(await self.bot.connect(KANAL))
        self.assertIn("Trag zuerst", self.row()["message"])
        with self.assertRaises(ValueError):
            await self.bot.connect("twitch:kanal")

    async def test_api_not_switched_on_yet_heals_by_itself(self):
        self.fake.api_on = False
        await self.start_login()
        self.fake.answer("streamer")
        self.assertTrue(await self.finish())
        self.assertEqual(self.row()["status"], "fehler")
        self.assertIn("YouTube Data API v3", self.row()["message"])
        self.fake.api_on = True
        await self.clock.run(130)
        self.assertEqual((self.row()["status"], self.row()["account_name"]), ("verbunden", "Beispielkanal"))
        self.assertEqual(self.vault.token(KANAL)["account_name"], "Beispielkanal")

    async def test_account_without_channel_or_without_consent(self):
        self.fake.people["leer"] = None
        real = self.fake.tokens_for
        self.fake.tokens_for = lambda who: real(who) if self.fake.people[who] else self._empty_tokens(who)
        await self.start_login()
        self.fake.answer("leer")
        self.assertFalse(await self.finish())
        self.assertIn("keinen YouTube-Kanal", self.row()["message"])
        self.assertEqual(self.vault.token(KANAL), {})
        self.assertEqual(self.fake.revoked, ["leer"])
        self.fake.scope = "openid"
        self.clock.actors = 2
        self.login = asyncio.ensure_future(self.bot.connect(KANAL))
        await self.clock.quiet()
        self.fake.answer("streamer")
        self.assertFalse(await self.finish())
        self.assertIn("Erlaubnis", self.row()["message"])

    def _empty_tokens(self, who):
        self.fake.access["ya29.geheim-leer"], self.fake.refresh["1//geheim-leer"] = (who, self.clock() + 3600), who
        return {"access_token": "ya29.geheim-leer", "refresh_token": "1//geheim-leer"}

    async def test_a_missed_code_keeps_the_old_sign_in(self):
        bot = await self.signed_in()
        self.clock.actors = 2
        self.login = asyncio.ensure_future(bot.connect(KANAL))
        await self.clock.quiet()
        self.assertEqual(self.row()["status"], "wartet")
        self.fake.answer("streamer", yes=False)
        self.assertFalse(await self.finish())
        self.assertEqual(self.row()["status"], "verbunden")
        self.assertIn("alte Verbindung", self.row()["message"])
        self.assertEqual(self.fake.revoked, [])
        await self.clock.run(2000)
        self.assertEqual(self.row()["message"], "")

    async def test_restart_while_a_code_is_shown(self):
        await self.start_login()
        await self.bot.stop()
        self.login.cancel()
        self.clock.actors = 1
        await self.make().start()
        await self.clock.quiet()
        self.assertEqual(self.row()["status"], "getrennt")
        self.assertIn("noch einmal", self.row()["message"])

    async def test_bot_slot_with_the_channels_own_account(self):
        bot = await self.on_air()
        self.clock.actors = 2
        self.login = asyncio.ensure_future(bot.connect(JARVIS))
        await self.clock.quiet()
        self.fake.answer("streamer")
        self.assertTrue(await self.finish())
        self.assertIn("eigener Kanal", self.row(JARVIS)["message"])
        self.assertEqual(await self.do("say", text="Hallo"), (True, ""))
        self.assertEqual(self.fake.texts()[-1], "Jarvis: Hallo", "Sonst sieht es aus, als hätte der Streamer das geschrieben.")

    async def test_disconnect(self):
        bot = await self.signed_in(KANAL, JARVIS)
        self.vault.set_token(ULTRON, self.fake.tokens_for("jarvis"))
        await bot._load(ULTRON)
        await bot.disconnect(ULTRON)
        self.assertEqual(self.fake.revoked, [], "Das würde auch Jarvis abmelden.")
        await bot.disconnect(JARVIS)
        self.assertEqual(self.fake.revoked, ["jarvis"])
        await bot.disconnect(KANAL)
        self.assertEqual(self.fake.revoked, ["jarvis", "streamer"])
        for slot in (KANAL, JARVIS, ULTRON):
            row = self.row(slot)
            self.assertEqual((row["status"], row["account_id"], row["account_name"]), ("getrennt", "", ""))
            self.assertEqual(self.vault.token(slot), {})
        self.assertEqual((await self.do("say", text="x"))[0], False)

    async def test_disconnected_by_the_website_while_running(self):
        bot = await self.signed_in()
        self.vault.remove_token(KANAL)
        self.store.set_connection(KANAL, "getrennt", account_id="", account_name="")
        await self.clock.run(3700)
        self.assertEqual(self.vault.token(KANAL), {}, "Ein gelöschter Zugang darf nicht wieder auftauchen.")
        self.assertEqual(self.row()["status"], "getrennt")
        self.assertEqual(bot.accounts, {})


class Reading(Case):
    async def test_history_levels_and_names(self):
        self.fake.go_live()
        self.fake.write("@Alt", "!discord", when=self.clock() - 3600)
        self.fake.write("@Auchalt", "!discord", when=self.clock() - 5)
        await self.signed_in()
        await self.clock.run(5)
        self.assertEqual(self.messages, [], "Was vor dem Start geschrieben wurde, ist schon beantwortet.")
        self.fake.write("@Max", "  Grüße 😀 :face-blue-smiling: um 12:30:45  ")
        self.fake.write("@Mia", "Hallo", member=True)
        self.fake.write("@Moderator", "Hallo", person="UCmod")
        self.fake.write("@beispielkanal", "Jarvis: das habe ich selbst getippt", person="UCstreamer")
        self.fake.write("@Reich", "Danke für den Stream", kind="superChatEvent")
        self.fake.write("@Treu", "Drei Monate!", kind="memberMilestoneChatEvent", member=True)
        self.fake.write("@Neu", "", kind="newSponsorEvent")
        self.fake.write("@Leer", "", kind="superChatEvent")
        await self.clock.run(20)
        self.assertEqual([(m.name, m.level, m.own_bot) for m in self.messages],
                         [("Max", "alle", False), ("Mia", "abo", False), ("Moderator", "mod", False), ("beispielkanal", "besitzer", False), ("Reich", "alle", False), ("Treu", "abo", False)])
        first = self.messages[0]
        self.assertEqual((first.text, first.emotes, first.user_id, first.platform), ("Grüße 😀 :face-blue-smiling: um 12:30:45", 1, "UCmax", "youtube"))
        self.assertAlmostEqual(first.created, self.clock() - 20, delta=3)

    async def test_messages_arrive_while_the_stream_is_open(self):
        await self.on_air()
        for second in range(60):
            self.clock.at(self.clock() + second, lambda n=second: self.fake.write("@Max", f"Nachricht {n}"))
        await self.clock.run(90)
        self.assertEqual([m.text for m in self.messages], [f"Nachricht {n}" for n in range(60)])
        opens = self.fake.asked(*STREAM)
        self.assertLessEqual(len(opens), 8)
        self.assertEqual(self.fake.asked(*LOOK), [])

    async def test_finds_the_stream_and_its_details(self):
        bot = await self.signed_in()
        self.assertEqual((self.row()["status"], bot.stream.live, bot.stream.channel), ("verbunden", False, "Beispielkanal"))
        await self.clock.run(3600)
        self.assertLessEqual(self.fake.used, 50, "Warten kostet fast nichts.")  # 40 for running streams, 7 for planned ones
        self.fake.go_live("Wir bauen", viewers=34)
        self.clock.at(self.clock() + 1, lambda: self.fake.write("@Max", "Bin da"))
        await self.clock.run(100)
        self.assertEqual((bot.stream.live, bot.stream.title, bot.stream.game, bot.stream.viewers), (True, "Wir bauen", "Gaming", 34))
        self.assertEqual([m.text for m in self.messages], ["Bin da"], "Auch die Zeit bis zum Finden zählt.")
        self.fake.live["title"] = "Jetzt anders"
        await self.clock.run(130)
        self.assertEqual(bot.stream.title, "Jetzt anders")
        self.fake.end_live()
        await self.clock.run(20)
        self.assertFalse(bot.stream.live)
        self.assertTrue(bot.connected, "Das Ende muss einmal zu sehen sein, damit der nächste Stream wieder angesagt wird.")
        await self.clock.run(40)
        self.assertFalse(bot.connected)
        self.fake.go_live("Zweite Runde", video="video2", chat="chat2")
        await self.clock.run(100)
        self.assertEqual(bot.stream.title, "Zweite Runde")
        self.fake.write("@Max", "Wieder da")
        await self.clock.run(20)
        self.assertEqual(self.messages[-1].text, "Wieder da")

    async def test_falls_back_to_the_simple_way(self):
        self.fake.streams = False
        await self.on_air()
        for second in range(0, 120, 7):
            self.clock.at(self.clock() + second, lambda n=second: self.fake.write("@Max", f"Nachricht {n}"))
        await self.clock.run(150)
        self.assertEqual(len(self.messages), 18)
        self.assertEqual(len(self.fake.asked(*STREAM)), 1)
        self.assertNotIn("abgelehnt", "\n".join(self.logged.output))

    async def test_silent_streams_do_not_burn_the_budget(self):
        self.fake.quiet_stream = True
        await self.on_air()
        self.fake.write("@Max", "Hört mich jemand?")
        await self.clock.run(200)
        self.assertEqual([m.text for m in self.messages], ["Hört mich jemand?"])
        self.assertEqual(len(self.fake.asked(*STREAM)), 3)
        self.fake.quiet_stream = False
        await self.clock.run(1000)
        self.assertGreater(len(self.fake.asked(*STREAM)), 4, "Später wird es noch einmal versucht.")

    async def test_unknown_position_starts_again_without_repeating(self):
        await self.on_air()
        self.fake.write("@Max", "eins")
        await self.clock.run(20)
        self.bot.chat.page = "kaputt"
        self.fake.write("@Max", "zwei")
        await self.clock.run(60)
        self.assertEqual([m.text for m in self.messages], ["eins", "zwei"])

    async def test_too_fast_and_broken_answers(self):
        await self.on_air()
        self.fake.trouble(*STREAM, (403, "rateLimitExceeded"), (500, "backendError"), (503, "backendError"))
        self.fake.write("@Max", "eins")
        await self.clock.run(240)
        self.assertEqual([m.text for m in self.messages], ["eins"])
        self.assertEqual(self.row()["message"], "")

    async def test_youtube_away_for_a_while(self):
        await self.on_air()
        self.fake.away = True
        for _ in range(60):
            await self.clock.run(5)
        self.assertEqual(self.row()["message"], "YouTube antwortet gerade nicht. Ich versuche es weiter.")
        self.assertFalse(self.bot.connected)
        self.assertEqual(await self.do("say", text="x"), (False, "YouTube antwortet gerade nicht."))
        self.fake.away = False
        self.fake.write("@Max", "wieder da")
        await self.clock.run(150)
        self.assertEqual([m.text for m in self.messages], ["wieder da"])
        self.assertEqual(self.row()["message"], "")

    async def test_chat_switched_off(self):
        self.fake.go_live(chat_on=False)
        bot = await self.signed_in()
        await self.clock.run(10)
        self.assertIn("Live-Chat ausgeschaltet", self.row()["message"])
        self.assertFalse(bot.connected)
        self.fake.live["chat_on"] = True
        await self.clock.run(100)
        self.assertEqual((self.row()["message"], bot.connected), ("", True))

    async def test_channel_may_not_stream_yet(self):
        self.fake.trouble("GET", "liveBroadcasts", (403, "liveStreamingNotEnabled"))
        await self.signed_in()
        await self.clock.run(10)
        self.assertEqual(self.row()["status"], "fehler")
        self.assertIn("youtube.com/features", self.row()["message"])
        await self.clock.run(500)
        self.assertEqual(len(self.fake.asked("GET", "liveBroadcasts")), 1)
        await self.clock.run(200)
        self.assertEqual(self.row()["status"], "verbunden")

    async def test_the_answer_itself_says_that_the_stream_is_over(self):
        await self.on_air()
        self.fake.streams = False
        real = self.fake.page
        self.fake.page = lambda token: {**real(token), "offlineAt": iso(self.clock())}
        self.fake.write("@Max", "Tschüss")
        await self.clock.run(50)
        self.assertEqual([m.text for m in self.messages], ["Tschüss"], "Die letzten Nachrichten kommen noch an.")
        self.assertFalse(self.bot.stream.live)

    async def test_disconnect_while_a_stream_is_open(self):
        await self.on_air()
        self.fake.stream_real = .5
        waiting = asyncio.ensure_future(self.clock.run(25))
        while self.clock.sleepers:
            await asyncio.sleep(.001)
        self.fake.write("@Max", "davor")
        while not self.messages:
            await asyncio.sleep(.001)
        await self.bot.disconnect(KANAL)
        self.fake.write("@Max", "danach")
        await waiting
        self.assertEqual([m.text for m in self.messages], ["davor"])
        self.assertEqual((self.row()["status"], self.bot.stream.live, self.bot.connected), ("getrennt", False, False))

    async def test_a_mistake_in_one_message_does_not_stop_the_rest(self):
        await self.on_air()
        got = []

        def odd(message):
            got.append(message.text)
            if message.text == "streng privat eins":
                raise RuntimeError(message.text)
        self.bot.on_message = odd
        self.fake.write("@Max", "streng privat eins")
        self.fake.write("@Max", "zwei")
        await self.clock.run(20)
        self.assertEqual(got, ["streng privat eins", "zwei"])

    async def test_wrong_clock_of_this_computer(self):
        real = self.clock.now
        await self.on_air()
        self.assertEqual(self.bot.offset, 0)
        from email.utils import formatdate
        self.bot._compare_clocks(formatdate(real + 900, usegmt=True))
        self.assertGreater(self.bot.offset, 800, "Google geht vor: Neue Nachrichten sehen sonst alt oder falsch aus.")


class Writing(Case):
    async def test_name_in_front(self):
        await self.on_air()
        self.assertEqual(await self.do("say", text="Hier ist der Link: https://beispiel.de"), (True, ""))
        self.assertEqual(await self.do("say", "ultron", text="Das reicht."), (True, ""))
        self.store.change_settings({"namen_zeigen": "nie"})
        await self.do("say", text="ohne Namen")
        self.assertEqual(self.fake.texts(), ["Jarvis: Hier ist der Link: https://beispiel.de", "Ultron: Das reicht.", "ohne Namen"])
        self.fake.write("@beispielkanal", "Das tippe ich selbst", person="UCstreamer")
        await self.clock.run(30)
        self.assertEqual([m.own_bot for m in self.messages], [True, True, True, False])

    async def test_own_accounts_for_the_bots(self):
        await self.on_air(KANAL, JARVIS)
        await self.do("say", text="Hallo")
        await self.do("say", "ultron", text="Stopp")
        self.assertEqual(self.fake.texts("UCjarvis"), ["Hallo", "Ultron: Stopp"])
        self.fake.write("@Max", "@jarvisbot schick mal den Link")
        await self.clock.run(30)
        self.assertEqual([m.own_bot for m in self.messages], [True, True, False])
        self.assertEqual(self.messages[-1].text, "@Jarvis schick mal den Link")
        self.store.change_settings({"namen_zeigen": "immer"})
        await self.do("say", text="Mit Namen")
        self.assertEqual(self.fake.texts()[-1], "Jarvis: Mit Namen")
        self.fake.trouble("POST", "liveChat/messages", (403, "forbidden"))
        self.store.change_settings({"namen_zeigen": "auto"})
        self.assertEqual(await self.do("say", text="Ersatz"), (True, ""))
        self.assertEqual(self.fake.texts("UCstreamer"), ["Jarvis: Ersatz"], "Darf das Bot-Konto nicht, schreibt der Kanal.")

    async def test_a_bot_that_is_off_does_not_lend_his_account(self):
        await self.on_air(KANAL, ULTRON)
        self.store.change_settings({"bots": {"youtube": {"ultron": False}, "twitch": {"jarvis": False}}})
        await self.do("say", text="Hallo")
        self.assertEqual((self.fake.texts("UCultron"), self.fake.texts("UCstreamer")), ([], ["Jarvis: Hallo"]))
        self.store.change_settings({"bots": {"youtube": {"ultron": True}}})
        await self.do("say", text="Wieder da")
        self.assertEqual(self.fake.texts("UCultron"), ["Jarvis: Wieder da"])

    async def test_trouble_with_a_bot_account_does_not_disturb_the_channel(self):
        self.vault.set_token(JARVIS, {**self.fake.tokens_for("jarvis"), "account_id": "", "account_name": ""})
        self.fake.trouble("GET", "channels", (403, "raetselhaft"))
        await self.on_air(KANAL)
        self.assertEqual(self.row(JARVIS)["status"], "fehler")
        self.fake.write("@Max", "Hallo")
        await self.clock.run(25)
        self.assertEqual([m.text for m in self.messages], ["Hallo"])
        await self.do("say", text="Hallo")
        self.assertEqual(self.fake.texts("UCstreamer"), ["Jarvis: Hallo"])
        await self.clock.run(700)
        self.assertEqual((self.row(JARVIS)["status"], self.row(JARVIS)["account_name"]), ("verbunden", "Jarvis Bot"))
        await self.do("say", text="Jetzt selbst")
        self.assertEqual(self.fake.texts("UCjarvis"), ["Jetzt selbst"])

    async def test_echo_before_the_answer_and_with_another_number(self):
        await self.on_air()
        self.fake.stream_real, self.fake.slow_insert, self.fake.other_ids = .4, .15, True
        waiting = asyncio.ensure_future(self.clock.run(20))
        while not self.fake.asked(*STREAM, since=self.clock.now - .001) or self.clock.sleepers:
            await asyncio.sleep(.002)
        self.assertEqual(await self.bot.attempt(Action("say", "youtube", "jarvis", text="Bin ich das?")), (True, ""))
        await waiting
        self.fake.stream_real = 0
        self.fake.write("@beispielkanal", "Jarvis: Bin ich das?", person="UCstreamer")
        await self.clock.run(30)
        self.assertEqual([(m.text, m.own_bot) for m in self.messages], [("Jarvis: Bin ich das?", True), ("Jarvis: Bin ich das?", False)])

    async def test_long_text_is_shortened(self):
        await self.on_air()
        self.assertEqual(await self.do("say", text="Wort " * 90), (True, ""))
        sent = self.fake.texts()[-1]
        self.assertLessEqual(units(sent), 200)
        self.assertTrue(sent.startswith("Jarvis: Wort") and sent.endswith("Wort…"))

    async def test_not_faster_than_allowed(self):
        await self.on_air()
        begin = self.clock()
        for number in range(23):
            self.assertEqual((await self.do("say", text=f"Text {number}", sleepers=1))[0], True)
        times = [c[0] for c in self.fake.asked("POST", "liveChat/messages")]
        self.assertEqual(len(times), 23)
        self.assertTrue(all(b - a >= 29 for a, b in zip(times, times[10:])), "Höchstens zehn in dreißig Sekunden.")
        self.assertLess(self.clock() - begin, 90)

    async def test_the_emergency_stop_also_stops_what_still_waits(self):
        await self.on_air()
        for number in range(10):
            await self.do("say", text=f"Text {number}")
        waiting = asyncio.ensure_future(self.bot.attempt(Action("say", "youtube", text="Zu spät")))  # Its turn comes in half a minute.
        await asyncio.sleep(.02)
        self.assertFalse(waiting.done())
        self.store.change_settings({"aktiv": False})
        await self.clock.run(35)
        self.assertEqual(await waiting, (False, "Jarvis wurde inzwischen ausgeschaltet."))
        self.assertEqual(await self.do("say", text="Vom Knopf", website=True), (True, ""))  # As before.
        self.assertEqual(self.fake.texts()[10:], ["Jarvis: Vom Knopf"])

    async def test_errors_in_plain_words(self):
        await self.on_air()
        send = ("POST", "liveChat/messages")
        self.fake.trouble(*send, (500, "MISSING_REQUIRED_FIELD"))
        self.assertEqual(await self.do("say", text="eins", sleepers=1), (True, ""), "Einmal wiederholen hilft.")
        self.fake.trouble(*send, (403, "rateLimitExceeded"))
        self.assertEqual(await self.do("say", text="zwei", sleepers=1), (True, ""))
        self.fake.trouble(*send, (400, "INVALID_REQUEST_METADATA"))
        worked, text = await self.do("say", text="drei")
        self.assertFalse(worked)
        self.assertIn("etwas anders", text)
        self.fake.trouble(*send, (403, "forbidden"))
        self.assertIn("nicht schreiben", (await self.do("say", text="vier"))[1])
        self.assertEqual(self.fake.texts(), ["Jarvis: eins", "Jarvis: zwei"])
        self.assertEqual((await self.do("say", text="  "))[0], False)
        self.assertEqual((await self.do("shoutout", user_name="x"))[0], False)

    async def test_without_a_stream(self):
        bot = await self.signed_in()
        await self.clock.run(15)
        worked, text = await self.do("say", text="Hallo")
        self.assertEqual((worked, text), (False, youtube.NOT_LIVE))
        before = len(self.fake.calls)
        await self.do("say", text="Hallo")
        self.assertEqual(len(self.fake.calls), before, "Nicht bei jeder Nachricht neu suchen.")
        self.fake.go_live()
        await self.clock.run(12)
        self.assertEqual(await self.do("say", text="Hallo"), (True, ""), "Gerade erst live: sofort nachsehen.")
        self.assertTrue(bot.connected)
        self.fake.end_live()
        self.assertEqual(await self.do("say", text="Hallo"), (False, youtube.NOT_LIVE))
        self.assertFalse(bot.stream.live)


class Moderating(Case):
    def pause_row(self, seconds):
        return self.store.add_pause("youtube", "UCmax", "Max", seconds, "Spam", "Automatik")

    async def test_pause(self):
        await self.on_air()
        row = self.pause_row(300)
        self.assertEqual(await self.do("pause", "ultron", 300, user_id="UCmax", user_name="Max", pause_id=row), (True, ""))
        self.assertEqual((self.fake.bans["UCmax"]["type"], self.fake.bans["UCmax"]["seconds"]), ("temporary", "300"))
        self.assertEqual(self.store.pauses()[0]["remote_id"], self.fake.bans["UCmax"]["id"])
        await self.clock.run(30)
        self.assertEqual(self.pauses, [], "Unsere eigene Pause kommt zurück und zählt nicht noch einmal.")
        self.fake.banned("UCmax", "@Max", 600, by="UCstreamer", by_name="@beispielkanal")
        self.fake.banned("UCmia", "@Mia", 60)
        self.fake.banned("UCweg", "@Weg")
        await self.clock.run(30)
        self.assertEqual(self.pauses, [("youtube", "UCmax", "Max", 600, "", "beispielkanal"), ("youtube", "UCmia", "Mia", 60, "", "Moderator"),
                                       ("youtube", "UCweg", "Weg", 0, "", "Moderator")])
        worked, text = await self.do("unpause", user_id="UCmax", user_name="Max", pause_id=row)
        self.assertFalse(worked)
        self.assertIn("nicht früher", text)

    async def test_longest_pause_is_one_day(self):
        await self.on_air()
        row = self.pause_row(14 * 86400)
        self.assertTrue((await self.do("pause", "ultron", 14 * 86400, user_id="UCmax", user_name="Max", pause_id=row))[0])
        self.assertEqual(self.fake.bans["UCmax"]["seconds"], "86400")
        self.assertAlmostEqual(self.store.running_pauses()[0]["ends"], self.clock() + 86400, delta=5)
        self.assertTrue((await self.do("pause", "ultron", 1, user_id="UCmia", user_name="Mia"))[0])
        self.assertEqual(self.fake.bans["UCmia"]["seconds"], "10")

    async def test_not_for_moderators(self):
        await self.on_air()
        self.assertIn("Moderator", (await self.do("pause", "ultron", 60, user_id="UCmod", user_name="Moderator"))[1])
        self.fake.write("@Moderator", "Ich bin Moderator", person="UCmod")
        await self.clock.run(20)
        before = self.fake.used
        self.assertFalse((await self.do("pause", "ultron", 60, user_id="UCmod", user_name="Moderator"))[0])
        self.assertFalse((await self.do("ban", "ultron", user_id="UCstreamer", user_name="Beispielkanal"))[0])
        self.assertFalse((await self.do("pause", "ultron", 60, user_name="Unbekannt"))[0])
        self.assertEqual(self.fake.used, before, "Was sicher nicht geht, soll keine 200 Punkte kosten.")

    async def test_ban_and_lift_it_after_a_restart(self):
        await self.on_air()
        self.assertEqual(await self.do("ban", "ultron", user_id="UCmax", user_name="Max"), (True, ""))
        self.assertEqual(self.fake.bans["UCmax"]["type"], "permanent")
        self.assertIn("schon gesperrt", (await self.do("ban", "ultron", user_id="UCmax", user_name="Max"))[1])
        await self.clock.run(30)
        self.assertEqual(self.pauses, [])
        await self.bot.stop()
        self.fake.end_live()
        await self.make().start()
        await self.clock.quiet()
        self.assertEqual(await self.do("unban", user_name="@max"), (True, ""), "Geht auch ohne Stream und nur mit dem Namen.")
        self.assertEqual(self.fake.bans, {})
        self.assertEqual(await self.do("unban", user_id="UCmax", user_name="Max"), (False, youtube.UNKNOWN_BAN))

    async def test_delete(self):
        await self.on_air()
        bad = self.fake.write("@Max", "Werbung")
        self.assertEqual(await self.do("delete", "ultron", message_id=bad, user_id="UCmax"), (True, ""))
        self.assertEqual(self.fake.items[-1]["snippet"]["type"], "tombstone")
        self.assertEqual(await self.do("delete", "ultron", message_id="LCC.weg"), (True, ""))
        own = self.fake.write("@Moderator", "Ich darf das", person="UCmod")
        worked, text = await self.do("delete", "ultron", message_id=own)
        self.assertEqual((worked, "Moderatoren" in text), (False, True))
        self.assertFalse((await self.do("delete", "ultron"))[0])


class Limits(Case):
    async def test_used_up(self):
        self.fake.quota = 60
        await self.on_air()
        await self.clock.run(300)
        self.assertEqual(self.row()["message"], "YouTube erlaubt heute keine Abfragen mehr. Ab 9 Uhr geht es von selbst weiter.")
        self.assertEqual((self.row()["status"], self.bot.connected, self.bot.stream.live), ("verbunden", False, False))
        worked, text = await self.do("say", text="Hallo")
        self.assertEqual((worked, text), (False, "YouTube erlaubt heute nichts mehr. Ab 9 Uhr geht es wieder."))
        before = len(self.fake.calls)
        await self.clock.run(3600)
        await self.bot.stop()
        await self.make().start()
        await self.clock.run(3600)
        self.assertEqual(len(self.fake.calls), before, "Danach keine einzige Anfrage mehr, auch nicht nach einem Neustart.")
        self.fake.quota = 10_000
        await self.clock.run(at("2026-12-31T09:03:00+01:00") - self.clock())
        self.assertEqual(self.row()["message"], "")
        self.assertTrue(self.bot.connected)

    async def test_slow_and_then_only_writing(self):
        await self.on_air()
        self.bot.budget.spend(7500)
        await self.clock.run(100)
        self.assertEqual(self.row()["message"], "YouTube erlaubt heute nur noch wenige Abfragen. Ich lese langsamer mit.")
        self.bot.budget.spend(self.bot.budget.left() - 700)
        await self.clock.run(200)
        self.assertEqual(self.row()["message"], "YouTube erlaubt heute fast keine Abfragen mehr. Ich lese ab 9 Uhr wieder mit. Schreiben geht noch.")
        looks = len(self.fake.asked(*STREAM))
        await self.clock.run(600)
        self.assertEqual(len(self.fake.asked(*STREAM)), looks)
        self.assertTrue(self.bot.stream.live)
        self.assertEqual(await self.do("say", text="Ich bin noch da"), (True, ""))
        self.bot.budget.spend(self.bot.budget.left() - 500)
        self.assertFalse((await self.do("pause", "ultron", 60, user_id="UCa", user_name="A", actor="Automatik"))[0])
        self.assertTrue((await self.do("pause", "ultron", 60, user_id="UCa", user_name="A", actor="Mia"))[0], "Von Hand geht es weiter.")
        self.assertIn("hebe ich für Pausen auf", (await self.do("say", text="Hallo"))[1])

    async def test_login_ended(self):
        await self.on_air()
        self.fake.dead |= set(self.fake.refresh)
        self.fake.access.clear()
        self.assertEqual(await self.do("say", text="Hallo"), (False, "Die Anmeldung bei Google gilt nicht mehr. Bitte neu verbinden."))
        await self.clock.quiet()
        self.assertEqual((self.row()["status"], self.row()["message"]), ("fehler", "Bitte neu verbinden. Google hat die Anmeldung beendet."))
        self.assertIn("Google hat die Anmeldung beendet", self.store.logs(1)[0]["text"], "Steht auch im Verlauf der Webseite.")
        self.assertEqual(self.vault.token(KANAL), {})
        self.assertFalse(self.bot.connected)
        before = len(self.fake.calls)
        await self.clock.run(600)
        self.assertEqual(len(self.fake.calls), before)

    async def test_seven_days(self):
        self.vault.set_token(KANAL, {**self.fake.tokens_for("streamer"), "ends": self.clock() + 7 * 86400})
        await self.make().start()
        await self.later(3)
        self.assertEqual(self.row()["message"], "")
        await self.later(1.5)
        self.assertEqual(self.row()["message"], "Die Anmeldung bei Google endet am Mittwoch. Bitte vorher neu verbinden.")
        self.fake.dead |= set(self.fake.refresh)
        await self.later(2.6)
        self.assertEqual(self.row()["status"], "fehler")
        self.assertIn("Bitte neu verbinden.", self.row()["message"])
        self.assertIn("alle 7 Tage", self.row()["message"])

    async def test_access_is_renewed(self):
        self.fake.token_life = 900
        await self.on_air()
        for minute in range(60):
            self.clock.at(self.clock() + minute * 60, lambda n=minute: self.fake.write("@Max", f"Minute {n}"))
        await self.clock.run(3700)
        self.assertEqual(len(self.messages), 60)
        self.fake.access.clear()   # YouTube suddenly refuses the access although it should still be valid.
        self.fake.write("@Max", "danach")
        await self.clock.run(60)
        self.assertEqual(self.messages[-1].text, "danach")
        self.assertEqual(self.row()["status"], "verbunden")

    async def test_keys_changed_on_the_website(self):
        self.fake.token_life = 900
        await self.signed_in()
        self.vault.set_app("youtube", CLIENT_ID, "GOCSPX-falsch")
        await self.clock.run(1000)
        self.assertEqual(self.row()["status"], "fehler")
        self.assertIn("Clientschlüssel", self.row()["message"])
        self.vault.set_app("youtube", CLIENT_ID, CLIENT_SECRET)
        await self.clock.run(400)
        self.assertEqual((self.row()["status"], self.row()["message"]), ("verbunden", ""))

    async def test_old_data_is_removed(self):
        month = 31 * 86400
        self.clock.now -= month
        for platform in ("youtube", "twitch"):
            self.store.saw(platform, "UCalt", "Alt")
            self.store.saw(platform, "UCtreu", "Treu")
            self.store.set_regular(platform, "UCtreu", True)
            self.store.add_chat(platform, "UCalt", "Alt", "alle", "Hallo")
            self.store.log(platform, "pause", "Alt hatte Pause", user="Alt")
        self.store.set_meta("youtube_sperren", {"UCalt": {"id": "bann-1", "name": "Alt", "zeit": self.clock()}})
        self.clock.now += month
        self.store.saw("youtube", "UCneu", "Neu")
        await self.signed_in()
        self.assertEqual({v["user_id"] for v in self.store.recent_viewers("youtube")}, {"UCneu", "UCtreu"})
        self.assertEqual({c["platform"] for c in self.store.chat()} | {r["platform"] for r in self.store.logs()}, {"twitch"})
        self.assertEqual(self.store.meta("youtube_sperren"), {"UCalt": {"id": "bann-1", "name": "", "zeit": self.clock() - month}})
        await self.bot.disconnect(KANAL)
        await self.later(5)
        self.assertEqual(len(self.store.recent_viewers("youtube")), 2, "Wer sich neu verbindet, verliert nichts.")
        await self.later(3)
        self.assertEqual(self.store.recent_viewers("youtube"), [])
        self.assertEqual(len(self.store.recent_viewers("twitch")), 2)


class Together(Case):
    """With the real rules and the real worker."""

    async def test_an_evening(self):
        self.store.change_settings({"zuruf_stufe": "mod"})
        self.store.save_link({"name": "discord", "url": "https://discord.gg/beispiel", "words": [], "main": True})
        self.fake.go_live()
        self.vault.set_token(KANAL, self.fake.tokens_for("streamer"))
        bot, stop = self.make(), asyncio.Event()
        worker = Worker(self.store, self.vault, [bot], Engine(self.store, clock=self.clock), second=.02, beat=.05)
        running = asyncio.ensure_future(worker.run(stop))
        try:
            await self.wait(lambda: bot.task and self.clock.sleepers)
            await self.clock.run(5)
            self.fake.write("@Max", "Hallo zusammen")
            await self.clock.run(25)
            self.fake.write("@beispielkanal", "jarvis schick mal bitte kurz meinen link rein", person="UCstreamer")
            await self.clock.run(25)
            await self.wait(lambda: self.fake.texts("UCstreamer")[1:])
            self.assertIn("https://discord.gg/beispiel", self.fake.texts("UCstreamer")[-1])
            self.assertTrue(self.fake.texts("UCstreamer")[-1].startswith("Jarvis: "))
            self.fake.write("@beispielkanal", "Ultron, gib Max 5 Minuten Pause", person="UCstreamer")
            await self.clock.run(25)
            await self.wait(lambda: "UCmax" in self.fake.bans and len(self.fake.texts("UCstreamer")) >= 4)
            self.assertEqual(self.fake.bans["UCmax"]["seconds"], "300")
            self.assertTrue(self.fake.texts("UCstreamer")[-1].startswith("Ultron: @Max hat jetzt 5 Minuten Pause"))
            self.assertEqual(self.store.running_pauses()[0]["remote_id"], self.fake.bans["UCmax"]["id"])
            await self.clock.run(330)
            await self.wait(lambda: self.fake.texts()[-1].startswith("Jarvis: @Max, deine Pause ist vorbei"))
            job = self.store.add_job("say", {"persona": "ultron", "text": "Schöner Stream heute", "platforms": []}, "Mia")
            await self.wait(lambda: self.store.job(job)["status"] == "done")
            self.assertEqual(self.fake.texts()[-1], "Ultron: Schöner Stream heute")
            await self.clock.run(60)
            await asyncio.sleep(.1)
            self.assertEqual(len(self.fake.texts("UCstreamer")), 6, "Die eigenen Antworten lösen nichts Neues aus.")
            self.assertEqual(len(self.store.running_pauses()), 0)
            self.assertEqual(self.store.worker()["live"]["youtube"]["title"], "Bauen mit Freunden")
        finally:
            stop.set()
            await running

    async def wait(self, true):
        for _ in range(400):
            if true():
                return
            await asyncio.sleep(.01)
        self.fail("Das ist nicht passiert.")


class WholeDay(Case):
    async def test_waiting_all_day_six_hours_live_and_then_much_longer(self):
        """00:00 in California until the next midnight: 11 hours waiting, then live without an end."""
        self.clock.now = at("2026-12-30T09:00:05+01:00")
        begin = self.clock.now + 11 * 3600
        await self.signed_in()
        self.clock.at(begin, self.fake.go_live)
        for number in range(12 * 180):   # a message every 20 seconds
            self.clock.at(begin + 30 + number * 20, lambda n=number: self.fake.write(f"@Zuschauer{n % 40}", f"Nachricht {n}"))
        await self.clock.run(begin - self.clock())
        self.assertLess(self.fake.used, 520)  # 440 for running streams, 66 for planned ones
        waiting = self.fake.used
        for quarter in range(24):
            for number in range(4):      # 96 messages, 4 pauses, 12 removed messages in six hours
                self.assertEqual(await self.do("say", text=f"Automatisch {quarter} {number}"), (True, ""))
            if quarter % 6 == 1:
                self.assertEqual(await self.do("pause", "ultron", 60, user_id=f"UCstoerer{quarter}", user_name="Störer", actor="Automatik"), (True, ""))
            if quarter % 2:
                self.assertEqual(await self.do("delete", "ultron", message_id=self.messages[-1].message_id if not self.messages[-1].own_bot else self.messages[-2].message_id), (True, ""))
            await self.clock.run(900)
        opens = [c[0] for c in self.fake.asked(*STREAM)]
        gaps = [b - a for a, b in zip(opens, opens[1:])]
        print(f"\n  Warten: {waiting} Punkte. Nach 6 Stunden: {self.fake.used} Punkte, {len(opens)} Mal gelesen, "
              f"Abstand {min(gaps):.0f} bis {max(gaps):.0f} s, im Schnitt {sum(gaps) / len(gaps):.0f} s.")
        self.assertGreaterEqual(min(gaps), 14)
        self.assertLess(max(gaps), 33)  # Asking which streams are public costs about two seconds here.
        self.assertEqual(self.row()["message"], "", "Ein normaler Tag läuft ohne jeden Hinweis.")
        read = [m for m in self.messages if not m.own_bot]
        self.assertGreater(len(read), 1070)
        self.assertEqual(sum(m.own_bot for m in self.messages), 96)
        self.assertEqual(self.fake.used, self.bot.budget.day["benutzt"], "Wir zählen genau wie YouTube.")

        await self.clock.run(6.9 * 3600)   # twice as long as planned, almost until the next day
        later = [c[0] for c in self.fake.asked(*STREAM, since=begin + 6 * 3600)]
        gaps = [b - a for a, b in zip(later, later[1:])]
        print(f"  Danach noch {(later[-1] - begin) / 3600 - 6:.1f} Stunden gelesen, Abstand bis {max(gaps):.0f} s. Am Ende {self.fake.used} von {self.fake.quota} Punkten.")
        self.assertTrue(all(b < a * 1.5 for a, b in zip(gaps, gaps[1:])), "Es wird langsam langsamer.")
        self.assertGreater(later[-1], begin + 8 * 3600)
        self.assertLess(self.fake.used, self.fake.quota)
        self.assertGreaterEqual(self.bot.budget.left(), 200)
        self.assertEqual(await self.do("pause", "ultron", 60, user_id="UCspaet", user_name="Spät", actor="Mia"), (True, ""))
        await self.clock.run(600)          # the new day begins
        self.assertEqual(self.row()["message"], "")
        self.assertLess(self.fake.used, 300)


if __name__ == "__main__":
    unittest.main()
