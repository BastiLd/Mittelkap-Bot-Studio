"""Shared test setup: private temporary folders, made-up IDs, no network and no real bot.

Start all tests from the repository root:  python -m unittest discover -s Webseite/tests
"""
from __future__ import annotations

import atexit
import importlib
import os
import shutil
import sys
import tempfile
import types
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.dont_write_bytecode = True
for folder in (REPO, REPO / "Jarvis", REPO / "Chatbot", REPO / "Webseite"):
    sys.path.insert(0, str(folder))

# Even a test that forgets its own path must never reach the real shared folder or a real server.
PRIVATE = tempfile.mkdtemp(prefix="studio-test-")
atexit.register(shutil.rmtree, PRIVATE, ignore_errors=True)
for name in [key for key in os.environ if key.startswith(("DASHBOARD_", "HELPER_", "DCBOTS_"))]:
    del os.environ[name]
os.environ["DCBOTS_DASHBOARD_DIR"] = PRIVATE

STUBBED = set()


def _stub(name, setup):
    """Only while a neighbouring part does not exist yet. A broken part still fails loudly."""
    try:
        importlib.import_module(name)
    except ImportError as exc:
        module = types.ModuleType(name)
        module.setup = setup
        sys.modules[name] = module
        STUBBED.add(name)
        print(f"Hinweis: {name} fehlt noch und ist im Test ersetzt ({exc}).", file=sys.stderr)


_stub("social_api", lambda app, path=None: app.__setitem__("social", types.SimpleNamespace(close=lambda: None)))
_stub("helper_api", lambda app: None)

import server  # noqa: E402  (needs the paths above)

GUILD = "123456789012345678"
PASSWORD = "Testpasswort-2026-kein-echtes"
ORIGIN = "http://dashboard.test"
HEADERS = {"Host": "dashboard.test", "Origin": ORIGIN}
