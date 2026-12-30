import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from social import filters, schema
from social.core import ChatMessage

ALLOWED = ["youtube.com", "youtu.be", "twitch.tv", "discord.gg"]


def message(text, level="alle", **values):
    return ChatMessage("twitch", "1", "u1", values.pop("name", "Max"), text, level=level, **values)


def settings(**rules):
    result = copy.deepcopy(schema.DEFAULT_SETTINGS)
    for key, change in rules.items():
        result["schutz"][key].update({"aktiv": True, **change})
    return result


class LinkTests(unittest.TestCase):
    def test_foreign_links_even_when_hidden(self):
        for text in ("schau https://evil.com", "evil.com", "EVIL.COM", "www.evil.at/x", "kauf auf meine-seite.at", "example . com", "example punkt com", "example dot com", "example (.) com",
                     "example [dot] net", "example .com", "example. com", "e x a m p l e . c o m", "bit.ly/abc", "t.me/xyz", "hxxps://evil.xyz", "free-skins.shop", "freeskins.gg jetzt",
                     "geh auf evil。com", "freeskins.in/123", "hallo.evil.com", "my_site.com", "a_b.evil.com", "\u0435vil.com", "\u044fevil.com", "//evil.com", "evil\u00b7com", "forms.gle/abc", "evil.sbs", "(evil.com)", "evil.de,toll", "www punkt evil punkt de", "https:// evil.com", "ev\u200bil.com"):
            with self.subTest(text=text):
                self.assertTrue(filters.foreign_link(text, ALLOWED))

    def test_look_alikes_of_allowed_domains(self):
        for text in ("https://youtube.com@evil.com/x", "https://youtube.com.evil.com", "youtube.com.evil.ru", "notyoutube.com", "y\u043eutube.com", "x_youtube.com"):
            with self.subTest(text=text):
                self.assertTrue(filters.foreign_link(text, ALLOWED))

    def test_normal_sentences(self):
        for text in ("Hallo.Wie geht es", "Hallo.Es geht mir gut", "hallo.es geht mir gut", "ich bin da.in 5 min gehts los", "ja.So ist das", "Das war gut. gg", "nice.gg", "gut gespielt . gg",
                     "Das war gut. In 5 Minuten weiter", "z.B. morgen", "d.h. nein", "usw.", "v1.2.3", "um 20.15 Uhr", "3.50 euro", "Ich schaue fern. TV ist an.", "auf den punkt gebracht",
                     "warte...was", "Ja.Nein.Vielleicht", "Ich mag das.Info kommt gleich", "heute 18.30 live", "datei.exe", "bin raus.tschau", "@max.de hallo", "neue.quest gestartet", "habe.lv 5 erreicht",
                     "ok.buzz lightyear", "gta.v", "CS.GO ist besser", "max_m.mustermann", "max@web.de"):
            with self.subTest(text=text):
                self.assertEqual(filters.foreign_link(text, ALLOWED), "")

    def test_allowed_domains_with_subdomains(self):
        for text in ("youtube.com/watch?v=1", "https://www.youtube.com/watch?v=abc", "https://m.twitch.tv/x", "clips.twitch.tv/abc", "discord.gg/abc", "discord . gg / abc"):
            with self.subTest(text=text):
                self.assertEqual(filters.foreign_link(text, ALLOWED), "")

    def test_own_links_are_free_but_not_the_whole_site(self):
        own = ["https://www.instagram.com/beispiel"]
        self.assertEqual(filters.foreign_link("instagram.com/beispiel", ALLOWED, own), "")
        self.assertEqual(filters.foreign_link("instagram.com/jemand", ALLOWED, own), "instagram.com")
        self.assertEqual(filters.foreign_link("instagram.com/beispiel2", ALLOWED, own), "instagram.com")


class WordTests(unittest.TestCase):
    WORDS = ["arsch", "idiot", "nutte", "ass", "scheiß*", "geh sterben", "blöd"]

    def test_tricks(self):
        for text in ("du ARSCH", "du a.r.s.c.h", "arrrrschh", "4rsch", "du 1d10t!", "id1ot", "n u t t e", "nuttttte", "du ass", "scheißegal", "geh  sterben", "geh-sterben", "bloed", "blööd", "\u0430rsch", "a\u0336r\u0336s\u0336c\u0336h", "a..r..s..c..h"):
            with self.subTest(text=text):
                self.assertTrue(filters.forbidden_word(text, self.WORDS))

    def test_longer_harmless_words(self):
        for text in ("Marschmusik", "barsch", "Karsch", "das ist klasse", "as", "Assistent", "idiotisch", "blödsinn", "Minute", "Passwort", "ich gehe"):
            with self.subTest(text=text):
                self.assertEqual(filters.forbidden_word(text, self.WORDS), "")

    def test_signs_in_an_entry_are_only_signs(self):
        self.assertTrue(filters.forbidden_word("ja a+b (x)", ["a+b"]))
        self.assertEqual(filters.forbidden_word("irgendwas", ["*", ".*", "(", "[a-z]"]), "")


class RuleTests(unittest.TestCase):
    def test_caps_signs_emotes_and_length(self):
        rules = settings(gross={}, zeichen={}, emotes={"hoechstens": 3}, laenge={"hoechstens": 200})
        for text, rule in (("ICH SCHREIE HIER SEHR LAUT", "gross"), ("ich schreie nicht wirklich", None), ("OK", None), ("!!!???###$$$%%%&&&", "zeichen"), ("😀😀😀😀", "emotes"), ("😀😀", None),
                           ("👨‍👩‍👧 🇩🇪 👍🏽", None), ("wort " * 50, "laenge"), ("@GROSSER_NAME hallo du da drüben", None)):
            with self.subTest(text=text):
                found = filters.check(message(text), rules)
                self.assertEqual(found[0] if found else None, rule)
        self.assertEqual(filters.check(message("Kappa Kappa", emotes=4), rules)[0], "emotes")

    def test_repeats(self):
        old = [(100.0, "Kauft jetzt!"), (110.0, "kauft   JETZT")]
        self.assertEqual(filters.check(message("kauft jetzt!!!", created=120.0), settings(), old)[0], "wiederholung")
        self.assertIsNone(filters.check(message("kauft jetzt", created=300.0), settings(), old))
        self.assertIsNone(filters.check(message("etwas anderes", created=120.0), settings(), old))

    def test_who_is_never_checked(self):
        rules = settings(woerter={"liste": ["arsch"], "frei_ab": "besitzer"})
        rules["nie_bestrafen"] = ["lisa"]
        for person in ({"level": "mod"}, {"level": "besitzer"}, {"own_bot": True}, {"name": "Lisa"}, {"login": "lisa"}):
            self.assertIsNone(filters.check(message("arsch evil.com", **person), rules))
        self.assertEqual(filters.check(message("arsch", "vip"), rules)[0], "woerter")

    def test_free_from_a_level(self):
        self.assertIsNone(filters.check(message("evil.com", "abo"), settings()))
        self.assertEqual(filters.check(message("evil.com", "stamm"), settings())[0], "links")

    def test_only_the_first_rule_counts_and_rules_can_be_skipped(self):
        rules = settings(woerter={"liste": ["arsch"]})
        self.assertEqual(filters.check(message("arsch evil.com"), rules)[0], "woerter")
        self.assertIsNone(filters.check(message("evil.com"), rules, skip=("links",)))


if __name__ == "__main__":
    unittest.main()
