"""Private file for app keys and access tokens. Never copied into the database or the website."""
from __future__ import annotations

import json
import os
import tempfile
import threading
from pathlib import Path

from .store import social_path


class Vault:
    """{"apps": {platform: {"client_id", "client_secret"}}, "tokens": {slot: {...}}}

    Two processes use this file: the website writes app keys, the chat worker writes tokens.
    Every change therefore re-reads the file first and replaces it in one step.
    """

    def __init__(self, path=None):
        self.path = Path(path) if path else social_path().with_name("social-zugang.json")
        self.lock_path = self.path.with_name(self.path.name + ".lock")
        self.thread_lock = threading.Lock()

    def _read(self):
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            data = {}
        if not isinstance(data, dict):
            raise ValueError("Die private Zugangsdatei ist beschädigt.")
        return {"apps": dict(data.get("apps") or {}), "tokens": dict(data.get("tokens") or {})}

    def _write(self, data):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        handle, name = tempfile.mkstemp(prefix=".zugang-", dir=str(self.path.parent))
        try:
            with os.fdopen(handle, "w", encoding="utf-8") as file:
                json.dump(data, file)
                file.flush()
                os.fsync(file.fileno())
            if os.name == "posix":
                os.chmod(name, 0o600)
            os.replace(name, self.path)
        except BaseException:
            Path(name).unlink(missing_ok=True)
            raise

    def _change(self, edit):
        with self.thread_lock, FileLock(self.lock_path):
            data = self._read()
            edit(data)
            self._write(data)

    def app(self, platform):
        return dict(self._read()["apps"].get(platform) or {})

    def set_app(self, platform, client_id, client_secret=None):
        """An omitted secret keeps the stored one, but only while the client id stays the same."""
        def edit(data):
            old = data["apps"].get(platform) or {}
            secret = client_secret if client_secret else (old.get("client_secret", "") if old.get("client_id") == client_id else "")
            data["apps"][platform] = {"client_id": client_id, "client_secret": secret}
        self._change(edit)

    def public_app(self, platform):
        value = self.app(platform)
        return {"client_id": value.get("client_id", ""), "has_secret": bool(value.get("client_secret"))}

    def token(self, slot):
        return dict(self._read()["tokens"].get(slot) or {})

    def set_token(self, slot, value):
        self._change(lambda data: data["tokens"].__setitem__(slot, dict(value)))

    def remove_token(self, slot):
        self._change(lambda data: data["tokens"].pop(slot, None))


class FileLock:
    """Short cross-process lock, released by the system if a process dies."""

    def __init__(self, path):
        self.path, self.file = Path(path), None

    def __enter__(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.file = open(self.path, "a+b")
        if os.name == "nt":
            import msvcrt
            self.file.seek(0)
            msvcrt.locking(self.file.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl
            fcntl.flock(self.file.fileno(), fcntl.LOCK_EX)
        return self

    def __exit__(self, *_):
        try:
            if os.name == "nt":
                import msvcrt
                self.file.seek(0)
                msvcrt.locking(self.file.fileno(), msvcrt.LK_UNLCK, 1)
        finally:
            self.file.close()
