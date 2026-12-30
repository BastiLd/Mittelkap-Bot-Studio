"""Twitch: sign-in with a code, reading the chat, writing and moderating.

Only outgoing connections: the device code flow for the sign-in, one EventSub
WebSocket for reading and the Helix API for everything the bots do. The
streamer's own account (twitch:kanal) reads, may write and may moderate. The
accounts of Jarvis and Ultron are optional and only lend their name.
"""
from __future__ import annotations

import asyncio
import inspect
import json
import logging
import random
import re
import sqlite3
import time
from collections import OrderedDict, deque
from dataclasses import dataclass, field
from datetime import datetime, timezone

import aiohttp

from . import schema
from .core import Action, ChatMessage, StreamInfo
from .worker import describe

log = logging.getLogger("chatbot.twitch")

PLATFORM = "twitch"
CHANNEL = "twitch:kanal"
SLOTS = tuple(slot for slot, (platform, _, _) in schema.SLOTS.items() if platform == PLATFORM)

# A new sign-in replaces the old rights completely, so the full list is always requested.
SCOPES = {
    "kanal": (
        "user:read:chat", "user:write:chat",
        "moderator:manage:banned_users", "moderator:manage:chat_messages", "moderator:manage:shoutouts",
        # channel.moderate reports what human moderators do. Twitch only allows it with all of these.
        "moderator:read:blocked_terms", "moderator:read:chat_settings", "moderator:read:unban_requests",
        "moderator:read:warnings", "moderator:read:moderators", "moderator:read:vips",
    ),
    "bot": ("user:write:chat", "moderator:manage:banned_users", "moderator:manage:chat_messages",
            "user:read:moderated_channels"),
}
REQUIRED = {"kanal": {"user:read:chat", "user:write:chat"}, "bot": {"user:write:chat"}}

BADGE_LEVELS = {"broadcaster": "besitzer", "moderator": "mod", "lead_moderator": "mod", "vip": "vip",
                "subscriber": "abo", "founder": "abo"}
# Twitch drops the same text twice within 30 seconds. An invisible character makes it different.
INVISIBLE = " \U000e0000"

NO_ANSWER = "Twitch antwortet gerade nicht. Es geht von allein weiter."
# Why Twitch did not show a message although it accepted the request.
DROPPED = {
    "user_banned": "Dieses Konto ist in deinem Chat gesperrt",
    "user_timed_out": "Dieses Konto hat in deinem Chat gerade eine Pause",
    "user_warned": "Dieses Konto wurde in deinem Chat verwarnt und muss das erst bestätigen",
    "emote_only_mode": "Im Chat sind gerade nur Emotes erlaubt",
    "slow_mode": "Der langsame Modus ist an",
    "followers_only_mode": "Gerade dürfen nur Follower schreiben",
    "subs_only_mode": "Gerade dürfen nur Abonnenten schreiben",
    "unique_mode": "Im Chat sind Wiederholungen verboten",
    "verified_account": "Dieses Konto muss erst seine E-Mail-Adresse bestätigen",
    "verified_phone_number": "Dieses Konto muss erst eine Handynummer bestätigen",
    "banned_email_alias": "Dieses Konto ist in deinem Chat gesperrt",
    "banned_phone_alias": "Dieses Konto ist in deinem Chat gesperrt",
    "channel_settings": "Deine Kanaleinstellungen haben die Nachricht aufgehalten",
    "automod_held": "Der AutoMod von Twitch hat die Nachricht angehalten",
    "msg_rejected": "Twitch hat den Text abgelehnt",
    "msg_bad_characters": "In dem Text sind Zeichen, die Twitch nicht mag",
    "msg_duplicate": "Genau dieser Text stand gerade eben schon im Chat",
    "channel_suspended": "Der Kanal ist bei Twitch gesperrt",
}
# Another account may still be able to write in these cases.
ONLY_THIS_ACCOUNT = {"user_banned", "user_timed_out", "user_warned", "emote_only_mode", "slow_mode", "followers_only_mode",
                     "subs_only_mode", "unique_mode", "verified_account", "verified_phone_number", "banned_email_alias",
                     "banned_phone_alias", "channel_settings", "automod_held"}


@dataclass(slots=True)
class Endpoints:
    auth: str = "https://id.twitch.tv/oauth2"
    api: str = "https://api.twitch.tv/helix"
    chat: str = "wss://eventsub.wss.twitch.tv/ws"


@dataclass(slots=True)
class Timing:
    """Seconds. Tests use tiny values."""
    request: float = 15
    keepalive: int = 30          # how often Twitch should at least send a sign of life
    grace: float = 8             # added before the connection counts as dead
    welcome: float = 12
    handover: float = 28         # Twitch keeps the old connection for 30 seconds
    validate: float = 55 * 60    # Twitch demands a check every hour
    early: float = 30 * 60       # renew when less than this is left
    renew_gap: float = 60
    retry: float = 1             # between two attempts of the same request
    backoff: tuple = (1, 2, 5, 10, 20, 40, 60, 120)
    refused: float = 300         # Twitch does not let us read although the sign-in works
    stream_live: float = 60
    stream_off: float = 180
    stream_trust: float = 300    # Get Streams lags behind the live events
    say_wait: float = 20         # an answer that is later than this helps nobody
    say_window: float = 30
    say_gap: float = 1.1
    mute: float = 300
    poll_floor: float = 1


class Unreachable(Exception):
    """No usable answer from Twitch. Worth another try later."""

    def __init__(self, sent=True):
        super().__init__("unreachable")
        self.sent = sent  # False: the request certainly never arrived


class LoginLost(Exception):
    """The person has to connect the account again."""


class Refused(Exception):
    """Twitch understood the request and said no."""

    def __init__(self, status, message):
        super().__init__(f"refused {status}")
        self.status, self.message = status, message


class SocketLost(Exception):
    """The reading connection is gone; open a new one."""


@dataclass(slots=True, eq=False)
class Account:
    slot: str
    role: str                          # kanal | jarvis | ultron
    token: dict
    moderator: bool = False
    unsaved: bool = False
    renewal: asyncio.Task | None = None
    renew_after: float = 0
    muted_until: float = 0
    hint: str = ""                     # shown next to "verbunden" as long as nothing is wrong
    problems: dict = field(default_factory=dict)
    ready: asyncio.Event = field(default_factory=asyncio.Event)
    gate: asyncio.Lock = field(default_factory=asyncio.Lock)
    written: deque = field(default_factory=deque)
    tasks: list = field(default_factory=list)

    @property
    def user_id(self):
        return self.token.get("user_id", "")

    @property
    def name(self):
        return self.token.get("name") or self.token.get("login", "")

    @property
    def scopes(self):
        return set(self.token.get("scopes") or [])


class Recent:
    """The newest entries of an endless list, to recognise repetitions."""

    def __init__(self, size):
        self.size, self.items = size, OrderedDict()

    def add(self, key):
        """False if the key was already known."""
        if key in self.items:
            return False
        self.items[key] = None
        if len(self.items) > self.size:
            self.items.popitem(last=False)
        return True

    def __contains__(self, key):
        return key in self.items


def timestamp(text):
    try:
        value = datetime.fromisoformat(str(text).replace("Z", "+00:00"))
    except ValueError:
        return 0.0
    return (value if value.tzinfo else value.replace(tzinfo=timezone.utc)).timestamp()


def role_of(slot):
    return schema.SLOTS[slot][1]


def persona_name(role):
    return schema.PERSONAS.get(role, "")


def scopes_for(role):
    return SCOPES["kanal" if role == "kanal" else "bot"]


def level_of(event):
    if event.get("chatter_user_id") == event.get("broadcaster_user_id"):
        return "besitzer"
    found = [BADGE_LEVELS.get(badge.get("set_id"), "alle") for badge in event.get("badges") or []]
    return max(found, key=schema.LEVELS.index, default="alle")


def plain_text(event):
    """What the person really typed: without the /me wrapper and without the name Twitch puts before a reply."""
    text = str((event.get("message") or {}).get("text") or "")
    if text.startswith("\x01ACTION"):
        text = text[7:].strip("\x01").lstrip()
    reply = event.get("reply") or {}
    for name in (reply.get("parent_user_name"), reply.get("parent_user_login")):
        if name and re.match(re.escape("@" + name) + r"(\s|$)", text, re.IGNORECASE):
            text = text[len(name) + 1:]
            break
    return text.replace("\U000e0000", "").strip()


def shorten(text, limit):
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    head = text[:limit - 1]
    return (head[:head.rfind(" ")] if " " in head[limit // 2:] else head).rstrip() + "…"


class TwitchConnector:
    platform = PLATFORM

    def __init__(self, store, vault, *, on_message=None, on_pause_seen=None, on_unpause_seen=None,
                 endpoints=None, timing=None, clock=time.time):
        self.store, self.vault, self.clock = store, vault, clock
        self.on_message, self.on_pause_seen, self.on_unpause_seen = on_message, on_pause_seen, on_unpause_seen
        self.endpoints, self.timing = endpoints or Endpoints(), timing or Timing()
        self.stream = StreamInfo()
        self.last_error = ""                 # why the last perform() did not work, for the person
        self.session = None
        self.accounts = {}
        self.logins, self.login_apps = {}, {}
        self.reading = None                  # the account whose chat arrives right now
        self.seen = Recent(10000)            # delivery at least once: the same event can arrive twice
        self.sent_ids = Recent(400)
        self.in_flight = {}                  # texts on their way; the echo can be faster than the answer
        self.expected = {}                   # our own moderation, reported back by channel.moderate
        self.live_event = self.title_event = float("-inf")

    # --- life cycle ---------------------------------------------------------------
    @property
    def connected(self):
        return self.reading is not None and self.reading is self.accounts.get(CHANNEL)

    async def start(self):
        await self.stop()
        # A total limit on the session would also end the long reading connection.
        self.session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=None))
        for slot in SLOTS:
            row = self.store.connection(slot)
            try:
                token = await asyncio.to_thread(self.vault.token, slot)
            except (OSError, ValueError):
                if row["status"] != "getrennt":
                    self._show(slot, "fehler", "Die gespeicherten Zugänge sind nicht lesbar. Sag bitte dem Bescheid, der den Server betreut.")
                raise
            if token.get("access_token"):
                self._use(slot, token)
            elif row["status"] == "wartet":
                self._show(slot, "getrennt", "Der Code gilt nicht mehr. Klick noch einmal auf „Verbinden“.")
            elif row["status"] == "verbunden":
                self._show(slot, "fehler", "Bitte neu verbinden.")

    async def stop(self):
        tasks = [task for account in self.accounts.values() for task in account.tasks] + list(self.logins.values())
        renewals = [account.renewal for account in self.accounts.values() if account.renewal and not account.renewal.done()]
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        if renewals:  # A renewed sign-in that is not saved would be lost for good.
            await asyncio.wait(renewals, timeout=4)
        self.accounts, self.logins, self.login_apps, self.reading = {}, {}, {}, None
        if self.session:
            await self.session.close()
            self.session = None

    def _use(self, slot, token):
        """Work with this account from now on."""
        old = self.accounts.get(slot)
        if old:
            self._drop(old)
        role = role_of(slot)
        account = self.accounts[slot] = Account(slot, role, token, moderator=role == "kanal")
        account.tasks.append(asyncio.create_task(self._forever(self._keep_login, account)))
        if role == "kanal":
            self.stream = StreamInfo(channel=account.name)
            account.tasks.append(asyncio.create_task(self._forever(self._read, account)))
            account.tasks.append(asyncio.create_task(self._forever(self._watch_stream, account)))
        return account

    async def _retire(self, account):
        """Stop working with an account. Afterwards nothing of it writes to the private file any more."""
        self._drop(account)
        if account.renewal and not account.renewal.done():
            await asyncio.wait([account.renewal], timeout=self.timing.request + 5)

    def _drop(self, account):
        if self.accounts.get(account.slot) is account:
            del self.accounts[account.slot]
        for task in account.tasks:
            if task is not asyncio.current_task():
                task.cancel()
        if account.role == "kanal":
            self.reading, self.stream = None, StreamInfo()

    async def _forever(self, work, account):
        """A fault in one part is reported and the part starts again. It never takes others with it."""
        attempt = 0
        while True:
            try:
                await work(account)
                return
            except LoginLost:
                return
            except Exception as exc:
                log.error("Twitch: unerwarteter Fehler (%s). Der Teil startet neu.", describe(exc))
                await asyncio.sleep(self._pause(attempt))
                attempt += 1

    def _pause(self, attempt):
        steps = self.timing.backoff
        return steps[min(attempt, len(steps) - 1)] * random.uniform(.8, 1.2)

    def _show(self, slot, status, message="", *, details=None, forget=False):
        """Everything the website shows about a connection goes through here."""
        account = self.accounts.get(slot)
        names = {"account_id": "", "account_name": ""} if forget else (
            {"account_id": account.user_id, "account_name": account.name} if account else {})
        try:
            self.store.set_connection(slot, status, message=message, details=details, **names)
        except sqlite3.Error as exc:
            log.warning("Twitch: Anzeige konnte nicht gespeichert werden (%s).", describe(exc))

    def _show_account(self, account):
        """The usual state. "refused" is the only problem of a connected account the person has to solve."""
        if self.accounts.get(account.slot) is account and account.slot not in self.logins:
            problem = account.problems.get("refused") or next(iter(account.problems.values()), "")
            self._show(account.slot, "fehler" if "refused" in account.problems else "verbunden", problem or account.hint)

    def _problem(self, account, kind, text=""):
        """Remember or, without a text, forget a problem. Several parts report independently of each other."""
        if account.problems.get(kind, "") != text:
            account.problems.pop(kind, None)
            if text:
                account.problems[kind] = text
            self._show_account(account)

    # --- requests ------------------------------------------------------------------------
    async def _http(self, method, url, **options):
        """-> (status, JSON object, headers). Raises Unreachable if there is no answer at all."""
        if not self.session:
            raise Unreachable(sent=False)
        try:
            async with self.session.request(method, url, timeout=aiohttp.ClientTimeout(total=self.timing.request), **options) as response:
                raw = await response.read()
                try:
                    body = json.loads(raw) if raw else {}
                except ValueError:
                    body = {}
                return response.status, body if isinstance(body, dict) else {}, response.headers
        except aiohttp.ClientConnectorError:
            raise Unreachable(sent=False) from None
        except (aiohttp.ClientError, asyncio.TimeoutError, OSError, RuntimeError):
            raise Unreachable() from None

    async def _helix(self, account, method, path, *, params=None, body=None, repeat=True, patient=True):
        """One request as `account`. Renews a dead access once, waits for limits, repeats what may be repeated."""
        renewed = False
        for attempt in range(4):
            last = attempt == 3
            access = account.token["access_token"]
            headers = {"Authorization": "Bearer " + access, "Client-Id": account.token["client_id"]}
            try:
                status, data, answer = await self._http(method, f"{self.endpoints.api}/{path}", params=params, json=body, headers=headers)
            except Unreachable as exc:
                if last or (exc.sent and not repeat):
                    raise
                await asyncio.sleep(self.timing.retry * (attempt + 1))
                continue
            if status == 401 and not renewed and "scope" not in str(data.get("message", "")).lower():
                renewed = True
                await self._renew(account, access)
                continue
            if last or not patient:
                return status, data
            if status == 429:
                await asyncio.sleep(self._until_reset(answer))
            elif status == 409 or (status >= 500 and repeat):
                await asyncio.sleep(self.timing.retry * (attempt + 1))
            else:
                return status, data
        return status, data

    def _until_reset(self, headers):
        try:
            wait = float(headers.get("Ratelimit-Reset", "")) - time.time()
        except ValueError:
            wait = self.timing.retry
        return min(max(wait, self.timing.retry), 30)

    # --- sign-in: keep it alive --------------------------------------------------------------
    async def _keep_login(self, account):
        failures = 0
        while True:
            try:
                await self._check(account)
                failures = 0
                if account.role != "kanal":
                    await self._ask_moderator(account)
                account.ready.set()
                account.problems.pop("login", None)
                self._show_account(account)
                left = account.token.get("expires_at", 0) - self.clock()
                wait = min(self.timing.validate, max(self.timing.renew_gap, left - self._early(account)))
            except Unreachable:
                wait = self._pause(failures)
                failures += 1
                if failures >= 3:
                    self._problem(account, "login", NO_ANSWER)
            await asyncio.sleep(wait)

    def _early(self, account):
        return min(self.timing.early, account.token.get("lifetime", 0) / 2)

    async def _validate(self, access):
        """Twitch's view of an access: the answer, or None if it is no longer valid."""
        status, body, _ = await self._http("GET", self.endpoints.auth + "/validate", headers={"Authorization": "OAuth " + access})
        if status == 401:
            return None
        if status != 200 or not body.get("user_id"):
            raise Unreachable()
        return body

    async def _check(self, account):
        """The hourly check Twitch asks for. Renews early, so that nothing ends in the middle of a stream."""
        if account.unsaved:
            await self._save(account, account.token)
        if not await asyncio.to_thread(self.vault.token, account.slot):  # The website disconnected it while we were away.
            self._drop(account)
            self._show(account.slot, "getrennt", forget=True)
            raise LoginLost()
        token = account.token
        facts = await self._validate(token["access_token"])
        if facts is None:
            await self._renew(account, token["access_token"])
            token = account.token
            facts = await self._validate(token["access_token"])
            if facts is None:
                await self._lost(account)
        left = float(facts.get("expires_in") or 0)
        token.update(scopes=list(facts.get("scopes") or []), expires_at=self.clock() + left)
        if left < self._early(account):
            await self._renew(account, token["access_token"])
        if not REQUIRED["kanal" if account.role == "kanal" else "bot"] <= account.scopes:
            await self._lost(account, "Es fehlen Rechte bei Twitch. Bitte neu verbinden.")
        if account.role == "kanal":
            missing = set(scopes_for("kanal")) - account.scopes
            account.hint = "Nach einem Update fehlen ein paar Rechte. Bitte einmal neu verbinden." if missing else ""

    async def _renew(self, account, used):
        """Renew once, however many requests notice the dead access at the same time.

        A renewal key works a single time. Using it twice can end the whole sign-in at Twitch.
        """
        if account.token.get("access_token") != used:
            return
        if not account.renewal or account.renewal.done():
            if self.clock() < account.renew_after:
                raise Unreachable()
            account.renewal = asyncio.create_task(self._renew_now(account))
            account.renewal.add_done_callback(lambda task: task.cancelled() or task.exception())
        await asyncio.shield(account.renewal)  # Cancelling a waiter must not interrupt the renewal.

    async def _renew_now(self, account):
        stored = await asyncio.to_thread(self.vault.token, account.slot)
        if not stored or self.accounts.get(account.slot) is not account:
            raise LoginLost()
        try:
            fresh = await self._exchange(account.token)
        except Unreachable:
            account.renew_after = self.clock() + self.timing.retry * 10
            raise
        except Refused as exc:
            await self._lost(account, self._refusal_text(exc), keep="client" in exc.message)
        if self.accounts.get(account.slot) is not account:  # Disconnected or replaced while Twitch was thinking.
            raise LoginLost()
        await self._save(account, fresh)
        account.token = fresh

    async def _exchange(self, token):
        """Trade the renewal key for a new pair. Raises Refused if Twitch does not accept it."""
        app = await asyncio.to_thread(self.vault.app, PLATFORM)
        form = {"client_id": token["client_id"], "grant_type": "refresh_token", "refresh_token": token.get("refresh_token", "")}
        if app.get("client_secret") and app.get("client_id") == token["client_id"]:
            form["client_secret"] = app["client_secret"]
        status, body, _ = await self._http("POST", self.endpoints.auth + "/token", data=form)
        if status == 200 and body.get("access_token"):
            return {**token, **self._pair(body), "refresh_token": body.get("refresh_token") or token.get("refresh_token", "")}
        if status == 429 or status >= 500 or status == 200:
            raise Unreachable()
        raise Refused(status, str(body.get("message") or "").lower())

    def _pair(self, body):
        lifetime = float(body.get("expires_in") or 0)
        return {"access_token": body["access_token"], "refresh_token": body.get("refresh_token") or "",
                "lifetime": lifetime, "expires_at": self.clock() + lifetime, "saved": self.clock()}

    async def _save(self, account, token):
        """The new pair is written to disk before anyone uses it."""
        for wait in (0, .2, 1, 3):
            await asyncio.sleep(wait)
            try:
                await asyncio.to_thread(self.vault.set_token, account.slot, token)
                account.unsaved = False
                return
            except (OSError, ValueError) as exc:
                fault = describe(exc)
        account.unsaved = True
        log.error("Twitch: Die erneuerte Anmeldung konnte nicht gespeichert werden (%s). Ist die Festplatte voll?", fault)

    @staticmethod
    def _refusal_text(exc):
        if "missing client secret" in exc.message:
            return "Deine Twitch-App braucht noch das Geheimnis (Client Secret). Trag es bei den Zugangsdaten ein und verbinde dann neu."
        if "client secret" in exc.message:
            return "Das Geheimnis (Client Secret) stimmt nicht. Kopiere es noch einmal und verbinde dann neu."
        if "client" in exc.message:
            return "Twitch kennt deine Client-ID nicht mehr. Kopiere sie noch einmal und verbinde dann neu."
        return "Twitch hat die Anmeldung beendet. Bitte neu verbinden."

    async def _lost(self, account, text="Twitch hat die Anmeldung beendet. Bitte neu verbinden.", *, keep=False):
        """End of a sign-in: say so once and stop. Never try again and again."""
        if self.accounts.get(account.slot) is account:
            if not keep:
                try:
                    await asyncio.to_thread(self.vault.remove_token, account.slot)
                except (OSError, ValueError) as exc:
                    log.warning("Twitch: Alte Anmeldung konnte nicht gelöscht werden (%s).", describe(exc))
            waiting = account.slot in self.logins
            if not waiting:
                self._show(account.slot, "fehler", text)
            self._drop(account)
            log.warning("Twitch: Anmeldung für %s ist ungültig. Es muss neu verbunden werden.", schema.SLOTS[account.slot][2])
            self._note("fehler", f"{schema.SLOTS[account.slot][2]}: {text}")
            if account.role == "kanal":
                await self._ask_bots()
        raise LoginLost()

    def _note(self, kind, text, persona="", user=""):
        try:
            self.store.log(PLATFORM, kind, text, persona=persona and schema.voice(self.store.settings(), PLATFORM, persona), user=user)
        except sqlite3.Error as exc:
            log.warning("Twitch: Protokoll konnte nicht geschrieben werden (%s).", describe(exc))

    # --- sign-in: connect and disconnect ----------------------------------------------------------
    async def connect(self, slot):
        """Show a code and wait until the person has confirmed it at Twitch. True when connected."""
        if slot not in SLOTS:
            raise schema.InputError("Diese Verbindung gibt es nicht.")
        app = await asyncio.to_thread(self.vault.app, PLATFORM)
        running = self.logins.get(slot)
        if running and self.login_apps.get(slot) != app.get("client_id"):
            running.cancel()
            await asyncio.gather(running, return_exceptions=True)
            running = None
        if not running:  # A second click keeps the code: the person may already have opened the page.
            self.login_apps[slot] = app.get("client_id")
            running = self.logins[slot] = asyncio.create_task(self._sign_in(slot, app))
            running.add_done_callback(lambda task: self.logins.pop(slot, None) if self.logins.get(slot) is task else None)
        try:
            return await asyncio.shield(running)
        except asyncio.CancelledError:
            if running.cancelled():
                return False
            raise

    async def _sign_in(self, slot, app):
        """Result text goes to the website; the account that was connected before stays if this fails."""
        try:
            token = await self._device_flow(slot, app)
            result = await self._accept(slot, token)
        except Unreachable:
            result = "Twitch ist gerade nicht erreichbar. Bitte versuch es gleich noch einmal."
        except Refused as exc:
            result = exc.message
        except Exception as exc:
            log.error("Twitch: Fehler beim Verbinden (%s).", describe(exc))
            result = "Das Verbinden hat nicht geklappt. Bitte versuch es noch einmal."
        self.logins.pop(slot, None)
        if result is None:
            return True
        if slot in self.accounts:
            self._show(slot, "verbunden", result + " Das bisherige Konto bleibt verbunden.")
        else:
            self._show(slot, "fehler", result)
        return False

    async def _device_flow(self, slot, app):
        client_id = app.get("client_id")
        if not client_id:
            raise Refused(0, "Trag zuerst die Client-ID von Twitch ein.")
        scopes = " ".join(scopes_for(role_of(slot)))
        status, body, _ = await self._http("POST", self.endpoints.auth + "/device", data={"client_id": client_id, "scopes": scopes})
        if status >= 500 or status == 429:
            raise Unreachable()
        if status != 200 or not body.get("device_code"):
            raise Refused(status, "Twitch kennt diese Client-ID nicht. Kopiere sie noch einmal aus der Twitch-Konsole.")
        lasts, interval = float(body.get("expires_in") or 1800), float(body.get("interval") or 5)
        deadline = time.monotonic() + lasts
        page = str(body.get("verification_uri") or "")
        if not page.startswith("https://"):
            page = "https://www.twitch.tv/activate"
        self._show(slot, "wartet", details={"user_code": str(body.get("user_code") or ""), "verification_url": page.split("?")[0],
                                            "verification_url_complete": page, "expires": self.clock() + lasts})
        log.info("Twitch: Code für %s wird angezeigt, warte auf die Bestätigung.", schema.SLOTS[slot][2])
        form = {"client_id": client_id, "scopes": scopes, "device_code": body["device_code"],
                "grant_type": "urn:ietf:params:oauth:grant-type:device_code"}
        while True:
            await asyncio.sleep(max(interval, self.timing.poll_floor))
            if time.monotonic() >= deadline:
                raise Refused(0, "Der Code ist abgelaufen. Klick noch einmal auf „Verbinden“, dann bekommst du einen neuen.")
            try:
                status, body, _ = await self._http("POST", self.endpoints.auth + "/token", data=form)
            except Unreachable:
                continue
            message = str(body.get("message") or body.get("error") or "").lower()
            if status == 200 and body.get("access_token"):
                return {**self._pair(body), "client_id": client_id}
            if status == 429 or "slow" in message:
                interval += 5
            elif status < 500 and "pending" not in message:
                if "denied" in message:
                    raise Refused(status, "Bei Twitch wurde die Verbindung abgelehnt. Wenn das ein Versehen war, verbinde noch einmal.")
                raise Refused(status, "Der Code gilt nicht mehr. Klick noch einmal auf „Verbinden“, dann bekommst du einen neuen.")

    async def _accept(self, slot, token):
        """Check who signed in, then switch over. Returns a text if this account cannot be used."""
        role = role_of(slot)
        for attempt in range(4):  # The code is used up now, so a short hiccup must not waste it.
            try:
                facts = await self._validate(token["access_token"])
                break
            except Unreachable:
                if attempt == 3:
                    raise
                await asyncio.sleep(self.timing.retry * (attempt + 1))
        if facts is None:
            return "Twitch hat die Anmeldung gleich wieder beendet. Bitte versuch es noch einmal."
        token.update(user_id=str(facts["user_id"]), login=str(facts.get("login") or ""), scopes=list(facts.get("scopes") or []))
        for other in SLOTS:
            if other != slot and (await asyncio.to_thread(self.vault.token, other)).get("user_id") == token["user_id"]:
                return self._wrong_account(role, role_of(other))
        if not REQUIRED["kanal" if role == "kanal" else "bot"] <= set(token["scopes"]):
            return "Twitch hat nicht alle Rechte gegeben. Verbinde noch einmal und erlaube bei Twitch alles."
        try:
            # Some apps let you sign in and then refuse to renew, hours later. Better to find out now.
            token = await self._exchange(token)
        except Refused as exc:
            return self._refusal_text(exc)
        except Unreachable:
            pass
        token["name"] = await self._display_name(token) or token["login"]
        old = self.accounts.get(slot)
        if old:
            await self._retire(old)
        try:
            await asyncio.to_thread(self.vault.set_token, slot, token)
        except (OSError, ValueError) as exc:
            log.error("Twitch: Anmeldung konnte nicht gespeichert werden (%s).", describe(exc))
            if old:
                self._use(slot, old.token)
            return "Die Anmeldung konnte nicht gespeichert werden. Sag bitte dem Bescheid, der den Server betreut."
        self.logins.pop(slot, None)
        account = self._use(slot, token)
        self._show(slot, "verbunden")
        self._note("verbindung", f"{schema.SLOTS[slot][2]} ist verbunden: {account.name}")
        log.info("Twitch: %s ist verbunden.", schema.SLOTS[slot][2])
        if old and old.user_id != account.user_id:
            await self._revoke(old)
        if role == "kanal":
            await self._ask_bots()
        return None

    @staticmethod
    def _wrong_account(role, other):
        if role == "kanal":
            return (f"Das war das Konto von {persona_name(other)}, nicht dein Kanal. Melde dich bei Twitch ab, "
                    "dann mit deinem eigenen Konto an. Danach verbinde noch einmal.")
        if other == "kanal":
            return (f"Das war dein eigener Kanal. {persona_name(role)} braucht hier ein zweites Twitch-Konto. Melde dich bei Twitch ab, "
                    f"dann mit dem Konto von {persona_name(role)} an. Danach verbinde noch einmal.")
        return (f"Dieses Konto benutzt schon {persona_name(other)}. Das reicht für beide. "
                f"Nur wenn {persona_name(role)} einen eigenen Namen haben soll, brauchst du noch ein Twitch-Konto.")

    async def _display_name(self, token):
        try:
            status, body, _ = await self._http("GET", self.endpoints.api + "/users", params={"id": token["user_id"]},
                                               headers={"Authorization": "Bearer " + token["access_token"], "Client-Id": token["client_id"]})
        except Unreachable:
            return ""
        people = body.get("data") or [] if status == 200 else []
        return str(people[0].get("display_name") or "") if people else ""

    async def disconnect(self, slot):
        """Forget the account. While a code is shown this only takes the code back."""
        if slot not in SLOTS:
            raise schema.InputError("Diese Verbindung gibt es nicht.")
        waiting = self.logins.pop(slot, None)
        if waiting:
            waiting.cancel()
            await asyncio.gather(waiting, return_exceptions=True)
            if slot in self.accounts:
                self._show_account(self.accounts[slot])
                return True
        account = self.accounts.get(slot)
        if account:
            await self._retire(account)
        await asyncio.to_thread(self.vault.remove_token, slot)
        self._show(slot, "getrennt", forget=True)
        if account:
            log.info("Twitch: %s ist getrennt.", schema.SLOTS[slot][2])
            await self._revoke(account)
            if account.role == "kanal":
                await self._ask_bots()
        return True

    async def _revoke(self, account):
        """Tell Twitch too. Our own copy is already gone, so a failure here does no harm."""
        try:
            await self._http("POST", self.endpoints.auth + "/revoke",
                             data={"client_id": account.token["client_id"], "token": account.token["access_token"]})
        except Unreachable:
            pass

    # --- are the bots moderators? --------------------------------------------------------------------
    async def _ask_bots(self):
        """After the channel account changed."""
        for bot in self._bots().values():
            await self._ask_moderator(bot, show=True)

    async def _ask_moderator(self, account, show=False):
        channel = self.accounts.get(CHANNEL)
        if not channel:
            account.moderator = False
            account.hint = f"Verbinde auch deinen eigenen Kanal. Vorher kann {persona_name(account.role)} nichts schreiben."
            if show:
                self._show_account(account)
            return
        found, cursor = False, ""
        for _ in range(20):
            params = {"user_id": account.user_id, "first": "100", **({"after": cursor} if cursor else {})}
            try:
                status, body = await self._helix(account, "GET", "moderation/channels", params=params)
            except (Unreachable, LoginLost):
                return
            if status != 200:
                break
            found = any(str(entry.get("broadcaster_id")) == channel.user_id for entry in body.get("data") or [])
            cursor = (body.get("pagination") or {}).get("cursor")
            if found or not cursor:
                break
        self._set_moderator(account, found, show)

    def _set_moderator(self, account, on, show=True):
        account.moderator = on
        account.hint = "" if on else (f"Damit {persona_name(account.role)} auch Pausen geben kann: "
                                      f"Schreib /mod {account.token.get('login', '')} in deinen Twitch-Chat.")
        if show:
            self._show_account(account)

    # --- reading ------------------------------------------------------------------------------------------
    async def _read(self, account):
        await account.ready.wait()
        failures = 0
        while True:
            began, refused = time.monotonic(), False
            try:
                if account.token.get("expires_at", 0) - self.clock() < 60:  # Subscribing must not wait for a renewal.
                    await self._check(account)
                await self._listen(account)
            except (SocketLost, Unreachable):
                pass
            except Refused as exc:
                log.warning("Twitch: Der Chat darf gerade nicht gelesen werden (Antwort %s).", exc.status)
                self._problem(account, "refused", "Twitch lässt den Bot deinen Chat gerade nicht lesen. Bitte verbinde neu. "
                              "Wenn das nicht hilft: Prüfe bei Twitch, ob dein Kanal gesperrt ist.")
                refused = True
            finally:
                if self.reading is account:
                    self.reading = None
            if refused:
                await asyncio.sleep(self.timing.refused)
                continue
            if time.monotonic() - began > 60:
                failures = 0
            wait = self._pause(failures)
            failures += 1
            log.info("Twitch: Verbindung zum Chat unterbrochen. Neuer Versuch in %.0f Sekunden.", wait)
            if failures >= 3:
                self._problem(account, "chat", NO_ANSWER)
            await asyncio.sleep(wait)

    async def _open(self, url):
        """-> (socket, session of the welcome message)"""
        socket = None
        try:
            async with asyncio.timeout(self.timing.welcome):
                # No heartbeat: Twitch allows nothing but answers to its own pings.
                socket = await self.session.ws_connect(url, autoping=True, heartbeat=None, timeout=aiohttp.ClientWSTimeout(ws_close=1))
                while True:
                    frame = self._frame(await socket.receive())
                    if frame and frame[0] == "session_welcome":
                        return socket, (frame[2].get("session") or {})
        except (aiohttp.ClientError, TimeoutError, OSError, SocketLost):
            await self._close(socket)
            raise SocketLost() from None
        except BaseException:
            await self._close(socket)
            raise

    @staticmethod
    async def _close(socket):
        if socket and not socket.closed:
            try:
                await asyncio.wait_for(socket.close(), 2)
            except (aiohttp.ClientError, TimeoutError, OSError):
                pass

    @staticmethod
    def _frame(message):
        """-> (type, metadata, payload), None for something unreadable. Raises SocketLost at the end."""
        if message.type is aiohttp.WSMsgType.TEXT:
            try:
                data = json.loads(message.data)
                return data["metadata"]["message_type"], data["metadata"], data.get("payload") or {}
            except (ValueError, KeyError, TypeError):
                return None
        if message.type in (aiohttp.WSMsgType.CLOSE, aiohttp.WSMsgType.CLOSING, aiohttp.WSMsgType.CLOSED, aiohttp.WSMsgType.ERROR):
            raise SocketLost()
        return None

    async def _listen(self, account):
        """Read until the connection is lost. Changes to a new address when Twitch asks for it."""
        url = self.endpoints.chat
        socket, session = await self._open(f"{url}{'&' if '?' in url else '?'}keepalive_timeout_seconds={self.timing.keepalive}")
        setup = asyncio.create_task(self._subscribe(account, session.get("id", "")))
        successor, handover_until, receiving, leftovers = None, 0.0, None, set()
        try:
            silence = float(session.get("keepalive_timeout_seconds") or self.timing.keepalive) + self.timing.grace
            last = time.monotonic()
            while True:
                receiving = receiving or (asyncio.create_task(socket.receive()) if socket else None)
                until = handover_until if successor else last + silence
                waiting = {task for task in (receiving, successor, None if setup.done() else setup) if task}
                await asyncio.wait(waiting, timeout=max(0, until - time.monotonic()), return_when=asyncio.FIRST_COMPLETED)
                if setup.done() and not setup.cancelled() and setup.exception():
                    raise setup.exception()
                if successor and successor.done():
                    new_socket, session = successor.result()  # SocketLost leads to a completely new connection.
                    successor = None
                    if socket:  # Events that were already on their way must not get lost.
                        task = asyncio.create_task(self._drain(account, socket, receiving))
                        leftovers.add(task)
                        task.add_done_callback(leftovers.discard)
                    socket, receiving, last = new_socket, None, time.monotonic()
                    silence = float(session.get("keepalive_timeout_seconds") or silence - self.timing.grace) + self.timing.grace
                    log.info("Twitch: Verbindung zum Chat wurde ohne Unterbrechung gewechselt.")
                    continue
                if receiving and receiving.done():
                    message, receiving = receiving.result(), None
                    try:
                        frame = self._frame(message)
                    except SocketLost:
                        if not successor:
                            raise
                        await self._close(socket)
                        socket = None  # The new connection is already on its way.
                        continue
                    last = time.monotonic()
                    if frame and frame[0] == "session_reconnect":
                        target = (frame[2].get("session") or {}).get("reconnect_url")
                        if target and not successor:
                            successor = asyncio.create_task(self._open(target))
                            handover_until = time.monotonic() + self.timing.handover
                    elif frame:
                        await self._handle(account, *frame)
                elif time.monotonic() >= until:
                    raise SocketLost()
        finally:
            tasks = [task for task in (setup, successor, receiving, *leftovers) if task]
            for task in tasks:
                task.cancel()
            results = await asyncio.gather(*tasks, return_exceptions=True)
            for result in results:
                if isinstance(result, tuple):  # A new connection that nobody took over.
                    await self._close(result[0])
            await self._close(socket)

    async def _drain(self, account, socket, receiving):
        try:
            async with asyncio.timeout(self.timing.grace):
                while True:
                    message = await (receiving or socket.receive())
                    receiving = None
                    frame = self._frame(message)
                    if frame and frame[0] == "notification":
                        await self._handle(account, *frame)
        except (SocketLost, TimeoutError):
            pass
        finally:
            if receiving:
                receiving.cancel()
            await self._close(socket)

    def _subscriptions(self, account):
        me = account.user_id
        return [
            ("channel.moderate", "2", {"broadcaster_user_id": me, "moderator_user_id": me}),
            ("stream.online", "1", {"broadcaster_user_id": me}),
            ("stream.offline", "1", {"broadcaster_user_id": me}),
            ("channel.update", "2", {"broadcaster_user_id": me}),
        ]

    async def _subscribe(self, account, session_id):
        """The chat first, Twitch waits only ten seconds. Everything else is a bonus and may fail."""
        me = account.user_id
        status = await self._subscribe_one(account, session_id, "channel.chat.message", "1", {"broadcaster_user_id": me, "user_id": me})
        if status in (401, 403):
            raise Refused(status, "")
        if status not in (202, 409):
            raise SocketLost()
        self.reading = account
        self._problem(account, "chat")
        self._problem(account, "refused")
        log.info("Twitch: Der Chat wird gelesen.")
        open_items = self._subscriptions(account)
        for attempt in range(6):
            failed = []
            for item in open_items:
                try:
                    status = await self._subscribe_one(account, session_id, *item)
                except Unreachable:
                    status = 0
                if status not in (202, 409):
                    failed.append(item)
                    log.warning("Twitch: Meldungen für %s sind gerade nicht möglich (Antwort %s). Der Chat läuft trotzdem.", item[0], status)
            if attempt == 0:  # Events from the time without a connection are not sent again.
                try:
                    await self._look_at_stream(account)
                except Unreachable:
                    pass
            open_items = failed
            if not open_items:
                return
            await asyncio.sleep(self.timing.stream_live * 2 ** attempt)

    async def _subscribe_one(self, account, session_id, kind, version, condition):
        status, _ = await self._helix(account, "POST", "eventsub/subscriptions", body={
            "type": kind, "version": version, "condition": condition, "transport": {"method": "websocket", "session_id": session_id}})
        return status

    async def _handle(self, account, kind, meta, payload):
        if kind == "revocation":
            await self._revoked(account, payload.get("subscription") or {})
            return
        if kind != "notification" or not self.seen.add(meta.get("message_id") or object()):
            return
        event, topic = payload.get("event") or {}, meta.get("subscription_type") or (payload.get("subscription") or {}).get("type")
        try:
            if topic == "channel.chat.message":
                await self._chat(event, meta)
            elif topic == "channel.moderate":
                await self._moderated(event, meta)
            elif topic == "stream.online" and event.get("type", "live") == "live":
                self.live_event = time.monotonic()
                self.stream = StreamInfo(True, self.stream.title, self.stream.game, 0, timestamp(event.get("started_at")) or self.clock(), account.name)
            elif topic == "stream.offline":
                self.live_event = time.monotonic()
                self.stream = StreamInfo(False, self.stream.title, self.stream.game, channel=account.name)
            elif topic == "channel.update":
                self.title_event = time.monotonic()
                self.stream.title = str(event.get("title") or "")
                self.stream.game = str(event.get("category_name") or "")
        except Exception as exc:  # One strange event must not end the connection.
            log.error("Twitch: Eine Meldung konnte nicht verarbeitet werden (%s).", describe(exc))

    async def _revoked(self, account, subscription):
        kind, status = subscription.get("type"), subscription.get("status")
        log.warning("Twitch: Meldungen für %s wurden beendet (%s).", kind, status)
        if status in ("authorization_revoked", "user_removed"):
            if await self._validate(account.token["access_token"]) is None:
                await self._renew(account, account.token["access_token"])
            raise SocketLost()  # Subscribe again with the access that is valid now.
        if kind == "channel.chat.message":
            raise SocketLost()

    # --- events ------------------------------------------------------------------------------------------------
    async def _tell(self, callback, *values):
        if callback:
            result = callback(*values)
            if inspect.isawaitable(result):
                await result

    def _bots(self):
        return {account.user_id: account for account in self.accounts.values() if account.role != "kanal"}

    async def _chat(self, event, meta):
        channel = str(event.get("broadcaster_user_id") or "")
        source = event.get("source_broadcaster_user_id")
        if source and str(source) != channel:  # Shared chat: this was written in someone else's channel.
            return
        identity, writer = str(event.get("message_id") or ""), str(event.get("chatter_user_id") or "")
        if not writer or not self.seen.add(("chat", identity)):
            return
        text, bots, level = plain_text(event), self._bots(), level_of(event)
        if writer in bots and bots[writer].moderator != (level == "mod"):
            self._set_moderator(bots[writer], level == "mod")
        self.in_flight = {key: until for key, until in self.in_flight.items() if until > time.monotonic()}
        own = writer in bots or identity in self.sent_ids or (writer == channel and self._compare(text) in self.in_flight)
        for bot in bots.values():  # "@KontoVonJarvis" means Jarvis, whatever the account is called.
            for name in {bot.token.get("login"), bot.token.get("name")} - {None, ""}:
                text = re.sub("@" + re.escape(name) + r"(?!\w)", "@" + persona_name(bot.role), text, flags=re.IGNORECASE)
        fragments = (event.get("message") or {}).get("fragments") or []
        await self._tell(self.on_message, ChatMessage(
            PLATFORM, identity, writer, str(event.get("chatter_user_name") or event.get("chatter_user_login") or ""), text, level,
            login=str(event.get("chatter_user_login") or "").lower(), own_bot=own,
            emotes=sum(1 for part in fragments if isinstance(part, dict) and part.get("type") in ("emote", "gif")),
            created=timestamp(meta.get("message_timestamp")) or self.clock()))

    async def _moderated(self, event, meta):
        """What human moderators did. Our own actions come back here too and are skipped."""
        action = event.get("action")
        about = event.get(action) if isinstance(event.get(action), dict) else {}
        person, name = str(about.get("user_id") or ""), str(about.get("user_name") or about.get("user_login") or "")
        if action in ("mod", "unmod"):
            if person in self._bots():
                self._set_moderator(self._bots()[person], action == "mod")
            return
        kind = {"timeout": "pause", "ban": "ban", "untimeout": "frei", "unban": "frei"}.get(action)
        if not kind or not person or self._was_us(kind, person):
            return
        who, reason = str(event.get("moderator_user_name") or "Moderator"), str(about.get("reason") or "")
        if kind == "pause":
            seconds = round(timestamp(about.get("expires_at")) - (timestamp(meta.get("message_timestamp")) or self.clock()))
            if seconds > 0:
                await self._tell(self.on_pause_seen, PLATFORM, person, name, min(seconds, schema.MAX_TIMEOUT), reason, who)
        elif kind == "ban":  # No seconds: a ban without an end.
            self._note("bann", f"{name} wurde auf Twitch gesperrt ({who}).{f' Grund: {reason}' if reason else ''}", "ultron", name)
            await self._tell(self.on_pause_seen, PLATFORM, person, name, 0, reason, who)
        else:
            await self._tell(self.on_unpause_seen, PLATFORM, person, name)

    def _expect(self, kind, person):
        now = time.monotonic()
        self.expected = {key: times for key, times in self.expected.items() if times and now - times[-1] < 60}
        self.expected.setdefault((kind, person), []).append(now)

    def _unexpect(self, kind, person):
        if self.expected.get((kind, person)):
            self.expected[(kind, person)].pop()

    def _was_us(self, kind, person):
        times = self.expected.get((kind, person)) or []
        while times:
            if time.monotonic() - times.pop(0) < 60:
                return True
        return False

    # --- stream information ----------------------------------------------------------------------------------------
    async def _watch_stream(self, account):
        await account.ready.wait()
        while True:
            try:
                await self._look_at_stream(account)
            except Unreachable:
                pass
            await asyncio.sleep(self.timing.stream_live if self.stream.live else self.timing.stream_off)

    async def _look_at_stream(self, account):
        """Repairs whatever was missed and brings the number of viewers."""
        status, body = await self._helix(account, "GET", "streams", params={"user_id": account.user_id})
        if status != 200 or self.accounts.get(account.slot) is not account:
            return
        now = next((entry for entry in body.get("data") or [] if entry.get("type", "live") == "live"), None)
        if now and (self.stream.live or not self._fresh(self.live_event)):
            self.stream = StreamInfo(True, *self._title(now), int(now.get("viewer_count") or 0), timestamp(now.get("started_at")), account.name)
            return
        status, body = await self._helix(account, "GET", "channels", params={"broadcaster_id": account.user_id})
        facts = (body.get("data") or [{}])[0] if status == 200 else {}
        if self.accounts.get(account.slot) is not account:
            return
        still = self.stream.live and self._fresh(self.live_event)  # An event may have arrived while we were asking.
        self.stream = StreamInfo(still, *self._title(facts), self.stream.viewers if still else 0, self.stream.started if still else 0.0, account.name)

    def _fresh(self, moment):
        """Answers of Twitch lag a few minutes behind the live events, so a fresh event wins."""
        return time.monotonic() - moment < self.timing.stream_trust

    def _title(self, facts):
        if self._fresh(self.title_event):
            return self.stream.title, self.stream.game
        return str(facts.get("title") or self.stream.title), str(facts.get("game_name") or self.stream.game)

    # --- doing ----------------------------------------------------------------------------------------------------------
    async def perform(self, action: Action) -> bool:
        """True when it really worked. Otherwise `last_error` says why; read it before the next await."""
        worked, self.last_error = await self._attempt(action)
        return worked

    @property
    def _channel(self):
        """The streamer's own account. It can disappear at any moment, for example by a click on "Trennen"."""
        account = self.accounts.get(CHANNEL)
        if not account:
            raise LoginLost()
        return account

    async def _attempt(self, action):
        if CHANNEL not in self.accounts:
            return False, "Dein Twitch-Kanal ist nicht verbunden."
        try:
            if action.kind == "say":
                return await self._say(action)
            if action.kind == "delete":
                return await self._delete(action)
            if action.kind in ("pause", "unpause", "ban", "unban"):
                return await self._moderate(action)
            if action.kind == "shoutout":
                return await self._shoutout(action)
        except LoginLost:
            return False, "Die Anmeldung bei Twitch gilt nicht mehr. Bitte neu verbinden."
        except Unreachable:
            return False, "Twitch antwortet gerade nicht."
        return False, "Das kann Twitch nicht."

    def _speakers(self, persona, on):
        """Own account first, then the other bot, then the channel itself. A bot that is switched off here does not lend his account either:
        his name would stand in front of the message."""
        now = time.monotonic()
        order = [f"twitch:{one}" for one in (persona, *(other for other in schema.PERSONAS if other != persona)) if on[one]]
        return [a for a in map(self.accounts.get, order) if a and a.muted_until < now] + [self._channel]

    async def _say(self, action):
        text = action.text.strip()
        if not text:
            return False, "Die Nachricht ist leer."
        settings, problem = self.store.settings(), ""
        show = settings["namen_zeigen"]
        for account in self._speakers(action.persona, settings["bots"][PLATFORM]):
            line = text
            if show == "immer" or (show == "auto" and account.role != action.persona):
                line = f"{persona_name(action.persona)}: {text}"
            try:
                worked, problem, elsewhere = await self._send(account, shorten(line, schema.CHAT_LIMIT[PLATFORM]), action)
            except LoginLost:
                worked, problem, elsewhere = False, "Die Anmeldung bei Twitch gilt nicht mehr. Bitte neu verbinden.", True
            if worked and account.muted_until:
                account.muted_until = 0
                self._problem(account, "muted")
            if worked or not elsewhere:
                break
            if account.role != "kanal":  # Do not run into the same wall with every single message.
                account.muted_until = time.monotonic() + self.timing.mute
                self._problem(account, "muted", f"{problem}. So lange schreibt ein anderes Konto.")
        if not worked:
            log.warning("Twitch: Eine Nachricht kam nicht im Chat an.")
        return worked, problem

    async def _send(self, account, text, action):
        """-> (worked, reason, whether another account might succeed)"""
        body = {"broadcaster_id": self._channel.user_id, "sender_id": account.user_id, "message": text}
        if action.reply_to:
            body["reply_parent_message_id"] = action.reply_to
        for _ in range(3):
            if not await self._turn(account):
                return False, "Gerade sind zu viele Nachrichten auf einmal unterwegs", False
            if not schema.may_say(self.store.settings(), PLATFORM, action):
                return False, f"{persona_name(action.persona)} wurde inzwischen ausgeschaltet.", False
            marker = self._compare(body["message"])
            self.in_flight[marker] = time.monotonic() + 60
            try:
                status, data = await self._helix(account, "POST", "chat/messages", body=body, repeat=False)
                answer = (data.get("data") or [{}])[0] if status == 200 else {}
                if answer.get("message_id"):
                    self.sent_ids.add(str(answer["message_id"]))
            finally:
                self.in_flight[marker] = time.monotonic() + 10
            if answer.get("is_sent"):
                return True, "", False
            if status != 200:
                if status == 400 and "reply_parent_message_id" in body:  # The message was deleted meanwhile.
                    del body["reply_parent_message_id"]
                    continue
                return False, "Twitch hat die Nachricht nicht angenommen", status in (401, 403)
            code = str((answer.get("drop_reason") or {}).get("code") or "")
            if code == "msg_duplicate" and not body["message"].endswith(INVISIBLE):
                body["message"] = shorten(text, schema.CHAT_LIMIT[PLATFORM] - len(INVISIBLE)) + INVISIBLE
                continue
            return False, DROPPED.get(code, "Twitch hat die Nachricht nicht angezeigt"), code in ONLY_THIS_ACCOUNT
        return False, "Twitch hat die Nachricht nicht angezeigt", False

    @staticmethod
    def _compare(text):
        return " ".join(text.replace("\U000e0000", "").split())

    async def _turn(self, account):
        """Stay below Twitch's limits: whoever writes too much is ignored for an hour. False if it takes too long."""
        limit, gap = (90, .05) if account.moderator else (18, self.timing.say_gap)
        asked = time.monotonic()
        async with account.gate:
            while True:
                now = time.monotonic()
                while account.written and now - account.written[0] > self.timing.say_window:
                    account.written.popleft()
                wait = gap - (now - account.written[-1]) if account.written else 0
                if len(account.written) >= limit:
                    wait = max(wait, self.timing.say_window - (now - account.written[0]))
                if now + max(wait, 0) - asked > self.timing.say_wait:
                    return False
                if wait <= 0:
                    account.written.append(now)
                    return True
                await asyncio.sleep(wait)

    async def _person(self, action):
        """The website may only know a name. Twitch wants the number behind it."""
        if action.user_id:
            return action.user_id
        login = action.user_name.lstrip("@").strip().lower()
        if re.fullmatch(r"[a-z0-9_]{1,25}", login):
            status, body = await self._helix(self._channel, "GET", "users", params={"login": login})
            people = body.get("data") or [] if status == 200 else []
            if people:
                action.user_id = str(people[0]["id"])
        return action.user_id

    async def _moderate(self, action):
        person = await self._person(action)
        if not person:
            return False, f"„{action.user_name}“ gibt es auf Twitch nicht. Prüfe bitte den Namen."
        if action.kind in ("pause", "ban"):
            data = {"user_id": person, "reason": shorten(action.reason, 500)}
            if action.kind == "pause":  # Without a duration this would be a ban for ever.
                data["duration"] = max(1, min(int(action.seconds), schema.MAX_TIMEOUT))
            return await self._as_moderator(action.persona, "POST", "moderation/bans", action.kind, person,
                                            body={"data": data}, fine="already banned" if action.kind == "ban" else "")
        return await self._as_moderator(action.persona, "DELETE", "moderation/bans", "frei", person,
                                        params={"user_id": person}, fine="not banned")

    async def _delete(self, action):
        if not action.message_id:  # Without a number Twitch would empty the whole chat.
            return False, "Diese Nachricht kenne ich nicht mehr."
        return await self._as_moderator(action.persona, "DELETE", "moderation/chat", "", "", params={"message_id": action.message_id}, gone=True)

    async def _as_moderator(self, persona, method, path, kind, person, *, params=None, body=None, fine="", gone=False):
        """With the account of the persona if it is a moderator, otherwise with the channel account."""
        channel = self._channel
        own, problem = self.accounts.get(f"twitch:{persona}"), ""
        for account in [own, channel] if own and own.moderator else [channel]:
            if kind:
                self._expect(kind, person)
            worked, status = False, 0
            try:
                status, data = await self._helix(account, method, path, body=body, params={
                    "broadcaster_id": channel.user_id, "moderator_id": account.user_id, **(params or {})})
                message = str(data.get("message") or "").lower()
                worked = status in (200, 204) or bool(fine and fine in message) or (gone and status == 404)
            except LoginLost:
                if account is channel:
                    raise
                continue
            finally:
                if kind and status not in (200, 204):  # Then Twitch reports nothing that belongs to us.
                    self._unexpect(kind, person)
            if worked:
                return True, ""
            if account is not channel and status in (401, 403):
                self._set_moderator(account, False)
                continue
            if "already banned" in message:
                problem = "Diese Person ist schon ganz gesperrt."
            elif status == 400 and kind in ("pause", "ban"):
                problem = "Twitch erlaubt das bei dieser Person nicht. Moderatoren und du selbst können keine Pause bekommen."
            elif status == 400 and gone:
                problem = "Twitch erlaubt das Löschen bei dieser Person nicht."
            else:
                problem = "Twitch hat das abgelehnt."
            log.warning("Twitch: %s wurde abgelehnt (Antwort %s).", {"pause": "Eine Pause", "ban": "Ein Bann", "frei": "Eine Freigabe"}.get(kind, "Löschen"), status)
            break
        return False, problem or "Twitch hat das abgelehnt."

    async def _shoutout(self, action):
        """The box Twitch itself shows. Only while live and not too often, so a refusal is normal."""
        person, channel = await self._person(action), self._channel
        if not person:
            return False, f"„{action.user_name}“ gibt es auf Twitch nicht. Prüfe bitte den Namen."
        status, _ = await self._helix(channel, "POST", "chat/shoutouts", patient=False, params={
            "from_broadcaster_id": channel.user_id, "to_broadcaster_id": person, "moderator_id": channel.user_id})
        if status == 204:
            return True, ""
        return False, "Twitch zeigt die Empfehlung nur, wenn du live bist, und nur alle zwei Minuten."
