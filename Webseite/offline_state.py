"""Make every page readable without a running bot.

Order: live data from the bot -> last known data -> a clearly marked example server.
Nothing here talks to Discord, and an example server can never receive an order.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from types import SimpleNamespace

from botapp.config import Config, merge
from botapp.settings_schema import CHANNEL_LABELS, COMMAND_DEFAULTS, PERSONA_FEATURES, SCHEMA, apply_settings, command_options

ROOT = Path(__file__).resolve().parent.parent
BOTS = {"jarvis": "Jarvis", "ultron": "Ultron"}
ONLINE_SECONDS = 15
EXAMPLE_ID = "100000000000000001"
INPUT_ERROR = "Da passt etwas an der Eingabe nicht. Bitte prüfe die Felder."


@lru_cache(maxsize=1)
def template_labels():
    try:
        from botapp.presentation import TEMPLATE_LABELS
        return dict(TEMPLATE_LABELS)
    except ImportError:  # The website also runs where the Discord library is missing.
        return {"default": "Allgemeine Antworten", "welcome": "Willkommen", "farewell": "Abschied", "birthday": "Geburtstagsgrüße"}


@lru_cache(maxsize=2)
def base_settings(bot):
    """Defaults from the public configuration of the bot; private local files are not read."""
    try:
        settings = json.loads((ROOT / BOTS[bot] / "config.json").read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        settings = {"features": sorted(PERSONA_FEATURES[bot]), "channels": {}, "links": {}, "messages": {}, "sources": []}
    settings["channels"] = {**{key: None for key in CHANNEL_LABELS}, **settings.get("channels", {})}
    return settings


def example_guild(bot):
    channels = [("willkommen", "text"), ("allgemein", "text"), ("videos-und-streams", "text"), ("geburtstage", "text"), ("bot-protokoll", "text")]
    roles = [("Moderation", True), ("Stammgast", False), ("Mitglied", False)]
    people = [("Lena", 1), ("Max", 2), ("Sora", 2), ("Finn", 0)]
    ident = lambda number: str(int(EXAMPLE_ID) + number)
    role_ids = [ident(20 + i) for i in range(len(roles))]
    settings = json.loads(json.dumps(base_settings(bot)))
    settings["channels"].update(welcome=ident(10), farewell=ident(10), videos=ident(12), twitch=ident(12), birthdays=ident(13), logs=ident(14), moderation=ident(14))
    return {
        "id": EXAMPLE_ID, "name": "Beispiel-Server", "icon": None, "example": True, "owner_present": True,
        "channels": [{"id": ident(10 + i), "name": name, "type": kind, "parent": "", "sendable": True} for i, (name, kind) in enumerate(channels)],
        "roles": [{"id": role_ids[i], "name": name, "administrator": admin, "permissions": "0", "position": 9 - i} for i, (name, admin) in enumerate(roles)],
        "members": [{"id": ident(40 + i), "name": name, "username": name.casefold(), "role_ids": [role_ids[role]], "admin": role == 0, "bot": False,
                     "owner": False, "protected": role == 0, "timed_out_until": None} for i, (name, role) in enumerate(people)],
        "member_sync": {"status": "example", "cached": len(people), "expected": len(people)}, "moderation_history": [],
        "xp_admin": {}, "settings": settings,
        "stats": {"active_members": 4, "messages": 1280, "xp": 19200, "voice_seconds": 86400, "birthdays": 2, "events": 0, "members": len(people)},
        "events": [], "moderation": [], "scans": [], "index_count": 0,
        "leaders": [{"user": ident(40 + i), "name": name, "xp": xp, "messages": count, "voice_seconds": 0} for i, (name, xp, count) in enumerate((("Max", 1620, 420), ("Sora", 870, 310), ("Finn", 350, 95)))],
    }


def with_waiting(guild, changes):
    """Show saved changes while they wait. Forms send whole lists, so the next save would otherwise undo them."""
    settings = guild.get("settings", {})
    for place, patch in changes:
        if place == str(guild["id"]):
            settings = merge(settings, patch)
    return {**guild, "settings": settings}


def resolved_sources(settings):
    """The bot turns profile links into account names later. Only a YouTube @name needs the network."""
    from botapp.notifications import normalize_source_account
    settings = json.loads(json.dumps(settings))
    for source in settings["sources"] if isinstance(settings.get("sources"), list) else []:
        if isinstance(source, dict) and isinstance(source.get("platform"), str) and isinstance(source.get("account"), str):
            account = normalize_source_account(source["platform"], source["account"])
            source["account"] = "UC" + "0" * 22 if account.startswith("@") else account
    return settings


def effective_settings(bot, guild):
    """What is in force right now, with every command spelled out: only differences are saved, but forms send the whole card."""
    settings = {**base_settings(bot), **guild.get("settings", {})}
    if isinstance(settings.get("command_settings", {}), dict):
        settings["command_settings"] = {key: command_options({"command_settings": settings.get("command_settings", {})}, key) for key in COMMAND_DEFAULTS}
    return settings


def check_settings(bot, guild, patch):
    """Report a mistake now. A wrong value must never wait in the queue: every page shows waiting changes."""
    current = {**base_settings(bot), **guild.get("settings", {})}
    service = SimpleNamespace(
        store=SimpleNamespace(settings=lambda _: {}, save_settings=lambda *_: None),
        config=SimpleNamespace(base=current, validate=Config.validate, guild=lambda _, stored: resolved_sources(merge(current, stored))))
    try:
        apply_settings(service, 0, {})
    except (ImportError, AttributeError, KeyError, TypeError, ValueError):
        return  # The known data itself does not fit this version. Then only the bot can decide.
    try:
        apply_settings(service, 0, patch)
    except (AttributeError, KeyError, TypeError):  # For example a list where names belong.
        raise ValueError(INPUT_ERROR) from None


def complete(snapshots, now, waiting=None):
    """Both bots, each with labels and something to look at. waiting: {bot: [(guild, patch), ...]}"""
    known = {entry["bot"]: entry for entry in snapshots}
    shared = [guild for entry in snapshots for guild in entry.get("guilds", [])]
    result = []
    for bot, name in BOTS.items():
        entry = {"name": name, "updated": 0, "guilds": [], **known.get(bot, {}), "bot": bot}
        entry["online"] = bool(entry.get("online")) and now - entry["updated"] <= ONLINE_SECONDS
        entry["schema"] = entry.get("schema") or SCHEMA
        entry["command_defaults"] = entry.get("command_defaults") or {key: list(value) for key, value in COMMAND_DEFAULTS.items()}
        entry["channel_labels"] = entry.get("channel_labels") or CHANNEL_LABELS
        entry["template_labels"] = entry.get("template_labels") or template_labels()
        # Only invent an example when no real server is known at all, never beside real ones.
        if not entry["guilds"] and not entry["online"] and not shared:
            entry["guilds"] = [example_guild(bot)]
        changes = (waiting or {}).get(bot, [])
        entry["waiting"] = len(changes)
        if changes:
            entry["guilds"] = [with_waiting(guild, changes) for guild in entry["guilds"]]
        result.append(entry)
    return result
