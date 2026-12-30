"""Tägliche Sicherung der gemeinsamen Datenbanken, auch während sie benutzt werden.

Die gemeinsame Ablage liegt außerhalb der Bot-Ordner, damit ein Update eines Bots sie nie
anfasst. Deshalb sichert sie die Website selbst: eine Kopie pro Tag, die letzten sieben bleiben.
"""
from __future__ import annotations

import asyncio
import contextlib
import os
import re
import sqlite3
import time
from pathlib import Path

NAMES = ("control.sqlite", "social.sqlite")
KEEP = 7
CHECK_EVERY = 3600


def backup(folder, *, now=None, keep=KEEP):
    """Create today's copies if they are missing. Returns the new files."""
    folder = Path(folder)
    target = folder / "sicherungen"
    day, created = time.strftime("%Y-%m-%d", time.localtime(now)), []
    for name in NAMES:
        source = folder / name
        if not source.is_file():
            continue
        target.mkdir(mode=0o700, exist_ok=True)
        final = target / f"{day}-{name}"
        if final.exists():
            continue
        temporary = final.with_suffix(".teil")
        temporary.unlink(missing_ok=True)
        with contextlib.closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True, timeout=10)) as live, \
                contextlib.closing(sqlite3.connect(temporary)) as copy:
            live.backup(copy)
            healthy = copy.execute("PRAGMA quick_check").fetchone()[0] == "ok"
        if not healthy:
            temporary.unlink(missing_ok=True)
            raise sqlite3.DatabaseError(f"Die Sicherung von {name} ist beschädigt.")
        if os.name == "posix":
            temporary.chmod(0o600)
        temporary.replace(final)
        created.append(final)
        # Only files this module wrote itself are ever removed.
        old = sorted(p for p in target.iterdir() if re.fullmatch(r"\d{4}-\d{2}-\d{2}-" + re.escape(name), p.name))
        for path in old[:-keep]:
            path.unlink(missing_ok=True)
    return created


def setup(app, folder):
    async def run(app):
        async def loop():
            while True:
                try:
                    if await asyncio.to_thread(backup, folder):
                        print("Tägliche Sicherung erstellt.", flush=True)
                except (OSError, sqlite3.Error) as exc:
                    print(f"Sicherung nicht möglich ({type(exc).__name__}).", flush=True)
                await asyncio.sleep(CHECK_EVERY)
        task = asyncio.create_task(loop(), name="sicherung")
        yield
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task
    app.cleanup_ctx.append(run)
