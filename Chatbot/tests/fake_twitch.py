"""A small Twitch on this computer: sign-in, Helix and the EventSub WebSocket. Only made-up accounts.

It follows the documented behaviour including the unpleasant parts: a renewal key works once and
using it again ends the whole sign-in, events arrive at least once, only the first ten seconds of a
connection may pass without a subscription.
"""
from __future__ import annotations

import asyncio
import json
import secrets
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone

from aiohttp import WSMsgType, web

CLIENT_ID = "fakeclientid0123456789"
KANAL, JARVIS, ULTRON, VIEWER, MODERATOR = "1001", "1002", "1003", "2001", "2002"


def iso(offset=0.0):
    # Twitch sends nanoseconds.
    return (datetime.now(timezone.utc) + timedelta(seconds=offset)).strftime("%Y-%m-%dT%H:%M:%S.%f") + "123Z"


class FakeTwitch:
    def __init__(self):
        self.users = {KANAL: ("streamer", "Streamer"), JARVIS: ("jarviskonto", "JarvisKonto"), ULTRON: ("ultronkonto", "UltronKonto"),
                      VIEWER: ("max_muster", "Max_Muster"), MODERATOR: ("moni", "Moni")}
        self.client_ids, self.client_secret = {CLIENT_ID}, None   # a secret makes the app "confidential"
        self.lifetime, self.interval, self.code_lasts = 14400.0, 0.02, 1800.0
        self.keepalive = 10.0
        self.devices, self.access, self.renewal = {}, {}, {}
        self.used_renewals = {}
        self.moderators = set()          # user ids that moderate the channel, besides the owner
        self.live, self.title, self.game, self.viewers = None, "Testtitel", "Testspiel", 7
        self.stream_id = "s1"
        self.messages, self.bans, self.unbans, self.deleted, self.shoutouts, self.subscriptions = [], [], [], [], [], []
        self.banned, self.protected = {}, set()
        self.drop = {}                   # user id -> drop reason for messages
        self.broken = defaultdict(list)  # path -> next answers: (status, body) | "hang" | "lost"
        self.calls = Counter()
        self.sockets, self.handover, self.silent, self.echo = {}, {}, False, True
        self.sub_status = {}             # subscription type -> status instead of 202
        self.pings = 0
        self.runner = self.site = None

    # --- life cycle ------------------------------------------------------------------
    async def __aenter__(self):
        await self.open()
        return self

    async def __aexit__(self, *_):
        await self.shut()

    async def open(self, port=0):
        app = web.Application(middlewares=[self.faults])
        app.router.add_post("/oauth2/device", self.device)
        app.router.add_post("/oauth2/token", self.token)
        app.router.add_get("/oauth2/validate", self.validate)
        app.router.add_post("/oauth2/revoke", self.revoke)
        app.router.add_get("/helix/users", self.get_users)
        app.router.add_get("/helix/streams", self.get_streams)
        app.router.add_get("/helix/channels", self.get_channels)
        app.router.add_get("/helix/moderation/channels", self.get_moderated)
        app.router.add_post("/helix/chat/messages", self.send_message)
        app.router.add_post("/helix/chat/shoutouts", self.shoutout)
        app.router.add_post("/helix/moderation/bans", self.ban)
        app.router.add_delete("/helix/moderation/bans", self.unban)
        app.router.add_delete("/helix/moderation/chat", self.delete_message)
        app.router.add_post("/helix/eventsub/subscriptions", self.subscribe)
        app.router.add_get("/ws", self.socket)
        self.runner = web.AppRunner(app, shutdown_timeout=.1)
        await self.runner.setup()
        self.site = web.TCPSite(self.runner, "127.0.0.1", port)
        await self.site.start()
        self.port = self.site._server.sockets[0].getsockname()[1]

    async def shut(self):
        for ws in list(self.sockets.values()):
            await ws.close()
        await self.runner.cleanup()

    @property
    def base(self):
        return f"127.0.0.1:{self.port}"

    @web.middleware
    async def faults(self, request, handler):
        self.calls[f"{request.method} {request.path}"] += 1
        if self.broken[request.path]:
            fault = self.broken[request.path].pop(0)
            if fault == "hang":
                await asyncio.sleep(30)
            elif fault == "lost":        # Twitch did the work, but the answer never arrives.
                await handler(request)
                request.transport.abort()
                return web.Response()
            else:
                return web.json_response(fault[1], status=fault[0], headers=fault[2] if len(fault) > 2 else None)
        response = await handler(request)
        self.calls[response.status] += 1
        return response

    # --- sign-in -------------------------------------------------------------------------
    async def device(self, request):
        form = await request.post()
        if form.get("client_id") not in self.client_ids:
            return web.json_response({"status": 400, "message": "invalid client"}, status=400)
        code, user_code = secrets.token_hex(12), secrets.token_hex(4).upper()
        self.devices[code] = {"user_code": user_code, "scopes": form.get("scopes", "").split(), "user": None, "denied": False}
        return web.json_response({"device_code": code, "expires_in": self.code_lasts, "interval": self.interval, "user_code": user_code,
                                  "verification_uri": f"https://www.twitch.tv/activate?public=true&device-code={user_code}"})

    def confirm(self, user_code, user):
        """The person opens the page and allows it, signed in as `user`."""
        next(d for d in self.devices.values() if d["user_code"] == user_code)["user"] = user

    def deny(self, user_code):
        next(d for d in self.devices.values() if d["user_code"] == user_code)["denied"] = True

    def give(self, user, scopes, lifetime=None):
        access, renewal = "access-" + secrets.token_hex(8), "renew-" + secrets.token_hex(8)
        lifetime = self.lifetime if lifetime is None else lifetime
        self.access[access] = {"user": user, "scopes": list(scopes), "until": asyncio.get_running_loop().time() + lifetime}
        self.renewal[renewal] = {"user": user, "scopes": list(scopes), "access": access}
        return {"access_token": access, "refresh_token": renewal, "expires_in": lifetime, "scope": list(scopes), "token_type": "bearer"}

    async def token(self, request):
        form = await request.post()
        if form.get("client_id") not in self.client_ids:
            return web.json_response({"status": 400, "message": "invalid client"}, status=400)
        if form.get("grant_type") == "refresh_token":
            self.calls["renew"] += 1
            if self.client_secret and not form.get("client_secret"):
                return web.json_response({"status": 400, "message": "missing client secret"}, status=400)
            if self.client_secret and form.get("client_secret") != self.client_secret:
                return web.json_response({"status": 403, "message": "invalid client secret"}, status=403)
            key = form.get("refresh_token")
            if key in self.used_renewals:   # Reported behaviour: this ends everything for this person.
                self.calls["renewal used twice"] += 1
                self.end_sign_in(self.used_renewals[key])
            entry = self.renewal.pop(key, None)
            if not entry:
                return web.json_response({"error": "Bad Request", "status": 400, "message": "Invalid refresh token"}, status=400)
            self.used_renewals[key] = entry["user"]
            self.access.pop(entry["access"], None)
            await asyncio.sleep(.02)
            return web.json_response(self.give(entry["user"], entry["scopes"]))
        entry = self.devices.get(form.get("device_code"))
        if not entry:
            return web.json_response({"status": 400, "message": "invalid device code"}, status=400)
        if entry["denied"]:
            return web.json_response({"status": 400, "message": "access_denied"}, status=400)
        if not entry["user"]:
            return web.json_response({"status": 400, "message": "authorization_pending"}, status=400)
        del self.devices[form["device_code"]]
        return web.json_response(self.give(entry["user"], entry["scopes"]))

    def end_sign_in(self, user):
        """Password changed or app disconnected."""
        self.access = {k: v for k, v in self.access.items() if v["user"] != user}
        self.renewal = {k: v for k, v in self.renewal.items() if v["user"] != user}

    def expire(self, user):
        for entry in self.access.values():
            if entry["user"] == user:
                entry["until"] = 0

    def who(self, request, scheme="Bearer"):
        entry = self.access.get(request.headers.get("Authorization", "").removeprefix(scheme + " "))
        return entry if entry and entry["until"] > asyncio.get_running_loop().time() else None

    async def validate(self, request):
        entry = self.who(request, "OAuth")
        if not entry:
            return web.json_response({"status": 401, "message": "invalid access token"}, status=401)
        return web.json_response({"client_id": CLIENT_ID, "login": self.users[entry["user"]][0], "scopes": entry["scopes"] or None,
                                  "user_id": entry["user"], "expires_in": int(entry["until"] - asyncio.get_running_loop().time())})

    async def revoke(self, request):
        form = await request.post()
        if not self.access.pop(form.get("token"), None):
            return web.json_response({"status": 400, "message": "Invalid token"}, status=400)
        return web.Response()

    # --- Helix ---------------------------------------------------------------------------------
    def allowed(self, request, *scopes, actor=None, moderator=False):
        """-> an error answer or None"""
        entry = self.who(request)
        if not entry or request.headers.get("Client-Id") not in self.client_ids:
            return web.json_response({"error": "Unauthorized", "status": 401, "message": "Invalid OAuth token"}, status=401)
        for scope in scopes:
            if scope not in entry["scopes"]:
                return web.json_response({"error": "Unauthorized", "status": 401, "message": f"Missing scope: {scope}"}, status=401)
        if actor is not None and actor != entry["user"]:
            return web.json_response({"error": "Unauthorized", "status": 401, "message": "The ID must match the user ID in the token"}, status=401)
        if moderator and entry["user"] != KANAL and entry["user"] not in self.moderators:
            return web.json_response({"error": "Forbidden", "status": 403, "message": "The user is not one of the broadcaster's moderators."}, status=403)
        return None

    def person(self, identity):
        login, name = self.users[identity]
        return {"id": identity, "login": login, "display_name": name}

    async def get_users(self, request):
        error = self.allowed(request)
        if error:
            return error
        wanted = [i for i, (login, _) in self.users.items() if i == request.query.get("id") or login == request.query.get("login")]
        return web.json_response({"data": [self.person(i) for i in wanted]})

    async def get_streams(self, request):
        wanted = request.query.get("user_login", "streamer").lower() == "streamer"
        return self.allowed(request) or web.json_response({"data": [] if not self.live or not wanted else [{
            "id": self.stream_id, "user_login": "streamer", "user_name": "Streamer", "user_id": KANAL,
            "thumbnail_url": "https://static-cdn.example/live_user_streamer-{width}x{height}.jpg", "type": "live", "title": self.title, "game_name": self.game, "viewer_count": self.viewers, "started_at": self.live}]})

    async def get_channels(self, request):
        return self.allowed(request) or web.json_response({"data": [{"broadcaster_id": KANAL, "title": self.title, "game_name": self.game}]})

    async def get_moderated(self, request):
        user = request.query.get("user_id")
        error = self.allowed(request, "user:read:moderated_channels", actor=user)
        if error:
            return error
        if not request.query.get("after"):  # The channel is on the second page.
            return web.json_response({"data": [{"broadcaster_id": "9999"}], "pagination": {"cursor": "seite2"}})
        return web.json_response({"data": [{"broadcaster_id": KANAL}] if user in self.moderators else [], "pagination": {}})

    async def send_message(self, request):
        body = await request.json()
        error = self.allowed(request, "user:write:chat", actor=body["sender_id"])
        if error:
            return error
        if len(body["message"]) > 500:
            return web.json_response({"status": 422, "message": "The message is too large"}, status=422)
        identity, sender = "m-" + secrets.token_hex(6), body["sender_id"]
        reason = self.drop.get(sender)
        if not reason and self.messages and self.messages[-1]["text"] == body["message"]:
            reason = "msg_duplicate"
        if reason:
            return web.json_response({"data": [{"message_id": "", "is_sent": False, "drop_reason": {"code": reason, "message": reason}}]})
        self.messages.append({"id": identity, "sender": sender, "text": body["message"], "reply": body.get("reply_parent_message_id", ""),
                              "time": asyncio.get_running_loop().time()})
        if self.echo:  # The event is faster than the answer to the request.
            await self.chat(sender, body["message"], identity=identity)
            await asyncio.sleep(.01)
        return web.json_response({"data": [{"message_id": identity, "is_sent": True, "drop_reason": None}]})

    async def shoutout(self, request):
        error = self.allowed(request, "moderator:manage:shoutouts", actor=request.query["moderator_id"], moderator=True)
        if error:
            return error
        if not self.live:
            return web.json_response({"status": 400, "message": "The broadcaster is not live"}, status=400)
        self.shoutouts.append(request.query["to_broadcaster_id"])
        return web.Response(status=204)

    async def ban(self, request):
        data, moderator = (await request.json())["data"], request.query["moderator_id"]
        error = self.allowed(request, "moderator:manage:banned_users", actor=moderator, moderator=True)
        if error:
            return error
        person, seconds = data["user_id"], data.get("duration")
        if person == KANAL or person in self.moderators or person in self.protected:
            return web.json_response({"status": 400, "message": "The user specified in the user_id field may not be put in a timeout."}, status=400)
        if self.banned.get(person) == "bann":
            return web.json_response({"status": 400, "message": "The user specified in the user_id field is already banned."}, status=400)
        self.banned[person] = "pause" if seconds else "bann"
        self.bans.append({"user": person, "seconds": seconds, "reason": data.get("reason", ""), "by": moderator})
        await self.moderated("timeout" if seconds else "ban", person, moderator, seconds, data.get("reason", ""))
        return web.json_response({"data": [{"user_id": person, "end_time": iso(seconds) if seconds else None}]})

    async def unban(self, request):
        person, moderator = request.query["user_id"], request.query["moderator_id"]
        error = self.allowed(request, "moderator:manage:banned_users", actor=moderator, moderator=True)
        if error:
            return error
        state = self.banned.pop(person, None)
        if not state:
            return web.json_response({"status": 400, "message": "The user in the user_id query parameter is not banned."}, status=400)
        self.unbans.append({"user": person, "by": moderator})
        await self.moderated("untimeout" if state == "pause" else "unban", person, moderator)
        return web.Response(status=204)

    async def delete_message(self, request):
        error = self.allowed(request, "moderator:manage:chat_messages", actor=request.query["moderator_id"], moderator=True)
        if error:
            return error
        self.deleted.append(request.query.get("message_id", "ALLES"))
        return web.Response(status=204)

    async def subscribe(self, request):
        body = await request.json()
        condition, kind, session = body["condition"], body["type"], body["transport"]["session_id"]
        scopes = {"channel.chat.message": ("user:read:chat",),
                  "channel.moderate": ("moderator:read:blocked_terms", "moderator:read:chat_settings", "moderator:read:unban_requests", "moderator:manage:banned_users",
                                       "moderator:manage:chat_messages", "moderator:read:warnings", "moderator:read:moderators", "moderator:read:vips")}.get(kind, ())
        error = self.allowed(request, actor=condition.get("user_id") or condition.get("moderator_user_id"))
        if error:
            return error
        if any(scope not in self.who(request)["scopes"] for scope in scopes):
            return web.json_response({"status": 403, "message": "subscription missing proper authorization"}, status=403)
        if kind in self.sub_status:
            return web.json_response({"status": self.sub_status[kind], "message": "no"}, status=self.sub_status[kind])
        if session not in self.sockets:
            return web.json_response({"status": 400, "message": "session does not exist"}, status=400)
        if any(s["type"] == kind and s["session"] == session for s in self.subscriptions):
            return web.json_response({"status": 409, "message": "subscription already exists"}, status=409)
        self.subscriptions.append({"type": kind, "version": body["version"], "session": session, "condition": condition})
        return web.json_response({"data": [{"id": secrets.token_hex(4), "status": "enabled"}], "total": 1}, status=202)

    # --- WebSocket ----------------------------------------------------------------------------------
    async def socket(self, request):
        ws = web.WebSocketResponse(autoping=False)
        await ws.prepare(request)
        old = self.handover.pop(request.query.get("weiter"), None)
        session = old or secrets.token_hex(8)
        before = self.sockets.get(session)
        self.sockets[session] = ws
        self.calls["socket"] += 1
        await self.raw(ws, "session_welcome", {"session": {"id": session, "status": "connected", "keepalive_timeout_seconds": self.keepalive,
                                                           "reconnect_url": None, "connected_at": iso()}})
        alive = asyncio.create_task(self.keep_alive(ws))
        try:
            async for message in ws:
                if message.type in (WSMsgType.TEXT, WSMsgType.BINARY):
                    self.calls["client spoke"] += 1
                    await ws.close(code=4001)
                elif message.type is WSMsgType.PONG:
                    self.pings += 1
        finally:
            alive.cancel()
            if self.sockets.get(session) is ws:
                del self.sockets[session]
                self.subscriptions = [s for s in self.subscriptions if s["session"] != session]
            del before
        return ws

    async def keep_alive(self, ws):
        await ws.ping()
        while not ws.closed:
            await asyncio.sleep(self.keepalive * .6)
            if not self.silent:
                await self.raw(ws, "session_keepalive", {})

    async def raw(self, ws, kind, payload, *, identity=None, topic=None):
        meta = {"message_id": identity or secrets.token_hex(8), "message_type": kind, "message_timestamp": iso()}
        if topic:
            meta.update(subscription_type=topic, subscription_version="1")
        try:
            await ws.send_str(json.dumps({"metadata": meta, "payload": payload}))
        except (ConnectionError, RuntimeError):
            pass

    async def notify(self, topic, event, *, identity=None, ws=None):
        identity = identity or secrets.token_hex(8)
        targets = [ws] if ws else [self.sockets[s["session"]] for s in self.subscriptions if s["type"] == topic and s["session"] in self.sockets]
        for target in targets:
            await self.raw(target, "notification", {"subscription": {"type": topic}, "event": event}, identity=identity, topic=topic)
        return bool(targets)

    async def chat(self, user, text, *, identity=None, badges=(), notice=None, ws=None, **extra):
        login, name = self.users[user]
        badges = list(badges) + (["broadcaster"] if user == KANAL else ["moderator"] if user in self.moderators else [])
        event = {"broadcaster_user_id": KANAL, "broadcaster_user_login": "streamer", "broadcaster_user_name": "Streamer",
                 "chatter_user_id": user, "chatter_user_login": login, "chatter_user_name": name, "message_id": identity or "c-" + secrets.token_hex(6),
                 "message": {"text": text, "fragments": [{"type": "text", "text": text}]}, "message_type": "text", "color": "",
                 "badges": [{"set_id": badge, "id": "1", "info": ""} for badge in badges], "reply": None,
                 "source_broadcaster_user_id": None, "source_message_id": None, "source_badges": None, **extra}
        await self.notify("channel.chat.message", event, identity=notice, ws=ws)
        return event["message_id"]

    async def moderated(self, action, user, moderator, seconds=None, reason="", notice=None):
        login, name = self.users[user]
        about = {"user_id": user, "user_login": login, "user_name": name}
        if action in ("timeout", "ban"):
            about["reason"] = reason
        if action == "timeout":
            about["expires_at"] = iso(seconds)
        await self.notify("channel.moderate", identity=notice, event={"broadcaster_user_id": KANAL, "moderator_user_id": moderator, "moderator_user_login": self.users[moderator][0],
                                               "moderator_user_name": self.users[moderator][1], "action": action,
                                               "timeout": None, "ban": None, "unban": None, "untimeout": None, "mod": None, "unmod": None, action: about})

    async def ask_reconnect(self):
        """The server moves the connection; subscriptions stay."""
        for session, ws in list(self.sockets.items()):
            key = secrets.token_hex(4)
            self.handover[key] = session
            await self.raw(ws, "session_reconnect", {"session": {"id": session, "status": "reconnecting", "keepalive_timeout_seconds": None,
                                                                 "reconnect_url": f"ws://{self.base}/ws?weiter={key}", "connected_at": iso()}})
            return ws

    async def cut(self):
        for ws in list(self.sockets.values()):
            await ws.close(code=4000)

    async def end_subscriptions(self, status, kind=None):
        for entry in [s for s in self.subscriptions if kind in (None, s["type"])]:
            await self.raw(self.sockets[entry["session"]], "revocation", {"subscription": {"type": entry["type"], "status": status}})
