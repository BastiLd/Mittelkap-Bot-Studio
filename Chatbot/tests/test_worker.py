"""The whole chat bot: fake Twitch, the real rules, orders from the website, faults and restarts."""
from __future__ import annotations

import asyncio
import logging
import os
import random
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

sys.dont_write_bytecode = True
CHATBOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(CHATBOT), str(Path(__file__).resolve().parent)]

import bot  # noqa: E402
from fake_twitch import CLIENT_ID, JARVIS, KANAL, MODERATOR, ULTRON, VIEWER, FakeTwitch  # noqa: E402
from social import twitch, worker  # noqa: E402
from social.core import Action, ChatMessage, StreamInfo  # noqa: E402
from social.engine import Engine  # noqa: E402
from social.store import SocialStore  # noqa: E402
from social.vault import Vault  # noqa: E402

FAST = twitch.Timing(request=1, keepalive=10, grace=.3, welcome=1, handover=1, validate=30, renew_gap=.05, retry=.02, backoff=(.05, .1),
                     refused=.2, stream_live=.2, stream_off=.2, stream_trust=.1, say_gap=.02, poll_floor=.01, mute=.3)

logging.getLogger("asyncio").setLevel(logging.ERROR)  # Slow steps of a busy test computer are no news.


class OtherPlatform:
    """Stands in for YouTube. Every part of it can be broken."""
    platform = "youtube"

    def __init__(self):
        self.stream, self.connected, self.done = StreamInfo(), True, []
        self.starts, self.stops, self.fail_start, self.delay, self.answer, self.last_error = 0, 0, 0, 0, True, ""

    async def start(self):
        self.starts += 1
        if self.starts <= self.fail_start:
            raise RuntimeError("geheime Einzelheit")

    async def stop(self):
        self.stops += 1

    async def perform(self, action):
        await asyncio.sleep(self.delay)
        self.done.append((action.kind, action.text or action.user_name))
        if isinstance(self.answer, Exception):
            raise self.answer
        self.last_error = "" if self.answer else "YouTube mag nicht."
        return self.answer

    async def connect(self, slot):
        raise RuntimeError("geheime Einzelheit")

    disconnect = connect


class Case(unittest.IsolatedAsyncioTestCase):
    loop_factory = asyncio.SelectorEventLoop  # As on the server.

    async def asyncSetUp(self):
        asyncio.get_running_loop().set_debug(False)  # Otherwise every step notes where it came from; twice as slow.
        folder = tempfile.TemporaryDirectory(prefix="worker-test-")
        self.addCleanup(folder.cleanup)
        self.folder, self.offset = Path(folder.name), 0.0
        self.clock = lambda: time.time() + self.offset
        self.store = SocialStore(self.folder / "social.sqlite", clock=self.clock)
        self.addCleanup(self.store.close)
        self.vault = Vault(self.folder / "zugang.json")
        self.vault.set_app("twitch", CLIENT_ID)
        self.fake = FakeTwitch()
        await self.fake.open()
        self.addAsyncCleanup(self.fake.shut)
        self.records = []
        handler = logging.Handler()
        handler.emit = lambda record: self.records.append(record.getMessage())
        logger = logging.getLogger("chatbot")
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
        logger.propagate = False
        self.addCleanup(logger.removeHandler, handler)
        self.other = OtherPlatform()
        self.task = None

    def sign_in(self, **accounts):
        for role, user in accounts.items():
            pair = self.fake.give(user, twitch.scopes_for(role))
            login, name = self.fake.users[user]
            self.vault.set_token(f"twitch:{role}", {"access_token": pair["access_token"], "refresh_token": pair["refresh_token"], "client_id": CLIENT_ID,
                                                    "user_id": user, "login": login, "name": name, "scopes": pair["scope"], "lifetime": 14400, "expires_at": time.time() + 14400})

    async def begin(self, *extra, wait=True):
        endpoints = twitch.Endpoints(f"http://{self.fake.base}/oauth2", f"http://{self.fake.base}/helix", f"ws://{self.fake.base}/ws")
        self.twitch = twitch.TwitchConnector(self.store, self.vault, endpoints=endpoints, timing=FAST)
        self.engine = Engine(self.store, clock=self.clock)
        self.worker = worker.Worker(self.store, self.vault, [self.twitch, *extra], self.engine, second=.03, beat=.05, restart=(.05, .1))
        self.halt = asyncio.Event()
        self.task = asyncio.create_task(self.worker.run(self.halt))
        self.addAsyncCleanup(self.end)
        if wait:
            await self.until(lambda: self.twitch.connected and len(self.fake.subscriptions) >= 5)
            await asyncio.sleep(.05)

    async def end(self):
        if self.task:
            self.halt.set()
            task, self.task = self.task, None
            await task

    async def until(self, check, seconds=5):
        limit = time.monotonic() + seconds
        while time.monotonic() < limit:
            result = check()
            if result:
                return result
            await asyncio.sleep(.01)
        self.fail("Es ist nichts passiert. Protokoll: " + " | ".join([*self.records[-8:], *(entry["text"] for entry in self.store.logs(5))]))

    async def order(self, kind, **payload):
        identity = self.store.add_job(kind, payload, "Basisteam")
        job = await self.until(lambda: (j := self.store.job(identity)) and j["status"] in ("done", "error") and j)
        return job["status"], job["result"]["text"]

    def texts(self):
        return [message["text"] for message in self.fake.messages]

    async def written(self, part):
        return await self.until(lambda: next((m for m in self.fake.messages if part in m["text"]), None))


class Chat(Case):
    async def test_from_the_request_to_the_link(self):
        self.store.save_link({"name": "discord", "url": "https://discord.gg/abc", "words": []})
        self.sign_in(kanal=KANAL)
        await self.begin()
        await self.fake.chat(KANAL, "Jarvis schick mal bitte kurz meinen discord link rein")
        message = await self.written("https://discord.gg/abc")
        self.assertTrue(message["text"].startswith("Jarvis: "))
        await asyncio.sleep(.1)
        self.assertEqual(len(self.fake.messages), 1)       # The bot does not answer itself.
        self.assertEqual([row["note"] for row in self.store.chat()], ["", "bot"])

    async def test_the_emergency_stop_also_stops_what_still_waits(self):
        """Without the rights of a moderator Twitch only takes one message per second. "Still" has to mean still, not in twenty seconds."""
        self.fake.moderators.add(MODERATOR)
        self.sign_in(kanal=KANAL, jarvis=JARVIS)
        self.store.save_command({"name": "regeln", "reply": "Seid nett. {zufall:1-99999}"})
        for switch in ({"aktiv": False}, {"bots": {"twitch": {"jarvis": False, "ultron": False}}}):
            with self.subTest(switch=switch), patch.object(sys.modules[__name__], "FAST", replace(FAST, say_gap=.4)):
                await self.begin()
                before = len(self.fake.messages)
                for _ in range(6):
                    await self.fake.chat(MODERATOR, "!regeln")
                await self.until(lambda: len(self.fake.messages) > before)
                self.store.change_settings(switch)
                sent = len(self.fake.messages)
                await self.until(lambda: not self.worker.running)
                self.assertLessEqual(len(self.fake.messages), sent + 1)  # One may just have been on its way.
                self.assertGreaterEqual(sum("!regeln" == row["text"] for row in self.store.chat()), 6)
                if "aktiv" in switch:  # A button of the website still works, as before.
                    self.assertEqual(await self.order("say", text="Gleich geht es weiter", persona="jarvis"), ("done", "Die Nachricht ist im Chat."))
                await self.end()
                self.store.change_settings({"aktiv": True})

    async def test_pause_and_its_end_with_two_personas(self):
        self.fake.moderators.update([JARVIS, ULTRON])
        self.sign_in(kanal=KANAL, jarvis=JARVIS, ultron=ULTRON)
        await self.begin()
        await self.until(lambda: self.twitch.accounts["twitch:ultron"].moderator)
        await self.fake.chat(VIEWER, "hallo")
        await self.fake.chat(KANAL, "Ultron, gib Max_Muster 1 Minute Pause wegen Spam")
        start = await self.written("Pause")
        self.assertEqual((start["sender"], self.fake.bans[0]["seconds"], self.fake.bans[0]["by"]), (ULTRON, 60, ULTRON))
        self.assertIn("@Max_Muster", start["text"])
        await asyncio.sleep(.1)
        self.assertEqual(len(self.store.running_pauses()), 1)     # Twitch's echo of our own pause is no second one.
        self.offset += 61
        end = await self.written("vorbei")
        self.assertEqual(end["sender"], JARVIS)
        self.assertEqual(self.store.running_pauses(), [])

    async def test_pause_by_hand_gets_its_end_too(self):
        self.sign_in(kanal=KANAL)
        await self.begin()
        await self.fake.moderated("timeout", VIEWER, MODERATOR, 120, "Ruhe bitte")
        await self.until(lambda: self.store.running_pauses())
        self.assertEqual(self.store.running_pauses()[0]["actor"], "Moni")
        self.offset += 121
        await self.written("vorbei")

    async def test_ban_by_hand_ends_the_pause_silently(self):
        self.sign_in(kanal=KANAL)
        await self.begin()
        await self.fake.moderated("timeout", VIEWER, MODERATOR, 120)
        await self.until(lambda: self.store.running_pauses())
        await self.fake.moderated("ban", VIEWER, MODERATOR)
        await self.until(lambda: not self.store.running_pauses())
        self.offset += 121
        await asyncio.sleep(.15)
        self.assertFalse([text for text in self.texts() if "vorbei" in text])

    async def test_refused_pause_is_not_announced(self):
        self.fake.protected.add(VIEWER)
        self.sign_in(kanal=KANAL)
        await self.begin()
        await self.fake.chat(VIEWER, "hallo")
        await self.fake.chat(KANAL, "Ultron, gib Max_Muster 1 Minute Pause")
        await self.until(lambda: any(entry["kind"] == "fehler" for entry in self.store.logs()))
        await self.until(lambda: self.texts())
        self.assertEqual(len(self.texts()), 1)
        self.assertIn("hat nicht geklappt", self.texts()[0])
        self.assertFalse(any("hat jetzt" in text for text in self.texts()))
        self.assertEqual(self.store.running_pauses(), [])

    async def test_foreign_link_is_removed(self):
        self.sign_in(kanal=KANAL)
        await self.begin()
        identity = await self.fake.chat(VIEWER, "kauft hier https://boese.example/x")
        await self.until(lambda: self.fake.deleted == [identity])
        await self.written("entfernt")

    async def test_changed_settings_work_at_once(self):
        self.sign_in(kanal=KANAL)
        await self.begin()
        self.store.save_command({"name": "neu", "reply": "Ganz neu"})
        await asyncio.sleep(.1)
        await self.fake.chat(VIEWER, "!neu")
        await self.written("Ganz neu")


class Website(Case):
    async def test_orders_and_their_answers(self):
        self.sign_in(kanal=KANAL)
        await self.begin()
        await self.fake.chat(VIEWER, "hallo")
        await self.until(lambda: self.store.viewer("twitch", "Max_Muster"))
        self.assertEqual(await self.order("say", persona="ultron", text="Gleich geht es los", platforms=[]), ("done", "Die Nachricht ist im Chat."))
        self.assertIn("Ultron: Gleich geht es los", self.texts())
        self.assertEqual(await self.order("pause", platform="twitch", name="Max_Muster", seconds=300, reason="Spam"), ("done", "Max_Muster hat jetzt 5 Minuten Pause."))
        self.assertEqual(self.fake.bans[-1]["seconds"], 300)
        self.assertEqual(await self.order("unpause", platform="twitch", name="Max_Muster"), ("done", "Die Pause von Max_Muster ist aufgehoben."))
        self.assertEqual(await self.order("ban", platform="twitch", name="Max_Muster", reason=""), ("done", "Max_Muster ist jetzt gesperrt."))
        self.assertEqual(await self.order("unban", platform="twitch", name="Max_Muster"), ("done", "Max_Muster darf wieder mitschreiben."))
        status, text = await self.order("pause", platform="twitch", name="gibtsnicht", seconds=60, reason="")
        self.assertEqual(status, "error")
        self.assertIn("gibtsnicht", text)
        self.assertEqual((await self.order("quatsch"))[0], "error")

    async def test_giveaway(self):
        self.sign_in(kanal=KANAL)
        await self.begin()
        details = {"prize": "Ein Spiel", "keyword": "!mitmachen", "minutes": 5, "winners": 1, "level": "alle", "platforms": []}
        self.assertEqual(await self.order("gewinnspiel_start", **details), ("done", "Das Gewinnspiel läuft."))
        await self.written("Ein Spiel")
        await self.fake.chat(VIEWER, "!mitmachen")
        giveaway = await self.until(lambda: (g := self.store.giveaway()) and g["entries"] and g)
        self.assertEqual(await self.order("gewinnspiel_ende", id=giveaway["id"]), ("done", "Gewonnen: Max_Muster."))
        await self.written("Glückwunsch @Max_Muster")
        status, text = await self.order("gewinnspiel_neu", id=giveaway["id"])
        self.assertEqual(status, "error")

    async def test_refused_order_explains_itself(self):
        self.sign_in(kanal=KANAL)
        await self.begin()
        await self.fake.chat(VIEWER, "hallo")
        await self.until(lambda: self.store.viewer("twitch", "Max_Muster"))
        self.fake.protected.add(VIEWER)
        status, text = await self.order("pause", platform="twitch", name="Max_Muster", seconds=60, reason="")
        self.assertEqual(status, "error")
        self.assertIn("Twitch erlaubt das bei dieser Person nicht", text)
        self.fake.drop[KANAL] = "channel_suspended"
        self.assertEqual(await self.order("say", persona="jarvis", text="Hallo", platforms=[]), ("error", "Der Kanal ist bei Twitch gesperrt"))

    async def test_one_platform_works_the_other_does_not(self):
        self.sign_in(kanal=KANAL)
        self.other.answer = False
        await self.begin(self.other)
        self.assertEqual(await self.order("say", persona="jarvis", text="Hallo", platforms=[]),
                         ("done", "Die Nachricht ist im Chat. Auf YouTube konnte ich es aber nicht schreiben. YouTube mag nicht."))

    async def test_connect_and_disconnect(self):
        await self.begin(wait=False)
        status, text = await self.order("connect", slot="twitch:kanal")
        self.assertEqual((status, text), ("done", "Der Code ist da. Bestätige ihn jetzt bei Twitch."))
        self.fake.confirm(self.store.connection("twitch:kanal")["details"]["user_code"], KANAL)
        await self.until(lambda: self.twitch.connected)
        self.assertEqual((await self.order("connect", slot="quatsch"))[0], "error")
        self.assertEqual(await self.order("disconnect", slot="twitch:kanal"), ("done", "Das Konto ist getrennt."))
        self.assertEqual(self.store.connection("twitch:kanal")["status"], "getrennt")
        self.vault.set_app("twitch", "falsch")
        status, text = await self.order("connect", slot="twitch:kanal")
        self.assertEqual(status, "error")
        self.assertIn("Client-ID", text)

    async def test_disconnect_works_even_if_the_platform_is_broken(self):
        self.vault.set_token("youtube:kanal", {"access_token": "x"})
        self.store.set_connection("youtube:kanal", "verbunden", account_name="Kanal")
        await self.begin(self.other, wait=False)
        self.assertEqual((await self.order("disconnect", slot="youtube:kanal"))[0], "done")
        self.assertEqual((self.vault.token("youtube:kanal"), self.store.connection("youtube:kanal")["status"]), ({}, "getrennt"))
        self.assertEqual(await self.order("connect", slot="youtube:kanal"), ("error", worker.FAILED))
        self.assertNotIn("geheime Einzelheit", " ".join(self.records))

    async def test_missing_platform(self):
        await self.begin(wait=False)
        status, text = await self.order("connect", slot="youtube:kanal")
        self.assertEqual(status, "error")
        self.assertIn("YouTube ist gerade nicht verfügbar", text)


class Switches(Case):
    """Jarvis and Ultron switched off for one platform while everything is running."""
    async def test_the_switch_works_with_the_very_next_message(self):
        self.sign_in(kanal=KANAL, ultron=ULTRON)
        await self.begin()
        await self.fake.chat(VIEWER, "kauft hier https://boese.example/x")
        await self.written("entfernt")
        self.worker.second = 60  # Even without the look once per second.
        await asyncio.sleep(.1)
        self.store.change_settings({"bots": {"twitch": {"ultron": False}}})
        before = len(self.fake.messages)
        await self.fake.chat(VIEWER, "kauft hier https://boese.example/y")
        await self.fake.chat(KANAL, "Ultron, gib Max_Muster 1 Minute Pause")
        told = await self.written("ausgeschaltet")
        self.assertEqual((told["sender"], told["text"]), (KANAL, "Jarvis: Ultron ist hier ausgeschaltet. Das änderst du auf der Webseite."))
        self.assertEqual((len(self.fake.messages), len(self.fake.deleted), self.fake.bans), (before + 1, 1, []))
        status, text = await self.order_now("pause", platform="twitch", name="Max_Muster", seconds=60, reason="")
        self.assertEqual((status, text), ("error", "Pausen gibt nur Ultron. Er ist auf Twitch ausgeschaltet. Das änderst du auf der Seite „Verbinden“."))

    async def order_now(self, kind, **payload):
        identity = self.store.add_job(kind, payload, "Basisteam")
        self.worker._take_jobs()
        job = await self.until(lambda: (j := self.store.job(identity)) and j["status"] in ("done", "error") and j)
        return job["status"], job["result"]["text"]

    async def test_a_pause_from_before_still_gets_its_end(self):
        self.sign_in(kanal=KANAL, ultron=ULTRON)
        await self.begin()
        await self.fake.chat(VIEWER, "hallo")
        await self.fake.chat(KANAL, "Ultron, gib Max_Muster 1 Minute Pause")
        await self.written("hat jetzt")
        self.store.change_settings({"bots": {"twitch": {"ultron": False}}})
        self.offset += 61
        end = await self.written("vorbei")
        self.assertEqual((end["sender"], end["text"][:8]), (KANAL, "Jarvis: "))

    async def test_only_the_other_platform_is_used_and_the_website_learns_it(self):
        self.sign_in(kanal=KANAL)
        await self.begin(self.other)
        self.store.change_settings({"bots": {"youtube": {"ultron": False}}})
        self.assertEqual(await self.order("say", persona="ultron", text="Hallo", platforms=[]), ("done", "Die Nachricht ist im Chat. Auf YouTube nicht, dort ist Ultron ausgeschaltet."))
        self.assertEqual((self.texts(), self.other.done), (["Ultron: Hallo"], []))
        self.assertEqual((await self.order("say", persona="ultron", text="Hallo", platforms=["youtube"]))[0], "error")

    async def test_switched_off_while_the_order_is_waiting(self):
        """The first order for a person holds up the second one; meanwhile Ultron is switched off."""
        self.sign_in(kanal=KANAL)
        self.other.delay = .2
        await self.begin(self.other)
        person = {"user_id": "UCmax", "user_name": "Max", "actor": "Basisteam"}
        rows = [self.store.add_pause("youtube", "UCmax", "Max", seconds, "", "Basisteam") for seconds in (60, 600)]
        self.worker.dispatch([Action("pause", "youtube", "ultron", seconds=60, pause_id=rows[0], **person)])
        self.worker.dispatch([Action("pause", "youtube", "ultron", seconds=600, pause_id=rows[1], **person), Action("say", "youtube", "ultron", text="Max hat jetzt Pause", needs_success=True)])
        await asyncio.sleep(.05)
        self.store.change_settings({"bots": {"youtube": {"ultron": False}}})
        await self.until(lambda: len(self.other.done) == 2)
        self.assertEqual(self.other.done, [("pause", "Max"), ("say", "Die Pause für Max hat nicht geklappt. Ultron ist dort inzwischen ausgeschaltet.")])
        self.assertEqual([p["seconds"] for p in self.store.running_pauses()], [60])

    async def test_random_switching_with_slow_platforms(self):
        """At the moment something reaches a platform, its bot is switched on there. Always."""
        rng, seen, test = random.Random(5), {}, self

        class Slow(OtherPlatform):
            def __init__(self, platform):
                super().__init__()
                self.platform, self.stream = platform, StreamInfo(True, "Titel", "Spiel", 5, time.time() - 600, "Kanal")

            async def perform(self, action):
                on = test.store.settings()["bots"][self.platform]
                test.assertTrue(on[action.persona], action)
                key = (self.platform, action.persona, action.kind)
                seen[key] = seen.get(key, 0) + 1
                await asyncio.sleep(rng.random() * .004)
                self.last_error = "Der Grund."
                return rng.random() < .9

        places = [Slow("twitch"), Slow("youtube")]
        self.engine = Engine(self.store, rng=rng, clock=self.clock)
        self.worker = worker.Worker(self.store, self.vault, places, self.engine, second=.005, beat=1)
        self.halt = asyncio.Event()
        self.task = asyncio.create_task(self.worker.run(self.halt))
        self.addAsyncCleanup(self.end)
        await asyncio.sleep(.02)
        texts = ["ultron gib max 1 min pause", "ultron bann lisa", "jarvis entbann lisa", "!laufzeit", "!befehle", "schaut evil.com", "ultron hallo", "jarvis hallo", "ultron lösch die letzte nachricht von max",
                 "jarvis heb die pause von max auf", "jarvis starte ein gewinnspiel für einen key 1 min", "!mitmachen", "jarvis zieh den gewinner"]
        for number in range(int(os.environ.get("SCHALTER_NACHRICHTEN", "350"))):
            place, (name, level) = rng.choice(places), rng.choice([("Chef", "besitzer"), ("Chef", "besitzer"), ("Max", "alle"), ("Lisa", "alle")])
            place.on_message(ChatMessage(place.platform, f"n{number}", name.lower(), name, rng.choice(texts), level))
            if rng.random() < .15:
                self.store.change_settings({"bots": {rng.choice(("twitch", "youtube")): {rng.choice(("jarvis", "ultron")): rng.random() < .6}}})
            if rng.random() < .1:
                self.store.add_job(rng.choice(["say", "pause", "ban"]), {"persona": rng.choice(["jarvis", "ultron"]), "text": "Von der Webseite", "platforms": [], "platform": place.platform, "name": "Max", "seconds": 60}, "Basisteam")
            self.offset += rng.choice([0, 1, 5])
            await asyncio.sleep(rng.random() * .006)
        await self.until(lambda: not self.worker.running)
        self.assertFalse([r for r in self.records if "Fehler bei" in r], "a failed check inside perform would be reported here")
        for platform in ("twitch", "youtube"):
            for persona, kind in (("jarvis", "say"), ("ultron", "say"), ("ultron", "pause"), ("ultron", "delete")):
                self.assertGreater(seen.get((platform, persona, kind), 0), 0, (platform, persona, kind))


class Faults(Case):
    async def test_broken_platform_does_not_disturb_the_other(self):
        self.sign_in(kanal=KANAL)
        self.other.fail_start, self.other.answer = 2, ValueError("geheime Einzelheit")
        await self.begin(self.other)
        await self.until(lambda: self.other.starts == 3)
        self.assertGreaterEqual(self.other.stops, 2)
        self.worker.dispatch([Action("say", "youtube", text="eins"), Action("say", "twitch", text="zwei")])
        await self.written("zwei")
        await self.until(lambda: self.other.done)
        self.assertTrue(self.twitch.connected)
        self.assertNotIn("geheime Einzelheit", " ".join(self.records))

    async def test_slow_platform_holds_nobody_up(self):
        self.sign_in(kanal=KANAL)
        self.other.delay = 1
        await self.begin(self.other)
        self.worker.dispatch([Action("say", "youtube", text="langsam"), Action("say", "twitch", text="schnell")])
        await self.written("schnell")
        self.assertEqual(self.other.done, [])

    async def test_fault_in_the_rules_is_survived_and_reported_without_chat(self):
        self.sign_in(kanal=KANAL)
        await self.begin()
        real, calls = self.engine.handle, []

        def broken(message, stream):
            calls.append(message)
            if len(calls) == 1:
                raise RuntimeError(message.text)
            return real(message, stream)
        with patch.object(self.engine, "handle", broken), patch.object(self.engine, "tick", side_effect=RuntimeError("streng geheim")):
            await self.fake.chat(VIEWER, "streng geheim")
            await self.fake.chat(KANAL, "!titel")
            await self.written("Testtitel")
            await asyncio.sleep(.2)
        self.assertTrue(self.store.worker()["online"])
        faults = [text for text in self.records if "Fehler bei" in text]
        self.assertEqual(len(faults), 2)                 # Once each, not thirty times.
        self.assertNotIn("streng geheim", " ".join(self.records))

    async def test_locked_database_is_survived(self):
        self.sign_in(kanal=KANAL)
        await self.begin()
        with patch.object(self.store, "claim_job", side_effect=sqlite3.OperationalError("database is locked")):
            await asyncio.sleep(.1)
        self.assertEqual((await self.order("say", persona="jarvis", text="Hallo", platforms=[]))[0], "done")

    async def test_actions_for_one_person_stay_in_order(self):
        self.sign_in(kanal=KANAL)
        await self.begin(self.other)
        delays = [.2, 0, 0]

        async def perform(action):
            await asyncio.sleep(delays.pop(0))
            self.other.done.append((action.user_id, action.seconds))
            return True
        self.other.perform = perform
        for person, seconds in (("a", 60), ("a", 600), ("b", 5)):
            self.worker.dispatch([Action("pause", "youtube", user_id=person, user_name=person, seconds=seconds)])
        await self.until(lambda: len(self.other.done) == 3)
        self.assertEqual(self.other.done, [("b", 5), ("a", 60), ("a", 600)])


class Life(Case):
    async def test_heartbeat_and_clean_end(self):
        self.fake.live = twitch.datetime.now(twitch.timezone.utc).isoformat()
        self.sign_in(kanal=KANAL)
        await self.begin()
        live = await self.until(lambda: self.store.worker()["live"].get("twitch", {}).get("live") and self.store.worker()["live"]["twitch"])
        self.assertEqual((live["title"], live["game"], live["viewers"]), ("Testtitel", "Testspiel", 7))
        self.assertAlmostEqual(live["started"], time.time(), delta=10)
        began = time.monotonic()
        await self.end()
        self.assertLess(time.monotonic() - began, 3)
        self.assertEqual((self.store.worker()["online"], self.store.worker()["live"]), (False, {}))
        self.assertEqual(self.store.connection("twitch:kanal")["status"], "verbunden")

    async def test_the_website_learns_at_once_that_the_stream_runs(self):
        """Not only with the next sign of life: "Nicht live" for seconds after every start looked broken."""
        work = worker.Worker(self.store, None, [other := OtherPlatform()], Engine(self.store), second=.02, beat=60)
        stop = asyncio.Event()
        task = asyncio.create_task(work.run(stop))
        await self.until(lambda: self.store.worker()["online"])
        self.assertFalse(self.store.worker()["live"].get("youtube", {}).get("live"))
        other.stream = StreamInfo(True, "Titel", "Spiel", 3, time.time())
        await self.until(lambda: self.store.worker()["live"].get("youtube", {}).get("live"), 2)
        stop.set()
        await task

    async def test_restart_continues_pauses_and_never_repeats_orders(self):
        self.sign_in(kanal=KANAL)
        await self.begin()
        await self.fake.chat(VIEWER, "hallo")
        await self.fake.chat(KANAL, "Ultron, gib Max_Muster 1 Minute Pause")
        await self.until(lambda: self.fake.bans)
        await self.end()
        half = self.store.add_job("say", {"persona": "jarvis", "text": "doppelt"})
        self.store.claim_job()                                  # The old process died in the middle of it.
        self.offset += 61
        await self.begin()
        await self.written("vorbei")
        self.assertEqual(self.store.job(half)["status"], "error")
        self.assertFalse([text for text in self.texts() if "doppelt" in text])
        self.assertEqual(self.fake.calls["POST /oauth2/device"], 0)

    async def test_end_while_a_code_is_shown(self):
        await self.begin(wait=False)
        await self.order("connect", slot="twitch:kanal")
        began = time.monotonic()
        await self.end()
        self.assertLess(time.monotonic() - began, 1.2)

    async def test_end_during_an_action(self):
        self.sign_in(kanal=KANAL)
        await self.begin()
        self.fake.broken["/helix/moderation/bans"] = [(503, {})]
        self.worker.dispatch([Action("pause", "twitch", user_id=VIEWER, user_name="Max_Muster", seconds=60)])
        await self.end()
        self.assertEqual(len(self.fake.bans), 1)               # Still carried out.


class Process(Case):
    """bot.py as the server starts it."""

    async def test_start_answer_and_end(self):
        self.sign_in(kanal=KANAL)
        # Windows has no soft end from outside, so the process gives itself the signal the server would send.
        code = ("import pathlib, signal, sys, threading, time\n"
                "import bot\n"
                "end = pathlib.Path(sys.argv.pop())\n"
                "def wait():\n"
                "    while not end.exists():\n"
                "        time.sleep(.05)\n"
                "    signal.raise_signal(signal.SIGTERM)\n"
                "threading.Thread(target=wait, daemon=True).start()\n"
                "raise SystemExit(bot.main())\n")
        end = self.folder / "ende"
        self.store.close()
        for name in ("social.sqlite", "social.sqlite-wal", "social.sqlite-shm"):
            (self.folder / name).unlink(missing_ok=True)
        os.replace(self.folder / "zugang.json", self.folder / "social-zugang.json")
        env = {**os.environ, "DCBOTS_DASHBOARD_DIR": str(self.folder), "CHATBOT_TEST_TWITCH": f"http://{self.fake.base}", "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUTF8": "1"}
        process = subprocess.Popen([sys.executable, "-u", "-c", code, "--run", str(end)], cwd=CHATBOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8")
        try:
            await self.until(lambda: self.fake.subscriptions and self.fake.calls["GET /helix/channels"] or process.poll() is not None, 15)
            self.assertIsNone(process.poll())
            await asyncio.sleep(.3)  # The title has just been sent; the process still has to read it.
            with self.assertRaises(RuntimeError):
                bot.InstanceLock(self.folder / "social.lock", wait=.1).__enter__()
            await self.fake.chat(KANAL, "!titel")
            await self.written("Testtitel")
            end.touch()
            output = (await asyncio.to_thread(process.communicate, timeout=10))[0]
        finally:
            if process.poll() is None:
                process.kill()
        self.assertEqual(process.returncode, 0, output)
        self.assertIn("Der Chat-Bot ist beendet.", output)
        for hidden in ("access-", "renew-", "!titel", CLIENT_ID):
            self.assertNotIn(hidden, output)
        with bot.InstanceLock(self.folder / "social.lock", wait=.1):   # Free again.
            store = SocialStore(self.folder / "social.sqlite")
            self.assertFalse(store.worker()["online"])
            store.close()

    async def test_test_address_only_on_this_computer(self):
        with patch.dict(os.environ, {"CHATBOT_TEST_TWITCH": "http://93.184.216.34"}):
            with self.assertRaises(ValueError):
                bot.test_endpoints("Twitch")

    async def test_platform_that_cannot_be_loaded(self):
        with patch.object(bot, "CONNECTORS", (("Twitch", "social.twitch", "TwitchConnector"), ("YouTube", "social.gibtsnicht", "X"))):
            self.assertEqual([c.platform for c in bot.connectors(self.store, self.vault)], ["twitch"])


class ToldInChat(unittest.IsolatedAsyncioTestCase):
    """Whoever gives an order in the chat learns there when it did not work; website orders are answered on the page."""

    def make(self):
        self.store = SocialStore(":memory:")
        self.addCleanup(self.store.close)
        self.other = OtherPlatform()
        return worker.Worker(self.store, None, [self.other], Engine(self.store))

    def order(self, actor):
        identity = self.store.add_pause("youtube", "7", "Max", 300, "Spam", actor)
        return [Action("pause", "youtube", "ultron", user_id="7", user_name="Max", seconds=300, reason="Spam", actor=actor, pause_id=identity),
                Action("say", "youtube", "ultron", text="Max hat jetzt Pause", needs_success=True)]

    async def test_a_refused_order_from_the_chat_is_answered_once(self):
        work = self.make()
        self.other.answer = False
        await work.carry_out(self.order("Lena"), tell=True)
        self.assertEqual([kind for kind, _ in self.other.done], ["pause", "say"])
        self.assertIn("hat nicht geklappt", self.other.done[1][1])
        self.assertEqual(self.store.running_pauses(), [])

    async def test_automatic_and_website_orders_stay_silent(self):
        work = self.make()
        self.other.answer = False
        await work.carry_out(self.order("Automatik"), tell=True)
        await work.carry_out(self.order("Lena"))
        self.assertEqual([kind for kind, _ in self.other.done], ["pause", "pause"])


if __name__ == "__main__":
    unittest.main()
