"""A small YouTube and Google sign-in on this computer. Time is made up too, so a whole day takes seconds.

Follows the published rules: prices per request, one budget per day (midnight in California),
200 characters per message, chat streams that close after about ten seconds.
"""
from __future__ import annotations

import asyncio
import heapq
import itertools
import json
import re
import time
from datetime import datetime, timezone
from email.utils import formatdate
from zoneinfo import ZoneInfo

from aiohttp import web

CLIENT_ID, CLIENT_SECRET = "12345-test.apps.googleusercontent.com", "GOCSPX-nur-ein-Testwert"
SCOPE = "https://www.googleapis.com/auth/youtube"
PRICES = {("GET", "liveChat/messages"): 5, ("GET", "liveChat/messages/stream"): 5, ("POST", "liveChat/messages"): 20,
          ("DELETE", "liveChat/messages"): 20, ("POST", "liveChat/bans"): 200, ("DELETE", "liveChat/bans"): 200}


class FakeClock:
    """Everybody who sleeps waits until the test lets time pass."""

    def __init__(self, start="2026-12-30T18:00:00+01:00"):
        self.now = datetime.fromisoformat(start).timestamp()
        self.sleepers, self.events, self.order = [], [], itertools.count()
        self.actors = 1            # how many tasks must be asleep before time goes on

    def __call__(self):
        return self.now

    def at(self, moment, event):
        heapq.heappush(self.events, (moment, next(self.order), event))

    async def sleep(self, seconds):
        entry = [self.now + seconds, next(self.order), asyncio.get_running_loop().create_future()]
        heapq.heappush(self.sleepers, entry)
        try:
            await entry[2]
        finally:
            if entry in self.sleepers:
                self.sleepers.remove(entry)
                heapq.heapify(self.sleepers)

    async def quiet(self):
        """Wait (in real time) until everybody is asleep."""
        end = time.monotonic() + 8
        while time.monotonic() < end:
            for _ in range(200):   # much faster than a real pause, which takes 15 ms on Windows
                if len(self.sleepers) >= self.actors:
                    await asyncio.sleep(0)
                    await asyncio.sleep(0)
                    if len(self.sleepers) >= self.actors:
                        return
                await asyncio.sleep(0)
            await asyncio.sleep(.001)
        raise AssertionError(f"Nach 8 Sekunden schlafen nur {len(self.sleepers)} von {self.actors} Aufgaben.")

    def forward(self, moment):
        """Set the time and let everything planned until then happen."""
        while self.events and self.events[0][0] <= moment:
            when, _, event = heapq.heappop(self.events)
            self.now = max(self.now, when)
            event()
        self.now = max(self.now, moment)

    async def run(self, seconds):
        end = self.now + seconds
        while True:
            await self.quiet()
            if not self.sleepers or self.sleepers[0][0] > end:
                break
            entry = heapq.heappop(self.sleepers)
            self.forward(entry[0])
            if not entry[2].done():
                entry[2].set_result(None)
            await asyncio.sleep(0)
        self.forward(end)

    async def until(self, true, seconds=600, step=1):
        """Let time pass until something happened."""
        end = self.now + seconds
        while not true():
            if self.now >= end:
                raise AssertionError("Das ist nicht passiert.")
            await self.run(step)


def iso(moment):
    return datetime.fromtimestamp(moment, timezone.utc).isoformat().replace("+00:00", "Z")


class Refusal(Exception):
    def __init__(self, status, reason):
        self.status, self.reason = status, reason


class FakeYouTube:
    def __init__(self, clock, quota=10_000):
        self.clock, self.quota = clock, quota
        self.people = {"streamer": {"id": "UCstreamer", "title": "Beispielkanal", "handle": "@beispielkanal"},
                       "jarvis": {"id": "UCjarvis", "title": "Jarvis Bot", "handle": "@jarvisbot"},
                       "ultron": {"id": "UCultron", "title": "Ultron Bot", "handle": "@ultronbot"}}
        self.moderators = {"UCmod", "UCjarvis", "UCultron"}
        self.codes, self.access, self.refresh = {}, {}, {}
        self.revoked, self.dead = [], set()
        self.live, self.items, self.bans = None, [], {}
        self.others, self.planned = [], []  # more streams at the same time; ids of planned ones
        self.used, self.day, self.calls, self.troubles = 0, "", [], {}
        self.count = itertools.count(1)
        self.streams, self.stream_seconds, self.stream_real = True, 10, 0
        self.api_on, self.quiet_stream, self.other_ids, self.slow_insert = True, False, False, 0
        self.testing = False       # projects in "Testing": the sign-in ends after seven days
        self.scope, self.interval, self.token_life = SCOPE, 5, 3600
        self.list_wait, self.last_list = 3000, 0
        self.away = False

    # --- what a test does -----------------------------------------------------------
    def go_live(self, title="Bauen mit Freunden", *, video="video1", chat="chat1", viewers=12, chat_on=True, privacy="public"):
        self.live = {"id": video, "privacy": privacy, "chat": chat, "title": title, "viewers": viewers, "started": self.clock(), "chat_on": chat_on, "ended": 0}
        self.items = []

    def end_live(self):
        self.live["ended"] = self.clock()

    def write(self, name, text, *, person=None, kind="textMessageEvent", details=None, member=False, when=None, author=None):
        """A message by a viewer. The streamer and moderators are known by their channel."""
        person = person or "UC" + name.lstrip("@").lower()
        key, field = {"textMessageEvent": ("textMessageDetails", "messageText"), "superChatEvent": ("superChatDetails", "userComment"),
                      "memberMilestoneChatEvent": ("memberMilestoneChatDetails", "userComment")}.get(kind, ("", ""))
        item = {"kind": "youtube#liveChatMessage", "id": f"LCC.{next(self.count)}",
                "snippet": {"type": kind, "liveChatId": self.live["chat"], "publishedAt": iso(when or self.clock()), "authorChannelId": person,
                            **({key: {field: text}} if key else {}), **(details or {})},
                "authorDetails": {"channelId": person, "displayName": name, "isChatOwner": person == "UCstreamer",
                                  "isChatModerator": person in self.moderators, "isChatSponsor": member, **(author or {})}}
        self.items.append(item)
        return item["id"]

    def banned(self, person, name, seconds=0, by="UCmod", by_name="@Moderator"):
        details = {"bannedUserDetails": {"channelId": person, "displayName": name}, "banType": "temporary" if seconds else "permanent"}
        if seconds:
            details["banDurationSeconds"] = str(seconds)
        self.write(by_name, "", person=by, kind="userBannedEvent", details={"userBannedDetails": details})

    def answer(self, account, yes=True):
        """The person types the code at Google."""
        code = next(c for c in self.codes.values() if c["state"] == "wartet")
        code["state"], code["account"] = "ja" if yes else "nein", account

    def trouble(self, method, path, *reasons):
        """The next requests of this kind fail with (status, reason)."""
        self.troubles.setdefault((method, path), []).extend(reasons)

    def asked(self, method=None, path=None, since=0):
        return [c for c in self.calls if (method in (None, c[1])) and (path in (None, c[2])) and c[0] >= since]

    def texts(self, person=None):
        return [i["snippet"]["textMessageDetails"]["messageText"] for i in self.items
                if "textMessageDetails" in i["snippet"] and person in (None, i["authorDetails"]["channelId"])]

    def tokens_for(self, account):
        """A sign-in as it is stored after connecting."""
        number = next(self.count)
        access, refresh = f"ya29.geheim-{account}-{number}", f"1//geheim-{account}-{number}"
        self.access[access], self.refresh[refresh] = (account, self.clock() + self.token_life), account
        return {"access_token": access, "refresh_token": refresh, "expires": self.clock() + self.token_life, "since": self.clock(), "ends": 0,
                "account_id": self.people[account]["id"], "account_name": self.people[account]["title"], "handle": self.people[account]["handle"][1:]}

    # --- server -----------------------------------------------------------------------------
    async def __aenter__(self):
        app = web.Application()
        app.router.add_post("/device/code", self.device_code)
        app.router.add_post("/token", self.token)
        app.router.add_post("/revoke", self.revoke)
        app.router.add_route("*", "/youtube/v3/{path:.+}", self.data)
        app.on_response_prepare.append(self.stamp)
        self.runner = web.AppRunner(app, access_log=None, shutdown_timeout=.2)
        await self.runner.setup()
        site = web.TCPSite(self.runner, "127.0.0.1", 0)
        await site.start()
        self.auth = f"http://127.0.0.1:{site._server.sockets[0].getsockname()[1]}"
        self.api = self.auth + "/youtube/v3"
        return self

    async def __aexit__(self, *_):
        await self.runner.cleanup()

    async def stamp(self, request, response):
        response.headers["Date"] = formatdate(self.clock(), usegmt=True)

    # --- Google sign-in ------------------------------------------------------------------------
    async def device_code(self, request):
        form = await request.post()
        if form.get("client_id") != CLIENT_ID:
            return web.json_response({"error": "invalid_client"}, status=401)
        if form.get("scope") != SCOPE:
            return web.json_response({"error": "invalid_scope"}, status=400)
        number = next(self.count)
        self.codes[f"geraet-{number}"] = {"user": f"WWWW-{number:04}", "state": "wartet", "account": "", "until": self.clock() + 1800, "slow": 0}
        return web.json_response({"device_code": f"geraet-{number}", "user_code": f"WWWW-{number:04}", "verification_url": "https://www.google.com/device",
                                  "expires_in": 1800, "interval": self.interval})

    async def token(self, request):
        form = await request.post()
        if form.get("client_id") != CLIENT_ID or form.get("client_secret") != CLIENT_SECRET:
            return web.json_response({"error": "invalid_client", "error_description": "The OAuth client was not found."}, status=401)
        if form.get("grant_type") == "refresh_token":
            account = self.refresh.get(form.get("refresh_token"))
            if not account or form["refresh_token"] in self.dead:
                return web.json_response({"error": "invalid_grant", "error_description": "Token has been expired or revoked."}, status=400)
            access = f"ya29.geheim-{account}-{next(self.count)}"
            self.access[access] = (account, self.clock() + self.token_life)
            return web.json_response({"access_token": access, "expires_in": self.token_life, "scope": self.scope, "token_type": "Bearer"})
        code = self.codes.get(form.get("device_code"))
        if form.get("grant_type") != "urn:ietf:params:oauth:grant-type:device_code" or not code or code["state"] == "benutzt":
            return web.json_response({"error": "invalid_grant"}, status=400)
        if code["state"] == "wartet":
            if self.clock() - code["slow"] < self.interval - .5:
                return web.json_response({"error": "slow_down"}, status=403)
            code["slow"] = self.clock()
            return web.json_response({"error": "authorization_pending"}, status=428)
        if code["state"] == "nein":
            return web.json_response({"error": "access_denied"}, status=403)
        code["state"] = "benutzt"
        fresh = self.tokens_for(code["account"])
        extra = {"refresh_token_expires_in": 7 * 86400} if self.testing else {}
        return web.json_response({"access_token": fresh["access_token"], "refresh_token": fresh["refresh_token"], "expires_in": self.token_life,
                                  "scope": self.scope, "token_type": "Bearer", **extra})

    async def revoke(self, request):
        form = await request.post()
        account = self.refresh.get(form.get("token"))
        if not account:
            return web.json_response({"error": "invalid_token"}, status=400)
        self.revoked.append(account)
        self.dead |= {token for token, who in self.refresh.items() if who == account}
        self.access = {token: value for token, value in self.access.items() if value[0] != account}
        return web.json_response({})

    # --- YouTube ----------------------------------------------------------------------------------
    async def data(self, request):
        method, path = request.method, request.match_info["path"]
        try:
            return await self.checked(request, method, path)
        except Refusal as exc:
            error = {"error": {"code": exc.status, "message": "Text mit https://geheim.example/?key=abc", "status": "PERMISSION_DENIED",
                               "errors": [{"message": "Text", "domain": "youtube.liveChat", "reason": exc.reason}]}}
            return web.json_response([error] if path.endswith("/stream") else error, status=exc.status)

    async def checked(self, request, method, path):
        if self.away:              # the line is cut without an answer
            request.transport.close()
            return web.Response()
        cost, now = PRICES.get((method, path), 1), self.clock()
        self.calls.append((now, method, path, cost))
        day = datetime.fromtimestamp(now, ZoneInfo("America/Los_Angeles")).date().isoformat()
        if day != self.day:
            self.day, self.used = day, 0
        account, until = self.access.get(request.headers.get("Authorization", "").removeprefix("Bearer "), (None, 0))
        if not account or until <= now:
            self.used += 1
            raise Refusal(401, "authError")
        if not self.api_on:
            raise Refusal(403, "accessNotConfigured")
        if self.used + cost > self.quota:
            raise Refusal(403, "quotaExceeded")
        self.used += cost
        waiting = self.troubles.get((method, path))
        if waiting:
            raise Refusal(*waiting.pop(0))
        work = {("GET", "channels"): self.channels, ("GET", "liveBroadcasts"): self.broadcasts, ("GET", "videos"): self.videos,
                ("GET", "liveChat/messages"): self.listing, ("GET", "liveChat/messages/stream"): self.streaming, ("POST", "liveChat/messages"): self.insert,
                ("DELETE", "liveChat/messages"): self.delete, ("POST", "liveChat/bans"): self.ban, ("DELETE", "liveChat/bans"): self.unban}.get((method, path))
        if not work:
            raise Refusal(404, "notFound")
        return await work(request, account)

    async def channels(self, request, account):
        assert request.query["mine"] == "true"
        person = self.people[account]
        items = [{"id": person["id"], "snippet": {"title": person["title"], "customUrl": person["handle"]}}] if person else []
        return web.json_response({"items": items})

    async def broadcasts(self, request, account):
        if "mine" in request.query:
            raise Refusal(400, "incompatibleParameters")
        if request.query["broadcastStatus"] == "upcoming":
            return web.json_response({"items": [{"id": video, "snippet": {}, "status": {"lifeCycleStatus": "ready", "privacyStatus": "public"}} for video in self.planned]})
        assert request.query["broadcastStatus"] == "active"
        running = [live for live in (self.live, *self.others) if live and not live["ended"] and account == "streamer"]
        return web.json_response({"items": [{"id": live["id"], "snippet": {"title": live["title"], "actualStartTime": iso(live["started"]),
                                                                          **({"liveChatId": live["chat"]} if live["chat_on"] else {})},
                                             "status": {"lifeCycleStatus": live.get("cycle", "live"), "privacyStatus": live["privacy"]}} for live in running]})

    async def videos(self, request, account):
        live = self.live
        if not live or request.query["id"] != live["id"]:
            return web.json_response({"items": []})
        details = {"actualStartTime": iso(live["started"]), "concurrentViewers": str(live["viewers"])}
        if live["ended"]:
            details["actualEndTime"] = iso(live["ended"])
        elif live["chat_on"]:
            details["activeLiveChatId"] = live["chat"]
        return web.json_response({"items": [{"id": live["id"], "snippet": {"title": live["title"], "categoryId": "20"}, "liveStreamingDetails": details}]})

    def running(self, chat):
        if not self.live or chat != self.live["chat"]:
            raise Refusal(404, "liveChatNotFound")
        if not self.live["chat_on"]:
            raise Refusal(403, "liveChatDisabled")
        if self.live["ended"]:
            raise Refusal(403, "liveChatEnded")

    def page(self, token):
        """Without a token up to 75 older messages arrive first."""
        if token and not re.fullmatch(rf"{re.escape(self.live['id'])}\.\d+", token):
            raise Refusal(400, "pageTokenInvalid")
        start = int(token.rsplit(".", 1)[1]) if token else max(0, len(self.items) - 75)
        return {"kind": "youtube#liveChatMessageListResponse", "nextPageToken": f"{self.live['id']}.{len(self.items)}", "items": self.items[start:]}

    async def listing(self, request, account):
        self.running(request.query["liveChatId"])
        if self.clock() - self.last_list < self.list_wait / 1000:
            raise Refusal(403, "rateLimitExceeded")
        self.last_list = self.clock()
        return web.json_response({**self.page(request.query.get("pageToken")), "pollingIntervalMillis": self.list_wait})

    async def streaming(self, request, account):
        self.running(request.query["liveChatId"])
        if not self.streams:
            raise Refusal(403, "forbidden")
        page = self.page(request.query.get("pageToken"))
        response = web.StreamResponse(headers={"Content-Type": "application/json; charset=UTF-8"})
        await response.prepare(request)
        if self.quiet_stream:
            self.clock.forward(self.clock() + 2)
            await response.write_eof()
            return response
        raw = b"[" + json.dumps(page, ensure_ascii=False, indent=1).encode()
        for start in range(0, len(raw), 700):  # Cut anywhere, also inside an umlaut.
            await response.write(raw[start:start + 700])
        await self.arrive(10)
        steps = range(self.stream_seconds) if not self.stream_real else range(int(self.stream_real / .01))
        for _ in steps:
            if self.stream_real:
                await asyncio.sleep(.01)
            else:
                self.clock.forward(self.clock() + 1)
            if not self.live or self.live["ended"]:
                error = {"error": {"code": 403, "errors": [{"reason": "liveChatEnded"}]}}
                await response.write(b"\r\n," + json.dumps(error).encode())
                break
            fresh = self.page(page["nextPageToken"])
            if fresh["items"]:
                page = fresh
                await response.write(b"\r\n," + json.dumps(page).encode())
                await self.arrive(3)
        await response.write(b"]")
        return response

    @staticmethod
    async def arrive(rounds):
        """Let the other side read before made-up time goes on."""
        for _ in range(rounds):
            await asyncio.sleep(0)

    def allowed(self, account):
        return account == "streamer" or self.people[account]["id"] in self.moderators

    async def insert(self, request, account):
        body = (await request.json())["snippet"]
        self.running(body["liveChatId"])
        text = body["textMessageDetails"]["messageText"]
        if body["type"] != "textMessageEvent" or not text or len(text.encode("utf-16-le")) // 2 > 200:
            raise Refusal(400, "INVALID_REQUEST_METADATA")
        identity = self.write(self.people[account]["handle"], text, person=self.people[account]["id"])
        if self.slow_insert:
            await asyncio.sleep(self.slow_insert)
        return web.json_response({"id": "LCC.anders" if self.other_ids else identity, "snippet": {"type": "textMessageEvent"}})

    async def delete(self, request, account):
        item = next((i for i in self.items if i["id"] == request.query["id"]), None)
        if not item:
            raise Refusal(404, "liveChatMessageNotFound")
        if not self.allowed(account) or item["authorDetails"]["isChatOwner"] or item["authorDetails"]["isChatModerator"]:
            raise Refusal(403, "forbidden")
        item["snippet"] = {key: item["snippet"][key] for key in ("liveChatId", "authorChannelId", "publishedAt")} | {"type": "tombstone"}
        return web.Response(status=204)

    async def ban(self, request, account):
        body = (await request.json())["snippet"]
        self.running(body["liveChatId"])
        person, kind = body["bannedUserDetails"]["channelId"], body["type"]
        if not self.allowed(account) or self.bans.get(person, {}).get("type") == "permanent":
            raise Refusal(403, "insufficientPermissions")
        if person in self.moderators or person == "UCstreamer":
            raise Refusal(403, "liveChatBanInsertionNotAllowed")
        seconds = body.get("banDurationSeconds")
        if (kind == "temporary") != isinstance(seconds, str) or seconds and not 1 <= int(seconds) <= 86400:
            raise Refusal(400, "INVALID_REQUEST_METADATA")
        identity = f"bann-{next(self.count)}"
        self.bans[person] = {"id": identity, "type": kind, "seconds": seconds}
        self.banned(person, "@Wer", int(seconds or 0), by=self.people[account]["id"], by_name=self.people[account]["handle"])
        return web.json_response({"id": identity, "snippet": body})

    async def unban(self, request, account):
        person = next((p for p, b in self.bans.items() if b["id"] == request.query["id"]), None)
        if not person or self.bans[person]["type"] != "permanent":
            raise Refusal(400, "invalidLiveChatBanId")
        del self.bans[person]
        return web.Response(status=204)
