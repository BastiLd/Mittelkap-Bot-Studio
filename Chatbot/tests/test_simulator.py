import asyncio
import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from social import schema
from social.simulator import NO_UNPAUSE, ProbeChat
from social.store import SocialStore
from social.youtube import YouTubeConnector


class ProbeTests(unittest.TestCase):
    def setUp(self):
        self.real = SocialStore(":memory:")
        self.real.save_link({"name": "discord", "url": "https://discord.gg/abc", "main": True})
        self.real.save_link({"name": "insta", "url": "https://instagram.com/beispiel"})
        self.real.save_timer({"name": "Folgen", "text": "Folgt uns auf {link:insta}", "minutes": 10, "min_messages": 1})
        self.chat = ProbeChat(rng=random.Random(1))
        self.chat.reset(self.real)
        self.before = "\n".join(self.real.db.iterdump())

    def tearDown(self):
        self.assertEqual("\n".join(self.real.db.iterdump()), self.before, "the real database must stay as it is")
        self.chat.close()
        self.real.close()

    def lines(self, result):
        return [f"{m['from']}: {m['text']}" for m in result["messages"]]

    def test_link(self):
        self.assertEqual(self.lines(self.chat.send("jarvis schik ma bite kurz mein linkk rein", "Chef", "besitzer", "twitch")),
                         ["Chef: jarvis schik ma bite kurz mein linkk rein", "Jarvis: Hier ist der Link: https://discord.gg/abc"])

    def test_removed_message(self):
        result = self.chat.send("schaut evil.com", "Max", "alle", "twitch")
        self.assertEqual(self.lines(result)[1:], ["Automatik: Nachricht entfernt", "Ultron: @Max, diese Nachricht habe ich entfernt: fremder Link"])
        self.assertTrue(result["messages"][0]["removed"])

    def test_pause_from_start_to_end(self):
        result = self.chat.send("ultron gib max 5 minuten pause wegen spam", "Chef", "besitzer", "twitch")
        self.assertEqual(self.lines(result)[1:], ["Automatik: Max hat 5 Minuten Pause (Timeout)", "Ultron: @Max hat jetzt 5 Minuten Pause. Grund: Spam"])
        self.assertEqual(result["pauses"][0]["name"], "Max")
        self.assertIn("kann gerade nicht schreiben", self.lines(self.chat.send("hallo", "Max", "alle", "twitch"))[0])
        self.assertEqual(self.lines(self.chat.wait(300))[0], "Jarvis: @Max, deine Pause ist vorbei. Schön, dass du wieder da bist!")
        self.assertEqual(self.chat.send("hallo", "Max", "alle", "twitch")["messages"][0]["kind"], "chat")

    def test_a_pause_on_youtube_cannot_end_early(self):
        """YouTube itself refuses it, so the test chat does, too: same sentence, and the pause goes on."""
        self.assertEqual(asyncio.run(YouTubeConnector._unpause(None, None)), (False, NO_UNPAUSE))
        self.chat.send("ultron gib max 5 minuten pause", "Chef", "besitzer", "youtube")
        result = self.chat.send("jarvis heb die pause von max auf", "Chef", "besitzer", "youtube")
        self.assertEqual(self.lines(result)[1:], [f"Automatik: {NO_UNPAUSE}"])
        self.assertEqual([(p["name"], p["platform"]) for p in result["pauses"]], [("Max", "youtube")])
        self.assertIn("kann gerade nicht schreiben", self.lines(self.chat.send("hallo", "Max", "alle", "youtube"))[0])
        self.assertIn("Jarvis: @Max, deine Pause ist vorbei. Schön, dass du wieder da bist!", self.lines(self.chat.wait(300)))
        self.assertEqual(self.chat.send("hallo", "Max", "alle", "youtube")["messages"][0]["kind"], "chat")
        # Nothing to lift: the answer is the same, because YouTube never does it.
        self.assertEqual(self.lines(self.chat.send("jarvis heb die pause von lisa auf", "Chef", "besitzer", "youtube"))[1:], [f"Automatik: {NO_UNPAUSE}"])

    def test_a_pause_on_twitch_can_end_early(self):
        self.chat.send("ultron gib max 5 minuten pause", "Chef", "besitzer", "twitch")
        result = self.chat.send("jarvis heb die pause von max auf", "Chef", "besitzer", "twitch")
        self.assertEqual((self.lines(result)[1], result["pauses"]), ("Automatik: Pause von Max aufgehoben", []))
        self.assertEqual(self.chat.send("hallo", "Max", "alle", "twitch")["messages"][0]["kind"], "chat")

    def test_advertising_is_a_shoutout(self):
        self.assertEqual(self.lines(self.chat.send("jarvis mach mal werbung für lena", "Chef", "besitzer", "twitch"))[1:],
                         ["Jarvis: Schaut mal bei lena vorbei: https://twitch.tv/lena", "Automatik: Twitch zeigt einen Hinweis auf lena"])
        self.assertEqual(self.lines(self.chat.send("jarvis empfiehl max", "Chef", "besitzer", "youtube"))[1:], ["Jarvis: Schaut mal bei Max vorbei: https://www.youtube.com/@Max"])
        self.assertIn("Jarvis: Für wen?", self.lines(self.chat.send("jarvis mach mal werbung", "Chef", "besitzer", "twitch"))[1])
        self.assertFalse([line for line in self.lines(self.chat.send("jarvis mach werbung für lena", "Max", "alle", "twitch")) if "Schaut mal" in line])

    def test_ban_and_unban(self):
        self.chat.send("ultron bann lisa", "Chef", "besitzer", "twitch")
        self.assertIn("gebannt", self.lines(self.chat.send("hallo", "Lisa", "alle", "twitch"))[0])
        self.assertEqual(self.lines(self.chat.send("jarvis entbann lisa", "Chef", "besitzer", "twitch"))[1:], ["Automatik: Bann von Lisa aufgehoben", "Jarvis: Lisa darf wieder mitschreiben."])
        self.assertEqual(self.lines(self.chat.send("jarvis entbann lisa", "Chef", "besitzer", "twitch"))[1:2], ["Automatik: Lisa ist gar nicht gebannt"])

    def test_giveaway_on_both_platforms(self):
        self.chat.send("jarvis starte ein gewinnspiel für einen key 5 minuten mit !win", "Chef", "besitzer", "twitch")
        self.assertIn("Automatik: Lisa macht beim Gewinnspiel mit.", self.lines(self.chat.send("!win", "Lisa", "alle", "youtube")))
        self.assertEqual(self.chat.send("!win", "Lisa", "alle", "youtube")["giveaway"]["entries"], 1)
        self.assertTrue(any("@Lisa" in line for line in self.lines(self.chat.wait(300))))

    def test_timer_and_quiet_time(self):
        self.chat.send("hallo zusammen", "Max", "alle", "twitch")
        self.assertIn("Jarvis: Folgt uns auf https://instagram.com/beispiel", self.lines(self.chat.wait(600)))
        self.assertEqual(self.chat.wait(86400)["messages"][0]["kind"], "nothing")

    def test_somebody_nobody_reacts_to(self):
        self.assertEqual(self.chat.send("ich finde jarvis lustig", "Kai", "alle", "twitch")["messages"][-1]["kind"], "nothing")

    def test_works_while_switched_off_and_starts_again(self):
        self.real.change_settings({"aktiv": False, "nie_bestrafen": ["max"]})
        self.before = "\n".join(self.real.db.iterdump())
        self.chat.reset(self.real)
        self.assertIn("geschützt", self.lines(self.chat.send("ultron bann max", "Chef", "besitzer", "twitch"))[1])
        self.assertEqual(self.chat.reset(self.real)["messages"], [])

    def test_without_a_store(self):
        chat = ProbeChat()
        self.assertEqual(chat.send("jarvis witz")["messages"][1]["from"], "Jarvis")
        chat.close()

    def test_strange_input(self):
        shown = self.chat.send("hallo \ud83d", "Ma\ud83dx", "alle", "twitch")["messages"][0]
        self.assertEqual((shown["from"], shown["text"]), ("Max", "hallo"))
        self.assertEqual(self.chat.send("hallo", "  ", "alle", "youtube")["messages"][0]["from"], "Du")
        self.chat.wait(600)  # the automatic message
        self.assertIn("1 Tag später", self.lines(self.chat.wait(10 ** 9))[0])
        with self.assertRaises(schema.InputError):
            self.chat.send("hallo", "Max", "alle", "anderswo")


if __name__ == "__main__":
    unittest.main()
