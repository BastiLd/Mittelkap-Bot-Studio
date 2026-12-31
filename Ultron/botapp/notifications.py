from __future__ import annotations

import asyncio
import json
import os
import re
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote, urlencode, urlsplit

import aiohttp
from defusedxml import ElementTree

from .config import public_url, validate_source
from .control_bus import control_path
from .store import Store


TWITCH_AUTH, TWITCH_API = "https://id.twitch.tv/oauth2", "https://api.twitch.tv/helix"
SAME_STREAM = 12 * 3600  # Seconds. A stream already announced as a video is not announced again within this time.
LOOK_EXPIRES = 600  # Seconds. After that nobody knows whether a YouTube stream is still running.
RENEWAL_PAUSE = 2  # Seconds. The chat bot needs a moment to store a renewed sign-in.


class AccessMissing(ValueError):
    """There is no usable access to a platform. The text may be logged: it never holds a key."""


@dataclass(frozen=True)
class Item:
    id: str
    title: str
    url: str
    creator: str = ""
    kind: str = "video"
    thumbnail_url: str = ""


def normalize_source_account(platform: str, value: str) -> str:
    """Accept names and canonical platform profile URLs, never arbitrary hosts."""
    value = value.strip()
    if platform not in {"youtube", "twitch", "tiktok"}:
        raise ValueError("Bitte YouTube, Twitch oder TikTok auswählen.")
    if "://" in value:
        public_url(value)
        url = urlsplit(value)
        allowed = {"youtube": {"youtube.com", "www.youtube.com", "m.youtube.com"},
                   "twitch": {"twitch.tv", "www.twitch.tv"},
                   "tiktok": {"tiktok.com", "www.tiktok.com"}}
        if url.hostname.lower() not in allowed[platform] or url.port not in (None, 443):
            raise ValueError("Bitte einen direkten Profillink der gewählten Plattform verwenden.")
        parts = url.path.strip("/").split("/")
        if platform == "youtube" and len(parts) == 2 and parts[0] == "channel":
            value = parts[1]
        elif len(parts) == 1:
            value = parts[0]
        else:
            raise ValueError("Bitte das Kanalprofil verlinken, keinen einzelnen Beitrag oder Stream.")
    if platform == "youtube" and re.fullmatch(r"@[\w.-]{3,30}", value):
        return value
    return validate_source(platform, value.lstrip("@") if platform != "youtube" else value)


async def resolve_source_account(session, platform: str, value: str) -> str:
    """Resolve a YouTube handle once; all requests use a fixed official hostname.

    A channel ID remains a stable, offline-compatible alternative if YouTube's
    public profile metadata changes or asks for consent.
    """
    account = normalize_source_account(platform, value)
    if platform != "youtube" or not account.startswith("@"):
        return account
    api_key = os.getenv("YOUTUBE_API_KEY")
    if api_key:
        try:
            async with session.get("https://www.googleapis.com/youtube/v3/channels",
                                   params={"part": "id", "forHandle": account, "key": api_key},
                                   allow_redirects=False, timeout=aiohttp.ClientTimeout(total=15)) as response:
                if response.status != 200:
                    raise ValueError("YouTube-API konnte das Profil nicht auflösen. API-Freigabe prüfen oder UC-Kanal-ID verwenden.")
                body = await response.json()
            matches = body.get("items", [])
            if len(matches) != 1:
                raise ValueError("YouTube hat kein eindeutiges Kanalprofil zu diesem Namen gefunden.")
            return validate_source("youtube", matches[0].get("id", ""))
        except (aiohttp.ClientError, asyncio.TimeoutError) as exc:
            # ClientResponseError URLs may contain the private API key.
            raise ValueError("YouTube-Auflösung derzeit nicht erreichbar. Bitte erneut versuchen oder UC-Kanal-ID verwenden.") from None
    async with session.get("https://www.youtube.com/" + quote(account, safe="@"),
                           allow_redirects=False, timeout=aiohttp.ClientTimeout(total=15)) as response:
        if response.status != 200:
            raise ValueError("YouTube konnte das Profil nicht auflösen. Bitte die UC-Kanal-ID eintragen.")
        data = bytearray()
        async for chunk in response.content.iter_chunked(65536):
            data.extend(chunk)
            if len(data) > 2_000_000:
                raise ValueError("YouTube-Profilantwort zu groß. Bitte die UC-Kanal-ID verwenden.")
    html = bytes(data).decode("utf-8", errors="replace")
    match = re.search(r'"externalId"\s*:\s*"(UC[A-Za-z0-9_-]{22})"', html)
    if not match:
        match = re.search(r'<meta\s+itemprop="channelId"\s+content="(UC[A-Za-z0-9_-]{22})"', html)
    if not match:
        raise ValueError("YouTube-Kanal-ID nicht gefunden. Bitte die UC-Kanal-ID statt des Profillinks verwenden.")
    return validate_source("youtube", match.group(1))


def thumbnail(value: str) -> str:
    if not isinstance(value, str) or not value:
        return ""
    try:
        return public_url(value)
    except ValueError:
        return ""


def youtube_items(xml: bytes) -> list[Item]:
    if len(xml) > 1_000_000:
        raise ValueError("YouTube-Feed ist unerwartet groß.")
    ns = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015", "media": "http://search.yahoo.com/mrss/"}
    root = ElementTree.fromstring(xml)
    if root.tag != "{http://www.w3.org/2005/Atom}feed":
        raise ValueError("YouTube-Antwort ist kein Atom-Feed.")
    result = []
    creator = root.findtext("a:author/a:name", default="", namespaces=ns) or root.findtext("a:title", default="", namespaces=ns)
    for entry in root.findall("a:entry", ns):
        video = entry.findtext("yt:videoId", default="", namespaces=ns)
        if re.fullmatch(r"[A-Za-z0-9_-]{11}", video):
            preview = entry.find("media:group/media:thumbnail", ns)
            result.append(Item(video, entry.findtext("a:title", default="Neues Video", namespaces=ns)[:250],
                               f"https://www.youtube.com/watch?v={video}", entry.findtext("a:author/a:name", default=creator, namespaces=ns)[:150],
                               thumbnail_url=thumbnail(preview.get("url", "")) if preview is not None else ""))
    return result


def twitch_login() -> tuple[str, str, float] | None:
    """Client id, access and its end for the streamer's own channel, as connected on the website.

    The chat bot owns this file and keeps the sign-in fresh. This side only reads: a renewal key works a
    single time, so a second program that renews would end the sign-in for both. Accounts of the two bots
    are left out on purpose: whoever disconnects the channel also ends the messages in Discord.
    """
    try:
        data = json.loads(control_path().with_name("social-zugang.json").read_text(encoding="utf-8"))
        token = (data.get("tokens") or {}).get("twitch:kanal") or {}
        if not token.get("client_id") or not token.get("access_token"):
            return None
        return token["client_id"], token["access_token"], float(token.get("expires_at") or 0)
    except FileNotFoundError:
        return None
    except (OSError, ValueError, TypeError, AttributeError):
        raise AccessMissing("Die gespeicherte Twitch-Anmeldung ist nicht lesbar.") from None


@dataclass(frozen=True)
class YouTubeView:
    """What the chat bot last saw on the connected YouTube channel. It asks YouTube anyway, so reading it costs none of the daily units."""
    state: str = "fehlt"          # "da", "fehlt", "hilfe": the person must do something, "gestoert": nobody has looked for a while
    channel: str = ""
    looked: float = 0.0           # 0: not yet since connecting
    streams: tuple[Item, ...] = ()
    planned: frozenset = frozenset()
    planned_at: float = 0.0

    def of(self, account):
        """This view answers for that channel."""
        return self.state == "da" and self.looked > 0 and self.channel == account


def youtube_view() -> YouTubeView:
    db = None
    try:
        path = control_path().with_name("social.sqlite")
        if not path.is_file():
            return YouTubeView()
        db = sqlite3.connect(path.absolute().as_uri() + "?mode=ro", uri=True, timeout=.5)
        row = db.execute("SELECT status,account_id,account_name,updated FROM social_connections WHERE slot='youtube:kanal'").fetchone()
        if not row or row[0] not in {"verbunden", "fehler"}:
            return YouTubeView()
        status, channel, name, updated = row
        if status == "fehler":
            return YouTubeView("hilfe", channel)
        note = db.execute("SELECT value FROM social_meta WHERE key='youtube_live'").fetchone()
        note = json.loads(note[0]) if note else {}
        if note.get("channel") != channel:
            note = {}
        looked, fresh = float(note.get("looked") or 0), time.time() - LOOK_EXPIRES
        state = "da" if max(looked, updated) > fresh else "gestoert"
        if looked <= fresh:  # Also right after a restart of the chat bot: what it saw hours ago says nothing about now.
            return YouTubeView(state, channel)
        streams = tuple(Item(s["id"], (s["title"] or "Livestream")[:250], f"https://www.youtube.com/watch?v={s['id']}", name[:150], "live", thumbnail(s.get("picture", "")))
                        for s in note.get("streams") or [] if re.fullmatch(r"[A-Za-z0-9_-]{11}", s["id"]))
        return YouTubeView(state, channel, looked, streams, frozenset(note.get("planned") or []), float(note.get("planned_at") or 0))
    except (sqlite3.Error, OSError, ValueError, TypeError, AttributeError, KeyError):
        return YouTubeView("gestoert")
    finally:
        if db:
            db.close()


class Fetcher:
    def __init__(self, session: aiohttp.ClientSession, auth_path: Path | None = None):
        self.session = session
        self.refused = None  # The Twitch access that was turned down last. A new one starts without a stain.
        self.token = None
        self.expires = 0.0
        self.validated = 0.0
        self.tiktok_auth_path = auth_path
        self.tiktok_auth = {}
        if auth_path and auth_path.exists():
            self.tiktok_auth = json.loads(auth_path.read_text(encoding="utf-8"))

    async def tiktok_access_token(self, force=False):
        token = self.tiktok_auth.get("access_token") or os.getenv("TIKTOK_ACCESS_TOKEN")
        expires = self.tiktok_auth.get("expires_at", 0)
        if token and not force and (not expires or time.time() < expires - 60):
            return token
        refresh = self.tiktok_auth.get("refresh_token") or os.getenv("TIKTOK_REFRESH_TOKEN")
        client_key, secret = os.getenv("TIKTOK_CLIENT_KEY"), os.getenv("TIKTOK_CLIENT_SECRET")
        if not refresh or not client_key or not secret:
            raise AccessMissing("TikTok benötigt einen freigegebenen Nutzerzugang mit video.list; Token später einrichten.")
        async with self.session.post("https://open.tiktokapis.com/v2/oauth/token/", data={
            "client_key": client_key, "client_secret": secret, "grant_type": "refresh_token", "refresh_token": refresh
        }) as response:
            response.raise_for_status()
            body = await response.json()
        if not body.get("access_token"):
            raise ValueError("TikTok konnte den Zugang nicht erneuern.")
        self.tiktok_auth = {"access_token": body["access_token"], "refresh_token": body.get("refresh_token", refresh),
                            "expires_at": time.time() + int(body["expires_in"])}
        if self.tiktok_auth_path:
            temporary = self.tiktok_auth_path.with_suffix(".tmp")
            temporary.write_text(json.dumps(self.tiktok_auth), encoding="utf-8")
            temporary.replace(self.tiktok_auth_path)
        return body["access_token"]

    async def tiktok(self, account: str) -> list[Item]:
        account = validate_source("tiktok", account)
        for attempt in range(2):
            token = await self.tiktok_access_token(force=attempt > 0)
            async with self.session.post("https://open.tiktokapis.com/v2/video/list/", params={
                "fields": "id,title,video_description,share_url,create_time,cover_image_url"
            }, headers={"Authorization": f"Bearer {token}"}, json={"max_count": 20}) as response:
                if response.status == 401 and attempt == 0:
                    continue
                response.raise_for_status()
                body = await response.json()
            error = body.get("error", {}).get("code", "ok")
            if error in {"access_token_invalid", "access_token_expired"} and attempt == 0:
                continue
            if error != "ok":
                raise ValueError("TikTok hat die Videoabfrage abgelehnt. Freigabe und Scopes prüfen.")
            result = []
            for video in body.get("data", {}).get("videos", []):
                video_id = str(video.get("id", ""))
                if video_id.isdigit():
                    # Construct the canonical URL instead of trusting arbitrary response URLs.
                    result.append(Item(video_id, (video.get("title") or video.get("video_description") or "Neues TikTok-Video")[:250],
                                       f"https://www.tiktok.com/@{account}/video/{video_id}", account, "video", thumbnail(video.get("cover_image_url", ""))))
            return result
        return []

    async def youtube(self, account: str) -> list[Item]:
        validate_source("youtube", account)
        url = "https://www.youtube.com/xml/feeds/videos.xml?" + urlencode({"channel_id": account})
        async with self.session.get(url) as response:
            response.raise_for_status()
            data = bytearray()
            async for chunk in response.content.iter_chunked(65536):
                data.extend(chunk)
                if len(data) > 1_000_000:
                    raise ValueError("YouTube-Feed ist unerwartet groß.")
        items = youtube_items(bytes(data))
        # With a Data API key, distinguish scheduled/live/completed broadcasts from uploads.
        # This prevents a stream getting both an upload and a live-start notification.
        api_key = os.getenv("YOUTUBE_API_KEY")
        if not api_key or not items:
            return items
        async with self.session.get("https://www.googleapis.com/youtube/v3/videos", params={
            "part": "snippet,liveStreamingDetails", "id": ",".join(item.id for item in items), "key": api_key
        }) as response:
            response.raise_for_status()
            body = await response.json()
        videos = {v["id"]: v for v in body["items"]}
        return [item for item in items if item.id in videos and not videos[item.id].get("liveStreamingDetails")
                and videos[item.id].get("snippet", {}).get("liveBroadcastContent", "none") == "none"]

    async def youtube_live(self, account: str) -> list[Item]:
        validate_source("youtube", account)
        view = await asyncio.to_thread(youtube_view)
        if view.of(account):
            return list(view.streams)
        key = os.getenv("YOUTUBE_API_KEY")
        if not key:
            raise AccessMissing({"fehlt": "YouTube ist noch nicht verbunden. Das geht auf der Website bei Social Media unter „Verbinden“.",
                                 "hilfe": "YouTube muss auf der Website unter „Verbinden“ geprüft werden.",
                                 "gestoert": "Der Chat-Bot hat länger nicht bei YouTube nachgesehen. Läuft das Profil Zentrale?"}.get(view.state)
                                or ("Auf der Website ist ein anderer YouTube-Kanal verbunden." if view.channel != account else "Der Chat-Bot sieht gleich zum ersten Mal nach."))
        async with self.session.get("https://www.googleapis.com/youtube/v3/search", params={
            "part": "snippet", "channelId": account, "type": "video", "eventType": "live", "maxResults": 50, "key": key
        }) as response:
            response.raise_for_status()
            body = await response.json()
        result = []
        for video in body["items"]:
            video_id = video.get("id", {}).get("videoId", "")
            snippet = video.get("snippet", {})
            if re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id) and snippet.get("channelId") == account:
                images = snippet.get("thumbnails", {})
                image = next((images[k].get("url", "") for k in ("maxres", "high", "medium", "default") if k in images), "")
                result.append(Item(video_id, snippet.get("title", "Livestream")[:250], f"https://www.youtube.com/watch?v={video_id}", snippet.get("channelTitle", account)[:150], "live", thumbnail(image)))
        return result

    @staticmethod
    def own_app():
        """An own Twitch app from the environment. Only needed where the chat bot of the website is not used."""
        return os.getenv("TWITCH_CLIENT_ID"), os.getenv("TWITCH_CLIENT_SECRET")

    def live_costs(self, account) -> bool:
        """Asking for a live stream with the own key takes 100 of 10,000 units a day. Everything else may be asked in every round."""
        return bool(os.getenv("YOUTUBE_API_KEY")) and not youtube_view().of(account)

    def access(self, sources=()) -> dict:
        """What the website may say about each platform: "da", "fehlt" or, if a sign-in exists but does not work, "gestoert" or "hilfe".

        youtube_andere: sources whose live streams stay unknown because another channel is connected.
        """
        if all(self.own_app()):
            twitch = "gestoert" if self.refused == self.own_app() else "da"
        else:
            try:
                login = twitch_login()
                twitch = "fehlt" if not login else "da" if login[1] != self.refused and login[2] > time.time() else "gestoert"
            except AccessMissing:
                twitch = "gestoert"
        view = YouTubeView("da") if os.getenv("YOUTUBE_API_KEY") else youtube_view()
        others = sorted({s["account"] for s in sources if s["platform"] == "youtube" and s.get("livestreams") and s["account"] != view.channel}) if view.channel else []
        renews = os.getenv("TIKTOK_CLIENT_KEY") and os.getenv("TIKTOK_CLIENT_SECRET") and (self.tiktok_auth.get("refresh_token") or os.getenv("TIKTOK_REFRESH_TOKEN"))
        ends = self.tiktok_auth.get("expires_at", 0)
        tiktok = renews or (self.tiktok_auth.get("access_token") or os.getenv("TIKTOK_ACCESS_TOKEN")) and (not ends or time.time() < ends - 60)
        return {"twitch": twitch, "tiktok": "da" if tiktok else "fehlt", "youtube_live": view.state, "youtube_andere": others}

    async def access_token(self):
        client_id, secret = self.own_app()
        now = time.monotonic()
        if self.token and now < self.expires and now - self.validated >= 3600:
            async with self.session.get(TWITCH_AUTH + "/validate", headers={"Authorization": f"OAuth {self.token}"}) as response:
                if response.status == 401:
                    self.token = None
                else:
                    response.raise_for_status()
                    self.validated = now
        if not self.token or now >= self.expires:
            async with self.session.post(TWITCH_AUTH + "/token", data={
                "client_id": client_id, "client_secret": secret, "grant_type": "client_credentials"
            }) as response:
                if response.status in (400, 401, 403):
                    self.refused = self.own_app()
                    raise AccessMissing("Twitch nimmt die eigene App nicht an. Bitte TWITCH_CLIENT_ID und TWITCH_CLIENT_SECRET prüfen.")
                response.raise_for_status()
                body = await response.json()
            self.token = body["access_token"]
            self.expires = now + max(0, int(body["expires_in"]) - 60)
            self.validated = now
        return client_id, self.token

    async def twitch(self, account: str) -> list[Item]:
        account = validate_source("twitch", account)
        for attempt in range(2):
            if all(self.own_app()):
                client_id, token = await self.access_token()
                mark = self.own_app()
            else:
                login = await asyncio.to_thread(twitch_login)
                if not login:
                    raise AccessMissing("Twitch ist noch nicht verbunden. Das geht auf der Website bei Social Media unter „Verbinden“.")
                client_id, token, _ = login
                mark = token
            async with self.session.get(TWITCH_API + "/streams", params={"user_login": account},
                                        headers={"Client-Id": client_id, "Authorization": f"Bearer {token}"}) as response:
                if response.status != 401:
                    response.raise_for_status()
                    body = await response.json()
                    self.refused = None
                    return self.twitch_items(account, body)
            self.token, self.refused = None, mark
            if attempt == 0:  # Perhaps it is being renewed right now.
                await asyncio.sleep(RENEWAL_PAUSE)
        # Never an empty list here: that would mean "not live" and cancel a waiting announcement.
        raise AccessMissing("Twitch nimmt die gespeicherte Anmeldung gerade nicht an. Läuft das Profil Zentrale?")

    @staticmethod
    def twitch_items(account, body) -> list[Item]:
        return [Item(str(s["id"]), str(s["title"])[:250], f"https://www.twitch.tv/{account}", str(s.get("user_name", account))[:150], "live",
                         thumbnail(s.get("thumbnail_url", "").replace("{width}", "1280").replace("{height}", "720"))) for s in body["data"]]


class Notifications:
    def __init__(self, store: Store, fetcher: Fetcher):
        self.store, self.fetcher = store, fetcher
        self.lock = asyncio.Lock()
        self.sighted = {}
        with self.store.db:
            self.store.db.execute("""CREATE TABLE IF NOT EXISTS notification_pending (
                guild INTEGER NOT NULL, source TEXT NOT NULL, item TEXT NOT NULL,
                first_seen REAL NOT NULL, due REAL NOT NULL,
                PRIMARY KEY (guild, source, item))""")

    @staticmethod
    def source_key(source: dict, live: bool = False) -> str:
        account = validate_source(source["platform"], source["account"])
        return f"{source['platform']}{'-live' if live else ''}:{account}"

    def next_due(self, guild: int, source: dict, live: bool = False) -> float | None:
        row = self.store.db.execute("SELECT MIN(due) FROM notification_pending WHERE guild=? AND source=?",
                                    (guild, self.source_key(source, live))).fetchone()
        return row[0] if row else None

    async def without_streams(self, guild: int, account: str, items: list[Item]) -> list[Item]:
        """YouTube's public feed lists live streams among the videos. Without this a stream would arrive twice."""
        video, stream = f"content:youtube:{account}:", f"content:youtube-live:{account}:"
        view, result = await asyncio.to_thread(youtube_view), []
        rows = self.store.db.execute("SELECT item FROM notification_pending WHERE guild=? AND source=?", (guild, f"youtube-live:{account}"))
        streams = {row[0] for row in rows}  # Waiting for its time, also while nobody knows whether it still runs.
        if view.of(account):
            streams |= {item.id for item in view.streams} | view.planned
        for item in items:
            if self.store.seen(guild, video + item.id):
                continue
            if self.store.seen(guild, stream + item.id):  # Already announced as a stream.
                self.store.mark(guild, video + item.id)
                continue
            if item.id in streams:  # The other check announces it. If that is impossible, the recording comes later as a video.
                continue
            # The feed can be faster than the chat bot: wait until it has looked once more, but never for long.
            first = self.sighted.setdefault((guild, item.id), time.time())
            if view.of(account) and min(view.looked, view.planned_at) <= first and time.time() - first < LOOK_EXPIRES:
                continue
            self.sighted.pop((guild, item.id), None)
            result.append(item)
        return result

    async def poll(self, guild: int, source: dict, send, live: bool = False, delay_seconds: int = 0):
        platform, account = source["platform"], source["account"]
        account = validate_source(platform, account)
        key = self.source_key(source, live)
        if source.get("enabled", True) is False:
            with self.store.db:
                self.store.db.execute("DELETE FROM notification_pending WHERE guild=? AND source=?", (guild, key))
            return
        delay = source.get("delay_seconds", delay_seconds)
        if not isinstance(delay, int) or isinstance(delay, bool) or not 0 <= delay <= 86400:
            raise ValueError("Stream-Verzögerung muss zwischen 0 und 86400 Sekunden liegen.")
        async with self.lock:
            items = await getattr(self.fetcher, "youtube_live" if live else platform)(account)
            is_stream = live or platform == "twitch"
            now = time.time()
            # Only a successful provider response may cancel ended streams.
            # Failed fetches leave scheduled announcements untouched for retry.
            if is_stream:
                current = {item.id for item in items}
                with self.store.db:
                    for row in self.store.db.execute("SELECT item FROM notification_pending WHERE guild=? AND source=?", (guild, key)).fetchall():
                        if row[0] not in current:
                            self.store.db.execute("DELETE FROM notification_pending WHERE guild=? AND source=? AND item=?", (guild, key, row[0]))
            # On first successful YouTube check, record the current feed without posting old uploads.
            # A Twitch stream already live at first startup is announced immediately.
            if platform in {"youtube", "tiktok"} and not live and not self.store.state(guild, f"seeded:{key}"):
                for item in items:
                    self.store.mark(guild, f"content:{key}:{item.id}")
                self.store.set_state(guild, f"seeded:{key}", "yes")
                return
            if platform == "youtube" and not live and source.get("livestreams"):
                items = await self.without_streams(guild, account, items)
            for item in reversed(items):
                delivery = f"content:{key}:{item.id}"
                if not self.store.seen(guild, delivery):
                    if live and now - float(self.store.state(guild, f"video-sent:{item.id}") or 0) < SAME_STREAM:
                        self.store.mark(guild, delivery)  # Sent as a video while the chat bot was away.
                        with self.store.db:
                            self.store.db.execute("DELETE FROM notification_pending WHERE guild=? AND source=? AND item=?", (guild, key, item.id))
                        continue
                    if is_stream:
                        with self.store.db:
                            self.store.db.execute("INSERT OR IGNORE INTO notification_pending VALUES (?,?,?,?,?)", (guild, key, item.id, now, now + delay))
                            # Editing the delay changes pending announcements as well.
                            self.store.db.execute("UPDATE notification_pending SET due=first_seen+? WHERE guild=? AND source=? AND item=?", (delay, guild, key, item.id))
                        row = self.store.db.execute("SELECT due FROM notification_pending WHERE guild=? AND source=? AND item=?", (guild, key, item.id)).fetchone()
                        if now < row[0]:
                            continue
                    public_url(item.url)
                    # Item comes from the current poll: title and thumbnail are
                    # refreshed after the waiting period, never taken from cache.
                    await send(platform, account, item)
                    self.store.mark(guild, delivery)
                    if platform == "youtube" and not live:
                        self.store.set_state(guild, f"video-sent:{item.id}", str(now))
                    with self.store.db:
                        self.store.db.execute("DELETE FROM notification_pending WHERE guild=? AND source=? AND item=?", (guild, key, item.id))
