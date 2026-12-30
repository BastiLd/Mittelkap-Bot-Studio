"""Twitch connector against the local fake.  python -m unittest discover -s Chatbot/tests"""
from __future__ import annotations

import asyncio
import logging
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]

from fake_twitch import CLIENT_ID, JARVIS, KANAL, MODERATOR, ULTRON, VIEWER, FakeTwitch  # noqa: E402
from social import twitch  # noqa: E402
from social.core import Action  # noqa: E402
from social.store import SocialStore  # noqa: E402
from social.vault import Vault  # noqa: E402

FAST = dict(request=1, keepalive=10, grace=.2, welcome=1, handover=.8, validate=30, renew_gap=.05, retry=.02, backoff=(.05, .05, .1),
            refused=.2, stream_live=.15, stream_off=.15, stream_trust=.1, say_gap=.02, poll_floor=.01, mute=.3)


def timing(**changes):
    return twitch.Timing(**{**FAST, **changes})


logging.getLogger("asyncio").setLevel(logging.ERROR)  # Slow steps of a busy test computer are no news.


class Case(unittest.IsolatedAsyncioTestCase):
    loop_factory = asyncio.SelectorEventLoop  # As on the server; the Windows loop reports every closed connection as a fault.

    async def asyncSetUp(self):
        asyncio.get_running_loop().set_debug(False)  # Otherwise every step notes where it came from; twice as slow.
        folder = tempfile.TemporaryDirectory(prefix="twitch-test-")
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.store = SocialStore(":memory:")
        self.addCleanup(self.store.close)
        self.vault = Vault(self.folder / "zugang.json")
        self.vault.set_app("twitch", CLIENT_ID)
        self.fake = FakeTwitch()
        await self.fake.open()
        self.addAsyncCleanup(self.fake.shut)
        self.heard, self.pauses, self.unpauses = [], [], []
        self.records = []
        handler = logging.Handler()
        handler.emit = lambda record: self.records.append(record.getMessage())
        twitch.log.addHandler(handler)
        twitch.log.setLevel(logging.DEBUG)
        twitch.log.propagate = False
        self.addCleanup(twitch.log.removeHandler, handler)
        self.addCleanup(setattr, twitch.log, "propagate", True)
        self.bot = self.connector()

    def connector(self, **changes):
        endpoints = twitch.Endpoints(f"http://{self.fake.base}/oauth2", f"http://{self.fake.base}/helix", f"ws://{self.fake.base}/ws")
        bot = twitch.TwitchConnector(
            self.store, self.vault, endpoints=endpoints, timing=timing(**changes), on_message=self.heard.append,
            on_pause_seen=lambda *values: self.pauses.append(values), on_unpause_seen=lambda *values: self.unpauses.append(values))
        self.addAsyncCleanup(bot.stop)
        return bot

    async def until(self, check, seconds=4):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            result = check()
            if result:
                return result
            await asyncio.sleep(.01)
        self.fail("Es ist nichts passiert.")

    def row(self, slot="twitch:kanal"):
        return self.store.connection(slot)

    def sign_in(self, slot, user, **changes):
        """Stored from an earlier start."""
        role = slot.split(":")[1]
        pair = self.fake.give(user, twitch.scopes_for(role))
        login, name = self.fake.users[user]
        self.vault.set_token(slot, {"access_token": pair["access_token"], "refresh_token": pair["refresh_token"], "client_id": CLIENT_ID, "user_id": user,
                                    "login": login, "name": name, "scopes": pair["scope"], "lifetime": 14400, "expires_at": time.time() + 14400, **changes})

    async def running(self, *bots):
        self.sign_in("twitch:kanal", KANAL)
        for role in bots:
            self.sign_in("twitch:" + role, {"jarvis": JARVIS, "ultron": ULTRON}[role])
        await self.bot.start()
        await self.until(lambda: self.bot.connected and len(self.fake.subscriptions) >= 5)
        await self.until(lambda: all(self.bot.accounts["twitch:" + role].ready.is_set() for role in ("kanal", *bots)))

    async def connect(self, slot, user):
        task = asyncio.create_task(self.bot.connect(slot))
        await self.until(lambda: self.row(slot)["status"] == "wartet" or task.done())
        if not task.done():
            self.fake.confirm(self.row(slot)["details"]["user_code"], user)
        return await task

    async def attempt(self, action):
        return await self.bot.perform(action), self.bot.last_error

    def say(self, text="Hallo zusammen", **changes):
        return Action("say", "twitch", text=text, **changes)


class SignIn(Case):
    async def test_code_then_connected_and_reading(self):
        await self.bot.start()
        self.assertFalse(self.bot.connected)
        task = asyncio.create_task(self.bot.connect("twitch:kanal"))
        await self.until(lambda: self.row()["status"] == "wartet")
        details = self.row()["details"]
        self.assertEqual(set(details), {"user_code", "verification_url", "verification_url_complete", "expires"})
        self.assertEqual(details["verification_url"], "https://www.twitch.tv/activate")
        self.assertIn(details["user_code"], details["verification_url_complete"])
        self.assertAlmostEqual(details["expires"], time.time() + 1800, delta=5)
        self.fake.confirm(details["user_code"], KANAL)
        self.assertTrue(await task)
        self.assertEqual((self.row()["status"], self.row()["account_name"], self.row()["account_id"], self.row()["message"]), ("verbunden", "Streamer", KANAL, ""))
        await self.until(lambda: self.bot.connected)
        self.assertEqual(self.fake.subscriptions[0], {"type": "channel.chat.message", "version": "1", "session": self.fake.subscriptions[0]["session"],
                                                      "condition": {"broadcaster_user_id": KANAL, "user_id": KANAL}})
        stored = self.vault.token("twitch:kanal")
        self.assertEqual(set(stored["scopes"]), set(twitch.SCOPES["kanal"]))
        self.assertIn(stored["access_token"], self.fake.access)
        self.assertNotIn(stored["refresh_token"], str(self.store.connections()))
        await self.until(lambda: self.bot.stream.title == "Testtitel")

    async def test_second_click_keeps_the_code(self):
        await self.bot.start()
        first = asyncio.create_task(self.bot.connect("twitch:kanal"))
        code = await self.until(lambda: self.row()["details"].get("user_code"))
        second = asyncio.create_task(self.bot.connect("twitch:kanal"))
        await asyncio.sleep(.05)
        self.assertEqual(self.row()["details"]["user_code"], code)
        self.fake.confirm(code, KANAL)
        self.assertEqual(await asyncio.gather(first, second), [True, True])
        self.assertEqual(self.fake.calls["POST /oauth2/device"], 1)

    async def test_code_expires_with_a_friendly_text(self):
        self.fake.code_lasts = .1
        await self.bot.start()
        self.assertFalse(await self.bot.connect("twitch:kanal"))
        self.assertEqual(self.row()["status"], "fehler")
        self.assertIn("abgelaufen", self.row()["message"])
        self.assertEqual(self.row()["details"], {})
        calls = self.fake.calls["POST /oauth2/token"]
        await asyncio.sleep(.1)
        self.assertEqual(self.fake.calls["POST /oauth2/token"], calls)

    async def test_refused_wrong_client_and_missing_client(self):
        await self.bot.start()
        task = asyncio.create_task(self.bot.connect("twitch:kanal"))
        self.fake.deny(await self.until(lambda: self.row()["details"].get("user_code")))
        self.assertFalse(await task)
        self.assertIn("abgelehnt", self.row()["message"])
        self.vault.set_app("twitch", "falsche-id")
        self.assertFalse(await self.bot.connect("twitch:kanal"))
        self.assertIn("Client-ID", self.row()["message"])
        self.vault.set_app("twitch", "")
        self.assertFalse(await self.bot.connect("twitch:kanal"))
        self.assertIn("zuerst", self.row()["message"])

    async def test_wrong_account_is_refused_and_the_channel_keeps_working(self):
        await self.running()
        self.assertFalse(await self.connect("twitch:jarvis", KANAL))
        self.assertEqual(self.row("twitch:jarvis")["status"], "fehler")
        self.assertIn("dein eigener Kanal", self.row("twitch:jarvis")["message"])
        self.assertTrue(await self.connect("twitch:jarvis", JARVIS))
        self.assertFalse(await self.connect("twitch:ultron", JARVIS))
        self.assertIn("benutzt schon Jarvis", self.row("twitch:ultron")["message"])
        self.assertTrue(self.bot.connected)
        self.assertTrue(await self.bot.perform(self.say()))

    async def test_failed_new_code_leaves_the_old_account(self):
        await self.running()
        self.fake.code_lasts = .1
        self.assertFalse(await self.bot.connect("twitch:kanal"))
        self.assertEqual(self.row()["status"], "verbunden")
        self.assertIn("bisherige Konto bleibt", self.row()["message"])
        self.assertTrue(self.bot.connected)

    async def test_app_with_secret(self):
        self.fake.client_secret = "geheim-fuer-test"
        await self.bot.start()
        self.assertFalse(await self.connect("twitch:kanal", KANAL))   # Found at once, not hours later.
        self.assertIn("Client Secret", self.row()["message"])
        self.vault.set_app("twitch", CLIENT_ID, "geheim-fuer-test")
        self.assertTrue(await self.connect("twitch:kanal", KANAL))
        self.fake.expire(KANAL)
        self.assertTrue(await self.bot.perform(self.say()))

    async def test_disconnect(self):
        await self.running("jarvis")
        await self.bot.disconnect("twitch:kanal")
        self.assertEqual((self.row()["status"], self.row()["account_name"]), ("getrennt", ""))
        self.assertEqual(self.vault.token("twitch:kanal"), {})
        self.assertFalse(self.bot.connected)
        self.assertEqual(self.fake.calls["POST /oauth2/revoke"], 1)
        await self.until(lambda: not self.fake.sockets)
        worked, reason = await self.attempt(self.say())
        self.assertFalse(worked)
        self.assertIn("nicht verbunden", reason)
        self.assertIn("deinen eigenen Kanal", self.row("twitch:jarvis")["message"])
        self.assertTrue(await self.connect("twitch:kanal", KANAL))
        self.assertIn("/mod jarviskonto", self.row("twitch:jarvis")["message"])

    async def test_disconnect_takes_back_a_code(self):
        await self.bot.start()
        task = asyncio.create_task(self.bot.connect("twitch:kanal"))
        code = await self.until(lambda: self.row()["details"].get("user_code"))
        await self.bot.disconnect("twitch:kanal")
        self.assertFalse(await task)
        self.assertEqual(self.row()["status"], "getrennt")
        self.fake.confirm(code, KANAL)
        await asyncio.sleep(.1)
        self.assertEqual(self.row()["status"], "getrennt")

    async def test_change_of_the_channel_account(self):
        await self.running()
        self.assertTrue(await self.connect("twitch:kanal", MODERATOR))
        self.assertEqual(self.row()["account_name"], "Moni")
        await self.until(lambda: self.bot.connected)
        await asyncio.sleep(.1)
        self.assertTrue(self.bot.connected)   # The old connection ends later and must not switch this off.


class Renewal(Case):
    async def test_many_requests_renew_once(self):
        await self.running()
        self.fake.expire(KANAL)
        results = await asyncio.gather(*[self.bot._helix(self.bot.accounts["twitch:kanal"], "GET", "users", params={"id": KANAL}) for _ in range(25)])
        self.assertEqual({status for status, _ in results}, {200})
        self.assertEqual((self.fake.calls["renew"], self.fake.calls["renewal used twice"]), (1, 0))
        self.assertEqual(self.vault.token("twitch:kanal")["access_token"], self.bot.accounts["twitch:kanal"].token["access_token"])
        self.assertTrue(self.bot.connected)

    async def test_new_pair_is_on_disk_before_it_is_used(self):
        await self.running()
        account, seen, original = self.bot.accounts["twitch:kanal"], [], self.vault.set_token

        def set_token(slot, value):
            seen.append(account.token["access_token"] != value["access_token"])
            original(slot, value)
        self.vault.set_token = set_token
        self.fake.expire(KANAL)
        await self.bot._helix(account, "GET", "users", params={"id": KANAL})
        self.assertEqual(seen, [True])

    async def test_early_renewal_without_an_error(self):
        self.fake.lifetime = 1.2
        self.sign_in("twitch:kanal", KANAL, lifetime=1.2, expires_at=time.time() + 1.2)
        self.bot = self.connector(validate=.2, stream_live=50, stream_off=50)
        await self.bot.start()
        await self.until(lambda: self.bot.connected)
        await self.until(lambda: self.fake.calls["renew"] >= 2)
        self.assertEqual(self.fake.calls["renewal used twice"], 0)
        self.assertGreater(self.fake.calls["GET /oauth2/validate"], 2)
        self.assertTrue(self.bot.connected)
        self.assertEqual(self.fake.calls["socket"], 1)   # The reading connection survives a renewal.
        self.assertEqual(self.fake.calls[401], 0)        # Nobody ever used a dead access.

    async def test_stopping_in_the_middle_of_a_renewal_keeps_the_new_pair(self):
        await self.running()
        self.fake.expire(KANAL)
        task = asyncio.create_task(self.bot.perform(self.say()))
        await self.until(lambda: self.fake.calls["renew"])
        await self.bot.stop()
        await asyncio.gather(task, return_exceptions=True)
        self.assertIn(self.vault.token("twitch:kanal")["access_token"], self.fake.access)

    async def test_a_cancelled_request_does_not_interrupt_the_renewal(self):
        await self.running()
        self.fake.expire(KANAL)
        task = asyncio.create_task(self.bot.perform(self.say()))
        await self.until(lambda: self.fake.calls["renew"])
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        self.assertTrue(await self.bot.perform(self.say()))
        self.assertEqual((self.fake.calls["renew"], self.fake.calls["renewal used twice"]), (1, 0))

    async def test_disconnect_during_a_renewal_stays_disconnected(self):
        await self.running()
        self.fake.expire(KANAL)
        task = asyncio.create_task(self.bot.perform(self.say()))
        await self.until(lambda: self.fake.calls["renew"])
        await self.bot.disconnect("twitch:kanal")
        self.assertFalse(await task)
        self.assertEqual(self.vault.token("twitch:kanal"), {})
        self.assertEqual(self.row()["status"], "getrennt")

    async def test_the_hourly_check_finds_the_end_and_stops(self):
        self.bot = self.connector(validate=.1)
        await self.running()
        self.fake.end_sign_in(KANAL)
        await self.until(lambda: self.row()["status"] == "fehler")
        await asyncio.sleep(.1)
        calls = sum(self.fake.calls.values())
        await asyncio.sleep(.4)
        self.assertEqual(sum(self.fake.calls.values()), calls)
        self.assertNotIn("unerwarteter Fehler", " ".join(self.records))

    async def test_website_disconnected_the_account_behind_our_back(self):
        self.bot = self.connector(validate=.1)
        await self.running()
        self.vault.remove_token("twitch:kanal")
        await self.until(lambda: self.row()["status"] == "getrennt")
        await asyncio.sleep(.3)
        self.assertFalse(self.bot.connected)
        self.assertEqual(self.fake.sockets, {})
        self.assertNotIn("unerwarteter Fehler", " ".join(self.records))

    async def test_ended_sign_in_says_so_once_and_never_loops(self):
        await self.running("jarvis")
        self.fake.end_sign_in(KANAL)
        worked, reason = await self.attempt(Action("pause", "twitch", user_id=VIEWER, seconds=60))
        self.assertFalse(worked)
        self.assertIn("neu verbinden", reason)
        self.assertEqual(self.row()["status"], "fehler")
        self.assertIn("neu verbinden", self.row()["message"])
        self.assertEqual(self.row()["account_name"], "Streamer")
        self.assertFalse(self.bot.connected)
        self.assertEqual(self.vault.token("twitch:kanal"), {})
        calls = sum(self.fake.calls.values())
        await asyncio.sleep(.3)
        self.assertLessEqual(sum(self.fake.calls.values()) - calls, 1)
        self.assertEqual(self.row("twitch:jarvis")["status"], "verbunden")
        again = self.connector()
        await again.start()
        self.assertEqual(self.row()["status"], "fehler")

    async def test_revocation_message_ends_the_sign_in(self):
        await self.running()
        self.fake.end_sign_in(KANAL)
        await self.fake.end_subscriptions("authorization_revoked")
        await self.until(lambda: self.row()["status"] == "fehler")
        self.assertEqual(self.fake.calls["renew"], 1)

    async def test_twitch_is_down_for_a_while(self):
        await self.running()
        self.fake.expire(KANAL)
        self.fake.broken["/oauth2/token"] = [(503, {})]
        self.assertFalse(await self.bot.perform(self.say()))
        self.assertEqual(self.row()["status"], "verbunden")
        await asyncio.sleep(.25)
        self.assertTrue(await self.bot.perform(self.say()))
        self.assertEqual(self.fake.calls["renewal used twice"], 0)

    async def test_disk_full_keeps_working_and_saves_later(self):
        await self.running()
        original, account = self.vault.set_token, self.bot.accounts["twitch:kanal"]
        self.vault.set_token = lambda *_: (_ for _ in ()).throw(OSError("voll"))
        self.fake.expire(KANAL)
        real_sleep = asyncio.sleep
        twitch.asyncio.sleep, patched = (lambda seconds: real_sleep(min(seconds, .01))), twitch.asyncio.sleep
        try:
            await self.bot._renew(account, account.token["access_token"])
        finally:
            twitch.asyncio.sleep = patched
        self.assertTrue(account.unsaved)
        self.vault.set_token = original
        await self.bot._check(account)
        self.assertEqual(self.vault.token("twitch:kanal")["access_token"], account.token["access_token"])


class Reading(Case):
    async def test_levels_text_and_own_accounts(self):
        await self.running("jarvis")
        await self.fake.chat(VIEWER, "hallo", badges=["subscriber"])
        await self.fake.chat(VIEWER, "vip", badges=["subscriber", "vip"])
        await self.fake.chat(MODERATOR, "chef", badges=["lead_moderator"])
        await self.fake.chat(VIEWER, "gründer", badges=["founder", "etwas-neues"])
        await self.fake.chat(KANAL, "ich selbst")
        await self.fake.chat(VIEWER, "\x01ACTION winkt allen\x01")
        await self.fake.chat(VIEWER, "@Moni !discord", reply={"parent_user_name": "Moni", "parent_user_login": "moni"})
        await self.fake.chat(VIEWER, "@JarvisKonto schick den Link")
        await self.fake.chat(JARVIS, "Hier ist der Link")
        await self.until(lambda: len(self.heard) == 9)
        self.assertEqual([(m.level, m.text) for m in self.heard], [
            ("abo", "hallo"), ("vip", "vip"), ("mod", "chef"), ("abo", "gründer"), ("besitzer", "ich selbst"), ("alle", "winkt allen"),
            ("alle", "!discord"), ("alle", "@Jarvis schick den Link"), ("alle", "Hier ist der Link")])
        self.assertEqual([m.own_bot for m in self.heard], [False] * 8 + [True])
        first = self.heard[0]
        self.assertEqual((first.platform, first.user_id, first.name, first.login), ("twitch", VIEWER, "Max_Muster", "max_muster"))
        self.assertAlmostEqual(first.created, time.time(), delta=5)

    async def test_duplicates_foreign_channels_and_emotes(self):
        await self.running()
        await self.fake.chat(VIEWER, "einmal", identity="c1", notice="n1")
        await self.fake.chat(VIEWER, "einmal", identity="c1", notice="n1")
        await self.fake.chat(VIEWER, "einmal", identity="c1", notice="n2")
        await self.fake.chat(VIEWER, "fremd", source_broadcaster_user_id="7777")
        await self.fake.chat(VIEWER, "Kappa Kappa", source_broadcaster_user_id=KANAL,
                             message={"text": "Kappa Kappa", "fragments": [{"type": "emote", "text": "Kappa"}, {"type": "text", "text": " "}, {"type": "emote", "text": "Kappa"}]})
        await self.until(lambda: len(self.heard) >= 2)
        await asyncio.sleep(.05)
        self.assertEqual([(m.text, m.emotes) for m in self.heard], [("einmal", 0), ("Kappa Kappa", 2)])

    async def test_bot_message_through_the_channel_is_not_the_streamer(self):
        await self.running()
        self.assertTrue(await self.bot.perform(self.say("Mein Discord: https://discord.gg/abc")))
        await self.fake.chat(KANAL, "jarvis danke dir")
        await self.until(lambda: len(self.heard) == 2)
        self.assertEqual([m.own_bot for m in self.heard], [True, False])

    async def test_moved_connection_loses_and_doubles_nothing(self):
        await self.running()
        old = await self.fake.ask_reconnect()
        for number in range(5):
            await self.fake.chat(VIEWER, f"alt {number}", ws=old)
        await self.until(lambda: self.fake.calls["socket"] == 2)
        await self.fake.chat(VIEWER, "spaet", ws=old)
        for number in range(5):
            await self.fake.chat(VIEWER, f"neu {number}")
        await self.until(lambda: len(self.heard) == 11)
        self.assertEqual(len({m.text for m in self.heard}), 11)
        await self.until(lambda: old.closed)
        self.assertEqual(self.fake.calls["POST /helix/eventsub/subscriptions"], 5)   # No new subscriptions.
        self.assertTrue(self.bot.connected)

    async def test_lost_keepalive_opens_a_new_connection(self):
        self.fake.keepalive = .3
        self.fake.live = twitch.datetime.now(twitch.timezone.utc).isoformat()
        await self.running()
        await asyncio.sleep(.8)
        self.assertEqual(self.fake.calls["socket"], 1)   # Signs of life are enough.
        self.fake.silent, self.fake.title = True, "Neuer Titel"
        await self.until(lambda: self.fake.calls["socket"] >= 2)
        self.fake.silent = False
        await self.until(lambda: self.bot.connected and len(self.fake.subscriptions) == 5)
        await self.until(lambda: self.bot.stream.title == "Neuer Titel" and self.bot.stream.live)
        await self.fake.chat(VIEWER, "noch da?")
        await self.until(lambda: self.heard)
        self.assertEqual(self.fake.calls["client spoke"], 0)

    async def test_cut_connection_and_failing_optional_part(self):
        self.fake.sub_status = {"channel.moderate": 403, "stream.online": 500}
        self.sign_in("twitch:kanal", KANAL)
        await self.bot.start()
        await self.until(lambda: {s["type"] for s in self.fake.subscriptions} == {"channel.chat.message", "stream.offline", "channel.update"})
        self.assertTrue(self.bot.connected)
        self.fake.sub_status = {}
        await self.until(lambda: len(self.fake.subscriptions) == 5)   # Tried again later.
        await self.fake.cut()
        await self.until(lambda: self.fake.calls["socket"] == 2 and len(self.fake.subscriptions) == 5)
        self.assertGreater(self.fake.pings, 0)

    async def test_chat_may_not_be_read(self):
        self.fake.sub_status = {"channel.chat.message": 403}
        self.sign_in("twitch:kanal", KANAL)
        await self.bot.start()
        await self.until(lambda: self.row()["status"] == "fehler")
        self.assertFalse(self.bot.connected)
        self.assertTrue(self.vault.token("twitch:kanal"))
        await self.bot._check(self.bot.accounts["twitch:kanal"])
        self.bot._show_account(self.bot.accounts["twitch:kanal"])     # The hourly check must not hide it.
        self.assertEqual(self.row()["status"], "fehler")
        self.fake.sub_status = {}
        await self.until(lambda: self.bot.connected and self.row()["status"] == "verbunden")

    async def test_stream_events(self):
        self.bot = self.connector(stream_trust=5, stream_live=5, stream_off=5)
        await self.running()
        self.assertFalse(self.bot.stream.live)
        await self.fake.notify("stream.online", {"broadcaster_user_id": KANAL, "type": "live", "started_at": "2026-12-30T10:00:00.123456789Z"})
        await self.until(lambda: self.bot.stream.live)
        self.assertEqual(int(self.bot.stream.started), 1798624800)
        await self.bot._look_at_stream(self.bot.accounts["twitch:kanal"])   # Twitch's list is still behind.
        self.assertTrue(self.bot.stream.live)
        await self.fake.notify("channel.update", {"title": "Jetzt Minecraft", "category_name": "Minecraft"})
        await self.until(lambda: self.bot.stream.game == "Minecraft")
        await self.fake.notify("stream.offline", {"broadcaster_user_id": KANAL})
        await self.until(lambda: not self.bot.stream.live)
        self.assertEqual(self.bot.stream.title, "Jetzt Minecraft")

    async def test_event_while_asking_for_the_stream(self):
        self.bot = self.connector(stream_trust=5, stream_live=5, stream_off=5)
        await self.running()
        await asyncio.sleep(.1)
        real = self.bot._helix

        async def slow(account, method, path, **options):
            result = await real(account, method, path, **options)
            if path == "channels":
                await self.fake.notify("stream.online", {"type": "live", "started_at": "2026-12-30T10:00:00Z"})
                await self.until(lambda: self.bot.stream.live)
            return result
        self.bot._helix = slow
        await self.bot._look_at_stream(self.bot.accounts["twitch:kanal"])
        self.assertTrue(self.bot.stream.live)

    async def test_human_moderation_is_reported_our_own_is_not(self):
        await self.running()
        self.assertTrue(await self.bot.perform(Action("pause", "twitch", "ultron", user_id=VIEWER, user_name="Max_Muster", seconds=600, reason="Links")))
        for _ in range(2):  # Delivered twice.
            await self.fake.moderated("timeout", VIEWER, MODERATOR, 300, "Ruhe", notice="n-doppelt")
        await self.fake.moderated("timeout", VIEWER, KANAL, 60, "")           # The streamer by hand.
        await self.until(lambda: len(self.pauses) == 2)
        self.assertEqual(self.pauses, [("twitch", VIEWER, "Max_Muster", 300, "Ruhe", "Moni"), ("twitch", VIEWER, "Max_Muster", 60, "", "Streamer")])
        self.assertTrue(await self.bot.perform(Action("unpause", "twitch", user_id=VIEWER)))
        await self.fake.moderated("untimeout", VIEWER, MODERATOR)
        await self.fake.moderated("ban", VIEWER, MODERATOR, reason="Schluss")
        await self.fake.moderated("shared_chat_timeout", VIEWER, MODERATOR)
        await self.until(lambda: len(self.pauses) == 3)
        self.assertEqual(self.unpauses, [("twitch", VIEWER, "Max_Muster")])
        self.assertEqual(self.pauses[-1], ("twitch", VIEWER, "Max_Muster", 0, "Schluss", "Moni"))   # 0 seconds: without an end
        self.assertIn("gesperrt (Moni)", self.store.logs()[0]["text"])

    async def test_faulty_callback_does_not_end_the_connection(self):
        def broken(message):
            self.heard.append(message)
            raise ValueError("streng geheimer Chattext")
        self.bot.on_message = broken
        await self.running()
        await self.fake.chat(VIEWER, "eins")
        await self.fake.chat(VIEWER, "zwei")
        await self.until(lambda: len(self.heard) == 2)
        self.assertTrue(self.bot.connected)
        self.assertNotIn("streng geheim", " ".join(self.records))


class Doing(Case):
    async def test_two_personas_and_fallbacks(self):
        await self.running("jarvis", "ultron")
        await self.bot.perform(self.say("eins", persona="jarvis"))
        await self.bot.perform(self.say("zwei", persona="ultron"))
        self.assertEqual([(m["sender"], m["text"]) for m in self.fake.messages], [(JARVIS, "eins"), (ULTRON, "zwei")])
        await self.bot.disconnect("twitch:ultron")
        await self.bot.perform(self.say("drei", persona="ultron"))
        self.assertEqual((self.fake.messages[-1]["sender"], self.fake.messages[-1]["text"]), (JARVIS, "Ultron: drei"))
        await self.bot.disconnect("twitch:jarvis")
        await self.bot.perform(self.say("vier", persona="ultron"))
        self.assertEqual((self.fake.messages[-1]["sender"], self.fake.messages[-1]["text"]), (KANAL, "Ultron: vier"))
        self.store.change_settings({"namen_zeigen": "nie"})
        await self.bot.perform(self.say("fünf"))
        self.assertEqual(self.fake.messages[-1]["text"], "fünf")

    async def test_a_bot_that_is_off_does_not_lend_his_account(self):
        await self.running("jarvis", "ultron")
        self.store.change_settings({"bots": {"twitch": {"ultron": False}, "youtube": {"jarvis": False}}})
        self.fake.drop[JARVIS] = "followers_only_mode"
        await self.bot.perform(self.say("eins", persona="jarvis"))
        self.assertEqual((self.fake.messages[-1]["sender"], self.fake.messages[-1]["text"]), (KANAL, "Jarvis: eins"))
        self.fake.drop.clear()
        await self.bot.disconnect("twitch:jarvis")
        await self.bot.perform(self.say("zwei", persona="jarvis"))
        self.assertEqual((self.fake.messages[-1]["sender"], self.fake.messages[-1]["text"]), (KANAL, "Jarvis: zwei"))
        self.assertNotIn(ULTRON, [m["sender"] for m in self.fake.messages])
        await self.fake.moderated("ban", VIEWER, MODERATOR)
        await self.until(lambda: self.pauses)
        self.assertEqual([entry["persona"] for entry in self.store.logs() if entry["kind"] == "bann"], ["jarvis"])
        self.store.change_settings({"bots": {"twitch": {"ultron": True}}})
        await self.bot.perform(self.say("drei", persona="jarvis"))
        self.assertEqual((self.fake.messages[-1]["sender"], self.fake.messages[-1]["text"]), (ULTRON, "Jarvis: drei"))

    async def test_name_always(self):
        await self.running("jarvis")
        self.store.change_settings({"namen_zeigen": "immer"})
        await self.bot.perform(self.say("eins"))
        self.assertEqual((self.fake.messages[-1]["sender"], self.fake.messages[-1]["text"]), (JARVIS, "Jarvis: eins"))

    async def test_blocked_bot_account_lets_the_channel_speak(self):
        await self.running("jarvis")
        self.fake.drop[JARVIS] = "followers_only_mode"
        self.assertTrue(await self.bot.perform(self.say("eins")))
        self.assertEqual((self.fake.messages[-1]["sender"], self.fake.messages[-1]["text"]), (KANAL, "Jarvis: eins"))
        self.assertIn("Follower", self.row("twitch:jarvis")["message"])
        self.assertEqual(self.row("twitch:jarvis")["status"], "verbunden")
        self.fake.drop.clear()
        await asyncio.sleep(.35)
        await self.bot.perform(self.say("zwei"))
        self.assertEqual(self.fake.messages[-1]["sender"], JARVIS)
        self.assertNotIn("Follower", self.row("twitch:jarvis")["message"])

    async def test_same_text_twice_long_text_and_dropped(self):
        await self.running()
        self.assertTrue(await self.bot.perform(self.say("Gleicher Text")))
        self.assertTrue(await self.bot.perform(self.say("Gleicher Text")))
        self.assertEqual(len(self.fake.messages), 2)
        self.assertTrue(await self.bot.perform(self.say("Wort " * 200)))
        self.assertLessEqual(len(self.fake.messages[-1]["text"]), 500)
        self.assertTrue(self.fake.messages[-1]["text"].endswith("Wort…"))
        self.fake.drop[KANAL] = "msg_rejected"
        self.assertEqual(await self.attempt(self.say("böse")), (False, "Twitch hat den Text abgelehnt"))
        await self.until(lambda: len(self.heard) == 3)
        self.assertTrue(all(m.own_bot for m in self.heard))

    async def test_answer_to_a_deleted_message(self):
        await self.running()
        self.fake.broken["/helix/chat/messages"] = [(400, {"message": "The message being replied to was not found"})]
        self.assertTrue(await self.bot.perform(self.say("trotzdem", reply_to="weg")))
        self.assertEqual(self.fake.messages[-1]["reply"], "")

    async def test_limits_are_respected(self):
        self.bot = self.connector(say_window=.6, say_gap=.02, say_wait=.5)
        await self.running("jarvis")
        account = self.bot.accounts["twitch:jarvis"]
        results = await asyncio.gather(*[self.bot.perform(self.say(f"Nummer {i}")) for i in range(40)])
        mine = [m["time"] for m in self.fake.messages if m["sender"] == JARVIS]
        for start in mine:
            self.assertLessEqual(sum(start <= other < start + .55 for other in mine), 18)
        self.assertIn(False, results)      # Too late is not sent at all.
        self.assertFalse(account.moderator)

    async def test_wait_when_twitch_says_so(self):
        await self.running()
        self.fake.broken["/helix/chat/messages"] = [(429, {"message": "too many"}, {"Ratelimit-Reset": str(int(time.time()))})]
        self.assertTrue(await self.bot.perform(self.say()))
        self.assertEqual(len(self.fake.messages), 1)

    async def test_lost_answer_is_not_sent_twice_and_not_mistaken_for_the_streamer(self):
        await self.running()
        self.fake.broken["/helix/chat/messages"] = ["lost"]
        self.assertFalse(await self.bot.perform(self.say("Jarvis hier")))
        self.assertEqual(len(self.fake.messages), 1)
        await self.until(lambda: self.heard)
        self.assertTrue(self.heard[0].own_bot)

    async def test_pause_unpause_ban_unban_delete(self):
        await self.running()
        do = lambda kind, **values: self.attempt(Action(kind, "twitch", "ultron", user_id=VIEWER, user_name="Max_Muster", **values))
        self.assertEqual(await do("pause", seconds=90, reason="Fremder Link"), (True, ""))
        self.assertEqual(self.fake.bans[-1], {"user": VIEWER, "seconds": 90, "reason": "Fremder Link", "by": KANAL})
        self.assertEqual(await do("pause", seconds=99999999), (True, ""))
        self.assertEqual(self.fake.bans[-1]["seconds"], 1209600)
        self.assertEqual(await do("pause", seconds=0), (True, ""))
        self.assertEqual(self.fake.bans[-1]["seconds"], 1)          # Never a ban for ever by mistake.
        self.assertEqual(await do("unpause"), (True, ""))
        self.assertEqual(await do("unpause"), (True, ""))           # Already free is fine.
        self.assertEqual(await do("ban", reason="Schluss"), (True, ""))
        self.assertIsNone(self.fake.bans[-1]["seconds"])
        self.assertEqual(await do("ban"), (True, ""))
        self.assertEqual(await do("pause", seconds=60), (False, "Diese Person ist schon ganz gesperrt."))
        self.assertEqual(await do("unban"), (True, ""))
        self.assertEqual(await do("delete", message_id="c-1"), (True, ""))
        self.assertFalse((await do("delete"))[0])
        self.assertEqual(self.fake.deleted, ["c-1"])                # Never the whole chat.
        self.fake.protected.add(VIEWER)
        worked, reason = await do("pause", seconds=60)
        self.assertFalse(worked)
        self.assertIn("Moderatoren", reason)

    async def test_name_from_the_website(self):
        await self.running()
        action = Action("pause", "twitch", user_name="@Max_Muster", seconds=60)
        self.assertTrue(await self.bot.perform(action))
        self.assertEqual(action.user_id, VIEWER)
        for name in ("gibtsnicht", "Max Muster", "日本"):
            worked, reason = await self.attempt(Action("ban", "twitch", user_name=name))
            self.assertFalse(worked)
            self.assertIn("gibt es auf Twitch nicht", reason)

    async def test_bot_accounts_moderate_only_as_moderators(self):
        await self.running("ultron")
        pause = lambda: self.bot.perform(Action("pause", "twitch", "ultron", user_id=VIEWER, seconds=60))
        self.assertIn("/mod ultronkonto", self.row("twitch:ultron")["message"])
        await pause()
        self.assertEqual(self.fake.bans[-1]["by"], KANAL)
        self.fake.moderators.add(ULTRON)
        await self.fake.moderated("mod", ULTRON, KANAL)
        await self.until(lambda: self.row("twitch:ultron")["message"] == "")
        await pause()
        self.assertEqual(self.fake.bans[-1]["by"], ULTRON)
        self.fake.moderators.clear()       # Taken away without a message.
        self.assertTrue(await pause())
        self.assertEqual(self.fake.bans[-1]["by"], KANAL)
        self.assertIn("/mod", self.row("twitch:ultron")["message"])
        self.assertEqual(self.pauses, [])

    async def test_moderator_known_from_the_start(self):
        self.fake.moderators.add(JARVIS)
        await self.running("jarvis")
        self.assertTrue(self.bot.accounts["twitch:jarvis"].moderator)
        self.assertEqual(self.row("twitch:jarvis")["message"], "")

    async def test_conflict_and_short_outage_are_repeated(self):
        await self.running()
        self.fake.broken["/helix/moderation/bans"] = [(409, {}), (503, {})]
        self.assertTrue(await self.bot.perform(Action("pause", "twitch", user_id=VIEWER, seconds=60)))
        self.assertEqual(len(self.fake.bans), 1)

    async def test_shoutout(self):
        await self.running()
        self.assertFalse(await self.bot.perform(Action("shoutout", "twitch", user_name="moni")))
        self.fake.live = "2026-12-30T10:00:00Z"
        self.assertTrue(await self.bot.perform(Action("shoutout", "twitch", user_name="moni")))
        self.assertEqual(self.fake.shoutouts, [MODERATOR])


class Restart(Case):
    async def test_everything_is_back_without_a_new_sign_in(self):
        await self.running("jarvis")
        await self.bot.stop()
        self.assertFalse(self.bot.connected)
        self.assertEqual(self.row()["status"], "verbunden")
        self.bot = self.connector()
        await self.bot.start()
        await self.until(lambda: self.bot.connected)
        self.assertTrue(await self.bot.perform(self.say()))
        self.assertEqual(self.fake.calls["POST /oauth2/device"], 0)
        await self.bot.start()             # Starting twice is harmless.
        await self.until(lambda: self.bot.connected and len(self.fake.sockets) == 1)

    async def test_open_code_is_taken_back(self):
        self.store.set_connection("twitch:jarvis", "wartet", details={"user_code": "ALT"})
        await self.bot.start()
        self.assertEqual((self.row("twitch:jarvis")["status"], self.row("twitch:jarvis")["details"]), ("getrennt", {}))

    async def test_no_access_data_in_the_log(self):
        await self.running("jarvis")
        self.fake.expire(KANAL)
        await self.bot.perform(self.say("ganz geheimer Text"))
        self.fake.end_sign_in(KANAL)
        await self.bot.perform(self.say("ganz geheimer Text"))
        self.assertTrue(self.records)
        text = " ".join(self.records)
        for hidden in ("access-", "renew-", "geheimer Text", CLIENT_ID):
            self.assertNotIn(hidden, text)


if __name__ == "__main__":
    unittest.main()
