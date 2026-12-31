"""YouTube live chat: finds the running stream, reads the chat, writes, gives pauses.

Only outgoing connections, no address of our own is needed. The streamer signs in with
a code (Google's sign-in for TVs). One account is enough: Jarvis and Ultron then write
from the streamer's channel with their name in front.

YouTube allows a limited number of units per day. `Budget` counts them and decides how
often we look into the chat, so that a stream of six hours always fits into one day.
Never print or store access tokens, app keys or chat texts here.
"""
from __future__ import annotations

import asyncio
import codecs
import inspect
import json
import logging
import math
import re
import sqlite3
from collections import deque
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from email.utils import parsedate_to_datetime
from zoneinfo import ZoneInfo

import aiohttp

from . import schema
from .core import Action, ChatMessage, StreamInfo

log = logging.getLogger("chatbot.youtube")

API = "https://youtube.googleapis.com/youtube/v3"
AUTH = "https://oauth2.googleapis.com"
SCOPE = "https://www.googleapis.com/auth/youtube"
DEVICE_GRANT = "urn:ietf:params:oauth:grant-type:device_code"
KANAL, JARVIS, ULTRON = "youtube:kanal", "youtube:jarvis", "youtube:ultron"
SLOTS = (KANAL, JARVIS, ULTRON)

# Units per request (YouTube's own price list). Every try counts, also a failed one.
LOOK, CHEAP, WRITE, REMOVE, BAN = 5, 1, 20, 20, 200
QUOTA = 10_000
PLAN = 6 * 3600                # this much live time per day must always be possible
TAIL = 3600                    # always leave enough for one more hour, so the end comes softly
FASTEST, SLOWEST = 5, 90       # seconds between two looks into the chat
KEEP_LAST, KEEP_PLAN = 0.10, 0.20  # share kept for writing: always / expected during the planned time
# Below this share of the day's units these things stop. Pauses given by hand never stop early.
FLOOR_READ, FLOOR_AUTO_PAUSE, FLOOR_SAY = 0.08, 0.06, 0.04
AUTO_HOUR = 0.15               # answers and automatic punishments per hour; a flood must not use up the whole day
SLOW_ON, SLOW_OFF = 35, 28     # when to tell the person that reading got slower

SEARCH_EVERY, DETAILS_EVERY = 90, 120
PLANNED_EVERY = 600            # seconds between two looks at planned streams, for the messages in Discord
CATCH_UP = 90                  # messages from just before we found the stream still count
TOO_OLD = 600                  # after a long interruption nobody waits for an answer any more
LONGEST_PAUSE, SHORTEST_PAUSE = 24 * 3600, 10
CHAT_LIMIT = schema.CHAT_LIMIT["youtube"]
SEND_MOST, SEND_WINDOW = 10, 30  # YouTube accepts 11 messages in 30 seconds
KEEP_DAYS = 30                 # YouTube's rules: names and messages may be kept this long
PACIFIC, LOCAL = ZoneInfo("America/Los_Angeles"), ZoneInfo("Europe/Berlin")
WEEKDAYS = ("Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag")
CATEGORIES = {"1": "Film", "2": "Autos", "10": "Musik", "15": "Tiere", "17": "Sport", "19": "Reisen", "20": "Gaming",
              "22": "Menschen und Blogs", "23": "Comedy", "24": "Unterhaltung", "25": "Nachrichten",
              "26": "Tipps und Style", "27": "Bildung", "28": "Wissenschaft und Technik", "29": "Soziales Engagement"}

QUICK = aiohttp.ClientTimeout(total=25)
# YouTube closes such a stream after about 10 seconds and promises 30 at most.
OPEN = aiohttp.ClientTimeout(total=300, sock_connect=10, sock_read=35)

QUOTA_REASONS = ("quotaExceeded", "dailyLimitExceeded")
RATE_REASONS = ("rateLimitExceeded", "userRateLimitExceeded", "userRequestsExceedRateLimit")
OVER_REASONS = ("liveChatEnded", "liveChatNotFound", "liveChatDisabled")
API_OFF = ("Im Google-Projekt ist YouTube noch nicht eingeschaltet. Öffne dort „YouTube Data API v3“ und klick auf "
           "„Aktivieren“ (Enable). Danach geht es hier von selbst weiter.")
NO_CHANNEL = "Dieses Google-Konto hat noch keinen YouTube-Kanal. Leg zuerst einen Kanal an und verbinde dann noch einmal."
NO_CONSENT = "Bei Google fehlte die Erlaubnis für YouTube. Bitte neu verbinden und dort alles erlauben."
# reason -> (text for the person, seconds until the next try)
TROUBLE = {
    "accessNotConfigured": (API_OFF, 60), "SERVICE_DISABLED": (API_OFF, 60),
    "youtubeSignupRequired": (NO_CHANNEL, 1800), "authenticatedUserNotChannel": (NO_CHANNEL, 1800),
    "liveStreamingNotEnabled": ("Dein Kanal darf noch nicht live streamen. Schalte das auf youtube.com/features frei.", 600),
    "insufficientLivePermissions": (NO_CONSENT, 1800), "insufficientPermissions": (NO_CONSENT, 1800),
    "ACCESS_TOKEN_SCOPE_INSUFFICIENT": (NO_CONSENT, 1800),
    "authenticatedUserAccountSuspended": ("YouTube hat dieses Konto gesperrt.", 1800),
    "channelSuspended": ("YouTube hat dieses Konto gesperrt.", 1800),
    "authenticatedUserAccountClosed": ("Dieses YouTube-Konto gibt es nicht mehr.", 1800),
    "channelClosed": ("Dieses YouTube-Konto gibt es nicht mehr.", 1800),
    "unsupportedSupervisedAccount": ("Dieses Google-Konto darf YouTube nicht so benutzen. Nimm bitte ein eigenes Konto.", 1800),
}
WRONG_APP = ("Google nimmt die Zugangsdaten nicht an. Prüf Client-ID und Clientschlüssel. "
             "Bei Google muss als Typ „TVs and Limited Input devices“ stehen.")
WRONG_PERSON = "Dieses Google-Konto darf sich hier nicht anmelden. Nimm das Konto, mit dem du das Google-Projekt angelegt hast."
LOGIN_ERRORS = {
    "access_denied": "Bei Google wurde abgebrochen. Versuch es einfach noch einmal.",
    "expired_token": "Der Code ist abgelaufen. Klick noch einmal auf „Verbinden“.",
    "invalid_grant": "Der Code ist abgelaufen. Klick noch einmal auf „Verbinden“.",
    "invalid_client": WRONG_APP, "unauthorized_client": WRONG_APP, "deleted_client": WRONG_APP, "invalid_scope": WRONG_APP,
    "org_internal": WRONG_PERSON, "client_user_mismatch": WRONG_PERSON,
    "admin_policy_enforced": "Dieses Google-Konto gehört zu einer Firma oder Schule und erlaubt das nicht. Nimm bitte ein eigenes Konto.",
    "rate_limit_exceeded": "Das waren zu viele Versuche. Bitte warte ein paar Minuten.",
}
NOT_LIVE = "Auf YouTube läuft gerade kein Stream. Ohne Stream gibt es dort keinen Chat."
UNKNOWN_BAN = ("Diese Sperre kommt nicht von mir. Öffne YouTube Studio, dann „Einstellungen“ und „Community-Moderation“. "
               "Dort kannst du die Person wieder freigeben.")


def plain(reason):
    """YouTube writes liveChatEnded in one place and LIVE_CHAT_ENDED in another."""
    return re.sub(r"[^a-z]", "", str(reason).lower())


class YouTubeError(Exception):
    """YouTube said no. Holds only the reasons, never an address or a text from the answer."""

    def __init__(self, status, reasons=()):
        self.status, self.reasons = status, tuple(r for r in reasons if r)
        super().__init__(f"{status} {self.reasons[0] if self.reasons else 'ohne Grund'}")
        self.known = {plain(r) for r in self.reasons}

    def has(self, *reasons):
        return any(plain(r) in self.known for r in reasons)

    @classmethod
    def read(cls, status, data):
        """The chat stream wraps errors in a list, every other address does not."""
        if isinstance(data, list):
            data = data[0] if data else {}
        error = data.get("error") if isinstance(data, dict) else None
        if not isinstance(error, dict):
            return cls(status)
        entries = [e for key in ("errors", "details") for e in (error.get(key) or []) if isinstance(e, dict)]
        reasons = [str(e["reason"])[:60] for e in entries if e.get("reason")] + [str(error.get("status") or "")[:60]]
        if any("PerDay" in str((e.get("metadata") or {}).get("quota_limit", "")) for e in entries):
            reasons.insert(0, "quotaExceeded")
        return cls(status, reasons)


class Offline(Exception):
    """No answer from Google. Try again later."""


class LoginDead(Exception):
    """This sign-in no longer works; the person was already told."""


class LoginRefused(Exception):
    """Connecting did not work. The text is for the person."""


class Budget:
    """The units of one day. YouTube's day starts at midnight in California."""

    def __init__(self, store, clock):
        self.store, self.clock = store, clock
        stored = store.meta("youtube_verbrauch")
        self.day = stored if isinstance(stored, dict) and stored.get("tag") else {}
        self.next_reset, self.automatic = 0, deque()
        self.roll()

    def roll(self):
        now = self.clock()
        if self.day and now < self.next_reset and now >= self.next_reset - 25 * 3600:
            return
        here = datetime.fromtimestamp(now, PACIFIC)
        morning = here.date() + timedelta(days=1)
        self.next_reset = datetime(morning.year, morning.month, morning.day, tzinfo=PACIFIC).timestamp()
        tag = here.date().isoformat()
        if self.day.get("tag") != tag:
            # "ganz": we counted from the first minute, so the number can be trusted (see exhausted).
            self.day = {"tag": tag, "benutzt": 0, "geschrieben": 0, "live": 0, "leer": False, "ganz": bool(self.day), "grenze": self.day.get("grenze", 0)}
            self.save()

    def save(self):
        self.store.set_meta("youtube_verbrauch", self.day)

    def limit(self):
        value = self.store.meta("youtube_kontingent", QUOTA)
        return int(value) if type(value) in (int, float) and 1000 <= value <= 100_000_000 else QUOTA

    def left(self):
        self.roll()
        return 0 if self.day["leer"] else max(0, self.limit() - self.day["benutzt"])

    def allows(self, cost, floor=0.0):
        return self.left() - cost >= self.limit() * floor

    def flooded(self, action, cost):
        """Too many answers and automatic punishments within one hour? What a person orders never counts."""
        now = self.clock()
        while self.automatic and now - self.automatic[0][0] > 3600:
            self.automatic.popleft()
        if action.actor not in {"", "Automatik"}:
            return False
        if sum(entry[1] for entry in self.automatic) + cost > self.limit() * AUTO_HOUR:
            return True
        self.automatic.append((now, cost))
        return False

    def spend(self, cost, writing=False):
        self.roll()
        self.day["benutzt"] += cost
        if writing:
            self.day["geschrieben"] = self.day.get("geschrieben", 0) + cost
        if self.day["grenze"] and self.day["benutzt"] > self.day["grenze"] * 1.1:
            self.day["grenze"] = 0
        self.save()

    def watched(self, seconds):
        self.roll()
        self.day["live"] = round(self.day["live"] + seconds, 1)

    def exhausted(self):
        """YouTube says the day is used up. If that is earlier than we counted, plan more carefully from now on."""
        self.roll()
        limit = self.limit()
        if self.day["ganz"] and self.day["benutzt"] < limit * 0.9:
            self.day["grenze"] = max(limit // 2, self.day["benutzt"])
        self.day["leer"] = True
        self.save()

    def pace(self):
        """Seconds between two looks into the chat. None: stop reading for today, keep the rest for writing.

        Everything that is not needed for writing is spread evenly over the time still planned.
        Every call plans anew with what was really used, so a lot of writing slows reading down
        gently instead of ending it.
        """
        self.roll()
        limit = self.limit()
        if not self.allows(LOOK, FLOOR_READ):
            return None
        until_reset = max(60, self.next_reset - self.clock())
        planned = min(until_reset, max(0, PLAN - self.day["live"]))
        ahead = min(until_reset, planned + TAIL)
        # Units for writing per second: what we expect at first, later what today really looks like.
        expected = KEEP_PLAN * limit / PLAN
        writing = min(2 * expected, (expected * 3600 + self.day.get("geschrieben", 0)) / (3600 + self.day["live"]))
        keep = limit * KEEP_LAST + writing * planned
        # While a stream runs there are two small questions each time: its details and which streams are public.
        side = 2 * ahead / DETAILS_EVERY + (until_reset - ahead) / SEARCH_EVERY + until_reset / PLANNED_EVERY
        usable = min(limit, self.day["grenze"] or limit) - self.day["benutzt"] - keep - side
        return SLOWEST if usable <= 0 else min(SLOWEST, max(FASTEST, LOOK * ahead / usable))

    def back_at(self):
        """Clock time in Germany and Austria, for example "9 Uhr"."""
        self.roll()
        when = datetime.fromtimestamp(self.next_reset, LOCAL)
        return f"{when.hour} Uhr" if not when.minute else f"{when:%H:%M} Uhr"


class JsonPieces:
    """Google sends one long JSON list bit by bit: [{...} ,{...} ]. Returns every finished object at once."""

    def __init__(self):
        self.text, self.decoder = "", json.JSONDecoder()
        self.utf8 = codecs.getincrementaldecoder("utf-8")("replace")

    def feed(self, data):
        self.text += self.utf8.decode(data)
        if len(self.text) > 32_000_000:
            raise Offline("Antwort zu groß")
        found = []
        while b"}" in data:
            self.text = self.text.lstrip(" \r\n\t[],")
            try:
                value, end = self.decoder.raw_decode(self.text)
            except ValueError:
                break
            self.text = self.text[end:]
            if isinstance(value, dict):
                found.append(value)
        return found


def units(text):
    """Length as YouTube counts it: most emoji are two characters."""
    return len(text.encode("utf-16-le", "surrogatepass")) // 2


def shorten(text, limit=CHAT_LIMIT):
    """Cut at a space, so a link is either whole or gone."""
    if units(text) <= limit:
        return text
    used = cut = 0
    while used + units(text[cut]) < limit:  # one place stays free for the three dots
        used, cut = used + units(text[cut]), cut + 1
    space = text.rfind(" ", 0, cut + 1)
    return text[:space if space > 0 else cut].rstrip() + "…"


def moment(text):
    """2026-12-30T18:00:00.123456Z -> seconds, 0 if missing."""
    try:
        return datetime.fromisoformat(text).timestamp()
    except (TypeError, ValueError, OverflowError):
        return 0.0


def number(value, default=0):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def safe_url(value):
    return value if isinstance(value, str) and re.fullmatch(r"https://[\x21-\x7e]{4,300}", value) else ""


@dataclass
class Account:
    slot: str
    token: dict                    # as stored in the private file
    id: str = ""
    name: str = ""
    handle: str = ""               # @name in the chat
    trouble: str = ""              # shown as an error until it is solved
    retry_at: float = 0
    note: str = ""                 # small hint, shown for a while
    note_until: float = 0
    renewing: asyncio.Lock = field(default_factory=asyncio.Lock)
    writing: asyncio.Lock = field(default_factory=asyncio.Lock)
    sent_at: deque = field(default_factory=deque)


@dataclass
class Chat:
    id: str
    video: str
    since: float                   # Google's time; older messages are history
    page: str = ""                 # where to go on reading
    mode: str = "stream"           # stream: answers arrive at once | list: ask from time to time
    stream_at: float = math.inf    # when to try the stream again
    opened: float = -math.inf
    wait: float = 0                # shortest distance YouTube asked for
    slower: float = 1
    pages: int = 0
    blank: int = 0
    refused: int = 0
    details_at: float = 0
    over: bool = False


@dataclass
class Sent:
    account: str
    text: str
    time: float
    id: str = ""


class YouTubeConnector:
    platform = "youtube"

    def __init__(self, store, vault, *, on_message=None, on_pause_seen=None, on_unpause_seen=None, on_ban_seen=None,
                 clock=None, sleep=None, api=API, auth=AUTH):
        self.store, self.vault = store, vault
        self.on_message, self.on_pause_seen, self.on_ban_seen = on_message, on_pause_seen, on_ban_seen
        self.on_unpause_seen = on_unpause_seen  # YouTube never reports that; here only for the common interface
        self.clock, self.sleep = clock or store.clock, sleep or asyncio.sleep
        self.api, self.auth = api, auth
        self.budget = Budget(store, self.clock)
        self.stream = StreamInfo()
        self.last_error = ""       # why the last perform() did not work, for the person
        self.accounts, self.logins, self.login_apps, self.shown = {}, {}, {}, {}
        self.session = self.task = self.chat = None
        self.wake, self.searching = asyncio.Event(), asyncio.Lock()
        self.search_at = self.ask_at = self.began = self.offset = self.last_live = self.ended = 0.0
        self.failures, self.tidied = 0, ""
        self.reading, self.slow, self.no_chat = True, False, False
        self.seen, self.staff = {}, set()
        self.sent, self.sent_ids = deque(maxlen=60), deque(maxlen=200)
        self.own_bans = deque(maxlen=60)
        self.planned, self.planned_at = [], 0.0  # video ids of planned streams and when we last asked

    # --- start and stop -----------------------------------------------------------
    async def start(self):
        if self.task:
            return
        self.began = self.clock()
        self.session = aiohttp.ClientSession(headers={"User-Agent": "Bot-Studio"}, cookie_jar=aiohttp.DummyCookieJar())
        for slot in SLOTS:
            await self._load(slot)
        self._publish()
        self.task = asyncio.create_task(self._run(), name="youtube")

    async def stop(self):
        tasks = [t for t in (self.task, *self.logins.values()) if t]
        self.task, self.logins = None, {}
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        self._leave()
        if self.session:
            await self.session.close()
            self.session = None

    async def _load(self, slot):
        row = self.store.connection(slot)
        try:
            token = await asyncio.to_thread(self.vault.token, slot)
        except (OSError, ValueError) as exc:
            log.warning("YouTube: private Zugangsdatei nicht lesbar (%s).", type(exc).__name__)
            self.store.set_connection(slot, "fehler", message="Die gespeicherten Zugänge sind nicht lesbar. Sag bitte dem Bescheid, der den Server betreut.")
            return
        if token.get("refresh_token"):
            self.accounts[slot] = Account(slot, token, *(str(token.get(key) or "") for key in ("account_id", "account_name", "handle")))
        elif row["status"] == "wartet":
            self.store.set_connection(slot, "getrennt", message="Das Verbinden wurde unterbrochen. Klick bitte noch einmal auf „Verbinden“.")
        elif row["status"] == "verbunden":
            self.store.set_connection(slot, "fehler", message="Bitte neu verbinden.")

    @property
    def connected(self):
        """The chat can be used right now. Without a stream there is no chat on YouTube, so this is
        False then, although the account stays signed in. The end of a stream is still reported for
        half a minute, otherwise nobody would notice the start of the next one."""
        return bool(self._kanal() and self.budget.left() and self.failures < 3 and (self.chat or self.clock() - self.ended < 30))

    def _kanal(self):
        account = self.accounts.get(KANAL)
        return account if account and account.id else None

    # --- main loop ------------------------------------------------------------------
    async def _run(self):
        while True:
            self.wake.clear()
            try:
                delay = await self._round()
            except LoginDead:
                delay = 1
            except Offline:
                delay = self._setback()
            except YouTubeError as error:
                if error.has(*QUOTA_REASONS):
                    delay = 1
                else:
                    log.warning("YouTube: Anfrage abgelehnt (%s).", error)
                    delay = self._setback()
            except sqlite3.OperationalError:
                delay = 15
            except Exception as exc:  # One odd answer must not end reading for the whole evening.
                log.warning("YouTube: unerwarteter Fehler (%s).", type(exc).__name__)
                delay = self._setback()
            try:
                self._publish()
            except sqlite3.OperationalError:
                pass
            await self._rest(delay)

    def _setback(self):
        self.failures += 1
        return min(120, 5 * 2 ** min(self.failures - 1, 5))

    async def _rest(self, seconds):
        if seconds <= 0:
            await asyncio.sleep(0)
            return
        waiting = {asyncio.ensure_future(self.sleep(min(seconds, 300))), asyncio.ensure_future(self.wake.wait())}
        try:
            await asyncio.wait(waiting, return_when=asyncio.FIRST_COMPLETED)
        finally:
            for task in waiting:
                task.cancel()

    async def _round(self):
        """One step: at most one look into the chat. Returns the seconds until the next step."""
        self._tidy()
        now = self.clock()
        for account in list(self.accounts.values()):
            if not account.id and account.retry_at <= now and self.budget.left():
                await self._identify(account)
        if not self._kanal():
            self._leave()
            return 60
        if not self.budget.left():
            self._leave()
            return max(5, self.budget.next_reset - now + 5)
        if self.chat:
            return await self._chat_round(self.chat)
        if self.search_at <= now:
            await self._search()
        return 0 if self.chat else max(1, self.search_at - self.clock())

    async def _chat_round(self, chat):
        now = self.clock()
        if self.last_live:
            self.budget.watched(max(0, min(300, now - self.last_live)))
        self.last_live = now
        if now >= chat.details_at:
            await self._details(chat)
            if self.chat is not chat:
                return 0
            now = self.clock()
        gap = self.budget.pace()
        self.reading = gap is not None
        if gap is None:
            return max(1, chat.details_at - now)
        self.slow = gap > (SLOW_OFF if self.slow else SLOW_ON)
        due = chat.opened + max(gap * chat.slower, chat.wait)
        if due > now:
            return max(0.05, min(due, chat.details_at) - now)
        chat.opened = now
        await self._look(chat)
        return 0

    def _leave(self):
        """No chat to read right now."""
        kanal = self._kanal()
        if self.chat:
            self.ended = self.clock()
        self.chat, self.last_live, self.reading, self.slow = None, 0.0, True, False
        self.stream = StreamInfo(channel=kanal.name if kanal else "")

    def _over(self, chat, again=60):
        """The stream has ended. YouTube may list it for a moment, so do not look at once."""
        if self.chat is chat:
            self._leave()
            self.search_at = self.ask_at = self.clock() + again
            log.info("YouTube: Der Chat ist zu Ende.")

    # --- finding the stream -------------------------------------------------------------
    async def _search(self):
        async with self.searching:
            kanal, now = self._kanal(), self.clock()
            if self.chat or not kanal or self.search_at > now:
                return
            self.search_at, self.ask_at = now + SEARCH_EVERY, now + 10
            try:
                running = await self._broadcasts(kanal, "active")
            except YouTubeError as error:
                self.search_at = self.ask_at = now + self._refused(kanal, error)
                return
            if self._kanal() is not kanal:
                return             # disconnected meanwhile
            kanal.trouble = ""
            chats = [b for b in running if (b.get("snippet") or {}).get("liveChatId")]
            self.no_chat = bool(running and not chats)
            if not chats:
                self.stream = StreamInfo(channel=kanal.name)
                return await self._tell_discord(kanal, running)
            # Several at once: the one that started last is most likely the one people watch.
            best = max(chats, key=lambda b: moment(b["snippet"].get("actualStartTime")))
            chat = Chat(best["snippet"]["liveChatId"], best["id"], max(self.began, now - CATCH_UP) + self.offset)
            self.stream = StreamInfo(True, str(best["snippet"].get("title") or ""), "", 0,
                                     moment(best["snippet"].get("actualStartTime")) or now, kanal.name)
            self.chat = chat
            log.info("YouTube: Stream gefunden, der Chat wird gelesen.")
            await self._tell_discord(kanal, running)

    async def _broadcasts(self, kanal, status):
        data = await self._call(kanal, "GET", "/liveBroadcasts", CHEAP,
                                {"part": "id,snippet,status", "broadcastStatus": status, "maxResults": "10" if status == "active" else "50"})
        return [b for b in data.get("items") or [] if isinstance(b, dict) and b.get("id")]

    async def _details(self, chat):
        """Title, topic and viewers. Also notices the end of the stream."""
        kanal = self._kanal()
        chat.details_at = self.clock() + DETAILS_EVERY
        try:
            data = await self._call(kanal, "GET", "/videos", CHEAP, {"part": "snippet,liveStreamingDetails", "id": chat.video})
        except YouTubeError as error:
            if error.has(*QUOTA_REASONS):
                raise
            return
        if self.chat is not chat:
            return
        video = next((v for v in data.get("items") or [] if isinstance(v, dict)), None)
        live = (video or {}).get("liveStreamingDetails") or {}
        if not video or live.get("actualEndTime"):
            return self._over(chat)
        if not live.get("activeLiveChatId"):
            self._over(chat, SEARCH_EVERY)
            self.no_chat = True
            return
        if live["activeLiveChatId"] != chat.id:
            return self._over(chat, 0)
        snippet = video.get("snippet") or {}
        self.stream = StreamInfo(True, str(snippet.get("title") or self.stream.title), CATEGORIES.get(str(snippet.get("categoryId")), ""),
                                 number(live.get("concurrentViewers")), moment(live.get("actualStartTime")) or self.stream.started, kanal.name)
        # Another stream may have started or this one may have been hidden: ask about all of them again.
        try:
            running = await self._broadcasts(kanal, "active")
        except YouTubeError as error:
            if error.has(*QUOTA_REASONS):
                raise
            return
        if self._kanal() is kanal:
            await self._tell_discord(kanal, running)

    @staticmethod
    def _is_public(video):
        """Unlisted and private streams must never be announced. Without an answer about it: rather not."""
        status = video.get("status") or {}
        return status.get("privacyStatus") == "public" and status.get("lifeCycleStatus") == "live"

    @staticmethod
    def _facts(video):
        snippet = video.get("snippet") or {}
        pictures = snippet.get("thumbnails") or {}
        picture = next((pictures[size].get("url") for size in ("maxres", "standard", "high", "medium") if pictures.get(size)), "")
        return {"id": str(video["id"]), "title": str(snippet.get("title") or ""), "started": moment(snippet.get("actualStartTime")), "picture": str(picture or "")}

    async def _tell_discord(self, kanal, running):
        """The Discord bot Jarvis reads this (botapp/notifications.py) instead of asking YouTube a second time.

        Only written after an answer from YouTube. An old "looked" therefore means "nobody knows", not "not live".
        Planned streams are in the public list of videos long before they start. They are no new videos.
        """
        now = self.clock()
        try:
            if now - self.planned_at >= PLANNED_EVERY:
                self.planned, self.planned_at = [str(b["id"]) for b in await self._broadcasts(kanal, "upcoming")], now
        except YouTubeError as error:
            if error.has(*QUOTA_REASONS):
                raise
        if self._kanal() is not kanal:
            return
        try:
            self.store.set_meta("youtube_live", {"channel": kanal.id, "looked": now, "streams": [self._facts(b) for b in running if self._is_public(b)],
                                                 "planned": self.planned, "planned_at": self.planned_at})
        except (sqlite3.Error, ValueError, TypeError, AttributeError) as exc:
            log.debug("YouTube: Notiz für Discord nicht geschrieben (%s).", type(exc).__name__)  # The chat is more important.

    def _refused(self, account, error):
        """A lasting problem with the account or the Google project -> seconds until the next try."""
        if not error.has(*QUOTA_REASONS):
            for reason, (text, seconds) in TROUBLE.items():
                if error.has(reason):
                    account.trouble = text
                    return seconds
        raise error

    # --- reading ----------------------------------------------------------------------------
    async def _look(self, chat):
        kanal, before = self._kanal(), chat.pages
        if chat.mode == "list" and self.clock() >= chat.stream_at:
            chat.mode, chat.stream_at, chat.blank = "stream", math.inf, 2
        params = {"liveChatId": chat.id, "part": "id,snippet,authorDetails", "maxResults": "500"}
        if chat.page:
            params["pageToken"] = chat.page
        try:
            if chat.mode == "stream":
                await self._read_stream(chat, kanal, params)
            else:
                await self._page(chat, await self._call(kanal, "GET", "/liveChat/messages", LOOK, params))
        except YouTubeError as error:
            return self._look_failed(chat, error)
        if chat.over:
            return self._over(chat)
        if chat.pages > before:
            chat.blank, chat.refused, chat.slower = 0, 0, max(1, chat.slower / 2)
            return
        # Several streams without a single answer: the simple way is slower but always works.
        chat.blank, chat.slower = chat.blank + 1, min(4, chat.slower * 2)
        if chat.blank >= 3 and chat.mode == "stream":
            chat.mode, chat.slower, chat.stream_at = "list", 1, self.clock() + 900

    def _look_failed(self, chat, error):
        if error.has(*QUOTA_REASONS) or error.status >= 500:
            raise error
        if error.has(*OVER_REASONS):
            self._over(chat)
            self.no_chat = error.has("liveChatDisabled")
        elif error.has(*RATE_REASONS) or error.status == 429:
            chat.slower = min(8, chat.slower * 2)
        elif error.has("pageTokenInvalid", "invalidPageToken") and chat.page:
            chat.page = ""         # Start again; messages we know are skipped.
        elif chat.mode == "stream":
            chat.mode = "list"     # "streaming requests aren't supported in the target environment"
        else:
            chat.refused += 1
            if chat.refused >= 3:
                log.warning("YouTube: Der Chat lässt sich nicht lesen (%s).", error)
                self._over(chat, 600)

    async def _read_stream(self, chat, kanal, params):
        parser, before = JsonPieces(), chat.pages
        async with self._request(kanal, "GET", "/liveChat/messages/stream", LOOK, params=params, timeout=OPEN) as response:
            try:
                async for data in response.content.iter_any():
                    for page in parser.feed(data):
                        if "error" in page:
                            raise self._noted(YouTubeError.read(number((page["error"] or {}).get("code"), 500), page))
                        await self._page(chat, page)
                        if self.chat is not chat or self._kanal() is not kanal:
                            return
            except (aiohttp.ClientError, asyncio.TimeoutError, OSError) as exc:
                if chat.pages == before:
                    raise Offline(type(exc).__name__) from None

    async def _page(self, chat, page):
        chat.pages += 1
        chat.page = page.get("nextPageToken") or chat.page
        chat.wait = min(SLOWEST, number(page.get("pollingIntervalMillis")) / 1000)
        for item in page.get("items") or []:
            if isinstance(item, dict) and self.chat is chat:
                await self._item(chat, item)
        chat.over = chat.over or bool(page.get("offlineAt"))

    async def _item(self, chat, item):
        identity, snippet, author = str(item.get("id") or ""), item.get("snippet") or {}, item.get("authorDetails") or {}
        if not identity or identity in self.seen:
            return
        self.seen[identity] = None
        if len(self.seen) > 5000:
            for old in list(self.seen)[:1000]:
                del self.seen[old]
        published = moment(snippet.get("publishedAt"))
        if published and published < max(chat.since, self.clock() + self.offset - TOO_OLD):
            return
        user_id = str(author.get("channelId") or snippet.get("authorChannelId") or "")
        name = str(author.get("displayName") or "").lstrip("@").strip() or "Unbekannt"
        kind = snippet.get("type")
        if kind == "userBannedEvent":
            return await self._ban_seen(snippet.get("userBannedDetails") or {}, name)
        if kind == "chatEndedEvent":
            chat.over = True
            return
        text = {"textMessageEvent": (snippet.get("textMessageDetails") or {}).get("messageText"),
                "superChatEvent": (snippet.get("superChatDetails") or {}).get("userComment"),
                "memberMilestoneChatEvent": (snippet.get("memberMilestoneChatDetails") or {}).get("userComment")}.get(kind)
        if not user_id or not isinstance(text, str) or not text.strip():
            return
        level = ("besitzer" if author.get("isChatOwner") else "mod" if author.get("isChatModerator")
                 else "abo" if author.get("isChatSponsor") else "alle")
        if level in {"besitzer", "mod"}:
            self.staff.add(user_id)
        else:
            self.staff.discard(user_id)
        ours = self._is_ours(identity, user_id, text)
        for slot in (JARVIS, ULTRON):  # "@KontoVonJarvis" means Jarvis, whatever the account is called.
            handle = self.accounts[slot].handle if slot in self.accounts else ""
            if handle:
                text = re.sub("@" + re.escape(handle) + r"(?!\w)", "@" + schema.PERSONAS[schema.SLOTS[slot][1]], text, flags=re.IGNORECASE)
        await self._tell(self.on_message, ChatMessage(
            platform="youtube", message_id=identity, user_id=user_id, name=name, text=text.strip(), level=level, own_bot=ours,
            emotes=len(re.findall(r":[a-zA-Z_][\w-]*:", text)),
            created=published - self.offset if published else self.clock()))

    def _is_ours(self, identity, user_id, text):
        """The bots usually write from the streamer's own channel, so the account alone says nothing:
        compare with what we sent. YouTube often delivers a message before it confirms it."""
        now, text = self.clock(), " ".join(text.split())
        while self.sent and now - self.sent[0].time > TOO_OLD:
            self.sent.popleft()
        match = (next((s for s in self.sent if s.id == identity), None)
                 or next((s for s in self.sent if s.account == user_id and s.text == text), None))
        if match:
            self.sent.remove(match)
            return True
        kanal = self._kanal()
        return (identity in self.sent_ids or
                any(a.id == user_id for a in self.accounts.values()) and not (kanal and kanal.id == user_id))

    async def _ban_seen(self, details, actor):
        person = details.get("bannedUserDetails") or {}
        user_id, name = str(person.get("channelId") or ""), str(person.get("displayName") or "").lstrip("@").strip() or "Unbekannt"
        seconds = number(details.get("banDurationSeconds")) if plain(details.get("banType")) != "permanent" else 0
        now = self.clock()
        for own in self.own_bans:
            # Exactly what we asked for, or so close in time that it can only be ours.
            if own[0] == user_id and (own[1] == seconds and now - own[2] < 900 or bool(own[1]) == bool(seconds) and now - own[2] < 60):
                self.own_bans.remove(own)
                return
        if not user_id:
            return
        if not seconds and self.on_ban_seen:
            await self._tell(self.on_ban_seen, "youtube", user_id, name, "", actor)
        else:                      # 0 seconds: a ban without an end
            await self._tell(self.on_pause_seen, "youtube", user_id, name, min(seconds, schema.MAX_TIMEOUT), "", actor)

    async def _tell(self, callback, *values):
        """A mistake while answering one message must not stop reading the others."""
        if not callback:
            return
        try:
            result = callback(*values)
            if inspect.isawaitable(result):
                await result
        except Exception as exc:
            log.warning("YouTube: Eine Nachricht konnte nicht verarbeitet werden (%s).", type(exc).__name__)

    # --- doing things in the chat ---------------------------------------------------------------
    async def perform(self, action: Action) -> bool:
        worked, self.last_error = await self.attempt(action)
        return worked

    async def attempt(self, action: Action):
        """-> (it really worked, otherwise the reason in plain words)"""
        steps = {"say": self._say, "pause": self._pause, "unpause": self._unpause, "delete": self._delete, "ban": self._ban, "unban": self._unban}
        if action.kind not in steps:
            return False, "Das gibt es auf YouTube nicht."
        if not self.session or not self._kanal():
            return False, "Dein YouTube-Kanal ist nicht verbunden."
        if not self.budget.left():
            return False, self._used_up()
        if self.budget.flooded(action, {"say": WRITE, "delete": REMOVE, "pause": BAN}.get(action.kind, 0)):
            return False, "Das war in dieser Stunde sehr viel auf einmal. Ich spare, damit YouTube heute noch etwas erlaubt."
        try:
            return await steps[action.kind](action)
        except LoginDead:
            return False, "Die Anmeldung bei Google gilt nicht mehr. Bitte neu verbinden."
        except Offline:
            return False, "YouTube antwortet gerade nicht."
        except YouTubeError as error:
            return False, self._why(action.kind, error)

    def _used_up(self, what="YouTube erlaubt heute nichts mehr."):
        return f"{what} Ab {self.budget.back_at()} geht es wieder."

    def _why(self, kind, error):
        if error.has(*QUOTA_REASONS):
            self.wake.set()
            return self._used_up()
        if error.has(*OVER_REASONS):
            if self.chat:
                self._over(self.chat)
                self.wake.set()
            return NOT_LIVE
        if error.has(*RATE_REASONS) or error.status == 429:
            return "Das war YouTube zu viel auf einmal. Bitte warte kurz."
        if error.status >= 500:
            return "YouTube antwortet gerade nicht."
        if kind == "say":
            if error.has("INVALID_REQUEST_METADATA"):
                return "YouTube hat die Nachricht nicht angenommen. Oft hilft es, den Text etwas anders zu schreiben."
            return "YouTube lässt mich in diesem Chat nicht schreiben."
        if kind == "delete":
            return "Nachrichten von Moderatoren und vom Kanal selbst kann ich nicht löschen."
        if kind == "unban":
            return UNKNOWN_BAN
        if error.has("liveChatUserNotFound"):
            return "YouTube findet diese Person nicht."
        if error.has("INVALID_REQUEST_METADATA"):
            return "YouTube hat das nicht angenommen. Vielleicht hat die Person schon eine Pause."
        return "YouTube erlaubt das nicht. Die Person ist Moderator, der Kanal selbst oder schon gesperrt."

    async def _live_chat(self):
        """The running chat. Looks for it at once if someone needs it before the next search."""
        if not self.chat and self.ask_at <= self.clock():
            self.search_at = 0
            await self._search()
            self.wake.set()
        return self.chat

    def _speakers(self, persona, on):
        """The persona's own account, then the other bot, then the channel -> (account, is it only this persona's)
        A bot that is switched off here does not lend his account either: his name would stand next to the message."""
        result = []
        for slot in (f"youtube:{persona}", ULTRON if persona == "jarvis" else JARVIS):
            account = self.accounts.get(slot)
            if account and account.id and not account.trouble and on[slot.partition(":")[2]]:
                shared = sum(a.id == account.id for a in self.accounts.values()) > 1
                result.append((account, slot == f"youtube:{persona}" and not shared))
        return [*result, (self._kanal(), False)]

    async def _say(self, action):
        text = " ".join(action.text.split())
        if not text:
            return False, "Die Nachricht ist leer."
        if not self.budget.allows(WRITE, FLOOR_SAY):
            return False, self._used_up("YouTube erlaubt heute fast nichts mehr. Den Rest hebe ich für Pausen auf.")
        if not await self._live_chat():
            return False, NOT_LIVE
        settings, name = self.store.settings(), f"{schema.PERSONAS.get(action.persona, 'Jarvis')}: "
        show = settings["namen_zeigen"]
        for account, own in self._speakers(action.persona, settings["bots"]["youtube"]):
            named = (show == "immer" or show == "auto" and not own) and not text.startswith(name)
            try:
                async with account.writing:
                    if await self._insert(account, shorten((name if named else "") + text), action):
                        return True, ""
                return False, f"{schema.PERSONAS[action.persona]} wurde inzwischen ausgeschaltet."
            except (LoginDead, YouTubeError) as error:
                refused = isinstance(error, LoginDead) or error.has("forbidden", "insufficientPermissions", "MISSING_REQUIRED_FIELD")
                if account.slot == KANAL or not refused:  # The channel's own account may always write.
                    raise

    async def _insert(self, account, text, action):
        """-> False if somebody switched the bot off while the message was waiting."""
        for attempt in (1, 2):
            while len(account.sent_at) >= SEND_MOST:
                rest = account.sent_at[0] + SEND_WINDOW - self.clock()
                if rest > 0:
                    await self.sleep(rest)
                account.sent_at.popleft()
            if not schema.may_say(self.store.settings(), "youtube", action):
                return False
            chat = self.chat
            if not chat:
                raise YouTubeError(403, ["liveChatEnded"])
            mark = Sent(account.id, text, self.clock())
            self.sent.append(mark)
            account.sent_at.append(self.clock())
            try:
                data = await self._call(account, "POST", "/liveChat/messages", WRITE, {"part": "snippet"},
                                        {"snippet": {"liveChatId": chat.id, "type": "textMessageEvent", "textMessageDetails": {"messageText": text}}})
            except YouTubeError as error:
                if mark in self.sent:
                    self.sent.remove(mark)
                backend = error.status == 500 and error.has("MISSING_REQUIRED_FIELD")
                if attempt == 1 and (backend or error.has(*RATE_REASONS)):
                    await self.sleep(2 if backend else 8)
                    continue
                raise              # Offline is not caught: the message may have arrived, so never send it twice.
            mark.id = str(data.get("id") or "")
            if mark.id:
                self.sent_ids.append(mark.id)
            return True

    async def _delete(self, action):
        if not action.message_id:
            return False, "Diese Nachricht kenne ich nicht mehr."
        try:
            await self._call(self._kanal(), "DELETE", "/liveChat/messages", REMOVE, {"id": action.message_id})
        except YouTubeError as error:
            if not error.has("liveChatMessageNotFound"):  # Already gone is fine.
                raise
        return True, ""

    async def _give_ban(self, action, seconds=0):
        """For a pause and for a ban without an end (0 seconds) -> (id at YouTube or None, reason)"""
        if not action.user_id:
            return None, "Diese Person kenne ich noch nicht. Sie muss zuerst etwas in den Chat schreiben."
        if action.user_id in self.staff or self._used(action.user_id):
            return None, "Moderatoren und der Kanal selbst können keine Pause bekommen."
        if not await self._live_chat():
            return None, NOT_LIVE
        own = (action.user_id, seconds, self.clock())
        self.own_bans.append(own)
        ban = {"liveChatId": self.chat.id, "type": "temporary" if seconds else "permanent", "bannedUserDetails": {"channelId": action.user_id}}
        if seconds:
            ban["banDurationSeconds"] = str(seconds)
        try:
            data = await self._call(self._kanal(), "POST", "/liveChat/bans", BAN, {"part": "snippet"}, {"snippet": ban})
        except YouTubeError:
            if own in self.own_bans:
                self.own_bans.remove(own)
            raise
        return str(data.get("id") or ""), ""

    async def _pause(self, action):
        # A flood of automatic pauses (200 units each) must not silence the bots for the whole day.
        by_hand = action.actor and action.actor != "Automatik"
        if not self.budget.allows(BAN, 0 if by_hand else FLOOR_AUTO_PAUSE):
            return False, self._used_up("Für eine Pause reicht es heute bei YouTube nicht mehr.")
        seconds = max(SHORTEST_PAUSE, min(LONGEST_PAUSE, int(action.seconds)))
        identity, problem = await self._give_ban(action, seconds)
        if identity is None:
            return False, problem
        if action.pause_id:
            with self.store.db:
                self.store.db.execute("UPDATE social_pauses SET remote_id=? WHERE id=?", (identity, action.pause_id))
                if seconds < action.seconds:  # YouTube allows one day at most. The end must be told at the right time.
                    self.store.db.execute("UPDATE social_pauses SET seconds=?,ends=? WHERE id=? AND status='laeuft'",
                                          (seconds, self.clock() + seconds, action.pause_id))
        return True, ""

    async def _unpause(self, action):
        return False, "YouTube lässt eine Pause nicht früher enden. Sie hört von selbst auf."

    async def _ban(self, action):
        if not self.budget.allows(BAN):
            return False, self._used_up("Für eine Sperre reicht es heute bei YouTube nicht mehr.")
        identity, problem = await self._give_ban(action)
        if identity is None:
            return False, problem
        if identity:
            self._keep_bans({**self._bans(), action.user_id: {"id": identity, "name": action.user_name.lstrip("@"), "zeit": self.clock()}})
        return True, ""

    async def _unban(self, action):
        if not self.budget.allows(BAN):
            return False, self._used_up("Dafür reicht es heute bei YouTube nicht mehr.")
        bans, name = self._bans(), action.user_name.lstrip("@").casefold()
        person = action.user_id if action.user_id in bans else next((k for k, b in bans.items() if name and b["name"].casefold() == name), "")
        if not person:
            return False, UNKNOWN_BAN
        await self._call(self._kanal(), "DELETE", "/liveChat/bans", BAN, {"id": bans[person]["id"]})
        self._keep_bans({k: b for k, b in self._bans().items() if k != person})
        return True, ""

    def _bans(self):
        """Permanent bans given by us: YouTube needs exactly this id to lift them."""
        stored = self.store.meta("youtube_sperren")
        return {k: b for k, b in stored.items() if isinstance(b, dict) and b.get("id")} if isinstance(stored, dict) else {}

    def _keep_bans(self, bans):
        self.store.set_meta("youtube_sperren", dict(sorted(bans.items(), key=lambda entry: entry[1]["zeit"])[-500:]))

    # --- signing in ----------------------------------------------------------------------------------
    async def connect(self, slot) -> bool:
        """Show a code and wait until the person has confirmed it at Google. True when connected."""
        self._own_slot(slot)
        try:
            app = await asyncio.to_thread(self.vault.app, "youtube")
        except (OSError, ValueError):
            app = {}
        if slot in self.logins and self.login_apps.get(slot) != app:
            await self._stop_login(slot)
        if slot not in self.logins:  # A second click keeps the code: the page may already be open.
            self.login_apps[slot] = app
            self.logins[slot] = asyncio.create_task(self._sign_in(slot, app), name=f"anmelden {slot}")
        task = self.logins[slot]
        try:
            return await asyncio.shield(task)
        except asyncio.CancelledError:
            if task.cancelled():
                return False
            raise

    @staticmethod
    def _own_slot(slot):
        if slot not in SLOTS:
            raise schema.InputError("Diese Verbindung gibt es nicht.")

    async def _stop_login(self, slot):
        task = self.logins.pop(slot, None)
        if task:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)

    async def _sign_in(self, slot, app):
        try:
            problem = await self._accept(slot, await self._device_flow(slot, app))
        except LoginRefused as refused:
            problem = str(refused)
        except Offline:
            problem = "Google ist gerade nicht erreichbar. Bitte versuch es gleich noch einmal."
        except Exception as exc:
            log.error("YouTube: Fehler beim Verbinden (%s).", type(exc).__name__)
            problem = "Das Verbinden hat nicht geklappt. Bitte versuch es noch einmal."
        self.logins.pop(slot, None)
        self.shown.pop(slot, None)
        account = self.accounts.get(slot)
        if problem and account:    # A missed code must not disconnect the channel.
            account.note, account.note_until = f"{problem} Bis dahin gilt die alte Verbindung.", self.clock() + 1800
        elif problem:
            self.store.set_connection(slot, "fehler", account_id="", account_name="", message=problem)
        self._publish()
        self.wake.set()
        return not problem

    async def _device_flow(self, slot, app):
        if not app.get("client_id") or not app.get("client_secret"):
            raise LoginRefused("Trag zuerst die Client-ID und den Clientschlüssel von Google ein.")
        status, code = await self._form("/device/code", {"client_id": app["client_id"], "scope": SCOPE})
        url = safe_url(code.get("verification_url") or code.get("verification_uri"))
        if status != 200 or not url or not code.get("user_code") or not code.get("device_code"):
            raise LoginRefused(self._login_text(code))
        expires = self.clock() + max(60, min(3600, number(code.get("expires_in"), 1800)))
        details = {"user_code": str(code["user_code"])[:60], "verification_url": url, "expires": expires}
        complete = safe_url(code.get("verification_url_complete") or code.get("verification_uri_complete"))
        if complete:
            details["verification_url_complete"] = complete
        self.store.set_connection(slot, "wartet", details=details)
        pause = max(1, min(60, number(code.get("interval"), 5)))
        while True:
            await self.sleep(pause)
            if self.clock() >= expires:
                raise LoginRefused(LOGIN_ERRORS["expired_token"])
            try:
                status, data = await self._form("/token", {"client_id": app["client_id"], "client_secret": app["client_secret"],
                                                           "device_code": code["device_code"], "grant_type": DEVICE_GRANT})
            except Offline:
                pause = min(30, pause + 5)
                continue
            if status == 200 and data.get("access_token") and data.get("refresh_token"):
                return data
            if data.get("error") == "slow_down":
                pause = min(60, pause + 5)
            elif data.get("error") != "authorization_pending" and status < 500:
                raise LoginRefused(self._login_text(data))

    @staticmethod
    def _login_text(data):
        return LOGIN_ERRORS.get(str(data.get("error") or data.get("error_code") or ""), "Google hat das nicht angenommen. Bitte versuch es noch einmal.")

    async def _accept(self, slot, data):
        """Which channel is it? Then keep the sign-in. -> problem or None"""
        if data.get("scope") and SCOPE not in str(data["scope"]).split():
            return NO_CONSENT
        now = self.clock()
        account = Account(slot, {"access_token": data["access_token"], "refresh_token": data["refresh_token"],
                                 "expires": now + number(data.get("expires_in"), 3600), "since": now, "ends": self._ends(data)})
        old = self.accounts.get(slot)
        try:
            channel = await self._own_channel(account)
        except YouTubeError as error:
            if error.has("youtubeSignupRequired", "authenticatedUserNotChannel"):
                if not self.accounts:  # Taking the permission back would also end other sign-ins of this account.
                    await self._revoke(account.token)
                return NO_CHANNEL
        except LoginDead:
            return "Google hat die Anmeldung gleich wieder beendet. Bitte versuch es noch einmal."
        except Offline:
            pass
        else:
            account.id, account.name, account.handle = channel
        # Without a name yet (for example YouTube is not switched on in the project) the main loop asks again.
        await asyncio.to_thread(self.vault.set_token, slot, self._to_keep(account))
        self.accounts[slot] = account
        if slot == KANAL:
            self._leave()
            self.search_at, self.no_chat = 0, False
            self.store.set_meta("youtube_getrennt", 0)
        kanal = self._kanal()
        if slot != KANAL and account.id and kanal and kanal.id == account.id:
            bot = schema.PERSONAS[schema.SLOTS[slot][1]]
            account.note, account.note_until = f"Das ist dein eigener Kanal. {bot} schreibt dort mit seinem Namen davor.", now + 86400
        self._note("verbindung", f"{schema.SLOTS[slot][2]} ist verbunden{': ' + account.name if account.name else '.'}")
        if old and old.id and old.id != account.id and not self._used(old.id):
            await self._revoke(old.token)

    def _ends(self, data):
        """Google tells the end of the whole sign-in only if there is one (projects in "Testing": 7 days)."""
        seconds = number(data.get("refresh_token_expires_in"))
        return self.clock() + seconds if seconds > 0 else 0

    @staticmethod
    def _to_keep(account):
        return {**account.token, "account_id": account.id, "account_name": account.name, "handle": account.handle}

    def _used(self, channel):
        return any(a.id == channel for a in self.accounts.values())

    async def _own_channel(self, account):
        """Which channel did the person choose? People often have several."""
        data = await self._call(account, "GET", "/channels", CHEAP, {"part": "snippet", "mine": "true"})
        item = next((c for c in data.get("items") or [] if isinstance(c, dict) and c.get("id")), None)
        if not item:
            raise YouTubeError(401, ["youtubeSignupRequired"])
        snippet = item.get("snippet") or {}
        handle = str(snippet.get("customUrl") or "")
        return str(item["id"]), str(snippet.get("title") or "YouTube-Kanal")[:100], handle[1:101] if handle.startswith("@") else ""

    async def _identify(self, account):
        account.retry_at = self.clock() + 60
        try:
            account.id, account.name, account.handle = await self._own_channel(account)
        except YouTubeError as error:
            if error.has(*QUOTA_REASONS):
                raise
            try:
                wait = self._refused(account, error)
            except YouTubeError:   # A riddle about one account must not hold up the others.
                log.warning("YouTube: Kanalname nicht abrufbar (%s).", error)
                account.trouble, wait = "YouTube verrät mir gerade nicht, welcher Kanal das ist. Ich frage später noch einmal.", 600
            account.retry_at = self.clock() + wait
            return
        account.trouble = ""
        await asyncio.to_thread(self.vault.set_token, account.slot, self._to_keep(account))

    async def disconnect(self, slot):
        """Forget the sign-in here and take the permission back at Google."""
        self._own_slot(slot)
        await self._stop_login(slot)
        account, token = self.accounts.pop(slot, None), {}
        try:
            token = account.token if account else await asyncio.to_thread(self.vault.token, slot)
            await asyncio.to_thread(self.vault.remove_token, slot)
        except (OSError, ValueError) as exc:
            log.warning("YouTube: private Zugangsdatei nicht lesbar (%s).", type(exc).__name__)
        self.shown.pop(slot, None)
        self.store.set_connection(slot, "getrennt", account_id="", account_name="")
        if slot == KANAL:
            self._leave()
            self.store.set_meta("youtube_getrennt", self.clock())
        # Google would end every sign-in of the same account, so wait until the last one goes.
        if token.get("refresh_token") and not (account and account.id and self._used(account.id)):
            if not await self._revoke(token):
                self.store.set_connection(slot, "getrennt", message="Hier ist das Konto getrennt. Bei Google kannst du den Zugriff auf myaccount.google.com/connections entfernen.")
        self._publish()
        self.wake.set()
        return True

    async def _revoke(self, token):
        try:
            status, data = await self._form("/revoke", {"token": token.get("refresh_token", "")})
        except Offline:
            return False
        return status == 200 or data.get("error") == "invalid_token"  # Already ended is fine.

    # --- requests ----------------------------------------------------------------------------------------
    async def _form(self, path, values):
        """Google's sign-in service -> (status, answer)."""
        if not self.session:
            raise Offline("beendet")
        try:
            async with self.session.post(self.auth + path, data=values, timeout=QUICK, allow_redirects=False) as response:
                raw = await response.read()
                try:
                    data = json.loads(raw)
                except ValueError:
                    data = {}
                return response.status, data if isinstance(data, dict) else {}
        except (aiohttp.ClientError, asyncio.TimeoutError, OSError) as exc:
            raise Offline(type(exc).__name__) from None

    async def _access(self, account, stale=""):
        """A valid access token. `stale` was just refused by YouTube."""
        async with account.renewing:
            token = account.token
            if token.get("access_token") and token["access_token"] != stale and token.get("expires", 0) - 120 > self.clock():
                return token["access_token"]
            app = await asyncio.to_thread(self.vault.app, "youtube")
            status, data = await self._form("/token", {"client_id": app.get("client_id", ""), "client_secret": app.get("client_secret", ""),
                                                       "refresh_token": token["refresh_token"], "grant_type": "refresh_token"})
            error = data.get("error")
            if status == 200 and data.get("access_token"):
                account.token = {**token, "access_token": data["access_token"], "expires": self.clock() + number(data.get("expires_in"), 3600),
                                 "refresh_token": data.get("refresh_token") or token["refresh_token"], "ends": self._ends(data) or token.get("ends", 0)}
                if self.accounts.get(account.slot) is account:
                    if not await asyncio.to_thread(self._still_stored, account):
                        self.accounts.pop(account.slot, None)  # The website disconnected it meanwhile.
                        raise LoginDead(account.slot)
                    if account.trouble == WRONG_APP:
                        account.trouble = ""
                return account.token["access_token"]
            if error in {"invalid_grant", "unauthorized_client"}:
                await self._dead(account)
                raise LoginDead(account.slot)
            if error in {"invalid_client", "deleted_client"}:
                account.trouble = WRONG_APP    # Works again as soon as the right values are entered.
            raise Offline(f"Anmeldung {status}")

    def _still_stored(self, account):
        if not self.vault.token(account.slot).get("refresh_token"):
            return False
        self.vault.set_token(account.slot, self._to_keep(account))
        return True

    async def _dead(self, account):
        """The person has to sign in again. Say why if it is the well-known seven days."""
        if self.accounts.get(account.slot) is not account:
            return
        del self.accounts[account.slot]
        await asyncio.to_thread(self.vault.remove_token, account.slot)
        text, age = "Bitte neu verbinden.", (self.clock() - account.token.get("since", 0)) / 86400
        if account.token.get("ends") or 6.5 < age < 8.5:
            text += " Google beendet die Anmeldung alle 7 Tage, solange das Google-Projekt auf „Testing“ steht."
        else:
            text += " Google hat die Anmeldung beendet."
        if account.slot not in self.logins:
            self.store.set_connection(account.slot, "fehler", message=text)
        self._note("fehler", f"{schema.SLOTS[account.slot][2]}: {text}")
        self.shown.pop(account.slot, None)
        self.wake.set()

    async def _send(self, account, method, path, cost, params, body, timeout):
        """-> an open answer with a good status. Everything else becomes an exception."""
        stale = ""
        while True:
            token = await self._access(account, stale)
            if not self.session:
                raise Offline("beendet")
            self.budget.spend(cost, writing=method != "GET")
            try:
                response = await self.session.request(method, self.api + path, params=params, json=body, timeout=timeout, allow_redirects=False,
                                                      headers={"Authorization": f"Bearer {token}", "Accept-Encoding": "identity" if timeout is OPEN else "gzip"})
                if timeout is not OPEN:
                    self._compare_clocks(response.headers.get("Date"))
                if response.status in {200, 201, 204}:
                    self.failures = 0
                    return response
                async with response:
                    raw = await response.read()
            except (aiohttp.ClientError, asyncio.TimeoutError, OSError) as exc:
                raise Offline(type(exc).__name__) from None
            try:
                error = YouTubeError.read(response.status, json.loads(raw))
            except ValueError:
                error = YouTubeError(response.status)
            if error.status == 401 and not error.has("youtubeSignupRequired", "MISSING_REQUIRED_FIELD"):
                if stale:
                    await self._dead(account)
                    raise LoginDead(account.slot)
                stale = token
                continue
            raise self._noted(error)

    def _noted(self, error):
        if error.has(*QUOTA_REASONS):
            self.budget.exhausted()
        return error

    @asynccontextmanager
    async def _request(self, account, method, path, cost, *, params=None, body=None, timeout=QUICK):
        response = await self._send(account, method, path, cost, params, body, timeout)
        try:
            yield response
        finally:
            response.close()

    async def _call(self, account, method, path, cost, params=None, body=None):
        response = await self._send(account, method, path, cost, params, body, QUICK)
        try:
            async with response:
                raw = await response.read()
            data = json.loads(raw) if raw.strip() else {}
        except (aiohttp.ClientError, asyncio.TimeoutError, OSError, ValueError) as exc:
            raise Offline(type(exc).__name__) from None
        return data if isinstance(data, dict) else {}

    def _compare_clocks(self, date):
        """If the clock of this machine is wrong, new messages would look like old ones."""
        try:
            offset = parsedate_to_datetime(date).timestamp() - self.clock()
        except (TypeError, ValueError, IndexError):
            return
        self.offset = offset if abs(offset) > 5 else 0.0

    # --- what the person sees, and cleaning up ------------------------------------------------------------
    def _publish(self):
        """Write the state of every account for the website, but only if something changed."""
        now = self.clock()
        for slot, account in self.accounts.items():
            if slot in self.logins:
                continue           # The website is showing the code right now.
            status = "fehler" if account.trouble else "verbunden"
            entry = (status, account.trouble or self._notice(account, now), account.id, account.name)
            if self.shown.get(slot) != entry:
                self.store.set_connection(slot, status, account_id=account.id, account_name=account.name, message=entry[1])
                self.shown[slot] = entry

    def _notice(self, account, now):
        if account.slot == KANAL:
            if not self.budget.left():
                return f"YouTube erlaubt heute keine Abfragen mehr. Ab {self.budget.back_at()} geht es von selbst weiter."
            if not self.reading:
                return f"YouTube erlaubt heute fast keine Abfragen mehr. Ich lese ab {self.budget.back_at()} wieder mit. Schreiben geht noch."
            if self.failures >= 3:
                return "YouTube antwortet gerade nicht. Ich versuche es weiter."
            if self.slow:
                return "YouTube erlaubt heute nur noch wenige Abfragen. Ich lese langsamer mit."
            if self.no_chat:
                return "Bei deinem Stream ist der Live-Chat ausgeschaltet. Schalte ihn in YouTube Studio ein."
        ends = account.token.get("ends") or 0
        if ends and ends - now < 3 * 86400:
            day = WEEKDAYS[datetime.fromtimestamp(ends, LOCAL).weekday()]
            return f"Die Anmeldung bei Google endet am {day}. Bitte vorher neu verbinden."
        if account.note and now < account.note_until:
            return account.note
        if account.slot != KANAL and KANAL not in self.accounts:
            return "Verbinde auch deinen eigenen Kanal. Sonst finde ich deinen Stream nicht."
        return "" if account.id else "Ich frage noch den Namen deines Kanals ab."

    def _note(self, kind, text):
        try:
            self.store.log("youtube", kind, text)
        except sqlite3.Error as exc:
            log.warning("YouTube: Protokoll konnte nicht geschrieben werden (%s).", type(exc).__name__)

    def _tidy(self):
        """Once a day: YouTube's rules allow 30 days, and 7 days after the channel was disconnected."""
        self.budget.roll()
        if self.tidied == self.budget.day["tag"]:
            return
        self.tidied, now = self.budget.day["tag"], self.clock()
        gone = self.store.meta("youtube_getrennt", 0) if not self.accounts else 0
        everything = bool(gone) and now - gone > 6 * 86400
        edge = now if everything else now - KEEP_DAYS * 86400
        with self.store.db:
            for table, column, extra in (("social_viewers", "last_seen", "" if everything else " AND regular=0"), ("social_chat", "created", ""),
                                         ("social_log", "created", ""), ("social_strikes", "updated", ""), ("social_entries", "created", ""),
                                         ("social_pauses", "created", " AND status<>'laeuft'")):
                self.store.db.execute(f"DELETE FROM {table} WHERE platform='youtube' AND {column}<?{extra}", (edge,))
        bans = self._bans()
        if everything and bans:
            self._keep_bans({})
        elif any(b.get("name") and b["zeit"] < edge for b in bans.values()):
            # The two ids stay, otherwise the ban could never be lifted from here.
            self._keep_bans({k: {**b, "name": ""} if b["zeit"] < edge else b for k, b in bans.items()})
