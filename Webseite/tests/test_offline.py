"""The website must work without any running Discord bot, and nothing dangerous may happen later."""
from __future__ import annotations

import asyncio
import json
import shutil
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import aiohttp
from aiohttp.test_utils import TestClient, TestServer

from common import GUILD, HEADERS, PASSWORD, REPO, server
import offline_state
from botapp.config import Config
from botapp.control_bus import ControlBus

EXAMPLE = offline_state.EXAMPLE_ID
# One order of every kind that would be accepted if the bot were running.
ORDERS = {
    "settings": {"patch": {"birthday_time": "09:00"}},
    "sync": {},
    "scan": {},
    "moderation": {"command": "ban", "target": "123", "reason": "Test", "confirm": True},
    "send_embed": {"channel_id": "456", "template": {"title": "Hallo"}, "confirm": True},
    "xp": {"operation": "add", "scope": "all", "amount": 100, "reason": "Test", "confirm": True},
}
SECRET = "Vertraulicher Inhalt"


def guild(**changes):
    return {"id": GUILD, "name": "Echter Server", "icon": None, "owner_present": True,
            "settings": {"birthday_time": "00:00", "text_xp": 15, "sources": [], "links": {"youtube": "", "twitch": ""}, "admin_role_ids": ["123"],
                         "command_settings": {"rank": {"name": "rang", "enabled": True}}},
            "stats": {"members": 4, "active_members": 2, "messages": 999},
            "members": [{"id": "123", "name": "Privater Name"}], "roles": [{"id": "77", "name": "Mod"}],
            "channels": [{"id": "456", "name": "logs", "type": "text", "sendable": True}], "events": [{"text": SECRET}],
            "moderation": [{"reason": SECRET}], "leaders": [{"name": "Privater Name", "xp": 1}], **changes}


class OfflineCase(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.app = server.create_app(Path(self.temp.name) / "control.sqlite", public_url="http://dashboard.test")
        self.bus = self.app["bus"]
        self.client = TestClient(TestServer(self.app), cookie_jar=aiohttp.DummyCookieJar())
        await self.client.start_server()
        self.owner = await self.identity(await self.request("POST", "/api/setup", {"password": PASSWORD}))
        self.number = 0

    async def asyncTearDown(self):
        await self.client.close()
        self.temp.cleanup()

    async def request(self, method, path, data=None, auth=None):
        headers = dict(HEADERS)
        if auth:
            headers.update({"Cookie": server.COOKIE + "=" + auth["cookie"], "X-CSRF-Token": auth["csrf"]})
        return await self.client.request(method, path, json=data, headers=headers)

    async def identity(self, response):
        self.assertEqual(response.status, 200, await response.text())
        return {**await response.json(), "cookie": response.cookies[server.COOKIE].value}

    async def user(self, permissions, username="helferin"):
        created = await self.request("POST", "/api/users", {"username": username, "display_name": "Helferin", "password": PASSWORD, "permissions": permissions}, self.owner)
        self.assertEqual(created.status, 201, await created.text())
        return await self.identity(await self.request("POST", "/api/login", {"username": username, "password": PASSWORD}))

    async def bots(self, auth=None):
        response = await self.request("GET", "/api/state", auth=auth or self.owner)
        self.assertEqual(response.status, 200, await response.text())
        return {entry["bot"]: entry for entry in (await response.json())["bots"]}

    async def order(self, kind, payload=None, *, bot="jarvis", place=GUILD, auth=None):
        self.number += 1
        return await self.request("POST", "/api/actions", {"bot": bot, "guild": place, "kind": kind, "payload": ORDERS[kind] if payload is None else payload,
                                                           "request_key": f"request-key-{self.number:08}"}, auth or self.owner)

    def queued(self):
        return self.bus.db.execute("SELECT COUNT(*) FROM dashboard_actions").fetchone()[0]

    def stopped(self, bot="jarvis", **changes):
        """The bot ran once with a real server and was then switched off."""
        self.bus.publish(bot, {"online": True, "name": bot.title(), "guilds": [guild(**changes)]})
        self.bus.mark_offline(bot)


class EmptyDatabaseTests(OfflineCase):
    async def test_login_and_every_read_page_without_any_bot(self):
        await self.request("POST", "/api/logout", {}, self.owner)
        auth = await self.identity(await self.request("POST", "/api/login", {"username": "basti", "password": PASSWORD}))
        paths = sorted({route.resource.canonical for route in self.app.router.routes()
                        if route.method == "GET" and "{" not in route.resource.canonical and not route.resource.canonical.startswith("/static")})
        for path in ("/", "/sw.js", "/api/auth", "/api/users", "/api/state"):
            self.assertIn(path, paths)
        for path in paths:
            with self.subTest(path=path):
                response = await self.request("GET", path, auth=auth)
                self.assertEqual(response.status, 200, (await response.text())[:300])
                self.assertTrue(await response.read())

    async def test_state_has_labels_and_a_marked_example_server_for_both_bots(self):
        bots = await self.bots()
        self.assertEqual(list(bots), ["jarvis", "ultron"])
        for name, entry in bots.items():
            with self.subTest(bot=name):
                self.assertIs(entry["online"], False)
                self.assertEqual(entry["waiting"], 0)
                for key in ("schema", "command_defaults", "channel_labels", "template_labels"):
                    self.assertTrue(entry[key], key)
                place, = entry["guilds"]
                self.assertIs(place["example"], True)
                self.assertEqual(place["id"], EXAMPLE)
                self.assertEqual(set(place["settings"]["channels"]) >= set(entry["channel_labels"]), True)
                known = {channel["id"] for channel in place["channels"]}
                self.assertLessEqual({value for value in place["settings"]["channels"].values() if value}, known)
                roles = {role["id"] for role in place["roles"]}
                self.assertTrue(all(set(member["role_ids"]) <= roles for member in place["members"]))
                # The example obeys the same rules as real settings.
                Config.validate(place["settings"])

    async def test_account_work_without_any_bot(self):
        auth = await self.user(["view.overview"])
        saved = await self.request("PATCH", "/api/preferences", {"theme": "dark"}, auth)
        self.assertEqual(saved.status, 200)
        changed = await self.request("POST", "/api/password", {"current_password": PASSWORD, "password": "Ein-neues-Passwort-2026"}, auth)
        self.assertEqual(changed.status, 200)

    async def test_example_server_never_receives_an_order_of_any_kind(self):
        for bot in ("jarvis", "ultron"):
            for kind in ORDERS:
                with self.subTest(bot=bot, kind=kind):
                    response = await self.order(kind, bot=bot, place=EXAMPLE)
                    self.assertEqual(response.status, 400)
                    self.assertIn("Beispiel-Server", (await response.json())["error"])
        self.assertEqual(self.queued(), 0)

    async def test_example_id_is_unknown_as_soon_as_a_real_server_exists(self):
        for online in (True, False):
            self.bus.publish("jarvis", {"online": online, "guilds": [guild()]})
            for bot in ("jarvis", "ultron"):
                for kind in ORDERS:
                    with self.subTest(online=online, bot=bot, kind=kind):
                        self.assertEqual((await self.order(kind, bot=bot, place=EXAMPLE)).status, 400)
        self.assertEqual(self.queued(), 0)

    async def test_order_list_covers_every_kind_the_server_knows(self):
        self.bus.publish("jarvis", {"online": True, "guilds": [guild()]})
        for kind in ORDERS:
            with self.subTest(kind=kind):
                response = await self.order(kind)
                self.assertEqual(response.status, 202, await response.text())
        self.assertEqual((await self.order("anders", {})).status, 400)

    async def test_example_data_follows_the_permissions(self):
        def place(bots):
            return bots["jarvis"]["guilds"][0]
        viewer = await self.bots(await self.user(["view.overview"]))
        self.assertIs(place(viewer)["example"], True)
        self.assertEqual(set(place(viewer)["stats"]), {"members", "active_members"})
        for key in ("settings", "members", "roles", "channels", "leaders", "events", "moderation", "moderation_history", "scans", "xp_admin"):
            self.assertNotIn(key, place(viewer))
        self.assertNotIn("schema", viewer["jarvis"])
        editor = await self.bots(await self.user(["edit.birthdays"], "bearbeiterin"))
        self.assertEqual(set(place(editor)["settings"]), {"birthday_time", "timezone", "leap_day"})
        self.assertEqual(set(editor["jarvis"]["schema"]), {"birthday_time", "timezone"})
        self.assertNotIn("members", place(editor))
        nobody = await self.bots(await self.user([], "niemand"))
        self.assertEqual(nobody, {})


class LastKnownDataTests(OfflineCase):
    async def test_stopped_bot_stays_readable_and_is_shown_as_off(self):
        self.stopped()
        bots = await self.bots()
        self.assertIs(bots["jarvis"]["online"], False)
        self.assertEqual([place["name"] for place in bots["jarvis"]["guilds"]], ["Echter Server"])
        self.assertNotIn("example", bots["jarvis"]["guilds"][0])
        # Never an invented server beside a real one.
        self.assertEqual(bots["ultron"]["guilds"], [])

    async def test_crashed_bot_counts_as_off_after_fifteen_seconds(self):
        self.bus.publish("jarvis", {"online": True, "guilds": [guild()]})
        self.assertIs((await self.bots())["jarvis"]["online"], True)
        with self.bus.db:
            self.bus.db.execute("UPDATE dashboard_snapshots SET updated=?", (time.time() - 16,))
        entry = (await self.bots())["jarvis"]
        self.assertIs(entry["online"], False)
        self.assertEqual(entry["guilds"][0]["name"], "Echter Server")

    async def test_old_empty_goodbye_of_an_earlier_version_still_shows_something(self):
        self.bus.publish("jarvis", {"online": False, "guilds": []})
        entry = (await self.bots())["jarvis"]
        self.assertEqual(entry["name"], "Jarvis")
        self.assertIs(entry["guilds"][0]["example"], True)

    async def test_last_known_data_follows_the_permissions(self):
        self.stopped()
        viewer = (await self.bots(await self.user(["view.overview"])))["jarvis"]
        self.assertNotIn(SECRET, json.dumps(viewer))
        self.assertNotIn("Privater Name", json.dumps(viewer))
        self.assertNotIn("settings", viewer["guilds"][0])

    async def test_only_settings_are_accepted_while_the_bot_is_off(self):
        self.stopped()
        for kind in ORDERS:
            with self.subTest(kind=kind):
                response = await self.order(kind)
                self.assertEqual(response.status, 202 if kind == "settings" else 400, await response.text())
        self.assertEqual(self.queued(), 1)

    async def test_permission_is_still_required_for_a_waiting_change(self):
        self.stopped()
        auth = await self.user(["edit.birthdays"])
        denied = await self.order("settings", {"patch": {"text_xp": 500}}, auth=auth)
        self.assertEqual(denied.status, 403)
        self.assertEqual((await self.order("settings", {"patch": {"admin_role_ids": ["1"]}}, auth=auth)).status, 403)
        self.assertEqual(self.queued(), 0)


class WaitingSettingsTests(OfflineCase):
    async def settings(self, auth=None):
        return (await self.bots(auth))["jarvis"]["guilds"][0]["settings"]

    async def test_second_save_does_not_undo_the_first_one(self):
        """The forms send whole lists. They must already contain what is still waiting."""
        self.stopped()
        first = {"platform": "twitch", "account": "kanal_eins"}
        self.assertEqual((await self.order("settings", {"patch": {"sources": [first]}})).status, 202)
        shown = (await self.settings())["sources"]
        self.assertEqual(shown, [first])
        second = [*shown, {"platform": "twitch", "account": "kanal_zwei"}]
        self.assertEqual((await self.order("settings", {"patch": {"sources": second}})).status, 202)
        self.assertEqual((await self.settings())["sources"], second)
        self.assertEqual((await self.bots())["jarvis"]["waiting"], 2)
        # The last report of the bot itself stays untouched.
        self.assertEqual(self.bus.snapshots()[0]["guilds"][0]["settings"]["sources"], [])

    async def test_waiting_change_keeps_neighbouring_values(self):
        self.stopped()
        await self.order("settings", {"patch": {"links": {"twitch": "https://www.twitch.tv/beispiel"}}})
        self.assertEqual((await self.settings())["links"], {"youtube": "", "twitch": "https://www.twitch.tv/beispiel"})

    async def test_mistakes_are_reported_at_once_instead_of_hours_later(self):
        self.stopped()
        for change in ({"birthday_time": "25:99"}, {"text_xp": -1}, {"text_xp": "viel"}, {"sources": "alles"}, {"links": {"twitch": "kein link"}},
                       {"sources": [{"platform": "twitch", "account": "https://example.test/kanal"}]}, {"command_settings": {"rank": {"name": "Große Lücke"}}},
                       {"features": ["ban"]}, {}):
            with self.subTest(change=change):
                response = await self.order("settings", {"patch": change})
                self.assertEqual(response.status, 400)
                self.assertTrue((await response.json())["error"])
        self.assertEqual(self.queued(), 0)

    async def test_wrong_values_never_reach_the_page_even_while_the_bot_runs(self):
        """Every page shows waiting changes. A list where names belong would leave it empty for everyone."""
        before = guild()["settings"]
        for online in (True, False):
            self.bus.publish("jarvis", {"online": online, "guilds": [guild()]})
            for change in ({"sources": "alles"}, {"sources": [None]}, {"links": []}, {"level_roles": [1]}, {"level_roles": None}, {"color": ["#ffffff"]},
                           {"embed_templates": {"welcome": {"image_style": {"font": []}}}}, {"channels": {"logs": "²"}}, {"sources": [{"platform": "twitch", "account": "https://twitch.tv:99999/x"}]}):
                with self.subTest(online=online, change=change):
                    response = await self.order("settings", {"patch": change})
                    self.assertEqual(response.status, 400, await response.text())
                    self.assertNotRegex((await response.json())["error"], "unhashable|expected|invalid|range")
            self.assertEqual(await self.settings(), before)
        self.assertEqual(self.queued(), 0)

    async def test_single_curly_bracket_is_explained(self):
        self.stopped()
        for text in ("Hallo {name", "Hallo name}", "Schön, dass du da bist :}", "{name!}", "{name!xy}"):
            for change in ({"messages": {"welcome": text}}, {"embed_templates": {"welcome": {"title": text}}}):
                with self.subTest(change=change):
                    response = await self.order("settings", {"patch": change})
                    self.assertEqual(response.status, 400)
                    self.assertIn("geschweifte Klammer", (await response.json())["error"])

    async def test_change_stays_visible_until_the_next_report_of_the_bot(self):
        """The bot is done at once but reports every five seconds. In between the old list must not come back."""
        new = [{"platform": "twitch", "account": "kanal_eins"}]
        for goodbye in (False, True):
            with self.subTest(goodbye=goodbye):
                self.bus.publish("jarvis", {"online": True, "guilds": [guild()]})
                self.assertEqual((await self.order("settings", {"patch": {"sources": new}})).status, 202)
                action = self.bus.claim("jarvis")
                self.assertEqual((await self.settings())["sources"], new)
                self.bus.finish(action["id"], {"text": "Gespeichert"})
                if goodbye:
                    self.bus.mark_offline("jarvis")
                self.assertEqual((await self.settings())["sources"], new)
                self.assertEqual((await self.bots())["jarvis"]["waiting"], 0)
                # From the next report on only the bot counts, for example after a change inside Discord.
                with self.bus.db:
                    self.bus.db.execute("UPDATE dashboard_actions SET updated=updated-60")
                self.bus.publish("jarvis", {"online": True, "guilds": [guild()]})
                self.assertEqual((await self.settings())["sources"], [])

    async def test_refused_change_disappears_from_the_page(self):
        self.bus.publish("jarvis", {"online": True, "guilds": [guild()]})
        await self.order("settings", {"patch": {"text_xp": 99}})
        self.bus.finish(self.bus.claim("jarvis")["id"], {"text": "Geht nicht"}, "error")
        self.assertEqual((await self.settings())["text_xp"], 15)

    async def test_waiting_changes_are_limited(self):
        """Every page adds them all up. Without a limit one account could slow the website down for everyone."""
        self.stopped()
        with patch.object(server, "MAX_WAITING", 3):
            for number in range(3):
                self.assertEqual((await self.order("settings", {"patch": {"text_xp": number}})).status, 202)
            full = await self.order("settings", {"patch": {"text_xp": 9}})
        self.assertEqual(full.status, 400)
        self.assertIn("Jarvis", (await full.json())["error"])
        self.assertEqual((await self.settings())["text_xp"], 2)

    async def test_profile_links_and_youtube_names_may_wait(self):
        self.stopped()
        sources = [{"platform": "youtube", "account": "@beispielkanal"}, {"platform": "twitch", "account": "https://www.twitch.tv/beispiel"}]
        response = await self.order("settings", {"patch": {"sources": sources}})
        self.assertEqual(response.status, 202, await response.text())
        # The next change must not stumble over the link that is still waiting.
        response = await self.order("settings", {"patch": {"text_xp": 20}})
        self.assertEqual(response.status, 202, await response.text())
        self.assertEqual((await self.settings())["sources"], sources)

    async def test_unusual_last_known_data_does_not_block_saving(self):
        broken = guild()
        broken["settings"]["leap_day"] = "aus-einer-anderen-version"
        self.stopped(settings=broken["settings"])
        self.assertEqual((await self.order("settings")).status, 202)

    async def test_waiting_change_is_only_visible_with_the_right(self):
        self.stopped()
        await self.order("settings", {"patch": {"text_xp": 77}})
        editor = await self.user(["edit.birthdays"])
        self.assertNotIn("text_xp", await self.settings(editor))
        self.assertEqual((await self.settings(await self.user(["view.settings"], "leserin")))["text_xp"], 77)

    async def test_change_of_a_disabled_account_disappears_from_the_page(self):
        self.stopped()
        editor = await self.user(["edit.activity"])
        self.assertEqual((await self.order("settings", {"patch": {"text_xp": 500}}, auth=editor)).status, 202)
        self.assertEqual((await self.settings())["text_xp"], 500)
        await self.request("PATCH", "/api/users/" + editor["user"]["id"], {"enabled": False}, self.owner)
        self.assertEqual((await self.settings())["text_xp"], 15)
        self.assertEqual((await self.bots())["jarvis"]["waiting"], 0)


try:
    from botapp.dashboard_bridge import DashboardBridge
except ImportError:
    DashboardBridge = None


@unittest.skipUnless(DashboardBridge, "Discord-Bibliothek fehlt")
class BotReturnsTests(OfflineCase):
    """The real queue worker of the bot with an invented Discord client."""

    async def asyncSetUp(self):
        await super().asyncSetUp()
        folder = Path(self.temp.name) / "jarvis"
        folder.mkdir()
        shutil.copy(REPO / "Jarvis" / "config.json", folder)
        self.saved, self.moderated = {}, []

        async def ready():
            return None

        async def member(_):
            return SimpleNamespace(id=1)

        async def execute(message, command, args):
            self.moderated.append(command)
            return SimpleNamespace(title="Fertig", text="")

        async def flush(_):
            return None
        config = Config(folder)
        store = SimpleNamespace(settings=lambda place: self.saved.get(place, {}), save_settings=self.saved.__setitem__)
        self.discord_client = SimpleNamespace(
            service=SimpleNamespace(config=config, store=store), session=None, wait_until_ready=ready, moderation=SimpleNamespace(execute=execute),
            flush_moderation=flush, get_guild=lambda identity: SimpleNamespace(id=identity, fetch_member=member) if identity == int(GUILD) else None,
            is_closed=lambda: not self.bus.db.execute("SELECT 1 FROM dashboard_actions WHERE status IN ('pending','running')").fetchone())
        self.bridge = DashboardBridge(self.discord_client)
        self.bridge.bus = ControlBus(Path(self.temp.name) / "control.sqlite")

    async def asyncTearDown(self):
        if self.bridge.bus:
            self.bridge.bus.close()
        await super().asyncTearDown()

    def hours_pass(self, hours):
        with self.bus.db:
            self.bus.db.execute("UPDATE dashboard_actions SET created=created-?", (hours * 3600,))

    async def bot_runs(self):
        pause = asyncio.sleep
        with patch("botapp.dashboard_bridge.asyncio.sleep", lambda _: pause(0)):
            await asyncio.wait_for(self.bridge.run(), 10)

    def results(self):
        return [(row["kind"], row["status"]) for row in self.bus.db.execute("SELECT kind,status FROM dashboard_actions ORDER BY rowid")]

    async def test_saved_settings_arrive_in_order_after_hours_and_nothing_else_does(self):
        self.bus.publish("jarvis", {"online": True, "guilds": [guild()]})
        # The bot dies right after this order was accepted.
        self.assertEqual((await self.order("moderation")).status, 202)
        self.bus.mark_offline("jarvis")
        for change in ({"text_xp": 1, "birthday_time": "08:00"}, {"text_xp": 2}, {"text_xp": 3}):
            self.assertEqual((await self.order("settings", {"patch": change})).status, 202)
        self.hours_pass(9)
        await self.bot_runs()
        self.assertEqual(self.saved, {int(GUILD): {"text_xp": 3, "birthday_time": "08:00"}})
        self.assertEqual(self.moderated, [])
        self.assertEqual(self.results(), [("moderation", "expired")] + [("settings", "done")] * 3)

    async def test_change_of_a_disabled_account_is_never_applied(self):
        self.stopped()
        for number, steps in enumerate(((False,), (False, True))):  # Switching it on again must not revive the old order.
            editor = await self.user(["edit.activity"], f"helferin{number}")
            self.assertEqual((await self.order("settings", {"patch": {"text_xp": 500 + number}}, auth=editor)).status, 202)
            for enabled in steps:
                changed = await self.request("PATCH", "/api/users/" + editor["user"]["id"], {"enabled": enabled}, self.owner)
                self.assertEqual(changed.status, 200)
        await self.order("settings", {"patch": {"birthday_time": "07:00"}})
        self.hours_pass(5)
        await self.bot_runs()
        self.assertEqual(self.saved, {int(GUILD): {"birthday_time": "07:00"}})
        self.assertEqual(self.results(), [("settings", "error"), ("settings", "error"), ("settings", "done")])

    async def test_change_loses_effect_when_only_the_right_was_removed(self):
        self.stopped()
        editor = await self.user(["edit.activity", "view.overview"])
        await self.order("settings", {"patch": {"text_xp": 500}}, auth=editor)
        await self.request("PATCH", "/api/users/" + editor["user"]["id"], {"permissions": ["view.overview"]}, self.owner)
        await self.bot_runs()
        self.assertEqual(self.saved, {})

    async def test_stopping_the_bot_keeps_its_servers_on_the_page(self):
        self.bus.publish("jarvis", {"online": True, "name": "Jarvis", "guilds": [guild()]})
        await self.bridge.close()
        entry = (await self.bots())["jarvis"]
        self.assertIs(entry["online"], False)
        self.assertEqual(entry["guilds"][0]["name"], "Echter Server")


if __name__ == "__main__":
    unittest.main()
