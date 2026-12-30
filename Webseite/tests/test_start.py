"""start.py: who gets which secret, independent restarts and a clean stop. Nothing real is started."""
from contextlib import redirect_stderr, redirect_stdout
import importlib.util
import io
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import Mock, patch

from common import REPO
import start


class StartCase(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.root = Path(self.folder.name)
        for name in start.COMPONENTS:
            (self.root / name).mkdir()
            (self.root / name / start.entry_file(name)).write_text("", encoding="utf-8")
        self.env = {"JARVIS_DISCORD_TOKEN": "fake-jarvis-token", "ULTRON_DISCORD_TOKEN": "fake-ultron-token",
                    "DASHBOARD_PUBLIC_URL": "http://example.test:8014", "DASHBOARD_SETUP_KEY": "fake-setup-key",
                    "JARVIS_YOUTUBE_API_KEY": "fake-youtube-key", "UI_PASSWORD": "private-manager-password",
                    "BOT_TOKEN": "unrelated-token", "DISCORD_TOKEN": "ambiguous-token", "PATH": os.environ["PATH"]}

    def tearDown(self):
        self.folder.cleanup()

    def shared(self, **changes):
        return {**self.env, "DCBOTS_DASHBOARD_DIR": str(self.root / "gemeinsam"), **changes}


class SupervisorTests(StartCase):
    def test_tokens_and_manager_passwords_never_cross_process_boundaries(self):
        envs = start.environments(self.root, self.env)
        self.assertEqual(envs["Jarvis"]["DISCORD_TOKEN"], self.env["JARVIS_DISCORD_TOKEN"])
        self.assertEqual(envs["Ultron"]["DISCORD_TOKEN"], self.env["ULTRON_DISCORD_TOKEN"])
        self.assertNotIn("DISCORD_TOKEN", envs["Dashboard"])
        self.assertNotIn("DISCORD_TOKEN", envs["Chatbot"])
        self.assertIn("YOUTUBE_API_KEY", envs["Jarvis"])
        self.assertNotIn("YOUTUBE_API_KEY", envs["Ultron"])
        self.assertNotIn("YOUTUBE_API_KEY", envs["Dashboard"])
        self.assertIn("DASHBOARD_SETUP_KEY", envs["Dashboard"])
        for name in ("Jarvis", "Ultron", "Chatbot"):
            self.assertNotIn("DASHBOARD_SETUP_KEY", envs[name])
        for env in envs.values():
            self.assertFalse(any(k.startswith(start.PREFIXES) for k in env))
            self.assertNotIn("UI_PASSWORD", env)
            self.assertNotIn("BOT_TOKEN", env)
            self.assertEqual(env["DCBOTS_DASHBOARD_DIR"], str(self.root / "private-control"))
        self.assertFalse((self.root / "private-control").exists())

    def test_missing_token_names_and_invalid_address_fail_without_values(self):
        env = {**self.env, "ULTRON_DISCORD_TOKEN": ""}
        with self.assertRaisesRegex(ValueError, "ULTRON_DISCORD_TOKEN") as error:
            start.environments(self.root, env)
        self.assertNotIn(self.env["JARVIS_DISCORD_TOKEN"], str(error.exception))
        for url in ("http://user:password@example.test", "http://example.test/s/bots", "javascript:alert(1)"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                start.environments(self.root, {**self.env, "DASHBOARD_PUBLIC_URL": url})
        with self.assertRaises(ValueError):
            start.environments(self.root, {**self.env, "DASHBOARD_PORT": "0"})

    def test_jarvis_mode_requires_only_jarvis_token_and_runs_dashboard(self):
        selected = {key: value for key, value in self.env.items() if not key.startswith("ULTRON_")}
        envs = start.environments(self.root, selected, "jarvis")
        self.assertEqual(tuple(envs), ("Jarvis", "Dashboard"))
        self.assertEqual(envs["Jarvis"]["DISCORD_TOKEN"], self.env["JARVIS_DISCORD_TOKEN"])
        self.assertNotIn("DISCORD_TOKEN", envs["Dashboard"])

    def test_additional_dashboard_addresses_reach_only_dashboard(self):
        address = 'https://studio.example.test'
        envs = start.environments(self.root, {**self.env, 'DASHBOARD_ADDITIONAL_URLS': address})
        self.assertEqual(envs['Dashboard']['DASHBOARD_ADDITIONAL_URLS'], address)
        self.assertNotIn('DASHBOARD_ADDITIONAL_URLS', envs['Jarvis'])
        self.assertNotIn('DASHBOARD_ADDITIONAL_URLS', envs['Ultron'])

    def test_public_repository_webseite_folder_is_used_for_backend(self):
        (self.root / "Dashboard").rename(self.root / "Webseite")
        envs = start.environments(self.root, self.env, "jarvis")
        self.assertEqual(start.component_dir(self.root, "Dashboard"), self.root / "Webseite")
        with patch.object(start.subprocess, "Popen", return_value=Mock(stdout=io.StringIO(""))) as spawn, \
             patch.object(start.threading, "Thread"), redirect_stdout(io.StringIO()):
            start.launch(self.root, "Dashboard", envs["Dashboard"], [])
        self.assertEqual(spawn.call_args.kwargs["cwd"], self.root / "Webseite")
        self.assertEqual(spawn.call_args.args[0][-1], "server.py")

    def test_ultron_mode_requires_shared_absolute_control_but_no_jarvis_or_dashboard_credentials(self):
        selected = {"ULTRON_DISCORD_TOKEN": "fake-ultron", "DCBOTS_DASHBOARD_DIR": str(self.root / "private-control")}
        envs = start.environments(self.root, selected, "ultron")
        self.assertEqual(tuple(envs), ("Ultron",))
        self.assertNotIn("DASHBOARD_PUBLIC_URL", envs["Ultron"])
        self.assertEqual(envs["Ultron"]["DCBOTS_DASHBOARD_DIR"], str(self.root / "private-control"))
        for value in (None, "", "private-control", str(Path(self.root.anchor))):
            invalid = dict(selected)
            if value is None:
                invalid.pop("DCBOTS_DASHBOARD_DIR")
            else:
                invalid["DCBOTS_DASHBOARD_DIR"] = value
            with self.subTest(value=value), self.assertRaises(ValueError):
                start.environments(self.root, invalid, "ultron")

    def test_separate_workspaces_share_only_explicit_control_path(self):
        second = self.root / "ultron-workspace"
        (second / "Ultron").mkdir(parents=True)
        (second / "Ultron" / "bot.py").write_text("", encoding="utf-8")
        jarvis = start.environments(self.root, self.env, "jarvis")["Jarvis"]
        ultron = start.environments(second, {"ULTRON_DISCORD_TOKEN": "fake-ultron", "DCBOTS_DASHBOARD_DIR": jarvis["DCBOTS_DASHBOARD_DIR"]}, "ultron")["Ultron"]
        self.assertEqual(ultron["DCBOTS_DASHBOARD_DIR"], jarvis["DCBOTS_DASHBOARD_DIR"])
        self.assertNotEqual(ultron["DCBOTS_STATE_DIR"], jarvis["DCBOTS_STATE_DIR"])
        self.assertNotEqual(ultron["DCBOTS_SECRETS_DIR"], jarvis["DCBOTS_SECRETS_DIR"])

    def test_output_redacts_known_child_credentials(self):
        output = io.StringIO()
        process = Mock(stdout=io.StringIO("log fake-jarvis-token fake-setup-key fake-youtube-key\n"))
        with redirect_stdout(output):
            start.pump_output("Jarvis", process, start.sensitive_values(self.env))
        self.assertEqual(output.getvalue(), "[Jarvis] log [VERDECKT] [VERDECKT] [VERDECKT]\n")

    def test_redaction_also_works_for_a_token_pasted_with_spaces(self):
        env = {**self.env, "JARVIS_DISCORD_TOKEN": " fake-jarvis-token \n", "JARVIS_TIKTOK_ACCESS_TOKEN": "  "}
        self.assertEqual(start.environments(self.root, env)["Jarvis"]["DISCORD_TOKEN"], "fake-jarvis-token")
        output = io.StringIO()
        with redirect_stdout(output):
            start.pump_output("Jarvis", Mock(stdout=io.StringIO("log fake-jarvis-token Ende\n")), start.sensitive_values(env))
        self.assertEqual(output.getvalue(), "[Jarvis] log [VERDECKT] Ende\n")

    def test_shared_folder_pasted_with_a_line_break_is_the_same_folder(self):
        folder = str(self.root / "gemeinsam")
        env = start.environments(self.root, self.shared(DCBOTS_DASHBOARD_DIR=folder + "\n"), "ultron")["Ultron"]
        self.assertEqual(env["DCBOTS_DASHBOARD_DIR"], folder)

    def test_strange_characters_never_stop_reading_the_log_of_a_part(self):
        """Otherwise the part would wait forever for someone to read its next line."""
        window = io.TextIOWrapper(io.BytesIO(), encoding="ascii", newline="\n")
        with redirect_stdout(window):
            start.pump_output("Chatbot", Mock(stdout=io.StringIO("Grüße \U0001f600\nweiter\n")), [])
        self.assertEqual(window.buffer.getvalue(), b"[Chatbot] Gr??e ?\n[Chatbot] weiter\n")

    def test_closed_log_window_still_stops_every_part(self):
        class Closed(io.StringIO):
            def write(self, _):
                raise BrokenPipeError("weg")
        process = Mock(stdout=io.StringIO("Zeile\n" * 3))
        with redirect_stdout(Closed()):
            start.pump_output("Jarvis", process, [])
            self.assertEqual(process.stdout.read(), "")
            with patch.object(start.subprocess, "Popen", return_value=process), patch.object(start, "stop_children") as cleanup, \
                 patch.object(start.signal, "signal"), patch.object(start.threading, "Thread"):
                process.poll.return_value = 3
                self.assertEqual(start.run(self.root, start.environments(self.root, self.shared(), "ultron"), []), 3)
        cleanup.assert_called_once_with({"Ultron": process})

    def test_partial_start_failure_stops_already_created_children(self):
        process = Mock(stdout=io.StringIO(""))
        with patch.object(start.subprocess, "Popen", side_effect=[process, OSError("failed")]), \
             patch.object(start, "stop_children") as cleanup, \
             patch.object(start.signal, "signal"), patch.object(start.threading, "Thread"), redirect_stdout(io.StringIO()):
            with self.assertRaises(OSError):
                start.run(self.root, start.environments(self.root, self.env), [])
        cleanup.assert_called_once_with({"Jarvis": process})

    def test_ultron_only_supervisor_does_not_start_other_components(self):
        process = Mock(stdout=io.StringIO(""))
        process.poll.return_value = 2
        envs = start.environments(self.root, {**self.env, "DCBOTS_DASHBOARD_DIR": str(self.root / "private-control")}, "ultron")
        with patch.object(start.subprocess, "Popen", return_value=process) as spawn, \
             patch.object(start, "stop_children") as cleanup, patch.object(start.signal, "signal"), \
             patch.object(start.threading, "Thread"), redirect_stdout(io.StringIO()):
            self.assertEqual(start.run(self.root, envs, []), 2)
        spawn.assert_called_once()
        self.assertEqual(spawn.call_args.kwargs["cwd"], self.root / "Ultron")
        cleanup.assert_called_once_with({"Ultron": process})

    def test_stop_requests_graceful_exit_then_forces_unresponsive_children(self):
        process = Mock()
        process.poll.return_value = None
        with patch.object(start, "request_exit") as stop:
            start.stop_children({"Jarvis": process}, timeout=0)
        self.assertEqual(stop.call_args_list[0].args, (process,))
        self.assertEqual(stop.call_args_list[1].kwargs, {"force": True})


class ServiceModeTests(StartCase):
    """The website and the chat bot run without Jarvis and Ultron. They must never see a Discord token."""

    def tokens(self, env):
        return [value for value in env.values() if value in (self.env["JARVIS_DISCORD_TOKEN"], self.env["ULTRON_DISCORD_TOKEN"], self.env["DISCORD_TOKEN"], self.env["BOT_TOKEN"])]

    def test_every_mode_starts_exactly_its_parts(self):
        expected = {"all": ("Jarvis", "Ultron", "Dashboard", "Chatbot"), "zentrale": ("Dashboard", "Chatbot"), "jarvis": ("Jarvis", "Dashboard"),
                    "jarvis-bot": ("Jarvis",), "ultron": ("Ultron",), "chatbot": ("Chatbot",)}
        self.assertEqual(set(start.SERVICE_MODES), set(expected))
        for mode, parts in expected.items():
            with self.subTest(mode=mode):
                self.assertEqual(tuple(start.environments(self.root, self.shared(), mode)), parts)

    def test_only_a_discord_bot_ever_gets_a_discord_token_and_only_its_own(self):
        for mode in start.SERVICE_MODES:
            for name, env in start.environments(self.root, self.shared(), mode).items():
                with self.subTest(mode=mode, part=name):
                    own = self.env[name.upper() + "_DISCORD_TOKEN"] if name in start.DISCORD_BOTS else None
                    self.assertEqual(self.tokens(env), [own] if own else [])
                    self.assertEqual("DISCORD_TOKEN" in env, bool(own))
                    self.assertFalse(any(key.startswith(start.PREFIXES) for key in env))
                    self.assertNotIn("UI_PASSWORD", env)

    def test_zentrale_needs_no_discord_token_at_all(self):
        envs = start.environments(self.root, {"DASHBOARD_PUBLIC_URL": "http://example.test:8014", "DCBOTS_DASHBOARD_DIR": str(self.root / "gemeinsam"),
                                              "DASHBOARD_SETUP_KEY": "fake-setup-key", "HELPER_OLLAMA_URL": "http://ki.example.test:11434", "HELPER_OLLAMA_MODEL": "beispiel"}, "zentrale")
        self.assertEqual(envs["Dashboard"]["DASHBOARD_SETUP_KEY"], "fake-setup-key")
        self.assertEqual(envs["Dashboard"]["HELPER_OLLAMA_URL"], "http://ki.example.test:11434")
        self.assertEqual({key for key in envs["Chatbot"] if key.startswith(("DASHBOARD_", "HELPER_"))}, set())
        self.assertEqual({env["DCBOTS_DASHBOARD_DIR"] for env in envs.values()}, {str(self.root / "gemeinsam")})

    def test_modes_that_share_the_folder_must_be_told_where_it_is(self):
        for mode in ("zentrale", "jarvis-bot", "ultron", "chatbot"):
            for value in (None, "", "   "):
                env = self.shared(DCBOTS_DASHBOARD_DIR=value)
                if value is None:
                    del env["DCBOTS_DASHBOARD_DIR"]
                with self.subTest(mode=mode, value=value), self.assertRaisesRegex(ValueError, "DCBOTS_DASHBOARD_DIR") as error:
                    start.environments(self.root, env, mode)
                self.assertNotIn("fake", str(error.exception))
            for value in ("gemeinsam", str(Path(self.root.anchor))):
                with self.subTest(mode=mode, value=value), self.assertRaises(ValueError):
                    start.environments(self.root, self.shared(DCBOTS_DASHBOARD_DIR=value), mode)

    def test_modes_without_website_need_no_address_and_missing_files_are_named(self):
        env = self.shared()
        del env["DASHBOARD_PUBLIC_URL"]
        for mode in ("jarvis-bot", "ultron", "chatbot"):
            start.environments(self.root, env, mode)
        with self.assertRaisesRegex(ValueError, "DASHBOARD_PUBLIC_URL"):
            start.environments(self.root, env, "zentrale")
        (self.root / "Chatbot" / "bot.py").unlink()
        with self.assertRaisesRegex(ValueError, "Chatbot/bot.py"):
            start.environments(self.root, self.shared(), "zentrale")
        start.environments(self.root, self.shared(), "jarvis-bot")

    def check(self, mode, env):
        output, errors = io.StringIO(), io.StringIO()
        with patch.object(start, "workspace", return_value=self.root), patch.dict(os.environ, env, clear=True), \
             patch.object(start.sys, "argv", ["start.py", "--services", mode, "--check"]), patch.object(start, "launch") as launch, \
             redirect_stdout(output), redirect_stderr(errors):
            code = start.main()
        launch.assert_not_called()
        return code, output.getvalue() + errors.getvalue()

    def test_check_starts_nothing_writes_nothing_and_prints_no_secret(self):
        for mode in start.SERVICE_MODES:
            with self.subTest(mode=mode):
                code, text = self.check(mode, self.shared())
                self.assertEqual(code, 0, text)
                self.assertNotIn("fake", text)
        self.assertEqual(self.check("zentrale", {**self.env, "DCBOTS_DASHBOARD_DIR": ""})[0], 2)
        self.assertEqual({path.name for path in self.root.iterdir()}, set(start.COMPONENTS))


class FakeTime:
    """Replaces both the clock and the waiting of the supervisor: one round is one second."""

    def __init__(self, end):
        self.now, self.end, self.stopped = 0, end, False

    def __call__(self):
        return self.now

    def wait(self, _):
        self.now += 1
        return self.stopped or self.now >= self.end

    def set(self):
        self.stopped = True

    def is_set(self):
        return self.stopped


class RestartTests(StartCase):
    def supervise(self, mode, lifetimes, end, code=1):
        """lifetimes: {part: seconds until it ends} or a list per start; missing parts run forever; OSError: cannot start."""
        fake, starts = FakeTime(end), []

        def launch(root, label, env, values):
            number = sum(name == label for name, _ in starts)
            starts.append((label, fake.now))
            life = lifetimes.get(label)
            if isinstance(life, list):
                life = life[min(number, len(life) - 1)]
            if life is OSError:
                raise OSError("fake-kein-speicher")
            born = fake.now
            return Mock(poll=lambda: code if life is not None and fake.now >= born + life else None)
        output = io.StringIO()
        with patch.object(start, "launch", launch), patch.object(start.threading, "Event", return_value=fake), \
             patch.object(start, "stop_children") as cleanup, patch.object(start.signal, "signal"), redirect_stdout(output):
            result = start.run(self.root, start.environments(self.root, self.shared(), mode), [], clock=fake)
        cleanup.assert_called_once()
        self.stopped_parts = set(cleanup.call_args.args[0])
        self.output = output.getvalue()
        return result, {name: [moment for label, moment in starts if label == name] for name in start.SERVICE_MODES[mode]}

    @staticmethod
    def pauses(starts, life):
        return [later - earlier - life for earlier, later in zip(starts, starts[1:])]

    def test_crashing_bot_restarts_with_growing_pauses_while_everything_else_keeps_running(self):
        result, starts = self.supervise("all", {"Jarvis": 1}, 900)
        self.assertEqual(self.pauses(starts["Jarvis"], 1), [5, 15, 60, 300, 300])
        for name in ("Ultron", "Dashboard", "Chatbot"):
            self.assertEqual(starts[name], [0])
        self.assertEqual(result, 0)
        self.assertEqual(self.stopped_parts, set(start.COMPONENTS))
        self.assertIn("die anderen Teile laufen weiter", self.output)

    def test_two_crashing_parts_have_their_own_counters(self):
        _, starts = self.supervise("zentrale", {"Dashboard": [3, None], "Chatbot": 1}, 120)
        self.assertEqual(self.pauses(starts["Dashboard"], 3), [5])
        self.assertEqual(self.pauses(starts["Chatbot"], 1), [5, 15, 60])

    def test_long_healthy_run_starts_again_with_the_short_pause(self):
        healthy = start.STABLE_AFTER + 1
        _, starts = self.supervise("zentrale", {"Chatbot": [1, 1, healthy, 1, None]}, 2000)
        moments = starts["Chatbot"]
        lives = [1, 1, healthy, 1]
        self.assertEqual([later - earlier - life for earlier, later, life in zip(moments, moments[1:], lives)], [5, 15, 5, 15])

    def test_part_that_ends_without_an_error_is_started_again_too(self):
        _, starts = self.supervise("zentrale", {"Dashboard": [1, None]}, 60, code=0)
        self.assertEqual(starts["Dashboard"], [0, 6])

    def test_failed_restart_does_not_take_the_website_down(self):
        result, starts = self.supervise("zentrale", {"Chatbot": [1, OSError, OSError, None]}, 200)
        self.assertEqual(starts["Dashboard"], [0])
        self.assertEqual(starts["Chatbot"], [0, 6, 21, 81])
        self.assertEqual(result, 0)
        self.assertNotIn("fake-kein-speicher", self.output)

    def test_single_part_ends_so_that_the_manager_sees_the_failure(self):
        for mode in ("jarvis-bot", "ultron", "chatbot"):
            part, = start.SERVICE_MODES[mode]
            for code, expected in ((3, 3), (0, 1), (-9, 1)):
                with self.subTest(mode=mode, code=code):
                    result, starts = self.supervise(mode, {part: 1}, 500, code)
                    self.assertEqual(result, expected)
                    self.assertEqual(starts[part], [0])


CHILD = """import json, os, pathlib, time
pathlib.Path.home()  # Website and bots ask for it while starting. It must be known on every system.
place = pathlib.Path(os.environ["DCBOTS_DASHBOARD_DIR"])
name = pathlib.Path.cwd().name
(place / (name + ".tmp")).write_text(json.dumps(dict(os.environ)), encoding="utf-8")
os.replace(place / (name + ".tmp"), place / (name + ".json"))
print("bereit", flush=True)
try:
    time.sleep(60)
except KeyboardInterrupt:
    (place / (name + ".sauber")).touch()
"""


class RealProcessTests(StartCase):
    """Small harmless child processes instead of the real parts."""

    def run_real(self, mode, on_ready=None):
        children, launch, popen = [], start.launch, subprocess.Popen
        shared = self.root / "gemeinsam"
        shared.mkdir()

        def remember(*args):
            children.append(launch(*args))
            return children[-1]

        def hidden(*args, **options):  # Never show a console window on the desktop.
            return popen(*args, **options, **({"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" else {}))
        parts = start.SERVICE_MODES[mode]
        if on_ready:
            def watch():
                deadline = time.monotonic() + 20
                while time.monotonic() < deadline and not all((shared / (name + ".json")).exists() for name in parts):
                    time.sleep(.05)
                on_ready()
            threading.Thread(target=watch, daemon=True).start()
        output, handler = io.StringIO(), signal.getsignal(signal.SIGTERM)
        env = {**os.environ, **self.shared()}
        try:
            with patch.object(start, "launch", remember), patch.object(start.subprocess, "Popen", hidden), redirect_stdout(output):
                result = start.run(self.root, start.environments(self.root, env, mode), start.sensitive_values(env))
            alive = [child for child in children if child.poll() is None]
        finally:
            for child in children:
                if child.poll() is None:
                    child.kill()
                child.wait(10)
                child.stdout.close()
        self.assertEqual(alive, [])
        self.assertIs(signal.getsignal(signal.SIGTERM), handler)
        return result, children, shared, output.getvalue()

    def test_sigterm_stops_every_child_and_no_child_ever_saw_a_discord_token(self):
        for name in ("Dashboard", "Chatbot"):
            (self.root / name / start.entry_file(name)).write_text(CHILD, encoding="utf-8")
        result, children, shared, output = self.run_real("zentrale", lambda: signal.raise_signal(signal.SIGTERM))
        self.assertEqual(result, 0, output)
        self.assertEqual(len(children), 2)
        for name in ("Dashboard", "Chatbot"):
            text = (shared / (name + ".json")).read_text(encoding="utf-8")
            for key in ("JARVIS_DISCORD_TOKEN", "ULTRON_DISCORD_TOKEN", "DISCORD_TOKEN", "BOT_TOKEN", "UI_PASSWORD"):
                self.assertNotIn(self.env[key], text)
                self.assertNotIn(key, json.loads(text))
            if os.name == "posix":
                self.assertTrue((shared / (name + ".sauber")).exists())

    def test_every_part_writes_its_log_the_way_it_is_read(self):
        env = start.environments(self.root, self.shared(**{key: os.environ[key] for key in ("SYSTEMROOT", "LANG") if key in os.environ}), "jarvis-bot")["Jarvis"]
        text = "Jarvis läuft \U0001f600"
        result = subprocess.run([sys.executable, "-c", f"print({ascii(text)})"], env=env, capture_output=True, timeout=30,
                                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
        self.assertEqual(result.stdout.decode("utf-8").rstrip(), text, result.stderr)

    def test_single_real_part_passes_its_exit_code_on(self):
        (self.root / "Jarvis" / "bot.py").write_text("raise SystemExit(3)", encoding="utf-8")
        result, children, _, _ = self.run_real("jarvis-bot")
        self.assertEqual((result, len(children)), (3, 1))


def load_build_packages():
    # Its folder also holds a start.py, so it must not come onto the search path.
    spec = importlib.util.spec_from_file_location("build_packages", REPO / "Allgemein" / "build_packages.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


build_packages = load_build_packages()


class PackageTests(unittest.TestCase):
    def test_packlists_keep_runtime_state_and_credentials_out_of_both_archives(self):
        lists = build_packages.packlists()
        for filename, entries in lists.items():
            for name in entries:
                pieces = name.split("/")
                self.assertNotIn("data", pieces)
                self.assertNotIn("logs", pieces)
                self.assertNotIn("private-control", pieces)
                self.assertNotIn(".env", pieces)
                self.assertNotIn("config.local.json", pieces)
                self.assertNotIn(".venv", pieces)
                self.assertFalse(name.endswith((".db", ".sqlite", ".sqlite3", ".pyc")))
        public = lists["Mittelkap-WebHafen.zip"]
        self.assertIn("index.html", public)
        self.assertIn("static/app.js", public)
        self.assertFalse(any(name.endswith(".py") or "Manager.env" in name for name in public))
        self.assertIn("start.py", lists["Mittelkap-Manager.zip"])
        self.assertIn("requirements.txt", lists["Mittelkap-Manager.zip"])
        for name in ("Jarvis", "Ultron"):
            self.assertIn(f"{name}/botapp/editor_catalog.json", lists["Mittelkap-Manager.zip"])
            bundled = {path.split("/")[-1] for path in lists["Mittelkap-Manager.zip"] if path.startswith(f"{name}/assets/fonts/")}
            self.assertEqual(bundled, set(build_packages.FONT_FILES))


if __name__ == "__main__":
    unittest.main()
