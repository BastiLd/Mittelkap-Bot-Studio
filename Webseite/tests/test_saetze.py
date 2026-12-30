"""Was die Webseite als Beispiel zeigt, muss im Chat auch wirklich klappen.

Alle Sätze an Jarvis und Ultron aus der Hilfe, dem Rundgang und den Seiten laufen durch den Übungs-Chat.
"""
import re
import unittest

import common
from social import engine, filters, schema  # noqa: E402
from social.simulator import ProbeChat  # noqa: E402
from social.store import SocialStore  # noqa: E402

STATIC = common.REPO / "Webseite" / "public" / "static"
TEXTE = {name: (STATIC / name).read_text(encoding="utf-8") for name in ("helfer-wissen.json", "hilfe-einfach.js", "rundgang.js", "social.js")}
LINK = "https://discord.gg/beispiel"


def saetze():
    gefunden = {beispiel for person, _, _, beispiel in schema.TASKS.values() if re.match(r"(Jarvis|Ultron), ", beispiel)}
    for text in TEXTE.values():
        gefunden |= set(re.findall(r"[„']((?:Jarvis|Ultron), [^„“'\n]{3,80})[“']", text))
        gefunden |= {s for s in re.findall(r"'((?:jarvis|javis|ultron) [^'\n$.:]{3,80})'", text, re.I) if re.search(r" (schi|gib|mach|darf|erz)", s)}
    # Der erste geht mit einem Namen weiter, der zweite zeigt, was ein Zuschauer nicht darf.
    return sorted(s for s in gefunden if not s.endswith("Nachricht von") and s != "Ultron, bann alle.")


def uebung(**einstellungen):
    store = SocialStore(":memory:")
    store.save_link({"name": "discord", "url": LINK, "words": [], "main": True})
    if einstellungen:
        store.change_settings(einstellungen)
    for platform in schema.PLATFORMS:
        store.saw(platform, "lena", "Lena")
    chat = ProbeChat()
    chat.reset(store)
    store.close()
    return chat


def antwort(chat, text, wer="alle", platform="twitch"):
    return chat.send(text, "Max" if wer == "alle" else "Du", wer, platform)["messages"]


class Saetze(unittest.TestCase):
    def test_jeder_satz_wird_verstanden(self):
        liste = saetze()
        self.assertGreater(len(liste), 15, liste)
        for satz in liste:
            chat = uebung()
            alles = " ".join(m["text"] for m in antwort(chat, satz, "besitzer")[1:])
            chat.close()
            with self.subTest(satz=satz):
                self.assertTrue(alles)
                self.assertNotRegex(alles, "nicht verstanden|Wen meinst du|niemanden mit dem Namen|reagiert gerade niemand|antwortet niemand")

    def test_nur_jarvis_auf_youtube(self):
        chat = uebung(bots={"youtube": {"ultron": False}})
        self.addCleanup(chat.close)
        werbung = "geht mal auf https://billige-follower.example"
        self.assertTrue(antwort(chat, werbung, platform="twitch")[0]["removed"])
        self.assertFalse(antwort(chat, werbung, platform="youtube")[0]["removed"])
        self.assertEqual([m["from"] for m in antwort(chat, "!laufzeit", platform="youtube")[1:]], ["Jarvis"])
        self.assertIn("Ultron ist hier ausgeschaltet", antwort(chat, "ultron gib lisa 5 min pause", "besitzer", "youtube")[1]["text"])

    def test_auftraege_aus_fragen_gehen_weiter(self):
        """So steht es auf „Verbinden“, „Was sie sagen“ und auf der Übersicht."""
        chat = uebung(zuruf_aktiv=False)
        self.assertIn(LINK, antwort(chat, "Jarvis, schick den Link")[1]["text"])
        antwort(chat, "Ultron, gib Lisa 5 Minuten Pause", "besitzer")
        self.assertFalse(chat.store.running_pauses())
        chat.close()
        chat = uebung(plaudern_aktiv=False)
        self.assertNotIn(LINK, str(antwort(chat, "Jarvis, schick den Link")))
        self.assertIn(LINK, str(antwort(chat, "Jarvis, schick den Link", "besitzer")))
        chat.close()

    def test_gezeigte_antworten_gibt_es_so(self):
        self.assertIn("Treffen sich zwei Magnete. Sagt der eine: Was soll ich heute bloß anziehen?", engine.JOKES)
        self.assertIn("Treffen sich zwei Magnete. Sagt der eine: Was soll ich heute bloß anziehen?", TEXTE["social.js"])
        self.assertEqual(filters.REASONS["links"], "fremder Link")
        self.assertIn("diese Nachricht habe ich entfernt: fremder Link", TEXTE["rundgang.js"])
        self.assertIn("grund:'fremder Link'", TEXTE["social.js"])


if __name__ == "__main__":
    unittest.main()
