"""Jarvis and Ultron for live chats. Runs without the Discord bots:  python bot.py --run"""
from __future__ import annotations

import argparse
import asyncio
import importlib
import ipaddress
import logging
import os
import signal
import sys
import time
from urllib.parse import urlsplit

sys.dont_write_bytecode = True

from social import schema  # noqa: E402
from social.oversight import Oversight  # noqa: E402
from social.store import SocialStore, social_path  # noqa: E402
from social.vault import Vault  # noqa: E402
from social.worker import Worker, describe  # noqa: E402

log = logging.getLogger("chatbot")
CONNECTORS = (("Twitch", "social.twitch", "TwitchConnector"), ("YouTube", "social.youtube", "YouTubeConnector"))
LOCK_WAIT = 12


class InstanceLock:
    """Only one chat bot per shared folder: two of them would answer twice and break the sign-ins.

    Released by the operating system if the process dies. Waits a moment, because after
    a restart the old process may still be closing its connections.
    """

    def __init__(self, path, wait=LOCK_WAIT):
        self.path, self.wait, self.file = path, wait, None

    def __enter__(self):
        end = time.monotonic() + self.wait
        while True:
            self.file = open(self.path, "a+b")
            try:
                self.file.seek(0)
                if os.name == "nt":
                    import msvcrt
                    msvcrt.locking(self.file.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(self.file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                return self
            except OSError:
                self.file.close()
                self.file = None
                if time.monotonic() >= end:
                    raise RuntimeError("In diesem Ordner läuft schon ein Chat-Bot. Es darf nur einer laufen.") from None
            time.sleep(.3)

    def __exit__(self, *_):
        if self.file:
            self.file.close()  # Closing also gives the lock back.
            self.file = None


def test_endpoints(name):
    """Automatic tests run against a program on the same computer, never against another address."""
    address = os.environ.get("CHATBOT_TEST_TWITCH", "").strip()
    if name != "Twitch" or not address:
        return {}
    parts = urlsplit(address)
    if parts.scheme != "http" or not ipaddress.ip_address(parts.hostname or "").is_loopback:
        raise ValueError("CHATBOT_TEST_TWITCH ist nur für Tests auf diesem Rechner.")
    twitch = importlib.import_module("social.twitch")
    return {"endpoints": twitch.Endpoints(f"{address}/oauth2", f"{address}/helix", f"ws://{parts.netloc}/ws")}


def connectors(store, vault):
    """A platform that cannot be loaded is left out; the other one works."""
    result = []
    for name, module, kind in CONNECTORS:
        try:
            result.append(getattr(importlib.import_module(module), kind)(store, vault, **test_endpoints(name)))
        except Exception as exc:
            log.error("%s ist gerade nicht verfügbar (%s).", name, describe(exc))
    return result


async def serve(store, vault, oversight=None):
    from social.engine import Engine
    stop, loop = asyncio.Event(), asyncio.get_running_loop()
    # Texts of unexpected faults could contain chat or access data, so only kind and place are written down.
    loop.set_exception_handler(lambda _, context: log.error(
        "Unerwarteter Fehler im Hintergrund (%s).", describe(context["exception"]) if context.get("exception") else "ohne Angabe"))
    for sig in (signal.SIGTERM, signal.SIGINT):
        try:
            loop.add_signal_handler(sig, stop.set)
        except NotImplementedError:  # Windows
            signal.signal(sig, lambda *_: loop.call_soon_threadsafe(stop.set))
    await Worker(store, vault, connectors(store, vault), Engine(store, oversight=oversight)).run(stop)


def run():
    try:
        folder = social_path()
        with InstanceLock(folder.with_name("social.lock")):
            store, oversight = SocialStore(), Oversight(folder.with_name("control.sqlite"))  # The website keeps its own database there.
            try:
                asyncio.run(serve(store, Vault(), oversight))
            finally:
                oversight.close()
                store.close()
        return 0
    except KeyboardInterrupt:
        return 0
    except (RuntimeError, ValueError) as exc:
        log.error("%s", exc if type(exc) in (RuntimeError, ValueError) else describe(exc))
    except Exception as exc:
        log.error("Der Chat-Bot konnte nicht starten (%s). Bitte Ordner und Schreibrechte prüfen.", describe(exc))
    return 1


def check():
    """Everything that can be tested without network, account and database."""
    faults = 0
    for name, module, kind in (*CONNECTORS, ("Regeln", "social.engine", "Engine")):
        try:
            getattr(importlib.import_module(module), kind)
            print(f"{name}: bereit.")
        except Exception as exc:
            faults += 1
            print(f"{name}: fehlt oder ist fehlerhaft ({describe(exc)}).")
    print("Es wurde nichts verbunden. Live-Betrieb: python bot.py --run")
    return 1 if faults else 0


def main():
    parser = argparse.ArgumentParser(description=f"Chat-Bot für {' und '.join(schema.PLATFORMS.values())}. Verbindet sich nur mit --run.")
    parser.add_argument("--run", action="store_true", help="Mit den Chats verbinden, die auf der Webseite eingerichtet sind")
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    logging.basicConfig(level=logging.INFO, stream=sys.stdout, format="%(asctime)s %(levelname)s %(message)s")
    logging.getLogger("aiohttp").setLevel(logging.ERROR)
    return run() if args.run else check()


if __name__ == "__main__":
    raise SystemExit(main())
