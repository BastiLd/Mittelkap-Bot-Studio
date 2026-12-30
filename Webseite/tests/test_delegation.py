"""Account delegation boundaries using isolated databases and HTTP sessions."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from common import PASSWORD
from botapp.control_bus import ControlBus
from botapp.dashboard_auth import (
    AuthorizationError, MODERATION_PERMISSIONS, USER_PERMISSIONS,
    authorize_action, filter_snapshots, management_capabilities,
    password_matches, password_record, validate_preferences,
)
import test_multiuser


class DelegationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.bus = ControlBus(Path(self.temp.name) / "control.sqlite")
        self.auth = self.bus.auth
        self.record = password_record(PASSWORD)
        self.auth.setup_owner(self.record)
        self.owner = self.auth.get("owner")
        self.next_id = 0

    def tearDown(self):
        self.bus.close()
        self.temp.cleanup()

    def user(self, permissions):
        self.next_id += 1
        return self.auth.create_user(self.owner, username=f"person{self.next_id}",
            display_name="Testperson", record=self.record, permissions=permissions)

    def test_creation_is_separate_from_granting_and_disabling(self):
        creator = self.user(["users.create", "view.overview"])
        created = self.auth.create_user(creator, username="newperson", display_name="Neu",
            record=self.record, permissions=[])
        self.assertFalse(created["is_owner"])
        self.assertEqual(created["permissions"], [])
        for perms, enabled in ((["view.overview"], True), (["users.create"], True), ([], False)):
            with self.subTest(permissions=perms, enabled=enabled), self.assertRaises(AuthorizationError):
                self.auth.create_user(creator, username="notallowed", display_name="Neu",
                    record=self.record, permissions=perms, enabled=enabled)

    def test_each_management_field_needs_its_own_permission(self):
        target = self.user([])
        for field, value, right in (("display_name", "Neuer Name", "users.edit"),
                ("password", "New-test-password-2026", "users.password"),
                ("permissions", ["view.overview"], "users.permissions"),
                ("enabled", False, "users.disable")):
            with self.subTest(field=field):
                manager = self.user([right, "view.overview"])
                result = self.auth.update_user(manager, target["id"], {field: value}, self.record if field == "password" else None)
                self.assertEqual(result[field], self.record if field == "password" else value)
                other_field = "display_name" if field != "display_name" else "enabled"
                with self.assertRaises(AuthorizationError):
                    self.auth.update_user(manager, target["id"], {other_field: "Unauthorisiert" if other_field == "display_name" else True})

    def test_delegates_cannot_manage_self_owner_peers_or_stronger_accounts(self):
        manager = self.user(sorted(USER_PERMISSIONS | {"view.overview"}))
        peer = self.user(["users.edit"])
        stronger = self.user(["view.logs.moderation"])
        for target in (manager, self.owner, peer, stronger):
            for patch in ({"display_name": "Geändert"}, {"permissions": []}, {"password": PASSWORD}, {"enabled": False}):
                with self.subTest(target=target["username"], field=next(iter(patch))), self.assertRaises(AuthorizationError):
                    self.auth.update_user(manager, target["id"], patch, self.record)
        self.assertTrue(self.auth.get("owner")["enabled"])
        self.assertEqual(self.auth.get(stronger["id"])["permissions"], ["view.logs.moderation"])

    def test_delegates_only_grant_their_own_non_management_rights(self):
        manager = self.user(["users.permissions", "view.overview", "edit.embeds.texte"])
        target = self.user([])
        allowed = self.auth.update_user(manager, target["id"], {"permissions": ["edit.embeds.texte"]})
        self.assertEqual(allowed["permissions"], ["edit.embeds.texte"])
        for requested in (["view.logs"], ["users.permissions"], ["users.create"]):
            with self.subTest(requested=requested), self.assertRaises(AuthorizationError):
                self.auth.update_user(manager, target["id"], {"permissions": requested})
        capabilities = management_capabilities(manager)
        self.assertEqual(capabilities["grantable_permissions"], ["edit.embeds.texte", "view.overview"])
        self.assertTrue(capabilities["can_permissions"])
        self.assertFalse(capabilities["can_create"])
        # Only Basti may explicitly make another person a manager.
        granted = self.auth.update_user(self.owner, target["id"], {"permissions": ["users.edit"]})
        self.assertEqual(granted["permissions"], ["users.edit"])

    def test_capabilities_list_protected_targets_and_recheck_revoked_actor(self):
        manager = self.user(["users.edit", "view.overview"])
        ordinary = self.user(["view.overview"])
        entries = {u["id"]: u for u in self.auth.users(manager)}
        self.assertTrue(entries[ordinary["id"]]["manageable"])
        self.assertFalse(entries["owner"]["manageable"])
        self.assertFalse(entries[manager["id"]]["manageable"])
        self.assertNotIn("password", entries[ordinary["id"]])
        self.auth.update_user(self.owner, manager["id"], {"permissions": []})
        with self.assertRaises(AuthorizationError):
            self.auth.users(manager)
        with self.assertRaises(AuthorizationError):
            self.auth.update_user(manager, ordinary["id"], {"display_name": "Alter Rechtecache"})

    def test_new_moderation_rights_are_separate_and_invitation_requires_extra_permission(self):
        for permission in MODERATION_PERMISSIONS:
            user = {"enabled": True, "permissions": [permission]}
            command, _, length = permission.split(".", 1)[1].partition(".")
            order = {"duration": {"kurz": "10m", "lang": "2h"}[length]} if length else {}
            authorize_action(user, "moderation", {"command": command, **order})
            authorize_action(user, "moderation", {"action": command, **order})
            denied = "ban" if command != "ban" else "unban"
            with self.assertRaises(AuthorizationError):
                authorize_action(user, "moderation", {"command": denied})
        unbanner = {"enabled": True, "permissions": ["moderate.unban"]}
        with self.assertRaises(AuthorizationError):
            authorize_action(unbanner, "moderation", {"command": "unban", "notify": True})
        unbanner["permissions"].append("moderate.reinvite")
        authorize_action(unbanner, "moderation", {"command": "unban", "notify": True})

    def test_administrative_discord_roles_remain_owner_only(self):
        editor = {"enabled": True, "permissions": ["edit.roles", "edit.general", "users.permissions"]}
        authorize_action(editor, "settings", {"patch": {"level_roles": {}}})
        for key in ("admin_role_ids", "moderator_role_ids", "protected_role_ids"):
            with self.subTest(key=key), self.assertRaises(AuthorizationError):
                authorize_action(editor, "settings", {"patch": {key: ["123"]}})

    def test_member_metadata_and_moderation_history_follow_permissions(self):
        snapshot = [{"bot": "ultron", "guilds": [{"id": 1, "name": "Server",
            "settings": {"command_settings": {}, "admin_role_ids": [99]},
            "members": [{"id": 2, "name": "Name", "role_ids": [3], "admin": True,
                         "bot": False, "xp": 200, "private_future_field": "secret"}],
            "roles": [{"id": 3, "name": "Rolle"}], "channels": [{"id": 4, "name": "Kanal"}],
            "moderation_history": [{"action": "ban", "reason": "Grund"}],
            "stats": {"xp": 200}, "events": [{"text": "Geheim"}]}]}]
        def guild(*permissions):
            return filter_snapshots(snapshot, {"enabled": True, "permissions": list(permissions)})[0]["guilds"][0]
        viewer = guild("view.members")
        self.assertEqual(viewer["members"][0]["role_ids"], [3])
        self.assertTrue(viewer["members"][0]["admin"])
        self.assertNotIn("xp", viewer["members"][0])
        self.assertNotIn("secret", json.dumps(viewer))
        self.assertNotIn("moderation_history", viewer)
        for permission in MODERATION_PERMISSIONS:
            moderator = guild(permission)
            self.assertIn("moderation_history", moderator)
            self.assertIn("roles", moderator)
            self.assertNotIn("events", moderator)
        self.assertIn("channels", guild("moderate.reinvite"))
        self.assertIn("channels", guild("edit.commands.schalten"))
        self.assertIn("roles", guild("view.settings"))
        self.assertNotIn("moderation_history", guild("view.overview"))

    def test_all_five_themes_are_personal_validated_preferences(self):
        for theme in ("dark", "midnight", "graphite", "retro", "paper"):
            self.assertEqual(validate_preferences({"theme": theme})["theme"], theme)
        with self.assertRaises(ValueError):
            validate_preferences({"theme": "arbitrary"})

    def test_seen_tours_keep_their_order_and_never_share_the_default_list(self):
        first = validate_preferences({"tours": ["social", "discord", "social"]})
        self.assertEqual(first["tours"], ["social", "discord"])
        self.assertEqual(validate_preferences({"theme": "dark"}, first)["tours"], ["social", "discord"])
        validate_preferences({})["tours"].append("fremd")
        self.assertEqual(validate_preferences({})["tours"], [])
        for bad in ("social", None, [None], ["SOCIAL"], ["a b"], ["x"] * 51):
            with self.assertRaises(ValueError):
                validate_preferences({"tours": bad})


class DelegationHTTPTests(unittest.IsolatedAsyncioTestCase):
    asyncSetUp = test_multiuser.MultiuserHTTPTests.asyncSetUp
    asyncTearDown = test_multiuser.MultiuserHTTPTests.asyncTearDown
    request = test_multiuser.MultiuserHTTPTests.request
    identity = test_multiuser.MultiuserHTTPTests.identity
    create_user = test_multiuser.MultiuserHTTPTests.create_user

    async def test_manager_api_exposes_capabilities_and_enforces_create_and_grant_separately(self):
        _, manager = await self.create_user(["users.create", "view.overview"])
        listing = await self.request("GET", "/api/users", auth=manager)
        self.assertEqual(listing.status, 200)
        body = await listing.json()
        self.assertTrue(body["management"]["can_create"])
        self.assertFalse(body["management"]["can_permissions"])
        self.assertEqual(body["management"]["grantable_permissions"], ["view.overview"])
        data = {"username": "created", "display_name": "Neu", "password": PASSWORD}
        created = await self.request("POST", "/api/users", data, manager)
        self.assertEqual(created.status, 201)
        self.assertEqual((await created.json())["user"]["permissions"], [])
        denied = await self.request("POST", "/api/users", {**data, "username": "notallowed", "permissions": ["view.overview"]}, manager)
        self.assertEqual(denied.status, 403)

    async def test_delegated_password_reset_revokes_sessions_and_cannot_edit_names(self):
        _, manager = await self.create_user(["users.password", "view.overview"], "manager")
        target, old_session = await self.create_user(["view.overview"], "ordinary")
        denied = await self.request("PATCH", "/api/users/"+target["id"], {"display_name": "Nicht erlaubt"}, manager)
        self.assertEqual(denied.status, 403)
        changed = await self.request("PATCH", "/api/users/"+target["id"], {"password": "Delegated-reset-password-2026"}, manager)
        self.assertEqual(changed.status, 200)
        self.assertEqual((await self.request("GET", "/api/state", auth=old_session)).status, 401)
        self.assertTrue(password_matches("Delegated-reset-password-2026", self.app["bus"].auth.get(target["id"])["password"]))
        denied_owner = await self.request("PATCH", "/api/users/owner", {"password": PASSWORD}, manager)
        self.assertEqual(denied_owner.status, 403)


if __name__ == "__main__":
    unittest.main()
