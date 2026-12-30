"""HTTP interface of the social media area. Every page works without a running bot.

The website only writes to the shared database; the chat worker does the talking to
Twitch and YouTube. App keys go into the private file (vault.py) and never come back.
"""
from __future__ import annotations

import asyncio
import functools
import inspect
import json
import math
import re
import sqlite3
import sys
import time
import traceback
from pathlib import Path

from aiohttp import web

from botapp.dashboard_auth import AuthorizationError, allow, begin, has, require
from social import schema
from social.store import JOB_EXPIRES, SocialStore
from social.vault import Vault

ROOT = str(Path(__file__).resolve().parents[1])
SMALL_BODY, SETTINGS_BODY = 16 * 1024, 200 * 1024
PROBE_SESSIONS, PROBE_SECONDS = 100, 3600
ENTRY_NAMES = 500
OFFLINE = "Der Chat-Bot läuft gerade nicht. Sobald er wieder an ist, klappt das hier."
# Order -> rights of which at least one is needed to begin with; order_rights() names the exact ones. Only these orders ever reach the chat worker.
ACTIONS = {
    "say": ("social.sagen",),
    "pause": ("social.pause.kurz", "social.pause.lang"), "unpause": ("social.pause.beenden",), "ban": ("social.bann",), "unban": ("social.entbannen",),
    "gewinnspiel_start": ("social.gewinnspiel.starten",), "gewinnspiel_ende": ("social.gewinnspiel.ziehen",),
    "gewinnspiel_neu": ("social.gewinnspiel.neu",), "gewinnspiel_abbruch": ("social.gewinnspiel.abbrechen",),
    "connect": ("social.verbinden.twitch", "social.verbinden.youtube"), "disconnect": ("social.trennen",),
}
SHORT_PAUSE = 600  # Seconds. Everything longer is a long pause.
# Kind -> how it is saved, how it is checked, and the middle of its rights ("social.befehle.neu").
ITEMS = {"commands": ("save_command", schema.validate_command, "befehle"), "timers": ("save_timer", schema.validate_timer, "timer"),
         "links": ("save_link", schema.validate_link, "links")}
# Every setting has exactly one right. Inside "schutz" it depends on the field; the numbers and steps are the rule itself.
SETTING_RIGHTS = {
    "aktiv": "social.anaus", "bots": "social.bots.schalten", "aufgaben": "social.bots.aufgaben", "plaudern_aktiv": "social.bots.aufgaben",
    "zuruf_aktiv": "social.zuruf", "zuruf_stufe": "social.zuruf", "ansagen": "social.texte", "ansagen_aktiv": "social.texte",
    "kanalname": "social.einstellungen", "befehlszeichen": "social.einstellungen", "namen_zeigen": "social.einstellungen", "nur_wenn_live": "social.einstellungen",
    "stammgast_ab_nachrichten": "social.stammgaeste", "nie_bestrafen": "social.schutz.ausnahmen",
}
GUARD_RIGHTS = {"aktiv": "social.schutz.schalten", "liste": "social.schutz.woerter", "erlaubt": "social.schutz.ausnahmen", "frei_ab": "social.schutz.ausnahmen"}
# Who sees which setting: these four belong to every page, everything not named here is about Jarvis and Ultron.
OPEN_SETTINGS = {"aktiv", "kanalname", "befehlszeichen", "nur_wenn_live"}
SETTING_VIEWS = {"schutz": ("social.view.schutz",), "nie_bestrafen": ("social.view.schutz",), "stammgast_ab_nachrichten": ("social.view.schutz", "social.view.chat")}
DAMAGED = "Eine gespeicherte Datei ist beschädigt. Sag bitte dem Bescheid, der den Server betreut."
# Copied along from other pages. They break command names, links and keys, and nobody sees why.
INVISIBLE = re.compile("[\u00ad\u061c\u200b\u200e\u200f\u202a-\u202e\u2060\u2066-\u2069\ufeff]")
DETAIL_KEYS = ("user_code", "verification_url", "verification_url_complete", "expires")


class ApiError(Exception):
    """An answer other than 400/403, with a text for the person."""

    def __init__(self, status, text, headers=None):
        super().__init__(text)
        self.status, self.text, self.headers = status, text, headers


def note(exc):
    """Type and place only: the message itself could contain something private."""
    places = traceback.extract_tb(exc.__traceback__)
    place = ([p for p in places if p.filename.startswith(ROOT)] or places)[-1]
    print(f"Webseite: {type(exc).__name__} in {Path(place.filename).name}, Zeile {place.lineno}.", flush=True)


def route(handler):
    """Every error leaves as {"error": "deutscher Satz"}; the guard adds 400 and 403."""
    @functools.wraps(handler)
    async def wrapped(request):
        try:
            return await handler(request)
        except ApiError as exc:
            return web.json_response({"error": exc.text}, status=exc.status, headers=exc.headers)
        except (schema.InputError, AuthorizationError, web.HTTPException):
            raise  # Already written for people.
        except json.JSONDecodeError as exc:  # Requests are read by read_json(), so this is something stored.
            note(exc)
            return web.json_response({"error": DAMAGED}, status=503)
        except (sqlite3.OperationalError, OSError) as exc:
            note(exc)
            return web.json_response({"error": "Der Speicher ist gerade beschäftigt. Bitte versuch es gleich noch einmal."}, status=503)
        except (ValueError, TypeError, KeyError, OverflowError) as exc:
            note(exc)
            return web.json_response({"error": "Da passt etwas an der Eingabe nicht. Bitte prüfe die Felder."}, status=400)
        except Exception as exc:
            note(exc)
            return web.json_response({"error": "Da ist etwas schiefgelaufen. Bitte versuch es noch einmal."}, status=500)
    return wrapped


def web_server():
    """server.py is __main__ in production and an imported module in tests."""
    return sys.modules.get("server") or sys.modules["__main__"]


def signed_in(request):
    return web_server().current_user(request)


def _finite(text):
    value = float(text)
    if not math.isfinite(value):
        raise ValueError("number")
    return value


def _no_constant(_):
    raise ValueError("constant")


async def read_json(request, limit=SMALL_BODY):
    """A JSON object of limited size, without NaN, Infinity, broken or invisible characters."""
    unreadable = schema.InputError("Die Anfrage konnte nicht gelesen werden. Bitte lade die Seite neu.")
    too_large = ApiError(413, "Das ist zu viel Text auf einmal. Bitte kürzen.")
    try:
        raw = await request.read()
    except web.HTTPRequestEntityTooLarge:
        raise too_large from None
    if len(raw) > limit:
        raise too_large
    try:
        data = json.loads(raw.decode("utf-8"), parse_float=_finite, parse_constant=_no_constant)
        text = json.dumps(data, ensure_ascii=False)
        text.encode("utf-8")
        if INVISIBLE.search(text):
            data = json.loads(INVISIBLE.sub("", text))
    except (ValueError, RecursionError):
        raise unreadable from None
    if not isinstance(data, dict):
        raise unreadable
    signed_in(request)  # The account may have been locked while the request was still arriving.
    return data


def one_line(value, label, limit, *, empty=False):
    return " ".join(schema.text_field(value, label, limit, empty=empty).split())


def checked_id(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{16}", value):
        raise schema.InputError("Das wurde nicht gefunden. Bitte lade die Seite neu.")
    return value


# --- reading ------------------------------------------------------------------
def worker_view(store):
    worker = store.worker()
    return {"online": worker["online"], "updated": worker["updated"], "live": worker.get("live") or {}}


def connections_view(store, user):
    """Every page shows whether something is connected. `details` holds the code for connecting an account, so only people who may connect it see it."""
    names, result = has(user, "social.view.bots") or has(user, "social.connect"), []
    for row in store.connections():
        item = {key: row[key] for key in ("slot", "platform", "role", "label", "status", "account_name", "message", "updated")}
        if not names:
            item.update(account_name="", message="")
        if has(user, "social.verbinden." + row["platform"]):
            item["details"] = {key: row["details"][key] for key in DETAIL_KEYS if key in row["details"]}
        result.append(item)
    return result


def pauses_view(store):
    """The newest ones plus every pause that is still running, also after two weeks."""
    rows = {row["id"]: row for row in [*store.pauses(), *store.running_pauses()]}
    return [{key: value for key, value in rows[identity].items() if key != "remote_id"} for identity in sorted(rows, reverse=True)]


def giveaway_view(store):
    running = store.giveaway()
    names = [entry["name"] for entry in store.entries(running["id"])[-ENTRY_NAMES:]] if running else []
    return {"giveaway": running, "entries": names}


async def private_file(work, *args):
    """Damage in the private file is never the fault of the person who pressed the button."""
    try:
        return await asyncio.to_thread(work, *args)
    except (ValueError, TypeError, AttributeError) as exc:
        note(exc)
        raise ApiError(503, DAMAGED) from None


async def apps_view(vault, platforms):
    def read():
        return {platform: vault.public_app(platform) for platform in platforms}
    try:
        return await private_file(read)
    except (ApiError, OSError):  # A damaged file must not hide the whole page.
        return {platform: {"client_id": "", "has_secret": False} for platform in platforms}


def sees_setting(user, key):
    return key in OPEN_SETTINGS or any(has(user, right) for right in SETTING_VIEWS.get(key, ("social.view.bots",)))


def settings_view(settings, user):
    return {key: value for key, value in settings.items() if sees_setting(user, key)}


def regulars_view(store, user):
    return {"regulars": store.regulars()} if has(user, "social.view.schutz") or has(user, "social.view.chat") else {}


async def state_view(app, user):
    """Everything this person may see, and nothing else: a part without its right is missing."""
    store = app["social"]
    result = {"worker": worker_view(store), "connections": connections_view(store, user), "settings": settings_view(store.settings(), user),
              "catalog": schema.catalog(), "time": store.clock(), **regulars_view(store, user)}
    for key, area, read in (("commands", "befehle", store.commands), ("timers", "timer", store.timers), ("links", "links", store.links),
                            ("giveaways", "gewinnspiel", store.giveaways), ("log", "verlauf", store.logs), ("chat", "chat", store.chat)):
        if has(user, "social.view." + area):
            result[key] = read()
    if has(user, "social.view.gewinnspiel"):
        result.update(giveaway_view(store))
    if has(user, "social.view.chat"):
        result["pauses"] = pauses_view(store)
    if has(user, "social.connect"):
        apps = [platform for platform in schema.PLATFORMS if has(user, "social.zugang") or has(user, "social.verbinden." + platform)]
        result["apps"] = await apps_view(app["vault"], apps)
    return result


@route
async def state(request):
    user = signed_in(request)
    require(user, "social.view")
    forget_probes(request.app)
    return web.json_response(await state_view(request.app, user))


@route
async def live(request):
    user = signed_in(request)
    require(user, "social.view")
    after = request.query.get("after", "0")
    if not re.fullmatch(r"[0-9]{1,15}", after):
        raise schema.InputError("Der Chat konnte nicht geladen werden. Bitte lade die Seite neu.")
    store = request.app["social"]
    forget_probes(request.app)
    result = {"worker": worker_view(store), "connections": connections_view(store, user), "time": store.clock()}
    if has(user, "social.view.chat"):
        result.update(chat=store.chat(int(after), 200 if int(after) else 80), pauses=pauses_view(store))
    if has(user, "social.view.gewinnspiel"):
        result.update(giveaway_view(store))
    return web.json_response(result)


# --- settings, commands, timers, links ------------------------------------------
def audit(request, user, operation, target=None, details=None):
    request.app["bus"].auth.audit(user, operation, target, details)


def setting_right(path):
    """A setting that somebody forgot to add above needs the strictest right."""
    if path[:1] == ("schutz",):
        return GUARD_RIGHTS.get(path[-1], "social.schutz.regeln")
    return SETTING_RIGHTS.get(path[0] if path else "", "social.anaus")


def setting_paths(value, path=()):
    """The way to every single value: [("schutz", "links", "aktiv"), ...]."""
    if isinstance(value, dict) and value:
        return [found for key, item in value.items() for found in setting_paths(item, (*path, key))]
    return [path]


def at(settings, path):
    for key in path:
        settings = settings.get(key) if isinstance(settings, dict) else None
    return settings


def nobody_left(settings):
    return not any(on for platform in settings.get("bots", {}).values() for on in platform.values())


@route
async def settings_change(request):
    """Forms send more than the one changed value. Only real changes count, each with its own right, and only they are saved."""
    patch = await read_json(request, SETTINGS_BODY)
    user, store = signed_in(request), request.app["social"]
    mentioned = sorted({setting_right(path) for path in setting_paths(patch)})
    begin(user, *mentioned)
    old = store.settings()
    new = schema.merge_settings(old, patch)
    changed = [path for path in setting_paths(new) if at(new, path) != at(old, path)]
    # A value the person cannot see counts as changed, otherwise the answer would tell whether a guess was right.
    rights = {setting_right(path) for path in [*changed, *(path for path in setting_paths(patch) if not sees_setting(user, path[0]))]}
    if nobody_left(new) and not nobody_left(old):
        rights.add("social.anaus")  # Switching off one by one is the same as switching off everything.
    if rights:
        allow(user, *sorted(rights))
    wanted = {}
    for path in changed:
        place = wanted
        for key in path[:-1]:
            place = place.setdefault(key, {})
        place[path[-1]] = at(new, path)
    if wanted:
        old = store.change_settings(wanted)
        audit(request, user, "social_settings", None, {"fields": sorted({path[0] for path in changed})})
    return web.json_response({"settings": settings_view(old, user)})


def existing(store, kind, identity):
    checked_id(identity)
    item = next((entry for entry in getattr(store, kind)() if entry["id"] == identity), None)
    if not item:
        raise ApiError(404, "Diesen Eintrag gibt es nicht mehr. Bitte lade die Seite neu.")
    return item


def item_view(user, area, item):
    return item if has(user, "social.view." + area) else {"id": item["id"]}


@route
async def item_create(request):
    user, kind = signed_in(request), request.match_info["kind"]
    save, _, area = ITEMS[kind]
    allow(user, f"social.{area}.neu")
    store, data = request.app["social"], await read_json(request)
    if data.get("main") is True and kind == "links" and store.links():
        allow(user, "social.links.aendern")  # The old main link loses its place.
    item = getattr(store, save)(data)
    audit(request, user, f"social_{kind}_create", item["id"], {"name": item["name"]})
    return web.json_response({"item": item_view(user, area, item)}, status=201)


@route
async def item_update(request):
    """Fields that are not sent stay as they are. Switching on and off is a right of its own, everything else is changing."""
    user, kind = signed_in(request), request.match_info["kind"]
    save, check, area = ITEMS[kind]
    change = f"social.{area}.aendern"
    switch = change if kind == "links" else f"social.{area}.schalten"
    store, patch = request.app["social"], await read_json(request)
    begin(user, *([switch, change] if set(patch) == {"enabled"} else [change, switch]))
    old = existing(store, kind, request.match_info["identity"])
    new = check({**old, **patch})
    fields = {key for key in new if new[key] != old.get(key)}
    # Somebody who does not see the entry must not find out by trying whether a guess was right.
    asked = fields if has(user, "social.view." + area) else fields | set(patch) & set(new)
    if asked:
        allow(user, *sorted({switch if key == "enabled" else change for key in asked}))
    if fields:
        old = getattr(store, save)({**old, **{key: new[key] for key in fields}}, old["id"])
        audit(request, user, f"social_{kind}_update", old["id"], {"name": old["name"], "fields": sorted(fields)})
    return web.json_response({"item": item_view(user, area, old)})


@route
async def item_delete(request):
    user, kind = signed_in(request), request.match_info["kind"]
    allow(user, f"social.{ITEMS[kind][2]}.loeschen")
    store = request.app["social"]
    old = existing(store, kind, request.match_info["identity"])
    store.delete(kind, old["id"])
    audit(request, user, f"social_{kind}_delete", old["id"], {"name": old["name"]})
    return web.json_response({"ok": True})


@route
async def regulars_change(request):
    user = signed_in(request)
    allow(user, "social.stammgaeste")
    data, store = await read_json(request), request.app["social"]
    platform = schema.choice(data.get("platform"), "Plattform", schema.PLATFORMS)
    person = one_line(data.get("user_id"), "Person", 100)
    on = schema.flag(data.get("on"), "Stammgast")
    store.set_regular(platform, person, on)
    audit(request, user, "social_regular", f"{platform}:{person}", {"on": on})
    return web.json_response({"ok": True, **regulars_view(store, user)})


# --- orders for the chat worker ---------------------------------------------------
def action_payload(store, kind, data):
    """Only known fields reach the worker, already checked."""
    if kind == "say":
        return {"persona": schema.choice(data.get("persona", "jarvis"), "Wer schreibt", schema.PERSONAS),
                "text": one_line(data.get("text"), "Nachricht", 450), "platforms": schema.platforms(data.get("platforms"))}
    if kind == "gewinnspiel_start":
        result = schema.validate_giveaway(data)
        if store.giveaway():
            raise ApiError(409, "Es läuft schon ein Gewinnspiel. Bitte beende es zuerst.")
        return result
    if kind.startswith("gewinnspiel_"):
        giveaway = store.giveaway(checked_id(data.get("id")))
        if not giveaway:
            raise ApiError(404, "Dieses Gewinnspiel gibt es nicht mehr. Bitte lade die Seite neu.")
        if kind == "gewinnspiel_neu" and giveaway["status"] != "beendet":
            raise ApiError(409, "Neu auslosen geht erst, wenn das Gewinnspiel beendet ist.")
        if kind != "gewinnspiel_neu" and giveaway["status"] != "laeuft":
            raise ApiError(409, "Dieses Gewinnspiel läuft nicht mehr.")
        return {"id": giveaway["id"]}
    name = one_line(data.get("name"), "Name", 100).lstrip("@ ")
    if not name:
        raise schema.InputError("Name: Dieses Feld darf nicht leer sein.")
    result = {"platform": schema.choice(data.get("platform"), "Plattform", schema.PLATFORMS), "name": name}
    if kind == "pause":
        seconds = data.get("seconds")
        if type(seconds) is not int or not 1 <= seconds <= schema.MAX_TIMEOUT:
            raise schema.InputError("Dauer: Bitte zwischen 1 Sekunde und 14 Tagen wählen.")
        result["seconds"] = seconds
    if kind in {"pause", "ban"}:
        result["reason"] = one_line(data.get("reason") or "", "Grund", 200, empty=True)
    return result


def longer_pause(store, platform, name, seconds):
    """A new pause takes the place of the running one, so a short one would end a long one early. Twitch also knows people by a second
    name; as long as it is not certain who is meant, every longer pause there counts."""
    later = [pause for pause in store.running_pauses() if pause["platform"] == platform and pause["ends"] > store.clock() + seconds + 5]
    person = store.viewer(platform, name)
    return any(not person or person["user_id"] == pause["user_id"] or pause["name"].casefold() == name.casefold() for pause in later)


def banned(store, platform, name):
    """Was the last thing that happened to this person a ban? Then every change of a pause would touch the ban."""
    rows = store.db.execute("SELECT kind,user FROM social_log WHERE platform=? AND kind IN ('bann','entbannt') ORDER BY id DESC LIMIT 1000", (platform,))
    return next((row["kind"] == "bann" for row in rows if row["user"].casefold() == name.casefold()), False)


def order_rights(store, kind, payload):
    """(rights, sentence in front of the refusal). For the platforms, ending a pause and lifting a ban are the same thing, so each one
    must not become the other."""
    if kind in {"pause", "unpause"} and banned(store, payload["platform"], payload["name"]):
        return [ACTIONS[kind][-1 if payload.get("seconds", 0) > SHORT_PAUSE else 0], "social.entbannen"], f"{payload['name']} ist gesperrt. "
    if kind == "pause":
        right = "social.pause.kurz" if payload["seconds"] <= SHORT_PAUSE else "social.pause.lang"
        if longer_pause(store, payload["platform"], payload["name"], payload["seconds"]):
            return [right, "social.pause.beenden"], f"{payload['name']} hat vielleicht schon eine längere Pause. Mit einer kürzeren wäre sie früher vorbei. "
        return [right], ""
    if kind in {"unpause", "unban"}:
        paused = store.find_pause(payload["platform"], payload["name"])
        if kind == "unpause" and not paused:
            return ["social.pause.beenden", "social.entbannen"], f"{payload['name']} hat gerade keine Pause. Vielleicht ist die Person gesperrt. "
        if kind == "unban" and paused:
            return ["social.entbannen", "social.pause.beenden"], f"{payload['name']} hat gerade eine Pause. "
    return [ACTIONS[kind][0]], ""


def allow_order(user, store, kind, payload):
    rights, reason = order_rights(store, kind, payload)
    try:
        allow(user, *rights)
    except AuthorizationError as exc:
        raise AuthorizationError(reason + str(exc)) from None


def done_here(store, kind, payload, actor, text):
    """An order the website could carry out by itself. The page reads the result like any other order."""
    identity = store.add_job(kind, payload, actor)
    store.finish_job(identity, text)
    return web.json_response({"id": identity}, status=202)


@route
async def action_create(request):
    user, data = signed_in(request), await read_json(request)
    kind = data.get("kind")
    if not isinstance(kind, str) or kind not in ACTIONS or kind in {"connect", "disconnect"}:
        raise schema.InputError("Diese Aktion gibt es nicht.")
    begin(user, *ACTIONS[kind])
    if not isinstance(data.get("payload"), dict):
        raise schema.InputError("Bitte die Felder ausfüllen.")
    if data.get("confirm") is not True:
        raise schema.InputError("Bitte die Aktion zuerst bestätigen.")
    store, actor = request.app["social"], user["display_name"]
    payload = action_payload(store, kind, data["payload"])
    allow_order(user, store, kind, payload)
    details = {key: payload[key] for key in ("platform", "platforms", "persona", "name", "seconds", "id", "prize") if key in payload}
    if not store.worker()["online"]:
        if kind != "gewinnspiel_abbruch":
            raise ApiError(409, OFFLINE)
        # Otherwise the worker would draw the winners as soon as it is back.
        store.cancel_giveaway(payload["id"])
        store.log("", "gewinnspiel", f"{actor} hat das Gewinnspiel abgebrochen.", persona="jarvis", user=actor)
        audit(request, user, "social_action", kind, details)
        return done_here(store, kind, payload, actor, "Das Gewinnspiel ist abgebrochen.")
    identity = store.add_job(kind, payload, actor)
    audit(request, user, "social_action", kind, {**details, "job": identity})
    return web.json_response({"id": identity}, status=202)


@route
async def action_status(request):
    user, store = signed_in(request), request.app["social"]
    job = store.job(checked_id(request.match_info["identity"]))
    # Whoever may give such an order may read its result, and whoever sees that part of the chat anyway. Account connections stay private.
    kind = job["kind"] if job else ""
    readers = ("social.connect",) if kind in {"connect", "disconnect"} else ("social.view.gewinnspiel", "social.giveaway") if kind.startswith("gewinnspiel") else (
        ("social.view.chat", *ACTIONS[kind]) if kind in ACTIONS else ("social.view",))
    if not any(has(user, right) for right in readers):
        require(user, readers[0])
    if not job:
        raise ApiError(404, "Diesen Auftrag gibt es nicht mehr.")
    status, text = job["status"], str((job["result"] or {}).get("text") or "")
    if status == "pending" and store.clock() - job["created"] > JOB_EXPIRES:
        status, text = "error", "Der Chat-Bot war nicht erreichbar. Bitte versuch es noch einmal."
    elif status == "running" and not store.worker()["online"]:  # Otherwise the page would wait forever.
        status, text = "error", "Der Chat-Bot ist mittendrin ausgegangen. Schau bitte im Chat nach, ob es geklappt hat."
    return web.json_response({"id": job["id"], "status": status, "result": {"text": text} if text else None})


# --- accounts and app keys -----------------------------------------------------------
GOOGLE_ID, GOOGLE_SECRET = ".apps.googleusercontent.com", "GOCSPX-"


def pasted_key(value, label, platform, *, secret):
    """People paste addresses, mail addresses or the wrong field here. Never repeat the value."""
    again = "Klick auf der anderen Seite auf „Kopieren“ und füge es hier noch einmal ein."
    wrong = lambda text: schema.InputError(f"{label}: {text}")
    value = value.strip() if isinstance(value, str) else ""
    if not value:
        raise wrong("Dieses Feld darf nicht leer sein.")
    if re.match(r"(?i)https?:|www\.", value):
        raise wrong(f"Das ist eine Internetadresse. {again}")
    if re.fullmatch(r"[*•●·.…]+", value):
        raise wrong("Das sind nur die Punkte, die den Schlüssel verdecken. Lass ihn dir erst anzeigen oder mach einen neuen.")
    if re.search(r"\s", value):
        raise wrong(f"Da ist ein Leerzeichen oder zu viel Text dabei. {again}")
    if "@" in value and not secret:
        raise wrong(f"Das ist eine E-Mail-Adresse. {again}")
    if not re.fullmatch(r"[\x21-\x7e]+", value) or re.search(r"[{}<>\"]", value):
        raise wrong(f"Da sind Zeichen dabei, die dort nicht hingehören. {again}")
    if not 5 <= len(value) <= 200:
        raise wrong(f"Das ist zu {'kurz' if len(value) < 5 else 'lang'}. {again}")
    google_id, google_secret = value.endswith(GOOGLE_ID), value.startswith(GOOGLE_SECRET)
    if platform == "twitch" and (google_id or google_secret):
        raise wrong("Das gehört zu YouTube. Hier brauchst du den Wert von Twitch.")
    if platform == "youtube":
        if value.startswith("AIza"):
            raise wrong("Das ist ein API-Schlüssel. Hier brauchst du die Client-ID und den Clientschlüssel.")
        if secret and google_id:
            raise wrong("Das ist die Client-ID. Sie gehört in das andere Feld.")
        if not secret and google_secret:
            raise wrong("Das ist der geheime Schlüssel. Er gehört in das andere Feld.")
        if not secret and not google_id:
            raise wrong(f"Die Client-ID von Google endet immer mit {GOOGLE_ID}. {again}")
    return value


@route
async def app_save(request):
    user, platform = signed_in(request), request.match_info["platform"]
    allow(user, "social.zugang")
    if platform not in schema.PLATFORMS:
        raise ApiError(404, "Diese Plattform gibt es hier nicht.")
    data, vault = await read_json(request), request.app["vault"]
    client_id = pasted_key(data.get("client_id"), "Client-ID", platform, secret=False)
    client_secret = data.get("client_secret")
    if client_secret is not None and client_secret != "":
        client_secret = pasted_key(client_secret, "Geheimer Schlüssel", platform, secret=True)
        if client_secret == client_id:
            raise schema.InputError("In beiden Feldern steht dasselbe. Die Client-ID und der geheime Schlüssel sind verschieden.")

    def save():
        vault.set_app(platform, client_id, client_secret or None)
        return vault.public_app(platform)
    public = await private_file(save)
    audit(request, user, "social_app", platform, {"secret_changed": bool(client_secret)})
    return web.json_response(public)


async def wanted_slot(request):
    slot = (await read_json(request)).get("slot")
    if not isinstance(slot, str) or slot not in schema.SLOTS:
        raise schema.InputError("Dieses Konto gibt es hier nicht. Bitte lade die Seite neu.")
    return slot


@route
async def connect(request):
    begin(signed_in(request), *ACTIONS["connect"])
    slot, store = await wanted_slot(request), request.app["social"]
    platform = schema.SLOTS[slot][0]
    # A new account takes the place of the connected one, so that is disconnecting as well.
    rights = ["social.verbinden." + platform, *(["social.trennen"] if store.connection(slot)["status"] == "verbunden" else [])]
    allow(signed_in(request), *rights)
    app = await private_file(request.app["vault"].public_app, platform)
    user = signed_in(request)  # Reading the file took a moment. The account may have been locked meanwhile.
    # Google always asks for the secret. A public Twitch app has none.
    if not app["client_id"] or (platform == "youtube" and not app["has_secret"]):
        raise ApiError(409, f"Trag zuerst die Zugangsdaten für {schema.PLATFORMS[platform]} ein. Danach kannst du das Konto verbinden.")
    if not store.worker()["online"]:
        raise ApiError(409, OFFLINE)
    identity = store.add_job("connect", {"slot": slot}, user["display_name"])
    audit(request, user, "social_connect", slot, {"job": identity})
    return web.json_response({"id": identity}, status=202)


@route
async def disconnect(request):
    user = signed_in(request)
    begin(user, *ACTIONS["disconnect"], *ACTIONS["connect"])
    slot, store = await wanted_slot(request), request.app["social"]
    row = store.connection(slot)
    # Whoever asked for a code may also give up again, as long as no account was connected there before.
    waiting = row["status"] == "wartet" and not row["account_id"] and has(user, "social.verbinden." + row["platform"])
    allow(user, "social.verbinden." + row["platform"] if waiting else "social.trennen")
    if store.worker()["online"]:
        identity = store.add_job("disconnect", {"slot": slot}, user["display_name"])
        audit(request, user, "social_disconnect", slot, {"job": identity})
        return web.json_response({"id": identity}, status=202)
    # Disconnecting must always be possible. Forgetting the access needs no worker.
    await private_file(request.app["vault"].remove_token, slot)
    store.set_connection(slot, "getrennt", account_id="", account_name="")
    audit(request, user, "social_disconnect", slot, {"offline": True})
    return done_here(store, "disconnect", {"slot": slot}, user["display_name"], "Das Konto ist getrennt.")


# --- test chat --------------------------------------------------------------------------
def probe_chat():
    from social.simulator import ProbeChat
    return ProbeChat()


def drop_probe(app, key):
    chat = app["probe"].pop(key, None)
    app["probe_used"].pop(key, None)
    if hasattr(chat, "close"):
        chat.close()


def forget_probes(app, room=0):
    """Remove test chats after an hour without use and keep space for `room` new ones."""
    used, now = app["probe_used"], app["social"].clock()
    for key in [key for key, (seen, _) in used.items() if now - seen > PROBE_SECONDS]:
        drop_probe(app, key)
    while len(app["probe"]) > PROBE_SESSIONS - room:
        drop_probe(app, min(used, key=lambda key: used[key][0]))


async def probe_step(app, key, work, *args):
    """After an unexpected error the next message begins in a new test chat."""
    try:
        value = work(*args)
        return await value if inspect.isawaitable(value) else value
    except schema.InputError:
        raise
    except Exception as exc:
        note(exc)
        drop_probe(app, key)
        raise ApiError(500, "Das hat beim Ausprobieren nicht geklappt. Bitte versuch es noch einmal.") from None


async def own_probe(request, *, fresh=False):
    """The test chat of this sign-in, always with the current settings. -> (key, chat, reloaded)"""
    app, key = request.app, web_server().session(request)["id"]
    store, revision = app["social"], app["social"].revision()
    chat, reloaded = app["probe"].get(key), False
    forget_probes(app, 0 if chat else 1)
    chat = app["probe"].get(key)
    if not chat:
        try:
            chat = app["probe_factory"]()
        except ImportError:
            raise ApiError(503, "Das Ausprobieren geht gerade nicht. Bitte versuch es später noch einmal.") from None
        await probe_step(app, key, chat.reset, store)
        app["probe"][key] = chat
    elif fresh or app["probe_used"][key][1] != revision:
        await probe_step(app, key, chat.reset, store)
        reloaded = True
    app["probe_used"][key] = (store.clock(), revision)
    return key, chat, reloaded


def probe_result(value, reloaded):
    return web.json_response({"messages": [], **(value if isinstance(value, dict) else {}), "reloaded": reloaded})


@route
async def probe_send(request):
    allow(signed_in(request), "social.probe")
    data = await read_json(request)
    text = one_line(data.get("text"), "Nachricht", 500)
    name = one_line(data.get("name") or "Du", "Name", 60).lstrip("@ ") or "Du"
    level = schema.choice(data.get("level", "alle"), "Wer schreibt", schema.LEVELS)
    platform = schema.choice(data.get("platform", "twitch"), "Plattform", schema.PLATFORMS)
    key, chat, reloaded = await own_probe(request)
    return probe_result(await probe_step(request.app, key, chat.send, text, name, level, platform), reloaded)


@route
async def probe_wait(request):
    allow(signed_in(request), "social.probe")
    seconds = schema.whole((await read_json(request)).get("seconds"), "Sekunden", 1, 86400)
    key, chat, reloaded = await own_probe(request)
    return probe_result(await probe_step(request.app, key, chat.wait, seconds), reloaded)


@route
async def probe_reset(request):
    allow(signed_in(request), "social.probe")
    await own_probe(request, fresh=True)
    return web.json_response({"ok": True, "messages": []})


async def close_probes(app):
    for key in list(app["probe"]):
        drop_probe(app, key)


def open_store(path=None):
    """At the very first start the chat worker may be creating the same file at this moment."""
    until = time.monotonic() + 15
    while True:
        try:
            return SocialStore(path)
        except sqlite3.OperationalError as exc:
            if "locked" not in str(exc) or time.monotonic() > until:
                raise
        time.sleep(.1)


def setup(app, path=None):
    """`path` is the control database of a test; its neighbours are used instead of the real folder."""
    if path is None:
        app["social"], app["vault"] = open_store(), Vault()
    else:
        path = Path(path)
        app["social"] = open_store(path.with_name(path.stem + "-social.sqlite"))
        app["vault"] = Vault(path.with_name(path.stem + "-zugang.json"))
    app["probe"], app["probe_used"], app["probe_factory"] = {}, {}, probe_chat
    router, kinds = app.router, "{kind:commands|timers|links}"
    router.add_get("/api/social/state", state)
    router.add_get("/api/social/live", live)
    router.add_patch("/api/social/settings", settings_change)
    router.add_post(f"/api/social/{kinds}", item_create)
    router.add_patch(f"/api/social/{kinds}/{{identity}}", item_update)
    router.add_delete(f"/api/social/{kinds}/{{identity}}", item_delete)
    router.add_post("/api/social/regulars", regulars_change)
    router.add_post("/api/social/actions", action_create)
    router.add_get("/api/social/actions/{identity}", action_status)
    router.add_put("/api/social/apps/{platform}", app_save)
    router.add_post("/api/social/connect", connect)
    router.add_post("/api/social/disconnect", disconnect)
    router.add_post("/api/social/probe", probe_send)
    router.add_post("/api/social/probe/wait", probe_wait)
    router.add_post("/api/social/probe/reset", probe_reset)
    app.on_cleanup.append(close_probes)
