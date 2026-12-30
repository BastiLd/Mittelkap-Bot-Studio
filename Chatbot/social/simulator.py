"""The test chat on the website: the real rules with a copy of the real settings and a clock of its own.

It obeys the same switches: "only Jarvis on YouTube" can be tried out here, and when nobody answers, it says why.
Nothing here reaches Twitch, YouTube or the real database.
"""
from __future__ import annotations

import random
import time

from . import schema
from .core import ChatMessage, StreamInfo
from .engine import TASK_OFF, Engine, for_website
from .language import plain
from .store import SocialStore

# So that "Ultron, gib Max 5 Minuten Pause" works right away in an empty test chat.
SAMPLE_VIEWERS = ("Max", "Lisa", "Troll_99")
MAX_WAIT = 86400
BETWEEN = 4  # seconds from one message to the next, as if people were typing
# What the real platform refuses (youtube.py). A test compares the sentence.
NO_UNPAUSE = "YouTube lässt eine Pause nicht früher enden. Sie hört von selbst auf."


class ProbeChat:
    def __init__(self, *, rng=random):
        self.rng = rng
        self.store = self.engine = None

    def close(self):
        if self.store:
            self.store.close()
            self.store = self.engine = None

    def reset(self, store=None):
        """Start again with the current settings of `store` (only read) or with the defaults."""
        self.close()
        self.start = self.now = time.time()
        self.number, self.paused, self.banned, self.used = 0, {}, set(), []
        clock = lambda: self.now
        self.store = SocialStore(":memory:", clock=clock)
        if store is not None:
            self._copy(store)
        for platform in schema.PLATFORMS:
            known = {v["name"].casefold() for v in self.store.recent_viewers(platform, 5000)}
            for name in SAMPLE_VIEWERS:
                if name.casefold() not in known:
                    self.store.saw(platform, name.casefold(), name)
        self.engine = Engine(self.store, rng=self.rng, clock=clock, explain=True)
        self.engine.settings["aktiv"] = True  # Trying out also works while the bots are switched off.
        self.streams = {p: StreamInfo(live=True, title="Probe-Stream", game="Just Chatting", viewers=42, started=self.now - 3900, channel="Dein Kanal") for p in schema.PLATFORMS}
        self._tick()
        return {"messages": [], **self._state()}

    def _copy(self, real):
        changed = {k: v for k, v in real.settings().items() if k != "aktiv"}
        self.store.set_meta("settings", changed)
        for kind in ("commands", "timers", "links"):
            for item in getattr(self.store, kind)():
                self.store.delete(kind, item["id"])
        for item in real.commands():
            self.store.save_command({k: v for k, v in item.items() if k not in {"id", "uses"}})
        for item in real.timers():
            self.store.save_timer({k: v for k, v in item.items() if k not in {"id", "last_run"}})
        for item in reversed(real.links()):  # The main link comes last and stays the main one.
            self.store.save_link({k: v for k, v in item.items() if k != "id"})
        for platform in schema.PLATFORMS:
            for viewer in reversed(real.recent_viewers(platform, 100)):
                self.store.saw(platform, viewer["user_id"], viewer["name"])
                if viewer["regular"]:
                    self.store.set_regular(platform, viewer["user_id"], True)
        self.store.set_meta("stammgast_ab", changed["stammgast_ab_nachrichten"])

    # --- what the page can do ------------------------------------------------------------------
    def send(self, text, name="Du", level="alle", platform="twitch"):
        """Somebody writes in the test chat. First message in the answer is this one."""
        self._ready()
        schema.choice(platform, "Plattform", schema.PLATFORMS)
        if platform not in self.used:  # Only platforms somebody writes on: one chat, one announcement.
            self.used.append(platform)
            self._tick()
        name, text = plain(name or "", 100).lstrip("@ ") or "Du", plain(text or "", 2000)
        person = (platform, name.casefold())
        shown = {"from": name, "persona": "", "text": text, "kind": "chat", "platform": platform, "removed": False}
        if person in self.banned:
            return self._answer([self._auto(f"{name} ist gebannt und kann hier nicht schreiben.", "blocked", platform)])
        if self.paused.get(person, 0) > self.now:
            left = schema.duration_text(self.paused[person] - self.now)
            return self._answer([self._auto(f"{name} hat noch {left} Pause und kann gerade nicht schreiben.", "blocked", platform)])
        self.number += 1
        message = ChatMessage(platform, f"probe-{self.number}", self._identity(platform, name), name, text, level=level, login=name.casefold(), created=self.now)
        before = self._entries()
        result = self._show(self.engine.handle(message, self.streams[platform]), shown, message.message_id)
        why = self.engine.silence
        if self._entries() > before:
            result.append(self._auto(f"{name} macht beim Gewinnspiel mit.", "gewinnspiel", platform))
        self.now += BETWEEN
        result += self._show(self._tick())
        if not result:
            result.append(self._auto(f"Darauf antwortet niemand. {why}", "why", platform) if why else self._auto("Darauf reagiert gerade niemand.", "nothing", platform))
        return self._answer([shown, *result])

    def wait(self, seconds):
        """Let time pass: pauses end, giveaways are drawn, automatic messages appear."""
        self._ready()
        seconds = max(0, min(MAX_WAIT, int(seconds)))
        end = self.now + seconds
        step, result = max(1, int(end - self.now) // 900), []
        while self.now < end:
            self.now = min(end, self.now + step)
            result += self._show(self._tick())
        if not result:
            why = self._why_quiet()
            result.append(self._auto(f"{schema.duration_text(seconds)} später: Es ist nichts passiert.{' ' + why if why else ''}", "why" if why else "nothing", ""))
        return self._answer(result)

    def _why_quiet(self):
        """Only if a switch is the reason. Most of the time nothing was due."""
        settings = self.engine.settings
        silent = [schema.PLATFORMS[p] for p in self.used if not schema.voice(settings, p)]
        if silent and len(silent) == len(self.used):
            return for_website("Jarvis und Ultron sind {ort} ausgeschaltet.", f"auf {' und '.join(silent)}")
        if not settings["aufgaben"]["automatisch"] and any(t["enabled"] for t in self.engine.timers):
            return for_website(TASK_OFF["automatisch"])
        return ""

    # --- playing the platform ---------------------------------------------------------------------
    def _ready(self):
        if not self.engine:
            self.reset()

    def _tick(self):
        return self.engine.tick(self.streams, self.used)

    def _identity(self, platform, name):
        known = next((v for v in self.store.recent_viewers(platform, 5000) if v["name"].casefold() == name.casefold()), None)
        return known["user_id"] if known else name.casefold()

    def _entries(self):
        giveaway = self.store.giveaway()
        return giveaway["entries"] if giveaway else 0

    @staticmethod
    def _auto(text, kind, platform):
        return {"from": "Automatik", "persona": "", "text": text, "kind": kind, "platform": platform}

    def _show(self, actions, shown=None, message_id=""):
        """Carry out the actions like a platform would and describe them."""
        result, worked = [], True
        for action in actions:
            person, name = (action.platform, action.user_name.casefold()), action.user_name
            if action.kind == "say":
                if action.needs_success and not worked:
                    continue
                line = {"from": schema.PERSONAS[action.persona], "persona": action.persona, "text": action.text, "kind": "say", "platform": action.platform}
                if not any(r["kind"] == "say" and (r["persona"], r["text"]) == (action.persona, action.text) for r in result):
                    result.append(line)  # The same announcement for both platforms is shown once.
                continue
            worked, text = True, ""
            if action.kind == "delete":
                text = "Nachricht entfernt" if action.message_id == message_id else f"Letzte Nachricht von {name} entfernt"
                if shown and action.message_id == message_id:
                    shown["removed"] = True
            elif action.kind == "pause":
                self.paused[person] = self.now + action.seconds
                text = f"{name} hat {schema.duration_text(action.seconds)} Pause (Timeout)"
            elif action.kind == "unpause" and action.platform == "youtube":
                worked, text = False, NO_UNPAUSE
            elif action.kind == "unpause":
                worked = self.paused.pop(person, 0) > self.now
                text = f"Pause von {name} aufgehoben" if worked else f"{name} hat gerade keine Pause"
            elif action.kind == "ban":
                self.banned.add(person)
                text = f"{name} ist gebannt"
            elif action.kind == "unban":
                worked = person in self.banned
                self.banned.discard(person)
                text = f"Bann von {name} aufgehoben" if worked else f"{name} ist gar nicht gebannt"
            elif action.kind == "shoutout" and action.platform == "twitch":
                text = f"Twitch zeigt einen Hinweis auf {name}"
            if not worked:
                self.engine.failed(action)
            if text:
                result.append(self._auto(text, action.kind, action.platform))
        return result

    def _state(self):
        giveaway = self.store.giveaway()
        return {"time": round(self.now - self.start), "pauses": [{"name": p["name"], "platform": p["platform"], "left": max(0, round(p["ends"] - self.now))} for p in self.store.running_pauses()],
                "giveaway": {k: giveaway[k] for k in ("prize", "keyword", "entries")} | {"left": max(0, round(giveaway["ends"] - self.now))} if giveaway else None,
                "viewers": list(SAMPLE_VIEWERS)}

    def _answer(self, messages):
        return {"messages": messages, **self._state()}
