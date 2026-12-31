"""Rights: the catalogue, handing them out, the one-time split of the old broad ones, and every way around them.

One table (ATTEMPTS) holds every change the website can do together with the exact rights it needs. Each small right is then
tried alone and as the only missing one. A new route or setting without a line in the table makes a test fail.
"""
from __future__ import annotations

import ast
import asyncio
import copy
import json
import re
import secrets
import subprocess
import sys
import tempfile
import time
import unittest
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from common import GUILD, PASSWORD, REPO, server
from botapp import dashboard_auth, settings_schema
from botapp.control_bus import ControlBus
from botapp.dashboard_auth import (DANGER, EVENT_RIGHTS, LABELS, NEEDS, OWNER_SETTINGS, PARENTS, PART_RIGHTS, PERMISSIONS, SETTING_KEYS,
    AuthorizationError, allow, authorize_action, begin, catalog, filter_snapshots, has, needed, own_part, permission_parents, require, small_permissions)
import offline_state
import social_api
from social import schema
from test_social_api import RECORD, SiteCase

# The ids are agreed with the website and with the owner. A change here is a change for everybody who has an account.
WANTED = {
    "": """view.overview view.members view.settings edit.links edit.birthdays edit.roles run.sync send.messages moderate.ban moderate.kick moderate.unban
        moderate.untimeout moderate.reinvite users.create users.edit users.password users.permissions users.disable""",
    "view.analytics": "zahlen rangliste", "view.logs": "nachrichten moderation mitglieder", "edit.channels": "jarvis ultron", "edit.sources": "liste tempo",
    "edit.activity": "text sprache", "edit.commands": "schalten sichtbarkeit namen", "edit.embeds": "texte karten farbe", "edit.general": "name funktionen protokoll",
    "manage.xp": "geben nehmen booster", "run.scan": "starten einstellen", "moderate.timeout": "kurz lang",
    "social.view": """social.view.chat social.view.befehle social.view.links social.view.timer social.view.schutz social.view.gewinnspiel social.view.verlauf
        social.view.bots social.probe""",
    "social.edit": """social.befehle.neu social.befehle.aendern social.befehle.schalten social.befehle.loeschen social.links.neu social.links.aendern
        social.links.loeschen social.timer.neu social.timer.aendern social.timer.schalten social.timer.loeschen social.schutz.schalten social.schutz.regeln
        social.schutz.woerter social.schutz.ausnahmen social.texte social.sagen social.zuruf social.stammgaeste social.einstellungen social.anaus
        social.bots.schalten social.bots.aufgaben""",
    "social.moderate": "social.pause.kurz social.pause.lang social.pause.beenden social.bann social.entbannen",
    "social.giveaway": "social.gewinnspiel.starten social.gewinnspiel.ziehen social.gewinnspiel.neu social.gewinnspiel.abbrechen",
    "social.connect": "social.verbinden.twitch social.verbinden.youtube social.trennen social.zugang",
}


def person(*permissions, enabled=True):
    return {"enabled": enabled, "is_owner": False, "permissions": list(permissions)}


def allowed(work, *args):
    try:
        work(*args)
    except AuthorizationError:
        return False
    return True


class CatalogTests(unittest.TestCase):
    def test_the_agreed_ids_exist_and_nothing_else(self):
        for parent, names in WANTED.items():
            leaves = [name if not parent or name.startswith("social.") else f"{parent}.{name}" for name in names.split()]
            with self.subTest(parent=parent):
                self.assertEqual({entry["id"] for entry in catalog() if entry["parent"] == parent}, set(leaves))
                if parent:
                    self.assertEqual(set(permission_parents()[parent]), set(leaves))
        self.assertEqual(len(catalog()), 90)
        self.assertEqual(set(PARENTS) & PERMISSIONS, set())

    def test_entries_are_complete_and_written_for_people(self):
        self.assertEqual({entry["group"] for entry in catalog()}, {"Discord: ansehen", "Discord: einstellen", "Discord: ausführen", "Discord: Moderation",
            "Live-Chat: ansehen", "Live-Chat: Befehle und Links", "Live-Chat: Schutz und Texte", "Live-Chat: Moderation", "Live-Chat: Gewinnspiele",
            "Live-Chat: Jarvis und Ultron", "Konten verbinden", "Zugänge verwalten"})
        for entry in catalog():
            with self.subTest(entry["id"]):
                self.assertEqual(set(entry), {"id", "label", "group", "help", "parent", "danger", "needs"})
                self.assertLessEqual(len(entry["label"]), 60)
                self.assertRegex(entry["help"], r"^[A-ZÄÖÜ].{15,110}\.$")
                self.assertNotRegex(entry["label"] + entry["help"], r"(?i)\b(api|oauth|token|embed|slash|webkonto|index|scan|client)\b|[!?]$")
                self.assertFalse(entry["label"].endswith("."))
                self.assertLessEqual(set(entry["needs"]), PERMISSIONS - {entry["id"]})
        self.assertEqual([label for label, count in Counter(LABELS.values()).items() if count > 1], [])

    def test_dangerous_ones_are_marked(self):
        self.assertEqual(DANGER, {key for key in PERMISSIONS if key.startswith(("users.", "social.verbinden.")) or key.endswith(".loeschen")} | {
            "moderate.timeout.lang", "moderate.ban", "moderate.kick", "edit.roles", "social.anaus", "social.bann", "social.trennen", "social.zugang"})

    def test_everything_that_changes_the_live_chat_also_needs_to_see_it(self):
        for key in PERMISSIONS:
            if key.startswith("social.") and PARENTS["social.view"][1].count(key) == 0:
                self.assertTrue(needed([key]) & set(PARENTS["social.view"][1]), key)
        self.assertEqual(needed(["social.pause.lang"]), {"social.pause.kurz", "social.view.chat"})
        self.assertFalse(any(key.startswith("users.") for needs in NEEDS.values() for key in needs))

    def test_small_and_broad_rights_are_told_apart(self):
        user = person("social.befehle.neu")
        self.assertTrue(has(user, "social.befehle.neu") and has(user, "social.edit"))
        self.assertFalse(has(user, "social.befehle.aendern") or has(user, "social.view") or has(user, "social") or has(user, "unbekannt"))
        # A broad id that is still in the list by mistake opens nothing.
        self.assertFalse(has(person("social.edit"), "social.edit") or has(person("social.edit"), "social.befehle.neu"))
        self.assertFalse(has(None, "view.overview") or has(person("view.overview", enabled=False), "view.overview") or has({"is_owner": True, "enabled": False}, "view.overview"))

    def test_a_broad_right_never_allows_a_change_not_even_for_the_owner(self):
        owner = {"enabled": True, "is_owner": True, "permissions": sorted(PERMISSIONS)}
        allow(owner, *PERMISSIONS)
        for wrong in (*PARENTS, "social.befehle", "unbekannt", ""):
            for user in (owner, person(*PERMISSIONS)):
                self.assertFalse(allowed(allow, user, wrong), wrong)
                self.assertFalse(allowed(allow, user, "view.overview", wrong), wrong)
        self.assertFalse(allowed(allow, owner))
        self.assertFalse(allowed(allow, None, "view.overview"))
        begin(person("social.pause.lang"), "social.pause.kurz", "social.pause.lang")
        self.assertFalse(allowed(begin, person("social.bann"), "social.pause.kurz", "social.pause.lang"))

    def test_refusals_are_one_plain_sentence(self):
        for work, args, start in ((require, ("social.view",), "Dafür fehlt dir das Recht: Den Bereich Social Media ansehen."),
                                  (allow, ("social.befehle.neu",), "Dafür fehlt dir das Recht: Neue Befehle anlegen."),
                                  (allow, ("social.befehle.neu", "social.texte"), "Dafür fehlen dir diese Rechte: Neue Befehle anlegen, Ändern, was Jarvis und Ultron sagen.")):
            with self.assertRaises(AuthorizationError) as caught:
                work(person(), *args)
            self.assertEqual(str(caught.exception), start + " Frag die Person, die dir den Zugang gegeben hat.")


class CoverageTests(unittest.TestCase):
    """The table of rights has to follow the bots. These tests read what the bots really accept and write."""

    @staticmethod
    def source(name):
        return (REPO / "Jarvis/botapp" / name).read_text(encoding="utf-8")

    def test_every_discord_setting_has_a_right(self):
        accepted = re.search(r"allowed = set\(SCHEMA\) \| (\{.*?\})\n", self.source("settings_schema.py"), re.S)
        self.assertEqual(SETTING_KEYS | OWNER_SETTINGS, set(settings_schema.SCHEMA) | ast.literal_eval(accepted[1]))
        self.assertEqual(set(PART_RIGHTS["command_settings"]), set(settings_schema.command_options({}, "help")))
        fields = re.search(r"unknown = set\(item\) - (\{.*?\})", self.source("presentation.py"))
        self.assertEqual(set(PART_RIGHTS["embed_templates"]), ast.literal_eval(fields[1]))

    def test_every_kind_of_event_has_a_right(self):
        text = self.source("discord_client.py")
        written = set(re.findall(r'event_log\([\w.]+, "([^"]+)"', text)) | set(re.findall(r'AuditLogAction\.\w+: "([^"]+)"', text)) | set(re.findall(r'title = "([^"]+)"', text))
        self.assertGreater(len(written), 12)
        self.assertEqual(written - set(EVENT_RIGHTS), set())
        event = {"title": "Etwas ganz Neues"}
        self.assertFalse(dashboard_auth.may_see_event(person("view.logs.nachrichten", "view.logs.moderation"), event))
        self.assertTrue(dashboard_auth.may_see_event(person(*PARENTS["view.logs"][1]), event))
        for odd in (None, "x", {}, {"title": ["Bann"]}):
            self.assertFalse(dashboard_auth.may_see_event(person("view.logs.moderation"), odd))

    def test_every_social_setting_has_a_right(self):
        """Fails when somebody adds a setting without saying who may change it."""
        self.assertEqual(set(social_api.SETTING_RIGHTS) | {"schutz"}, set(schema.DEFAULT_SETTINGS))
        self.assertLessEqual(set(social_api.SETTING_RIGHTS.values()) | set(social_api.GUARD_RIGHTS.values()), PERMISSIONS)
        self.assertLessEqual(set(social_api.GUARD_RIGHTS), {field for entry in schema.DEFAULT_SETTINGS["schutz"].values() for field in entry})
        self.assertLessEqual({right for rights in social_api.ACTIONS.values() for right in rights}, PERMISSIONS)

    def test_no_changing_route_mentions_a_broad_right(self):
        """Reads the code itself: only the listed reading functions may use one."""
        reading = {"social_api.py": {"state", "live", "state_view", "connections_view", "action_status"}, "server.py": set(), "helper_api.py": set()}
        for name, functions in reading.items():
            tree, used = ast.parse((REPO / "Webseite" / name).read_text(encoding="utf-8")), set()
            for function in ast.walk(tree):
                if isinstance(function, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    if any(isinstance(node, ast.Constant) and node.value in PARENTS for node in ast.walk(function)):
                        used.add(function.name)
            self.assertLessEqual(used, functions, name)


class GrantTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.bus = ControlBus(Path(self.temp.name) / "control.sqlite")
        self.auth, self.number = self.bus.auth, 0
        self.auth.setup_owner(RECORD)
        self.owner = self.auth.get("owner")

    def tearDown(self):
        self.bus.close()
        self.temp.cleanup()

    def user(self, *permissions):
        self.number += 1
        return self.auth.create_user(self.owner, username=f"person{self.number}", display_name="Test", record=RECORD, permissions=list(permissions))

    def details(self):
        row = self.bus.db.execute("SELECT operation,details FROM dashboard_audit ORDER BY id DESC LIMIT 1").fetchone()
        return row["operation"], json.loads(row["details"])

    def test_missing_view_rights_come_along(self):
        self.assertEqual(self.user("social.befehle.neu")["permissions"], ["social.befehle.neu", "social.view.befehle"])
        user = self.user()
        user = self.auth.update_user(self.owner, user["id"], {"permissions": ["social.pause.lang"]})
        self.assertEqual(user["permissions"], ["social.pause.kurz", "social.pause.lang", "social.view.chat"])
        self.assertEqual(self.details(), ("user_update", {"fields": ["permissions"], "sessions_revoked": True, "added": user["permissions"], "removed": []}))

    def test_audit_says_what_was_added_and_removed(self):
        user = self.user("view.overview", "view.members")
        self.assertEqual({key: self.details()[1][key] for key in ("added", "removed")}, {"added": ["view.members", "view.overview"], "removed": []})
        self.auth.update_user(self.owner, user["id"], {"permissions": ["view.members", "view.settings"]})
        self.assertEqual({key: self.details()[1][key] for key in ("added", "removed")}, {"added": ["view.settings"], "removed": ["view.overview"]})
        self.auth.update_user(self.owner, user["id"], {"display_name": "Neu"})
        self.assertNotIn("added", self.details()[1])

    def test_nobody_gives_more_than_they_have(self):
        manager = self.user("users.permissions", "users.create", "edit.embeds.texte", "social.pause.kurz", "social.view.chat")
        target = self.user()
        self.assertEqual(self.auth.update_user(manager, target["id"], {"permissions": ["edit.embeds.texte"]})["permissions"], ["edit.embeds.texte"])
        # The old broad id means all of its parts, and those are more than this person has.
        for wanted in (["edit.embeds"], ["edit.embeds.farbe"], ["social.moderate"], ["social.view"], ["social.pause.lang"], ["users.permissions"], ["edit.embeds.texte", "view.logs.moderation"]):
            with self.subTest(wanted=wanted):
                self.assertFalse(allowed(self.auth.update_user, manager, target["id"], {"permissions": wanted}))
                self.assertFalse(allowed(lambda: self.auth.create_user(manager, username="zuviel", display_name="x", record=RECORD, permissions=wanted)))
        self.assertEqual(self.auth.get(target["id"])["permissions"], ["edit.embeds.texte"])
        self.assertIsNone(self.auth.by_username("zuviel"))

    def test_needs_never_carry_a_right_the_giver_lacks(self):
        manager = self.user("users.permissions")
        self.store(manager["id"], ["users.permissions", "social.bann"])  # As left over from the time before.
        target = self.user()
        self.assertEqual(self.auth.update_user(manager, target["id"], {"permissions": ["social.bann"]})["permissions"], ["social.bann"])

    def test_stronger_and_managing_accounts_stay_protected(self):
        manager = self.user("users.permissions", "users.edit", "users.password", "users.disable", "social.links.neu")
        for target in (self.user("social.links.aendern"), self.user("users.edit"), manager, self.owner):
            for change in ({"permissions": []}, {"display_name": "x"}, {"enabled": False}, {"password": PASSWORD}):
                with self.subTest(target=target["permissions"][:2], change=change):
                    self.assertFalse(allowed(self.auth.update_user, manager, target["id"], change, RECORD))

    def test_lists_from_an_old_browser_tab(self):
        user = self.user("social.moderate", "view.overview")
        self.assertEqual(user["permissions"], sorted([*PARENTS["social.moderate"][1], "social.view.chat", "view.overview"]))
        for wrong in (["social.unbekannt"], [None], "social.edit", [["social.edit"]], ["view.overview", 1], ["view.overview"] * 501):
            with self.subTest(wrong=str(wrong)[:40]), self.assertRaises(ValueError):
                self.auth.update_user(self.owner, user["id"], {"permissions": wrong})

    def test_rights_taken_away_in_another_process_count_at_once(self):
        manager, target = self.user("users.permissions", "view.overview"), self.user()
        other = ControlBus(Path(self.temp.name) / "control.sqlite")
        try:
            other.auth.update_user(self.owner, manager["id"], {"permissions": ["view.overview"]})
        finally:
            other.close()
        self.assertFalse(allowed(self.auth.update_user, manager, target["id"], {"permissions": ["view.overview"]}))
        self.assertFalse(self.bus.db.in_transaction)

    def test_rights_for_a_limited_time_also_count_inside_the_bot(self):
        user = self.user("view.overview")
        order = {"actor_id": user["id"], "actor_version": user["auth_version"], "bot": "jarvis", "kind": "sync", "payload": {}}
        check = lambda: allowed(self.bus.authorize_queued, order)
        self.assertFalse(check())  # The table of the website does not exist yet.
        with self.bus.db:
            self.bus.db.execute("CREATE TABLE operator_zeitrechte (person TEXT, recht TEXT, bis REAL)")
            self.bus.db.executemany("INSERT INTO operator_zeitrechte VALUES (?,?,?)", [(user["id"], "run.sync", time.time() - 1), ("owner", "run.sync", time.time() + 60)])
        self.assertFalse(check())
        with self.bus.db:
            self.bus.db.execute("INSERT INTO operator_zeitrechte VALUES (?,'run.sync',?)", (user["id"], time.time() + 60))
        self.assertTrue(check())
        self.assertEqual(self.stored(user["id"]), ["view.overview"])
        self.auth.update_user(self.owner, user["id"], {"enabled": False})
        self.assertFalse(check())

    # --- the one-time split of old rights ---
    def store(self, identity, permissions):
        with self.bus.db:
            self.bus.db.execute("UPDATE dashboard_users SET permissions=? WHERE id=?", (permissions if isinstance(permissions, str) else json.dumps(permissions), identity))

    def stored(self, identity):
        return json.loads(self.bus.db.execute("SELECT permissions FROM dashboard_users WHERE id=?", (identity,)).fetchone()[0])

    def reopen(self):
        self.bus.close()
        self.bus = ControlBus(Path(self.temp.name) / "control.sqlite")
        self.auth = self.bus.auth

    def splits(self):
        return [(row["target"], json.loads(row["details"])) for row in self.bus.db.execute("SELECT * FROM dashboard_audit WHERE operation='permissions_split' ORDER BY id")]

    def test_nobody_loses_anything_and_nobody_gets_more(self):
        everything = sorted([*PARENTS, *(key for key in PERMISSIONS if key not in dashboard_auth.PARENT_OF)])
        first, second, small = self.user(), self.user(), self.user("social.links.neu")
        self.store(first["id"], everything)
        self.store(second["id"], ["edit.embeds", "social.moderate", "moderate.ban", "frueher.einmal", 7])
        with self.bus.db:
            self.bus.db.execute("INSERT INTO dashboard_sessions(id,csrf,expires,user_id,user_version) VALUES ('s','c',?,?,?)", (time.time() + 60, first["id"], first["auth_version"]))
        waiting = self.bus.enqueue("jarvis", GUILD, "settings", {"patch": {"embed_templates": {"welcome": {"title": "A", "color": "#112233"}}}}, "request-key-12345678",
                                   actor_id=second["id"], actor_version=second["auth_version"])
        self.reopen()
        self.assertEqual(self.stored(first["id"]), sorted(PERMISSIONS))
        # No rights are added that the person did not have, not even the matching view rights.
        self.assertEqual(self.stored(second["id"]), sorted([*PARENTS["edit.embeds"][1], *PARENTS["social.moderate"][1], "moderate.ban"]))
        self.assertEqual(self.auth.get(small["id"])["permissions"], ["social.links.neu", "social.view.links"])
        entries = dict(self.splits())
        self.assertEqual(set(entries), {first["id"], second["id"]})
        self.assertEqual(entries[second["id"]]["unknown"], ["frueher.einmal", "7"])
        self.assertEqual(entries[second["id"]]["before"], ["edit.embeds", "social.moderate", "moderate.ban", "frueher.einmal", 7])
        self.assertEqual(entries[second["id"]]["removed"], ["7", "edit.embeds", "frueher.einmal", "social.moderate"])
        # Still signed in, and the order that waits for the bot is still good.
        self.assertEqual(self.bus.db.execute("SELECT COUNT(*) FROM dashboard_sessions").fetchone()[0], 1)
        self.assertEqual(self.auth.get(first["id"])["auth_version"], first["auth_version"])
        self.assertEqual(self.bus.waiting_settings("jarvis"), [(GUILD, {"embed_templates": {"welcome": {"title": "A", "color": "#112233"}}})])
        action = self.bus.claim("jarvis")
        self.assertEqual((action["id"], self.bus.authorize_queued(action)["id"]), (waiting, second["id"]))

    def test_the_split_happens_once(self):
        user = self.user()
        self.store(user["id"], ["social.edit"])
        for _ in range(3):
            self.reopen()
        self.assertEqual(len(self.splits()), 1)
        # Older programs look at this value. Another number would make them sign everybody out and start over.
        self.assertEqual(self.bus.meta("auth_schema"), "2")

    def test_a_broad_right_saved_later_by_an_older_website_is_understood_at_once(self):
        user = self.user("view.overview")
        self.store(user["id"], ["edit.commands", "view.overview", "weg"])
        self.assertEqual(self.auth.get(user["id"])["permissions"], sorted([*PARENTS["edit.commands"][1], "view.overview"]))
        self.auth.update_user(self.owner, user["id"], {"display_name": "Neu"})
        self.assertEqual(self.stored(user["id"]), sorted([*PARENTS["edit.commands"][1], "view.overview"]))
        self.store(user["id"], ["edit.commands"])
        self.reopen()
        self.assertEqual(self.stored(user["id"]), sorted(PARENTS["edit.commands"][1]))

    def test_damaged_lists_mean_no_rights(self):
        for text in ("", "{", "null", '"view.logs"', "5", '{"view.logs": true}', '[["view.logs"], {"a": 1}]'):
            user = self.user()
            self.store(user["id"], text)
            self.assertEqual(self.auth.get(user["id"])["permissions"], [], text)
            self.reopen()
            self.assertEqual(self.auth.get(user["id"])["permissions"], [], text)

    def test_website_and_both_bots_start_at_the_same_moment(self):
        users = [self.user() for _ in range(5)]
        for user in users:
            self.store(user["id"], ["social.edit", "edit.general"])
        self.bus.close()
        code = ("import sys;sys.path.insert(0,sys.argv[1]);from botapp.control_bus import ControlBus;b=ControlBus(sys.argv[2]);"
                "print(sorted({tuple(u['permissions']) for u in b.auth.users() if not u['is_owner']}));b.close()")
        path = str(Path(self.temp.name) / "control.sqlite")
        running = [subprocess.Popen([sys.executable, "-B", "-c", code, str(REPO / bot), path], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) for bot in ("Jarvis", "Ultron", "Jarvis")]
        results = [process.communicate(timeout=50) for process in running]
        self.assertEqual([process.returncode for process in running], [0] * 3, results)
        self.assertEqual({out for out, _ in results}, {str([tuple(sorted([*PARENTS["social.edit"][1], *PARENTS["edit.general"][1]]))]) + "\n"})
        self.bus = ControlBus(path)
        self.assertEqual(sorted(target for target, _ in self.splits()), sorted(user["id"] for user in users))

    def test_while_old_and_new_programs_run_together_things_are_only_refused(self):
        """The old check was: is this exact id in the list. After the split it finds no broad id any more."""
        old_rights = {"view.analytics", "view.logs", "edit.channels", "edit.sources", "manage.xp", "edit.activity", "edit.commands", "edit.embeds", "edit.general", "run.scan",
                      "moderate.timeout", "social.view", "social.edit", "social.moderate", "social.giveaway", "social.connect"}
        self.assertEqual(set(PARENTS), old_rights)
        for stored in (*PARENTS, *PERMISSIONS):
            after = small_permissions([stored])[0]
            opened = {key for key in after if key not in dashboard_auth.PARENT_OF}  # The only ids both versions know.
            self.assertLessEqual(opened, {stored})


class DiscordRuleTests(unittest.TestCase):
    """The same function decides on the website and once more inside the bot."""

    def test_channels_belong_to_one_bot(self):
        change = {"patch": {"channels": {"logs": "1"}}}
        for bot, other in (("jarvis", "ultron"), ("ultron", "jarvis")):
            authorize_action(person("edit.channels." + bot), "settings", change, bot)
            self.assertFalse(allowed(authorize_action, person("edit.channels." + bot), "settings", change, other))
            self.assertFalse(allowed(authorize_action, person("edit.channels." + bot), "settings", change))
        authorize_action(person("edit.channels.jarvis", "edit.channels.ultron"), "settings", change)

    def test_length_of_a_pause_in_every_spelling(self):
        short, long = person("moderate.timeout.kurz"), person("moderate.timeout.lang")
        order = lambda duration: {"command": "timeout", "target": "1", "duration": duration}
        for duration in ("1s", "10m", "60m", "1h", "3600s", "59m60s", "1H", "30m30m"):
            self.assertTrue(allowed(authorize_action, short, "moderation", order(duration)), duration)
            self.assertFalse(allowed(authorize_action, long, "moderation", order(duration)), duration)
        for duration in ("61m", "3601s", "1h1s", "1s1h", "2h", "28d", "1D", "\u0661\u0660h"):
            self.assertFalse(allowed(authorize_action, short, "moderation", order(duration)), duration)
            self.assertTrue(allowed(authorize_action, long, "moderation", order(duration)), duration)
        for duration in (None, "", 0, 10, True, [], ["10m"], "10", "10 m", " 10m", "10m ", "-10m", "1e3s", "10w", "29d", "0s", "9" * 5000 + "s", "1h;30d", {"a": 1}):
            for user in (short, long, person("moderate.timeout.kurz", "moderate.timeout.lang")):
                with self.subTest(duration=str(duration)[:20]), self.assertRaises(ValueError):
                    authorize_action(user, "moderation", order(duration))
        authorize_action(short, "moderation", {"command": "timeout"})  # The bot then takes ten minutes.
        self.assertFalse(allowed(authorize_action, person("moderate.ban"), "moderation", order("10m")))

    def test_two_names_for_one_order_do_not_help(self):
        user = person("moderate.timeout.kurz")
        self.assertFalse(allowed(authorize_action, user, "moderation", {"command": "ban", "action": "timeout"}))
        for wrong in (None, ["ban"], {"ban": 1}, "BAN", "ban ", "timeout.kurz", "timeout.lang"):
            with self.subTest(wrong=wrong), self.assertRaises(ValueError):
                authorize_action(person(*PERMISSIONS), "moderation", {"command": wrong, "action": "timeout"})

    def test_xp_orders(self):
        rights = {"add": {"manage.xp.geben"}, "remove": {"manage.xp.nehmen"}, "set": {"manage.xp.geben", "manage.xp.nehmen"}, "boost": {"manage.xp.booster"}, "cancel_boost": {"manage.xp.booster"}}
        for operation, needs in rights.items():
            for key in PARENTS["manage.xp"][1]:
                self.assertEqual(allowed(authorize_action, person(key), "xp", {"operation": operation}), needs == {key}, (operation, key))
            authorize_action(person(*needs), "xp", {"operation": operation})
        for wrong in (None, "", ["add"], "ADD"):
            with self.assertRaises(ValueError):
                authorize_action(person(*PERMISSIONS), "xp", {"operation": wrong})

    def test_unusual_shapes_need_every_right_below(self):
        for key, parent in (("command_settings", "edit.commands"), ("embed_templates", "edit.embeds")):
            leaves = PARENTS[parent][1]
            for value in ({}, None, [], "x", 5, {"help": None}, {"help": {}}, {"help": []}, {"help": "x"}):
                for missing in leaves:
                    self.assertFalse(allowed(authorize_action, person(*set(leaves) - {missing}), "settings", {"patch": {key: value}}, "jarvis"), (key, value, missing))
            with self.assertRaises(ValueError):
                authorize_action(person(*PERMISSIONS), "settings", {"patch": {key: {"help": {"geheim": 1}}}}, "jarvis")
        for wrong in ({}, None, [], {"unbekannt": 1}, {"text_xp": 1, "unbekannt": 1}):
            with self.assertRaises(ValueError):
                authorize_action(person(*PERMISSIONS), "settings", {"patch": wrong}, "jarvis")
        for key in OWNER_SETTINGS:
            self.assertFalse(allowed(authorize_action, person(*PERMISSIONS), "settings", {"patch": {key: []}}, "jarvis"))

    CURRENT = {"embed_templates": {"welcome": {"title": "Hallo", "color": "#111111", "image_style": {"preset": "a", "x": 1}}}, "color": "#222222", "channels": {"logs": "100000000000000078"},
               "admin_role_ids": ["1"], "level_roles": {"5": 7, "9": 8}, "log_message_content": True}

    def test_unchanged_values_are_left_out_and_never_travel_along(self):
        user = person("edit.embeds.texte")
        sent = {"embed_templates": {"welcome": {"title": "Neu", "color": "#111111", "image_style": {"preset": "a", "x": 1}}}}
        self.assertEqual(own_part(user, sent, self.CURRENT, "jarvis"), {"embed_templates": {"welcome": {"title": "Neu"}}})
        for field, value in (("color", "#111112"), ("color", None), ("color", ["#111111"]), ("image_style", {"preset": "b"}), ("image_style", {"neu": 1}), ("image_url", ""), ("color", {})):
            changed = copy.deepcopy(sent)
            changed["embed_templates"]["welcome"][field] = value
            self.assertFalse(allowed(own_part, user, changed, self.CURRENT, "jarvis"), (field, value))
        # Nothing but unchanged values: there is nothing this person could save.
        self.assertFalse(allowed(own_part, user, {"embed_templates": {"welcome": {"color": "#111111"}}}, self.CURRENT, "jarvis"))
        self.assertEqual(sent["embed_templates"]["welcome"]["color"], "#111111")

    def test_values_nobody_showed_cannot_be_guessed(self):
        user = person("edit.embeds.texte")
        for patch_ in ({"admin_role_ids": ["1"]}, {"color": "#222222"}, {"log_message_content": True}, {"channels": {"logs": "100000000000000078"}}):
            both = {"embed_templates": {"welcome": {"title": "Neu"}}, **patch_}
            hidden = patch_.keys() - dashboard_auth.readable_settings(user, "jarvis")
            self.assertTrue(hidden)
            self.assertFalse(allowed(own_part, user, both, self.CURRENT, "jarvis"), patch_)
            reader = person("edit.embeds.texte", "view.settings")
            self.assertEqual(own_part(reader, both, self.CURRENT, "jarvis"), {"embed_templates": {"welcome": {"title": "Neu"}}})

    def test_numbers_as_text_and_reward_roles(self):
        reader = person("edit.links", "view.settings")
        for patch_, same in (({"channels": {"logs": 100000000000000078}}, True), ({"channels": {"logs": "100000000000000079"}}, False), ({"level_roles": {"5": "7", "9": "8"}}, True),
                             ({"level_roles": {"5": 7}}, False), ({"log_message_content": 1}, False), ({"log_message_content": "True"}, False)):
            self.assertEqual(allowed(own_part, reader, {"links": {"discord": "x"}, **patch_}, self.CURRENT, "jarvis"), same, patch_)


class InsideTheBotTests(unittest.IsolatedAsyncioTestCase):
    """The bot itself, with a Discord made of stand-ins. It asks again right before it acts."""

    async def asyncSetUp(self):
        try:
            import discord
            from botapp import moderation, store
        except ImportError:
            self.skipTest("Die Discord-Bibliothek ist hier nicht installiert.")
        asyncio.get_running_loop().set_debug(False)
        self.moderation, self.temp = moderation, tempfile.TemporaryDirectory()
        self.bus, self.bot_store = ControlBus(Path(self.temp.name) / "control.sqlite"), store.Store(":memory:")
        self.bus.auth.setup_owner(RECORD)
        self.owner = self.bus.auth.get("owner")
        self.account = self.bus.auth.create_user(self.owner, username="freund", display_name="Freund", record=RECORD, permissions=["moderate.timeout.kurz"])
        settings = {"name": "Ultron", "features": ["timeout", "ban"], "channels": {"moderation": 8}}
        everything = SimpleNamespace(moderate_members=True, ban_members=True, administrator=False)
        people = {identity: SimpleNamespace(id=identity, top_role=rank, roles=[], bot=False, guild_permissions=everything, timeout=AsyncMock(), timed_out_until=None) for identity, rank in ((10, 5), (20, 10), (30, 1))}
        people[30].guild_permissions = SimpleNamespace(administrator=False)
        channel = Mock(spec=discord.TextChannel)
        channel.permissions_for.return_value = SimpleNamespace(view_channel=True, send_messages=True, embed_links=True)
        self.target, self.author = people[30], people[10]
        self.guild = SimpleNamespace(id=1, owner_id=99, me=people[20], fetch_member=AsyncMock(side_effect=people.get), get_channel=Mock(return_value=channel), ban=AsyncMock())
        self.runner, self.number = moderation.Moderation(SimpleNamespace(store=self.bot_store, settings=lambda _: settings, style=lambda friendly, _: friendly)), 0

    async def asyncTearDown(self):
        self.bot_store.close()
        self.bus.close()
        self.temp.cleanup()

    async def run_order(self, duration, command="timeout"):
        self.number += 1
        payload = {"command": command, "target": "30", "duration": duration, "reason": "Test", "confirm": True}
        self.bus.enqueue("ultron", "1", "moderation", payload, f"request-key-{self.number:08}", actor_id=self.account["id"], actor_version=self.account["auth_version"])
        action = self.bus.claim("ultron")
        message = SimpleNamespace(id=self.number, guild=self.guild, author=self.author, channel=SimpleNamespace(id=0), content="Dashboard: timeout", jump_url=None,
                                  dashboard_account=self.account, dashboard_authorize=lambda: self.bus.authorize_queued(action))
        return await self.runner.execute(message, command, ["30", *([duration] if command == "timeout" else []), "Test"])

    async def test_a_short_pause_does_not_end_a_long_one(self):
        now = datetime.now(timezone.utc)
        self.target.timed_out_until = now + timedelta(days=7)
        with self.assertRaises(AuthorizationError) as caught:
            await self.run_order("1s")
        self.assertIn(LABELS["moderate.untimeout"], str(caught.exception))
        self.target.timeout.assert_not_awaited()
        for running in (None, now + timedelta(minutes=20), now - timedelta(days=1)):
            self.target.timed_out_until = running
            await self.run_order("1h")
        self.assertEqual(self.target.timeout.await_count, 3)
        self.bus.auth.update_user(self.owner, self.account["id"], {"permissions": ["moderate.timeout.kurz", "moderate.untimeout"]})
        self.account = self.bus.auth.get(self.account["id"])
        self.target.timed_out_until = now + timedelta(days=7)
        await self.run_order("1s")
        self.assertEqual(self.target.timeout.await_count, 4)

    async def test_what_is_not_allowed_never_reaches_discord(self):
        for duration, command in (("61m", "timeout"), ("28d", "timeout"), ("1h", "ban")):
            with self.assertRaises(AuthorizationError):
                await self.run_order(duration, command)
        self.assertIs(self.moderation.duration_seconds, dashboard_auth.duration_seconds)
        self.target.timeout.assert_not_awaited()
        self.guild.ban.assert_not_awaited()

    def test_both_bots_use_the_same_moderation(self):
        self.assertEqual(*((REPO / bot / "botapp/moderation.py").read_bytes() for bot in ("Jarvis", "Ultron")))


# --- every change of the website ------------------------------------------------------------------
COMMAND, TIMER, MAIN, LINK, RUNNING, ENDED = (letter * 16 for letter in "cdabef")
VALUES = {
    "aktiv": (False, "social.anaus"), "kanalname": ("Neu", "social.einstellungen"), "befehlszeichen": ("?", "social.einstellungen"), "namen_zeigen": ("nie", "social.einstellungen"),
    "nur_wenn_live": (True, "social.einstellungen"), "zuruf_aktiv": (False, "social.zuruf"), "zuruf_stufe": ("vip", "social.zuruf"), "plaudern_aktiv": (False, "social.bots.aufgaben"),
    "stammgast_ab_nachrichten": (100, "social.stammgaeste"), "nie_bestrafen": (["lena"], "social.schutz.ausnahmen"), "ansagen": ({"bann": "Tschüss {user}"}, "social.texte"),
    "ansagen_aktiv": ({"bann": False}, "social.texte"), "bots": ({"youtube": {"ultron": False}}, "social.bots.schalten"), "aufgaben": ({"links": False}, "social.bots.aufgaben"),
}
GUARD_VALUES = {"frei_ab": ("besitzer", "ausnahmen"), "erlaubt": (["neu.example"], "ausnahmen"), "liste": (["wort"], "woerter"), "stufen": ([1, 2, 3], "regeln"),
                "ab_zeichen": (33, "regeln"), "prozent": (44, "regeln"), "hoechstens": (55, "regeln"), "anzahl": (7, "regeln"), "sekunden": (77, "regeln")}
DISCORD_VALUES = {
    "links": ({"youtube": "https://youtube.com/@neu"}, "edit.links"), "sources": ([{"platform": "twitch", "account": "neu", "enabled": True}], "edit.sources.liste"),
    "stream_delay_seconds": (5, "edit.sources.tempo"), "poll_seconds": (400, "edit.sources.tempo"), "live_poll_seconds": (900, "edit.sources.tempo"),
    "text_xp": (3, "edit.activity.text"), "minimum_message_length": (4, "edit.activity.text"), "text_cooldown_seconds": (6, "edit.activity.text"),
    "voice_enabled": (False, "edit.activity.sprache"), "voice_xp_per_minute": (9, "edit.activity.sprache"), "voice_message_xp_per_minute": (8, "edit.activity.sprache"),
    "voice_minimum_members": (3, "edit.activity.sprache"), "birthday_time": ("09:00", "edit.birthdays"), "timezone": ("Europe/Berlin", "edit.birthdays"), "leap_day": ("mar1", "edit.birthdays"),
    "messages": ({"welcome": "Hallo {name}"}, "edit.embeds.texte"), "color": ("#112233", "edit.embeds.farbe"), "creator_name": ("Neu", "edit.general.name"),
    "features": (["links", "rank"], "edit.general.funktionen"), "log_message_content": (False, "edit.general.protokoll"), "level_roles": ({"5": "77"}, "edit.roles"),
    "history_scan_limit": (10, "run.scan.einstellen"), "history_scan_overrides": ({"welcome": 5}, "run.scan.einstellen"),
}
PART_VALUES = {
    "command_settings": {"enabled": (False, "schalten"), "ephemeral": (True, "sichtbarkeit"), "allowed_channel_ids": (["456"], "sichtbarkeit"), "name": ("neu", "namen"), "description": ("Neu", "namen")},
    "embed_templates": {"title": ("Neu", "texte"), "description": ("Neu", "texte"), "footer": ("Neu", "texte"), "author": ("Neu", "texte"), "fields": ([{"name": "a", "value": "b"}], "texte"),
                        "section_divider": (True, "texte"), "image_url": ("https://bild.example/a.png", "karten"), "thumbnail_url": ("https://bild.example/b.png", "karten"),
                        "use_default_banner": (True, "karten"), "image_style": ({"preset": "terminal"}, "karten"), "color": ("#445566", "farbe")},
}


def attempts():
    """[(name, method, path, body, needed rights, preparation)]"""
    result = []

    def add(name, method, path, body, *rights, prepare=None):
        result.append((name, method, path, body, frozenset(rights), prepare))

    def order(name, kind, payload, *rights, prepare=None):
        add(name, "POST", "/api/social/actions", {"kind": kind, "payload": payload, "confirm": True}, *rights, prepare=prepare)

    def discord(name, kind, payload, *rights, bot="jarvis"):
        add(name, "POST", "/api/actions", {"bot": bot, "guild": GUILD, "kind": kind, "payload": payload}, *rights)

    for key, (value, right) in VALUES.items():
        add("social " + key, "PATCH", "/api/social/settings", {key: value}, right)
    for name, fields in schema.DEFAULT_SETTINGS["schutz"].items():
        for field, now in fields.items():
            value, right = (not now, "schalten") if field == "aktiv" else GUARD_VALUES[field]
            add(f"schutz {name} {field}", "PATCH", "/api/social/settings", {"schutz": {name: {field: value}}}, "social.schutz." + right)
    add("letzten Bot ausschalten", "PATCH", "/api/social/settings", {"bots": {"twitch": {"jarvis": False}}}, "social.bots.schalten", "social.anaus", prepare="one_bot_left")
    items = {
        "commands": ("befehle", COMMAND, {"name": "neu", "reply": "x"}, {"name": "anders", "aliases": ["a"], "reply": "Neu", "persona": "ultron", "level": "mod", "cooldown": 7, "platforms": ["twitch"]}),
        "timers": ("timer", TIMER, {"name": "Neu", "text": "x"}, {"name": "anders", "text": "Neu", "persona": "ultron", "minutes": 33, "min_messages": 9, "platforms": ["youtube"]}),
        "links": ("links", LINK, {"name": "neu", "url": "neu.example"}, {"name": "anders", "url": "https://anders.example", "words": ["x"], "main": True}),
    }
    for kind, (area, identity, fresh, fields) in items.items():
        add(f"{area} neu", "POST", f"/api/social/{kind}", fresh, f"social.{area}.neu")
        for field, value in fields.items():
            add(f"{area} {field}", "PATCH", f"/api/social/{kind}/{identity}", {field: value}, f"social.{area}.aendern")
        add(f"{area} löschen", "DELETE", f"/api/social/{kind}/{identity}", None, f"social.{area}.loeschen")
        if kind != "links":
            add(f"{area} ausschalten", "PATCH", f"/api/social/{kind}/{identity}", {"enabled": False}, f"social.{area}.schalten")
            add(f"{area} beides", "PATCH", f"/api/social/{kind}/{identity}", {"enabled": False, "platforms": ["youtube"], "persona": "ultron"}, f"social.{area}.schalten", f"social.{area}.aendern")
    add("neuer Hauptlink", "POST", "/api/social/links", {"name": "neu", "url": "neu.example", "main": True}, "social.links.neu", "social.links.aendern")
    add("Stammgast", "POST", "/api/social/regulars", {"platform": "twitch", "user_id": "1", "on": True}, "social.stammgaeste")
    lena, paused = {"platform": "twitch", "name": "Lena"}, {"platform": "twitch", "name": "Max"}
    order("sagen", "say", {"text": "Hallo"}, "social.sagen")
    order("kurze Pause", "pause", {**lena, "seconds": 600}, "social.pause.kurz")
    order("lange Pause", "pause", {**lena, "seconds": 601}, "social.pause.lang")
    order("Pause verkürzen", "pause", {**paused, "seconds": 1}, "social.pause.kurz", "social.pause.beenden")
    order("Pause beenden", "unpause", paused, "social.pause.beenden")
    order("Pause beenden ohne Pause", "unpause", lena, "social.pause.beenden", "social.entbannen")
    order("bannen", "ban", lena, "social.bann")
    order("entbannen", "unban", lena, "social.entbannen")
    order("entbannen mit Pause", "unban", paused, "social.entbannen", "social.pause.beenden")
    order("Gewinnspiel starten", "gewinnspiel_start", {"prize": "Mütze"}, "social.gewinnspiel.starten", prepare="no_giveaway")
    order("ziehen", "gewinnspiel_ende", {"id": RUNNING}, "social.gewinnspiel.ziehen")
    order("neu ziehen", "gewinnspiel_neu", {"id": ENDED}, "social.gewinnspiel.neu")
    order("abbrechen", "gewinnspiel_abbruch", {"id": RUNNING}, "social.gewinnspiel.abbrechen")
    for platform, key in (("twitch", "neue-client-id"), ("youtube", "1-a.apps.googleusercontent.com")):
        add("Zugang " + platform, "PUT", "/api/social/apps/" + platform, {"client_id": key}, "social.zugang")
        for role in ("kanal", "jarvis", "ultron"):
            add(f"verbinden {platform} {role}", "POST", "/api/social/connect", {"slot": f"{platform}:{role}"}, "social.verbinden." + platform)
        add("trennen " + platform, "POST", "/api/social/disconnect", {"slot": platform + ":kanal"}, "social.trennen", prepare="connected")
        add("anderes Konto " + platform, "POST", "/api/social/connect", {"slot": platform + ":kanal"}, "social.verbinden." + platform, "social.trennen", prepare="connected")
        add("Code aufgeben " + platform, "POST", "/api/social/disconnect", {"slot": platform + ":jarvis"}, "social.verbinden." + platform, prepare="waiting_code")
        add("altes Konto mit Code trennen " + platform, "POST", "/api/social/disconnect", {"slot": platform + ":ultron"}, "social.trennen", prepare="waiting_code")
    for path, body in (("", {"text": "hallo"}), ("/wait", {"seconds": 5}), ("/reset", {})):
        add("Test-Chat" + path, "POST", "/api/social/probe" + path, body, "social.probe")

    for bot in ("jarvis", "ultron"):
        discord("Kanäle " + bot, "settings", {"patch": {"channels": {"logs": "456"}}}, "edit.channels." + bot, bot=bot)
    for key, (value, right) in DISCORD_VALUES.items():
        discord("Discord " + key, "settings", {"patch": {key: value}}, right)
    for key, parent in (("command_settings", "edit.commands"), ("embed_templates", "edit.embeds")):
        for field, (value, right) in PART_VALUES[key].items():
            discord(f"{key} {field}", "settings", {"patch": {key: {"rank" if key == "command_settings" else "welcome": {field: value}}}}, f"{parent}.{right}")
        discord(key + " ganz", "settings", {"patch": {key: {"rank" if key == "command_settings" else "welcome": {field: value for field, (value, _) in PART_VALUES[key].items()}}}}, *PARENTS[parent][1])
    discord("zwei Bereiche", "settings", {"patch": {"text_xp": 3, "voice_enabled": False}}, "edit.activity.text", "edit.activity.sprache")
    discord("nachladen", "scan", {}, "run.scan.starten")
    discord("aktualisieren", "sync", {}, "run.sync")
    discord("schreiben", "send_embed", {"channel_id": "456", "template": {"title": "x"}, "confirm": True}, "send.messages")
    for operation, rights in (("add", ["geben"]), ("remove", ["nehmen"]), ("set", ["geben", "nehmen"]), ("boost", ["booster"]), ("cancel_boost", ["booster"])):
        discord("XP " + operation, "xp", {"operation": operation, "amount": 5, "confirm": True}, *("manage.xp." + right for right in rights))
    for command in ("ban", "unban", "kick", "untimeout", "reinvite"):
        discord(command, "moderation", {"command": command, "target": "123", "reason": "Test", "confirm": True}, "moderate." + command)
    discord("unban mit Einladung", "moderation", {"command": "unban", "target": "123", "reason": "Test", "notify": True, "confirm": True}, "moderate.unban", "moderate.reinvite")
    discord("timeout kurz", "moderation", {"command": "timeout", "target": "123", "duration": "1h", "reason": "Test", "confirm": True}, "moderate.timeout.kurz")
    discord("timeout lang", "moderation", {"command": "timeout", "target": "123", "duration": "61m", "reason": "Test", "confirm": True}, "moderate.timeout.lang")

    add("Zugang anlegen", "POST", "/api/users", {"username": "neu", "display_name": "Neu", "password": PASSWORD}, "users.create")
    add("gesperrten Zugang anlegen", "POST", "/api/users", {"username": "neu", "password": PASSWORD, "enabled": False}, "users.create", "users.disable")
    for field, value, right in (("display_name", "Neu", "edit"), ("password", PASSWORD, "password"), ("permissions", [], "permissions"), ("enabled", False, "disable")):
        add("Zugang " + field, "PATCH", "/api/users/{target}", {field: value}, "users." + right)
    return result


ATTEMPTS = attempts()
# Everybody may do these for the own account, or they change nothing. Watching and stopping people belongs to the owner alone and has its own tests.
OWN = {"/api/setup", "/api/login", "/api/logout", "/api/password", "/api/preferences", "/api/card-preview", "/api/helper/fragen", "/api/helper/verbessern", "/api/stimme"}
ELSEWHERE = ("/api/operator", "/api/blick")
BROAD = []  # Broad rights asked for while something is being changed.


class RightsCase(SiteCase):
    async def asyncSetUp(self):
        await super().asyncSetUp()
        owner = self.bus.auth.get("owner")
        self.target = self.bus.auth.create_user(owner, username="ziel", display_name="Ziel", record=RECORD, permissions=[])["id"]
        self.tester = self.bus.auth.create_user(owner, username="tester", display_name="Tester", record=RECORD, permissions=[])["id"]
        self.who = self.sign_in(self.tester)
        self.publish()
        self.prepare()
        BROAD.clear()

    def publish(self):
        """After fifteen seconds without a report a bot counts as switched off."""
        for bot in ("jarvis", "ultron"):
            self.bus.publish(bot, {"online": True, "name": bot.title(), "guilds": [self.guild(bot)], "schema": settings_schema.SCHEMA, "command_defaults": settings_schema.COMMAND_DEFAULTS,
                                   "channel_labels": settings_schema.CHANNEL_LABELS, "template_labels": {"welcome": "Willkommen"}})

    @staticmethod
    def guild(bot):
        guild = offline_state.example_guild(bot)
        del guild["example"]
        events = [{"title": title, "text": title} for title in ("Nachricht gelöscht", "Bann", "Mitglied beigetreten", "Etwas Neues")]
        return {**guild, "id": GUILD, "events": events, "moderation": [{"reason": "x"}], "moderation_history": [{"reason": "x"}], "xp_admin": {"boosts": []}, "scans": [{"status": "fertig"}]}

    def give(self, permissions):
        """Exactly these, also without the view rights that belong to them. The sign-in stays valid."""
        with self.bus.db:
            self.bus.db.execute("UPDATE dashboard_users SET permissions=? WHERE id=?", (json.dumps(sorted(permissions)), self.tester))

    def prepare(self, special=None):
        """The same small world before every change."""
        store, now = self.store, time.time()
        with store.db:
            for table in ("commands", "timers", "links", "giveaways", "pauses", "viewers", "connections", "jobs", "chat", "log"):
                store.db.execute("DELETE FROM social_" + table)
            store.db.execute("DELETE FROM social_meta WHERE key='settings'")
            store.db.execute("INSERT INTO social_commands VALUES (?,'alt',?,0,1,1)", (COMMAND, json.dumps(schema.validate_command({"name": "alt", "reply": "Antwort", "level": "vip"}))))
            store.db.execute("INSERT INTO social_timers VALUES (?,?,0,1,1)", (TIMER, json.dumps(schema.validate_timer({"name": "Alt", "text": "Text"}))))
            for identity, name, main in ((MAIN, "haupt", True), (LINK, "zweiter", False)):
                store.db.execute("INSERT INTO social_links VALUES (?,?,?,1,1)", (identity, name, json.dumps(schema.validate_link({"name": name, "url": name + ".example", "main": main}))))
            for identity, status in ((RUNNING, "laeuft"), (ENDED, "beendet")):
                store.db.execute("INSERT INTO social_giveaways VALUES (?,?,?,?,?,'[]','',1)", (identity, json.dumps(schema.validate_giveaway({"prize": "Mütze"})), status, now, now + 60))
            for identity, name in (("1", "Lena"), ("2", "Max")):
                store.db.execute("INSERT INTO social_viewers(platform,user_id,name,messages,last_seen) VALUES ('twitch',?,?,1,?)", (identity, name, now))
        store.add_pause("twitch", "2", "Max", 100000, "Spam", "Basti")
        store.add_chat("twitch", "1", "Lena", "alle", "Vertraulicher Chat")
        store.log("twitch", "pause", "Vertraulicher Verlauf")
        self.vault.set_app("youtube", "planted.apps.googleusercontent.com", "GOCSPX-planted")
        self.worker_on()
        if special == "one_bot_left":
            store.change_settings({"bots": {"twitch": {"ultron": False}, "youtube": {"jarvis": False, "ultron": False}}})
        elif special == "no_giveaway":
            store.cancel_giveaway(RUNNING)
        elif special == "connected":
            for platform in schema.PLATFORMS:
                store.set_connection(platform + ":kanal", "verbunden", account_id="1", account_name="geheimes_konto")
        elif special == "waiting_code":
            for platform in schema.PLATFORMS:
                store.set_connection(platform + ":jarvis", "wartet", details={"user_code": "ABCD"})
                store.set_connection(platform + ":ultron", "wartet", account_id="7", account_name="altes_konto", details={"user_code": "ABCD"})
        with self.bus.db:
            self.bus.db.execute("DELETE FROM dashboard_users WHERE username='neu'")
            self.bus.db.execute("UPDATE dashboard_users SET enabled=1,permissions='[]',display_name='Ziel' WHERE id=?", (self.target,))

    def picture(self):
        """Everything a change could touch."""
        users = [tuple(row) for row in self.bus.db.execute("SELECT id,username,display_name,password,enabled,permissions,auth_version FROM dashboard_users WHERE id!=? ORDER BY id", (self.tester,))]
        return [line for line in self.store.db.iterdump() if "'worker'" not in line], self.vault.path.read_bytes(), users, self.bus.db.execute("SELECT COUNT(*) FROM dashboard_actions").fetchone()[0]

    async def attempt(self, entry):
        """-> (status, error text)"""
        _, method, path, body, _, _ = entry
        if path == "/api/actions":
            body = {**body, "request_key": secrets.token_hex(12)}
        async with self.client.request(method, path.replace("{target}", self.target), data=json.dumps(body) if body is not None else None,
                                       headers={**self.who, "Content-Type": "application/json"}) as response:
            data = await response.json()
        return response.status, data.get("error", "")


def noticing_broad_rights(work):
    """has() and require() of the website, writing down every broad right that is asked for during a change."""
    def wrapped(user, permission):
        if permission in PARENTS:
            BROAD.append(permission)
        return work(user, permission)
    return wrapped


class EveryChangeTests(RightsCase):
    def test_table_covers_every_right_and_every_route(self):
        reading = {key for key in PERMISSIONS if key.startswith(("view.", "social.view."))}
        self.assertEqual({right for entry in ATTEMPTS for right in entry[4]}, PERMISSIONS - reading)
        self.assertEqual(set(VALUES) | {"schutz"}, set(schema.DEFAULT_SETTINGS))
        self.assertEqual(set(DISCORD_VALUES) | set(PART_VALUES) | {"channels"}, SETTING_KEYS)
        self.assertEqual({key: set(value) for key, value in PART_VALUES.items()}, {key: set(value) for key, value in PART_RIGHTS.items()})
        seen = {(method, path.replace("{target}", "0" * 32)) for _, method, path, *_ in ATTEMPTS}
        for route in self.app.router.routes():
            pattern = route.resource.get_info().get("pattern") or re.compile(re.escape(route.resource.canonical))
            if route.method in {"GET", "HEAD", "OPTIONS"} or route.resource.canonical in OWN or route.resource.canonical.startswith(ELSEWHERE):
                continue
            with self.subTest(route=f"{route.method} {route.resource.canonical}"):
                self.assertTrue(any(method == route.method and pattern.fullmatch(path) for method, path in seen), "Diese Änderung fehlt in der Tabelle ATTEMPTS.")

    async def test_each_right_alone_opens_its_own_changes_and_nothing_else(self):
        problems = []
        before = self.picture()
        # Everything close to the right is tried, and of the rest every fourth change, different ones for each right. That is enough:
        # the last test here shows that every single field stays shut even for somebody with all other rights together.
        kinds = {(entry[1], entry[2], (entry[3] or {}).get("kind"), entry[4]): entry for entry in ATTEMPTS
                 if not entry[0].startswith(("letzten Bot", "anderes Konto", "Code aufgeben"))}.values()  # What these need depends on what was there before.
        with patch.object(social_api, "has", noticing_broad_rights(has)), patch.object(social_api, "require", noticing_broad_rights(require)), \
                patch.object(dashboard_auth, "has", noticing_broad_rights(has)), patch.object(server, "has", noticing_broad_rights(has)):
            for turn, right in enumerate(sorted(PERMISSIONS)):
                self.give([right])
                self.publish()
                self.worker_on()
                for number, entry in enumerate(kinds):
                    far = right.split(".")[:2] not in [key.split(".")[:2] for key in entry[4]]
                    if entry[4] != {right} and not (far and (number + turn) % 4):
                        status, error = await self.attempt(entry)
                        if status != 403 or "Frag die Person" not in error and not entry[0].startswith("Zugang"):
                            problems.append(f"{right}: {entry[0]} -> {status} {error}")
                if self.picture() != before:
                    problems.append(f"{right}: etwas wurde trotz Ablehnung geändert")
                    self.prepare()
                    before = self.picture()
        self.assertEqual(problems[:20], [])
        self.assertEqual(BROAD, [])

    async def test_exactly_the_named_rights_are_enough(self):
        problems = []
        for entry in ATTEMPTS:
            self.publish()
            self.prepare(entry[5])
            self.give(entry[4])
            before = self.picture()
            status, error = await self.attempt(entry)
            if status not in {200, 201, 202}:
                problems.append(f"{entry[0]} -> {status} {error}")
            elif self.picture() == before and not entry[0].startswith("Test-Chat") and entry[0] != "Zugang permissions":
                problems.append(f"{entry[0]}: angenommen, aber nichts geändert")
            if entry[0].startswith("Zugang"):
                with self.bus.db:
                    self.bus.db.execute("UPDATE dashboard_users SET auth_version=1 WHERE id=?", (self.target,))
        self.assertEqual(problems, [])

    async def test_all_rights_but_one_stop_exactly_there(self):
        problems = []
        for entry in ATTEMPTS:
            if entry[0].startswith("Code aufgeben"):
                continue  # Two different rights open this one, see AttackTests.
            self.publish()
            self.prepare(entry[5])
            before = self.picture()
            for missing in sorted(entry[4]):
                self.give(PERMISSIONS - {missing})
                status, error = await self.attempt(entry)
                if status != 403 or LABELS[missing] not in error:
                    problems.append(f"{entry[0]} ohne {missing} -> {status} {error}")
            if self.picture() != before:
                problems.append(f"{entry[0]}: trotz Ablehnung geändert")
        self.assertEqual(problems, [])


class ReadingRightsTests(RightsCase):
    BASE = {"worker", "connections", "settings", "catalog", "time"}
    PARTS = {
        "social.view.chat": {"chat", "pauses", "regulars"}, "social.view.befehle": {"commands"}, "social.view.links": {"links"}, "social.view.timer": {"timers"},
        "social.view.schutz": {"regulars"}, "social.view.gewinnspiel": {"giveaway", "giveaways", "entries"}, "social.view.verlauf": {"log"}, "social.view.bots": set(), "social.probe": set(),
    }
    SETTINGS = {
        "": {"aktiv", "kanalname", "befehlszeichen", "nur_wenn_live"}, "social.view.schutz": {"schutz", "nie_bestrafen", "stammgast_ab_nachrichten"}, "social.view.chat": {"stammgast_ab_nachrichten"},
        "social.view.bots": {"bots", "aufgaben", "zuruf_aktiv", "zuruf_stufe", "plaudern_aktiv", "namen_zeigen", "ansagen", "ansagen_aktiv"},
    }

    async def test_social_answers_hold_only_the_allowed_parts(self):
        self.prepare("connected")
        self.assertEqual(set().union(*self.SETTINGS.values()), set(schema.DEFAULT_SETTINGS))
        for right in sorted(PERMISSIONS):
            self.give([right])
            view = right in self.PARTS
            state = await self.get("/api/social/state", who=self.who, expect=200 if view else 403)
            live = await self.get("/api/social/live", who=self.who, expect=200 if view else 403)
            if not view:
                continue
            with self.subTest(right=right):
                self.assertEqual(set(state), self.BASE | self.PARTS[right])
                self.assertEqual(set(live), {"worker", "connections", "time"} | self.PARTS[right] & {"chat", "pauses", "giveaway", "entries"})
                self.assertEqual(set(state["settings"]), self.SETTINGS[""] | self.SETTINGS.get(right, set()))
                self.assertEqual("geheimes_konto" in json.dumps([state["connections"], live["connections"]]), right == "social.view.bots")
                self.assertEqual("Vertraulicher Chat" in json.dumps(state, ensure_ascii=False), right == "social.view.chat")
                self.assertEqual("Vertraulicher Verlauf" in json.dumps(state, ensure_ascii=False), right == "social.view.verlauf")

    async def test_codes_and_keys_only_for_the_own_platform(self):
        self.prepare("waiting_code")
        for right, platforms, codes in (("social.verbinden.twitch", {"twitch"}, {"twitch"}), ("social.verbinden.youtube", {"youtube"}, {"youtube"}),
                                        ("social.zugang", {"twitch", "youtube"}, set()), ("social.trennen", set(), set()), ("social.bann", None, set())):
            self.give(["social.view.bots", right])
            for path in ("/api/social/state", "/api/social/live"):
                answer = await self.get(path, who=self.who)
                self.assertEqual({c["platform"] for c in answer["connections"] if "ABCD" in json.dumps(c)}, codes, (right, path))
                self.assertEqual({c["platform"] for c in answer["connections"] if "details" in c}, codes)
                if path.endswith("state"):
                    self.assertEqual(set(answer["apps"]) if "apps" in answer else None, platforms, right)

    async def test_answers_to_changes_show_no_more_than_the_page(self):
        self.give(["social.texte"])  # As left over from the time before: may change, but not look.
        answer = await self.call("PATCH", "/api/social/settings", {"ansagen": {"bann": "Tschüss"}}, who=self.who)
        self.assertEqual(set(answer["settings"]), self.SETTINGS[""])
        self.give(["social.befehle.schalten"])
        self.assertEqual(await self.call("PATCH", "/api/social/commands/" + COMMAND, {"enabled": False}, who=self.who), {"item": {"id": COMMAND}})
        self.give(["social.stammgaeste"])
        self.assertEqual(await self.post("/api/social/regulars", {"platform": "twitch", "user_id": "1", "on": True}, who=self.who), {"ok": True})

    async def test_results_of_orders(self):
        kinds = {"say": {"social.view.chat", "social.sagen"}, "pause": {"social.view.chat", "social.pause.kurz", "social.pause.lang"}, "unpause": {"social.view.chat", "social.pause.beenden"},
                 "ban": {"social.view.chat", "social.bann"}, "unban": {"social.view.chat", "social.entbannen"}, "connect": set(PARENTS["social.connect"][1]), "disconnect": set(PARENTS["social.connect"][1]),
                 **{kind: {"social.view.gewinnspiel", *PARENTS["social.giveaway"][1]} for kind in ("gewinnspiel_start", "gewinnspiel_ende", "gewinnspiel_neu", "gewinnspiel_abbruch")}}
        self.assertEqual(set(kinds), set(social_api.ACTIONS))
        jobs = {kind: self.store.add_job(kind, {}) for kind in kinds}
        for right in sorted(key for key in PERMISSIONS if key.startswith("social.")):
            self.give([right])
            for kind, rights in kinds.items():
                await self.get("/api/social/actions/" + jobs[kind], who=self.who, expect=200 if right in rights else 403)

    async def test_discord_answers_hold_only_the_allowed_parts(self):
        moderation = {"members", "member_sync", "roles", "moderation_history"}
        expected = {
            "view.overview": {"stats"}, "view.analytics.zahlen": {"stats"}, "view.analytics.rangliste": {"leaders"}, "view.members": {"members", "member_sync", "roles"},
            "view.logs.nachrichten": {"events", "index_count", "scans"}, "view.logs.mitglieder": {"events", "index_count", "scans"},
            "view.logs.moderation": {"events", "index_count", "scans", "moderation", "moderation_history"}, "view.settings": {"settings", "roles", "channels"},
            "edit.roles": {"settings", "roles", "channels"}, "run.scan.starten": {"index_count", "scans"}, "run.scan.einstellen": {"index_count", "scans", "settings", "channels"},
            "send.messages": {"channels"}, "moderate.reinvite": moderation | {"channels"}, "run.sync": set(),
            **{key: {"xp_admin", "members", "member_sync", "roles"} for key in PARENTS["manage.xp"][1]},
        }
        shared = {"id", "name", "icon", "owner_present"}
        for right in sorted(PERMISSIONS):
            self.give([right])
            bots = {bot["bot"]: bot for bot in (await self.get("/api/state", who=self.who))["bots"]}
            for bot in ("jarvis", "ultron"):
                guild, wanted = bots[bot]["guilds"][0], expected.get(right)
                if wanted is None:
                    wanted = moderation if right.startswith("moderate.") else {"settings", "channels"} if right.startswith("edit.") else set()
                if right in {"edit.channels.jarvis", "edit.channels.ultron"} and not right.endswith(bot):
                    wanted = set()
                with self.subTest(right=right, bot=bot):
                    self.assertEqual(set(guild) - shared, wanted)
                    if "settings" in guild and right != "view.settings":
                        self.assertEqual({dashboard_auth.PARENT_OF.get(right, right)}, {dashboard_auth.PARENT_OF.get(key, key) for name in guild["settings"] for key in dashboard_auth.setting_rights(name, bot)})
                    self.assertLessEqual(set(bots[bot].get("schema", {})), set(guild.get("settings", {})) | set(settings_schema.SCHEMA) if right == "view.settings" else set(guild.get("settings", {})) | {"stream_delay_seconds"})
        titles = {"view.logs.nachrichten": ["Nachricht gelöscht"], "view.logs.moderation": ["Bann"], "view.logs.mitglieder": ["Mitglied beigetreten"]}
        for right, wanted in titles.items():
            self.give([right])
            self.assertEqual([e["title"] for e in (await self.get("/api/state", who=self.who))["bots"][0]["guilds"][0]["events"]], wanted)
        self.give(titles)
        self.assertEqual(len((await self.get("/api/state", who=self.who))["bots"][0]["guilds"][0]["events"]), 4)
        self.assertEqual(filter_snapshots([{"bot": "jarvis", "guilds": []}], person()), [])

    async def test_page_gets_small_rights_and_the_whole_catalogue(self):
        self.give(["social.moderate"])
        info = await self.get("/api/auth", who=self.who)
        self.assertEqual(info["user"]["permissions"], sorted(PARENTS["social.moderate"][1]))
        self.assertEqual(info["permission_catalog"], json.loads(json.dumps(catalog())))
        self.assertEqual(info["permission_parents"], permission_parents())
        listing = await self.get("/api/users")
        self.assertEqual((listing["catalog"], listing["parents"]), (info["permission_catalog"], info["permission_parents"]))
        self.assertEqual(listing["management"]["grantable_permissions"], sorted(PERMISSIONS))


class AttackTests(RightsCase):
    """A limited account with a tool that sends whatever it likes."""

    async def refused(self, method, path, body, *rights, expect=403, **options):
        self.give(rights)
        before = self.picture()
        answer = await self.call(method, path, body, who=options.pop("who", self.who), expect=expect, **options)
        self.assertEqual(self.picture(), before)
        return answer["error"]

    def discord(self, kind, payload, bot="jarvis", key=None):
        return {"bot": bot, "guild": GUILD, "kind": kind, "payload": payload, "request_key": key or secrets.token_hex(12)}

    def queued(self):
        return [(row["bot"], json.loads(row["payload"])) for row in self.bus.db.execute("SELECT bot,payload FROM dashboard_actions ORDER BY rowid")]

    async def test_forbidden_fields_between_allowed_ones(self):
        settings = "/api/social/settings"
        for body in ({"schutz": {"links": {"stufen": [1, 2, 3], "aktiv": False}}}, {"schutz": {"links": {"stufen": [1, 2, 3]}, "woerter": {"liste": []}, "gross": {"frei_ab": "alle"}}},
                     {"schutz": {"links": {"stufen": [1, 2, 3]}}, "aktiv": False}, {"schutz": {"links": {"stufen": [1, 2, 3], "erlaubt": ["boese.example"]}}}):
            await self.refused("PATCH", settings, body, "social.view.schutz", "social.schutz.regeln")
        await self.refused("PATCH", settings, {"ansagen": {"bann": "x"}, "bots": {"twitch": {"ultron": False}}}, "social.view.bots", "social.texte")
        await self.refused("PATCH", settings, {"aufgaben": {"schutz": False}, "bots": {"youtube": {"jarvis": False}}}, "social.view.bots", "social.bots.aufgaben")
        await self.refused("PATCH", "/api/social/commands/" + COMMAND, {"enabled": False, "reply": "Werbung"}, "social.view.befehle", "social.befehle.schalten")
        await self.refused("PATCH", "/api/social/commands/" + COMMAND, {"level": "alle"}, "social.view.befehle", "social.befehle.schalten", "social.befehle.neu", "social.befehle.loeschen")
        await self.refused("POST", "/api/actions", self.discord("settings", {"patch": {"embed_templates": {"welcome": {"title": "x"}, "farewell": {"color": "#000000"}}}}), "edit.embeds.texte")
        await self.refused("POST", "/api/actions", self.discord("settings", {"patch": {"command_settings": {"rank": {"enabled": False}, "ban": {"ephemeral": False}}}}), "edit.commands.schalten")
        await self.refused("POST", "/api/actions", self.discord("settings", {"patch": {"text_xp": 1, "protected_role_ids": []}}), "edit.activity.text")

    async def test_whole_forms_with_unchanged_values_work_but_carry_nothing_along(self):
        self.give(["social.view.schutz", "social.schutz.regeln"])
        whole = copy.deepcopy(self.store.settings()["schutz"])
        whole["links"]["stufen"] = [5, 6, 7]
        with patch.object(self.store, "change_settings", wraps=self.store.change_settings) as saved:
            await self.call("PATCH", "/api/social/settings", {"schutz": whole}, who=self.who)
        saved.assert_called_once_with({"schutz": {"links": {"stufen": [5, 6, 7]}}})
        self.give(["social.view.befehle", "social.befehle.schalten"])
        entry = self.store.commands()[0]
        await self.call("PATCH", "/api/social/commands/" + COMMAND, {**entry, "enabled": False}, who=self.who)
        self.assertEqual(self.store.commands()[0], {**entry, "enabled": False})
        self.give(["edit.commands.schalten"])
        name, description = settings_schema.COMMAND_DEFAULTS["rank"]
        card = {"name": name, "description": description, "ephemeral": False, "allowed_channel_ids": [], "enabled": False}
        await self.post("/api/actions", self.discord("settings", {"patch": {"command_settings": {"rank": card}}}), who=self.who, expect=202)
        self.assertEqual(self.queued(), [("jarvis", {"patch": {"command_settings": {"rank": {"enabled": False}}}})])

    async def test_an_old_form_does_not_turn_back_what_the_owner_saved_meanwhile(self):
        old = copy.deepcopy(self.store.settings())
        self.store.change_settings({"schutz": {"links": {"aktiv": False}}, "aktiv": False})
        old["schutz"]["links"]["stufen"] = [9, 9, 9]
        await self.refused("PATCH", "/api/social/settings", {"schutz": old["schutz"]}, "social.view.schutz", "social.schutz.regeln")
        # The bot asks once more and sees only what was really allowed.
        self.give(["edit.embeds.texte"])
        await self.post("/api/actions", self.discord("settings", {"patch": {"embed_templates": {"welcome": {"title": "Neu"}}}}), who=self.who, expect=202)
        self.give(["edit.embeds.farbe"])
        action = self.bus.claim("jarvis")
        with self.assertRaises(AuthorizationError):
            self.bus.authorize_queued(action)
        self.give(["edit.embeds.texte"])
        self.assertEqual(self.bus.authorize_queued(action)["id"], self.tester)

    async def test_guessing_values_that_are_not_shown(self):
        """Right and wrong guesses get the same answer."""
        now = self.store.settings()
        for guess in (now["schutz"]["links"]["erlaubt"], ["falsch.example"]):
            await self.refused("PATCH", "/api/social/settings", {"kanalname": "Neu", "schutz": {"links": {"erlaubt": guess}}}, "social.einstellungen")
        for reply in ("Antwort", "Falsch"):
            await self.refused("PATCH", "/api/social/commands/" + COMMAND, {"enabled": False, "reply": reply}, "social.befehle.schalten")
        for value in (True, False):
            await self.refused("POST", "/api/actions", self.discord("settings", {"patch": {"text_xp": 1, "log_message_content": value}}), "edit.activity.text")

    async def test_nothing_changed_is_no_way_in_either(self):
        now = self.store.settings()
        await self.refused("PATCH", "/api/social/settings", {"schutz": now["schutz"]}, "social.view.schutz")
        await self.refused("PATCH", "/api/social/commands/" + COMMAND, {}, "social.view.befehle")
        await self.refused("PATCH", "/api/social/commands/" + COMMAND, {"id": MAIN, "uses": 99}, "social.view.befehle")
        await self.refused("PATCH", "/api/social/settings", {}, "social.einstellungen")
        self.give(["social.view.schutz", "social.schutz.regeln"])
        before = self.picture()
        await self.call("PATCH", "/api/social/settings", {"schutz": now["schutz"]}, who=self.who)
        self.assertEqual(self.picture(), before)

    async def test_a_short_pause_must_not_end_a_long_one(self):
        rights = ("social.view.chat", "social.pause.kurz")
        self.store.saw("twitch", "2", "Umbenannt")  # Max has a new name since.
        # "max_login" is a name only Twitch knows: it cannot be ruled out that it is Max.
        for name in ("Max", "@max", "MAX", "Umbenannt", "max_login"):
            error = await self.refused("POST", "/api/social/actions", {"kind": "pause", "confirm": True, "payload": {"platform": "twitch", "name": name, "seconds": 1}}, *rights)
            self.assertIn("längere Pause", error)
            self.assertIn(LABELS["social.pause.beenden"], error)
        self.give(rights)
        for payload in ({"platform": "twitch", "name": "Lena", "seconds": 60}, {"platform": "youtube", "name": "Unbekannt", "seconds": 60}):
            await self.order("pause", payload, who=self.who)
        self.give([*rights, "social.pause.lang"])
        await self.order("pause", {"platform": "twitch", "name": "Max", "seconds": 200000}, who=self.who)

    async def test_ending_a_pause_is_no_unban_and_the_other_way_round(self):
        """Twitch has one address for both."""
        gone = {"platform": "twitch", "name": "Lena"}
        error = await self.refused("POST", "/api/social/actions", {"kind": "unpause", "confirm": True, "payload": gone}, "social.view.chat", "social.pause.beenden")
        self.assertIn("gerade keine Pause", error)
        await self.refused("POST", "/api/social/actions", {"kind": "unban", "confirm": True, "payload": {"platform": "twitch", "name": "Max"}}, "social.view.chat", "social.entbannen")
        self.give(["social.view.chat", "social.pause.beenden"])
        await self.order("unpause", {"platform": "twitch", "name": "Max"}, who=self.who)

    async def test_a_pause_is_no_detour_around_a_ban(self):
        """First a short pause for the banned person, then ending it at once: for Twitch that would lift the ban."""
        self.store.log("twitch", "bann", "Lena wurde gebannt (Basti).", persona="ultron", user="Lena")
        rights = ("social.view.chat", "social.pause.kurz", "social.pause.lang", "social.pause.beenden")
        for seconds in (60, 5000):
            error = await self.refused("POST", "/api/social/actions", {"kind": "pause", "confirm": True, "payload": {"platform": "twitch", "name": "lena", "seconds": seconds}}, *rights)
            self.assertIn("ist gesperrt", error)
        self.store.add_pause("twitch", "1", "Lena", 60, "", "Tester")  # For a moment the order is in the list, until Twitch refuses it.
        await self.refused("POST", "/api/social/actions", {"kind": "unpause", "confirm": True, "payload": {"platform": "twitch", "name": "Lena"}}, *rights)
        self.store.log("twitch", "entbannt", "Der Bann von Lena wurde aufgehoben (Basti).", user="Lena")
        self.give(rights)
        await self.order("unpause", {"platform": "twitch", "name": "Lena"}, who=self.who)

    async def test_odd_lengths_of_a_pause(self):
        for seconds in (600.5, "600", True, None, [600], -5, 0, 1e9, 10 ** 30):
            await self.refused("POST", "/api/social/actions", {"kind": "pause", "confirm": True, "payload": {"platform": "twitch", "name": "Lena", "seconds": seconds}},
                               "social.view.chat", "social.pause.kurz", expect=400)
        for seconds in (601, 1209600):
            await self.refused("POST", "/api/social/actions", {"kind": "pause", "confirm": True, "payload": {"platform": "twitch", "name": "Lena", "seconds": seconds}}, "social.view.chat", "social.pause.kurz")

    async def test_connecting_is_no_way_to_remove_an_account(self):
        self.prepare("connected")
        await self.refused("POST", "/api/social/connect", {"slot": "twitch:kanal"}, "social.view.bots", "social.verbinden.twitch")
        await self.refused("POST", "/api/social/connect", {"slot": "youtube:jarvis"}, "social.view.bots", "social.verbinden.twitch")
        await self.refused("PUT", "/api/social/apps/twitch", {"client_id": "neue-client-id"}, "social.view.bots", "social.verbinden.twitch", "social.trennen")
        self.prepare("waiting_code")
        for right in ("social.verbinden.youtube", "social.zugang", "social.view.bots"):
            await self.refused("POST", "/api/social/disconnect", {"slot": "twitch:jarvis"}, right)
        self.give(["social.trennen"])
        await self.post("/api/social/disconnect", {"slot": "twitch:jarvis"}, who=self.who, expect=202)
        self.prepare("connected")
        self.store.set_connection("twitch:kanal", "fehler", message="abgelaufen")
        await self.refused("POST", "/api/social/disconnect", {"slot": "twitch:kanal"}, "social.verbinden.twitch")
        self.give(["social.view.bots", "social.verbinden.twitch"])
        await self.post("/api/social/connect", {"slot": "twitch:kanal"}, who=self.who, expect=202)  # Repairing it is connecting.

    async def test_switching_off_one_by_one_is_switching_off_everything(self):
        rights = ("social.view.bots", "social.bots.schalten")
        off = {"jarvis": False, "ultron": False}
        await self.refused("PATCH", "/api/social/settings", {"bots": {"twitch": off, "youtube": off}}, *rights)
        self.give(rights)
        await self.call("PATCH", "/api/social/settings", {"bots": {"twitch": off, "youtube": {"jarvis": False}}}, who=self.who)
        await self.refused("PATCH", "/api/social/settings", {"bots": {"youtube": {"ultron": False}}}, *rights)
        self.give(rights)
        await self.call("PATCH", "/api/social/settings", {"bots": {"twitch": {"jarvis": True}, "youtube": {"ultron": False}}}, who=self.who)

    async def test_a_new_main_link_pushes_the_old_one_away(self):
        await self.refused("POST", "/api/social/links", {"name": "neu", "url": "neu.example", "main": True}, "social.view.links", "social.links.neu")
        with self.store.db:
            self.store.db.execute("DELETE FROM social_links")
        self.give(["social.view.links", "social.links.neu"])
        await self.post("/api/social/links", {"name": "neu", "url": "neu.example", "main": True}, who=self.who, expect=201)

    async def test_the_own_account_cannot_be_raised(self):
        everything = sorted(PERMISSIONS)
        rights = ("users.permissions", "users.edit", "users.create", "view.overview")
        for identity in (self.tester, "owner"):
            for body in ({"permissions": everything}, {"permissions": []}, {"display_name": "x"}):
                await self.refused("PATCH", "/api/users/" + identity, body, *rights)
                self.assertEqual(self.bus.auth.get(self.tester)["permissions"], sorted(rights))
        for body in ({"permissions": everything}, {"is_owner": True}, {"theme": "dark", "permissions": ["view.settings"]}):
            await self.refused("PATCH", "/api/preferences", body, *rights, expect=400)
        await self.refused("POST", "/api/password", {"current_password": PASSWORD, "password": PASSWORD + "2", "permissions": everything}, *rights, expect=400)
        for wanted in (["view.settings"], ["users.create"], ["view.logs"], ["view.overview", "social.edit"]):
            await self.refused("POST", "/api/users", {"username": "neu", "password": PASSWORD, "permissions": wanted}, *rights)
            await self.refused("PATCH", "/api/users/" + self.target, {"permissions": wanted}, *rights)
        await self.refused("PATCH", "/api/users/" + self.target, {"permissions": ["view.overview"], "is_owner": True}, *rights, expect=400)
        await self.refused("POST", "/api/users", {"username": "neu", "password": PASSWORD, "is_owner": True}, *rights, expect=400)
        self.assertEqual(self.bus.auth.get(self.tester)["permissions"], sorted(rights))

    async def test_other_methods_addresses_and_formats(self):
        delete = "/api/social/commands/" + COMMAND
        for method, path, headers in (("POST", delete, {"X-HTTP-Method-Override": "DELETE"}), ("GET", delete, {"X-HTTP-Method-Override": "DELETE"}), ("PUT", delete, {}), ("DELETE", delete + "/", {}),
                                      ("DELETE", "/api/social/COMMANDS/" + COMMAND, {}), ("DELETE", "/api/social//commands/" + COMMAND, {}), ("DELETE", "/api/social/links/../commands/" + COMMAND, {}),
                                      ("DELETE", "/api/social/%63ommands/" + COMMAND, {}), ("DELETE", delete + "?user=owner", {}), ("DELETE", delete, {"X-User": "owner"})):
            self.give(["social.view.befehle", "social.links.loeschen", "social.befehle.aendern"])
            before = self.picture()
            async with self.client.request(method, path, data="{}", headers={**self.who, "Content-Type": "application/json", **headers}) as response:
                self.assertIn(response.status, {403, 404, 405}, (method, path))
            self.assertEqual(self.picture(), before)
        self.give(["social.sagen", "social.view.chat"])
        twice = b'{"kind":"say","kind":"ban","confirm":true,"payload":{"platform":"twitch","name":"Lena","text":"Hallo"}}'
        await self.call("POST", "/api/social/actions", raw=twice, who=self.who, expect=403)
        for kind in ("connect", "disconnect", "delete", "SAY", " ban", ["ban"], None):
            await self.post("/api/social/actions", {"kind": kind, "confirm": True, "payload": {"slot": "twitch:kanal"}}, who=self.who, expect=400)

    async def test_order_of_somebody_else_and_reused_keys(self):
        key = "request-key-of-the-owner"
        body = self.discord("moderation", {"command": "ban", "target": "123", "reason": "x", "confirm": True}, key=key)
        identity = (await self.post("/api/actions", body, expect=202))["id"]
        await self.refused("POST", "/api/actions", body, "moderate.timeout.kurz")
        await self.refused("POST", "/api/actions", body, "moderate.ban", expect=400)
        await self.get("/api/actions/" + identity, who=self.who, expect=403)
        await self.refused("POST", "/api/actions", {**self.discord("sync", {}), "actor_id": "owner", "user": "owner"}, "moderate.ban")

    async def test_the_other_bot(self):
        change = {"patch": {"channels": {"logs": "456"}}}
        await self.refused("POST", "/api/actions", self.discord("settings", change, "ultron"), "edit.channels.jarvis")
        for bot in (["jarvis"], "JARVIS", None, "jarvis "):
            self.give(["edit.channels.jarvis"])
            await self.post("/api/actions", self.discord("settings", change, bot), who=self.who, expect=400)
        self.assertEqual(self.queued(), [])
        order = await self.post("/api/actions", self.discord("settings", change), who=self.who, expect=202)
        self.assertEqual((await self.get("/api/actions/" + order["id"], who=self.who))["status"], "pending")

    async def test_rights_taken_away_while_the_request_is_on_its_way(self):
        owner = self.bus.auth.get("owner")
        for path, start, end in (("/api/social/actions", b'{"kind":"ban","confirm":true,', b'"payload":{"platform":"twitch","name":"Lena"}}'), ("/api/social/settings", b'{"aktiv":', b"false}"),
                                 ("/api/social/commands", b'{"name":"neu",', b'"reply":"x"}'), ("/api/social/connect", b'{"slot":', b'"twitch:jarvis"}'), ("/api/users", b'{"username":"neu",', b'"password":"%s"}' % PASSWORD.encode())):
            self.give(["social.bann", "social.anaus", "social.befehle.neu", "social.verbinden.twitch", "users.create"])
            who = self.sign_in(self.tester)
            before = self.picture()

            async def slowly():
                yield start
                await asyncio.sleep(.05)
                self.bus.auth.update_user(owner, self.tester, {"permissions": ["view.overview"]})
                yield end
            async with self.client.request("PATCH" if path.endswith("settings") else "POST", path, data=slowly(), headers={**who, "Content-Type": "application/json"}) as response:
                self.assertIn(response.status, {401, 403}, path)
            self.assertEqual(self.picture(), before)

    async def test_many_at_once_give_nothing_extra(self):
        self.give(["social.view.bots", "social.bots.schalten"])
        off = [{"bots": {platform: {bot: False}}} for platform in schema.PLATFORMS for bot in schema.PERSONAS]
        headers = {**self.who, "Content-Type": "application/json"}

        async def send(body):
            async with self.client.patch("/api/social/settings", data=json.dumps(body), headers=headers) as response:
                return response.status
        self.assertEqual(sorted(await asyncio.gather(*(send(body) for body in off))), [200, 200, 200, 403])
        self.assertEqual(sum(on for bots in self.store.settings()["bots"].values() for on in bots.values()), 1)

    def test_a_locked_or_missing_account_has_no_rights(self):
        for user in (None, {}, {"enabled": False, "is_owner": True}, {**person(*PERMISSIONS), "enabled": False}):
            for kind, payload in (("sync", {}), ("settings", {"patch": {"text_xp": 1}}), ("xp", {"operation": "add"})):
                with self.assertRaises(AuthorizationError):
                    authorize_action(user, kind, payload, "jarvis")


if __name__ == "__main__":
    unittest.main()
