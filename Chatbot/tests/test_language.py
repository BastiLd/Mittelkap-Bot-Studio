"""Requests as people really type them: with mistakes, without commas, in spoken style."""
import random
import sys
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from social.language import CHANGING, INFO, INTENTS, TALK, fold, mentions, plain, read_duration, similar, understand

LINKS = [{"name": "discord", "words": ["dc", "server"], "url": "https://discord.gg/abc", "main": True},
         {"name": "insta", "words": ["instagram"], "url": "https://instagram.com/beispiel", "main": False},
         {"name": "tiktok", "words": [], "url": "https://tiktok.com/@beispiel", "main": False}]
NAMES = ["max_01", "Max", "LisaPlays", "Troll99", "Max Mustermann", "Spam", "mal", "Pause"]

# text, intent, expected fields
SENTENCES = [
    # links
    ("jarvis schik ma bite kurz mein linkk rein", "link", {"link": ""}),
    ("discord link bitte jarvis", "link", {"link": "discord"}),
    ("jarviss schik discrod", "link", {"link": "discord"}),
    ("yarwis schick link", "link", {"link": ""}),
    ("jarvis schikc mlal deen link", "link", {"link": ""}),
    ("ey jarvis mach ma dc link rein digga", "link", {"link": "discord"}),
    ("kannst du mal bitte den instagramm link reinschicken jarvis?", "link", {"link": "insta"}),
    ("jarvis schick den tik tok link", "link", {"link": "tiktok"}),
    ("jarvis schreib in den chat den discord link", "link", {"link": "discord"}),
    ("jarvis welche lings gibt es", "links", {}),
    # giveaways
    ("javis starte ein gewinspiel für einen steam key 5 minuten mit !win", "gewinnspiel_start", {"text": "Steam key", "seconds": 300, "keyword": "!win", "winners": 1}),
    ("jarvis starte bitte jetzt mal ein gewinnspil es gibt 10 euro paysafe 10 min stichwort geld", "gewinnspiel_start", {"text": "10 euro paysafe", "seconds": 600, "keyword": "geld"}),
    ("jarvis verlose 3 steam keys für zehn minuten mit 2 gewinnern", "gewinnspiel_start", {"text": "3 steam keys", "seconds": 600, "winners": 2}),
    ("jarvis mach ein gewinn spiel um eine tasse, 3 min", "gewinnspiel_start", {"text": "Tasse", "seconds": 180}),
    ("jarvis starte ein gewinnspiel für 7 tage vip 5 minuten", "gewinnspiel_start", {"text": "7 tage vip", "seconds": 300}),
    ("jarvis zieh nochmal", "gewinnspiel_neu", {}),
    ("jarvis noch mal zihen", "gewinnspiel_neu", {}),
    ("jarvis zie den gewiner", "gewinnspiel_ende", {}),
    ("jarvis bende das gewinspiel", "gewinnspiel_ende", {}),
    ("jarvis mach das gewinnspiel aus", "gewinnspiel_ende", {}),
    ("jarvis brich das gewinspiel ab", "gewinnspiel_abbruch", {}),
    ("jarvis wie viele machen beim gewinnspil mit", "gewinnspiel_stand", {}),
    ("jarvis wer hat gewonnen", "gewinnspiel_stand", {}),
    # pauses
    ("Ultron gib @max_01 5 minuten pause wegen spam", "pause", {"target": "max_01", "seconds": 300, "reason": "Spam"}),
    ("ultron max 10 min timeout", "pause", {"target": "Max", "seconds": 600}),
    ("ultron gib max fünf minuten pause", "pause", {"target": "Max", "seconds": 300}),
    ("ultron gib max fümf minuten pasue", "pause", {"target": "Max", "seconds": 300}),
    ("ultron gib max zhen minutn puase wegn spamm", "pause", {"target": "Max", "seconds": 600, "reason": "Spam"}),
    ("altron gib max ne halbe stunde pause", "pause", {"target": "Max", "seconds": 1800}),
    ("ultron max eine halbe stunde auszeit", "pause", {"target": "Max", "seconds": 1800}),
    ("ultorn gib troll99 30 sek timeout", "pause", {"target": "Troll99", "seconds": 30}),
    ("ultron gib lisaplays ne stunde pause weil sie werbung macht", "pause", {"target": "LisaPlays", "seconds": 3600, "reason": "Weil sie werbung macht"}),
    ("ultron time out für max 15m", "pause", {"target": "Max", "seconds": 900}),
    ("ultron gib max mustermann 1h30 pause", "pause", {"target": "Max Mustermann", "seconds": 5400}),
    ("ultron gib max 1,5 stunden pause", "pause", {"target": "Max", "seconds": 5400}),
    ("ultron gib max 2 minuten und 30 sekunden pause", "pause", {"target": "Max", "seconds": 150}),
    ("ultron gib dem max mal ne kleine pause", "pause", {"target": "Max", "seconds": 0}),
    ("hey ultron gib mal bitte dem Max eine Pause von fünf Minuten weil er spammt", "pause", {"target": "Max", "seconds": 300, "reason": "Weil er spammt"}),
    ("ultron max soll 5 minuten nicht schreiben", "pause", {"target": "Max", "seconds": 300}),
    ("ultron pause max 5", "pause", {"target": "Max", "seconds": 300}),
    ("jarvis heb die pause von max auf", "pause_ende", {"target": "Max"}),
    ("max darf wider schreiben jarvis", "pause_ende", {"target": "Max"}),
    ("ultron nimm max die pause wieder weg", "pause_ende", {"target": "Max"}),
    ("jarvis hol max zurück", "pause_ende", {"target": "Max"}),
    ("ultron gib max 10 min pause der spamt ohne ende", "pause", {"target": "Max", "seconds": 600}),
    ("ultron guten morgen gib max 5 min pause", "pause", {"target": "Max", "seconds": 300}),
    ("ultron schmeiß max raus", "pause", {"target": "Max"}),
    # bans and messages
    ("altron ban troll99", "bann", {"target": "Troll99"}),
    ("ultron bann max für 10 minuten", "pause", {"target": "Max", "seconds": 600}),
    ("ultron sperr max für immer", "bann", {"target": "Max"}),
    ("ultron entban troll99", "entbannen", {"target": "Troll99"}),
    ("jarvis heb den bann von troll99 auf", "entbannen", {"target": "Troll99"}),
    ("ultron lösch die lezte nachricht von max", "loeschen", {"target": "Max"}),
    # helpers
    ("jarvis erlaub max einen link", "erlauben", {"target": "Max"}),
    ("ultron max darf einen link posten", "erlauben", {"target": "Max"}),
    ("jarvis shoutout an @coolerstreamer", "shoutout", {"target": "coolerstreamer"}),
    ("jarvis mach lisaplays zum stamgast", "stammgast", {"target": "LisaPlays"}),
    ("max ist jetzt kein stammgast mehr jarvis", "stammgast_weg", {"target": "Max"}),
    ("jarvis neuer befehl !insta: folgt mir auf https://instagram.com/beispiel", "befehl_neu", {"keyword": "insta", "text": "folgt mir auf https://instagram.com/beispiel"}),
    ("jarvis erstell befehl !hug mit der antwort {user} umarmt {ziel}", "befehl_neu", {"keyword": "hug", "text": "{user} umarmt {ziel}"}),
    ("jarvis lösch den befel !insta", "befehl_weg", {"keyword": "insta"}),
    ("jarvis zeig mal die befele", "befehle", {}),
    ("jarvis sag dem chat das gewinnspiel startet gleich", "sagen", {"text": "Das gewinnspiel startet gleich"}),
    ("jarvis sag allen dass wir gleich anfangen", "sagen", {"text": "Ich soll euch sagen, dass wir gleich anfangen."}),
    ("jarvis schreib in den chat: pizza ist da", "sagen", {"text": "Pizza ist da"}),
    # questions and talk
    ("jarvis wie lange leuft der stream schon", "laufzeit", {}),
    ("jarvis seit wann bist du live", "laufzeit", {}),
    ("jarvis wie viele leute schaun zu", "zuschauer", {}),
    ("jarvis was spielt er gerade", "spiel", {}),
    ("jarvis wie heist der titel", "titel", {}),
    ("jarvis was kanst du", "was_kannst_du", {}),
    ("wer bist du ultron", "wer_bist_du", {}),
    ("jarvis erzähl nen wiz", "witz", {}),
    ("hallo jarvis", "hallo", {}),
    ("guten morgen jarvis", "hallo", {}),
    ("jarvis danke für den link", "danke", {}),
    ("danke ultron dass du max gebannt hast", "danke", {}),
    # dialect and slang
    ("oida ultron gib dem max a pause", "pause", {"target": "Max", "seconds": 0}),
    ("heast jarvis schick ma den dc link umi", "link", {"link": "discord"}),
    ("geh jarvis wos is mei insta", "link", {"link": "insta"}),
    ("Ultron gib Max zwa Minuten Pause", "pause", {"target": "Max", "seconds": 120}),
    ("ultron gib dem max a viertelstund pause", "pause", {"target": "Max", "seconds": 900}),
    ("ultron gibst du max bitte 10 minuten", "pause", {"target": "Max", "seconds": 600}),
    ("ultron 5 minuten ruhe für max", "pause", {"target": "Max", "seconds": 300}),
    ("ultron schick max für 10 min auf die stille treppe", "pause", {"target": "Max", "seconds": 600}),
    ("jarvis i wü a gewinnspiel mochn für an gutschein", "gewinnspiel_start", {"text": "Gutschein"}),
    ("jarvis wie viel leut san do", "zuschauer", {}),
    ("charvis schick den link", "link", {"link": ""}),
    ("dschawis schick den link", "link", {"link": ""}),
    # "nett" is not "net"
    ("jarvis kannst du bitte so nett sein und den discord link schicken danke", "link", {"link": "discord"}),
    ("jarvis sag dem chat bitte den discord link", "link", {"link": "discord"}),
    ("jarvis sag hallo zu max", "sagen", {"text": "Hallo @Max!"}),
    ("jarvis sag gute nacht zum chat", "sagen", {"text": "Gute nacht zusammen!"}),
    ("jarvis stell mal gronkh vor", "shoutout", {"target": "gronkh"}),
    ("jarvis stell dich mal vor", "wer_bist_du", {}),
    ("jarvis mach einen neuen befehl", "befehl_neu", {"keyword": "", "text": ""}),
    ("jarvis lösch alle befehle", "befehl_weg", {"keyword": ""}),
    ("jarvis gibt es neue befehle", "befehle", {}),
    # questions about a giveaway
    ("jarvis läuft gerade ein gewinnspiel?", "gewinnspiel_stand", {}),
    ("jarvis was gibts zu gewinnen", "gewinnspiel_stand", {}),
    ("jarvis wie kann ich mitmachen", "gewinnspiel_stand", {}),
    ("jarvis wie macht man beim gewinnspiel mit", "gewinnspiel_stand", {}),
    ("jarvis wieviele machen beim gewinnspiel mit", "gewinnspiel_stand", {}),
    # talk
    ("hallo jarvis und ultron", "hallo", {"persona": "jarvis"}),
    ("griaß di jarvis", "hallo", {}),
    ("tschüss jarvis", "hallo", {}),
    ("jarvis bist du da?", "hallo", {}),
    ("jarvis du bist der beste", "danke", {}),
]

# Talks about the bots, not to them.
NOT_ADDRESSED = [
    "ich finde jarvis lustig", "ich liebe jarvis", "jarvis ist lustig", "jarvis hat mir den link geschickt", "wo ist jarvis", "was macht jarvis",
    "jarvis und ultron sind cool", "ultron hat max gebannt", "mein hund heißt jarvis", "ich frag mal jarvis", "wir haben jetzt ultron und jarvis",
    "ich hab max 5 min pause gegeben ultron", "wir machen gleich ein gewinnspiel jarvis", "habt ihr jarvis schon gesehen", "der link ist von jarvis",
    "das neue travis album", "hallo zusammen", "gib max pause", "schick mal link", "", "!!!", "ultra gut",
    "oida ultron is so gemein", "alter jarvis kann ja richtig gut deutsch", "jarvis is echt cool", "bis jarvis wieder geht dauert es", "hey jarvis und ultron sind online",
    "leute ultron gibt gleich pausen", "schau jarvis schreibt wieder", "ultron hod max gebannt",
]

# Addressed, but nobody may be punished and nothing may be changed.
HARMLESS = [
    "ultron gib max keine pause", "ultron bann bitte max nicht", "ultron gib max bitte nicht 5 min pause", "warum hat max pause ultron", "ultron warum ist max gebannt",
    "ultron soll ich max bannen", "ultron wenn max nochmal spamt bann ihn", "ultron in 5 minuten max pause geben", "ultron du hast max 5 minuten pause gegeben",
    "ultron mach die pause von max kürzer", "jarvis starte in 10 minuten ein gewinnspiel", "jarvis starte kein gewinnspiel", "ultron pass auf max auf",
    "ultron max macht gleich pause", "ultron nach der pause spielt max", "max und ich machen pause ultron", "ultron max braucht eine pause vom spielen", "ultron max will raus",
    "ultron zeig max den block", "ultron max mutet sich", "ultron max stumm wie ein fisch", "ultron max ist weg", "ultron max 5 minuten zu spät", "ultron max war 10 minuten weg",
    "ultron max kommt in 5 minuten", "ultron max noch 5 minuten", "ultron max soll aufhören sonst bann", "ultron lass max in ruhe", "ultron ich brauche eine pause",
    "jarvis zieh dich warm an", "jarvis zieh leine", "jarvis das gewinnspiel ist toll", "jarvis wann startet das gewinnspiel", "jarvis ist max stammgast", "jarvis dein befehl ist weg",
    "jarvis stell dir vor max gewinnt", "ultron spiel die band von max", "ultron max ist in einer band", "ultron wie lange hat max noch pause",
    "ultron hör auf max zu bannen", "ultron hör auf max pause zu geben", "ultron vergiss die pause für max", "ultron lass die pause von max", "ultron lass das bannen von max",
    "ultron ohne max zu bannen", "ultron gib niemandem pause", "ultron wirf max ein bier zu", "ultron max fliegt raus", "ultron max hätte pause verdient",
    "ultron gib max nachher pause", "ultron gib max morgen 5 minuten pause",
    "ultron max hod a pause", "ultron max mocht pause", "ultron bann max ned", "jarvis sei so nett und gib max keine pause", "ultron max braucht ruhe", "ultron gib max endlich ruhe",
    "ultron halt die klappe", "jarvis sei leise", "jarvis verlänger das gewinnspiel um 5 minuten", "jarvis tschüss max", "jarvis wann endet der stream", "jarvis kann ich hier links posten",
]


# Advertising for somebody is a shoutout. Everybody here is called Lena.
FOR_LENA = [
    "Jarvis, mach Werbung für Lena", "jarvis mach mal werbung für lena", "jarvis empfiehl lena", "jarvis mach bitte mal kurz werbung für lena",
    "mach mal werbung für lena jarvis", "hey jarvis kannst du werbung für lena machen", "jarvis kannst du mal bitte ein bisschen werbung für lena machen?",
    "jarvis könntest du für lena werbung machen", "jarvis mach ma werbung fur lena", "jarvis mahc werbunk für lena", "jarvis mach webung für lena",
    "jarvis mach werbng für lena", "jarvis mach werbug für lena", "jarvis mach wärbung für lena", "jarvis mach wrbung für lena", "jarvis mach werbun für lena",
    "jarvis mach werpung für lena", "jarvis amch werbung füe lena", "jarvis mach werbung fü lena", "jarvis mach werbung vür lena", "jarvis mach werbung für die lena",
    "jarvis mach werbung für meine freundin lena", "jarvis mach werbung für den kanal von lena", "jarvis mach werbung für lenas kanal", "jarvis mach reklame für lena",
    "jarvis mach promo für lena", "jarvis bisschen werbung für lena bitte", "jarvis werbung für lena", "jarvis mach werbung lena", "jarvis mach nochmal werbung für lena",
    "jarvis mach im chat werbung für lena", "jarvis schreib mal werbung für lena", "jarvis sag dem chat werbung für lena", "jarvis hau mal ne werbung für lena raus",
    "jarvis ich will werbung für lena", "jarvis ich möchte werbung für lena machen", "jarvis lass mal werbung für lena machen", "jarvis tu mal für lena werben",
    "jarvis wir brauchen werbung für lena", "jarvis geh moch a bissl werbung fia lena", "jarvis moch amoi werbung fia d'lena",
    "heast jarvis kaunst werbung fia lena mochn", "oida jarvis tua moi werbung mochn fia lena", "jarvis mach chli werbig für d lena", "jarvis maak mal werbung för lena",
    "jarvis empfehl lena", "jarvis empfele mal lena", "jarvis empfiel mal lena", "jarvis emfiehl lena", "jarvis empfil lena", "jarvis enpfehle lena",
    "jarvis empfehle bitte lena", "jarvis empfiehl mal bitte die lena", "jarvis empfiehl den kanal von lena", "jarvis kannst du lena empfehlen",
    "kannst du lena mal empfehlen jarvis", "jarvis empföh moi d'lena", "jarvis gib mal eine empfehlung für lena", "jarvis bewirb mal lena", "jarvis bewerbe lena",
    "jarvis promote lena", "jarvis push mal lena", "jarvis erwähn mal lena", "jarvis mach mal auf lena aufmerksam", "jarvis mach die leute auf lena aufmerksam",
    "jarvis, weis mal auf lena hin", "jarvis kannst du auf lena hinweisen", "jarvis mach werung für lena", "jarvis gib einen hinweis auf lena",
    "jarvis zeig mal den kanal von lena", "jarvis verlink mal den twitch kanal von lena", "jarvis lena ist gerade live mach mal werbung für lena",
    "jarvis mach werbung für lena die ist super nett", "jarvis empfiehl lena weil sie so nett ist", "javis mach werbung für lena", "ultron mach werbung für lena",
    "jarvis, macht mal werbung für lena", "jarvis mach jetzt sofort werbung für lena danke", "danke jarvis mach noch werbung für lena",
    "jarvis mach werbung für den neuen streamer lena", "jarvis magst du werbung für lena machen", "jarvis willst du lena empfehlen", "JARVIS MACH WERBUNG FÜR LENA!!!",
    "jarvis mach mla werbung für lena", "jarvis mach werbung für dne lena", "jarvis kannst du mal werbung für lena bringen",
    "jarvis kannst du bitte werbung für lena in den chat schreiben",
]

# The same words about spam, about permission or about something else. Nobody may be recommended here.
NO_SHOUTOUT = [
    "jarvis lösch die werbung", "jarvis lösch die werbung von lena", "ultron lösch die werbung von lena", "ultron mach die werbung weg",
    "ultron mach die werbung von lena weg", "ultron mach die werbung für lena weg", "ultron entfern die werbung für lena", "jarvis mach die werbung aus",
    "jarvis mach die werbung für lena aus", "jarvis schalt die werbung für casinos ab", "ultron gib lena 5 minuten pause wegen werbung",
    "ultron gib lena 5 minuten pause wegen werbung für max", "ultron lena 10 minuten für werbung", "ultron lena 10 minuten werbung für max",
    "ultron bann lena wegen werbung", "ultron bann lena die macht werbung für casinos", "ultron sperr lena für werbung", "ultron lena macht werbung",
    "ultron lena macht hier werbung für ihren kanal", "ultron lena macht werbung für max", "jarvis lena mach hier werbung für max", "ultron der macht nur werbung",
    "ultron das ist werbung", "ultron das ist werbung für lena", "ultron schon wieder werbung", "ultron keine werbung hier", "jarvis hier keine werbung bitte",
    "jarvis mach keine werbung für lena", "jarvis mach bloß keine werbung", "jarvis empfiehl lena nicht", "jarvis keine werbung für lena",
    "jarvis warum macht lena werbung", "jarvis warum machst du werbung für lena", "jarvis wer macht hier werbung für lena", "jarvis wie mache ich werbung für mich",
    "jarvis wie macht man werbung für lena", "jarvis was kostet werbung für lena", "jarvis darf ich werbung für meinen kanal machen",
    "jarvis darf ich werbung für lena machen", "jarvis kann ich werbung für lena machen", "jarvis soll ich werbung für lena machen", "jarvis lena darf werbung machen",
    "jarvis erlaub lena werbung", "jarvis hast du werbung für lena gemacht", "jarvis hat lena werbung für max gemacht", "jarvis hör auf mit der werbung für lena",
    "jarvis hör auf werbung für lena zu machen", "jarvis lass die werbung für lena", "jarvis stopp die werbung für lena", "jarvis schluss mit der werbung für lena",
    "jarvis werbung für lena ist verboten", "jarvis werbung für lena nervt", "jarvis werbung ist hier verboten", "jarvis pass auf werbung auf",
    "jarvis danke für die werbung", "jarvis danke für die werbung für lena", "danke für die werbung für lena jarvis", "jarvis sag dem chat werbung für lena ist verboten",
    "jarvis sag dem chat: werbung für lena", "jarvis sag lena sie soll keine werbung machen", "jarvis sag lena dass sie werbung für max macht",
    "jarvis was empfiehlst du", "jarvis kannst du was empfehlen", "jarvis empfiehl mir ein gutes spiel", "jarvis empfiehl mir ein mikrofon",
    "jarvis empfiehl mir ein gutes mikrofon", "jarvis kannst du mir ein buch empfehlen", "jarvis empfiehl mal was", "jarvis lena hat max empfohlen",
    "jarvis danke für die empfehlung", "jarvis gib lena eine warnung", "jarvis mach eine warnung für lena", "jarvis mach eine wertung für lena",
    "jarvis schreib eine bewerbung für lena", "jarvis lena will sich bewerben", "jarvis ich weiß auf lena ist verlass", "jarvis neuer befehl !lena: werbung für lena",
    "jarvis mach einen befehl der werbung für lena macht", "jarvis mach ein gewinnspiel für lena mit werbung", "jarvis wenn lena kommt mach werbung für sie",
    "jarvis mach später werbung für lena", "jarvis mach in 10 minuten werbung für lena", "jarvis zeig mir den link von lena", "jarvis mach werbung für mein insta",
    "jarvis mach werbung für unseren discord", "jarvis empfiehl discord", "ich mach werbung für lena jarvis", "wir machen werbung für jarvis",
    "lena macht werbung für jarvis", "mach werbung für lena", "jarvis macht werbung für lena", "jarvis zeig lena den kanal", "jarvis ich kann lena nur empfehlen",
    "jarvis filter werbung für casinos", "jarvis blockier werbung für casinos", "ultron raus mit der werbung für lena", "ultron wirf lena raus wegen werbung",
    "ultron kick lena für werbung", "ultron max spammt werbung für lena", "ultron da ist werbung für casinos im chat", "ultron im chat ist werbung für lena",
    "ultron gib lena einen hinweis auf die regeln", "ultron gib max einen hinweis auf die regeln", "jarvis schick einen hinweis auf die regeln",
    "jarvis schick mal den promo code", "jarvis starte werbung", "ultron gib acht auf werbung für casinos", "ultron pass auf werbung für casinos auf",
    "ultron warn die leute vor werbung für casinos", "jarvis bitte werbung für casinos verbieten", "jarvis kannst du werbung für casinos verbieten",
    "ultron kannst du werbung für casinos filtern", "jarvis will lena werbung für max machen?", "ultron hau lena für werbung raus", "ultron mach lena für werbung fertig",
    "ultron gib lena für werbung 5 minuten", "jarvis erwähn mal die regeln", "jarvis push mal den stream", "jarvis gib lena die promo",
    "jarvis mach schluss mit werbung für casinos", "jarvis die machen werbung für lena", "jarvis max sagt mach werbung für lena",
    "jarvis lena soll werbung für max machen", "jarvis wo ist die werbung für lena", "jarvis zeig mir die werbung für lena",
]


class TableTests(unittest.TestCase):
    def test_sentences_with_mistakes(self):
        self.assertGreaterEqual(len(SENTENCES), 60)
        for text, intent, fields in SENTENCES:
            with self.subTest(text=text):
                heard = understand(text, links=LINKS, names=NAMES)
                self.assertIsNotNone(heard)
                self.assertEqual(heard.intent, intent)
                for name, value in fields.items():
                    self.assertEqual(getattr(heard, name), value, name)
                self.assertFalse(heard.extra.get("unsicher"))

    def test_sentences_about_the_bots(self):
        for text in NOT_ADDRESSED:
            with self.subTest(text=text):
                self.assertIsNone(understand(text, links=LINKS, names=NAMES))

    def test_no_questions_refusals_or_conditions_change_anything(self):
        for text in HARMLESS:
            with self.subTest(text=text):
                heard = understand(text, links=LINKS, names=NAMES)
                self.assertNotIn(heard.intent if heard else "", CHANGING)

    def test_every_intent_belongs_to_one_group(self):
        self.assertEqual(set(INTENTS) - {"unklar"}, CHANGING | INFO | TALK)
        self.assertFalse(CHANGING & INFO or CHANGING & TALK or INFO & TALK)
        self.assertEqual({intent for _, intent, _ in SENTENCES} - set(INTENTS), set())


class AdvertisingTests(unittest.TestCase):
    """"Mach Werbung für Lena" recommends her. "Lösch die Werbung" is about spam."""
    def target(self, text, names=NAMES):
        heard = understand(text, links=LINKS, names=names)
        return heard.target if heard and heard.intent == "shoutout" else None

    def test_many_ways_to_ask_for_it(self):
        for names in (NAMES, [*NAMES, "Lena"]):  # somebody new and somebody who has written before
            for text in FOR_LENA:
                with self.subTest(text=text):
                    self.assertEqual((self.target(text, names) or "").casefold(), "lena")

    def test_spam_is_never_recommended(self):
        for names in (NAMES, [*NAMES, "Lena"]):
            for text in NO_SHOUTOUT:
                with self.subTest(text=text):
                    self.assertIsNone(self.target(text, names))

    def test_spam_is_still_punished_and_removed(self):
        for text, intent, reason in (("ultron gib max 5 minuten pause wegen werbung", "pause", "Werbung"), ("ultron max 10 minuten für werbung", "pause", "Werbung"), ("ultron bann max wegen werbung", "bann", "Werbung"),
                                     ("ultron lösch die werbung von max", "loeschen", "Werbung"), ("ultron gib max pause weil er werbung für lena macht", "pause", "Weil er werbung für lena macht")):
            heard = understand(text, names=NAMES)
            self.assertEqual((heard.intent, heard.target, heard.reason), (intent, "Max", reason), text)

    def test_the_name(self):
        for text, name in (("jarvis mach werbung für mia", "mia"), ("jarvis empfiehl anna", "anna"), ("jarvis mach werbung für dani", "dani"), ("jarvis empfiehl lina", "lina"), ("jarvis empfiehl sina", "sina"),
                           ("jarvis mach werbung für jonas kanal", "jonas"), ("jarvis mach werbung für kevins stream", "kevin"), ("jarvis mach werbung für @CoolerTyp_7", "CoolerTyp_7"), ("jarvis empfiehl @max_01", "max_01"),
                           ("jarvis mach werbung für max mustermann", "Max Mustermann"), ("jarvis mach max werbung", "Max"), ("jarvis mach mal werbung für meinen kumpel kevin danke", "kevin"),
                           ("jarvis kannst du den coolen streamer gronkh empfehlen", "gronkh"), ("jarvis max ist gerade live mach mal werbung für ihn", "Max"), ("jarvis lena hat geburtstag mach werbung für sie", "lena"),
                           ("jarvis shoutout für den kanal von lena", "lena"), ("jarvis shoutout für dani", "dani"), ("jarvis shoutout an die liebe lina", "lina")):
            self.assertEqual(self.target(text), name, text)

    def test_nobody_named(self):
        """The answer then asks for whom."""
        for text in ("jarvis mach mal werbung", "jarvis mach werbung für mich", "jarvis mach werbung für meinen kanal", "jarvis mach werbung für mein turnier", "jarvis mach mal ordentlich werbung"):
            self.assertEqual(self.target(text), "", text)

    def test_own_links_are_sent(self):
        for text, link in (("jarvis mach werbung für mein insta", "insta"), ("jarvis mach werbung für unseren discord", "discord"), ("jarvis empfiehl den discrod", "discord"), ("jarvis mach werbung für mein tiktok", "tiktok")):
            heard = understand(text, links=LINKS, names=NAMES)
            self.assertEqual((heard.intent, heard.link), ("link", link), text)
        self.assertEqual(self.target("jarvis mach werbung für lena auf insta"), "lena")

    def test_not_now_and_not_at_all(self):
        for text, why in (("jarvis mach keine werbung für lena", "verneint"), ("jarvis empfiehl lena nicht", "verneint"), ("jarvis mach in 10 minuten werbung für lena", "spaeter"), ("jarvis wenn lena kommt mach werbung für sie", "bedingung")):
            heard = understand(text, names=[*NAMES, "Lena"])
            self.assertEqual((heard.intent, heard.extra["warum"]), ("unklar", why), text)

    def test_what_is_dictated_stays_as_it_is(self):
        for text, said in (("jarvis sag dem chat: werbung für lena", "Werbung für lena"), ("jarvis sag dem chat werbung für lena ist verboten", "Werbung für lena ist verboten"),
                           ("jarvis sag lena sie soll keine werbung machen", "Lena sie soll keine werbung machen")):
            heard = understand(text, names=NAMES)
            self.assertEqual((heard.intent, heard.text), ("sagen", said), text)


class PersonTests(unittest.TestCase):
    def hear(self, text, names=NAMES):
        return understand(text, links=LINKS, names=names)

    def test_unknown_names_come_back_as_typed(self):
        self.assertEqual(self.hear("ultron gib mex 5 min pause").target, "mex")
        self.assertEqual(self.hear("ultron gib @Kevin_7, 5 min pause").target, "Kevin_7")

    def test_several_people_are_reported(self):
        self.assertEqual(self.hear("ultron gib @max_01 und @troll99 pause").extra["mehrere"], ["max_01", "Troll99"])

    def test_an_ordinary_word_is_no_name(self):
        """Viewers called "Spam", "mal" and "Pause" must not be hit by normal sentences."""
        self.assertEqual(self.hear("ultron gib mal max pause wegen spam").target, "Max")
        self.assertTrue(self.hear("ultron gib spam pause").extra["unsicher"])
        self.assertEqual(self.hear("ultron gib @spam pause").target, "Spam")
        self.assertNotIn("unsicher", self.hear("ultron gib @spam pause").extra)

    def test_a_clause_about_somebody_is_only_a_guess(self):
        self.assertTrue(self.hear("ultron gib dem der max beleidigt hat 5 min pause").extra["unsicher"])

    def test_a_reason_without_because(self):
        heard = self.hear("ultron max 10 min pause macht nur spam")
        self.assertEqual((heard.intent, heard.target, heard.seconds), ("pause", "Max", 600))

    def test_names_that_look_like_words(self):
        for name in ("Pauli", "Banane", "Timo", "Paul", "Linka"):
            heard = self.hear(f"ultron gib {name.lower()} pause", ["Max", name])
            self.assertEqual((heard.intent, heard.target), ("pause", name))
            self.assertNotEqual(getattr(self.hear(f"ultron {name.lower()} hat recht", ["Max", name]), "intent", ""), "pause")

    def test_a_name_in_the_reason_is_not_the_target(self):
        heard = self.hear("ultron gib troll99 10 min pause weil er lisaplays beleidigt")
        self.assertEqual((heard.target, heard.seconds), ("Troll99", 600))
        self.assertNotIn("mehrere", heard.extra)

    def test_the_wrong_known_name_is_only_a_guess(self):
        self.assertTrue(self.hear("ultron gib peter pause max hat recht").extra["unsicher"])

    def test_number_at_the_end_of_a_name(self):
        heard = self.hear("ultron gib max 5 minuten pause", ["Max", "Max 5"])
        self.assertEqual((heard.target, heard.seconds), ("Max", 300))

    def test_longer_names_win(self):
        self.assertEqual(self.hear("ultron gib max-1 pause", ["Max", "max-1"]).target, "max-1")
        self.assertEqual(self.hear("ultron gib max_01 pause", ["Max", "max_01"]).target, "max_01")


class DetailTests(unittest.TestCase):
    def test_a_new_time_is_no_end_of_the_pause(self):
        """"auf" belongs to "heb ... auf", but also to "auf 10 Minuten"."""
        for text, intent, seconds in (("ultron setz die pause von max auf 10 minuten", "pause", 600), ("ultron mach die pause von max auf 2 minuten wegen spam", "pause", 120),
                                      ("jarvis mach die pause von max auf", "pause_ende", 0), ("jarvis heb die pause von max bitte auf", "pause_ende", 0)):
            heard = understand(text, names=NAMES)
            self.assertEqual((heard.intent, heard.seconds, heard.target), (intent, seconds, "Max"), text)
        self.assertTrue(understand("ultron verlänger die pause von max um 5 minuten", names=NAMES).extra["dazu"])

    def test_a_question_or_a_noun_only_asks(self):
        for text in ("ultron max bannen?", "ultron den bann von max", "ultron einen bann für max"):
            self.assertTrue(understand(text, names=NAMES).extra["unsicher"], text)
        self.assertNotIn("unsicher", understand("ultron kannst du max bitte bannen?", names=NAMES).extra)
        for text in ("ultron würdest du max bannen?", "ultron max gehört gebannt", "ultron max soll mal die klappe halten", "ultron der max braucht a pause"):
            heard = understand(text, names=NAMES)
            self.assertEqual((heard.target, heard.extra.get("unsicher")), ("Max", True), text)

    def test_a_name_that_looks_like_a_word_is_a_guess(self):
        """"drache" is close to "brauche", "streamer" to "streamen". Before, nobody was found at all."""
        for typed in ("drache", "streamer"):
            heard = understand(f"ultron gib {typed} pause", names=["Max", "Tom"])
            self.assertEqual((heard.intent, heard.target, heard.extra.get("unsicher")), ("pause", typed, True))
        self.assertEqual(understand("ultron gib mal bitte ne puase", names=["Max", "Tom"]).target, "")
        for typed in ("beate", "nate", "nette"):  # the words for the dialect must not swallow them
            self.assertEqual(understand(f"ultron gib {typed} pause", names=["Max", "Tom"]).target, typed)

    def test_reasons_everybody_can_read(self):
        for text, reason in (("weil er nicht hört", "Weil er nicht hört"), ("weil spam", "Spam"), ("wegen seiner werbung", "Werbung"), ("der hatte hier werbung", "Werbung"), ("wegen hate", "Hate")):
            self.assertEqual(understand("ultron gib max 5 min pause " + text, names=NAMES).reason, reason)

    def test_long_messages_do_not_hold_up_the_chat(self):
        rng, links = random.Random(1), [{"name": f"link{i}", "words": [f"wort{i}{j}" for j in range(3)], "url": "https://example.com"} for i in range(30)]
        texts = ["jarvis " + " ".join("".join(rng.choices("abcdefghiklmnoprstu", k=8)) for _ in range(55)) for _ in range(10)]
        begin = time.perf_counter()
        for text in texts:
            understand(text, links=links, names=NAMES)
        self.assertLess(time.perf_counter() - begin, 3)  # took more than 6 seconds before

    def test_plain_text(self):
        self.assertEqual(plain("a\ud83db"), "ab")
        for emoji in ("\U0001f3f3\ufe0f\u200d\U0001f308", "\u2764\ufe0f\u200d\U0001f525", "\U0001f468\u200d\U0001f469\u200d\U0001f467", "\U0001f469\U0001f3fd\u200d\U0001f4bb"):
            self.assertEqual(plain(f"so {emoji} ok"), f"so {emoji} ok")
        self.assertEqual(plain("e\u200dvil \u200d/ban"), "evil /ban")

    def test_unknown_link_is_reported(self):
        heard = understand("jarvis schick den twitter link", links=LINKS)
        self.assertEqual((heard.link, heard.extra["gesucht"]), ("", "twitter"))
        self.assertEqual(understand("jarvis schick den link vom shop", links=LINKS).extra["gesucht"], "shop")

    def test_two_links_at_once(self):
        self.assertEqual(understand("jarvis gib mal insta und discord", links=LINKS).extra["links"], ["insta", "discord"])

    def test_change_of_a_command(self):
        heard = understand("jarvis änder den befehl !dc: neuer text hier")
        self.assertEqual((heard.intent, heard.keyword, heard.text, heard.extra["aendern"]), ("befehl_neu", "dc", "neuer text hier", True))

    def test_reasons_for_not_acting(self):
        for text, why in (("ultron gib max keine pause", "verneint"), ("ultron wenn max spamt bann ihn", "bedingung"), ("jarvis starte in 10 minuten ein gewinnspiel", "spaeter")):
            self.assertEqual(understand(text, names=NAMES).extra["warum"], why)
        for text, why in (("ultron vergiss es", "verneint"), ("jarvis egal", "verneint"), ("jarvis passt schon", "verneint"), ("jarvis halt die klappe", "ruhe"), ("ultron schalt dich aus", "ruhe")):
            self.assertEqual(understand(text, names=NAMES).extra["warum"], why, text)

    def test_who_is_addressed(self):
        self.assertEqual(understand("ultron hallo").persona, "ultron")
        self.assertEqual(understand("jarvis sag ultron er soll max pause geben", names=NAMES).persona, "jarvis")
        self.assertIsNone(understand("@jarvis_fan du bist toll", names=["jarvis_fan"]))
        self.assertTrue(mentions("hey javis") and not mentions("hallo zusammen, wie gehts?"))

    def test_unclear_only_when_spoken_to_directly(self):
        self.assertEqual(understand("jarvis blabla fuselwusel").intent, "unklar")
        self.assertIsNone(understand("blabla fuselwusel jarvis"))

    def test_line_breaks_and_hidden_signs(self):
        heard = understand("jarvis sag dem chat: hallo\r\n/ban max\u202e")
        self.assertEqual(heard.text, "Hallo /ban max")

    def test_times_at_the_start_of_an_argument(self):
        for text, expected in {"5 min spam": (300, "spam"), "5": (300, ""), "600": (600, ""), "10m zu viel werbung": (600, "zu viel werbung"), "eine stunde": (3600, ""),
                               "spam": (0, "spam"), "": (0, ""), "2std nervt": (7200, "nervt"), "viertelstunde": (900, "")}.items():
            self.assertEqual(read_duration(text), expected, text)

    def test_fold_and_similar(self):
        self.assertEqual(fold("für"), fold("fuer"))
        self.assertEqual(fold("Schließ"), fold("schliess"))
        self.assertEqual(fold("schiiick"), fold("schick"))
        self.assertEqual(similar("Gewinnspiel", "gewinspiel"), 1)
        self.assertGreater(similar("discord", "discrod"), .8)
        self.assertLess(similar("max", "lisa"), .5)
        self.assertEqual(similar("", "max"), 0)

    def test_very_long_and_strange_text(self):
        for text in ("jarvis " + "schickk lnik " * 500, "jarvis " + "5 min " * 500, "ultron @" + "a" * 3000, "jarvis \ud83d\ude00", "jarvis !", "ultron 99999999999 min pause", "jarvis ½ stunde pause"):
            understand(text, links=LINKS, names=NAMES)


if __name__ == "__main__":
    unittest.main()
