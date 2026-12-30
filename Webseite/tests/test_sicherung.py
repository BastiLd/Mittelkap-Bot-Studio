from __future__ import annotations

import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import sicherung


class BackupTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.folder = Path(self.temp.name)
        self.live = sqlite3.connect(self.folder / "control.sqlite")
        self.live.execute("PRAGMA journal_mode=WAL")
        self.live.execute("CREATE TABLE t (v)")
        self.live.execute("INSERT INTO t VALUES (1)")
        self.live.commit()

    def tearDown(self):
        self.live.close()
        self.temp.cleanup()

    def test_open_database_is_copied_with_its_latest_rows(self):
        created = sicherung.backup(self.folder)
        self.assertEqual([p.name[11:] for p in created], ["control.sqlite"])
        copy = sqlite3.connect(created[0])
        self.assertEqual(copy.execute("SELECT v FROM t").fetchall(), [(1,)])
        copy.close()
        self.assertEqual(sicherung.backup(self.folder), [])

    def test_only_the_last_seven_own_copies_remain(self):
        (self.folder / "sicherungen").mkdir()
        foreign = self.folder / "sicherungen" / "wichtig-control.sqlite"
        foreign.write_text("bleibt")
        for day in range(10):
            sicherung.backup(self.folder, now=1_800_000_000 + day * 86400)
        names = sorted(p.name for p in (self.folder / "sicherungen").iterdir())
        self.assertEqual(len(names), 8)
        self.assertTrue(foreign.exists())
        self.assertTrue(names[0] > "2027-01-17")

    def test_nothing_happens_without_a_database(self):
        with tempfile.TemporaryDirectory() as empty:
            self.assertEqual(sicherung.backup(empty), [])
            self.assertEqual(list(Path(empty).iterdir()), [])


if __name__ == "__main__":
    unittest.main()
