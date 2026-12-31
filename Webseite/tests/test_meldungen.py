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
from social import twitch  # noqa: E402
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
        self.assertEqual(self.fetcher.access(), {"twitch": "fehlt", "tiktok": "fehlt", "youtube_live": "fehlt"})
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


class FromConnectingToDiscord(Case):
    """The whole way: the streamer confirms the code, the chat bot stores the sign-in, Jarvis writes into Discord."""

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


class WhatTheWebsiteLearns(Case):
    async def test_only_jarvis_reports_and_only_words(self):
        pair = self.sign_in()
        client = SimpleNamespace(service=SimpleNamespace(config=SimpleNamespace(base={"persona": "jarvis"})), notifications=SimpleNamespace(fetcher=self.fetcher))
        report = DashboardBridge(client).feeds()
        self.assertEqual(report, {"feeds": {"twitch": "da", "tiktok": "fehlt", "youtube_live": "fehlt"}})
        self.assertNotIn(pair["access_token"], json.dumps(report))
        client.service.config.base["persona"] = "ultron"
        self.assertEqual(DashboardBridge(client).feeds(), {})
        client.service.config.base["persona"], client.notifications = "jarvis", None
        self.assertEqual(DashboardBridge(client).feeds(), {})

    async def test_shown_to_whoever_sees_the_sources(self):
        raw = [{"bot": "jarvis", "updated": 1, "online": True, "name": "Jarvis", "guilds": [], "feeds": {"twitch": "fehlt"}}]
        for rights, sees in ((["edit.sources.liste"], True), (["edit.channels.jarvis"], True), (["view.settings"], True), (["social.view"], False)):
            with self.subTest(rights):
                shown = filter_snapshots(raw, {"permissions": rights, "is_owner": False, "enabled": True})
                self.assertEqual("feeds" in shown[0], sees)
        self.assertIn("feeds", filter_snapshots(raw, {"is_owner": True})[0])


if __name__ == "__main__":
    unittest.main()
