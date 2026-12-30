"""The rules with an in-memory database, a clock of our own and no network."""
import random
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from social import schema
from social.core import ChatMessage, StreamInfo
from social.engine import Engine, match_name, shorten
from social.store import SocialStore


class EngineCase(unittest.TestCase):
    path = ":memory:"

    def setUp(self):
        self.now, self.number = 1_000_000.0, 0
        self.store = SocialStore(self.path, clock=lambda: self.now)
        self.store.save_link({"name": "discord", "url": "https://discord.gg/abc", "words": ["dc"], "main": True})
        self.store.save_link({"name": "insta", "url": "https://instagram.com/beispiel", "words": ["instagram"]})
        self.live = {"twitch": StreamInfo(True, "Titel", "Spiel", 12, self.now - 3600, "Kanal"), "youtube": StreamInfo(True, "Titel", "Spiel", 5, self.now - 3600, "Kanal")}
        self.connected = ["twitch"]
        self.start()

    def tearDown(self):
        self.store.close()

    def start(self):
        self.engine = Engine(self.store, rng=random.Random(1), clock=lambda: self.now)
        self.tick()

    def settings(self, **patch):
        self.store.change_settings(patch)
        self.engine.reload()

    def say(self, text, name="Chef", level="besitzer", platform="twitch", **values):
        self.number += 1
        message = ChatMessage(platform, values.pop("message_id", f"m{self.number}"), values.pop("user_id", name.lower()), name, text, level=level, created=self.now, **values)
        return self.engine.handle(message, self.live[platform])

    def tick(self, seconds=0):
        self.now += seconds
        return self.engine.tick(self.live, self.connected)

    def texts(self, actions):
        return [a.text for a in actions if a.kind == "say"]

    def kinds(self, actions):
        return [a.kind for a in actions]

    def people(self, *names, platform="twitch", level="alle"):
        for name in names:
            self.say("hallo zusammen", name, level, platform)


class NameTests(unittest.TestCase):
    def test_exact_or_one_very_close_name(self):
        names = ["MaxMustermann", "Lisa", "Lukas_99", "max_01", "max_02"]
        self.assertEqual(match_name("@lisa", names), ("Lisa", []))
        self.assertEqual(match_name("maxmusterman", names)[0], "MaxMustermann")
        for typed in ("lukas99", "max_03", "max", "mustermann", "lisa1"):
            with self.subTest(typed=typed):
                name, near = match_name(typed, names)
                self.assertIsNone(name)
                self.assertTrue(near)
        self.assertEqual(match_name("kevin", names), (None, []))

    def test_two_similar_names_are_never_decided(self):
        self.assertIsNone(match_name("maxmustermannn", ["maxmustermannx", "maxmustermanny"])[0])

    def test_a_different_number_is_a_different_person(self):
        self.assertIsNone(match_name("supergamer2021", ["supergamer2022"])[0])

    def test_shorten(self):
        self.assertEqual(shorten("eins zwei drei", 10), "eins zwei…")
        self.assertEqual(shorten("x" * 30, 10), "x" * 9 + "…")
        self.assertEqual(shorten("Schau https://example.com/sehr/lang", 20), "Schau…")


class PauseTests(EngineCase):
    def test_pause_is_carried_out_and_told(self):
        self.people("Max")
        pause, told = self.say("Ultron gib @max 5 minuten pause wegen spam")
        self.assertEqual((pause.kind, pause.user_id, pause.user_name, pause.seconds, pause.reason, pause.actor), ("pause", "max", "Max", 300, "Spam", "Chef"))
        self.assertEqual((told.persona, told.text, told.needs_success), ("ultron", "@Max hat jetzt 5 Minuten Pause. Grund: Spam", True))
        self.assertEqual(self.store.running_pauses()[0]["id"], pause.pause_id)

    def test_without_a_reason_the_sentence_stays_whole(self):
        self.people("Max")
        self.assertEqual(self.texts(self.say("ultron gib max pause")), ["@Max hat jetzt 5 Minuten Pause."])

    def test_jarvis_tells_the_end_once(self):
        self.people("Max")
        self.say("ultron max 1 minute pause")
        self.assertEqual(self.tick(59), [])
        end = self.tick(1)
        self.assertEqual([(a.persona, a.text) for a in end], [("jarvis", "@Max, deine Pause ist vorbei. Schön, dass du wieder da bist!")])
        self.assertEqual(self.tick(1), [])

    def test_typing_mistake_in_a_name_only_asks(self):
        self.people("Lukas_99")
        asked = self.say("ultron bann lukas99")
        self.assertEqual(self.kinds(asked), ["say"])
        self.assertIn("Meinst du @Lukas_99?", asked[0].text)
        self.assertEqual(self.store.running_pauses(), [])
        self.assertEqual(self.kinds(self.say("ja genau")), ["ban", "say"])

    def test_answer_with_the_right_name(self):
        self.people("max_01", "max_02")
        self.assertIn("@max_01 oder @max_02", self.texts(self.say("ultron gib max 10 min pause"))[0])
        pause = self.say("@max_02")[0]
        self.assertEqual((pause.user_name, pause.seconds), ("max_02", 600))

    def test_yes_counts_only_from_the_same_person_and_at_once(self):
        self.people("Lukas_99")
        self.say("ultron bann lukas99")
        self.assertEqual(self.say("ja", "Mod", "mod"), [])
        self.say("was ist los")
        self.assertEqual(self.say("ja"), [])
        self.say("ultron bann lukas99")
        self.now += 60
        self.assertEqual(self.say("ja"), [])
        self.say("ultron bann lukas99")
        self.assertEqual(self.texts(self.say("nein")), ["Gut, dann mache ich nichts."])
        self.assertEqual(self.say("ja"), [])

    def test_unknown_or_missing_name(self):
        self.assertIn("niemanden", self.texts(self.say("ultron gib @fremder 5 min pause"))[0])
        self.assertIn("Wen meinst du", self.texts(self.say("ultron gib 5 min pause"))[0])
        self.assertIn("nur eine Person", self.texts(self.say("ultron gib @a und @b pause"))[0])

    def test_two_people_with_the_same_name_on_youtube(self):
        self.say("hallo", "Max", "alle", "youtube", user_id="UC1")
        self.say("hallo", "Max", "alle", "youtube", user_id="UC2")
        self.assertIn("mehrere Leute", self.texts(self.say("ultron gib max pause", platform="youtube"))[0])
        self.now += 13 * 3600
        self.say("hallo", "Max", "alle", "youtube", user_id="UC2")
        self.assertEqual(self.say("ultron gib max pause", platform="youtube")[0].user_id, "UC2")

    def test_team_bots_and_protected_names_are_safe(self):
        self.say("hallo", "Moni", "mod")
        self.say("Hallo Chat", "JarvisKonto", "alle", own_bot=True)
        self.people("Lisa")
        self.settings(nie_bestrafen=["lisa"])
        self.store.set_connection("twitch:jarvis", "verbunden", account_id="77", account_name="Lisabot")
        self.people("Lisabot")
        self.engine.reload()
        for name in ("Moni", "Lisa", "Lisabot", "Chef"):
            for order in (f"ultron bann @{name}", f"!pause {name} 5", f"ultron lösch die nachricht von @{name}"):
                with self.subTest(order=order):
                    self.assertEqual(self.kinds(self.say(order)), ["say"])
        self.start()  # also after a restart
        self.assertEqual(self.kinds(self.say("ultron bann @moni")), ["say"])

    def test_only_the_team_gives_orders(self):
        self.people("Max")
        refused = self.say("ultron bann max", "Kai", "vip")
        self.assertEqual((self.kinds(refused), refused[0].persona), (["say"], "ultron"))
        self.assertIn("nur Moderatoren", refused[0].text)
        self.assertEqual(self.say("ultron bann max", "Kai", "vip"), [])
        self.assertEqual(self.say("!bann max", "Kai", "vip"), [])
        self.settings(zuruf_stufe="besitzer")
        self.assertNotIn("ban", self.kinds(self.say("ultron bann max", "Moni", "mod")))
        self.settings(zuruf_stufe="mod", zuruf_aktiv=False)
        self.assertEqual(self.say("ultron bann max"), [])

    def test_a_twitch_moderator_has_no_say_on_youtube(self):
        self.connected = ["twitch", "youtube"]
        self.tick()
        self.people("Yve", platform="youtube")
        self.assertEqual(self.kinds(self.say("ultron gib yve pause", "Moni", "mod")), ["say"])
        self.assertEqual({a.platform for a in self.say("ultron gib yve pause")}, {"youtube"})

    def test_questions_and_refusals_do_nothing(self):
        self.people("Max")
        for text in ("ultron gib max keine pause", "ultron warum hat max pause", "ultron wenn max spamt bann ihn", "ultron soll ich max bannen"):
            self.assertNotIn("pause", self.kinds(self.say(text)))
            self.assertEqual(self.store.running_pauses(), [])
            self.now += 10

    def test_lifting_a_pause(self):
        self.people("Max", "Lisa")
        self.say("ultron gib max 10 min pause")
        unpause, told = self.say("jarvis heb die pause auf")
        self.assertEqual((unpause.kind, unpause.user_id, told.persona), ("unpause", "max", "jarvis"))
        self.assertIn("aufgehoben", told.text)
        self.assertEqual(self.engine.unpause_seen("twitch", "max", "Max"), [])
        self.assertEqual(self.tick(700), [])
        self.assertIn("niemand", self.texts(self.say("jarvis heb die pause auf"))[0])

    def test_human_moderators(self):
        self.people("Max")
        seen = self.engine.pause_seen("twitch", "max", "Max", 600, "Spam", "Moni")
        self.assertEqual(self.texts(seen), ["@Max hat jetzt 10 Minuten Pause. Grund: Spam"])
        self.assertEqual(self.engine.pause_seen("twitch", "max", "Max", 600, "Spam", "Moni"), [])  # delivered twice
        self.assertEqual(len(self.texts(self.tick(600))), 1)
        self.assertEqual(self.tick(5), [])
        self.engine.pause_seen("twitch", "max", "Max", 600, "", "Moni")
        self.assertEqual(self.texts(self.engine.unpause_seen("twitch", "max", "Max")), ["@Max, deine Pause wurde aufgehoben. Weiter geht's!"])
        self.assertEqual(self.tick(900), [])

    def test_the_platform_repeats_our_own_pause(self):
        self.people("Max")
        self.say("ultron gib max 5 min pause")
        self.now += 2
        self.assertEqual(self.engine.pause_seen("twitch", "max", "Max", 300, "", "JarvisKonto"), [])
        self.assertEqual(len(self.store.pauses()), 1)
        self.assertEqual(len(self.texts(self.tick(300))), 1)

    def test_very_short_pauses_are_quiet(self):
        self.people("Max")
        self.assertEqual(self.kinds(self.say("ultron gib max 5 sekunden pause")), ["pause"])
        self.assertEqual(self.tick(6), [])
        self.assertEqual(self.engine.pause_seen("twitch", "max", "Max", 1), [])
        self.assertEqual(self.tick(6), [])

    def test_a_refused_pause_has_no_end(self):
        self.people("Max")
        pause = self.say("ultron gib max 5 min pause")[0]
        self.assertIn("nicht geklappt", self.texts(self.engine.failed(pause, "Dafür fehlt ein Recht."))[0])
        self.assertEqual(self.tick(400), [])
        self.say("ultron gib max 5 min pause")
        lift = self.say("jarvis heb die pause von max auf")[0]
        self.engine.failed(lift)
        self.assertEqual(len(self.texts(self.tick(301))), 1)

    def test_a_ban_ends_the_pause_silently(self):
        self.people("Max")
        self.say("ultron gib max 5 min pause")
        self.assertEqual(self.kinds(self.say("ultron ban @max für immer wegen hass")), ["ban", "say"])
        self.assertEqual(self.tick(400), [])
        self.say("ultron gib max 5 min pause")
        self.engine.pause_seen("twitch", "max", "Max", 0, "", "Moni")
        self.assertEqual(self.tick(400), [])

    def test_longest_pause(self):
        self.people("Max")
        self.people("Max", platform="youtube")
        self.assertEqual(self.say("ultron gib max 9 wochen pause")[0].seconds, schema.MAX_TIMEOUT)
        self.assertEqual(self.say("ultron gib max 3 tage pause", platform="youtube")[0].seconds, 86400)

    def test_removing_the_last_message(self):
        self.say("etwas", "Max", "alle", message_id="weg-damit")
        self.assertEqual([(a.kind, a.message_id) for a in self.say("ultron lösch die letzte nachricht von max")][0], ("delete", "weg-damit"))


class RestartTests(EngineCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.path = Path(self.folder.name) / "social.sqlite"
        super().setUp()

    def tearDown(self):
        super().tearDown()
        self.folder.cleanup()

    def restart(self, seconds):
        self.store.close()
        self.now += seconds
        self.store = SocialStore(self.path, clock=lambda: self.now)
        self.engine = Engine(self.store, rng=random.Random(1), clock=lambda: self.now)
        return self.tick()

    def test_pause_that_just_ended_is_told_an_old_one_is_not(self):
        self.people("Max")
        self.say("ultron gib max 5 min pause")
        self.assertEqual(len(self.texts(self.restart(400))), 1)
        self.assertEqual(self.restart(1), [])
        self.say("ultron gib max 5 min pause")
        self.assertEqual(self.restart(300 + 601), [])
        self.assertEqual(self.store.running_pauses(), [])

    def test_a_running_pause_continues(self):
        self.people("Max")
        self.say("ultron gib max 5 min pause")
        self.assertEqual(self.restart(100), [])
        self.assertEqual(self.engine.pause_seen("twitch", "max", "Max", 200, "", "Bot"), [])
        self.assertEqual(len(self.texts(self.tick(200))), 1)

    def test_the_end_waits_for_the_connection(self):
        self.people("Max")
        self.say("ultron gib max 5 min pause")
        self.connected = []
        self.assertEqual(self.tick(310), [])
        self.connected = ["twitch"]
        self.assertEqual(len(self.texts(self.tick(60))), 1)

    def test_a_giveaway_is_drawn_after_a_restart(self):
        self.say("jarvis starte ein gewinnspiel für einen key 5 min")
        self.say("!mitmachen", "Lisa", "alle")
        self.assertIn("@Lisa", self.texts(self.restart(400))[0])

    def test_timer_rhythm_survives(self):
        self.store.save_timer({"name": "T", "text": "Folgt uns!", "minutes": 10, "min_messages": 2})
        self.engine.reload()
        self.people("Max", "Lisa")
        self.assertEqual(self.texts(self.tick(600)), ["Folgt uns!"])
        self.now += 1
        self.people("Max", "Lisa")
        self.assertEqual(self.restart(30), [])
        self.assertEqual(self.texts(self.tick(600)), ["Folgt uns!"])


class ProtectionTests(EngineCase):
    def test_three_steps(self):
        steps = [self.say(f"schau evil{i}.com", "Max", "alle") for i in range(4)]
        self.assertEqual([self.kinds(s) for s in steps], [["delete", "say"], ["delete", "pause", "say"], ["delete", "pause", "say"], ["delete", "pause", "say"]])
        self.assertEqual([a.seconds for s in steps for a in s if a.kind == "pause"], [60, 600, 600])
        self.assertEqual(steps[0][1].text, "@Max, diese Nachricht habe ich entfernt: fremder Link")
        self.assertEqual(steps[0][1].persona, "ultron")
        self.assertIn("entfernt", self.store.chat()[0]["note"])

    def test_strikes_are_forgotten(self):
        self.say("evil.com", "Max", "alle")
        self.now += 7 * 3600
        self.assertEqual(self.kinds(self.say("evil.com", "Max", "alle")), ["delete", "say"])

    def test_one_message_one_punishment_and_no_answer(self):
        self.settings(schutz={"woerter": {"liste": ["arsch"], "stufen": [60, 60, 60]}})
        actions = self.say("jarvis du arsch evil.com schick link", "Max", "alle")
        self.assertEqual(self.kinds(actions), ["delete", "pause", "say"])
        self.assertEqual(self.kinds(self.say("!discord arsch", "Lisa", "alle", message_id="")), ["pause", "say"])

    def test_permit_for_one_link(self):
        self.people("Max")
        self.assertIn("60 Sekunden", self.texts(self.say("jarvis erlaub max einen link"))[0])
        self.assertEqual(self.say("ohne link", "Max", "alle"), [])
        self.assertEqual(self.say("evil.com", "Max", "alle"), [])
        self.assertEqual(self.kinds(self.say("evil.com", "Max", "alle")), ["delete", "say"])
        self.say("!erlauben max")
        self.now += 61
        self.assertIn("delete", self.kinds(self.say("evil.com", "Max", "alle")))

    def test_permit_for_somebody_who_never_wrote(self):
        self.say("!permit @Neuling")
        self.assertEqual(self.say("evil.com", "neuling", "alle"), [])

    def test_repeats_but_not_for_the_giveaway(self):
        self.say("jarvis starte ein gewinnspiel für einen key 5 min mit !win")
        for _ in range(4):
            self.assertEqual(self.say("!win", "Max", "alle"), [])
        self.assertEqual([self.kinds(self.say("kauft das", "Max", "alle")) for _ in range(3)], [[], [], ["delete", "say"]])

    def test_own_link_list_is_free(self):
        self.assertEqual(self.say("https://instagram.com/beispiel", "Max", "alle"), [])

    def test_regulars_count_as_level(self):
        self.settings(schutz={"links": {"frei_ab": "stamm"}})
        self.people("Max")
        self.assertIn("Stammgast", self.texts(self.say("jarvis mach max zum stammgast"))[0])
        self.assertEqual(self.say("evil.com", "Max", "alle"), [])
        self.say("!stammgast weg max")
        self.assertIn("delete", self.kinds(self.say("evil.com", "Max", "alle")))

    def test_regulars_by_number_of_messages(self):
        self.people("Alt", "Alt", "Alt", "Neu")
        self.settings(stammgast_ab_nachrichten=2)
        self.assertEqual([r["name"] for r in self.store.regulars()], ["Alt"])
        self.people("Neu")
        self.assertEqual([r["name"] for r in self.store.regulars()], ["Alt", "Neu"])
        self.say("!stammgast weg alt")
        self.people("Alt")
        self.assertEqual([r["name"] for r in self.store.regulars()], ["Neu"])


class LoopTests(EngineCase):
    def test_own_messages_are_only_noted(self):
        self.assertEqual(self.say("jarvis schick link", "JarvisKonto", "mod", own_bot=True), [])
        self.assertEqual(self.store.chat()[-1]["note"], "bot")
        self.assertEqual(self.store.recent_viewers("twitch"), [])

    def test_echo_through_the_streamers_account(self):
        sent = self.texts(self.say("jarvis sag dem chat: jarvis schick link"))[0]
        self.assertEqual(self.say(f"Jarvis: {sent}"), [])
        self.assertTrue(self.say(sent))  # typed by the streamer afterwards

    def test_other_bots_and_double_delivery(self):
        self.assertEqual(self.say("!discord", "Nightbot", "mod"), [])
        self.assertTrue(self.say("!discord", message_id="doppelt"))
        self.assertEqual(self.say("!discord", message_id="doppelt"), [])

    def test_self_limit(self):
        self.people("Max")
        answers = [self.say("!discord") for _ in range(20)]
        self.assertEqual(sum(bool(a) for a in answers), 15)
        self.assertEqual(self.kinds(self.say("ultron gib max 1 minute pause")), ["pause"])
        self.assertEqual(self.kinds(self.say("jarvis sag dem chat hallo")), ["say"])
        self.now += 30
        self.assertEqual(self.kinds(self.say("!discord")), ["say"])

    def test_important_announcements_wait(self):
        self.say("jarvis starte ein gewinnspiel für einen key 1 min")
        self.say("!mitmachen", "Lisa", "alle")
        self.now += 60
        for _ in range(15):
            self.say("!discord")
        self.assertEqual(self.texts(self.tick()), [])
        self.assertIn("@Lisa", self.texts(self.tick(30))[0])

    def test_a_flood_of_spam_is_not_welcomed_back(self):
        """Forty spammers with a pause at the same time: a few announcements, no queue for the next minutes. Pauses by a person are always told."""
        for number in range(40):
            self.store.add_pause("twitch", str(number), f"Spam{number}", 60, "Fremder Link", "Automatik")
        self.store.add_pause("twitch", "lisa", "Lisa", 60, "", "Moni")
        told = self.texts(self.tick(61))
        for _ in range(4):
            told += self.texts(self.tick(31))
        self.assertLess(len(told), 17)
        self.assertEqual(sum("@Lisa" in text for text in told), 1)
        self.assertEqual(self.store.running_pauses(), [])

    def test_switched_off(self):
        self.settings(aktiv=False)
        self.assertEqual(self.say("!discord") + self.say("evil.com", "Max", "alle") + self.say("ultron hallo"), [])
        self.assertEqual(len(self.store.chat()), 3)

    def test_only_while_live(self):
        self.settings(nur_wenn_live=True)
        self.live["twitch"] = StreamInfo()
        self.assertEqual(self.say("!discord", "Max", "alle") + self.say("jarvis hallo", "Max", "alle"), [])
        self.assertTrue(self.say("!discord", "Moni", "mod"))
        self.assertIn("delete", self.kinds(self.say("evil.com", "Max", "alle")))


class CommandTests(EngineCase):
    def command(self, reply, **values):
        self.store.save_command({"name": "test", "reply": reply, "cooldown": 0, **values})
        self.engine.reload()

    def test_starter_commands_aliases_and_typing_mistakes(self):
        for text in ("!discord", "!dc", "!DISCORD", "! discord", "!diskord", "!discrod"):
            self.assertEqual(self.texts(self.say(text)), ["Hier geht's zu unserem Discord: https://discord.gg/abc"], text)
        self.assertEqual(self.say("!irgendwas") + self.say("!!!") + self.say("! 5"), [])

    def test_cooldown_and_level(self):
        self.assertTrue(self.say("!discord", "Max", "alle"))
        self.assertEqual(self.say("!discord", "Lisa", "alle"), [])
        self.assertTrue(self.say("!discord", "Moni", "mod"))
        self.now += 15
        self.assertTrue(self.say("!dc", "Lisa", "alle"))
        self.assertEqual(self.say("!so max", "Lisa", "alle"), [])

    def test_variables(self):
        self.command("{user}|{ziel}|{text}|{kanal}|{titel}|{spiel}|{laufzeit}|{zuschauer}|{anzahl}|{zufall:3-3}|{link:insta}|{unbekannt}")
        self.assertEqual(self.texts(self.say("!test @Max wie gehts", "Lisa", "alle")), ["Lisa|Max|@Max wie gehts|Kanal|Titel|Spiel|1 Stunde|12|1|3|https://instagram.com/beispiel|{unbekannt}"])

    def test_viewers_cannot_smuggle_anything(self):
        self.command("{text}")
        for text, expected in (("/ban Lisa", "ban Lisa"), ("  ./timeout Lisa", "timeout Lisa"), ("!gewinnspiel ende", "gewinnspiel ende"), ("{link:discord} {user}", "{link:discord} {user}"),
                               ("{zufall:1-9}", "{zufall:1-9}"), ("\u200b/ban Lisa", "ban Lisa"), ("eins\r\n/ban Lisa", "eins /ban Lisa")):
            with self.subTest(text=text):
                self.assertEqual(self.texts(self.say("!test " + text, "Max", "abo")), [expected])
        self.command("{user} sagt {text}", name="zitat")
        self.assertEqual(self.texts(self.say("!zitat {user}", "{text}", "alle")), ["{text} sagt {user}"])
        self.assertEqual(self.texts(self.say("!so a/../b?x=1", "Moni", "mod")), ["Schaut mal bei a..bx1 vorbei: https://twitch.tv/a..bx1"])

    def test_answers_without_holes(self):
        self.command("Seit {laufzeit} live: {link:fehlt}")
        self.assertIn("„fehlt“", self.texts(self.say("!test"))[0])
        self.live["twitch"] = StreamInfo()
        self.assertEqual(self.texts(self.say("!laufzeit")), ["Der Stream ist gerade nicht live."])
        self.assertIn("Namen", self.texts(self.say("!so"))[0])

    def test_length_per_platform(self):
        self.command("wort " * 80)
        self.assertLessEqual(len(self.texts(self.say("!test"))[0]), 492)
        text = self.texts(self.say("!test", platform="youtube"))[0]
        self.assertLessEqual(len("Jarvis: " + text), 200)
        self.assertTrue(text.endswith("wort…"))

    def test_platforms_and_other_sign(self):
        self.command("nur youtube", platforms=["youtube"])
        self.assertEqual(self.say("!test"), [])
        self.assertTrue(self.say("!test", platform="youtube"))
        self.settings(befehlszeichen="?")
        self.assertEqual(self.say("!discord"), [])
        self.assertTrue(self.say("?discord"))

    def test_commands_from_the_chat(self):
        self.assertIn("fertig", self.texts(self.say("jarvis neuer befehl !regeln: Seid nett zueinander"))[0])
        self.assertEqual(self.texts(self.say("!regeln", "Max", "alle")), ["Seid nett zueinander"])
        self.assertIn("gibt es schon", self.texts(self.say("!befehl neu regeln anders"))[0])
        self.assertIn("geändert", self.texts(self.say("!befehl ändern regeln Seid lieb"))[0])
        self.assertEqual(self.texts(self.say("!regeln")), ["Seid lieb"])
        self.assertIn("nicht mehr", self.texts(self.say("jarvis lösch den befehl regeln"))[0])
        self.assertEqual(self.say("!regeln"), [])
        self.assertIn("braucht der Bot selbst", self.texts(self.say("!befehl neu pause haha"))[0])
        self.assertIn("So geht es", self.texts(self.say("!befehl"))[0])

    def test_built_in_moderation(self):
        self.people("Max", "Max Mustermann", "Lisa")
        pause = self.say("!pause max 10 zu viel spam", "Moni", "mod")[0]
        self.assertEqual((pause.user_name, pause.seconds, pause.reason), ("Max", 600, "Zu viel spam"))
        self.assertEqual(self.say("!timeout @Lisa 600")[0].seconds, 600)
        self.assertEqual(self.say("!pause max mustermann 1 stunde")[0].user_name, "Max Mustermann")
        self.assertEqual(self.kinds(self.say("!untimeout lisa")), ["unpause", "say"])
        self.assertEqual(self.kinds(self.say("!bann lisa hass")), ["ban", "say"])
        self.assertEqual(self.kinds(self.say("!unban lisa")), ["unban", "say"])

    def test_list_of_commands_by_level(self):
        self.assertNotIn("!so", self.texts(self.say("!befehle", "Max", "alle"))[0])
        self.assertIn("!so", self.texts(self.say("jarvis welche befehle gibt es"))[0])


class TalkTests(EngineCase):
    def test_links_by_name_or_the_main_one(self):
        for text, url in (("jarvis schik ma bite kurz mein linkk rein", "https://discord.gg/abc"), ("jarvis schick insta", "https://instagram.com/beispiel"), ("dc link bitte jarvis", "https://discord.gg/abc")):
            self.assertIn(url, self.texts(self.say(text))[0])
        self.assertEqual(len(self.texts(self.say("jarvis schick discord und insta"))), 2)

    def test_all_links_with_their_addresses(self):
        self.assertEqual(self.texts(self.say("jarvis schick mal alle meine links")), ["Discord: https://discord.gg/abc · Insta: https://instagram.com/beispiel"])
        self.assertEqual(self.texts(self.say("jarvis welche links gibt es")), ["Diese Links kenne ich: discord, insta."])
        self.store.save_link({"name": "shop", "url": "https://beispiel.de/" + "x" * 180})
        self.engine.reload()
        self.assertEqual(self.texts(self.say("jarvis schick alle links", platform="youtube")), ["Diese Links kenne ich: discord, insta, shop."])  # does not fit

    def test_running_time_everybody_can_read(self):
        for minutes, text in ((137, "2 Stunden und 17 Minuten"), (120, "2 Stunden"), (61, "1 Stunde und 1 Minute"), (59, "59 Minuten"), (0, "30 Sekunden")):
            self.live["twitch"].started = self.now - minutes * 60 - 30
            self.assertEqual(self.texts(self.say("jarvis wie lange läuft der stream")), [f"Der Stream läuft seit {text}."])

    def test_unknown_link_asks_and_waits_for_the_answer(self):
        self.assertIn("discord, insta", self.texts(self.say("jarvis schick den twitter link"))[0])
        self.assertIn("instagram.com", self.texts(self.say("insta"))[0])

    def test_no_links_yet(self):
        for link in self.store.links():
            self.store.delete("links", link["id"])
        self.engine.reload()
        self.assertIn("noch keine Links", self.texts(self.say("jarvis schick link"))[0])

    def test_everybody_may_chat_with_a_break(self):
        self.assertTrue(self.say("hallo jarvis", "Max", "alle"))
        self.assertEqual(self.say("hallo jarvis", "Lisa", "alle"), [])
        self.assertTrue(self.say("jarvis wie lange läuft der stream", "Lisa", "alle"))
        self.assertEqual(self.say("ich finde jarvis lustig", "Kai", "alle") + self.say("jarvis blabla fuselwusel", "Kai", "alle"), [])
        self.settings(plaudern_aktiv=False)
        self.now += 60
        self.assertEqual(self.say("hallo jarvis", "Max", "alle") + self.say("jarvis witz"), [])
        self.assertTrue(self.say("jarvis schick link"))

    def test_the_two_characters(self):
        self.assertEqual({a.persona for a in self.say("hallo ultron")}, {"ultron"})
        self.assertNotEqual(self.texts(self.say("wer bist du ultron")), self.texts(self.say("wer bist du jarvis")))
        for text in ("jarvis hilfe", "ultron hilfe", "jarvis witz", "jarvis titel", "jarvis was spielt er", "jarvis wie viele zuschauer", "danke jarvis", "jarvis du bist cool", "gute nacht jarvis", "jarvis wie gehts",
                     "jarvis welche links gibt es"):
            answer = self.say(text, platform="youtube")
            self.assertEqual(self.kinds(answer), ["say"], text)
            self.assertLessEqual(len(answer[0].text), 192)

    def test_is_anybody_there(self):
        self.assertIn("Ja", self.texts(self.say("jarvis bist du da?"))[0])
        self.assertEqual(self.texts(self.say("ciao jarvis")), ["Bis bald, Chef!"])
        self.assertIn("Webseite", self.texts(self.say("jarvis sei leise"))[0])
        self.assertEqual(self.say("jarvis sei leise", "Lisa", "alle"), [])

    def test_short_answers_to_a_question(self):
        self.people("Tom")
        for answer, worked in (("jo eh", True), ("na klar", True), ("passt", True), ("\U0001f44d", True), ("na", False), ("nope", False), ("egal", False)):
            with self.subTest(answer=answer):
                self.assertIn("Meinst du @Tom?", self.texts(self.say("ultron gib tomm 5 min pause"))[0])
                self.assertEqual("pause" in self.kinds(self.say(answer)), worked)
                self.now += 60

    def test_not_understood_only_for_the_team(self):
        self.assertIn("nicht verstanden", self.texts(self.say("jarvis blabla fuselwusel"))[0])

    def test_repeat_and_shoutout(self):
        self.assertEqual(self.texts(self.say("ultron sag dem chat: /ban Max {link:discord}")), ["Ban Max {link:discord}".replace("Ban", "ban")])
        told, action = self.say("jarvis shoutout an @CoolerTyp")
        self.assertEqual((told.text, action.kind, action.user_name), ("Schaut mal bei CoolerTyp vorbei: https://twitch.tv/coolertyp", "shoutout", "CoolerTyp"))


class GiveawayTests(EngineCase):
    def setUp(self):
        super().setUp()
        self.connected = ["twitch", "youtube"]
        self.tick()

    def test_from_start_to_winner_on_both_platforms(self):
        start = self.say("javis starte ein gewinspiel für einen steam key 5 minuten mit !win")
        self.assertEqual([(a.platform, a.persona) for a in start], [("twitch", "jarvis"), ("youtube", "jarvis")])
        self.assertEqual(start[0].text, "Gewinnspiel! Es gibt: Steam key. Schreib !win in den Chat. Du hast 5 Minuten Zeit.")
        for name, text, platform in (("Lisa", "!win", "twitch"), ("Lisa", "!win", "twitch"), ("Peter", "win", "youtube"), ("Kai", "!wn", "twitch")):
            self.assertEqual(self.say(text, name, "alle", platform), [])
        self.assertEqual(sorted(e["name"] for e in self.store.entries(self.store.giveaway()["id"])), ["Kai", "Lisa", "Peter"])
        self.assertEqual(self.tick(299), [])
        ended = self.tick(1)
        winner = self.store.giveaways()[0]["winner_list"][0]
        for action in ended:
            self.assertIn("@" + winner["name"] if action.platform == winner["platform"] else f"{winner['name']} (", action.text)
        self.assertEqual({a.platform for a in ended}, {"twitch", "youtube"})
        self.assertEqual(self.tick(1), [])
        self.say("jarvis zieh nochmal")
        self.say("jarvis zieh nochmal")
        self.assertEqual({w["name"] for w in self.store.giveaways()[0]["winner_list"]}, {"Kai", "Lisa", "Peter"})
        self.assertIn("niemand mehr übrig", self.texts(self.say("jarvis zieh nochmal"))[0])

    def test_word_without_a_sign(self):
        self.say("jarvis starte ein gewinnspiel für eine tasse 5 min stichwort tasse")
        self.say("tasse", "Max", "alle")
        self.say("Tasse bitte", "Lisa", "alle")
        self.say("ich hätte so gern diese schöne tasse", "Kai", "alle")
        self.assertEqual(self.store.giveaway()["entries"], 2)

    def test_level_and_platform(self):
        self.engine.web_action("gewinnspiel_start", {"prize": "Key", "keyword": "!win", "minutes": 5, "winners": 1, "level": "abo", "platforms": ["twitch"]}, "Web")
        self.assertIn("Abonnenten", self.texts(self.say("!win", "Max", "alle"))[0])
        self.assertEqual(self.say("!win", "Max", "alle"), [])
        self.say("!win", "Lisa", "abo")
        self.say("!win", "Yve", "abo", "youtube")
        self.assertEqual(self.store.giveaway()["entries"], 1)
        self.assertEqual({a.platform for a in self.tick(300)}, {"twitch"})

    def test_nobody_took_part_and_cancel(self):
        self.say("!gewinnspiel Key 1 min")
        self.assertIn("niemand mitgemacht", self.texts(self.tick(60))[0])
        self.say("!gewinnspiel Key 1 min !los 3 gewinner")
        self.assertEqual((self.store.giveaway()["keyword"], self.store.giveaway()["winners"]), ("!los", 3))
        self.assertIn("abgebrochen", self.texts(self.say("!gewinnspiel abbruch"))[0])
        self.assertEqual(self.tick(100), [])

    def test_questions_around_it(self):
        self.assertIn("Was gibt es zu gewinnen", self.texts(self.say("jarvis starte ein gewinnspiel"))[0])
        self.assertIn("kein Gewinnspiel", self.texts(self.say("!ziehen"))[0])
        self.say("jarvis verlose einen key für 10 minuten")
        self.say("!mitmachen", "Max", "alle")
        self.assertIn("Eine Person macht mit", self.texts(self.say("!gewinnspiel", "Lisa", "alle"))[0])
        self.assertIn("läuft noch", self.texts(self.say("jarvis zieh nochmal"))[0])
        self.assertIn("@Max", self.texts(self.say("!ziehen"))[0])
        self.assertIn("Zuletzt gewonnen: Max", self.texts(self.say("jarvis wer hat gewonnen"))[0])

    def test_twenty_winners_fit_on_youtube(self):
        self.engine.web_action("gewinnspiel_start", {"prize": "Ein ziemlich langer Name für einen Preis", "keyword": "!win", "minutes": 1, "winners": 20, "level": "alle", "platforms": []}, "Web")
        names = [f"Teilnehmer_mit_Namen_{i}" for i in range(20)]
        for name in names:
            self.say("!win", name, "alle", "youtube")
        told = [a.text for a in self.tick(60) if a.platform == "youtube"]
        self.assertTrue(all(len(t) <= 192 for t in told))
        self.assertTrue(all(any("@" + n in t for t in told) for n in names))


class TimerTests(EngineCase):
    def timer(self, name, **values):
        self.store.save_timer({"name": name, "text": f"Hinweis {name}", "minutes": 10, "min_messages": 2, **values})
        self.engine.reload()

    def test_needs_time_and_messages(self):
        self.timer("A")
        self.people("Max")
        self.assertEqual(self.tick(600), [])
        self.people("Lisa")
        self.assertEqual(self.texts(self.tick(1)), ["Hinweis A"])
        self.people("Max", "Lisa", "Kai")
        self.assertEqual(self.tick(300), [])
        self.assertEqual(self.texts(self.tick(300)), ["Hinweis A"])

    def test_only_while_live(self):
        self.timer("A", min_messages=0)
        self.live["twitch"] = StreamInfo()
        self.assertEqual(self.tick(900), [])
        self.live["twitch"] = StreamInfo(True, started=self.now)
        self.assertEqual(self.tick(60), [])
        self.assertEqual(self.texts(self.tick(540)), ["Hinweis A"])

    def test_one_minute_between_two_timers(self):
        self.timer("A", min_messages=0)
        self.timer("B", min_messages=0)
        self.assertEqual(self.texts(self.tick(600)), ["Hinweis A"])
        self.assertEqual(self.tick(59), [])
        self.assertEqual(self.texts(self.tick(1)), ["Hinweis B"])

    def test_missing_link_stays_quiet(self):
        self.timer("A", min_messages=0, text="Hier: {link:fehlt}")
        self.assertEqual(self.tick(700), [])

    def test_stream_start_is_told_once(self):
        self.settings(ansagen={"live_start": "Wir sind live: {titel}"}, ansagen_aktiv={"live_start": True})
        self.live["twitch"] = StreamInfo()
        self.tick()
        self.live["twitch"] = StreamInfo(True, "Neuer Titel", started=self.now)
        self.assertEqual(self.texts(self.tick(5)), ["Wir sind live: Neuer Titel"])
        self.assertEqual(self.tick(5), [])
        self.start()
        self.assertEqual(self.texts(self.tick(5)), [])


class WebsiteTests(EngineCase):
    def test_say(self):
        action = self.engine.web_action("say", {"persona": "ultron", "text": "/me Hallo {link:discord}", "platforms": []}, "Web")[0]
        self.assertEqual((action.persona, action.text, action.actor), ("ultron", "me Hallo https://discord.gg/abc", "Web"))
        self.connected = []
        self.tick()
        with self.assertRaises(schema.InputError):
            self.engine.web_action("say", {"persona": "jarvis", "text": "Hallo", "platforms": []}, "Web")

    def test_moderation(self):
        self.people("Max")
        self.say("hallo", "Moni", "mod")
        pause = self.engine.web_action("pause", {"platform": "twitch", "name": "Max", "seconds": 60, "reason": "test"}, "Web")[0]
        self.assertEqual((pause.kind, pause.seconds, pause.actor), ("pause", 60, "Web"))
        self.assertEqual(self.engine.web_action("unpause", {"platform": "twitch", "name": "max"}, "Web")[0].kind, "unpause")
        self.assertEqual(self.engine.web_action("ban", {"platform": "twitch", "name": "Max", "reason": ""}, "Web")[0].kind, "ban")
        self.assertEqual(self.engine.web_action("unban", {"platform": "twitch", "name": "Max"}, "Web")[0].kind, "unban")
        for name, text in (("Moni", "Team"), ("Maxi", "Meinst du Max"), ("Unbekannter", "noch nichts geschrieben")):
            with self.assertRaisesRegex(schema.InputError, text):
                self.engine.web_action("ban", {"platform": "twitch", "name": name}, "Web")
        with self.assertRaises(schema.InputError):
            self.engine.web_action("kaputt", {}, "Web")

    def test_giveaway_buttons(self):
        self.engine.web_action("gewinnspiel_start", {"prize": "Key", "keyword": "!win", "minutes": 5}, "Web")
        identity = self.store.giveaway()["id"]
        self.people("Max")
        self.say("!win", "Max", "alle")
        self.assertIn("@Max", self.texts(self.engine.web_action("gewinnspiel_ende", {"id": identity}, "Web"))[0])
        for kind in ("gewinnspiel_ende", "gewinnspiel_neu", "gewinnspiel_abbruch"):
            with self.assertRaises(schema.InputError):
                self.engine.web_action(kind, {"id": identity}, "Web")


class HostileTests(EngineCase):
    """Things somebody tried in order to break the bots. Every one of them worked once."""

    def test_half_an_emoji_and_missing_fields(self):
        self.assertEqual(self.texts(self.say("jarvis sag dem chat: a\ud83db")), ["Ab"])
        self.assertTrue(self.say("jarvis hallo", "Ma\ud83dx", "alle", user_id="u1"))
        self.assertEqual(self.store.viewer("twitch", "Max")["user_id"], "u1")
        self.engine.handle(ChatMessage("twitch", "x1", None, None, None))
        self.engine.handle(ChatMessage("twitch", "x2", 5, None, "jarvis hallo", login=None))
        self.assertEqual(self.store.chat()[-1]["name"], "Unbekannt")
        self.assertIn("@Jemand", self.texts(self.engine.pause_seen("twitch", "zz", None, 60.5, None, None))[0])

    def test_wrong_types_from_the_website(self):
        self.people("Max")
        for kind, payload in (("say", None), ("say", {"text": "hi", "persona": []}), ("say", {"text": "hi", "platforms": 5}), ("say", {"text": "hi", "platforms": "twitch"}), ("say", {"text": None}),
                              ("pause", {}), ("pause", {"platform": [], "name": "Max"}), ("pause", {"platform": "twitch", "name": "Max", "seconds": "5"}), ("ban", {"platform": "twitch", "name": "@"}),
                              ("gewinnspiel_ende", {}), ("gewinnspiel_ende", {"id": {"a": 1}}), ("gewinnspiel_start", {"prize": "Key", "platforms": 5}), (None, {})):
            with self.subTest(kind=kind, payload=payload), self.assertRaises(schema.InputError):
                self.engine.web_action(kind, payload, "Web")

    def test_the_website_never_ends_a_giveaway_without_its_number(self):
        self.say("!gewinnspiel Key 5 min")
        with self.assertRaises(schema.InputError):
            self.engine.web_action("gewinnspiel_ende", {}, "Web")
        self.assertTrue(self.store.giveaway())

    def test_a_website_message_without_holes(self):
        with self.assertRaisesRegex(schema.InputError, "fehlt"):
            self.engine.web_action("say", {"text": "Hier: {link:fehlt}"}, "Web")

    def test_a_viewer_cannot_choose_our_words(self):
        self.assertNotIn("dummkopf", self.texts(self.say("jarvis schick den dummkopf link", "Max", "alle"))[0])
        self.assertIn("twitter", self.texts(self.say("jarvis schick den twitter link", "Moni", "mod"))[0])
        self.settings(schutz={"woerter": {"liste": ["dummkopf"]}})
        for name in ("evil.com", "Du Dummkopf"):
            self.now += 60
            self.assertRegex(self.texts(self.say("hallo jarvis", name, "alle"))[0], r"^(Hallo|Hi) du!")

    def test_viewers_cannot_silence_the_answers_for_the_team(self):
        self.store.save_command({"name": "test", "reply": "Antwort", "cooldown": 0})
        self.engine.reload()
        self.people("Max")
        self.assertEqual(sum(bool(self.say("!test", f"Zuschauer{i}", "alle")) for i in range(30)), 10)
        self.assertEqual(self.kinds(self.say("ultron gib max 5 minuten pause", "Moni", "mod")), ["pause", "say"])

    def test_a_question_nobody_saw_has_no_answer(self):
        self.people("Lukas_99", "Max")
        for _ in range(15):
            self.say("!discord")
        for order in ("ultron bann lukas99", "ultron gib @fremder pause", "jarvis mach lukas99 zum stammgast", "jarvis heb die pause auf"):
            self.assertEqual(self.say(order), [])  # was a TypeError
        self.say("ultron bann lukas99")
        self.now += 31
        self.assertEqual(self.say("ja"), [])

    def test_refusals_and_new_times(self):
        self.people("Max")
        self.assertEqual(self.kinds(self.say("ultron hör auf max zu bannen")), ["say"])
        self.say("ultron gib max 10 min pause")
        self.now += 60
        self.assertEqual(self.say("ultron verlänger die pause von max um 5 minuten")[0].seconds, 9 * 60 + 300)
        self.assertEqual(self.say("ultron setz die pause von max auf 2 minuten")[0].seconds, 120)

    def test_a_refused_change_keeps_the_old_pause(self):
        self.people("Max")
        self.say("ultron gib max 10 min pause")
        self.engine.failed(self.say("ultron gib max 5 min pause")[0])
        self.assertEqual([p["seconds"] for p in self.store.running_pauses()], [600])
        self.assertEqual(len(self.texts(self.tick(600))), 1)
        first, second = self.say("ultron gib max 10 min pause")[0], self.say("ultron gib max 5 min pause")[0]
        self.engine.failed(first)  # comes late: the second one is running
        self.assertEqual([p["id"] for p in self.store.running_pauses()], [second.pause_id])

    def test_nothing_is_said_while_switched_off(self):
        self.say("jarvis starte ein gewinnspiel für einen key 1 min")
        self.now += 60
        for _ in range(15):
            self.say("!discord")
        self.assertEqual(self.tick(), [])
        self.settings(aktiv=False)
        self.assertEqual(self.tick(31), [])


class GiveawayTextTests(EngineCase):
    PRIZE = ("Gutschein im Wert von zehn Euro und " * 5)[:149]

    def setUp(self):
        super().setUp()
        self.connected = ["twitch", "youtube"]
        self.tick()

    def begin(self, **values):
        return self.engine.web_action("gewinnspiel_start", {"prize": "Key", "keyword": "!win", "minutes": 1, **values}, "Web")

    def enter(self, amount):
        for i in range(amount):
            self.say("!win", f"Zuschauer{i}", "alle", "youtube")
        return [a.text for a in self.tick(60) if a.platform == "youtube"]

    def test_the_word_to_write_is_never_cut_off(self):
        for own in (None, "x" * 190 + " {preis} {stichwort}"):
            if own:
                self.settings(ansagen={"gewinnspiel_start": own})
            for action in self.begin(prize=self.PRIZE):
                self.assertIn("!win", action.text)
                self.assertLessEqual(len(action.text), self.engine._room_for_text(action.platform))
            self.assertIn("!win in den Chat", self.texts(self.say("!gewinnspiel", platform="youtube"))[0])
            self.say("!gewinnspiel abbruch")

    def test_every_winner_is_named_without_a_flood(self):
        self.settings(ansagen={"gewinnspiel_ende": "x" * 190 + " {gewinner}"})
        self.begin(winners=20, prize=self.PRIZE)
        told = self.enter(20)
        self.assertLess(len(told), 6)
        self.assertTrue(all(any(f"@Zuschauer{i}" in t for t in told) for i in range(20)))
        self.now += 60
        self.settings(ansagen={"gewinnspiel_ende": "Vorbei!"})
        self.begin(winners=20)
        self.assertEqual(self.enter(20), ["Vorbei!"])

    def test_unusual_words(self):
        for word, typed in (("!!!", "!!!"), ("?", "?"), ("\u2764\ufe0f", "\u2764"), ("\U0001f468\u200d\U0001f467", "\U0001f468\u200d\U0001f467"), ("u\u0308ber", "Über")):
            with self.subTest(word=ascii(word)):
                self.begin(keyword=word)
                self.say(typed, "Max", "alle")
                self.assertEqual(self.store.giveaway()["entries"], 1)
                self.say("!gewinnspiel abbruch")

    def test_the_draw_waits_for_its_chat(self):
        self.begin(platforms=["youtube"])
        self.say("!win", "Lisa", "alle", "youtube")
        self.connected = ["twitch"]
        self.assertEqual(self.tick(3600), [])
        self.assertTrue(self.store.giveaway())
        self.connected = ["twitch", "youtube"]
        self.assertIn("@Lisa", self.texts(self.tick(1))[0])
        self.begin()
        self.connected = []
        self.tick(86400 + 61)
        self.assertIsNone(self.store.giveaway())  # does not block the next one forever


if __name__ == "__main__":
    unittest.main()
