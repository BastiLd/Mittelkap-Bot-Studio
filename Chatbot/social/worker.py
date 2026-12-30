"""Connects the platforms, the rules and the website. One broken part never stops the others.

Chat messages go to the engine, its actions go back to the platform. The website
leaves its orders in the shared database; they are collected here once per second.
"""
from __future__ import annotations

import asyncio
import inspect
import logging
import time
import traceback
import weakref
from pathlib import Path

from . import schema

log = logging.getLogger("chatbot")

VERSION = "5"
CODE_SOON = 20         # how long the website waits for the code of a sign-in
ACTION_LIMIT = 60      # nothing may block a chat longer than this
CROWDED = 300          # that many open actions mean a flood; answers are then left out
DONE = {
    "say": "Die Nachricht ist im Chat.", "ban": "{name} ist jetzt gesperrt.", "unban": "{name} darf wieder mitschreiben.",
    "pause": "{name} hat jetzt {dauer} Pause.", "unpause": "Die Pause von {name} ist aufgehoben.",
    "gewinnspiel_start": "Das Gewinnspiel läuft.", "gewinnspiel_abbruch": "Das Gewinnspiel ist abgebrochen.",
}
FAILED = "Das hat nicht geklappt. Bitte versuch es noch einmal."


def describe(exc):
    """Kind and place of a fault. Never its text: that could contain chat or access data."""
    frames = traceback.extract_tb(exc.__traceback__)
    return type(exc).__name__ + (f" in {Path(frames[-1].filename).name}:{frames[-1].lineno}" if frames else "")


class Worker:
    def __init__(self, store, vault, connectors, engine, *, second=1.0, beat=5.0, restart=(5, 15, 60, 300)):
        self.store, self.vault, self.engine = store, vault, engine
        self.connectors = {connector.platform: connector for connector in connectors}
        self.second, self.beat, self.restart = second, beat, restart
        self.running = set()                              # actions and orders on their way
        self.sign_ins = set()                             # these wait for a person, up to half an hour
        self.order = weakref.WeakValueDictionary()        # one after the other for the same person
        self.reported = {}
        self.known = self.shown = None

    # --- life cycle -------------------------------------------------------------------
    async def run(self, stop=None):
        """Until `stop` is set. Always leaves a clean state behind."""
        stop = stop or asyncio.Event()
        self.store.recover_jobs()
        for connector in self.connectors.values():
            connector.on_message = self._listener(connector)
            connector.on_pause_seen, connector.on_unpause_seen = self._pause_seen, self._unpause_seen
        self._look_for_changes()
        tasks = [asyncio.create_task(work) for work in (
            self._again_and_again(self.beat, self._heartbeat), self._again_and_again(self.second, self._tick),
            self._again_and_again(self.second, self._take_jobs), *(self._start(c) for c in self.connectors.values()))]
        log.info("Der Chat-Bot läuft.")
        try:
            await stop.wait()
        finally:
            await self._shut_down(tasks)

    async def _shut_down(self, tasks):
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        self._safely("Abmelden", self.store.worker_stopped)  # First of all: the website should not wait for the rest.
        if self.running:  # A pause that is just being given should still arrive.
            await asyncio.wait(self.running, timeout=1.5)
        rest = [*self.running, *self.sign_ins]
        for task in rest:
            task.cancel()
        await asyncio.gather(*rest, *(self._stop(c) for c in self.connectors.values()), return_exceptions=True)
        log.info("Der Chat-Bot ist beendet.")

    async def _start(self, connector):
        """Start one platform; if that fails, try again later while the other one works."""
        name, attempt = schema.PLATFORMS[connector.platform], 0
        while True:
            try:
                await connector.start()
                return
            except Exception as exc:
                wait = self.restart[min(attempt, len(self.restart) - 1)]
                attempt += 1
                log.error("%s konnte nicht gestartet werden (%s). Neuer Versuch in %.0f Sekunden.", name, describe(exc), wait)
            await self._stop(connector)
            await asyncio.sleep(wait)

    async def _stop(self, connector):
        try:
            async with asyncio.timeout(4.5):
                await connector.stop()
        except Exception as exc:
            log.warning("%s wurde nicht sauber beendet (%s).", schema.PLATFORMS[connector.platform], describe(exc))

    async def _again_and_again(self, seconds, work):
        while True:
            try:
                result = work()
                if inspect.isawaitable(result):
                    await result
            except Exception as exc:
                self._report(work.__name__.strip("_"), exc)
            await asyncio.sleep(seconds)

    def _report(self, what, exc):
        """The same fault every second would fill the disk; once a minute is enough."""
        text, now = f"{what}: {describe(exc)}", time.monotonic()
        if now - self.reported.get(text, -60) >= 60:
            self.reported[text] = now
            log.error("Fehler bei %s. Der Chat-Bot läuft weiter.", text)

    def _safely(self, what, work, *values):
        try:
            return work(*values)
        except Exception as exc:
            self._report(what, exc)
            return None

    # --- once per second ------------------------------------------------------------------
    def _streams(self):
        return {platform: {"live": c.stream.live, "title": c.stream.title, "game": c.stream.game, "viewers": c.stream.viewers, "started": c.stream.started}
                for platform, c in self.connectors.items() if c.connected or c.stream.live}

    def _heartbeat(self):
        self.shown = self._streams()
        self.store.heartbeat({"live": self.shown, "version": VERSION})

    def _look_for_changes(self):
        """New settings, or another account: the engine must know which accounts are our own."""
        now = (self.store.revision(), tuple((c["slot"], c["account_id"]) for c in self.store.connections()))
        if now != self.known:
            self.engine.reload()
            self.known = now

    def _obey(self, work, *values):
        """Ask the rules, always with the newest switches: whoever was just switched off must not say one more word."""
        if self.store.revision() != self.engine.revision:
            self._look_for_changes()
        return work(*values)

    def _tick(self):
        self._look_for_changes()
        if self._streams() != self.shown:  # Otherwise the website says "Nicht live" for seconds after every start.
            self._heartbeat()
        connected = [platform for platform, connector in self.connectors.items() if connector.connected]
        self.dispatch(self.engine.tick({p: c.stream for p, c in self.connectors.items()}, connected))

    # --- from the platforms ------------------------------------------------------------------
    def _listener(self, connector):
        return lambda message: self.dispatch(self._safely("einer Nachricht", self._obey, self.engine.handle, message, connector.stream))

    def _pause_seen(self, platform, user_id, name, seconds, reason="", actor=""):
        self.dispatch(self._safely("einer Pause", self._obey, self.engine.pause_seen, platform, user_id, name, seconds, reason, actor))

    def _unpause_seen(self, platform, user_id, name=""):
        self.dispatch(self._safely("einer Pause", self._obey, self.engine.unpause_seen, platform, user_id, name))

    # --- actions --------------------------------------------------------------------------------
    def dispatch(self, actions):
        """Carry out in the background: a slow platform must not hold up the next message."""
        if not actions:
            return
        if len(self.running) >= CROWDED and all(action.kind == "say" for action in actions):
            return
        self._background(self.carry_out(actions, tell=True), self.running)

    def _background(self, work, group):
        def finished(task):
            group.discard(task)
            if not task.cancelled() and task.exception():
                self._report("einer Aktion", task.exception())
        task = asyncio.create_task(work)
        group.add(task)
        task.add_done_callback(finished)
        return task

    async def carry_out(self, actions, *, tell=False):
        """-> [(action, worked, reason)]. In order within one platform, both platforms at the same time.

        tell: whoever gave the order in the chat also learns there that it did not work.
        """
        by_platform = {}
        for action in actions:
            by_platform.setdefault(action.platform, []).append(action)
        parts = await asyncio.gather(*(self._in_order(part, tell) for part in by_platform.values()))
        return [entry for part in parts for entry in part]

    async def _in_order(self, actions, tell=False):
        results, worked, notices = [], True, []
        for action in actions:
            if action.needs_success and not worked:
                continue  # "X hat jetzt Pause" would be a lie.
            if action.kind == "log":
                self._safely("dem Protokoll", lambda: self.store.log(action.platform, action.log_kind, action.text, persona=action.persona, user=action.user_name))
                continue
            done, reason, notice = await self._perform(action)
            results.append((action, done, reason))
            notices += notice
            if action.kind != "say":
                worked = done
        for notice in notices[:1] if tell else []:  # One sentence is enough, and a notice never causes another one.
            await self._perform(notice)
        return results

    async def _perform(self, action):
        connector = self.connectors.get(action.platform)
        done, reason = False, f"{schema.PLATFORMS.get(action.platform, 'Dieser Chat')} ist gerade nicht verfügbar."
        if connector:
            try:
                async with asyncio.timeout(ACTION_LIMIT):
                    if action.kind == "say":
                        done, reason = await self._ask(connector, action)
                    else:
                        key = (action.platform, action.user_id or action.user_name.casefold())
                        lock = self.order.get(key)
                        if lock is None:
                            lock = self.order[key] = asyncio.Lock()
                        async with lock:
                            done, reason = await self._ask(connector, action)
            except Exception as exc:
                self._report(f"einer Aktion auf {schema.PLATFORMS[action.platform]}", exc)
                done, reason = False, "Das hat gerade nicht geklappt."
        notice = [] if done else self._safely("einer Aktion", self.engine.failed, action, reason) or []
        return done, reason, notice

    async def _ask(self, connector, action):
        wanted = action
        try:  # It may have waited behind others while somebody switched a bot off.
            wanted = self._obey(self.engine.still, action)
        except Exception as exc:  # A busy database is no reason to swallow a message.
            self._report("einer Aktion", exc)
        if not wanted:
            return False, f"{schema.PERSONAS[action.persona]} ist dort inzwischen ausgeschaltet."
        done = bool(await connector.perform(wanted))
        # Nothing else can run between the answer and this line, so the reason belongs to this action.
        return done, "" if done else str(getattr(connector, "last_error", "") or "")

    # --- orders from the website --------------------------------------------------------------------
    def _take_jobs(self):
        while job := self.store.claim_job():
            self._background(self._do_job(job), self.running)

    async def _do_job(self, job):
        kind, payload = job["kind"], job["payload"]
        try:
            if kind in ("connect", "disconnect"):
                ok, text = await self._account(kind, payload.get("slot"))
            else:
                ok, text = await self._website_order(kind, payload, job["actor"] or "Webseite")
        except schema.InputError as exc:
            ok, text = False, str(exc)
        except Exception as exc:
            self._report("einem Auftrag der Webseite", exc)
            ok, text = False, FAILED
        self.store.finish_job(job["id"], text, ok=ok)

    async def _website_order(self, kind, payload, actor):
        actions = self._obey(self.engine.web_action, kind, payload, actor)
        for action in actions:
            action.website = True
        results = await self.carry_out(actions)
        said = [entry for entry in results if entry[0].kind == "say"]
        orders = [entry for entry in results if entry[0].kind != "say"] or (said if kind == "say" else [])
        refused = [entry for entry in orders if not entry[1]]
        if refused and len(refused) == len(orders):
            return False, refused[0][2] or FAILED
        text = self._done_text(kind, payload)
        silent = refused or [entry for entry in said if not entry[1]]
        if silent:
            places = " und ".join(dict.fromkeys(schema.PLATFORMS[action.platform] for action, _, _ in silent))
            text += f" Auf {places} konnte ich es aber nicht schreiben. {silent[0][2]}".rstrip()
        return True, f"{text} {self.engine.left_out(kind, payload)}".rstrip()

    def _done_text(self, kind, payload):
        if kind in ("gewinnspiel_ende", "gewinnspiel_neu"):
            winners = [winner["name"] for winner in (self.store.giveaway(payload.get("id")) or {}).get("winner_list", [])]
            if kind == "gewinnspiel_neu":
                winners = winners[-1:]
            return f"Gewonnen: {', '.join(winners)}." if winners else "Das Gewinnspiel ist vorbei. Leider hat niemand mitgemacht."
        return DONE.get(kind, "Erledigt.").format(name=str(payload.get("name") or "").lstrip("@ "), dauer=schema.duration_text(payload.get("seconds") or 0))

    async def _account(self, kind, slot):
        if slot not in schema.SLOTS:
            raise schema.InputError("Diese Verbindung gibt es nicht.")
        platform = schema.SLOTS[slot][0]
        connector, name = self.connectors.get(platform), schema.PLATFORMS[platform]
        if kind == "disconnect":
            try:
                if connector:
                    await connector.disconnect(slot)
                    return True, "Das Konto ist getrennt."
            except Exception as exc:
                self._report(f"dem Trennen von {name}", exc)
            # Disconnecting must always be possible, also when the platform part is broken.
            await asyncio.to_thread(self.vault.remove_token, slot)
            self.store.set_connection(slot, "getrennt", account_id="", account_name="")
            return True, "Das Konto ist getrennt."
        if not connector:
            return False, f"{name} ist gerade nicht verfügbar. Sag bitte dem Bescheid, der den Server betreut."
        # Waiting for the person can take half an hour, the website only needs the code.
        task = self._background(connector.connect(slot), self.sign_ins)
        end = time.monotonic() + CODE_SOON
        while time.monotonic() < end and not task.done():
            if self.store.connection(slot)["details"].get("user_code"):
                break
            await asyncio.sleep(.1)
        row = self.store.connection(slot)
        if row["status"] == "wartet":
            return True, f"Der Code ist da. Bestätige ihn jetzt bei {'Google' if platform == 'youtube' else name}."
        if not task.done():
            return True, f"{name} braucht gerade etwas länger. Der Code erscheint gleich."
        worked = not task.cancelled() and not task.exception() and task.result()
        return (True, "Das Konto ist verbunden.") if worked else (False, row["message"] or FAILED)
