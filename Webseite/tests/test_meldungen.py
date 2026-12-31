"""Stream messages in Discord: Jarvis asks Twitch with the sign-in the chat bot keeps. Against a local fake, never the real Twitch."""
from __future__ import annotations

import asyncio
import json
import logging
import os
import shutil
import sys
import tempfile
import time
import unittest
from contextlib import suppress
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import common

sys.path.insert(0, str(common.REPO / "Chatbot/tests"))

import aiohttp  # noqa: E402
import discord  # noqa: E402
from botapp import notifications  # noqa: E402
from botapp.config import Config  # noqa: E402
from botapp.dashboard_auth import filter_snapshots  # noqa: E402
from botapp.dashboard_bridge import DashboardBridge  # noqa: E402
from botapp.discord_client import DiscordBot  # noqa: E402
from botapp.notifications import AccessMissing, Fetcher  # noqa: E402
from botapp.service import Service  # noqa: E402
from botapp.store import Store  # noqa: E402
from fake_twitch import CLIENT_ID, JARVIS, KANAL, FakeTwitch  # noqa: E402
from fake_youtube import CLIENT_SECRET, FakeClock, FakeYouTube  # noqa: E402
from fake_youtube import CLIENT_ID as GOOGLE_ID  # noqa: E402
from social import twitch, youtube  # noqa: E402
from social.store import SocialStore  # noqa: E402
from social.vault import Vault  # noqa: E402

GUILD, ROOM = 100000000000000001, 100000000000000002
SOURCE = {"platform": "twitch", "account": "streamer", "enabled": True}
FAST = twitch.Timing(request=1, keepalive=10, grace=.2, welcome=1, handover=.8, validate=30, renew_gap=.05, retry=.02, backoff=(.05, .05, .1),
                     refused=.2, stream_live=.15, stream_off=.15, stream_trust=.1, say_gap=.02, poll_floor=.01, mute=.3)
logging.getLogger("asyncio").setLevel(logging.ERROR)


class Case(unittest.IsolatedAsyncioTestCase):
    loop_factory = asyncio.SelectorEventLoop

    async def asyncSetUp(self):
        asyncio.get_running_loop().set_debug(False)
        folder = tempfile.TemporaryDirectory(prefix="meldungen-test-")
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.fake = FakeTwitch()
        await self.fake.open()
        self.addAsyncCleanup(self.fake.shut)
        keys = {key: "" for key in ("TWITCH_CLIENT_ID", "TWITCH_CLIENT_SECRET", "YOUTUBE_API_KEY", "TIKTOK_ACCESS_TOKEN", "TIKTOK_REFRESH_TOKEN")}
        for change in (patch.dict(os.environ, {"DCBOTS_DASHBOARD_DIR": str(self.folder), **keys}),
                       patch.object(notifications, "TWITCH_AUTH", f"http://{self.fake.base}/oauth2"),
                       patch.object(notifications, "RENEWAL_PAUSE", 0),
                       patch.object(notifications, "TWITCH_API", f"http://{self.fake.base}/helix")):
            change.start()
            self.addCleanup(change.stop)
        self.vault = Vault()  # The same place the chat bot uses, not a path made up for the test.
        self.session = aiohttp.ClientSession()
        self.addAsyncCleanup(self.session.close)
        self.fetcher = Fetcher(self.session)

    def sign_in(self, slot="twitch:kanal", user=KANAL, **changes):
        pair = self.fake.give(user, twitch.scopes_for(slot.split(":")[1]))
        self.vault.set_token(slot, {"access_token": pair["access_token"], "refresh_token": pair["refresh_token"], "client_id": CLIENT_ID, "user_id": user,
                                    "login": self.fake.users[user][0], "scopes": pair["scope"], "lifetime": 14400, "expires_at": time.time() + 14400, **changes})
        return pair

    def go_live(self, identity="s1"):
        self.fake.live, self.fake.stream_id = "2026-12-31T18:00:00Z", identity


class Access(Case):
    async def test_nothing_connected_is_said_plainly_and_costs_no_request(self):
        self.assertEqual(self.fetcher.access(), {"twitch": "fehlt", "tiktok": "fehlt", "youtube_live": "fehlt", "youtube_andere": []})
        with self.assertRaisesRegex(AccessMissing, "noch nicht verbunden"):
            await self.fetcher.twitch("streamer")
        self.assertFalse(self.fake.calls)

    async def test_the_connection_of_the_website_is_enough(self):
        self.sign_in()
        self.assertEqual(await self.fetcher.twitch("streamer"), [])
        self.go_live()
        item = (await self.fetcher.twitch("streamer"))[0]
        self.assertEqual((item.id, item.title, item.creator, item.kind, item.url), ("s1", "Testtitel", "Streamer", "live", "https://www.twitch.tv/streamer"))
        self.assertIn("1280x720", item.thumbnail_url)
        self.assertEqual(await self.fetcher.twitch("jemand_anderes"), [])
        self.assertEqual(self.fetcher.access()["twitch"], "da")

    async def test_the_file_is_only_read_and_never_renewed(self):
        pair = self.sign_in()
        before = self.vault.path.read_bytes()
        self.fake.expire(KANAL)
        with self.assertRaisesRegex(AccessMissing, "nimmt die gespeicherte Anmeldung") as caught:
            await self.fetcher.twitch("streamer")
        self.assertEqual((before, self.fake.calls["POST /oauth2/token"]), (self.vault.path.read_bytes(), 0))
        self.assertEqual(self.fake.calls["GET /helix/streams"], 2)  # A second look, not an endless one.
        self.assertNotIn(pair["access_token"], str(caught.exception))
        self.assertEqual(self.fetcher.access()["twitch"], "gestoert")
        self.sign_in()  # Renewed or connected again: the website may say so at once, also without a source that asks.
        self.assertEqual(self.fetcher.access()["twitch"], "da")
        self.assertEqual(await self.fetcher.twitch("streamer"), [])

    async def test_renewed_between_reading_and_asking(self):
        self.sign_in()
        self.fake.expire(KANAL)
        old = self.vault.path.read_bytes()
        self.sign_in()
        new = self.vault.path.read_bytes()
        self.vault.path.write_bytes(old)
        self.go_live()
        real = notifications.twitch_login

        def reading():
            found = real()
            self.vault.path.write_bytes(new)
            return found
        with patch.object(notifications, "twitch_login", reading):
            self.assertEqual(len(await self.fetcher.twitch("streamer")), 1)

    async def test_disconnecting_the_channel_ends_it_even_with_an_account_for_jarvis(self):
        self.sign_in()
        self.sign_in("twitch:jarvis", JARVIS)
        self.vault.remove_token("twitch:kanal")
        self.go_live()
        self.assertEqual(self.fetcher.access()["twitch"], "fehlt")
        with self.assertRaises(AccessMissing):
            await self.fetcher.twitch("streamer")

    async def test_an_old_sign_in_or_a_broken_file_is_not_called_missing(self):
        self.sign_in(expires_at=time.time() - 5)
        self.assertEqual(self.fetcher.access()["twitch"], "gestoert")
        for broken in ("{", "[]", '{"tokens": 5}', '{"tokens": {"twitch:kanal": "x"}}', '{"tokens": {"twitch:kanal": {"client_id": "a", "access_token": "b", "expires_at": "bald"}}}'):
            self.vault.path.write_text(broken, encoding="utf-8")
            self.assertEqual(self.fetcher.access()["twitch"], "gestoert", broken)
            with self.assertRaises(AccessMissing):
                await self.fetcher.twitch("streamer")

    async def test_an_own_app_still_works(self):
        self.fake.client_secret = "geheim"
        with patch.dict(os.environ, {"TWITCH_CLIENT_ID": CLIENT_ID, "TWITCH_CLIENT_SECRET": "geheim"}):
            app = {"access_token": self.fake.give(KANAL, [])["access_token"], "expires_in": 5000}
            self.fake.broken["/oauth2/token"].append((200, app))
            self.go_live()
            self.assertEqual(len(await self.fetcher.twitch("streamer")), 1)
            self.assertEqual(self.fetcher.access()["twitch"], "da")
            self.fetcher.token = None
            self.fake.broken["/oauth2/token"].append((403, {"message": "invalid client secret"}))
            with self.assertRaisesRegex(AccessMissing, "eigene App"):
                await self.fetcher.twitch("streamer")
            self.assertEqual(self.fetcher.access()["twitch"], "gestoert")

    async def test_tiktok_counts_only_while_it_works(self):
        self.fetcher.tiktok_auth = {"access_token": "x", "expires_at": time.time() + 900}
        self.assertEqual(self.fetcher.access()["tiktok"], "da")
        self.fetcher.tiktok_auth["expires_at"] = time.time() - 5
        self.assertEqual(self.fetcher.access()["tiktok"], "fehlt")
        with patch.dict(os.environ, {"TIKTOK_CLIENT_KEY": "k", "TIKTOK_CLIENT_SECRET": "s", "TIKTOK_REFRESH_TOKEN": "r"}):
            self.assertEqual(self.fetcher.access()["tiktok"], "da")


class WithJarvis(Case):
    """The real Discord bot, only Discord itself is made up."""

    async def asyncSetUp(self):
        await super().asyncSetUp()
        home = self.folder / "jarvis"
        (home / "data").mkdir(parents=True)
        shutil.copy(common.REPO / "Jarvis/config.json", home)
        self.store = Store(":memory:")
        self.addCleanup(self.store.db.close)
        self.bot = DiscordBot(Service(Config(home), self.store))
        self.bot.notifications = notifications.Notifications(self.store, self.fetcher)
        self.room = MagicMock(spec=discord.TextChannel, id=ROOM)
        self.room.guild = SimpleNamespace(id=GUILD)
        self.room.send = AsyncMock(return_value=SimpleNamespace(id=5))
        self.guild = SimpleNamespace(id=GUILD, name="Testserver", voice_channels=[], stage_channels=[], afk_channel=None, me=None, member_count=2,
                                     get_channel=lambda identity: self.room if identity == ROOM else None, get_member=lambda _: None)
        self.store.save_settings(GUILD, {"sources": [SOURCE], "channels": {"twitch": ROOM}, "poll_seconds": 30})
        self.clock = 1000.0
        for name in ("flush_moderation", "flush_events", "repair_event_links"):
            setattr(self.bot, name, AsyncMock())

    async def check(self):
        """One regular round of Jarvis, two minutes after the last one."""
        self.clock += 120
        await self.bot.maintain_guild(self.guild, datetime.now(timezone.utc), 0, self.clock)
        return self.room.send.await_count


class FromConnectingToDiscord(WithJarvis):
    """The whole way: the streamer confirms the code, the chat bot stores the sign-in, Jarvis writes into Discord."""

    async def test_connect_go_live_and_the_message_arrives_once(self):
        with self.assertLogs("botapp.discord_client", "INFO") as heard:
            for _ in range(5):
                self.assertEqual(await self.check(), 0)
            self.vault.set_app("twitch", CLIENT_ID)
            social = SocialStore(":memory:")
            self.addCleanup(social.close)
            base = self.fake.base
            chat = twitch.TwitchConnector(social, self.vault, timing=FAST, on_message=lambda _: None,
                                          endpoints=twitch.Endpoints(f"http://{base}/oauth2", f"http://{base}/helix", f"ws://{base}/ws"))
            self.addAsyncCleanup(chat.stop)
            await chat.start()
            connecting = asyncio.create_task(chat.connect("twitch:kanal"))
            while social.connection("twitch:kanal")["status"] != "wartet":
                await asyncio.sleep(.01)
            self.fake.confirm(social.connection("twitch:kanal")["details"]["user_code"], KANAL)
            await asyncio.wait_for(connecting, 5)
            self.assertEqual(await self.check(), 0)  # Connected, but not live.
            self.go_live()
            self.assertEqual(await self.check(), 1)
            self.assertEqual(await self.check(), 1)
            # The chat bot renews, Jarvis goes on with the new access without a word.
            old = self.vault.token("twitch:kanal")["access_token"]
            account = chat.accounts["twitch:kanal"]
            await chat._renew(account, old)
            self.assertNotEqual(self.vault.token("twitch:kanal")["access_token"], old)
            self.go_live("s2")
            self.assertEqual(await self.check(), 2)
            # Disconnected on the website: Jarvis stops as well.
            await chat.disconnect("twitch:kanal")
            self.go_live("s3")
            self.assertEqual(await self.check(), 2)
        embed = self.room.send.await_args.kwargs["embed"]
        self.assertEqual((embed.url, "Twitch" in embed.title), ("https://www.twitch.tv/streamer", True))
        lines = [line for line in heard.output if "Inhaltsquelle" in line]
        self.assertEqual(len(lines), 3, lines)  # Begins, ends, begins again. It used to be one line per round.
        self.assertIn("noch nicht verbunden", lines[0])
        self.assertIn("wieder erreichbar", lines[1])
        self.assertNotIn(old, "".join(heard.output))

    async def test_a_short_fault_does_not_cancel_a_waiting_message(self):
        self.store.save_settings(GUILD, {"sources": [{**SOURCE, "delay_seconds": 600}], "channels": {"twitch": ROOM}, "poll_seconds": 30})
        self.sign_in()
        self.go_live()
        self.assertEqual(await self.check(), 0)
        due = lambda: self.bot.notifications.next_due(GUILD, SOURCE)  # noqa: E731
        first = due()
        self.assertTrue(first)
        self.fake.expire(KANAL)
        with suppress(AccessMissing):
            await self.check()
        self.assertEqual(due(), first)
        self.sign_in()
        with patch("botapp.notifications.time.time", return_value=time.time() + 601):
            self.assertEqual(await self.check(), 1)


class YouTubeStreams(WithJarvis):
    """The chat bot looks at YouTube anyway and writes down what is public. Jarvis reads that and asks nobody."""
    CHANNEL, OTHER, STREAM = "UC" + "a" * 22, "UC" + "b" * 22, "abcdefghij1"

    async def asyncSetUp(self):
        await super().asyncSetUp()
        self.time = FakeClock()
        change = patch("botapp.notifications.time.time", self.time)
        change.start()
        self.addCleanup(change.stop)
        self.social = SocialStore(self.folder / "social.sqlite", clock=self.time)
        self.addCleanup(self.social.close)
        self.google = await FakeYouTube(self.time).__aenter__()
        self.addAsyncCleanup(self.google.__aexit__)
        self.google.people["streamer"]["id"] = self.CHANNEL
        self.vault.set_app("youtube", GOOGLE_ID, CLIENT_SECRET)
        self.feed = []
        self.fetcher.youtube = AsyncMock(side_effect=lambda _: list(self.feed))
        self.source = {"platform": "youtube", "account": self.CHANNEL, "enabled": True, "livestreams": True}
        self.settings()
        self.chat = None

    def settings(self, **changes):
        self.store.save_settings(GUILD, {"sources": [{**self.source, **changes}], "channels": {"videos": ROOM, "youtube_streams": ROOM}, "poll_seconds": 30})

    async def connect(self):
        self.vault.set_token("youtube:kanal", self.google.tokens_for("streamer"))
        self.chat = youtube.YouTubeConnector(self.social, self.vault, on_message=lambda _: None, clock=self.time, sleep=self.time.sleep,
                                             api=self.google.api, auth=self.google.auth)
        await self.chat.start()
        self.addAsyncCleanup(self.chat.stop)
        await self.time.run(3)

    async def minutes(self, count=1):
        """Time passes for everybody. -> titles of the messages in Discord so far"""
        for _ in range(count):
            if self.chat:
                await self.time.run(60)
            else:
                self.time.now += 60
            self.clock += 60
            await self.bot.maintain_guild(self.guild, datetime.now(timezone.utc), 0, self.clock)
        return [call.kwargs["embed"].title for call in self.room.send.await_args_list]

    def video(self, identity=STREAM, title="Bauen mit Freunden"):
        return notifications.Item(identity, title, f"https://www.youtube.com/watch?v={identity}", "Beispielkanal")

    async def test_connect_go_live_and_one_message_arrives(self):
        with self.assertLogs("botapp.discord_client", "INFO") as heard:
            self.assertEqual(await self.minutes(3), [])
            self.assertEqual(self.fetcher.access()["youtube_live"], "fehlt")
            await self.connect()
            self.assertEqual(await self.minutes(3), [])
            self.assertEqual(self.fetcher.access()["youtube_live"], "da")
            self.google.go_live(video=self.STREAM)
            asked = len(self.google.calls)
            self.feed = [self.video()]  # The public feed lists the stream as well, here even before the chat bot saw it.
            titles = await self.minutes(4)
            self.assertEqual(len(titles), 1, titles)
            self.assertIn("Livestream", titles[0])
            embed = self.room.send.await_args.kwargs["embed"]
            self.assertEqual(embed.url, "https://www.youtube.com/watch?v=" + self.STREAM)
            self.assertIn("Bauen mit Freunden", embed.description)
            self.google.end_live()
            self.assertEqual(await self.minutes(8), titles)  # Neither the end nor the recording is news.
            self.assertFalse([call for call in self.google.calls[asked:] if "search" in str(call)])
        lines = [line for line in heard.output if "Inhaltsquelle" in line]
        self.assertEqual(len(lines), 2, lines)
        self.assertIn("YouTube ist noch nicht verbunden", lines[0])

    async def test_unlisted_and_private_streams_never_reach_discord(self):
        await self.connect()
        for hidden in ("unlisted", "private", None):
            self.google.go_live(video=self.STREAM, privacy=hidden)
            self.assertEqual(await self.minutes(4), [], hidden)
            self.assertEqual(self.social.meta("youtube_live")["streams"], [])
        self.google.live["privacy"] = "public"  # Switched to public in the middle of the stream.
        self.assertEqual(len(await self.minutes(4)), 1)

    async def test_hidden_during_the_waiting_time(self):
        self.settings(delay_seconds=600)
        await self.connect()
        self.google.go_live(video=self.STREAM)
        self.assertEqual(await self.minutes(5), [])
        self.assertTrue(self.bot.notifications.next_due(GUILD, self.source, live=True))
        self.google.live["privacy"] = "unlisted"
        self.assertEqual(await self.minutes(15), [])

    async def test_without_a_live_chat_it_is_still_a_stream(self):
        await self.connect()
        self.google.go_live(video=self.STREAM, chat_on=False)
        self.assertEqual(len(await self.minutes(4)), 1)

    async def test_ordinary_videos_arrive_once_and_soon(self):
        await self.connect()
        self.feed = [self.video("altesvideo1", "Alt")]
        self.assertEqual(await self.minutes(2), [])  # The first look only remembers.
        self.feed.insert(0, self.video("neuesvideo1", "Neu"))
        titles = await self.minutes(12)  # The chat bot first makes sure that it is no planned stream.
        self.assertEqual(len(titles), 1)
        self.assertIn("Video", titles[0])
        self.assertEqual(await self.minutes(5), titles)

    async def test_ordinary_videos_do_not_wait_for_a_chat_bot_that_is_off(self):
        self.feed = [self.video("altesvideo1", "Alt")]
        await self.minutes(2)
        self.feed.insert(0, self.video("neuesvideo1", "Neu"))
        self.assertEqual(len(await self.minutes(2)), 1)

    async def test_a_silent_chat_bot_means_unknown_and_not_over(self):
        self.settings(delay_seconds=1500)
        await self.connect()
        self.google.go_live(video=self.STREAM)
        await self.minutes(4)
        due = self.bot.notifications.next_due(GUILD, self.source, live=True)
        await self.chat.stop()
        self.chat = None
        self.assertEqual(await self.minutes(15), [])
        self.assertEqual(self.fetcher.access()["youtube_live"], "gestoert")
        self.assertEqual(self.bot.notifications.next_due(GUILD, self.source, live=True), due)
        await self.connect()
        self.assertEqual(len(await self.minutes(12)), 1)

    async def test_another_channel_is_not_mistaken_for_this_one(self):
        self.settings(account=self.OTHER)
        await self.connect()
        self.google.go_live(video=self.STREAM)
        self.assertEqual(await self.minutes(4), [])
        self.assertEqual(self.fetcher.access([{**self.source, "account": self.OTHER}, self.source])["youtube_andere"], [self.OTHER])
        with self.assertRaisesRegex(AccessMissing, "anderer YouTube-Kanal"):
            await self.fetcher.youtube_live(self.OTHER)

    async def test_disconnected_or_needing_help(self):
        await self.connect()
        await self.minutes(2)
        self.social.set_connection("youtube:kanal", "fehler", message="Bitte neu verbinden.")
        self.assertEqual(self.fetcher.access()["youtube_live"], "hilfe")
        await self.chat.disconnect("youtube:kanal")
        self.assertEqual(self.fetcher.access()["youtube_live"], "fehlt")
        self.google.go_live(video=self.STREAM)
        self.assertEqual(await self.minutes(3), [])

    def second(self, identity="zweiterstr1", **changes):
        return {"id": identity, "chat": "chat2", "title": "Zweiter", "viewers": 1, "started": self.time(), "chat_on": True, "ended": 0, "privacy": "public", **changes}

    async def test_a_second_stream_is_watched_as_well(self):
        self.settings(delay_seconds=1800)
        await self.connect()
        self.google.others = [self.second()]
        self.google.go_live(video=self.STREAM)
        await self.minutes(3)
        self.assertEqual(len(self.social.meta("youtube_live")["streams"]), 2)
        self.google.others[0]["privacy"] = "private"
        self.assertEqual(len(await self.minutes(32)), 1)
        self.assertIn(self.STREAM, self.room.send.await_args.kwargs["embed"].url)

    async def test_a_new_stream_while_the_old_chat_is_still_read(self):
        await self.connect()
        self.google.go_live(video=self.STREAM)
        self.assertEqual(len(await self.minutes(4)), 1)
        self.google.others = [self.second()]
        self.feed = [self.video("zweiterstr1", "Zweiter"), self.video()]
        titles = await self.minutes(6)
        self.assertEqual((len(titles), all("Livestream" in title for title in titles)), (2, True), titles)

    async def test_without_a_place_for_streams_the_recording_arrives_as_a_video(self):
        self.store.save_settings(GUILD, {"sources": [self.source], "channels": {"videos": ROOM}, "poll_seconds": 30})
        await self.connect()
        self.feed = [self.video("altesvideo1")]
        await self.minutes(2)
        self.google.go_live(video=self.STREAM)
        self.feed.insert(0, self.video())
        self.assertEqual(await self.minutes(15), [])
        self.google.end_live()
        self.assertEqual(len(await self.minutes(15)), 1)

    async def test_a_rehearsal_is_not_a_stream(self):
        await self.connect()
        self.google.go_live(video=self.STREAM)
        self.google.live["cycle"] = "testing"
        self.assertEqual(await self.minutes(4), [])

    async def test_a_planned_stream_is_no_new_video(self):
        await self.connect()
        self.feed = [self.video("altesvideo1")]
        await self.minutes(2)
        self.google.planned = [self.STREAM]
        self.feed.insert(0, self.video())
        self.assertEqual(await self.minutes(30), [])
        self.google.planned = []
        self.google.go_live(video=self.STREAM)
        titles = await self.minutes(8)
        self.assertEqual((len(titles), "Livestream" in titles[0]), (1, True), titles)

    async def test_no_second_message_when_the_chat_bot_was_away(self):
        for waiting in (0, 1500):
            with self.subTest(waiting):
                self.room.send.reset_mock()
                self.settings(delay_seconds=waiting)
                self.feed = [self.video("altesvideo1")]
                identity = f"stream{waiting:05}"
                if not waiting:
                    await self.minutes(2)  # Never connected so far: the stream arrives as a video.
                    self.google.go_live(video=identity)
                else:
                    self.google.go_live(video=identity, chat="chat9")
                    await self.minutes(4)
                    await self.chat.stop()
                    self.chat = None
                self.feed.insert(0, self.video(identity))
                self.assertEqual(len(await self.minutes(15)), 0 if waiting else 1)
                await self.connect()
                self.assertEqual(len(await self.minutes(15)), 1)

    async def test_hours_old_knowledge_is_not_fresh_after_a_restart(self):
        self.settings(delay_seconds=1200)
        await self.connect()
        self.google.go_live(video=self.STREAM)
        await self.minutes(3)
        await self.chat.stop()
        self.chat = None
        self.time.now += 3 * 3600
        self.social.set_connection("youtube:kanal", "verbunden", message="neu gestartet")
        self.assertEqual(await self.minutes(5), [])
        with self.assertRaises(AccessMissing):
            await self.fetcher.youtube_live(self.CHANNEL)

    async def test_videos_arrive_even_if_planned_streams_cannot_be_asked(self):
        await self.connect()
        self.feed = [self.video("altesvideo1")]
        await self.minutes(2)
        note = self.social.meta("youtube_live")
        self.chat._tell_discord = AsyncMock(side_effect=lambda kanal, _: self.social.set_meta("youtube_live", {**note, "looked": self.time(), "planned_at": 0}))
        self.feed.insert(0, self.video("neuesvideo1"))
        self.assertEqual(len(await self.minutes(13)), 1)

    async def test_own_key_is_only_asked_for_other_channels_and_rarely(self):
        with patch.dict(os.environ, {"YOUTUBE_API_KEY": "schluessel"}):
            self.assertTrue(self.fetcher.live_costs(self.CHANNEL))
            await self.connect()
            await self.minutes(2)
            self.assertFalse(self.fetcher.live_costs(self.CHANNEL))
            self.assertTrue(self.fetcher.live_costs(self.OTHER))
            self.assertEqual(self.fetcher.access([{**self.source, "account": self.OTHER}])["youtube_andere"], [])
            self.settings(account=self.OTHER)
            self.fetcher.youtube_live = AsyncMock(return_value=[])
            await self.minutes(29)
            self.assertEqual(self.fetcher.youtube_live.await_count, 1)

    async def test_odd_data_is_not_an_answer(self):
        await self.connect()
        await self.minutes(2)
        for odd in ([], "x", {"channel": self.CHANNEL, "looked": "bald"}, {"channel": self.CHANNEL, "looked": self.time(), "streams": [{"id": 5}]}, {"channel": self.CHANNEL, "looked": self.time(), "streams": 3}):
            self.social.set_meta("youtube_live", odd)
            with self.subTest(odd), self.assertRaises(AccessMissing):
                await self.fetcher.youtube_live(self.CHANNEL)
        (self.folder / "social.sqlite").rename(self.folder / "weg.sqlite") if os.name == "posix" else None
        self.assertIn(self.fetcher.access()["youtube_live"], {"fehlt", "gestoert"})


class WhatTheWebsiteLearns(Case):
    async def test_only_jarvis_reports_and_only_words(self):
        pair = self.sign_in()
        client = SimpleNamespace(service=SimpleNamespace(config=SimpleNamespace(base={"persona": "jarvis"}), settings=lambda _: {"sources": [SOURCE]}),
                                 notifications=SimpleNamespace(fetcher=self.fetcher), guilds=[SimpleNamespace(id=GUILD)])
        report = DashboardBridge(client).feeds()
        self.assertEqual(report, {"feeds": {"twitch": "da", "tiktok": "fehlt", "youtube_live": "fehlt", "youtube_andere": []}})
        self.assertNotIn(pair["access_token"], json.dumps(report))
        client.service.config.base["persona"] = "ultron"
        self.assertEqual(DashboardBridge(client).feeds(), {})
        client.service.config.base["persona"], client.notifications = "jarvis", None
        self.assertEqual(DashboardBridge(client).feeds(), {})

    async def test_shown_to_whoever_sees_the_sources(self):
        raw = [{"bot": "jarvis", "updated": 1, "online": True, "name": "Jarvis", "guilds": [], "feeds": {"twitch": "fehlt", "youtube_andere": ["UCx"]}}]
        for rights, sees in ((["edit.sources.liste"], True), (["edit.channels.jarvis"], True), (["view.settings"], True), (["social.view"], False)):
            with self.subTest(rights):
                shown = filter_snapshots(raw, {"permissions": rights, "is_owner": False, "enabled": True})
                self.assertEqual("feeds" in shown[0], sees)
                self.assertEqual("UCx" in json.dumps(shown), sees and rights != ["edit.channels.jarvis"])
        self.assertIn("feeds", filter_snapshots(raw, {"is_owner": True})[0])


if __name__ == "__main__":
    unittest.main()
