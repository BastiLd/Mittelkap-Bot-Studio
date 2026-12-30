"""Shared storage: links, odd text, two processes at once."""
from __future__ import annotations

import sys
import tempfile
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from social.store import SocialStore


class StoreTests(unittest.TestCase):
    def test_another_link_becomes_the_main_link_when_it_is_deleted(self):
        store = SocialStore(":memory:")
        self.addCleanup(store.close)
        first = store.save_link({"name": "discord", "url": "https://discord.gg/abc"})
        store.save_link({"name": "insta", "url": "https://instagram.com/abc"})
        self.assertTrue(first["main"])
        store.delete("links", first["id"])
        self.assertEqual([(link["name"], link["main"]) for link in store.links()], [("insta", True)])
        store.delete("links", store.links()[0]["id"])
        self.assertEqual(store.links(), [])

    def test_half_an_emoji_is_dropped_instead_of_breaking_the_save(self):
        store = SocialStore(":memory:")
        self.addCleanup(store.close)
        self.assertEqual(store.save_command({"name": "hi", "reply": "Hallo \ud83d"})["reply"], "Hallo")

    def test_many_can_create_the_file_at_the_same_moment(self):
        with tempfile.TemporaryDirectory() as folder:
            problems, gate = [], threading.Barrier(6)

            def begin():
                gate.wait()
                try:
                    SocialStore(Path(folder) / "social.sqlite").close()
                except Exception as exc:
                    problems.append(repr(exc))
            threads = [threading.Thread(target=begin) for _ in range(6)]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()
            self.assertEqual(problems, [])


if __name__ == "__main__":
    unittest.main()
