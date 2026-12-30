"""Jarvis and Ultron switched off for one platform, tasks switched off for both, and everything that follows from it."""
from __future__ import annotations

import os
import random
import re
import sys
import unittest
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]

from social import schema  # noqa: E402
from social.core import StreamInfo  # noqa: E402
from social.simulator import ProbeChat  # noqa: E402
from social.store import SocialStore  # noqa: E402
from test_engine import EngineCase  # noqa: E402

BEIDE = ("twitch", "youtube")
HIER = "Das änderst du auf der Webseite."
DORT = "Das änderst du auf der Seite „Verbinden“."


class SettingsTests(unittest.TestCase):
    def test_everything_is_on_for_old_and_for_broken_data(self):
        full = {"twitch": {"jarvis": True, "ultron": True}, "youtube": {"jarvis": True, "ultron": True}}
        tasks = dict.fromkeys(("befehle", "links", "gewinnspiel", "automatisch", "schutz", "pausen", "bann"), True)
        for stored in (None, {}, {"kanalname": "Alt"}, {"bots": None, "aufgaben": None}, {"bots": [], "aufgaben": "aus"},
                       {"bots": {"twitch": None, "youtube": {"jarvis": "nein", "ultron": 0, "kai": False}, "tiktok": {"jarvis": False}}, "aufgaben": {"links": None, "tanzen": False}}):
            with self.subTest(stored=stored):
                result = schema.complete_settings(stored)
                self.assertEqual((result["bots"], result["aufgaben"]), (full, tasks))
        half = schema.complete_settings({"bots": {"youtube": {"ultron": False}}, "aufgaben": {"bann": False}})
        self.assertEqual(half["bots"], {"twitch": {"jarvis": True, "ultron": True}, "youtube": {"jarvis": True, "ultron": False}})
        self.assertEqual([task for task, on in half["aufgaben"].items() if not on], ["bann"])
        self.assertTrue(schema.DEFAULT_SETTINGS["bots"]["youtube"]["ultron"], "the defaults themselves must never change")

    def test_a_partial_change_leaves_the_rest_alone(self):
        store = SocialStore(":memory:")
        self.addCleanup(store.close)
        store.change_settings({"bots": {"youtube": {"ultron": False}}})
        store.change_settings({"bots": {"twitch": {"jarvis": False}}, "aufgaben": {"links": False}})
        store.change_settings({"aufgaben": {"bann": False}, "bots": {}})
        settings = store.settings()
        self.assertEqual(settings["bots"], {"twitch": {"jarvis": False, "ultron": True}, "youtube": {"jarvis": True, "ultron": False}})
        self.assertEqual({task for task, on in settings["aufgaben"].items() if not on}, {"links", "bann"})

    def test_wrong_values_change_nothing(self):
        store = SocialStore(":memory:")
        self.addCleanup(store.close)
        before = store.settings()
        for wrong in ({"bots": None}, {"bots": []}, {"bots": {"tiktok": {"jarvis": False}}}, {"bots": {"twitch": False}}, {"bots": {"twitch": {"kai": True}}},
                      {"bots": {"twitch": {"jarvis": "aus"}}}, {"bots": {"twitch": {"jarvis": False}, "youtube": {"ultron": 0}}}, {"aufgaben": True}, {"aufgaben": {"tanzen": True}},
                      {"aufgaben": {"links": 1}}, {"aufgaben": {"plaudern": False}}):
            with self.subTest(wrong=wrong), self.assertRaises(schema.InputError) as caught:
                store.change_settings(wrong)
            self.assertRegex(str(caught.exception), r"^[A-ZÄÖÜ].*\.$")
        self.assertEqual(store.settings(), before)

    def test_the_catalogue_explains_every_task(self):
        tasks = schema.catalog()["aufgaben"]
        self.assertEqual([t["id"] for t in tasks], ["befehle", "links", "gewinnspiel", "automatisch", "plaudern", "schutz", "pausen", "bann", "zuruf"])
        self.assertEqual({t["id"]: t["setting"] for t in tasks if "setting" in t}, {"plaudern": "plaudern_aktiv", "zuruf": "zuruf_aktiv"})
        self.assertEqual({t["id"] for t in tasks if "setting" not in t}, set(schema.DEFAULT_SETTINGS["aufgaben"]))
        self.assertEqual({t["persona"] for t in tasks}, {"jarvis", "ultron", "beide"})
        for task in tasks:
            self.assertTrue(all(task[k] for k in ("label", "help", "beispiel")), task)
            self.assertIs(schema.DEFAULT_SETTINGS.get(task.get("setting"), True), True)

    def test_who_speaks(self):
        settings = schema.complete_settings({"bots": {"twitch": {"jarvis": False}, "youtube": {"jarvis": False, "ultron": False}}})
        self.assertEqual([schema.voice(settings, p, who) for p in BEIDE for who in ("jarvis", "ultron")], ["ultron", "ultron", "", ""])


class SwitchCase(EngineCase):
    def setUp(self):
        super().setUp()
        self.connected = list(BEIDE)
        self.tick()

    def off(self, persona, *places):
        self.settings(bots={p: {persona: False} for p in places or BEIDE})

    def on(self, persona, *places):
        self.settings(bots={p: {persona: True} for p in places or BEIDE})

    def task_off(self, *tasks):
        self.settings(aufgaben=dict.fromkeys(tasks, False))

    def said(self, actions):
        return [(a.platform, a.persona, a.text) for a in actions if a.kind == "say"]

    def refused(self, kind, **payload):
        with self.assertRaises(schema.InputError) as caught:
            self.engine.web_action(kind, payload, "Basisteam")
        return str(caught.exception)


class OnlyJarvisOnYouTube(SwitchCase):
    """What the streamer asked for: Ultron is off on YouTube and works on Twitch as always."""
    def setUp(self):
        super().setUp()
        self.people("Max", platform="twitch")
        self.people("Max", platform="youtube")
        self.off("ultron", "youtube")

    def test_no_filter_there_but_on_the_other_platform(self):
        self.assertEqual(self.say("schaut evil.com", "Max", "alle", "youtube"), [])
        self.assertEqual(self.store.chat()[-1]["note"], "")
        self.assertEqual(self.kinds(self.say("schaut evil.com", "Max", "alle", "twitch")), ["delete", "say"])

    def test_orders_for_ultron_are_answered_by_jarvis_once_in_a_while(self):
        self.assertEqual(self.said(self.say("ultron gib max 5 min pause", platform="youtube")), [("youtube", "jarvis", f"Ultron ist hier ausgeschaltet. {HIER}")])
        self.assertEqual(self.say("ultron bann max", platform="youtube"), [])
        self.assertEqual(self.say("ultron hallo", "Mod", "mod", "youtube"), [])
        self.now += 61
        self.assertEqual(self.said(self.say("ultron hallo", "Mod", "mod", "youtube"))[0][1], "jarvis")
        self.assertEqual(self.store.running_pauses(), [])

    def test_viewers_hear_nothing(self):
        for text in ("ultron hallo", "ultron was kannst du", "ultron gib mod 5 min pause", "!pause mod", "jarvis gib mod 5 min pause"):
            self.now += 100
            self.assertEqual(self.say(text, "Max", "alle", "youtube"), [], text)

    def test_ultrons_work_is_not_done_by_jarvis(self):
        for text, sentence in (("jarvis gib max 5 min pause", "Pausen gibt nur Ultron."), ("!pause max 5", "Pausen gibt nur Ultron."), ("!timeout max", "Pausen gibt nur Ultron."),
                               ("!bann max", "Sperren kann nur Ultron."), ("jarvis bann max", "Sperren kann nur Ultron."), ("jarvis lösch die letzte nachricht von max", "Nachrichten entfernt nur Ultron.")):
            self.now += 100
            with self.subTest(text=text):
                self.assertEqual(self.said(self.say(text, platform="youtube")), [("youtube", "jarvis", f"{sentence} Er ist hier ausgeschaltet. {HIER}")])
        self.assertEqual(self.store.running_pauses(), [])

    def test_jarvis_does_his_own_work_as_always(self):
        self.assertEqual(self.said(self.say("jarvis schick den link", platform="youtube")), [("youtube", "jarvis", "Hier ist der Link: https://discord.gg/abc")])
        self.assertEqual({a.persona for a in self.say("jarvis hallo", "Max", "alle", "youtube")}, {"jarvis"})
        self.assertIn("!discord", self.texts(self.say("!befehle", platform="youtube"))[0])

    def test_a_command_of_ultron_is_answered_by_jarvis(self):
        self.store.save_command({"name": "regeln", "reply": "Seid nett zueinander.", "persona": "ultron"})
        self.engine.reload()
        self.assertEqual(self.said(self.say("!regeln", "Max", "alle", "youtube")), [("youtube", "jarvis", "Seid nett zueinander.")])
        self.assertEqual(self.said(self.say("!regeln", "Max", "alle", "twitch")), [("twitch", "ultron", "Seid nett zueinander.")])

    def test_buttons_on_the_website(self):
        for kind, sentence in (("pause", "Pausen gibt nur Ultron."), ("ban", "Sperren kann nur Ultron.")):
            self.assertEqual(self.refused(kind, platform="youtube", name="Max", seconds=60), f"{sentence} Er ist auf YouTube ausgeschaltet. {DORT}")
            self.assertEqual(self.engine.web_action(kind, {"platform": "twitch", "name": "Max", "seconds": 60}, "Basisteam")[0].persona, "ultron")
        self.assertEqual(self.refused("say", persona="ultron", text="Hallo", platforms=["youtube"]),
                         f"Ultron ist auf YouTube ausgeschaltet. Nimm dort Jarvis, oder schalte Ultron wieder ein. {DORT}")
        payload = {"persona": "ultron", "text": "Hallo", "platforms": []}
        self.assertEqual(self.said(self.engine.web_action("say", payload, "Basisteam")), [("twitch", "ultron", "Hallo")])
        self.assertEqual(self.engine.left_out("say", payload), "Auf YouTube nicht, dort ist Ultron ausgeschaltet.")
        self.assertEqual(self.engine.left_out("say", {**payload, "persona": "jarvis"}), "")
        self.assertEqual(self.engine.left_out("pause", {"platform": "twitch", "name": "Max"}), "")
        self.assertEqual(self.kinds(self.engine.web_action("unban", {"platform": "youtube", "name": "Max"}, "Basisteam")), ["unban", "say"])

    def test_the_owner_cannot_reach_over_to_a_platform_where_ultron_is_off(self):
        self.people("Nur_YT", platform="youtube")
        self.assertEqual(self.said(self.say("ultron gib @Nur_YT 5 min pause")), [("twitch", "ultron", f"Pausen gibt nur Ultron. Er ist auf YouTube ausgeschaltet. {HIER}")])
        self.assertEqual(self.store.running_pauses(), [])

    def test_a_pause_by_a_human_is_not_told_but_its_end_is(self):
        self.assertEqual(self.engine.pause_seen("youtube", "max", "Max", 300, "", "Mod"), [])
        self.assertEqual(self.said(self.engine.pause_seen("twitch", "max", "Max", 300, "", "Mod")), [("twitch", "ultron", "@Max hat jetzt 5 Minuten Pause.")])
        self.assertEqual(sorted((p, who) for p, who, _ in self.said(self.tick(300))), [("twitch", "jarvis"), ("youtube", "jarvis")])
        self.assertEqual([r["persona"] for r in self.store.logs(50) if r["platform"] == "youtube" and r["kind"] == "pause"], ["jarvis"])

    def test_a_link_permit_is_not_needed(self):
        self.assertIn("nicht nötig", self.texts(self.say("jarvis erlaube max einen link", platform="youtube"))[0])
        self.assertIn("60 Sekunden", self.texts(self.say("jarvis erlaube max einen link"))[0])


class RunningPauses(SwitchCase):
    def setUp(self):
        super().setUp()
        self.people("Max", platform="youtube")
        self.say("ultron gib max 5 min pause wegen spam", platform="youtube")

    def test_ends_properly_after_ultron_was_switched_off(self):
        self.off("ultron", "youtube")
        self.assertEqual(self.tick(299), [])
        self.assertEqual(self.said(self.tick(1)), [("youtube", "jarvis", "@Max, deine Pause ist vorbei. Schön, dass du wieder da bist!")])
        self.assertEqual((self.store.running_pauses(), self.tick(1)), ([], []))

    def test_also_after_a_restart_and_without_the_task(self):
        self.off("ultron", "youtube")
        self.task_off("pausen")
        self.start()
        self.assertEqual([(p, who) for p, who, _ in self.said(self.tick(300))], [("youtube", "jarvis")])

    def test_ultron_tells_the_end_while_jarvis_is_off(self):
        self.off("jarvis", "youtube")
        self.assertEqual(self.said(self.tick(300)), [("youtube", "ultron", "@Max, deine Pause ist vorbei. Schön, dass du wieder da bist!")])
        self.assertEqual(self.store.logs(1)[0]["persona"], "ultron")

    def test_both_off_it_ends_without_a_word(self):
        self.off("jarvis", "youtube")
        self.off("ultron", "youtube")
        self.assertEqual((self.tick(300), self.store.running_pauses()), ([], []))
        self.assertEqual((self.store.pauses(1)[0]["status"], self.store.logs(1)[0]["persona"]), ("vorbei", ""))
        self.on("jarvis", "youtube")
        self.assertEqual(self.tick(5), [])

    def test_lifting_it_is_possible_with_any_of_the_two(self):
        self.off("ultron", "youtube")
        self.task_off("pausen", "bann")
        self.assertEqual([(a.kind, a.persona) for a in self.say("jarvis heb die pause von max auf", platform="youtube")], [("unpause", "jarvis"), ("say", "jarvis")])
        self.on("ultron", "youtube")
        self.settings(aufgaben={"pausen": True})
        self.say("ultron gib max 5 min pause", platform="youtube")
        self.off("jarvis", "youtube")
        actions = self.engine.web_action("unpause", {"platform": "youtube", "name": "Max"}, "Basisteam")
        self.assertEqual([(a.kind, a.persona) for a in actions], [("unpause", "ultron"), ("say", "ultron")])
        self.assertEqual([(a.kind, a.persona) for a in self.say("ultron entbann max", platform="youtube")], [("unban", "ultron"), ("say", "ultron")])
        self.assertEqual(self.said(self.engine.pause_seen("youtube", "max", "Max", 900) + self.engine.unpause_seen("youtube", "max"))[-1][:2], ("youtube", "ultron"))

    def test_the_owner_cannot_lift_it_where_nobody_is(self):
        self.off("jarvis", "youtube")
        self.off("ultron", "youtube")
        self.assertEqual(self.texts(self.say("jarvis heb die pause von max auf")), [f"Jarvis und Ultron sind auf YouTube ausgeschaltet. {HIER}"])
        self.assertEqual(len(self.store.running_pauses()), 1)
        self.assertEqual(self.refused("unpause", platform="youtube", name="Max"), f"Jarvis und Ultron sind auf YouTube ausgeschaltet. {DORT}")

    def test_switched_off_between_order_and_platform(self):
        """The platform is slow, meanwhile somebody uses the switch."""
        pause, told = self.say("ultron gib max 10 min pause", platform="youtube")
        self.off("ultron", "youtube")
        self.assertIsNone(self.engine.still(pause))
        self.assertEqual(self.engine.still(told).persona, "jarvis")
        notice = self.engine.failed(pause, "Ultron ist dort inzwischen ausgeschaltet.")
        self.assertEqual([(a.persona, a.text) for a in notice], [("jarvis", "Die Pause für Max hat nicht geklappt. Ultron ist dort inzwischen ausgeschaltet.")])
        self.assertEqual(self.store.running_pauses()[0]["seconds"], 300, "the pause from before goes on")
        self.off("jarvis", "youtube")
        self.assertIsNone(self.engine.still(told))
        self.assertEqual(self.engine.failed(told), [])


class OnlyUltron(SwitchCase):
    def setUp(self):
        super().setUp()
        self.people("Max")
        self.off("jarvis", "twitch")

    def test_calls(self):
        self.assertEqual(self.said(self.say("jarvis schick den link")), [("twitch", "ultron", f"Jarvis ist hier ausgeschaltet. {HIER}")])
        self.assertEqual(self.said(self.say("ultron schick den link")), [("twitch", "ultron", f"Links schickt nur Jarvis. Er ist hier ausgeschaltet. {HIER}")])
        self.assertEqual(self.said(self.say("ultron starte ein gewinnspiel für einen key 5 minuten")), [("twitch", "ultron", f"Gewinnspiele macht nur Jarvis. Er ist hier ausgeschaltet. {HIER}")])
        self.assertIsNone(self.store.giveaway())
        self.assertEqual(self.say("jarvis schick den link", "Max", "alle"), [])
        self.assertEqual(self.say("ultron schick den link", "Max", "alle"), [])

    def test_ultron_still_talks_for_himself(self):
        self.assertEqual({a.persona for a in self.say("hallo ultron", "Max", "alle")}, {"ultron"})
        self.now += 60
        self.assertEqual({a.persona for a in self.say("hallo jarvis und ultron", "Max", "alle")}, {"ultron"})
        self.assertEqual(self.kinds(self.say("ultron gib max 5 min pause")), ["pause", "say"])

    def test_own_commands_and_automatic_messages_are_not_lost(self):
        self.store.save_timer({"name": "Folgen", "text": "Folgt uns!", "minutes": 10, "min_messages": 0})
        self.engine.reload()
        self.assertEqual(self.said(self.say("!discord", "Max", "alle")), [("twitch", "ultron", "Hier geht's zu unserem Discord: https://discord.gg/abc")])
        self.assertEqual([(who, "!discord" in text) for _, who, text in self.said(self.say("!befehle", "Max", "alle"))], [("ultron", True)])
        self.assertEqual(self.said(self.tick(600)), [("twitch", "ultron", "Folgt uns!"), ("youtube", "jarvis", "Folgt uns!")])
        self.assertEqual({a.persona for a in self.say("ultron neuer befehl !insta: Folgt mir")}, {"ultron"})
        self.assertEqual(self.texts(self.say("!insta", "Max", "alle")), ["Folgt mir"])

    def test_giveaway_only_where_jarvis_is(self):
        payload = {"prize": "Key", "minutes": 5, "platforms": []}
        self.assertEqual([p for p, *_ in self.said(self.engine.web_action("gewinnspiel_start", payload, "Basisteam"))], ["youtube"])
        self.assertEqual(self.engine.left_out("gewinnspiel_start", payload), "Auf Twitch nicht, dort ist Jarvis ausgeschaltet.")
        self.assertEqual(self.say("!mitmachen", "Max", "alle"), [])
        self.say("!mitmachen", "Lisa", "alle", "youtube")
        self.assertEqual([e["name"] for e in self.store.entries(self.store.giveaway()["id"])], ["Lisa"])
        self.assertEqual(self.said(self.tick(300)), [("youtube", "jarvis", "Glückwunsch @Lisa! Du hast gewonnen: Key")])

    def test_no_giveaway_at_all_without_him(self):
        self.off("jarvis", "youtube")
        self.assertEqual(self.refused("gewinnspiel_start", prize="Key"), f"Gewinnspiele macht nur Jarvis. Er ist auf Twitch und YouTube ausgeschaltet. {DORT}")
        self.assertEqual(self.refused("gewinnspiel_start", prize="Key", platforms=["youtube"]), f"Gewinnspiele macht nur Jarvis. Er ist auf YouTube ausgeschaltet. {DORT}")
        self.assertIsNone(self.store.giveaway())

    def test_start_of_the_stream_is_told_by_ultron(self):
        self.settings(ansagen={"live_start": "Los geht's!"}, ansagen_aktiv={"live_start": True})
        for stream in self.live.values():
            stream.live = False
        self.tick(1)
        for stream in self.live.values():
            stream.live, stream.started = True, self.now
        self.assertEqual(self.said(self.tick(1)), [("twitch", "ultron", "Los geht's!"), ("youtube", "jarvis", "Los geht's!")])


class RunningGiveaway(SwitchCase):
    def setUp(self):
        super().setUp()
        self.say("jarvis starte ein gewinnspiel für einen key 5 minuten")
        self.say("!mitmachen", "Lisa", "alle", "twitch")
        self.say("!mitmachen", "Tom", "alle", "youtube")

    def names(self):
        return {e["name"] for e in self.store.entries(self.store.giveaways(1)[0]["id"])}

    def test_switched_off_on_one_platform(self):
        """Nobody new there, but whoever took part stays in and hears the end."""
        self.off("jarvis", "youtube")
        self.say("!mitmachen", "Spaet", "alle", "youtube")
        self.say("!mitmachen", "Neu", "alle", "twitch")
        self.assertEqual(self.names(), {"Lisa", "Tom", "Neu"})
        self.assertEqual([(p, who) for p, who, _ in self.said(self.tick(300))], [("twitch", "jarvis"), ("youtube", "ultron")])

    def test_both_off_on_one_platform(self):
        self.off("jarvis", "youtube")
        self.off("ultron", "youtube")
        self.assertEqual([p for p, *_ in self.said(self.tick(300))], ["twitch"])

    def test_task_switched_off(self):
        """It is not left hanging: nobody new, then it ends on time."""
        self.task_off("gewinnspiel")
        self.say("!mitmachen", "Spaet", "alle", "twitch")
        self.assertEqual(self.names(), {"Lisa", "Tom"})
        self.assertEqual(self.texts(self.say("jarvis zieh den gewinner")), [f"Gewinnspiele sind gerade ausgeschaltet. {HIER}"])
        self.assertEqual(self.said(self.tick(300))[0][:2], ("twitch", "jarvis"))
        self.assertEqual(self.store.giveaways(1)[0]["status"], "beendet")
        self.assertIn("Gewinnspiele sind gerade ausgeschaltet.", self.refused("gewinnspiel_neu", id=self.store.giveaways(1)[0]["id"]))

    def test_it_can_always_be_ended_on_the_website(self):
        self.off("jarvis")
        actions = self.engine.web_action("gewinnspiel_abbruch", {"id": self.store.giveaway()["id"]}, "Basisteam")
        self.assertEqual([(p, who) for p, who, _ in self.said(actions)], [("twitch", "ultron"), ("youtube", "ultron")])

    def test_everybody_off_waits_and_tells_it_later(self):
        for persona in schema.PERSONAS:
            self.off(persona)
        self.assertEqual(self.tick(400), [])
        self.assertIsNotNone(self.store.giveaway())
        self.on("jarvis", "youtube")
        self.assertEqual([(p, who) for p, who, _ in self.said(self.tick(1))], [("youtube", "jarvis")])

    def test_everybody_off_for_a_day_still_ends(self):
        for persona in schema.PERSONAS:
            self.off(persona)
        self.assertEqual((self.tick(86400 + 301), self.store.giveaway()), ([], None))


class EmptyGiveaway(SwitchCase):
    def test_nobody_entered_and_jarvis_is_gone(self):
        self.say("jarvis starte ein gewinnspiel für einen key 5 minuten")
        self.off("jarvis")
        self.assertIsNotNone(self.store.giveaway())
        self.assertEqual((self.tick(300), self.store.giveaway()), ([], None))

    def test_a_question_from_before_the_switch(self):
        self.people("Lukas_99")
        self.assertIn("Meinst du", self.texts(self.say("ultron bann lukas99"))[0])
        self.off("ultron", "twitch")
        self.assertEqual(self.said(self.say("ja")), [("twitch", "jarvis", f"Sperren kann nur Ultron. Er ist hier ausgeschaltet. {HIER}")])


class BothOff(SwitchCase):
    def test_only_the_website_still_shows_the_chat(self):
        self.store.save_timer({"name": "Folgen", "text": "Folgt uns!", "minutes": 10, "min_messages": 0})
        self.engine.reload()
        self.off("jarvis", "youtube")
        self.off("ultron", "youtube")
        before = self.store.meta("revision")
        for text, name, level in (("jarvis hallo", "Chef", "besitzer"), ("ultron gib max pause", "Chef", "besitzer"), ("!discord", "Max", "alle"), ("!befehle", "Mod", "mod"),
                                  ("schaut evil.com", "Max", "alle"), ("!mitmachen", "Max", "alle")):
            self.assertEqual(self.say(text, name, level, "youtube"), [], text)
            self.assertEqual((self.store.chat()[-1]["text"], self.store.chat()[-1]["note"]), (text, ""))
        self.assertEqual({p for p, *_ in self.said(self.tick(600))}, {"twitch"})
        self.assertEqual(self.store.meta("revision"), before)
        for kind in ("pause", "ban", "unban", "unpause"):
            self.assertIn("auf YouTube ausgeschaltet", self.refused(kind, platform="youtube", name="Max", seconds=60))
        self.assertEqual(self.refused("say", text="Hallo", platforms=["youtube"]), f"Jarvis ist auf YouTube ausgeschaltet. {DORT}")

    def test_everywhere(self):
        for persona in schema.PERSONAS:
            self.off(persona)
        self.assertEqual(self.say("jarvis hallo") + self.say("!discord", "Max", "alle") + self.say("schaut evil.com", "Max", "alle") + self.tick(3600), [])
        self.assertIn("auf Twitch und YouTube ausgeschaltet", self.refused("say", text="Hallo"))
        self.on("jarvis", "twitch")
        self.assertEqual(self.kinds(self.say("jarvis hallo", "Max", "alle")), ["say"])


class TasksOff(SwitchCase):
    def test_commands(self):
        self.task_off("befehle")
        self.assertEqual(self.say("!discord") + self.say("!diskord", "Max", "alle") + self.say("!befehle", "Max", "alle"), [])
        self.assertEqual(self.texts(self.say("!befehle")), [f"Befehle sind gerade ausgeschaltet. {HIER}"])
        self.now += 61
        self.assertEqual(self.texts(self.say("jarvis neuer befehl !x: Hallo")), [f"Befehle sind gerade ausgeschaltet. {HIER}"])
        self.assertNotIn("x", [c["name"] for c in self.store.commands()])
        self.assertEqual(self.kinds(self.say("jarvis schick den link")), ["say"])
        self.people("Max")
        self.assertEqual(self.kinds(self.say("!pause max 5")), ["pause", "say"], "that is Ultron's own work and no command of the streamer")
        self.assertNotIn("!befehle", self.texts(self.say("jarvis was kannst du"))[0])

    def test_links(self):
        self.task_off("links")
        self.assertEqual(self.say("jarvis schick den link", "Max", "alle"), [])
        self.assertEqual(self.texts(self.say("jarvis schick den link")), [f"Links schicken ist gerade ausgeschaltet. {HIER}"])
        self.assertIn("https://discord.gg/abc", self.texts(self.say("!discord", "Max", "alle"))[0])
        self.assertEqual(self.texts(self.say("jarvis was kannst du")), ["Ich starte Gewinnspiele und beantworte Fragen. Zum Beispiel: Jarvis, starte ein Gewinnspiel für einen Skin. Alle Befehle: !befehle"])
        self.assertEqual(self.texts(self.say("jarvis wer bist du")), ["Ich bin Jarvis. Ich helfe hier im Chat mit Gewinnspielen und Antworten."])

    def test_giveaways(self):
        self.task_off("gewinnspiel")
        for text in ("jarvis starte ein gewinnspiel für einen key", "!gewinnspiel Key 5 min", "!ziehen", "jarvis zieh den gewinner"):
            self.now += 61
            self.assertEqual(self.texts(self.say(text)), [f"Gewinnspiele sind gerade ausgeschaltet. {HIER}"], text)
        self.assertEqual(self.say("!gewinnspiel", "Max", "alle"), [])
        self.assertIsNone(self.store.giveaway())
        self.assertRegex(self.refused("gewinnspiel_start", prize="Key"), "^Gewinnspiele sind gerade ausgeschaltet. Das änderst du auf der Seite „Verbinden“.$")

    def test_automatic_messages(self):
        self.store.save_timer({"name": "Folgen", "text": "Folgt uns!", "minutes": 10, "min_messages": 0})
        self.settings(ansagen={"live_start": "Los geht's!"}, ansagen_aktiv={"live_start": True}, aufgaben={"automatisch": False})
        self.live["twitch"].live = False
        self.tick(1)
        self.live["twitch"].live, self.live["twitch"].started = True, self.now + 1
        self.assertEqual(self.tick(1) + self.tick(3600), [])
        self.settings(aufgaben={"automatisch": True})
        self.assertEqual(self.texts(self.tick(1)), ["Folgt uns!", "Folgt uns!"])

    def test_protection(self):
        self.task_off("schutz")
        self.assertEqual(self.say("schaut evil.com", "Max", "alle"), [])
        self.assertEqual(self.kinds(self.say("ultron lösch die letzte nachricht von max")), ["delete", "say"])
        self.assertEqual(self.kinds(self.say("ultron gib max 5 min pause")), ["pause", "say"])

    def test_without_pauses_the_protection_only_removes(self):
        self.task_off("pausen")
        for _ in range(4):
            self.now += 40
            self.assertEqual(self.kinds(self.say("schaut evil.com", "Max", "alle")), ["delete", "say"])
        self.assertEqual(self.store.running_pauses(), [])
        self.assertEqual(self.texts(self.say("ultron gib max 5 min pause")), [f"Pausen geben ist gerade ausgeschaltet. {HIER}"])
        self.assertIn("Pausen geben ist gerade ausgeschaltet.", self.refused("pause", platform="twitch", name="Max", seconds=60))
        self.assertEqual(self.kinds(self.say("ultron bann max")), ["ban", "say"])
        self.assertEqual(self.engine.pause_seen("twitch", "max", "Max", 300), [])
        self.assertEqual(self.texts(self.say("ultron was kannst du")), ["Ich entferne Nachrichten und passe auf Links auf. Zum Beispiel: Ultron, lösch die Nachricht von @Name."])

    def test_ban(self):
        self.people("Max")
        self.task_off("bann")
        self.assertEqual(self.texts(self.say("ultron bann max")), [f"Sperren ist gerade ausgeschaltet. {HIER}"])
        self.assertIn("Sperren ist gerade ausgeschaltet.", self.refused("ban", platform="twitch", name="Max"))
        self.assertEqual(self.kinds(self.say("jarvis entbann max")), ["unban", "say"])

    def test_reading_the_examples_out_of_the_catalogue(self):
        """Every sentence the website shows as an example really does what it says."""
        self.people("Max")
        kinds = {"befehle": ["say"], "links": ["say"], "gewinnspiel": ["say", "say"], "plaudern": ["say"], "pausen": ["pause", "say"], "bann": ["ban", "say"], "zuruf": ["say", "say"]}
        for task in schema.catalog()["aufgaben"]:
            if task["id"] in kinds:
                self.now += 60
                with self.subTest(task=task["id"]):
                    self.assertEqual(self.kinds(self.say(task["beispiel"])), kinds[task["id"]])
            elif task["id"] == "schutz":
                self.assertEqual(self.kinds(self.say(task["beispiel"], "Fremder", "alle")), ["delete", "say"])


class ListOfCommands(SwitchCase):
    def test_only_what_works_here(self):
        self.store.save_command({"name": "nurtwitch", "reply": "x", "platforms": ["twitch"]})
        self.store.save_command({"name": "aus", "reply": "x", "enabled": False})
        self.engine.reload()
        there = self.texts(self.say("!befehle", "Max", "alle", "youtube"))[0]
        self.assertNotIn("nurtwitch", there)
        self.assertNotIn("!aus", there)
        self.assertIn("!nurtwitch", self.texts(self.say("!befehle", "Max", "alle", "twitch"))[0])
        self.assertEqual(self.say("!nurtwitsch", "Max", "alle", "youtube"), [], "a typing mistake does not open it for the other platform")


class TestChat(unittest.TestCase):
    """"Nur Jarvis auf YouTube", tried out on the website."""
    def setUp(self):
        self.real = SocialStore(":memory:")
        self.addCleanup(self.real.close)
        self.real.save_link({"name": "discord", "url": "https://discord.gg/abc", "main": True})
        self.chat = ProbeChat(rng=random.Random(1))
        self.addCleanup(self.chat.close)

    def change(self, **patch):
        self.real.change_settings(patch)
        self.chat.reset(self.real)

    def last(self, text, name="Chef", level="besitzer", platform="youtube"):
        message = self.chat.send(text, name, level, platform)["messages"][-1]
        return message["from"], message["kind"], message["text"]

    def test_only_jarvis_on_youtube(self):
        self.change(bots={"youtube": {"ultron": False}})
        self.assertEqual(self.last("ultron gib max 5 min pause"), ("Jarvis", "say", f"Ultron ist hier ausgeschaltet. {HIER}"))
        self.assertEqual(self.last("ultron gib max 5 min pause"), ("Automatik", "why", f"Darauf antwortet niemand. Ultron ist auf YouTube ausgeschaltet. {DORT}"))
        self.assertEqual(self.last("hallo ultron", "Max", "alle"), ("Automatik", "why", f"Darauf antwortet niemand. Ultron ist auf YouTube ausgeschaltet. {DORT}"))
        self.assertEqual(self.last("schaut evil.com", "Max", "alle"),
                         ("Automatik", "why", f"Darauf antwortet niemand. Ultron ist auf YouTube ausgeschaltet. Sonst hätte Ultron diese Nachricht entfernt (fremder Link). {DORT}"))
        self.assertEqual(self.last("jarvis schick den link")[:2], ("Jarvis", "say"))
        self.assertEqual(self.last("schaut evil.com", "Max", "alle", "twitch")[0], "Ultron")

    def test_the_reason_for_silence(self):
        self.real.save_command({"name": "team", "reply": "Nur für euch.", "level": "mod"})
        self.real.save_command({"name": "drops", "reply": "Drops!", "platforms": ["twitch"]})
        self.change(kanalname="Test")
        for text, name, level, part in (("!team", "Max", "alle", "dürfen nicht alle benutzen. Eingestellt ist: Moderatoren."), ("!drops", "Max", "alle", "nur auf Twitch"),
                                        ("!gibtsnicht", "Max", "alle", "gibt es nicht"), ("!pause lisa", "Max", "alle", "dürfen nur Moderatoren")):
            with self.subTest(text=text):
                self.assertEqual(self.last(text, name, level)[1], "why")
                self.assertIn(part, self.last(text, name, level)[2])
        self.last("!discord", "Max", "alle")
        self.assertIn("zu schnell hintereinander", self.last("!discord", "Lisa", "alle")[2])
        self.assertEqual(self.last("schönes wetter heute", "Max", "alle")[1:], ("nothing", "Darauf reagiert gerade niemand."))

    def test_tasks_and_both_off(self):
        self.change(aufgaben={"befehle": False})
        self.assertEqual(self.last("!discord", "Max", "alle")[2], "Darauf antwortet niemand. Befehle sind gerade ausgeschaltet. Das änderst du auf der Seite „Verbinden“.")
        self.change(plaudern_aktiv=False)
        self.assertEqual(self.last("hallo jarvis", "Max", "alle")[2], "Darauf antwortet niemand. Plaudern ist gerade ausgeschaltet. Das änderst du auf der Seite „Was sie sagen“.")
        self.change(zuruf_aktiv=False)
        self.assertIn("hören gerade nicht zu", self.last("jarvis zieh den gewinner")[2])
        self.change(bots={"youtube": {"jarvis": False, "ultron": False}})
        self.assertEqual(self.last("jarvis hallo"), ("Automatik", "why", f"Darauf antwortet niemand. Jarvis und Ultron sind auf YouTube ausgeschaltet. {DORT}"))
        self.assertEqual(self.chat.wait(60)["messages"][0]["text"], f"1 Minute später: Es ist nichts passiert. Jarvis und Ultron sind auf YouTube ausgeschaltet. {DORT}")

    def test_giveaway_keyword_where_jarvis_is_off(self):
        self.change(bots={"youtube": {"jarvis": False}}, aufgaben={"befehle": True}, zuruf_aktiv=True)
        self.last("jarvis starte ein gewinnspiel für einen key", platform="twitch")
        self.assertEqual(self.last("!mitmachen", "Max", "alle")[2],
                         f"Darauf antwortet niemand. Hier kann man beim Gewinnspiel nicht mitmachen. Gewinnspiele macht nur Jarvis. Er ist auf YouTube ausgeschaltet. {DORT}")
        self.assertIn("macht beim Gewinnspiel mit", self.last("!mitmachen", "Max", "alle", "twitch")[2])

    def test_waiting_without_automatic_messages(self):
        self.real.save_timer({"name": "Folgen", "text": "Folgt uns!", "minutes": 10, "min_messages": 0})
        self.change(aufgaben={"automatisch": False})
        self.last("hallo", "Max", "alle")
        self.assertIn("Automatische Nachrichten sind gerade ausgeschaltet.", self.chat.wait(3600)["messages"][0]["text"])


class RandomRun(SwitchCase):
    """Thousands of messages, buttons and switches in any order. A longer run: SCHALTER_SCHRITTE=300000."""
    PEOPLE = [("Chef", "besitzer"), ("Mod_Eva", "mod"), ("Vera", "vip"), ("Max", "alle"), ("Lisa", "alle"), ("Troll_99", "alle"), ("Lukas_99", "alle"), ("Abo_Tim", "abo")]
    TEXTS = ["ultron gib max 5 min pause", "ultron gib @Lisa 1 minute pause wegen spam", "jarvis gib max 2 min pause", "!pause Lisa 1", "!timeout troll_99 2 min", "ultron bann troll_99", "!bann Lisa",
             "jarvis entbann troll_99", "ultron entbann lisa", "jarvis heb die pause von max auf", "ultron heb die pause auf", "!untimeout Lisa", "ultron lösch die letzte nachricht von max",
             "jarvis lösch die letzte nachricht von lisa", "ultron bann lukas99", "ja", "nein", "ja genau", "jarvis schick den link", "ultron schick den insta link", "jarvis welche links hast du",
             "!discord", "!regeln", "!laufzeit", "!diskord", "!befehle", "jarvis welche befehle gibt es", "jarvis starte ein gewinnspiel für einen key 2 minuten", "!gewinnspiel Skin 1 min", "!gewinnspiel",
             "!mitmachen", "!mitmachen", "!mitmachen", "jarvis zieh den gewinner", "!ziehen", "!ziehen nochmal", "jarvis brich das gewinnspiel ab", "jarvis erlaube max einen link", "!erlauben Lisa",
             "jarvis mach max zum stammgast", "!stammgast max weg", "jarvis shoutout für @Kanal_X", "ultron shoutout für @Kanal_X", "jarvis sag dem chat gleich geht es los", "ultron sag dem chat ruhe bitte",
             "jarvis neuer befehl !neu: EIGENER BEFEHL neu", "!befehl neu test EIGENER BEFEHL test", "!befehl weg test", "!test", "!neu", "hallo jarvis", "hallo ultron", "hallo jarvis und ultron",
             "jarvis wer bist du", "ultron was kannst du", "jarvis was kannst du", "jarvis erzähl einen witz", "danke ultron", "wie lange läuft der stream jarvis", "ultron blablub", "jarvis blablub",
             "schaut evil.com", "kauft auf evil.com", "böses wort hier", "gleiche nachricht", "gleiche nachricht", "schönes spiel heute", "gg"]

    def setUp(self):
        super().setUp()
        self.store.save_command({"name": "regeln", "reply": "EIGENER BEFEHL regeln", "persona": "ultron", "cooldown": 0})
        self.store.save_timer({"name": "A", "text": "VON ALLEIN eins", "minutes": 5, "min_messages": 0})
        self.store.save_timer({"name": "B", "text": "VON ALLEIN zwei", "minutes": 7, "min_messages": 1, "persona": "ultron"})
        self.settings(schutz={"woerter": {"liste": ["böses"]}}, ansagen={"live_start": "VON ALLEIN live"}, ansagen_aktiv={"live_start": True})
        self.counted, self.log_seen = {}, 0

    def flip(self, rng):
        patch = {}
        for _ in range(rng.randint(1, 3)):
            if rng.random() < .65:
                patch.setdefault("bots", {}).setdefault(rng.choice(BEIDE), {})[rng.choice(("jarvis", "ultron"))] = rng.random() < .55
            else:
                patch.setdefault("aufgaben", {})[rng.choice(list(schema.DEFAULT_SETTINGS["aufgaben"]))] = rng.random() < .7
        if rng.random() < .1:
            patch |= {"plaudern_aktiv": rng.random() < .8, "zuruf_aktiv": rng.random() < .8, "nur_wenn_live": rng.random() < .1, "zuruf_stufe": rng.choice(["vip", "mod", "besitzer"])}
        self.settings(**patch)

    def check(self, actions, what):
        bots, tasks = self.engine.settings["bots"], self.engine.settings["aufgaben"]
        for a in actions:
            seen = f"{what} -> {a} with {bots} {tasks}"
            self.assertTrue(bots[a.platform][a.persona], seen)
            self.assertIs(self.engine.still(a), a)
            self.assertFalse(a.kind == "pause" and not (tasks["pausen"] and a.persona == "ultron"), seen)
            self.assertFalse(a.kind == "ban" and not (tasks["bann"] and a.persona == "ultron"), seen)
            self.assertFalse(a.kind == "delete" and a.persona != "ultron", seen)
            self.assertFalse(a.kind == "delete" and a.actor == "Automatik" and not tasks["schutz"], seen)
            self.assertFalse(a.kind == "shoutout" and a.persona != "jarvis", seen)
            self.assertFalse("EIGENER BEFEHL" in a.text and not tasks["befehle"], seen)
            self.assertFalse("VON ALLEIN" in a.text and not tasks["automatisch"], seen)
            self.assertFalse(("instagram.com" in a.text or "Hier ist der Link" in a.text) and not (tasks["links"] and bots[a.platform]["jarvis"]), seen)
            self.assertFalse(re.match("Gewinnspiel! ", a.text) and not (tasks["gewinnspiel"] and a.persona == "jarvis"), seen)
            key = (a.platform, a.persona, a.kind)
            self.counted[key] = self.counted.get(key, 0) + 1
        for row in self.store.db.execute("SELECT * FROM social_log WHERE id>?", (self.log_seen,)):
            self.log_seen = max(self.log_seen, row["id"])
            self.assertFalse(row["platform"] and row["persona"] and not bots[row["platform"]][row["persona"]], f"{what}: {dict(row)}")

    def web(self, rng):
        kind = rng.choice(["say", "say", "pause", "unpause", "ban", "unban", "gewinnspiel_start", "gewinnspiel_ende", "gewinnspiel_neu", "gewinnspiel_abbruch"])
        payload = {"platform": rng.choice(BEIDE), "name": rng.choice(self.PEOPLE)[0], "seconds": rng.choice([5, 60, 300]), "persona": rng.choice(["jarvis", "ultron"]), "text": "Von der Webseite",
                   "platforms": rng.choice([[], [], ["twitch"], ["youtube"]]), "prize": "Preis", "minutes": rng.choice([1, 3])}
        if last := self.store.giveaways(1):
            payload["id"] = last[0]["id"]
        try:
            return kind, self.engine.web_action(kind, payload, "Webseite")
        except schema.InputError as exc:
            self.assertRegex(str(exc), r"^[A-ZÄÖÜ„].*[.?]$")
            self.assertNotIn("{", str(exc))
            self.counted["abgelehnt"] = self.counted.get("abgelehnt", 0) + 1
            return kind, []

    def test_whoever_is_off_never_appears(self):
        steps = int(os.environ.get("SCHALTER_SCHRITTE", "5000"))
        for seed in range(3):
            rng = random.Random(seed)
            self.engine.rng = rng
            for step in range(steps // 3):
                dice, what = rng.random(), ""
                if dice < .06:
                    self.flip(rng)
                elif dice < .74:
                    (name, level), text, platform = rng.choice(self.PEOPLE), rng.choice(self.TEXTS), rng.choice(BEIDE)
                    what, actions = f"{step} {platform} {name}: {text}", self.say(text, name, level, platform)
                elif dice < .82:
                    what, actions = self.web(rng)
                elif dice < .86:
                    what, actions = "pause_seen", self.engine.pause_seen(rng.choice(BEIDE), "max", "Max", rng.choice([0, 30, 600]), "", "Mod_Eva")
                elif dice < .88:
                    what, actions = "unpause_seen", self.engine.unpause_seen(rng.choice(BEIDE), "max", "Max")
                elif dice < .90:
                    self.connected = rng.choice([list(BEIDE), list(BEIDE), ["twitch"], ["youtube"], []])
                elif dice < .92:
                    platform = rng.choice(BEIDE)
                    self.live[platform] = StreamInfo(rng.random() < .8, "Titel", "Spiel", 5, self.now, "Kanal")
                else:
                    self.now += rng.choice([1, 5, 30, 120, 400])
                if what:
                    self.check(actions, what)
                    for a in actions:
                        if rng.random() < .05:
                            self.check(self.engine.failed(a, "Der Grund."), f"failed {what}")
                        if rng.random() < .05:  # The switch is used while the action is on its way.
                            self.flip(rng)
                            on, still = self.engine.settings["bots"][a.platform], self.engine.still(a)
                            self.assertTrue(still is None or on[still.persona])
                            self.assertFalse(still is None and any(on.values()) and a.kind in {"say", "unpause", "unban"})
                            if not still:
                                self.check(self.engine.failed(a, "Inzwischen aus."), f"dropped {what}")
                            break
                self.now += rng.choice([0, 0, 1, 2])
                self.check(self.tick(), f"tick {step}")
        for platform in BEIDE:  # The run is only worth something if really everything happened.
            for persona, kind in (("jarvis", "say"), ("ultron", "say"), ("ultron", "pause"), ("ultron", "ban"), ("ultron", "delete"), ("jarvis", "unpause"), ("ultron", "unpause"), ("jarvis", "unban"), ("ultron", "unban")):
                self.assertGreater(self.counted.get((platform, persona, kind), 0), 0, (platform, persona, kind))
        self.assertGreater(self.counted["abgelehnt"], 20)
        self.connected = list(BEIDE)
        self.tick(15 * 86400)
        self.assertEqual(self.store.running_pauses(), [], "no pause may stay behind")
        if steps > 5000:
            print(f"\n  {steps} Schritte: " + ", ".join(f"{' '.join(k) if isinstance(k, tuple) else k} {n}" for k, n in sorted(self.counted.items(), key=str)))


if __name__ == "__main__":
    unittest.main()
