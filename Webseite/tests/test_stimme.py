"""The voice of the website with a small stand-in instead of the real one."""
from __future__ import annotations

import asyncio
import os
import sys
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import common  # noqa: F401  (paths and private folders)
import stimme_api
from test_social_api import SiteCase

HELPER = Path(__file__).with_name("stimme_nachbau.py")


class Words(unittest.TestCase):
    def test_foreign_words_signs_and_addresses(self):
        for text, wanted in (("Jarvis liest den Live-Chat auf YouTube.", "Dschaawis liest den Leif-Tschätt auf Juhtjuhb."), ("Schreib !regeln oder /pause", "Schreib Ausrufezeichen regeln oder Schrägstrich pause"),
                             ("Schau auf https://www.twitch.tv/x 🎉", "Schau auf twitch.tv/x"), ("Der Bote botet, Chatten", "Der Bote botet, Chatten"), ("Bist du live? Ja!", "Bist du leif? Ja!")):
            self.assertEqual(stimme_api.spoken(text), wanted)

    def test_every_change_of_the_voice_gets_new_names(self):
        self.assertNotEqual(stimme_api.identity("jarvis", "Hallo"), stimme_api.identity("ultron", "Hallo"))
        self.assertRegex(stimme_api.identity("jarvis", "Hallo"), r"^[0-9a-f]{32}$")


class VoiceCase(SiteCase):
    async def asyncSetUp(self):
        await super().asyncSetUp()
        self.voice = self.app["voice"]
        self.voice.command = [sys.executable, str(HELPER), str(Path(self.temp.name) / "starts.txt")]
        self.addAsyncCleanup(self.voice.stop)

    def say(self, text="Hallo zusammen.", who="jarvis", **more):
        return self.post("/api/stimme", {"wer": who, "text": text}, **more)

    async def sound(self, name, who=None, headers=None):
        async with self.client.get("/api/stimme/" + name, headers={**(who or self.me), **(headers or {})}) as response:
            return response.status, response.headers.get("Content-Type", ""), await response.read()

    def starts(self):
        return (Path(self.temp.name) / "starts.txt").read_text(encoding="utf-8").splitlines()

    def spoken(self):
        file = self.voice.folder / "gesagt.txt"
        return file.read_text(encoding="utf-8").splitlines() if file.exists() else []

    async def test_a_sentence_is_spoken_once_and_can_be_heard(self):
        first, second = await asyncio.gather(self.say(), self.say())
        self.assertEqual(first, second)
        self.assertEqual(await self.say(), first)
        self.assertEqual(self.spoken(), ["Hallo zusammen."])
        status, kind, data = await self.sound(first["id"])
        self.assertEqual((status, kind, data[:4]), (200, "audio/wav", b"RIFF"))
        status, _, part = await self.sound(first["id"], headers={"Range": "bytes=0-1"})  # Safari always asks like this first.
        self.assertEqual((status, part), (206, b"RI"))

    async def test_sentences_spoken_in_advance_need_no_voice(self):
        self.voice.command = None
        await self.say("Fertiger Satz.", expect=503)
        folder = self.voice.folder / "fest"
        folder.mkdir(parents=True)
        (folder / (stimme_api.identity("ultron", "Fertiger Satz.") + ".mp3")).write_bytes(b"ID3x")
        answer = await self.say("Fertiger Satz.", "ultron")
        self.assertEqual((await self.sound(answer["id"]))[1:], ("audio/mpeg", b"ID3x"))

    async def test_only_with_an_account_and_only_real_requests(self):
        stranger = {key: value for key, value in self.me.items() if key != "Cookie"}
        await self.say(who="jarvis", expect=200)
        await self.post("/api/stimme", {"wer": "jarvis", "text": "Hallo"}, who=stranger, expect=401)
        self.assertEqual((await self.sound("0" * 32, who=stranger))[0], 401)
        for body in ({"wer": "x", "text": "Hallo"}, {"wer": [], "text": "Hallo"}, {"wer": "jarvis", "text": "🎉"}):
            await self.post("/api/stimme", body, expect=422)
        for text in (None, 5, "", "a" * 401):
            await self.post("/api/stimme", {"wer": "jarvis", "text": text}, expect=400)
        for name in ("..%2Fgesagt.txt", "0" * 32, "x" * 32):
            self.assertEqual((await self.sound(name))[0], 404)

    async def test_a_broken_voice_rests_and_says_nothing_private(self):
        await self.say("Geheimer Satz kaputt.", expect=503)
        await self.say("Danach.", expect=503)
        self.assertNotIn("Geheimer", self.output.getvalue())
        self.assertIn("[Stimme]", self.output.getvalue())
        self.voice.broken_until = 0
        await self.say("Danach.")
        self.assertEqual(list((self.voice.folder / "frei").glob("*.teil")), [])

    async def test_too_many_at_once_and_too_many_in_a_row(self):
        answers = await asyncio.gather(*(self.client.post("/api/stimme", json={"wer": "jarvis", "text": f"langsam {n}"}, headers=self.me) for n in range(9)))
        self.assertEqual(sorted(answer.status for answer in answers), [200] * 6 + [503] * 3)
        self.voice.spoken.clear()
        friend = self.account("freund")
        for _ in range(stimme_api.PER_USER):
            self.voice.room("owner")
        await self.say("Noch einer.", expect=503)
        await self.say("langsam 0")  # What is there already is always free.
        await self.post("/api/stimme", {"wer": "jarvis", "text": "Noch einer."}, who=friend)

    async def test_one_fault_ends_the_waiting_ones_as_well(self):
        answers = await asyncio.gather(*(self.client.post("/api/stimme", json={"wer": "jarvis", "text": text}, headers=self.me) for text in ("kaputt", "Zwei.", "Drei.")))
        self.assertEqual(([answer.status for answer in answers], len(self.starts())), ([503] * 3, 1))

    async def test_closing_does_not_wait_for_the_queue(self):
        waiting = [asyncio.create_task(self.voice.sound("jarvis", f"ewig {n}", "owner")) for n in range(4)]
        while not self.voice.process:
            await asyncio.sleep(.01)
        await asyncio.sleep(.1)
        begin = time.monotonic()
        await self.voice.close()
        self.assertLess(time.monotonic() - begin, 3)
        self.assertTrue(all(isinstance(result, (asyncio.CancelledError, stimme_api.ApiError)) for result in await asyncio.gather(*waiting, return_exceptions=True)))
        await self.say("Zu spät.", expect=503)
        self.assertEqual(len(self.starts()), 1)

    async def test_what_nobody_waits_for_any_more_is_left_out(self):
        first = asyncio.create_task(self.voice.sound("jarvis", "langsam", "owner"))
        await asyncio.sleep(.05)
        gone = asyncio.create_task(self.voice.sound("jarvis", "Verlassen.", "owner", lambda: False))
        await self.voice.sound("jarvis", "Gewollt.", "owner")
        await asyncio.gather(first, gone, return_exceptions=True)
        self.assertEqual(self.spoken(), ["langsam", "Gewollt."])

    async def test_old_and_too_many_sounds_disappear_but_never_the_fixed_ones(self):
        name = (await self.say())["id"]
        fixed = self.voice.folder / "fest" / "a.mp3"
        fixed.parent.mkdir(parents=True)
        fixed.write_bytes(b"x")
        for path in (self.voice.folder / "frei" / f"{name}.wav", fixed):
            os.utime(path, (time.time() - 8 * 86400,) * 2)
        await self.say("Etwas Neues.")
        self.assertEqual((await self.sound(name))[0], 404)
        self.assertTrue(fixed.exists())

    async def test_the_voice_gets_no_secrets_and_goes_to_sleep(self):
        with patch.dict(os.environ, {"DASHBOARD_SETUP_KEY": "x", "HELPER_OLLAMA_URL": "x", "DCBOTS_DASHBOARD_DIR": "x"}):
            await self.say()
        self.assertNotRegex(self.starts()[0], "DASHBOARD_|HELPER_|DCBOTS_")
        self.assertTrue(self.voice.process.pid)
        await self.voice.stop()
        self.assertIsNone(self.voice.process)
        await self.say("Wieder wach.")


if __name__ == "__main__":
    unittest.main()
