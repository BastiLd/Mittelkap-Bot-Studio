"""The powers of the owner of the website, tried from the chat: locks, limits and the history of all changes.

The real website runs next to the real rules of the chat. Both use the same two files, each with connections of its own, like the
two programs do. The other half shows that the chat does not care when the database of the website is missing, broken or busy.
"""
from __future__ import annotations

import contextlib
import json
import random
import sqlite3
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO / "Chatbot"), str(REPO / "Chatbot" / "tests")]

import bot  # noqa: E402
from social import oversight, schema  # noqa: E402
from social.core import ChatMessage, StreamInfo  # noqa: E402
from social.engine import Engine  # noqa: E402
from social.language import CHANGING  # noqa: E402
from social.oversight import Oversight  # noqa: E402
from social.simulator import ProbeChat  # noqa: E402
from social.store import SocialStore  # noqa: E402
from social.worker import Worker  # noqa: E402
from test_engine import EngineCase  # noqa: E402

PATHS = list(sys.path)
sys.path.insert(0, str(REPO / "Webseite" / "tests"))
from test_operator import OperatorCase  # noqa: E402
import operator_api  # noqa: E402
sys.path[:] = PATHS  # The other tests of the chat bot must not find a "bot" of somebody else.

ONLY_WEBSITE = "Befehle ändern geht gerade nur auf der Webseite."
LOCKED = "Befehle kann gerade nur der Besitzer der Webseite ändern."
# Everything that can be ordered in the chat and stays stored, said in both ways. {x} is a command that exists.
CHANGES = ("!befehl neu insta Folgt mir", "!befehl ändern {x} Neuer Text", "!befehl weg {x}", "Jarvis, neuer Befehl !insta: Folgt mir auf Instagram", "Jarvis, ändere den Befehl !{x}: Neuer Text",
           "Jarvis, lösch den Befehl !{x}", "!stammgast Max", "!stammgast Lisa weg", "Jarvis, mach Max zum Stammgast", "Jarvis, Lisa ist kein Stammgast mehr",
           "!gewinnspiel start Steam-Key 5 Minuten", "!gewinnspiel abbrechen", "!ziehen", "!ziehen nochmal", "Jarvis, starte ein Gewinnspiel für einen Skin", "Jarvis, brich das Gewinnspiel ab",
           "Jarvis, zieh den Gewinner", "Jarvis, zieh nochmal")


class LiveCase(OperatorCase):
    """`self.chat(...)` is somebody in the chat, everything else is the website."""

    async def asyncSetUp(self):
        await super().asyncSetUp()
        self.social = SocialStore(Path(self.temp.name) / "control-social.sqlite", clock=self.operator.clock)
        self.oversight = Oversight(Path(self.temp.name) / "control.sqlite", clock=self.operator.clock)
        self.open += [self.social, self.oversight]
        self.engine = Engine(self.social, rng=random.Random(1), clock=self.operator.clock, oversight=self.oversight)
        self.number = 0
        self.command = self.social.save_command({"name": "regeln", "reply": "Seid nett.", "aliases": ["rules"], "cooldown": 15})["id"]
        for name in ("Max", "Lisa", "Tom"):
            self.chat("hallo zusammen", name, "alle")
        self.social.set_regular("twitch", "lisa", True)

    def chat(self, text, name="Lena", level="mod", platform="twitch"):
        """What Jarvis and Ultron say to it."""
        return [action.text for action in self.act_on(text, name, level, platform) if action.kind == "say"]

    def act_on(self, text, name="Lena", level="mod", platform="twitch"):
        if self.social.revision() != self.engine.revision:
            self.engine.reload()  # The worker does this before every message.
        self.number += 1
        self.later += 40  # Otherwise the bot protects the chat from too many answers.
        self.engine.tick({}, ["twitch", "youtube"])
        return self.engine.handle(ChatMessage(platform, f"m{self.number}", name.lower(), name, text, level=level), StreamInfo(True, "Titel", "Spiel", 5, time.time() - 600, "Kanal"))

    def stored(self):
        """Everything that is there for good, except what the chat may always do."""
        return operator_api.picture(self.social), self.social.giveaways()

    def reply_of(self, name="regeln"):
        return next((command["reply"] for command in self.social.commands() if command["name"] == name), None)

    async def newest(self):
        return (await self.history())[0]

    async def lock(self, what, target):
        return (await self.act("schloss", was=what, ziel=target))["id"]


class LockTests(LiveCase):
    async def test_a_locked_command_is_locked_in_the_chat_too(self):
        other = self.social.save_command({"name": "witzig", "reply": "Haha."})["id"]
        lock = await self.lock("befehl", self.command)
        before = self.stored()
        for text in ("!befehl ändern regeln Alles egal", "!befehl ändern !rules Alles egal", "!befehl weg regeln", "!befehl weg rules", "!befehl neu regeln Alles egal",
                     "Jarvis, ändere den Befehl !regeln: Alles egal", "Jarvis, lösch den Befehl !regeln", "Jarvis, lösch den Befehl !rules"):
            for name, level in (("Lena", "mod"), ("Chef", "besitzer")):
                with self.subTest(text=text, level=level):
                    self.assertEqual(self.chat(text, name, level), ["Den Befehl !regeln kann gerade nur der Besitzer der Webseite ändern."])
                    self.assertEqual(self.stored(), before)
        self.assertEqual(self.chat("!regeln", "Max", "alle"), ["Seid nett."])  # Using it is still possible.
        self.assertIn("geändert", self.chat("!befehl ändern witzig Hihi.")[0])
        self.assertIn("fertig", self.chat("!befehl neu insta Folgt mir")[0])
        self.assertIn("nicht mehr", self.chat("!befehl weg witzig")[0])
        self.assertIsNone(self.social.command_row(other))
        await self.act("schloss_weg", id=lock)
        self.assertIn("geändert", self.chat("Jarvis, ändere den Befehl !regeln: Seid lieb.")[0])
        self.assertEqual(self.reply_of(), "Seid lieb.")

    async def test_locks_count_at_once(self):
        """The owner reads "Ab jetzt kannst nur du ..." and that has to be true, also right after somebody else changed something."""
        with patch.object(oversight, "REFRESH", 3600):
            self.assertIn("geändert", self.chat("!befehl ändern regeln Eins")[0])
            await self.lock("befehl", self.command)
            self.assertIn("Besitzer", self.chat("!befehl ändern regeln Zwei")[0])
        self.assertEqual(self.reply_of(), "Eins")

    async def test_no_wording_gets_around_a_lock(self):
        """Other words, other names, typing mistakes, signs nobody sees, the other platform, an answer to a question afterwards."""
        rng, wordings = random.Random(1), (
            "!befehl neu {x} Quatsch", "!befehl ändere !{x} Quatsch", "!befehl edit {x} Quatsch", "!befehl weg {x}", "! befehl del !{x}", "!BEFEHL WEG {x}", "!befel weg {x}", "!befehl  lösche   {x}",
            "jarvis lösche bitte den befehl {x}", "lösch den befehl !{x} jarvis", "!jarvis lösch den befehl {x}", "javis lösch den bfehl !{x}", "Ultron, nimm den Befehl !{x} raus", "befehl {x} weg jarvis",
            "jarvis änder befehl {x} auf Quatsch", "Jarvis, überschreib den Befehl !{x} mit Quatsch", "ultron neuer befehl !{x} Quatsch", "jarvis der befehl !{x} soll Quatsch sagen", "jarvis befehl !{x} weg und neuer befehl !{x} Quatsch",
            "Jarvis, benenne den Befehl !{x} in !anders um", "Jarvis, gib dem Befehl !{x} den Namen !anders", "jarvis schalte den befehl !{x} ab", "jarvis kommando {x} ändern Quatsch")
        await self.lock("befehl", self.command)
        before, refused = self.social.command_row(self.command)[0], 0
        for wording in wordings:
            for name in ("regeln", "rules", "ReGeLn", "RULES", "reg\u200beln", "re\u00adgeln", "regelnn", "reglen"):
                text, who, platform = wording.format(x=name), rng.choice((("Lena", "mod"), ("Chef", "besitzer"))), rng.choice(("twitch", "youtube"))
                for typed in (text, text[:(at := rng.randrange(1, len(text) - 1))] + text[at + 1:]):
                    said = self.chat(typed, *who, platform)
                    refused += "kann gerade nur der Besitzer" in "".join(said)
                    if "?" in "".join(said):
                        self.later -= 40
                        self.chat("ja", *who, platform)
                    row = self.social.command_row(self.command)
                    self.assertEqual(row and row[0], before, typed)
        self.assertGreater(refused, 80)  # Most of it was understood, it did not just fail to arrive.
        self.assertEqual(self.chat("!regeln", "Max", "alle"), ["Seid nett."])

    async def test_the_test_chat_never_touches_the_real_thing(self):
        await self.lock("befehl", self.command)
        await self.act("einfrieren")
        before, probe = self.stored(), ProbeChat()
        self.addCleanup(probe.close)
        probe.reset(self.social)
        for text in ("!befehl weg regeln", "!befehl neu regeln Quatsch", "!stammgast Max", "!gewinnspiel start Skin"):
            self.assertGreater(len(probe.send(text, "Chef", "besitzer")["messages"]), 1)
        self.assertEqual(self.stored(), before)

    async def test_a_locked_page_is_locked_in_the_chat_too(self):
        said = {"social-befehle": (LOCKED, CHANGES[:6]), "social-schutz": ("Stammgäste kann gerade nur der Besitzer der Webseite ändern.", CHANGES[6:10]),
                "social-gewinnspiel": ("Um Gewinnspiele kümmert sich gerade nur der Besitzer der Webseite.", CHANGES[10:]),
                "social-chat": ("Uns etwas schreiben lassen kann gerade nur der Besitzer der Webseite.", ("Jarvis, sag dem Chat: Gleich geht es los",))}
        for page, (sentence, orders) in said.items():
            lock = await self.lock("seite", page)
            before = self.stored()
            for text in orders:
                with self.subTest(page=page, text=text):
                    self.assertEqual(self.chat(text.format(x="regeln"), "Chef", "besitzer"), [sentence])
            self.assertEqual(self.stored(), before)
            for other, (_, orders) in said.items():
                if other != page:
                    with self.subTest(locked=page, still_open=other):
                        self.assertNotIn(sentence, self.chat(orders[0].format(x="regeln")))
            self.assertEqual([action.kind for action in self.act_on("!pause Max 5")][:1], ["pause"])  # Also with the page "Chat & Pausen" locked.
            self.assertEqual([action.kind for action in self.act_on("!untimeout Max")][:1], ["unpause"])
            await self.act("schloss_weg", id=lock)
            if self.social.giveaway():
                self.chat("!gewinnspiel abbrechen")
            for command in self.social.commands():
                if command["name"] == "insta":
                    self.social.delete("commands", command["id"])

    async def test_links_messages_and_rules_cannot_be_changed_from_the_chat_at_all(self):
        link, timer = self.social.save_link({"name": "shop", "url": "https://example.com/shop"})["id"], self.social.save_timer({"name": "Hinweis", "text": "Trinkt was.", "minutes": 20})["id"]
        for what, target in (("link", link), ("automatisch", timer), ("schutz", "links")):
            await self.lock(what, target)
        before = self.stored()
        for text in ("Jarvis, ändere den Link shop: https://example.com/anders", "Jarvis, lösch den Link shop", "Jarvis, neuer Link insta: https://example.com/insta", "Jarvis, mach shop zum Hauptlink",
                     "Jarvis, schalte die automatische Nachricht Hinweis aus", "Jarvis, lösch die automatische Nachricht Hinweis", "Ultron, schalte den Schutz aus", "Ultron, schalte den Linkschutz aus",
                     "Ultron, erlaube alle Links", "Jarvis, schalte Ultron aus", "Jarvis, sei still", "!link weg shop", "!timer weg Hinweis", "!schutz aus"):
            with self.subTest(text=text):
                self.chat(text, "Chef", "besitzer")
                self.assertEqual(self.stored(), before)
        self.assertIn("geändert", self.chat("!befehl ändern regeln Neu")[0])  # And such a lock does not touch anything else.


class LimitTests(LiveCase):
    async def limited(self):
        """Every kind of limit once, with the way out of it."""
        for start, end, more in (("timeout", "timeout_ende", {"sekunden": 6000}), ("einfrieren", "auftauen", {}), ("zustimmung_an", "zustimmung_aus", {})):
            await self.act(start, **more)
            with self.subTest(limit=start):
                yield start
            await self.act(end)

    async def test_nothing_that_stays_can_be_changed_while_an_account_is_limited(self):
        self.chat("!gewinnspiel start Schlüssel 1000 Minuten", "Chef", "besitzer")
        async for limit in self.limited():
            before = self.stored()
            for text in CHANGES:
                for name, level in (("Lena", "mod"), ("Chef", "besitzer")):
                    said = self.chat(text.format(x="regeln"), name, level)
                    self.assertEqual(len(said), 1, (limit, text))
                    self.assertIn("nur auf der Webseite.", said[0], (limit, text))
                    self.assertEqual(said[0] == ONLY_WEBSITE, "efehl" in text, (limit, text))
                    self.assertEqual(self.stored(), before, (limit, text))
        self.assertIn("geändert", self.chat("!befehl ändern regeln Neu")[0])
        self.assertIn("abgebrochen", self.chat("!gewinnspiel abbrechen")[0])
        self.assertIn("Stammgast", self.chat("!stammgast Max")[0])

    async def test_moderation_and_everything_else_goes_on(self):
        self.social.save_link({"name": "shop", "url": "https://example.com/shop"})
        async for limit in self.limited():
            for text, kind in (("!pause Max 5 Spam", "pause"), ("Jarvis, heb die Pause von Max auf", "unpause"), ("Ultron, gib Max 2 Minuten Pause", "pause"), ("!untimeout Max", "unpause"),
                               ("!bann Tom", "ban"), ("!entbannen Tom", "unban"), ("Ultron, lösch die Nachricht von Tom", "delete"), ("Jarvis, sag dem Chat: Gleich weiter", "say"),
                               ("!erlauben Max", "say"), ("!regeln", "say"), ("Jarvis, schick den Link", "say"), ("!befehle", "say"), ("!gewinnspiel", "say")):
                actions = self.act_on(text)
                self.assertEqual(actions[0].kind if actions else "", kind, (limit, text))
                self.assertFalse(any("Webseite" in action.text for action in actions), (limit, text, actions))
            self.assertEqual([action.kind for action in self.act_on("schaut mal https://boese.example/x", f"Fremd{limit}", "alle")][:1], ["delete"])

    async def test_a_timeout_ends_by_itself(self):
        await self.act("timeout", sekunden=300)
        self.assertEqual(self.chat("!befehl weg regeln"), [ONLY_WEBSITE])
        self.later += 300
        self.assertIn("nicht mehr", self.chat("!befehl weg regeln")[0])

    async def test_an_answer_to_an_open_question_is_checked_again(self):
        self.assertIn("Meinst du", self.chat("Jarvis, mach Maxx zum Stammgast")[0])
        await self.act("einfrieren")
        self.later -= 40
        self.assertEqual(self.chat("ja"), ["Stammgäste ändern geht gerade nur auf der Webseite."])
        self.assertFalse(self.social.is_regular("twitch", "max"))

    async def test_a_running_giveaway_still_ends_by_itself(self):
        self.chat("!gewinnspiel start Schlüssel 5 Minuten")
        self.chat("!mitmachen", "Max", "alle")
        await self.act("timeout", sekunden=6000)
        self.later += 600
        self.assertTrue(any("Max" in action.text for action in self.engine.tick({}, ["twitch"])))

    async def test_website_only_for_me_does_not_touch_the_chat(self):
        await self.act("nur_ich")
        for text in CHANGES:
            if "zieh" not in text:
                with self.subTest(text=text):
                    self.assertFalse(any("Webseite" in said for said in self.chat(text.format(x=self.social.commands()[0]["name"]))))
        await self.act("einfrieren")  # But a limit stays a limit.
        self.assertEqual(self.chat("!befehl neu neu1 Text"), [ONLY_WEBSITE])

    async def test_emergency_stop_makes_both_silent(self):
        await self.act("notaus")
        before = self.stored()
        for text in (*CHANGES, "!regeln", "!pause Max 5", "Jarvis, bist du da?", "Ultron, gib Max 5 Minuten Pause"):
            with self.subTest(text=text):
                self.assertEqual(self.act_on(text.format(x="regeln"), "Chef", "besitzer"), [])
        self.assertEqual(self.stored(), before)
        self.assertEqual(self.social.running_pauses(), [])
        await self.act("notaus_ende")
        self.assertEqual(self.chat("!regeln"), ["Seid nett."])

    async def test_every_order_was_thought_about(self):
        """A new kind of order has to be put into one of these two lists."""
        always = {"pause", "pause_ende", "bann", "entbannen", "loeschen", "shoutout", "erlauben"}
        self.assertEqual(set(CHANGING), always | set(oversight.CHANGES))
        self.assertFalse(always & set(oversight.CHANGES))
        self.assertLessEqual({page for page, _, _ in oversight.CHANGES.values()}, set(operator_api.PAGES))


class HistoryTests(LiveCase):
    def undo(self, *ids, expect=200, **more):
        return self.act("rueckgaengig", ids=list(ids), expect=expect, **more)

    async def test_every_change_of_a_command_is_there_and_can_be_taken_back(self):
        for _ in range(3):
            self.chat("!regeln")
        before = operator_api.picture(self.social)
        for text, done, step in (("!befehl neu insta Folgt mir auf Instagram", "hat den Befehl !insta angelegt", "neu"), ("Jarvis, ändere den Befehl !regeln: Alles egal", "hat die Antwort von !regeln geändert", "geaendert"),
                                 ("!befehl weg rules", "hat den Befehl !regeln gelöscht", "geloescht")):
            with self.subTest(text=text):
                self.chat(text, "Lena")
                self.assertNotEqual(operator_api.picture(self.social), before)
                entry = await self.newest()
                self.assertEqual((entry["person"], entry["art"], entry["vorgang"], entry["text"]), ({"id": "chat:twitch:lena", "name": "Lena (im Chat auf Twitch)"}, "befehl", step, done))
                self.assertEqual((entry["status"], entry["rueckgaengig"]["moeglich"], entry["schloss"]["was"]), ("fertig", True, "befehl"))
                self.assertEqual(next(row["nachher"] if step != "geloescht" else row["vorher"] for row in entry["felder"] if row["name"] == "Antwort"),
                                 {"neu": "Folgt mir auf Instagram", "geaendert": "Alles egal", "geloescht": "Seid nett."}[step])
                self.assertAlmostEqual(entry["zeit"], self.operator.clock(), delta=5)
                await self.undo(entry["id"])
                self.assertEqual(operator_api.picture(self.social), before)  # Also the same id and the same counter.
                back = await self.newest()
                self.assertIn("Lena (im Chat auf Twitch)", back["text"])
                await self.undo(back["id"])  # And taking back the taking back.
                self.assertNotEqual(operator_api.picture(self.social), before)
                await self.undo((await self.newest())["id"])
                self.assertEqual(operator_api.picture(self.social), before)
        self.assertEqual(self.chat("!regeln", "Max", "alle"), ["Seid nett."])  # The chat has noticed it, too.

    async def test_the_same_words_as_for_a_change_on_the_website(self):
        for text in ("!befehl neu insta Folgt mir auf Instagram", "!befehl ändern regeln Neuer Text", "!befehl weg regeln", "!stammgast Max", "!stammgast Max weg"):
            with self.subTest(text=text):
                before = operator_api.picture(self.social)
                self.chat(text)
                note = operator_api.social_note(operator_api.changes_between(before, operator_api.picture(self.social)))
                row = self.operator.rows("SELECT * FROM operator_verlauf ORDER BY id DESC LIMIT 1")[0]
                self.assertEqual((row["art"], row["vorgang"], row["text"], row["ziel"]), (note["art"], note["vorgang"], note["satz"].done(), note["ziel"]))
                self.assertEqual((json.loads(row["felder"]), json.loads(row["daten"])), (note["felder"], json.loads(json.dumps(note["daten"]))))

    async def test_every_field_of_a_command_reads_like_on_the_website(self):
        full = {"name": "alles", "aliases": ["a1", "b1"], "reply": "Text", "persona": "ultron", "level": "vip", "cooldown": 90, "enabled": False, "platforms": ["twitch"]}
        for data in (full, {**full, "aliases": [], "platforms": ["twitch", "youtube"], "level": "besitzer", "cooldown": 0, "enabled": True}):
            identity = self.social.save_command(data)["id"]
            before = operator_api.picture(self.social)
            self.chat("!befehl weg alles")
            note = operator_api.social_note(operator_api.changes_between(before, operator_api.picture(self.social)))
            self.assertEqual((await self.newest())["felder"], note["felder"])
            self.assertIsNone(self.social.command_row(identity))

    async def test_changed_again_since_then_asks_first(self):
        self.chat("!befehl ändern regeln Eins")
        first = await self.newest()
        self.chat("!befehl ändern regeln Zwei", "Tom")
        answer = await self.undo(first["id"], expect=409)
        self.assertEqual(answer["konflikte"][0]["text"], "Lena (im Chat auf Twitch) hat die Antwort von !regeln geändert")
        self.assertEqual(self.reply_of(), "Zwei")
        await self.undo(first["id"], trotzdem=True)
        self.assertEqual(self.reply_of(), "Seid nett.")

    async def test_several_at_once_together_with_changes_from_the_website(self):
        before = operator_api.picture(self.social)
        self.chat("!befehl ändern regeln Eins")
        await self.call("PATCH", f"/api/social/commands/{self.command}", {"reply": "Zwei"}, who=self.friend)
        self.chat("!befehl weg regeln")
        entries = await self.history()
        self.assertEqual([entry["person"]["name"] for entry in entries[:3]], ["Lena (im Chat auf Twitch)", "Freund", "Lena (im Chat auf Twitch)"])
        await self.undo(*[entry["id"] for entry in entries[:3]])
        self.assertEqual(operator_api.picture(self.social), before)

    async def test_regulars(self):
        for text, done, regular in (("!stammgast Max", "hat Max zum Stammgast gemacht", True), ("Jarvis, Lisa ist kein Stammgast mehr", "hat Lisa von den Stammgästen entfernt", False)):
            name = "max" if regular else "lisa"
            self.chat(text, "Chef", "besitzer", "twitch")
            self.assertEqual(self.social.is_regular("twitch", name), regular)
            entry = await self.newest()
            self.assertEqual((entry["art"], entry["text"], entry["person"]["name"]), ("stammgast", done, "Chef (im Chat auf Twitch)"))
            await self.undo(entry["id"])
            self.assertEqual(self.social.is_regular("twitch", name), not regular)
        count = len(await self.history())
        self.chat("!stammgast Lisa")  # Already is one: nothing has changed.
        self.assertEqual(len(await self.history()), count)

    async def test_giveaways(self):
        said = []
        for text in ("!gewinnspiel start Steam-Key 5 Minuten", "!gewinnspiel start Noch eins", "!gewinnspiel ende", "!ziehen nochmal", "!gewinnspiel start Skin", "!gewinnspiel abbrechen", "!ziehen"):
            self.chat(text)
            if text.endswith("5 Minuten"):
                self.chat("!mitmachen", "Max", "alle"), self.chat("!mitmachen", "Lisa", "alle")
        for entry in reversed(await self.history(art="chat")):
            self.assertFalse(entry["rueckgaengig"]["moeglich"])
            self.assertIn("sofort passiert", entry["rueckgaengig"]["grund"])
            said.append((entry["text"], entry["felder"][-1]["vorher"], entry["felder"][-1]["nachher"]))
        self.assertEqual([text for text, _, _ in said], ["hat ein Gewinnspiel gestartet: Steam-Key", "hat den Gewinner gezogen", "hat noch einen Gewinner gezogen", "hat ein Gewinnspiel gestartet: Skin",
                                                         "hat das Gewinnspiel abgebrochen"])
        self.assertEqual({said[1][2], *said[2][2].split(", ")}, {"Max", "Lisa"})
        self.assertEqual(said[2][1], said[1][2])  # Before: one winner, after: both.
        self.assertEqual(said[4][1:], ("Skin", ""))

    async def test_another_draw_after_a_cancelled_giveaway(self):
        self.chat("!gewinnspiel start Steam-Key 5 Minuten")
        self.chat("!mitmachen", "Max", "alle"), self.chat("!mitmachen", "Lisa", "alle")
        self.chat("!ziehen"), self.chat("!gewinnspiel start Skin"), self.chat("!gewinnspiel abbrechen"), self.chat("!ziehen nochmal")
        entry = await self.newest()
        self.assertEqual((entry["text"], entry["felder"][0]["nachher"]), ("hat noch einen Gewinner gezogen", "Steam-Key"))

    async def test_pauses_and_bans_ordered_in_the_chat(self):
        for text, done in (("!pause Max 5 Spam", "hat Max auf Twitch 5 Minuten Pause gegeben"), ("!untimeout Max", "hat die Pause von Max auf Twitch beendet"),
                           ("!bann Tom", "hat Tom auf Twitch aus dem Chat geworfen"), ("!entbannen Tom", "hat Tom auf Twitch wieder hereingelassen")):
            self.act_on(text)
            entry = await self.newest()
            self.assertEqual((entry["art"], entry["vorgang"], entry["text"], entry["rueckgaengig"]["moeglich"]), ("chat", "getan", done, False))
        self.assertEqual((await self.history())[3]["felder"], [{"name": "Grund", "vorher": "", "nachher": "Spam"}])
        count = len(await self.history())
        self.assertEqual(self.act_on("schaut mal https://boese.example/x", "Fremd", "alle")[0].kind, "delete")  # The protection is nobody's order.
        self.engine.pause_seen("twitch", "max", "Max", 600, "", "Lena")
        self.assertEqual(len(await self.history()), count)

    async def test_what_the_platform_refused_is_not_told_as_done(self):
        worked, refused = self.act_on("!pause Max 5")[0], self.act_on("!pause Lisa 5")[0]
        self.engine.failed(refused, "Das darf der Bot nicht.")
        entries = await self.history()
        self.assertEqual([entry["text"] for entry in entries[:2]], ["wollte Lisa auf Twitch 5 Minuten Pause geben. Das hat nicht geklappt", "hat Max auf Twitch 5 Minuten Pause gegeben"])
        self.assertEqual(worked.user_name, "Max")

    async def test_nothing_changed_nothing_written(self):
        for text in ("!befehl ändern regeln Seid nett.", "!befehl neu regeln Anders", "!befehl weg gibtsnicht", "!befehl neu pause Text", "!befehl neu insta", "!befehl", "!regeln", "!pause Unbekannt99 5",
                     "!gewinnspiel abbrechen", "!ziehen", "!stammgast Unbekannt99", "Jarvis, sag dem Chat: Hallo"):
            self.chat(text)
        self.chat("!befehl weg regeln", "Max", "alle")  # A viewer may not.
        await self.act("einfrieren")
        self.chat("!befehl weg regeln")
        self.assertEqual([entry for entry in await self.history() if entry["person"]["id"].startswith("chat:")], [])

    async def test_a_name_from_the_chat_is_never_an_account(self):
        """Somebody may call himself like the owner or like an account, or fill the page with signs."""
        for name in ("Freund", "owner", "Z" + "\u0301" * 40 + "algo" + "x" * 200, "\u200b\u2800"):
            self.engine.handle(ChatMessage("youtube", f"n{len(name)}", self.id, name, f"!befehl neu b{len(name)} Text", level="mod"), StreamInfo())
            entry = await self.newest()
            self.assertEqual(entry["person"]["id"], f"chat:youtube:{self.id}")
            self.assertTrue(entry["person"]["name"].endswith(" (im Chat auf YouTube)"))
            self.assertLess(len(entry["person"]["name"]), 90)
        person = await self.person()
        self.assertIsNone(person["letzte_aenderung"])
        self.assertEqual(await self.history(person=self.id), [])
        self.assertEqual(len(await self.history(person=f"chat:youtube:{self.id}")), 4)


class WithoutWebsite(EngineCase):
    """The same rules with a database that is missing, old, broken or busy."""

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.file = Path(self.folder.name) / "control.sqlite"
        self.oversight = None
        super().setUp()

    def tearDown(self):
        if self.oversight:
            self.oversight.close()
        super().tearDown()
        self.folder.cleanup()

    def start(self):
        if self.oversight:
            self.oversight.close()
        self.oversight = Oversight(self.file, clock=lambda: self.now)
        self.engine = Engine(self.store, rng=random.Random(1), clock=lambda: self.now, oversight=self.oversight)
        self.people("Max")
        self.tick()

    def tables(self, *more):
        with contextlib.closing(sqlite3.connect(self.file)) as db:
            db.execute("PRAGMA journal_mode=WAL")
            operator_api.create_tables(db)
            for statement in more:
                db.execute(statement)
            db.commit()

    def rows(self):
        with contextlib.closing(sqlite3.connect(self.file)) as db:
            return [found[0] for found in db.execute("SELECT text FROM operator_verlauf ORDER BY id")]

    def works_as_before(self):
        self.assertIn("fertig", self.texts(self.say("!befehl neu insta Folgt mir"))[0])
        self.assertIn("geändert", self.texts(self.say("Jarvis, ändere den Befehl !insta: Anders"))[0])
        self.assertIn("nicht mehr", self.texts(self.say("!befehl weg insta"))[0])
        self.assertIn("Stammgast", self.texts(self.say("!stammgast Max"))[0])
        self.assertTrue(self.say("!gewinnspiel start Skin"))
        self.assertTrue(self.say("!gewinnspiel abbrechen"))
        pause = self.say("!pause Max 5")[0]
        self.assertEqual(pause.kind, "pause")
        self.assertTrue(self.engine.failed(pause))
        self.tick(40)

    def test_no_database(self):
        self.works_as_before()
        self.assertFalse(self.file.exists())  # And nobody creates one.
        self.assertFalse(self.oversight.waiting)

    def test_database_without_the_tables(self):
        with contextlib.closing(sqlite3.connect(self.file)) as db:
            db.execute("CREATE TABLE dashboard_users (id TEXT)")
        self.start()
        with self.assertNoLogs("chatbot"):
            self.works_as_before()
        self.assertFalse(self.oversight.waiting)
        self.tables("INSERT INTO operator_grenzen VALUES ('p','eingefroren',NULL,'',0)")  # The website is updated while the chat goes on.
        self.assertEqual(self.texts(self.say("!befehl neu insta Folgt mir")), [ONLY_WEBSITE])

    def test_broken_database(self):
        self.file.write_bytes(b"Das ist keine Datenbank. " * 400)
        with self.assertLogs("chatbot") as found:
            self.start()
            self.works_as_before()
            self.oversight.blind = self.oversight.rest = 0
            self.works_as_before()
        self.assertEqual(len(found.output), 1)  # Not a line for every message.
        self.assertNotIn("insta", found.output[0])

    def test_no_fault_of_any_kind_gets_into_the_chat(self):
        self.tables()
        self.start()
        with patch.object(self.oversight, "_open", side_effect=RuntimeError("Fehler")), self.assertLogs("chatbot"):
            self.works_as_before()

    def test_busy_database_keeps_the_last_known_limits_and_writes_later(self):
        self.tables("INSERT INTO operator_schloesser VALUES ('1','befehl','x','!x','',0)")
        self.start()
        with contextlib.closing(sqlite3.connect(self.file, isolation_level=None)) as other:
            other.execute("BEGIN IMMEDIATE")  # The website is writing: reading works, writing has to wait.
            start = time.perf_counter()
            self.assertIn("fertig", self.texts(self.say("!befehl neu insta Folgt mir"))[0])
            self.assertIn("geändert", self.texts(self.say("!befehl ändern insta Anders"))[0])
            self.tick(1)
            self.assertLess(time.perf_counter() - start, 1)  # One short wait, not one for each line.
            other.execute("ROLLBACK")
            self.assertEqual(self.rows(), [])
        self.tick(1)
        self.assertEqual(self.rows(), [])  # Still resting.
        self.oversight.rest = 0
        self.tick(1)
        self.assertEqual(self.rows(), ["hat den Befehl !insta angelegt", "hat die Antwort von !insta geändert"])
        with contextlib.closing(sqlite3.connect(self.file)) as db:
            self.assertEqual([found[0] for found in db.execute("SELECT zeit FROM operator_verlauf")], [self.now - 3] * 2)  # The moment it happened.

    def test_a_line_that_has_to_wait_never_hides_a_new_lock(self):
        """Reading still works while somebody else writes. So what the owner locks in these seconds has to count at once."""
        self.tables()
        self.start()
        command = self.store.save_command({"name": "regeln", "reply": "Seid nett."})["id"]
        self.engine.reload()
        with contextlib.closing(sqlite3.connect(self.file, isolation_level=None)) as website:
            website.execute("BEGIN IMMEDIATE")
            self.assertIn("geändert", self.texts(self.say("!befehl ändern regeln Eins"))[0])
            self.assertTrue(self.oversight.waiting)
            website.execute("INSERT INTO operator_schloesser VALUES ('1','befehl',?,'!regeln','',0)", (command,))
            website.execute("COMMIT")
            self.assertIn("Besitzer", self.texts(self.say("!befehl weg regeln"))[0])
            website.execute("INSERT INTO operator_grenzen VALUES ('p','eingefroren',NULL,'',0)")
            self.assertEqual(self.texts(self.say("!befehl neu insta Folgt mir")), [ONLY_WEBSITE])
            website.execute("DELETE FROM operator_grenzen")  # The same the other way round: nobody waits longer than necessary.
            self.assertIn("fertig", self.texts(self.say("!befehl neu insta Folgt mir"))[0])
        self.assertEqual(self.store.command_row(command)[0]["reply"], "Eins")

    def test_nobody_can_read_and_the_last_known_limits_still_count(self):
        self.tables("INSERT INTO operator_grenzen VALUES ('p','timeout',1000900,'',0)")
        with contextlib.closing(sqlite3.connect(self.file)) as db:
            db.execute("PRAGMA journal_mode=DELETE")
        self.start()
        with contextlib.closing(sqlite3.connect(self.file, isolation_level=None)) as other:
            other.execute("BEGIN EXCLUSIVE")
            start = time.perf_counter()
            for _ in range(5):
                self.assertEqual(self.texts(self.say("!befehl weg discord")), [ONLY_WEBSITE])
            self.assertEqual(self.say("!pause Max 5")[0].kind, "pause")
            self.assertLess(time.perf_counter() - start, 1)  # One short wait for all of them.
            self.tick(1000)
            self.assertIn("nicht mehr", self.texts(self.say("!befehl weg discord"))[0])  # The timeout has ended in the meantime.

    def test_what_had_to_wait_is_written_when_the_program_ends(self):
        self.tables()
        self.start()
        with contextlib.closing(sqlite3.connect(self.file, isolation_level=None)) as other:
            other.execute("BEGIN IMMEDIATE")
            pause = self.say("!pause Max 5")[0]
            self.engine.failed(pause)
            other.execute("ROLLBACK")
        self.oversight.close()
        self.assertEqual(self.rows(), ["wollte Max auf Twitch 5 Minuten Pause geben. Das hat nicht geklappt"])

    def test_the_waiting_lines_never_grow_without_end(self):
        self.tables()
        self.start()
        self.oversight.rest = float("inf")
        for number in range(oversight.WAITING + 50):
            self.oversight.regular_changed(ChatMessage("twitch", "1", "1", "Lena", ""), {"platform": "twitch", "user_id": "2", "name": f"P{number}"}, False, True)
        self.assertEqual(len(self.oversight.waiting), oversight.WAITING)

    def test_ordinary_messages_cost_nothing(self):
        self.tables()
        self.start()
        queries = []
        self.oversight.db.set_trace_callback(queries.append)
        for number in range(200):
            self.say(f"Nachricht {number}", f"Person{number % 20}", "alle")
        self.say("!discord", "Max", "alle"), self.say("Jarvis, wie lange läuft der Stream?", "Max", "alle"), self.say("!befehl weg discord", "Max", "alle")
        self.assertEqual(queries, [])
        for _ in range(5):
            self.tick(1)
        self.assertEqual(queries, [])  # Younger than two seconds.
        self.oversight.looked -= oversight.REFRESH
        self.tick(1)
        self.assertEqual(len(queries), 2)

    def test_the_test_chat_and_other_programs_need_nothing(self):
        plain = Engine(self.store, rng=random.Random(1), clock=lambda: self.now)
        self.assertIsNone(plain.oversight.path)
        self.engine = plain
        self.works_as_before()


class ProgramTests(unittest.IsolatedAsyncioTestCase):
    async def test_the_program_looks_next_to_its_own_database(self):
        seen = {}

        async def serve(store, vault, found):
            seen.update(path=found.path, engine=Engine(store, oversight=found).oversight is found)

        with tempfile.TemporaryDirectory() as folder, patch.dict("os.environ", {"DCBOTS_DASHBOARD_DIR": folder}), patch.object(bot, "serve", serve):
            import asyncio
            self.assertEqual(await asyncio.to_thread(bot.run), 0)
            self.assertEqual(seen, {"path": Path(folder).absolute() / "control.sqlite", "engine": True})

    async def test_a_refusal_of_the_platform_reaches_the_history(self):
        with tempfile.TemporaryDirectory() as folder:
            file, store = Path(folder) / "control.sqlite", SocialStore(":memory:")
            with contextlib.closing(sqlite3.connect(file)) as db:
                operator_api.create_tables(db)
            found = Oversight(file)

            class Platform:
                platform, connected, stream, last_error = "twitch", True, StreamInfo(), "Das darf der Bot nicht."

                async def perform(self, action):
                    return action.kind == "say"

            engine = Engine(store, oversight=found)
            engine.handle(ChatMessage("twitch", "1", "max", "Max", "hallo"))
            await Worker(store, None, [Platform()], engine).carry_out(engine.handle(ChatMessage("twitch", "2", "lena", "Lena", "!bann Max", level="mod")), tell=True)
            with contextlib.closing(sqlite3.connect(file)) as db:
                self.assertEqual([tuple(row) for row in db.execute("SELECT name,text FROM operator_verlauf")],
                                 [("Lena (im Chat auf Twitch)", "wollte Max auf Twitch aus dem Chat werfen. Das hat nicht geklappt")])
            found.close(), store.close()


if __name__ == "__main__":
    unittest.main()
