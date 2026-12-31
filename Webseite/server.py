"""Private local control panel, backed by the bots' authenticated command queue."""
from __future__ import annotations

import argparse
import asyncio
import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit
import uuid

from aiohttp import web

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT.parent / "Chatbot"))
sys.path.insert(0, str(ROOT.parent / "Jarvis"))
from botapp.control_bus import ControlBus, control_path
from botapp.instance import InstanceLock
from botapp.runtime import read_state, write_state
from botapp.dashboard_auth import (OWNER_ACCOUNT_ID, AuthorizationError, hash_password, password_record, password_matches,
    public_user, catalog, permission_parents, has, allow, own_part, authorize_action, filter_snapshots, is_user_manager, management_capabilities)
import helper_api
import offline_state
import operator_api
import sicherung
import social_api
import stimme_api

COOKIE = "mittelkap_session"
SESSION_SECONDS = 8 * 60 * 60
BODY_LIMIT, MAX_DEPTH, MAX_WAITING = 256 * 1024, 20, 200
SIGNED_OUT = "Du wurdest abgemeldet. Melde dich einfach wieder an."
UNREADABLE = "Die Anfrage konnte nicht gelesen werden. Bitte lade die Seite neu."
ATTEMPTS, ATTEMPTS_TOGETHER, ATTEMPT_SECONDS = 5, 40, 300
NOBODY = password_record(secrets.token_urlsafe(32))  # Checked for unknown names, see login().


def session_id(request):
    return hashlib.sha256(request.cookies.get(COOKIE, "").encode("utf-8", "replace")).hexdigest()


def session(request):
    bus = request.app["bus"]
    row = bus.db.execute("SELECT * FROM dashboard_sessions WHERE id=? AND expires>?", (session_id(request), time.time())).fetchone()
    if not row:
        return None
    user = bus.auth.get(row["user_id"])
    if not user or not user["enabled"] or user["auth_version"] != row["user_version"]:
        return None
    return {**dict(row), "user": user}


def was_signed_out(request):
    """Did the owner sign out exactly this browser? Only the browser itself has its long random cookie, so nobody else can ask.
    A made-up cookie, a time that ran out, a new password and a closed account all get the ordinary answer."""
    bus = request.app["bus"]
    row = bus.db.execute("SELECT user_id FROM dashboard_signed_out WHERE id=? AND expires>?", (session_id(request), time.time())).fetchone()
    user = bus.auth.get(row["user_id"]) if row else None
    return bool(user and user["enabled"])


async def owner_action(request, handler):
    """Notes which sign-ins the owner has ended. The operator area only deletes them, and then nobody could tell why they are gone."""
    try:
        ends = (await json_object(request)).get("art") == "abmelden"
    except ValueError:
        ends = False  # The handler explains what is wrong.
    db = request.app["bus"].db
    before = db.execute("SELECT id,user_id,expires FROM dashboard_sessions WHERE expires>?", (time.time(),)).fetchall() if ends else []
    response = await handler(request)
    if before and response.status == 200:
        left = {row["id"] for row in db.execute("SELECT id FROM dashboard_sessions")}
        with db:
            db.execute("DELETE FROM dashboard_signed_out WHERE expires<?", (time.time(),))
            db.executemany("INSERT OR REPLACE INTO dashboard_signed_out VALUES (?,?,?)", [tuple(row) for row in before if row["id"] not in left])
    return response


def current_user(request):
    auth = session(request)
    if not auth:
        raise AuthorizationError("Bitte melde dich neu an.")
    return auth["user"]


def account_manager(request):
    user = current_user(request)
    if not is_user_manager(user):
        raise AuthorizationError("Du darfst keine Webkonten verwalten.")
    return user


def same(given, expected):
    """Compare a secret without revealing how much of it is right. Works with umlauts, too."""
    return hmac.compare_digest(str(given or "").encode("utf-8", "replace"), expected.encode("utf-8"))


def readable(exc):
    """Python's own messages are English and help nobody. People only see our sentences."""
    text = str(exc)
    if re.search(r"'[{}]'|conversion specifier", text):
        return "Eine geschweifte Klammer passt nicht. Schreib Platzhalter genau so: {name}"
    if isinstance(exc, (KeyError, TypeError, UnicodeError, json.JSONDecodeError)) or re.match("invalid literal|netloc |Invalid IPv6|Port ", text):
        return offline_state.INPUT_ERROR
    return text[:400] or offline_state.INPUT_ERROR


async def checked(request, handler):
    # Reject foreign Host/Origin values (including DNS rebinding), even on localhost.
    if request.host not in request.app['hosts']:
        return web.json_response({"error": "Diese Adresse ist für die Website nicht freigegeben."}, status=403)
    # No file here has such a name. The system refuses it only after the guard, and each try leaves a page of errors in the log.
    if len(request.rel_url.raw_path) > 250 or "\0" in request.path:
        return web.json_response({"error": "Diese Seite gibt es nicht."}, status=404)
    if request.method not in {"GET", "HEAD"}:
        if request.headers.get("Origin") not in request.app['origins']:
            return web.json_response({"error": "Diese Anfrage kam von einer fremden Adresse. Bitte öffne die Website neu."}, status=403)
        if request.content_type != "application/json":
            return web.json_response({"error": UNREADABLE}, status=415)
    public = {"/api/auth", "/api/login", "/api/setup"}
    if request.path.startswith("/api/") and request.path not in public:
        auth = session(request)
        if not auth and was_signed_out(request):
            return web.json_response({"error": SIGNED_OUT, "signed_out": True}, status=401)
        if not auth:
            return web.json_response({"error": "Bitte melde dich zuerst an."}, status=401)
        if request.method not in {"GET", "HEAD"} and not same(request.headers.get("X-CSRF-Token"), auth["csrf"]):
            return web.json_response({"error": "Deine Anmeldung gilt nicht mehr. Bitte lade die Seite neu."}, status=403)
        if request.path == "/api/operator/aktion" and auth["user"]["is_owner"]:
            return await owner_action(request, handler)
    return await handler(request)


@web.middleware
async def guard(request, handler):
    try:
        response = await checked(request, handler)
    except AuthorizationError as exc:
        response = web.json_response({"error": str(exc)}, status=403)
    except web.HTTPRequestEntityTooLarge:
        response = web.json_response({"error": "Das ist zu viel Text auf einmal. Bitte kürzen."}, status=413)
    except sqlite3.OperationalError as exc:
        print(f"Speicher nicht erreichbar ({type(exc).__name__}).", flush=True)
        response = web.json_response({"error": "Der Speicher ist gerade beschäftigt. Bitte versuch es gleich noch einmal."}, status=503)
    except (ValueError, KeyError, TypeError) as exc:
        response = web.json_response({"error": readable(exc)}, status=400)
    response.headers.update({"X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY",
        "Referrer-Policy": "no-referrer", "Cache-Control": "no-store",
        "Content-Security-Policy": "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' https: data: blob:; connect-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'; form-action 'self'"})
    return response


async def json_object(request):
    """A JSON object that everyone can read again later. Broken characters would stop the reports of the bot;
    endless numbers and endless nesting would break the page for everybody who sees them."""
    try:
        data = json.loads((await request.read()).decode("utf-8"))
        json.dumps(data, ensure_ascii=False, allow_nan=False).encode("utf-8")
    except (ValueError, RecursionError):
        raise ValueError(UNREADABLE) from None
    level = [data]
    for _ in range(MAX_DEPTH):
        level = [item for value in level if isinstance(value, (dict, list)) for item in (value.values() if isinstance(value, dict) else value)]
    if level or not isinstance(data, dict):
        raise ValueError(UNREADABLE)
    return data


async def auth_info(request):
    auth = session(request)
    return web.json_response({"configured": bool(request.app["bus"].auth.get(OWNER_ACCOUNT_ID)), "authenticated": bool(auth),
                              "csrf": auth["csrf"] if auth else None, "user": public_user(auth["user"]) if auth else None,
                              "permission_catalog": catalog(), "permission_parents": permission_parents(), "setup_key_required": bool(request.app['setup_key']),
                              **({"signed_out": True} if not auth and was_signed_out(request) else {})})


def logged_in(request, identity=OWNER_ACCOUNT_ID):
    token, csrf = secrets.token_urlsafe(40), secrets.token_urlsafe(32)
    bus = request.app["bus"]
    user = bus.auth.get(identity)
    if not user or not user["enabled"]:
        raise AuthorizationError("Dieses Webkonto ist nicht aktiv.")
    with bus.db:
        bus.db.execute("DELETE FROM dashboard_sessions WHERE expires<?", (time.time(),))
        bus.db.execute("INSERT INTO dashboard_sessions(id,csrf,expires,user_id,user_version) VALUES (?,?,?,?,?)", (hashlib.sha256(token.encode()).hexdigest(), csrf, time.time()+SESSION_SECONDS, user["id"], user["auth_version"]))
    response = web.json_response({"authenticated": True, "csrf": csrf, "user": public_user(user)})
    # Origin was checked by guard; do not trust arbitrary forwarded headers.
    response.set_cookie(COOKIE, token, httponly=True, secure=request.headers.get('Origin', '').startswith('https://'), samesite="Strict", max_age=SESSION_SECONDS, path="/")
    return response


def reserve_attempt(bus, address, group=None):
    """Counts a password before it is checked, so that many at once do not slip through. None: too many already."""
    now = time.time()
    with bus.db:
        bus.db.execute('BEGIN IMMEDIATE')
        bus.db.execute("DELETE FROM dashboard_attempts WHERE created<?", (now-ATTEMPT_SECONDS,))
        if bus.db.execute("SELECT COUNT(*) FROM dashboard_attempts WHERE address=?", (address,)).fetchone()[0] >= ATTEMPTS:
            return None
        if group and bus.db.execute("SELECT COUNT(*) FROM dashboard_attempts WHERE substr(address,1,?)=?", (len(group), group)).fetchone()[0] >= ATTEMPTS_TOGETHER:
            return None
        return bus.db.execute('INSERT INTO dashboard_attempts VALUES (?,?)', (address, now)).lastrowid


def forget_attempt(bus, attempt):
    """Only this one. Otherwise people could use their own login to guess Basti's password without end."""
    with bus.db:
        bus.db.execute("DELETE FROM dashboard_attempts WHERE rowid=?", (attempt,))


def too_many_attempts():
    return web.json_response({"error": "Das waren zu viele Versuche. Bitte warte fünf Minuten."}, status=429)


async def setup(request):
    data = await json_object(request)
    # Before the slow password work: this address is open to everybody.
    if request.app["bus"].auth.get(OWNER_ACCOUNT_ID):
        return web.json_response({"error": "Das Passwort gibt es schon. Bitte melde dich an."}, status=409)
    setup_key = request.app['setup_key']
    if setup_key:
        if not same(str(data.get('setup_key') or '').strip(), setup_key):
            return web.json_response({'error': 'Der Einrichtungsschlüssel stimmt nicht. Er steht auf deinem Server unter DASHBOARD_SETUP_KEY.'}, status=403)
    elif request.remote not in {"127.0.0.1", "::1"}:
        return web.json_response({'error': 'Für die erste Einrichtung muss auf dem Server DASHBOARD_SETUP_KEY gesetzt sein.'}, status=403)
    record = await asyncio.to_thread(password_record, data["password"])
    bus = request.app["bus"]
    if not bus.auth.setup_owner(record):
        return web.json_response({"error": "Das Passwort gibt es schon. Bitte melde dich an."}, status=409)
    return logged_in(request)


async def login(request):
    bus = request.app["bus"]
    data = await json_object(request)
    # Behind the web host everybody has the same address. Counting per name keeps one person's typing
    # mistakes from locking out everyone else; the higher total still stops guessing across names.
    # Sometimes people type their password into the field for the name. So neither of the two is stored readable.
    disguised = request.app["operator"].disguised
    source = disguised(request.remote or "local") + "|"
    attempt = reserve_attempt(bus, source + disguised(str(data.get("username", "basti")).strip().casefold()[:40]), source)
    if attempt is None:
        return too_many_attempts()
    user = bus.auth.by_username(data.get("username", "basti"))
    known = bool(user and user["enabled"])
    # The same response covers unknown, disabled and incorrect-password accounts, and it takes equally long.
    right = await asyncio.to_thread(password_matches, data.get("password"), user["password"] if known else NOBODY)
    if not known or not right:
        return web.json_response({"error": "Der Name oder das Passwort stimmt nicht. Vielleicht ist das Konto auch gesperrt."}, status=401)
    latest = bus.auth.get(user["id"])
    if not latest or not latest["enabled"] or latest["auth_version"] != user["auth_version"]:
        return web.json_response({"error": "Das Konto wurde während der Anmeldung geändert. Bitte melde dich neu an."}, status=401)
    forget_attempt(bus, attempt)
    bus.auth.audit(user, "login", user["id"])
    return logged_in(request, user["id"])


async def logout(request):
    auth = session(request)
    with request.app["bus"].db:
        request.app["bus"].db.execute("DELETE FROM dashboard_sessions WHERE id=?", (auth["id"],))
    response = web.json_response({"ok": True})
    response.del_cookie(COOKIE)
    return response


async def password_change(request):
    bus = request.app["bus"]
    user = current_user(request)
    data = await json_object(request)
    if set(data) - {"current_password", "password"}:
        raise ValueError("Hier kann nur das eigene Passwort geändert werden.")
    # Somebody at an unlocked phone must not be able to guess the password here without end.
    attempt = reserve_attempt(bus, "konto|" + user["id"])
    if attempt is None:
        return too_many_attempts()
    if not await asyncio.to_thread(password_matches, data.get("current_password"), user["password"]):
        return web.json_response({"error": "Dein jetziges Passwort stimmt nicht."}, status=403)
    forget_attempt(bus, attempt)
    record = await asyncio.to_thread(password_record, data["password"])
    if current_user(request)["auth_version"] != user["auth_version"]:
        raise AuthorizationError("Das Konto wurde inzwischen geändert. Bitte melde dich neu an.")
    bus.auth.change_password(user["id"], record)
    return logged_in(request, user["id"])


async def users_list(request):
    actor = account_manager(request)
    return web.json_response({"users": request.app["bus"].auth.users(actor), "catalog": catalog(), "parents": permission_parents(), "management": management_capabilities(actor)})


async def users_create(request):
    allow(current_user(request), "users.create")
    data = await json_object(request)
    if not isinstance(data, dict) or set(data) - {"username", "display_name", "password", "permissions", "enabled"}:
        raise ValueError("Unbekannte Kontoeinstellung.")
    record = await asyncio.to_thread(password_record, data["password"])
    actor = current_user(request)
    user = request.app["bus"].auth.create_user(actor, username=data["username"], display_name=data.get("display_name", data["username"]),
        record=record, permissions=data.get("permissions", []), enabled=data.get("enabled", True))
    return web.json_response({"user": public_user(user)}, status=201)


async def users_update(request):
    actor = account_manager(request)
    data = await json_object(request)
    if "password" in data:
        allow(actor, "users.password")
    record = await asyncio.to_thread(password_record, data["password"]) if "password" in data else None
    actor = current_user(request)
    user = request.app["bus"].auth.update_user(actor, request.match_info["identity"], data, record)
    return web.json_response({"user": public_user(user)})


async def preferences_update(request):
    user = current_user(request)
    user = request.app["bus"].auth.preferences(user["id"], await json_object(request))
    return web.json_response({"user": public_user(user), "preferences": user["preferences"]})


async def card_preview(request):
    user = current_user(request)
    if not any(has(user, right) for right in ("edit.embeds.texte", "edit.embeds.karten", "edit.embeds.farbe", "send.messages")):
        raise AuthorizationError("Für die Vorschau der Karte fehlt dir das Recht. Frag die Person, die dir den Zugang gegeben hat.")
    data = await json_object(request)
    if data.get("kind") not in {"welcome", "farewell", "birthday"}:
        raise ValueError("Eine Vorschau gibt es nur für Willkommen, Abschied und Geburtstag.")
    for key, limit in (("name", 100), ("server", 100), ("title", 256)):
        if key == "title" and data.get(key) is None:
            continue  # null deliberately selects the renderer's standard heading.
        if key in data and (not isinstance(data[key], str) or len(data[key]) > limit):
            raise ValueError("Der Text für die Vorschau ist zu lang.")
    from botapp.image_cards import render_card
    content = await asyncio.to_thread(render_card, data["kind"], name=data.get("name", "Beispielmitglied"),
        server=data.get("server", "MittelKings Universe"), title=data.get("title"), style=data.get("style", data.get("image_style")), sample_avatar=True)
    return web.Response(body=content, content_type="image/png")


def just_applied(bus, report):
    """Changes the bot took over after its last report. Without them the page would show the old state for some seconds, and the next save would undo them."""
    # The goodbye of a bot is newer than the settings in it. Those come from the last report, five seconds earlier at most.
    since = report["updated"] - (0 if report.get("online") else 10)
    rows = bus.db.execute("SELECT guild,payload FROM dashboard_actions WHERE bot=? AND kind='settings' AND (status='running' OR status='done' AND updated>=?) ORDER BY rowid",
                          (report["bot"], since))
    return [(row["guild"], json.loads(row["payload"])["patch"]) for row in rows]


def known_bots(bus):
    """Live, last known or example data: the site never depends on a running bot."""
    reports = bus.snapshots()
    for report in reports:
        changes = just_applied(bus, report)
        if changes:
            report["guilds"] = [offline_state.with_waiting(guild, changes) for guild in report.get("guilds", [])]
    return offline_state.complete(reports, time.time(), {bot: bus.waiting_settings(bot) for bot in offline_state.BOTS})


async def state(request):
    snapshots = filter_snapshots(known_bots(request.app["bus"]), current_user(request))
    return web.json_response({"bots": snapshots, "time": time.time(), "version": "5.0", "owner_id": "965593518745731152"})


async def enqueue(request):
    data = await json_object(request)
    bot, guild, kind = data["bot"], str(data["guild"]), data["kind"]
    payload, key = data.get("payload", {}), data.get("request_key", "")
    if bot not in {"jarvis", "ultron"} or not guild.isdecimal() or not isinstance(payload, dict):
        raise ValueError("Bitte wähle zuerst einen Bot und einen Server aus.")
    if kind not in {"settings", "sync", "scan", "moderation", "send_embed", "xp"}:
        raise ValueError("Unbekannte Funktion.")
    if not re.fullmatch(r"[A-Za-z0-9_-]{16,100}", key):
        raise ValueError(UNREADABLE)
    target = next(b for b in known_bots(request.app["bus"]) if b["bot"] == bot)
    place = next((g for g in target["guilds"] if str(g["id"]) == guild), None)
    if place and place.get("example"):
        raise ValueError(f"Das ist nur ein Beispiel-Server zum Anschauen. Sobald {target['name']} einmal läuft, siehst du hier deinen echten Server.")
    # Settings may wait for the bot. Moderation and messages are never carried out later.
    if not target["online"] and (kind != "settings" or not place):
        raise ValueError(f"{target['name']} ist gerade aus. Dafür muss er laufen.")
    if not place:
        raise ValueError("Dieser Server ist nicht verfügbar.")
    if kind == "settings" and not isinstance(payload.get("patch"), dict):
        raise ValueError("Einstellungen fehlen.")
    if kind in {"moderation", "send_embed", "xp"} and payload.get("confirm") is not True:
        raise ValueError("Bitte bestätige zuerst, dass du das wirklich willst.")
    user = current_user(request)
    if kind == "settings":
        # Whole cards come in, only what this person may change goes on to the bot.
        payload = {**payload, "patch": own_part(user, payload["patch"], offline_state.effective_settings(bot, place), bot)}
    authorize_action(user, kind, payload, bot)
    if kind == "settings":
        if target["waiting"] >= MAX_WAITING:
            raise ValueError(f"Es warten schon sehr viele Änderungen auf {target['name']}. Er muss sie zuerst übernehmen.")
        offline_state.check_settings(bot, place, payload["patch"])
    identity = request.app["bus"].enqueue(bot, guild, kind, payload, key, actor_id=user["id"], actor_version=user["auth_version"])
    return web.json_response({"id": identity, "status": "pending", "waiting": not target["online"]}, status=202)


async def action(request):
    result = request.app["bus"].action(request.match_info["identity"])
    if not result:
        return web.json_response({"error": "Dieser Auftrag wurde nicht gefunden."}, status=404)
    user = current_user(request)
    if not user["is_owner"] and result["actor_id"] != user["id"]:
        raise AuthorizationError("Dieser Auftrag gehört einem anderen Webkonto.")
    if not user["is_owner"]:
        row = request.app["bus"].db.execute("SELECT payload FROM dashboard_actions WHERE id=?", (result["id"],)).fetchone()
        authorize_action(user, result["kind"], json.loads(row["payload"]), result["bot"])
    return web.json_response(result)


async def index(request):
    return web.FileResponse(ROOT / "static" / "index.html")


async def service_worker(request):
    # Served from the root so the home-screen app may control the whole site.
    response = web.FileResponse(ROOT / "static" / "sw.js", headers={"Content-Type": "text/javascript; charset=utf-8", "Service-Worker-Allowed": "/"})
    return response


async def close(app):
    app["social"].close()
    app["bus"].close()


async def process_control(app):
    folder = control_path().parent
    state_file, stop_file = folder/'web-state.json', folder/'web-stop.json'
    identity = uuid.uuid4().hex
    state = {'pid': os.getpid(), 'instance': identity, 'port': app['port'], 'state': 'online'}
    write_state(state_file, state)
    async def watch():
        while True:
            if read_state(stop_file).get('instance') == identity:
                app['stop_event'].set()
                return
            await asyncio.sleep(.3)
    task = asyncio.create_task(watch())
    try:
        yield
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        write_state(state_file, {**state, 'state':'stopped'})
        if read_state(stop_file).get('instance') == identity:
            stop_file.unlink(missing_ok=True)


def create_app(path=None, port=8765, public_url=None, setup_key=None, additional_urls=None):
    app = web.Application(middlewares=[guard, operator_api.watch], client_max_size=BODY_LIMIT)
    app["bus"], app["port"] = ControlBus(path), port
    with app["bus"].db:
        app["bus"].db.execute("CREATE TABLE IF NOT EXISTS dashboard_signed_out (id TEXT PRIMARY KEY, user_id TEXT NOT NULL, expires REAL NOT NULL)")
    public_url = public_url or os.environ.get('DASHBOARD_PUBLIC_URL', f'http://127.0.0.1:{port}')
    origin = urlsplit(public_url)
    if origin.scheme not in {'http', 'https'} or not origin.hostname or origin.path not in {'','/'} or origin.query or origin.fragment or origin.username or origin.password:
        raise ValueError('DASHBOARD_PUBLIC_URL braucht eine vollständige Basisadresse ohne Pfad, zum Beispiel https://bots.example.com')
    app['hosts'] = {origin.netloc.lower()}  # Browsers always send lower case.
    app['origins'] = {f'{origin.scheme}://{origin.netloc.lower()}'}
    app['secure'] = origin.scheme == 'https'
    if origin.hostname in {'127.0.0.1','localhost'}:
        app['hosts'].update({f'127.0.0.1:{port}',f'localhost:{port}'})
        app['origins'].update({'http://'+h for h in app['hosts']})
    additional_urls = additional_urls if additional_urls is not None else os.environ.get('DASHBOARD_ADDITIONAL_URLS', '')
    for value in additional_urls.split(','):
        if not value.strip():
            continue
        extra = urlsplit(value.strip())
        if extra.scheme not in {'http', 'https'} or not extra.hostname or '*' in extra.netloc or extra.path not in {'', '/'} or extra.query or extra.fragment or extra.username or extra.password:
            raise ValueError('DASHBOARD_ADDITIONAL_URLS braucht vollständige Basisadressen ohne Pfad, durch Komma getrennt.')
        app['hosts'].add(extra.netloc.lower())
        app['origins'].add(f'{extra.scheme}://{extra.netloc.lower()}')
    app['setup_key'] = (setup_key if setup_key is not None else os.environ.get('DASHBOARD_SETUP_KEY', '')).strip()
    app.router.add_get("/", index)
    app.router.add_get("/sw.js", service_worker)
    app.router.add_get("/api/auth", auth_info)
    app.router.add_post("/api/setup", setup)
    app.router.add_post("/api/login", login)
    app.router.add_post("/api/logout", logout)
    app.router.add_post("/api/password", password_change)
    app.router.add_get("/api/users", users_list)
    app.router.add_post("/api/users", users_create)
    app.router.add_patch("/api/users/{identity}", users_update)
    app.router.add_patch("/api/preferences", preferences_update)
    app.router.add_post("/api/card-preview", card_preview)
    app.router.add_get("/api/state", state)
    app.router.add_post("/api/actions", enqueue)
    app.router.add_get("/api/actions/{identity}", action)
    social_api.setup(app, path)
    if path is None:
        sicherung.setup(app, control_path().parent)
    helper_api.setup(app)
    operator_api.setup(app)
    stimme_api.setup(app, Path(path) if path else control_path())
    app.router.add_static("/static/", ROOT / "static", show_index=False)
    app.on_cleanup.append(close)
    return app


async def serve(app, host, port):
    app['stop_event'] = asyncio.Event()
    runner = web.AppRunner(app, handle_signals=True, access_log=None)
    try:
        await runner.setup()
        await web.TCPSite(runner, host, port).start()
        print(f'Dashboard erreichbar auf Port {port}.', flush=True)
        await app['stop_event'].wait()
    finally:
        await runner.cleanup()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=int(os.environ.get('DASHBOARD_PORT', '8765')))
    args = parser.parse_args()
    app = create_app(port=args.port)
    # Cooperative local controller is Windows-only; containers use normal SIGTERM.
    if os.name == 'nt':
        app.cleanup_ctx.append(process_control)
    with InstanceLock(control_path().parent/'web.lock'):
        try:
            asyncio.run(serve(app, os.environ.get('DASHBOARD_HOST','127.0.0.1'), args.port))
        except (KeyboardInterrupt, web.GracefulExit):
            pass
