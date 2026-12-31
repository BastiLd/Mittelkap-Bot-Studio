"""The voice of Jarvis and Ultron: one sentence in, one sound file out.

Sound files live in the private folder under "stimme": "fest" holds sentences of the website spoken in advance,
"frei" what was spoken on demand. The voice itself is "stimme/modell/*.onnx". Without the voice, without the
library or if this computer is too slow the browser reads with the voice of the device instead.
"""
from __future__ import annotations

import asyncio
import collections
import contextlib
import hashlib
import importlib.util
import json
import os
import re
import sys
import time
from pathlib import Path

from aiohttp import web

from social_api import ApiError, one_line, read_json, route, signed_in

SENTENCE_LIMIT = 400
PER_USER, WINDOW = 90, 300          # sentences that have to be spoken anew, per person in five minutes
WAITING = 6                         # more would come too late anyway
START_SECONDS, SPEAK_SECONDS, IDLE_SECONDS = 40, 25, 900
KEEP_DAYS, KEEP_BYTES = 7, 200_000_000
VOICES = {"jarvis": {"hoehe": 1.07, "laenge": 1.02, "leben": .75, "rhythmus": .9, "pause": .16},
          "ultron": {"hoehe": .86, "laenge": .9, "leben": .6, "rhythmus": .7, "pause": .24}}
# The voice speaks German and would read these words like German ones.
SAID = {"Livestreams": "Leifstriems", "Livestream": "Leifstriem", "Live-Chats": "Leif-Tschätts", "Live-Chat": "Leif-Tschätt", "Chat-Bots": "Tschättbotts", "Chat-Bot": "Tschättbott",
        "YouTube": "Juhtjuhb", "Jarvis": "Dschaawis", "Timeouts": "Teimauts", "Timeout": "Teimaut", "Client-ID": "Kleient Ei-Di", "Client ID": "Kleient Ei-Di", "Chats": "Tschätts",
        "Chat": "Tschätt", "live": "leif", "Live": "Leif", "Bots": "Botts", "Bot": "Bott", "Subs": "Sabs", "Sub": "Sab", "VIPs": "Wie-Ei-Pies", "VIP": "Wie-Ei-Pie", "Team": "Tiem"}
WORDS = re.compile(r"(?<![\w])(" + "|".join(re.escape(word) for word in sorted(SAID, key=len, reverse=True)) + r")(?![\w])")
UNSPOKEN = re.compile(r"[^\w\s.,;:!?()%&+/€$@#'’\"–-]")
VERSION = hashlib.sha256(json.dumps([1, VOICES, SAID], sort_keys=True).encode()).hexdigest()[:8]


def spoken(text):
    text = re.sub(r"(?<!\S)!(?=\w)", "Ausrufezeichen ", text)
    text = re.sub(r"(?<!\S)/(?=\w)", "Schrägstrich ", text)
    text = re.sub(r"https?://(?:www\.)?", "", text)
    return " ".join(UNSPOKEN.sub(" ", WORDS.sub(lambda m: SAID[m[1]], text)).split())


def identity(who, text):
    return hashlib.sha256(json.dumps([VERSION, who, text], ensure_ascii=False).encode()).hexdigest()[:32]


class Voice:
    def __init__(self, folder, *, command=None):
        self.folder = Path(folder)
        self.command = command       # tests use a small program instead of the real voice
        self.process, self.last = None, 0.0
        self.lock, self.queue, self.spoken = asyncio.Lock(), {}, {}
        self.broken_until, self.closed, self.listeners = 0.0, False, {}

    def model(self):
        return next(iter(sorted((self.folder / "modell").glob("*.onnx"))), None)

    def able(self):
        return bool(self.command) or bool(self.model()) and importlib.util.find_spec("piper_tts") is not None

    def find(self, name):
        return next((path for path in (self.folder / "fest" / f"{name}.mp3", self.folder / "frei" / f"{name}.wav") if path.is_file()), None)

    def room(self, person):
        now, times = time.monotonic(), self.spoken.setdefault(person, collections.deque())
        while times and now - times[0] > WINDOW:
            times.popleft()
        if len(times) >= PER_USER:
            return False
        times.append(now)
        return True

    async def sound(self, who, text, person, there=lambda: True):
        """there: does this person still wait? Whoever has pressed "next" must not hold up the others."""
        name = identity(who, text)
        if self.find(name):
            return name
        words = spoken(text)
        if not re.search(r"\w", words):
            raise ApiError(422, "Hier gibt es nichts vorzulesen.")
        if name not in self.queue:
            if self.closed or not self.able() or time.monotonic() < self.broken_until or len(self.queue) >= WAITING or not self.room(person):
                raise ApiError(503, "Gerade liest dein Gerät vor.")
            self.listeners[name] = []
            self.queue[name] = asyncio.create_task(self._speak(name, who, words))
            self.queue[name].add_done_callback(lambda task: (self.queue.pop(name, None), self.listeners.pop(name, None), task.cancelled() or task.exception()))
        self.listeners[name].append(there)
        await asyncio.shield(self.queue[name])  # Whoever leaves does not take the sound away from the others.
        return name

    async def _speak(self, name, who, words):
        async with self.lock:
            if self.closed or time.monotonic() < self.broken_until or not any(there() for there in self.listeners.get(name, ())):
                raise ApiError(503, "Gerade liest dein Gerät vor.")
            target = self.folder / "frei" / f"{name}.wav"
            await asyncio.to_thread(self._make_room, target.parent)
            try:
                await self._start()
                order = {"text": words, "ziel": str(target), **VOICES[who]}
                self.process.stdin.write((json.dumps(order) + "\n").encode())
                await self.process.stdin.drain()
                answer = json.loads(await asyncio.wait_for(self.process.stdout.readline(), SPEAK_SECONDS) or b"{}")
                self.last = time.monotonic()
                if answer.get("ok") and target.is_file():
                    return
                fault = answer.get("art", "keine Antwort")
            except (asyncio.TimeoutError, OSError, ValueError) as exc:
                fault = type(exc).__name__
            await self.stop()
            self.broken_until = time.monotonic() + 60
            print(f"[Stimme] Vorlesen hat nicht geklappt ({fault}). Solange liest das Gerät vor.", flush=True)
            raise ApiError(503, "Gerade liest dein Gerät vor.")

    async def _start(self):
        if self.process and self.process.returncode is None:
            return
        command = self.command or [sys.executable, "-W", "ignore", str(Path(__file__).with_name("stimme_arbeiter.py")), str(self.model())]
        environment = {key: value for key, value in os.environ.items() if not key.startswith(("DASHBOARD_", "HELPER_", "DCBOTS_"))}
        self.process = await asyncio.create_subprocess_exec(*command, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
                                                            stderr=asyncio.subprocess.DEVNULL, env=environment)
        if not json.loads(await asyncio.wait_for(self.process.stdout.readline(), START_SECONDS) or b"{}").get("bereit"):
            raise OSError("start")
        self.last = time.monotonic()

    async def stop(self):
        process, self.process = self.process, None
        if process and process.returncode is None:
            with contextlib.suppress(ProcessLookupError):
                process.kill()
            await process.wait()

    async def close(self):
        """At once: the rest of the website still has to close its databases, and nobody waits long for that."""
        self.closed = True
        tasks = list(self.queue.values())
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        await self.stop()

    async def rest(self):
        """Give the memory back when nobody has listened for a while."""
        while True:
            await asyncio.sleep(60)
            if self.process and not self.queue and time.monotonic() - self.last > IDLE_SECONDS:
                async with self.lock:
                    await self.stop()

    @staticmethod
    def _make_room(folder):
        """Spoken on demand may be private, for example a message to one person. It does not stay for long."""
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        files = sorted(((path.stat(), path) for path in folder.iterdir() if path.is_file()), key=lambda entry: entry[0].st_mtime, reverse=True)
        total, limit = 0, time.time() - KEEP_DAYS * 86400
        for state, path in files:
            total += state.st_size
            if total > KEEP_BYTES or state.st_mtime < limit:
                path.unlink(missing_ok=True)


@route
async def speak(request):
    user = signed_in(request)
    data = await read_json(request)
    who, text = data.get("wer"), one_line(data.get("text"), "Text", SENTENCE_LIMIT)
    if not isinstance(who, str) or who not in VOICES:
        raise ApiError(422, "Diese Stimme gibt es nicht.")
    return web.json_response({"id": await request.app["voice"].sound(who, text, user["id"], lambda: request.transport is not None and not request.transport.is_closing())})


@route
async def listen(request):
    signed_in(request)
    name = request.match_info["name"]
    path = request.app["voice"].find(name) if re.fullmatch(r"[0-9a-f]{32}", name) else None
    if not path:
        raise ApiError(404, "Dieser Satz ist nicht mehr da.")
    return web.FileResponse(path, headers={"Content-Type": "audio/mpeg" if path.suffix == ".mp3" else "audio/wav"})


async def life(app):
    task = asyncio.create_task(app["voice"].rest())
    yield
    task.cancel()
    await asyncio.gather(task, return_exceptions=True)
    await app["voice"].close()


async def hush(app):
    await app["voice"].close()


def setup(app, path):
    """path: the database of the website. The sounds live next to it."""
    app["voice"] = Voice(Path(path).parent / "stimme")
    app.cleanup_ctx.append(life)
    app.on_shutdown.append(hush)
    app.router.add_post("/api/stimme", speak)
    app.router.add_get("/api/stimme/{name}", listen)
