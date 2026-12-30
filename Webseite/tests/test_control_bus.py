from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import common
from botapp.control_bus import ACTION_EXPIRES, SETTINGS_EXPIRE, ControlBus
from botapp.dashboard_auth import AuthorizationError, password_record


class ControlBusTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "control.sqlite"
        self.bus = ControlBus(self.path)

    def tearDown(self):
        self.bus.close()
        self.temp.cleanup()

    def test_discord_ids_survive_json_without_javascript_rounding(self):
        self.bus.publish("jarvis", {"owner_id": 965593518745731152, "guilds": [{"id": int(common.GUILD)}], "online": True, "count": 7})
        snapshot = self.bus.snapshots()[0]
        self.assertEqual(snapshot["owner_id"], "965593518745731152")
        self.assertEqual(snapshot["guilds"][0]["id"], common.GUILD)
        self.assertIs(snapshot["online"], True)
        self.assertEqual(snapshot["count"], 7)

    def test_duplicate_browser_request_cannot_duplicate_action_or_change_payload(self):
        key = "request-key-12345678"
        identity = self.bus.enqueue("ultron", "12", "moderation", {"target": "33"}, key)
        self.assertEqual(self.bus.enqueue("ultron", "12", "moderation", {"target": "33"}, key), identity)
        with self.assertRaises(ValueError):
            self.bus.enqueue("ultron", "12", "moderation", {"target": "44"}, key)
        self.assertEqual(self.bus.db.execute("SELECT COUNT(*) FROM dashboard_actions").fetchone()[0], 1)

    def test_claim_is_exclusive_across_connections_and_only_for_target_bot(self):
        identity = self.bus.enqueue("ultron", "12", "moderation", {}, "request-key-12345678")
        other = ControlBus(self.path)
        try:
            self.assertIsNone(other.claim("jarvis"))
            self.assertEqual(self.bus.claim("ultron")["id"], identity)
            self.assertIsNone(other.claim("ultron"))
        finally:
            other.close()

    def test_restart_marks_running_moderation_unknown_without_replay(self):
        identity = self.bus.enqueue("ultron", "12", "moderation", {}, "request-key-12345678")
        self.bus.claim("ultron")
        self.bus.close()
        self.bus = ControlBus(self.path)
        self.bus.recover("ultron")
        self.assertEqual(self.bus.action(identity)["status"], "unknown")
        self.assertIsNone(self.bus.claim("ultron"))

    def at(self, moment):
        return patch("botapp.control_bus.time.time", return_value=moment)

    def add(self, kind, payload=None, bot="jarvis", moment=1000, actor=None):
        self.count = getattr(self, "count", 0) + 1
        with self.at(moment):
            return self.bus.enqueue(bot, "12", kind, payload or {}, f"request-key-{self.count:08}",
                                    actor_id=actor["id"] if actor else None, actor_version=actor["auth_version"] if actor else None)

    def owner_and_helper(self):
        record = password_record(common.PASSWORD)
        self.bus.auth.setup_owner(record)
        owner = self.bus.auth.get("owner")
        return owner, self.bus.auth.create_user(owner, username="helferin", display_name="Helferin", record=record, permissions=["edit.activity"])

    def test_everything_but_settings_expires_after_five_minutes(self):
        self.assertEqual(ACTION_EXPIRES, 300)
        old = {kind: self.add(kind) for kind in ("moderation", "send_embed", "xp", "scan", "sync")}
        kept = self.add("settings", {"patch": {"birthday_time": "09:00"}})
        with self.at(1301):
            self.assertEqual(self.bus.claim("jarvis")["id"], kept)
            self.assertIsNone(self.bus.claim("jarvis"))
        for kind, identity in old.items():
            with self.subTest(kind=kind):
                self.assertEqual(self.bus.action(identity)["status"], "expired")

    def test_action_within_five_minutes_still_runs(self):
        identity = self.add("moderation")
        with self.at(1299):
            self.assertEqual(self.bus.claim("jarvis")["id"], identity)

    def test_settings_wait_for_days_but_not_forever(self):
        first, second = (self.add("settings", {"patch": {"text_xp": value}}, moment=moment) for value, moment in ((1, 1000), (2, 200000)))
        with self.at(1000 + SETTINGS_EXPIRE + 1):
            self.assertEqual(self.bus.claim("jarvis")["id"], second)
        self.assertEqual(self.bus.action(first)["status"], "expired")

    def test_waiting_changes_of_one_bot_do_not_block_the_other(self):
        self.add("settings", {"patch": {"text_xp": 1}}, bot="jarvis")
        other = self.add("moderation", bot="ultron", moment=5000)
        with self.at(5001):
            self.assertEqual(self.bus.claim("ultron")["id"], other)

    def test_order_of_arrival_counts_even_if_the_clock_stands_still_or_goes_back(self):
        moments = [5000] * 20 + [4000, 3999]
        expected = [self.add("settings", {"patch": {"text_xp": number}}, moment=moment) for number, moment in enumerate(moments)]
        with self.at(5001):
            seen = [self.bus.claim("jarvis")["id"] for _ in moments]
        self.assertEqual(seen, expected)

    def test_waiting_settings_lists_only_changes_that_will_really_be_applied(self):
        owner, helper = self.owner_and_helper()
        self.add("settings", {"patch": {"text_xp": 1}}, actor=owner)
        self.add("settings", {"patch": {"text_xp": 2}}, actor=helper)
        self.add("settings", {"patch": {"text_xp": 3}}, actor=owner, moment=2000)
        self.add("settings", {"patch": {"text_xp": 4}}, bot="ultron", actor=owner)
        self.add("moderation", {"command": "ban"}, actor=owner)

        def values():
            return [change["text_xp"] for _, change in self.bus.waiting_settings("jarvis")]
        with self.at(2001):
            self.assertEqual(values(), [1, 2, 3])
            self.bus.auth.update_user(owner, helper["id"], {"enabled": False})
            self.assertEqual(values(), [1, 3])
            # Switching the account on again does not revive an old order.
            self.bus.auth.update_user(owner, helper["id"], {"enabled": True})
            self.assertEqual(values(), [1, 3])
        with self.at(1000 + SETTINGS_EXPIRE + 1):
            self.assertEqual(values(), [3])

    def test_queued_settings_of_a_disabled_account_stay_blocked(self):
        owner, helper = self.owner_and_helper()
        self.add("settings", {"patch": {"text_xp": 500}}, actor=helper)
        self.bus.auth.update_user(owner, helper["id"], {"enabled": False})
        with self.at(1000 + 3 * 3600):
            action = self.bus.claim("jarvis")
        with self.assertRaises(AuthorizationError):
            self.bus.authorize_queued(action)

    def test_mark_offline_keeps_the_last_known_servers(self):
        self.bus.publish("jarvis", {"online": True, "name": "Jarvis", "guilds": [{"id": common.GUILD, "name": "Server"}], "schema": {"color": {}}})
        self.bus.mark_offline("jarvis")
        snapshot = self.bus.snapshots()[0]
        self.assertIs(snapshot["online"], False)
        self.assertEqual(snapshot["guilds"], [{"id": common.GUILD, "name": "Server"}])
        self.assertEqual(snapshot["schema"], {"color": {}})

    def test_mark_offline_before_the_first_report_is_harmless(self):
        self.bus.mark_offline("ultron")
        self.assertEqual([(entry["bot"], entry["online"], entry["guilds"]) for entry in self.bus.snapshots()], [("ultron", False, [])])

    def test_both_bots_use_the_same_queue_code(self):
        for name in ("control_bus.py", "dashboard_auth.py", "dashboard_bridge.py", "settings_schema.py", "config.py"):
            with self.subTest(name=name):
                self.assertEqual((common.REPO / "Jarvis/botapp" / name).read_bytes(), (common.REPO / "Ultron/botapp" / name).read_bytes())


if __name__ == "__main__":
    unittest.main()
