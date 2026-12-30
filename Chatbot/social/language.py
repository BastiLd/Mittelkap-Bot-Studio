"""Understands requests such as "jarvis schik ma bite kurz mein linkk rein".

Plain rules: no network, no AI, no database. Every word is compared with a small
dictionary that tolerates typing mistakes. Words that can hurt somebody (ban, block, kick)
must be written correctly, and this module never decides who is meant for sure: it
returns the name as typed, engine.py compares it with the people in the chat.
"""
from __future__ import annotations

import math
import re
import unicodedata
from dataclasses import dataclass
from functools import lru_cache

from .core import Heard

INTENTS = {
    "link": "Einen Link schicken", "links": "Alle Links nennen",
    "gewinnspiel_start": "Gewinnspiel starten", "gewinnspiel_ende": "Gewinnspiel beenden und auslosen",
    "gewinnspiel_neu": "Noch einmal ziehen", "gewinnspiel_abbruch": "Gewinnspiel ohne Gewinner abbrechen",
    "gewinnspiel_stand": "Wie das Gewinnspiel steht",
    "pause": "Pause geben (Timeout)", "pause_ende": "Pause aufheben", "bann": "Jemanden bannen", "entbannen": "Bann aufheben",
    "loeschen": "Letzte Nachricht einer Person entfernen", "shoutout": "Auf einen anderen Kanal hinweisen",
    "erlauben": "Einen Link erlauben", "sagen": "Etwas in den Chat schreiben",
    "befehl_neu": "Befehl anlegen oder ändern", "befehl_weg": "Befehl löschen", "befehle": "Alle Befehle nennen",
    "laufzeit": "Wie lange der Stream läuft", "titel": "Titel des Streams", "spiel": "Aktuelles Spiel", "zuschauer": "Zuschauerzahl",
    "stammgast": "Zum Stammgast machen", "stammgast_weg": "Kein Stammgast mehr",
    "hallo": "Begrüßung", "danke": "Dank", "wer_bist_du": "Wer der Bot ist", "was_kannst_du": "Was der Bot kann", "witz": "Einen Witz erzählen",
    "unklar": "Angesprochen, aber nicht verstanden",
}
# Changes something in the chat or in the settings: only for people who may give orders.
CHANGING = frozenset({"gewinnspiel_start", "gewinnspiel_ende", "gewinnspiel_neu", "gewinnspiel_abbruch", "pause", "pause_ende", "bann",
                      "entbannen", "loeschen", "shoutout", "erlauben", "sagen", "befehl_neu", "befehl_weg", "stammgast", "stammgast_weg"})
TALK = frozenset({"hallo", "danke", "wer_bist_du", "was_kannst_du", "witz"})
INFO = frozenset(INTENTS) - CHANGING - TALK - {"unklar"}


# --- comparing words ------------------------------------------------------------------
@lru_cache(maxsize=20000)
def fold(text):
    """Same result for "Schließ", "schliess" and "schlies", for "für", "fuer" and "fur"."""
    text = unicodedata.normalize("NFKD", str(text).casefold())
    text = "".join(c for c in text if not unicodedata.combining(c)).casefold()
    text = re.sub(r"(?<=[aou])e", "", text).replace("ck", "k")
    return re.sub(r"([^\W\d_])\1+", r"\1", text)


@lru_cache(maxsize=50000)
def distance(a, b):
    """Edits between two words; two swapped neighbours count as one edit."""
    before, last = None, list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        row = [i]
        for j, y in enumerate(b, 1):
            cost = min(last[j] + 1, row[j - 1] + 1, last[j - 1] + (x != y))
            if before and i > 1 and j > 1 and x == b[j - 2] and a[i - 2] == y:
                cost = min(cost, before[j - 2] + 1)
            row.append(cost)
        before, last = last, row
    return last[-1]


def similar(a, b):
    """0 = nothing in common, 1 = the same word apart from umlauts, case and doubled letters."""
    a, b = fold(a), fold(b)
    if not a or not b:
        return 0.0
    return 1 - distance(a, b) / max(len(a), len(b))


def _near(a, b, least):
    """1 - distance / length, or 0 if that cannot reach `least`.

    One edit changes at most two different letters. This skips the slow comparison for almost every
    word; otherwise one long message full of invented words would hold up the whole chat.
    """
    size = max(len(a), len(b))
    edits = int(size * (1 - least) + 1e-9)
    if abs(len(a) - len(b)) > edits or len(set(a) ^ set(b)) > 2 * edits:
        return 0.0
    return 1 - distance(a, b) / size


# --- dictionary -----------------------------------------------------------------------
_WORDS = {
    "FUELL": """mal ma bitte bidde bittee büdde plz pls please kurz kurtz doch jetzt jetz jez gerade grad eben einfach schnell sofort einmal ein eine einen
        einem einer eines nen nem ner ne n der die das dem den des da dein deine deinen deinem deiner mein meine meinen meiner meinem unser unsere
        unseren unserem ich du er sie es wir ihr ihm ihn ihnen uns euch mich mir dir dich sich und oder auch noch schon hier dort hin so ja jo ok okay
        oke im in ins an am auf aus bei zu zum zur von vom mit für fuhr über um wieder wider gerne gern halt eh ey hey digga bro man leute chat alle allen
        jemand kannst könntest kanst kannste würdest magst willst möchte möchtest will kann soll sollst sollte muss musst lass lasst vielleicht wo wie
        was wer wann welche welches welcher welchen gibt gibts ist sind bin bist hat hast haben habe hab wird werden wurde war heute dann nun bisschen
        sozusagen viel viele vielen lange lang seit einen eigenen mein reicht genau richtig nur dass das jungs freunde person typ typen user nutzer
        zuschauerin bekommt kriegt bekommen kriegen verdient braucht brauche brauch brauchen verpass verpasse los also danach ganz ganzen wäre geht
        weiter allgemein stream live twitch youtube zusammen erzähl erzähle erzählen klein kleine kleinen kleiner kurze kurzen
        guten gute guter gutes guden mei dei mien dien meien deien klar
        selbst selber aufhören hör hört aufhört erlaubst""",
    "LINK": "link linkk lnk lik url verlinkung einladung invite einladungslink linkchen lnks",
    "LINKS": "links linkliste",
    "SENDEN": """schick schicke schicken schickst schicks shick schik senden send sende sendest post poste posten postest rein reinschicken reinposten
        reinstellen rausschicken gib gieb gip geb gebe geben gebt zeig zeige zeigen teil teile teilen hau pack droppe drop verlinke verlinken""",
    "SPIEL_GEWINN": "gewinnspiel gewinnspiele gewinspiel giveaway giveaways verlosung verlosungen verlose verlosen verlos tombola gewinnspielchen",
    "GEWINNER": "gewinner gewinnerin gewinnern sieger siegerin",
    "ZIEHEN": "zieh ziehe ziehen ziehung ziehst zih zie auslosen losen auslosung lose",
    "START": "starte start starten startest starte mach mache machen machst beginn beginne beginnen eröffne erstell erstelle erstellen los anfangen",
    "ENDE": "beende beenden beendet ende endet stopp stop stoppe stoppen schluss vorbei fertig schließ schließe schließen",
    "ABBRUCH": "abbrechen abbruch brich brech breche cancel canceln",
    "WEG": "weg lösch lösche löschen lösch entfern entferne entfernen delete weck wegmachen wegnehmen",
    "NOCHMAL": "nochmal nochmals nochma nomal erneut neu neue neuer neuen neues andere anderen anderer reroll redraw",
    "STAND": "stand status zwischenstand teilnehmer teilnehmen mitmachen machen gewonnen",
    "PAUSE": """pause pausen pausiere pausier pausieren timeout timeouten timeoute timout timeouts taimaut teimaut taimout pasue paues auszeit stumm stummschalten
        stummen mute muten mutet""",
    "SPERREN": "sperr sperre sperren sperrung",
    "RAUS": "kick kicke kicken rauswerfen rauswurf rausschmeißen raus wirf werf schmeiß schmeiss",
    "BANN": "ban bann banne bannen bane permaban verbann verbanne verbannen blockier blockiere blockieren block blocke blocken",
    "GEBANNT": "gebannt gesperrt getimeoutet gemutet pausiert geblockt blockiert gekickt",
    "ENTBANNEN": "entbann entbanne entbannen entbannt unban unbanne unbannen entsperr entsperre entsperren entblocken entblocke",
    "PAUSE_WEG": "untimeout untimeouten enttimeouten entmute entmuten unmute unmuten entpausiere entpausieren entpause entstummen freischalten freigeben",
    "AUFHEBEN": "heb hebe heben hebt heeb aufheben aufhebe aufgehoben lös löse lösen auflösen rückgängig zurücknehmen",
    "NIMM": "nimm nehm nehme nehmen nimmst hol hole zurück",
    "SCHREIBEN": "schreiben mitschreiben reden mitreden chatten sprechen teilnehmen tippen",
    "NACHRICHT": "nachricht nachrichten message kommentar kommentare spruch letzte letzten letzter",
    "SHOUTOUT": "shoutout shoutouts shout",
    "ERLAUBEN": "erlaub erlaube erlauben permit erlaubnis genehmige",
    "DARF": "darf dürfen darfst",
    "SAGEN": "sag sage sagen sagst schreib schreibe schreibst verkünde verkünden verkuend",
    "BEFEHL": "befehl befehle befehlen kommando kommandos command commands befel behfel",
    "NEU": "neu neue neuer neuen neues hinzu hinzufügen füg füge anlegen leg lege erstell erstelle erstellen mach mache",
    "AENDERN": "änder ändere ändern ändert bearbeite bearbeiten",
    "LAUFZEIT": "uptime laufzeit streamzeit",
    "LAEUFT": "läuft laufen lief streamst streamt streamen online on",
    "TITEL": "titel title streamtitel überschrift thema",
    "SPIEL": "spiel game spielst spielt spielen gespielt zockt zockst zocken gezockt spielname",
    "ZUSCHAUER": "zuschauer viewer viewers zuschauerzahl zuschauern schauen gucken schaun zusehen zugucken",
    "STAMMGAST": "stammgast stammgäste stammzuschauer stammi stammgastes",
    "HALLO": "hallo hi hallöchen hallole moin servus grüß grüße gruß tach yo huhu hello",
    "TAGESZEIT": "tag morgen abend nacht",
    "DANKE": "danke dank dankeschön dankee merci thx thanks danköö",
    "HILFE": "hilfe help hilf helfen hilfst",
    "KOENNEN": "kannst könnt",
    "WITZ": "witz witze wiz witzig witzt joke jokes lustiges",
    "NEGATION": "nicht nich nischt nie niemals kein keine keinen keiner keinem niemand niemanden niemandem net ned nit",
    "FRAGE": "warum wieso weshalb",
    "WENN": "wenn falls sobald sonst",
    "SPAETER": "gleich später nachher morgen bald",
    "IMMER": "immer permanent dauerhaft perma lebenslang ewig endgültig",
    "GRUND": "wegen weil grund begründung wegn weill wgn",
    "PREIS": "preis gewinn gewinnen hauptpreis",
    "STICHWORT": "stichwort keyword codewort schlüsselwort kennwort wort",
    "GUT": "super toll klasse prima stark cool nice geil brav top gut",
}
_REASON_LABELS = {fold(w): w[:1].upper() + w[1:] for w in """spam spammen spamt spammt gespamme beleidigung beleidigungen beleidigen beleidigt werbung eigenwerbung toxic toxisch caps trollen
    trollt hate hass spoiler spoilert nervt nerven mobbing rassismus provokation provoziert flamen flaming schimpfwörter schimpfen""".split()}
_REASONS = frozenset(_REASON_LABELS)
_ONLY_EXACT = {"hate": "hate", "has": "hass"}  # "hatte" and "hätte" look the same after fold(), but are no reason
# These words can hurt somebody. A typing mistake is never turned into one of them.
_STRICT = {"BANN", "GEBANNT", "RAUS", "SPERREN"}
# Only exactly like this: compared with typing mistakes they would swallow short names such as "Nate" or "Beate".
_EXACT_WORDS = {
    "FUELL": """a ana oida oide heast hearst geh gell gö nette netter nettes netten stell stelle steh bissl bisserl gschwind schnö umi auffi obi rüber hoit
        fia beim mim aufn ausm sei vor ruhe verlänger verlängere verlängern verlängert verkürz verkürze verkürzen""",
    "SENDEN": "gibst gimma gebts schmeiß ballern baller",
    "GUT": "beste bester besten legende ehrenmann leiwand liab süß",
    "HALLO": "griaß grias grüezi",
}
_GROUPS = {name: frozenset(fold(w) for w in f"{words} {_EXACT_WORDS.get(name, '')}".split()) for name, words in _WORDS.items()}
# Dialect (mostly Austrian) and very short forms -> the word the rules below look for.
_DIALECT = {fold(a): fold(b) for a, b in (pair.split("=") for pair in """is=ist san=sind hod=hat hot=hat hob=hab host=hast wos=was i=ich mia=wir wü=will wui=will mog=mag
    moch=mach mocht=macht mochn=machen mochst=machst kaunst=kannst konnst=kannst derf=darf derfst=darfst nua=nur eini=rein aussi=raus ausse=raus schreim=schreiben scho=schon amoi=einmal amol=einmal
    heit=heute hiaz=jetzt jetza=jetzt glei=gleich eam=ihm des=das dös=das leit=leute leut=leute do=da weida=weiter wieda=wieder wida=wieder zwa=zwei zwoa=zwei dreie=drei viere=vier
    fünfe=fünf sechse=sechs siebene=sieben ochte=acht zehne=zehn hoibe=halbe hoiwe=halbe""".split())}
_DICTIONARY = frozenset().union(*_GROUPS.values())
_FUZZY = tuple((w, frozenset(w)) for w in dict.fromkeys(fold(w) for name, words in _WORDS.items() if name not in _STRICT for w in words.split())
               if len(w) >= 4 and w not in {"pasu", "paus"} and w not in _GROUPS["BANN"] | _GROUPS["RAUS"] | _GROUPS["SPERREN"] | _GROUPS["GEBANNT"])
# "Max macht gleich Pause" tells something. Only a clear order such as "gib" makes it a request.
_TELLING = frozenset(fold(w) for w in """macht machen mache braucht brauche spielt spielen will ist sind war hat hatte haben sagt kommt geht nach seit spät fliegt selbst sich findet mag zeig zeige
    ich wir uns wie gleich weiß kommen kam ging mutet schläft kennt""".split())
_ORDERING = frozenset(fold(w) for w in "gib gieb gip geb gebe geben verpass verpasse setz setze kannst kanst könntest würdest".split())
_REMOVE = frozenset(fold(w) for w in "lösch lösche löschen entfern entferne entfernen delete".split())
# Often written as two words.
_JOINED = tuple(fold(w) for w in ("gewinnspiel", "giveaway", "timeout", "untimeout", "stammgast", "nochmal", "shoutout", "uptime", "dankeschön", "stichwort"))

# --- "mach Werbung für Lena" --------------------------------------------------------------
# Advertising for somebody is a shoutout. The same word is also the most common reason for a pause ("wegen Werbung") and
# something to delete, so it only counts if somebody orders it and says for whom. All words here look like fold() leaves them.
_ADVERTISING = {"promo": "nomen", "werben": "nomen", "wirb": "nomen", "werbe": "nomen", "schleichwerbung": "nomen", "werwung": "nomen", "werung": "nomen", "weawung": "nomen", "werbig": "nomen",
                "promote": "tun", "promoten": "tun", "push": "tun", "pushe": "tun", "pushen": "tun", "pusch": "tun", "pusche": "tun", "puschen": "tun",
                "hinweis": "auf", "hinweisen": "auf", "hinzuweisen": "auf", "verweis": "auf", "verweise": "auf", "weis": "auf", "weise": "auf"}
_ADVERTISING_LIKE = (("werbung", "nomen", .7), ("reklame", "nomen", .8), ("promotion", "nomen", .8), ("empfehlung", "nomen", .85), ("aufmerksam", "auf", .8),
                     *((word, "tun", .75) for word in "empfiehl empfehl empfehle empfehlen empfiel empfil empfeh".split()),
                     *((word, "tun", .85) for word in "bewirb bewerb bewirbe bewerbe bewerben erwahne erwahnen".split()))
_NO_ADVERTISING = {"bewerbung", "hebung", "farbung", "wolbung", "bewerte", "bewerten", "empfohlen", "bewegen", "erwarten"}
_FOR = {"fur", "fia", "fua", "fuar", "foar", "for", "vur", "fir", "furn", "fian", "firn", "furs", "fu", "fr"}  # "vor" and "für" with every accent and slip
# Stands around a name, but is none: "für den Kanal von meiner lieben Freundin Lena".
_AROUND_NAMES = {fold(w) for w in """kanal kanals channel channels twitchkanal twitchchannel youtubekanal account profil seite videos video streams streamer streamerin stremer creator
    freund freundin freunde kumpel kumpels kumpeline kollege kollegin kollegen hawara haberer spezl homie bruder schwester cousin cousine mitspieler mitspielerin partner partnerin nachbar mod moderator moderatorin
    super tolle tollen toller coole coolen cooler liebe lieben lieber beste besten netten geile geilen süße süßen kleinen großen unsre unsren meinn de di dea dn d s moi mol moal amoi amol halt eben jo gell""".split()}
_NOBODY = {fold(w) for w in "was etwas welche welches welchen musik lied song film serie buch essen".split()}  # "empfiehl mir ein Buch"
_SOMEBODY = {fold(w) for w in "mich mir dich dir uns euch ihn ihm ihr sie sich ihre ihren ihrem ihrer sein seine seinen seinem seiner eure euren alle allen jeden jemand jemanden niemand wen andere anderen".split()}
_STOPS_NAME = {fold(w) for w in "und oder aber damit weil wenn falls sonst obwohl bevor was etwas".split()} | _SOMEBODY
_SHORT_SLIPS = {"".join(sorted(w)) for w in "mal die den der das dem und mir".split()}  # "mla", "dne"
_ORDERS = {fold(w) for w in """mach mache machst moch mochst mak moak mochts tu tua tue dua gib gebt geb gebe gieb gip schalt schalte starte start hau bring schick schicke poste post schreib schreibe sag sage
    kannst kanst kannste könntest könnt könnten könntet können würdest magst willst sollst solltest lass lasst bitte bidde brauche brauch brauchen möchte will hätte wollen""".split()}
_DOES = {fold(w) for w in "mach mache machst moch mochst mak moak mochts macht tu tua tue dua".split()}
_ORDERS_AFTER = {fold(w) for w in "machen mochn mocha tun schalten starten bringen bitte bidde pls plz".split()}
_TOLD = {fold(w) for w in """macht hat hatte hatten haben hast habe hab ist war waren sind wurde wurden wird gibt kommt kam nervt postet schickt spammt schreibt gemacht gesehen sagt meint
    verboten erlaubt stört geht zu fürs empfiehlt redet""".split()}
# "für mein Turnier", "auf die Regeln": a thing and nobody's name. "für die Lena" is fine, half the country speaks like that.
_THINGS_AFTER = {fold(w) for w in "das ein eine einen einem einer mein meine meinen meinem meiner dein deine deinen unser unsere unseren unserem unserer dieses diese diesen".split()}
_BEFORE_COMPLAINTS = {fold(w) for w in "auf vor gegen mit ohne von für über bei gegn wegen".split()}
_WISHED = {fold(w) for w in "will möchte hätte wollen brauche brauch".split()}
_ALMOST = tuple(fold(w) for w in "nicht keine später nervt verboten".split())  # "Empfiehl Lena ncht": with a slip in the word that turns everything around
_ABOUT_CHANNELS = {"kanal", "chanel", "twitchkanal", "twitchchanel", "youtubekanal"}
# "Jonas Kanal" belongs to Jonas, "Lenas Kanal" to Lena.
_OWNED = {fold(w) for w in "kanal kanals channel channels stream streams twitch twitchkanal youtube insta instagram tiktok video videos clip clips seite account profil".split()}
_ENDS_WITH_S = {fold(w) for w in "jonas lukas lucas tobias thomas andreas markus marcus nils niklas elias matthias jens hans klaus lars chris marius julius linus luis louis dennis iris doris agnes ines silas".split()}


@lru_cache(maxsize=5000)
def _advertises(key):
    """ "nomen" (needs "für"), "auf" (needs "auf"), "tun" (the person follows directly) or "". """
    if key in _ADVERTISING:
        return _ADVERTISING[key]
    if len(key) < 5 or key in _NO_ADVERTISING or key in _DICTIONARY:
        return ""
    if _near(key, "bewerbung", .75) >= max(.75, _near(key, "werbung", .7)):
        return ""
    word, kind = next(((word, kind) for word, kind, least in _ADVERTISING_LIKE if _near(key, word, least) >= least), ("", ""))
    # "Warnung", "Wertung" and "Wirkung" are as close as real typing mistakes. Only the b in the middle tells them apart.
    return "" if word == "werbung" and not {"b", "p"} & set(key[1:]) else kind


def _orders(word):
    """Tells us to do something, also as "mahc", "mch" or "annst". "Macht" tells what somebody else does."""
    key = word.key
    if word.kind != "wort" or key in _ORDERS:
        return key in _ORDERS
    if key in _TOLD or key in {"machen", "nach"}:
        return False
    return word.word in _ORDERS or key not in _DICTIONARY and (len(key) < 5 and _near(key, "mach", .75) >= .75 or _near(key, "kanst", .8) >= .8)


@lru_cache(maxsize=20000)
def _meaning(key):
    """The dictionary word behind a typed word, or ""."""
    if key in _DICTIONARY:
        return key
    if len(key) < 4 or not key.isalpha():
        return ""
    best, found, letters = 9.0, "", set(key)
    for word, own in _FUZZY:
        allowed = 1 if len(word) <= 6 else 2
        if abs(len(word) - len(key)) > allowed or len(letters ^ own) > 2 * allowed or (len(word) <= 5 and key[0] != word[0] and key[:2] != word[1::-1]):
            continue
        edits = distance(key, word)
        if edits <= allowed:
            rank = edits + (0 if key[0] == word[0] else 0.3) + (0 if len(key) == len(word) else 0.1)
            if rank < best:
                best, found = rank, word
    return found


# --- words with their place in the text --------------------------------------------------
@dataclass(slots=True)
class _Word:
    raw: str
    start: int
    end: int
    kind: str            # wort | at (@name) | name (known viewer) | befehl (!name) | url
    key: str = ""
    word: str = ""       # what the dictionary makes of it
    name: str = ""       # known viewer with exactly this name
    used: str = ""       # dauer | grund | gewinner | stichwort | link

    def is_(self, *groups):
        return any(self.word in _GROUPS[g] for g in groups)


_TOKEN = re.compile(r"(?P<url>https?://\S+|www\.\S+)|@(?P<at>\w[\w.\-]*)|(?<![\w!])!\s?(?P<befehl>\w[\w-]*)|(?P<zahl>\d+[.,]\d+)|(?P<wort>\w+)")


# Between two emoji the joiner makes one picture (family, rainbow flag); anywhere else it only hides something.
_LONELY_JOINER = re.compile("(?<![\u2190-\u2bff\ufe0f\U0001f000-\U0001faff])\u200d|\u200d(?![\u2190-\u2bff\U0001f000-\U0001faff])")


def plain(text, limit=600):
    """One line without control characters. A line break could smuggle a second message."""
    text = str(text).encode("utf-8", "ignore").decode("utf-8")  # Half an emoji cannot be stored.
    text = "".join(" " if unicodedata.category(c) in {"Cc", "Zl", "Zp"} else c for c in unicodedata.normalize("NFC", text))
    text = _LONELY_JOINER.sub("", re.sub(r"[\u200b\u200c\u200e\u200f\u202a-\u202e\u2060-\u2069\ufeff]", "", text))
    return re.sub(r"[ \t]+", " ", text).strip()[:limit]


def _known(text, names):
    """Exact viewer names in the text, longest first, also names with spaces."""
    low, spans = text.lower(), []
    if len(low) != len(text):
        low = text
    for name in sorted({str(n).lstrip("@").strip() for n in names if n}, key=len, reverse=True):
        needle = name.lower()
        if not needle or needle not in low or _persona(fold(needle)):
            continue
        parts = [fold(p) for p in re.findall(r"\w+", needle)]
        for match in re.finditer(rf"(?<![\w@])(?<!\w[-.])@?{re.escape(needle)}(?!\w)(?![-.]\w)", low):
            start, end, at = match.start(), match.end(), match.group().startswith("@")
            if any(start < e and end > s for s, e, _ in spans):
                continue
            # "Max 5 Minuten": the number belongs to the time, not to somebody called "Max 5".
            if re.search(r"\s\d+$", needle) and re.match(r"\s*[a-z]+", low[end:]) and _unit(fold(re.match(r"\s*([a-z]+)", low[end:]).group(1)), True):
                continue
            # Somebody called "mal" or "Pause": only with @, otherwise it is an ordinary word.
            if not at and all(p in _DICTIONARY or p in _REASONS or _number(p) is not None for p in parts):
                continue
            spans.append((start, end, name))
    return sorted(spans)


def _words(text, names=()):
    result, place = [], 0
    spans = _known(text, names)
    weak = {str(n).lstrip("@").casefold(): str(n).lstrip("@") for n in names if n}
    for start, end, name in [*spans, (len(text), len(text), "")]:
        for m in _TOKEN.finditer(text[:start], place):
            kind = m.lastgroup
            raw = m.group(kind)
            if kind == "at":
                raw = raw.rstrip(".-")
            key = fold(raw) if kind in {"wort", "zahl"} else raw.casefold()
            word = _Word(raw, m.start(), m.start() + 1 + len(raw) if kind == "at" else m.end(), "wort" if kind == "zahl" else kind, key)
            if kind == "wort":
                word.key = _DIALECT.get(key, key)
                # "nett" and "net" (not) look the same after fold(), but "sei so nett" is no refusal.
                word.word = "mal" if raw.casefold().startswith("nett") else _meaning(word.key)
            if kind in {"wort", "at"}:
                word.name = weak.get(raw.casefold(), "")
            result.append(word)
        if name:
            result.append(_Word(text[start:end].lstrip("@"), start, end, "at" if text[start] == "@" else "name", name.casefold(), "", name))
        place = end
    joined, skip = [], False
    for i, word in enumerate(result):
        if skip:
            skip = False
            continue
        follower = result[i + 1] if i + 1 < len(result) else None
        if follower and word.kind == follower.kind == "wort" and len(word.key) > 1 and len(follower.key) > 1 and text[word.end:follower.start] in {" ", "-"}:
            both = fold(word.key + follower.key)
            hit = next((j for j in _JOINED if both == j or (len(j) >= 8 and abs(len(j) - len(both)) < 2 and distance(both, j) == 1)), "")
            if hit and word.key not in _GROUPS["SPIEL_GEWINN"] and follower.key not in _GROUPS["SPIEL_GEWINN"]:
                joined.append(_Word(text[word.start:follower.end], word.start, follower.end, "wort", hit, hit))
                skip = True
                continue
        joined.append(word)
    return joined


# --- numbers and durations ---------------------------------------------------------------
_NUMBERS = {fold(k): v for k, v in {
    "ein": 1, "eine": 1, "einen": 1, "einer": 1, "einem": 1, "ne": 1, "nen": 1, "ner": 1, "n": 1, "a": 1, "an": 1, "eins": 1, "zwei": 2, "zwo": 2, "drei": 3, "vier": 4,
    "fünf": 5, "sechs": 6, "sieben": 7, "acht": 8, "neun": 9, "zehn": 10, "elf": 11, "zwölf": 12, "dreizehn": 13, "vierzehn": 14, "fünfzehn": 15,
    "sechzehn": 16, "siebzehn": 17, "achtzehn": 18, "neunzehn": 19, "zwanzig": 20, "fünfundzwanzig": 25, "dreißig": 30, "vierzig": 40,
    "fünfundvierzig": 45, "fünfzig": 50, "sechzig": 60, "neunzig": 90, "hundert": 100, "halbe": .5, "halben": .5, "halb": .5, "viertel": .25,
    "dreiviertel": .75, "anderthalb": 1.5, "eineinhalb": 1.5, "einundhalb": 1.5, "zweieinhalb": 2.5, "dreieinhalb": 3.5, "paar": 5}.items()}
_ARTICLES = {fold(w) for w in ("ein", "eine", "einen", "einer", "ne", "nen", "ner", "n", "a", "für", "die", "der")}
_UNIT_WORDS = {"s": 1, "sek": 1, "seks": 1, "sec": 1, "secs": 1, "sekunde": 1, "sekunden": 1, "m": 60, "min": 60, "mins": 60, "minute": 60, "minuten": 60,
               "h": 3600, "std": 3600, "stdn": 3600, "stunde": 3600, "stunden": 3600, "d": 86400, "tag": 86400, "tage": 86400, "tagen": 86400,
               "woche": 604800, "wochen": 604800}
_COMPOUND = {"viertelstunde": 900, "halbestunde": 1800, "dreiviertelstunde": 2700}


def _number(key, loose=False):
    if re.fullmatch(r"\d{1,6}([.,]\d+)?", key):
        return float(key.replace(",", "."))
    if key in _NUMBERS:
        return _NUMBERS[key]
    if loose and len(key) >= 4 and key.isalpha():
        best = max(_NUMBERS, key=lambda n: (_near(key, n, .7), n))
        if len(best) >= 4 and _near(key, best, .7) >= .7:
            return _NUMBERS[best]
    return None


def _unit(key, loose=False):
    if key in _UNIT_WORDS:
        return _UNIT_WORDS[key]
    for start, size in (("minut", 60), ("sekund", 1), ("stund", 3600)):
        if key.startswith(start):
            return size
    if loose and len(key) >= 4 and key.isalpha():
        best = max(("minuten", "minute", "sekunden", "sekunde", "stunden", "stunde"), key=lambda u: _near(key, u, .7))
        if _near(key, best, .7) >= .7:
            return _UNIT_WORDS[best]
    return 0


def _glued(raw):
    """5min, 10m, 1h30, 2std"""
    match = re.fullmatch(r"(\d{1,6})([a-zäöü]+)(\d{1,2})?(m|min)?", raw.casefold())
    size = _unit(fold(match.group(2))) if match else 0
    if not size:
        return 0
    return int(match.group(1)) * size + (int(match.group(3)) * 60 if match.group(3) and size == 3600 else 0)


def _durations(words):
    """Every time in the text: (seconds, first word, word after it, preceded by "in")."""
    found, i = [], 0
    while i < len(words):
        begin, seconds, next_ = i, 0.0, i
        if words[i].kind == "wort":
            size = _glued(words[i].raw) or _COMPOUND.get(words[i].key) or next((v for k, v in _COMPOUND.items() if len(words[i].key) > 9 and distance(words[i].key, k) <= 2), 0)
            if size:
                seconds, next_ = size, i + 1
            elif i + 1 < len(words) and words[i + 1].kind == "wort":
                size = _unit(words[i + 1].key, True)
                amount = _number(words[i].key, True) if size else None
                if amount is not None:
                    seconds, next_ = amount * size, i + 2
        if not seconds:
            i += 1
            continue
        while begin and words[begin - 1].kind == "wort" and words[begin - 1].key in _ARTICLES:
            begin -= 1
        later = begin > 0 and words[begin - 1].key == "in"
        if found and not later and (found[-1][2] == begin or (found[-1][2] == begin - 1 and words[begin - 1].key == "und")):
            found[-1] = (found[-1][0] + seconds, found[-1][1], next_, found[-1][3])
        else:
            found.append((seconds, begin, next_, later))
        i = next_
    return [(max(1, math.ceil(s - 1e-6)), a, b, c) for s, a, b, c in found]


def bare_duration(number):
    """A number without a unit: up to 60 are minutes, above that seconds as in Twitch's own command."""
    return int(number * 60 if number <= 60 else number)


def read_duration(text):
    """For "!pause name 5 min spam": the time at the beginning and the rest. (0, text) without a time."""
    text = plain(text)
    words = _words(text)
    for seconds, begin, end, _ in _durations(words)[:1]:
        if begin == 0:
            return seconds, text[words[end - 1].end:].strip(" ,:-")
    if words and re.fullmatch(r"\d{1,7}", words[0].raw):
        return bare_duration(int(words[0].raw)), text[words[0].end:].strip(" ,:-")
    return 0, text


# --- who is addressed --------------------------------------------------------------------
_NICKNAMES = {"jarv": "jarvis", "jarvisbot": "jarvis", "altorn": "ultron", "alltron": "ultron", "ultronbot": "ultron", "oltorn": "ultron", "ultrn": "ultron"}
_OPENERS = {fold(w) for w in """hey hei hi hallo hallöchen hallole ey eh yo jo ja ok okay oke also so ähm äh hm na moin servus bitte du lieber liebe guten gute guden morgen abend tag nacht
    danke dankeschön dank vielen thx und jetzt huhu hello mein sorry bitteschön super
    oida oide heast hearst geh gemma alter alta digga diga bro bruder leute mann man komm los schau pass auf servas griaß grias grüß gruß grüezi dich di gott he""".split()}
_BYE = {fold(w) for w in "tschüss tschüssi tschau ciao bye baba pfiati pfiat pfüat tschö bis bald dann später".split()}
_GREETS = {fold(w) for w in "hallo hi hey hallöchen moin servus servas huhu hello morgen abend danke nacht griaß grias grüß".split()}
_TRAILERS = {fold(w) for w in "bitte bidde danke mal ma pls plz please jetzt ok okay ja schnell kurz du dankeschön büdde oida oide alter digga bro heast".split()}
_TALKS_ABOUT = {fold(w) for w in """ist hat war wird sagt meint macht findet nervt wurde wäre hätte sind haben waren hatte funktioniert antwortet reagiert schreibt spinnt bannt
    löscht heißt spricht schickt postet gibt kommt läuft lag timeoutet fehlt weiß wirkt klingt sieht""".split()}
_NOT_ADDRESSED_AFTER = {fold(w) for w in """von mit für über und oder als wie der den dem die das bei an ist ohne mag finde find liebe lieb hat war ein kein dieser diesen unser unseren mein
    dein sein wer wo was feier hasse kenn kenne kennt heißt namens gegen nach zu auf durch vs macht kann sagt meint warum antwortet geht bist bin wegen seit wurde nutzt benutzt habe hab
    dass wenn weil ob nur sogar""".split()}
_WISHES = {fold(w) for w in "will wil möchte möcht brauch brauche bräuchte brauchen hätte such suche suchen kann komm krieg bekomm wollen find finde".split()}


@lru_cache(maxsize=5000)
def _persona(key):
    if key in _NICKNAMES:
        return _NICKNAMES[key]
    if key.startswith(("jarvis", "ultron")) and ("bot" in key or "_" in key):
        return key[:6]
    if not 5 <= len(key) <= 9:
        return ""
    voice = key.replace("w", "v").replace("ph", "v").replace("f", "v").replace("y", "j").replace("dj", "j").replace("z", "s")
    for name in ("jarvis", "ultron"):
        if min(distance(key, name), distance(voice, name)) <= 1:
            return name
    heard = re.sub("^(?:dsch|tsch)", "j", voice)  # as it sounds: "Dschawis", "Charvis"
    return "jarvis" if heard != voice and distance(heard, "jarvis") <= 1 or re.sub("^ch", "j", voice) == "jarvis" else ""


def mentions(text):
    """Quick look whether a bot's name appears at all, so that ordinary chat costs nothing."""
    return any(_persona(fold(word)) for word in re.findall(r"\w{4,30}", text))


def named(text):
    """Which of the two appear in the text, for "hallo Jarvis und Ultron"."""
    return {p for word in re.findall(r"\w{4,30}", text) if (p := _persona(fold(word)))}


def _address(text, words):
    """(persona, opening words, words of the request, written in front) or None."""
    def bot(word):
        key = fold(word.key)
        if word.kind not in {"wort", "at"} or (word.name and key not in {"jarvis", "ultron"}):
            return ""  # a viewer called "jarvis_fan"
        return _persona(key)

    marks = [(i, p) for i, w in enumerate(words) if (p := bot(w))]
    if not marks:
        return None
    first, persona = marks[0]
    rest, opening = words[first + 1:], words[:first]
    if first and first <= 4 and rest and rest[0].key == "und" and len(rest) > 1 and _persona(rest[1].key) and any(w.key in _GREETS for w in opening) and all(w.key in _TRAILERS for w in rest[2:]):
        rest = rest[2:]  # "hallo jarvis und ultron": one of the two answers
    alone = all(w.key in _TRAILERS for w in rest)
    if first <= 4 and all(w.kind == "wort" and (w.key in _OPENERS or (alone and w.key in _BYE)) for w in opening):
        comma = bool(rest) and re.search(r"[,:;.!?]", text[words[first].end:rest[0].start])
        if rest and not comma:
            if (rest[0].key in _TALKS_ABOUT and not (rest[0].key == "gibt" and len(rest) > 1 and rest[1].key == "es")
                    and not (rest[0].key == "lauft" and any(w.is_("SPIEL_GEWINN") for w in rest))):  # "jarvis läuft gerade ein gewinnspiel?"
                return None
            if rest[0].key == "und" and len(rest) > 1 and _persona(rest[1].key):
                return None
            if rest[0].key == "kan" and (len(rest) < 2 or rest[1].key not in {"ich", "man", "wer", "jemand", "mir", "mich"}):
                return None
        return persona, opening, [w for w in rest if not _persona(w.key) or w.name], True
    last, persona = marks[-1]
    if last and all(w.kind == "wort" and w.key in _TRAILERS for w in words[last + 1:]) and len(words) - last <= 4:
        before = words[last - 1]
        if before.key in _NOT_ADDRESSED_AFTER and not re.search(r"[,:;.!?]", text[before.end:words[last].start]):
            return None
        return persona, [], [w for w in words[:last] + words[last + 1:] if not _persona(w.key) or w.name], False
    return None


# --- the request itself -------------------------------------------------------------------
_LINK_NAMES = {"dc": "discord", "disc": "discord", "insta": "instagram", "ig": "instagram", "yt": "youtube", "tt": "tiktok", "tiktok": "tiktok",
               "x": "twitter", "wa": "whatsapp", "fb": "facebook", "merch": "shop"}
_CHAT = r"(?:dem|den|zum|in\s+den|im|an\s+den|in|an)\s+(?:ganzen\s+)?ch?at+|(?:an\s+)?allen?(?:\s+(?:im\s+chat|leuten|zuschauern))?|(?:den\s+)?(?:leuten|zuschauern|viewern)|jedem"
_SAY = re.compile(rf"(?i)\b(?:sag|sage|schreib|schreibe|schreibst|sagst|verkünde|verkuende|richte|schrieb|schreb)\s+(?:(?:mal|ma|bitte|bite|kurz|doch|jetzt|du|einfach|schnell)\s+)*(?P<chat>{_CHAT})(?:\s+aus)?(?![\w])\s*(?P<mark>[:,\-–]|dass\b|das(?=\s+(?:wir|ich|er|sie|es|ihr|man|heute|gleich|jetzt|der|die|das|mein|unser)\b)|bitte\b)?\s*(?P<rest>.+)$")
_SAY_PLAIN = re.compile(r"(?i)\b(?:sag|sage|schreib|schreibe|sagst)\b\s*(?:(?:mal|ma|bitte|bite|kurz|doch|jetzt|einfach)\s+)*(?P<mark>[:,\-–]|dass\b)?\s*(?P<rest>.+)$")
_QUOTES = "\"'„“”‚‘’»«"


def _tidy(text):
    return text.strip(" ,;:-–").strip(_QUOTES).strip()


def _capital(text):
    return text[:1].upper() + text[1:]


class _Request:
    def __init__(self, text, persona, words, front, links):
        self.text, self.persona, self.words, self.front = text, persona, words, front
        self.heard = Heard("unklar", persona)
        self.asks_permission, self.negation_belongs, self.about_person = False, False, {}
        self._read_promotion()
        self._read_reason()
        self._read_times()
        self._read_links(links)
        if self.promotes:
            self._link_or_person()

    # --- small questions about the words
    def has(self, *groups):
        return any(w.is_(*groups) for w in self.words if w.used in {"", "link"} and w.kind == "wort")

    def exact(self, *keys):
        return any(w.key in keys for w in self.words if not w.used)

    def first(self, *groups):
        return next((i for i, w in enumerate(self.words) if w.kind == "wort" and not w.used and w.is_(*groups)), None)

    def raw(self, start, end=None):
        """Original text from one word to another, without the bot's name at the end."""
        part = self.words[start:end]
        return _tidy(self.text[part[0].start:part[-1].end]) if part else ""

    # --- parts that belong to several requests
    def _read_reason(self):
        at = next((i for i, w in enumerate(self.words) if w.kind == "wort" and w.is_("GRUND")), None)
        self.reason_words, self.because = [], at is not None and self.words[at].word == "weil"
        if at is None:
            return
        head, tail = self.words[:at], self.words[at + 1:]
        if not any(w.kind in {"at", "name"} or w.is_("PAUSE", "BANN", "RAUS", "SPERREN", "SENDEN", "SPIEL_GEWINN", "BEFEHL", "SAGEN", "WEG") for w in head):
            tail = tail[:1]  # "wegen spam bitte max 5 minuten pause"
        self.words[at].used = "grund"
        self.reason_words = tail

    def _read_times(self):
        self.times = _durations(self.words)
        for seconds, begin, end, later in self.times:
            for word in self.words[begin:end]:
                word.used = "dauer"
        self.later = next((t[0] for t in self.times if t[3]), 0)
        now = [t for t in self.times if not t[3]]
        self.heard.seconds = now[0][0] if now else 0
        for word in self.reason_words:
            if word.used != "dauer":
                word.used = "grund"
        while self.reason_words and (self.reason_words[-1].used == "dauer" or self.reason_words[-1].key in _TRAILERS or self.reason_words[-1].key in {"fur", "und"}):
            word = self.reason_words.pop()
            word.used = word.used if word.used == "dauer" else "ende"
        part = [w for w in self.reason_words if w.used == "grund"]
        while not self.because and part and part[0].key in {"dem", "der", "den", "die", "das", "des", "ganzen", "sein", "seine", "seiner", "seinen", "seinem", "ihre", "ihrer", "ihren", "ihrem"} and len(part) > 1:
            part.pop(0)
        if part:
            self.heard.reason = _capital(_tidy(self.text[part[0].start:part[-1].end]))[:150]
            if self.because and len(part) > 1:  # "Grund: Weil er nicht hört"
                self.heard.reason = f"Weil {_tidy(self.text[part[0].start:part[-1].end])}"[:150]
            if len(part) == 1 and part[0].kind == "wort":
                self.heard.reason = self._reason_label(part[0])
            return
        for i, word in enumerate(self.words):
            if word.kind == "wort" and not word.used and not word.name and word.key in _REASONS and _ONLY_EXACT.get(word.key, word.raw.casefold()) == word.raw.casefold():
                word.used, self.heard.reason = "grund", self._reason_label(word)
                if i and self.words[i - 1].key in {"fur", "mit"}:
                    self.words[i - 1].used = "grund"
                break

    @staticmethod
    def _reason_label(word):
        """"spamm" becomes "Spam": the reason is read by everybody."""
        close = max(_REASON_LABELS, key=lambda r: _near(word.key, r, .8))
        return _REASON_LABELS[close] if len(word.key) >= 4 and _near(word.key, close, .8) >= .8 else _capital(word.raw)

    def _read_links(self, links):
        """Compare the words with the names of the links on the website."""
        table = {}
        for link in links:
            for label in (link["name"], *link.get("words", ())):
                table.setdefault(fold(re.sub(r"[\W_]+", "", label)), link["name"])
        for short, long in _LINK_NAMES.items():
            if fold(long) in table:
                table.setdefault(fold(short), table[fold(long)])
        self.links, self.asked, self.link_names = [], "", frozenset(table)
        words = [w for w in self.words if w.kind == "wort" and not w.used and not w.name]
        for i, word in enumerate(words):
            pairs = [(word.key, [word])]
            if i + 1 < len(words):
                pairs.insert(0, (fold(word.key + words[i + 1].key), [word, words[i + 1]]))
            for key, part in pairs:
                hit = table.get(key)
                if not hit and len(key) >= 4 and key not in _DICTIONARY and (len(part) == 1 or not any(p.key in _DICTIONARY for p in part)):
                    close = max(table, key=lambda k: _near(key, k, .75), default="")
                    if len(close) >= 4 and _near(key, close, .75) >= (.75 if len(close) >= 6 else .8):
                        hit = table[close]
                if hit and not any(p.used for p in part) and not (key in _GROUPS["LINK"] | _GROUPS["LINKS"]):
                    for p in part:
                        p.used = "link"
                    if hit not in self.links:
                        self.links.append(hit)
                    break
        if not self.links:
            at = next((i for i, w in enumerate(words) if w.is_("LINK")), None)
            if at is not None:
                near = [w for w in words[at - 1:at] if at and not w.word]
                if at + 1 < len(words) and words[at + 1].key in {"von", "vom", "zu", "zum", "zur", "fur"}:
                    near += [w for w in words[at + 2:at + 5] if w.key not in _DICTIONARY]
                unknown = next((w for w in near if _number(w.key) is None and len(w.key) >= 2), None)
                self.asked = unknown.raw if unknown else ""

    # --- advertising for somebody
    def _read_promotion(self):
        """"Mach Werbung für Lena" -> self.promoted. Whatever sounds like a complaint stays one: "lösch die Werbung", "Lena macht Werbung"."""
        self.promotes, self.promoted, self.by_pronoun = False, None, False
        at = next((i for i, w in enumerate(self.words) if w.kind == "wort" and _advertises(w.key)), None)
        shown = self._shown_channel() if at is None else None
        if at is None and not shown:
            return
        words, keys = self.words, ["fur" if w.kind == "wort" and w.key in _FOR else w.key for w in self.words]
        kind = _advertises(keys[at]) if shown is None else "kanal"
        if shown:
            at, person = shown
        else:
            person = self._promoted_person(at, kind, keys)
            if person is False:
                return
        rest = [(i, w) for i, w in enumerate(words) if w is not person and i != at]
        if self._is_complaint(at, kind, keys, rest, person):
            return
        self.promotes, self.promoted = True, person
        words[at].used = "werbung"

    def _promoted_person(self, at, kind, keys):
        """The word that names the person, None ("mach mal Werbung") or False: this is no request for advertising at all."""
        words = self.words
        lead = "auf" if kind == "auf" else "fur"
        places = [i for i, k in enumerate(keys) if k == lead and i != at]
        for place in [i for i in places if i > at] + [i for i in reversed(places) if i < at]:
            if person := self._whom(place + 1):
                before = keys[words.index(person) - 1]
                if person.kind == "wort" and not person.name and before in _THINGS_AFTER | ({"die", "den", "der", "dem"} if kind == "auf" else set()):
                    return None if kind == "nomen" else False
                return person
            pronoun = next((k for k in keys[place + 1:place + 3] if k in _SOMEBODY), "")
            if kind != "auf" and pronoun not in {"", "mich", "uns", "dich", "euch", "ale", "alen"}:  # "Lena ist live, mach Werbung für sie"
                self.by_pronoun = True
                return next((w for w in reversed(words[:min(at, place)]) if w.kind in {"at", "name"}), None) or self._whom(0, min(at, place), True) or False
        if kind == "auf":
            return False
        if kind == "nomen":  # "mach Max Werbung", "mach Werbung Lena" or nobody at all: "mach mal Werbung"
            if keys[0] not in _DOES or keys[at - 1] in {"fur", "die", "der", "den"}:
                return False
            if places and self._whom(places[0] + 1, any_word=True):
                return False  # "mach Werbung für das Spiel"
            known, after = self._whom(1, at, True), self._whom(at + 1, None, True)
            if known and (known.kind in {"at", "name"} or known.name):
                return known
            return after if after and words.index(after) == at + 1 + (keys[at + 1] == "von") and all(w.key in _TRAILERS for w in words[words.index(after) + 1:]) else None
        if _NOBODY & set(keys):
            return False
        near = [w for i in range(at - 1, -1, -1) if (w := self._whom(i, i + 1))]  # "kannst du Lena empfehlen": whoever is closest
        person = self._whom(at + 1) or next((w for w in near if w.kind != "wort" or w.name or not w.word), near[0] if near else None)
        if not person or person.kind != "wort" or person.name:
            return person or False
        before = [k for k in keys[:words.index(person)] if k not in _AROUND_NAMES and k not in _GROUPS["GUT"]][-1:]
        no_name = _THINGS_AFTER if keys[at].startswith("e") and "w" not in keys[at] else _THINGS_AFTER | {"die", "den", "der", "dem"}
        return False if before and before[0] in no_name and keys[words.index(person) - 1] in no_name | _GROUPS["GUT"] else person  # "empfiehl mir ein gutes Mikrofon"

    def _whom(self, start, end=None, strong=False, any_word=False):
        """The first word from here on that can be a name. strong: not one that only looks like a word with a typing mistake."""
        weak = None
        for i, word in list(enumerate(self.words))[start:end]:
            if word.kind in {"at", "name"}:
                return word
            if word.kind != "wort" or _number(word.key) is not None and not word.is_("FUELL", "NEU"):  # "ein" and "neuen" are no numbers here
                break
            if word.name and word.key not in _DICTIONARY:
                return word
            if fold(word.raw) in {"mia", "ana"}:  # In the dialect "mia" is "wir" and "ana" is "eine".
                weak = weak or word
                continue
            if any_word and word.key not in _GROUPS["FUELL"] | _AROUND_NAMES | _STOPS_NAME:
                return word
            if word.key in _STOPS_NAME or _advertises(word.key) or word.key in _FOR:
                if weak or word.key in _STOPS_NAME:
                    break
                continue
            if len(word.key) < 2 or word.key in _AROUND_NAMES or word.key in _UNIT_WORDS or len(word.key) == 3 and "".join(sorted(word.key)) in _SHORT_SLIPS:
                continue
            if word.key in _DICTIONARY:
                if word.is_("FUELL", "GUT", "NEU") and not weak:
                    continue
                break
            if not word.word:
                return word
            if weak or strong:
                break
            weak = word  # "Lina" looks like "Link". The next word decides whether this one was only an adjective.
            if not word.is_("FUELL", "GUT", "NEU"):
                break
        return weak

    def _shown_channel(self):
        """"Zeig mal den Kanal von Lena" -> (place of "Kanal", the person)"""
        at = next((i for i, w in enumerate(self.words) if w.kind == "wort" and w.key in _ABOUT_CHANNELS), None)
        if at is None or not self.words[0].is_("SENDEN") or self.has("LINK", "LINKS") or at + 1 >= len(self.words) or self.words[at + 1].key not in {"von", "vom"}:
            return None
        person = self._whom(at + 2)
        return (at, person) if person else None

    def _is_complaint(self, at, kind, keys, rest, person):
        """Everything that only talks about advertising or wants to get rid of it."""
        words = self.words
        if any(w.kind == "wort" and (w.is_("WEG", "PAUSE", "PAUSE_WEG", "BANN", "GEBANNT", "SPERREN", "ENTBANNEN", "AUFHEBEN", "ABBRUCH", "SPIEL_GEWINN", "BEFEHL", "ERLAUBEN", "DARF", "STAMMGAST", "FRAGE")
                                     or w.is_("ENDE") and w.word not in {"vorbei", "fertig"} or w.is_("RAUS") and w.word != "raus") for _, w in rest):
            return True
        pairs = list(zip(keys, keys[1:]))
        if keys[0] in {"wer", "was", "wie", "wo", "wan", "wofur", "welche", "welcher", "raus", "danke", "dank"} or any(w.is_("GRUND") for i, w in rest if i < at and w.kind == "wort"):
            return True
        if ("hor", "auf") in pairs or any(a in {"las", "last"} and b in {"die", "das", "den", "deine", "diese"} for a, b in pairs) or keys[-1] in {"sein", "bleiben"}:
            return True
        if "ich" in keys[:at] and not _WISHED & set(keys[:at]) and not any(w.kind == "wort" and w.is_("WENN") for _, w in rest) or ("wir", "haben") in pairs:
            return True  # "darf ich hier Werbung für ... machen"
        if any(w.kind == "wort" and w.key not in _DICTIONARY and len(w.key) > 3 and any(_near(w.key, k, .8) >= .8 for k in _ALMOST) for _, w in rest):
            return True
        if kind == "nomen" and _near(keys[at], "werbung", .7) and (keys[-1] in {"aus", "ab"} or any(k in _BEFORE_COMPLAINTS for k in keys[max(0, at - 1 - (keys[at - 1] in {"die", "der", "den"})):at])):
            return True  # "mach die Werbung aus", "gib acht auf Werbung für Casinos"
        if any(k in {"sich", "mich"} for k in keys) and keys[at].startswith(("bew", "erw")):
            return True
        order = next((i for i in range(at) if _orders(words[i])), None)
        first = next((i for i, w in enumerate(words) if w.kind != "wort" or not w.is_("FUELL") or keys[i] in _ORDERS or i == at or keys[i] == "fur"), at)
        strangers = [i for i, w in rest if i < at and not self.by_pronoun and not (person and w.key == person.key) and (w.kind in {"at", "name"} or w.kind == "wort" and not w.word and not _orders(w) and keys[i] not in _AROUND_NAMES | _FOR | _TOLD and len(keys[i]) > 3)]
        told = [i for i in range(at) if keys[i] in _TOLD and not (i == first and keys[i] == "macht")]
        speech = [i for i in range(at) if words[i].kind == "wort" and words[i].is_("SAGEN")]
        if speech:  # What somebody dictates is written as it is: "sag Lena sie soll ...", "schreib: Werbung ..."
            if strangers or person and words.index(person) < at or re.search(r"[:\-–„\"]|\bdas+\b", self.text[words[speech[0]].end:words[at].start]) or _TOLD & set(keys[at:]):
                return True
        if kind == "auf" and (strangers or keys[at] in {"weis", "weise"} and (first != at or "hin" not in keys[at:])):
            return True  # "gib Max einen Hinweis auf ..."
        if kind == "kanal":
            return False
        if order is None and kind == "tun":
            return bool(told or strangers or first < at and keys[first] not in _TOLD and person and words.index(person) > at and words[first] is not person)
        if order is None:
            ordered = keys[first] == "macht" and first < at or first in {at, *(i for i, k in enumerate(keys) if k == "fur" and i < at)} or bool(_ORDERS_AFTER.intersection(keys[at + 1:])) and not strangers
            return not ordered or bool(told) or bool(_TOLD.difference({"zu"}).intersection(keys[at + 1:]))
        if keys[order] not in _DOES and not words[order].is_("START", "SENDEN", "SAGEN") and _near(keys[order], "mach", .75) < .75:  # "kannst du Werbung für Casinos verbieten"
            after = [w.key for i, w in rest if i > at and w.kind == "wort" and not w.word and w.key not in _AROUND_NAMES | _ORDERS_AFTER]
            if kind == "nomen" and (after and (after[-1].endswith("en") or after[-1][-1] == "n" and len(after[-1]) > 6) or strangers and keys[order] in _WISHED) or kind == "tun" and keys[order] in _WISHED and person and words.index(person) < order:
                return True
        return any(i > order for i in told) or any(i < order for i in strangers)

    def _link_or_person(self):
        """"Mach Werbung für mein Insta" wants the link from the website and not somebody called Insta."""
        person = self.promoted
        typed = person if person and person.kind == "wort" and not person.name else None
        if self.links and (not person or typed and (typed.used == "link" and (typed.key in self.link_names or len(typed.key) > 5) or any(_near(typed.key, k, .75) >= .75 for k in ("mein", "meinen", "unser", "unseren")))):
            self.promotes = False
        elif person:
            person.used = "werbung"

    def _promoted_name(self):
        person = self.promoted
        if not person:
            return ""
        follow = self.words.index(person) + 1
        owns = person.kind == "wort" and not person.name and any(w.key in _OWNED for w in self.words[follow:follow + 2])
        return person.name or (person.raw[:-1] if owns and len(person.raw) > 3 and person.raw[-1] in "sS" and person.key not in _ENDS_WITH_S else person.raw)

    def find_person(self):
        """The person as typed. @names win, then known names, then the one word nobody knows."""
        self.about_person = {}
        free = [w for w in self.words if w.used in {"", "link"}]
        sure = [w for w in free if w.kind in {"at", "name"}]
        order = {id(w): i for i, w in enumerate(self.words)}
        hints = _GROUPS["PAUSE"] | _GROUPS["BANN"] | _GROUPS["RAUS"] | {"von", "fur", "gib", "dem", "der", "den", "an", "mach", "las", "erlaub", "entban", "sper"}
        pointed = lambda w: order[id(w)] > 0 and self.words[order[id(w)] - 1].key in hints
        weak = [w for w in free if w.name and w.kind == "wort"]
        unknown = [w for w in free if w.kind == "wort" and not w.word and not w.used and not w.name and _number(w.key) is None and w.key not in _REASONS and not _unit(w.key)]
        if sure:
            people = list(dict.fromkeys((w.name or w.raw).casefold() for w in sure))
            at = [w for w in sure if w.kind == "at"]
            best = (at or sure)[0]
            if len(people) > 1:
                self.about_person["mehrere"] = [w.name or w.raw for w in sure]
            elif not at:
                strange = [w for w in free if w.kind == "wort" and w.key not in _DICTIONARY and _number(w.key) is None and not _unit(w.key, True)
                           and pointed(w) and order[id(w)] + 1 != order[id(best)]]
                if any(not pointed(best) or self.words[order[id(w)] - 1].key not in {"dem", "der", "den", "an", "mach"} for w in strange):
                    self.about_person["unsicher"] = True  # "gib peter pause, max hat recht"
            return best.name or best.raw
        if len(unknown) == 1:
            return unknown[0].raw
        if unknown:
            self.about_person["unsicher"] = True
            return next((w for w in unknown if pointed(w)), unknown[0]).raw
        if weak:
            self.about_person["unsicher"] = True
            return weak[0].name
        return ""

    # --- deciding
    def decide(self):
        words = self.words
        if words and words[0].key in {"ich", "wir"} and words[0].kind == "wort":
            if len(words) < 2 or (words[1].key not in _WISHES and not (words[1].key == "wurde" and self.has("LINK"))):
                return None  # "ich hab max schon pause gegeben, ultron" tells something, it is no request.
        intent = "shoutout" if self.promotes else self._say() or self._command() or self._thanks()
        if self.promotes:
            self.heard.target = self._promoted_name()
        elif not intent:
            person = self.find_person()
            if (at := self.first("SHOUTOUT")) is not None and not any(w.kind in {"at", "name"} for w in self.words) and (whom := self._whom(at + 1) or self._whom(0, at)):
                person = whom.name or whom.raw  # "Shoutout für den Kanal von Dani"
            intent = self._moderation(person) or self._giveaway() or self._people(person) or self._information() or self._say_plain() or self._talk()
            if intent in {"pause", "pause_ende", "bann", "entbannen", "loeschen", "shoutout", "erlauben", "stammgast", "stammgast_weg"}:
                self.heard.target = person or (self._hidden_person() if intent not in {"shoutout", "erlauben"} else "")
                self.heard.extra.update(self.about_person)
        if not intent and not self.front:
            return None
        self.heard.intent = intent or "unklar"
        if not intent and "warum" not in self.heard.extra:
            self._stop_words()
        self._doubts()
        if self.heard.intent not in {"pause", "bann", "loeschen", "unklar"}:
            self.heard.reason = ""
        if self.heard.intent not in {"pause", "bann", "gewinnspiel_start"}:
            self.heard.seconds = 0
        self.heard.score = {"unklar": 0.2}.get(self.heard.intent, 0.6 if self.heard.extra.get("unsicher") else 0.9)
        return self.heard

    def _hidden_person(self):
        """"gib drache pause": a name that looks like an ordinary word with a typing mistake. The engine asks before anything happens."""
        for before, word in zip(self.words, self.words[1:]):
            if (word.kind == "wort" and not word.used and len(word.key) >= 4 and word.word and word.word != word.key and before.key in {"gib", "von", "fur", "dem", "der", "den", "ban"}
                    and not word.is_("PAUSE", "PAUSE_WEG", "ENTBANNEN", "AUFHEBEN", "NIMM", "WEG", "NACHRICHT", "STAMMGAST", "SCHREIBEN", "GRUND", "SPIEL_GEWINN")
                    and _number(word.key, True) is None and not _unit(word.key, True)):
                self.heard.extra["unsicher"] = True
                return word.raw
        return ""

    def _stop_words(self):
        """"nein", "egal", "sei leise": nothing to do, but also no reason to explain how to speak with us."""
        words = [w for w in self.words if w.kind == "wort"]
        keys = [w.key for w in words]
        if len(keys) > 5 or not keys:
            return
        if keys[0] in {"nein", "ne", "stop", "egal", "vergis", "abbrechen", "sory", "ups", "nix"} or keys[:2] in (["past", "schon"], ["las", "gut"], ["doch", "nicht"], ["schon", "gut"]):
            self.heard.extra["warum"] = "verneint"
        elif not any(w.name or w.kind == "at" for w in self.words) and (
                (self.exact("leise", "ruhe", "stil") and not self.exact("chat", "sorg", "sorge")) or (self.exact("klape", "maul", "mund", "gosch", "goschn") and self.exact("halt", "halts", "halte", "halten"))
                or (self.exact("aus", "ab") and self.exact("dich", "euch") and self.exact("schalt", "schalte", "schaltet", "mach", "stel"))):
            self.heard.extra["warum"] = "ruhe"

    def _doubts(self):
        """"Gib Max keine Pause" and "Warum hat Max Pause?" must never punish anybody."""
        heard = self.heard
        if heard.intent not in CHANGING or heard.intent in {"sagen", "befehl_neu"}:
            return
        words = [w for w in self.words if not w.used]
        keys = [w.key for w in words]
        orders = self.has("SENDEN", "START", "AUFHEBEN", "NIMM", "ABBRUCH", "ZIEHEN", "WEG") or self.exact("sol", "mus", "verpas", "verpase", "las", "kanst", "setz", "bekomt", "kriegt")
        why = ""
        pairs = list(zip(keys, keys[1:]))
        leave = "vergis" in keys or keys[:1] == ["ohne"] or ("hor", "auf") in pairs or any(a in {"las", "lase"} and b in {"das", "die", "den"} for a, b in pairs)
        negated = any(w.is_("NEGATION") for w in words) or (leave and heard.intent in {"pause", "bann", "loeschen"})
        if negated and not self.negation_belongs and not (heard.intent in {"pause_ende", "entbannen", "stammgast_weg"} and "mehr" in keys):
            why = "verneint"
        elif any(w.is_("FRAGE") for w in words) or (keys[:1] and keys[0] in {"wer", "wan", "wie"}) or (keys[:2] in (["sol", "ich"], ["darf", "ich"], ["wie", "lange"])):
            why = "frage"
        elif any(w.is_("WENN") for w in words):
            why = "bedingung"
        elif self.later or any(w.key in {"spater", "nacher", "bald"} or (w.key == "morgen" and i and words[i - 1].key not in {"guten", "guden"}) for i, w in enumerate(words)):
            why = "spaeter"
        elif not orders and heard.intent in {"pause", "bann", "loeschen", "entbannen", "pause_ende"} and self.exact("hat", "hate", "hast", "hab", "habe", "ist", "war", "wurde", "gegeben", "gewesen", "bekam", "bist"):
            why = "" if heard.intent == "pause_ende" and self.exact("vorbei") and not self.text.rstrip().endswith("?") else "frage"
        if not why and heard.intent in {"pause", "bann", "loeschen"}:
            content = [w for w in words if w.kind != "wort" or not w.is_("FUELL") or w.key in _TELLING]
            act = max((i for i, w in enumerate(words) if w.is_("PAUSE", "BANN", "RAUS", "SPERREN")), default=0)
            noun = any(w.is_("BANN", "SPERREN") and i and words[i - 1].key in {"den", "der", "die", "dem", "einen", "einem"} for i, w in enumerate(words))
            ordered = (bool(_ORDERING.intersection(keys)) or bool(content) and (content[0].is_("PAUSE", "BANN", "RAUS", "SPERREN") and not noun or content[0].word in _REMOVE)
                       or bool(heard.seconds) and not _TELLING.intersection(keys[:act]))  # "max 10 min pause macht nur spam"
            told = _TELLING.intersection(keys) - ({"braucht"} if heard.seconds else set())
            if told == {"braucht"} and not ordered and content[-1].is_("PAUSE") and any(w.name or w.kind == "at" for w in words):
                told, heard.extra["unsicher"] = set(), True  # "max braucht eine pause", but not "... vom spielen"
            if heard.intent == "bann" and (self.exact("gehort") or self.text.rstrip(" .!").endswith("?") and self.exact("wurdest", "wurde")):
                heard.extra["unsicher"] = True  # an opinion or a question: for a ban better ask
            if not ordered and told:
                why = "erzaehlt"
            elif not ordered and noun:
                heard.extra["unsicher"] = True  # "den bann von max", "einen bann für max"
            elif told & {"hat", "hate", "haben", "ist", "war"} or (self.text.rstrip(" .!").endswith("?") and not _ORDERING.intersection(keys)):
                heard.extra["unsicher"] = True  # "gib dem, der max beleidigt hat, pause", "max bannen?": better ask
        elif not why and heard.intent == "stammgast" and "ist" in keys and "jetzt" not in keys:
            why = "frage"
        if why:
            heard.intent, heard.extra["warum"] = "unklar", why

    def _say(self):
        match = _SAY.search(self.text)
        if not match or not self.words or not self.words[0].start <= match.start() <= self.words[min(len(self.words), 5) - 1].start:
            return ""
        rest = self._without_name(match.group("rest"))
        inner = _words(rest)
        if (match.group("mark") or "bitte").casefold() == "bitte" and len(inner) <= 5 and any(w.is_("LINK") for w in inner):
            return ""  # "schreib in den chat den discord link"
        if not _tidy(rest):
            return ""
        self.heard.text = self._speech(match, rest)
        return "sagen"

    @staticmethod
    def _speech(match, rest):
        if (match.group("mark") or "").casefold() in {"das", "dass"}:
            return f"Ich soll euch sagen, dass {_tidy(rest).rstrip('.')}."
        return _capital(_tidy(rest))

    def _say_plain(self):
        match = _SAY_PLAIN.search(self.text)
        if not match or not self.words or not self.words[0].start <= match.start() <= self.words[min(len(self.words), 4) - 1].start:
            return ""
        rest = _tidy(self._without_name(match.group("rest")))
        inner = _words(rest)
        if not inner or (len(inner) < 2 and not match.group("mark") and not inner[0].is_("HALLO")):
            return ""
        if not match.group("mark") and (inner[0].key in {"mir", "uns", "wer", "was", "wie", "warum", "wo", "wan"} or any(w.is_("WITZ") for w in inner)):
            return ""
        if not match.group("mark") and inner[0].key not in _DICTIONARY and (known := next((w for w in self.words if w.name and w.name.casefold() == inner[0].key), None)):
            rest = f"@{known.name} {rest[inner[0].end:].strip()}"  # "sag max hallo"
        greeting = re.match(r"(?i)(hallo|hi|hey|servus|moin|danke|gute nacht|guten morgen|tschüss)\s+(?:zu|zum|zur|an)\s+(?:dem\s+|den\s+|der\s+)?(@?\w+)$", rest)
        if greeting and not match.group("mark"):  # "sag hallo zu max", "sag hallo zum chat"
            known = next((w.name for w in self.words if w.name and w.raw.casefold() == greeting.group(2).lstrip("@").casefold()), "")
            if known or fold(greeting.group(2)) in {"chat", "alen", "ale", "leuten", "zuschauern"}:
                self.heard.text = f"{_capital(greeting.group(1))} {'@' + known if known else 'zusammen'}!"
                return "sagen"
        self.heard.text = self._speech(match, rest)
        return "sagen"

    def _without_name(self, text):
        """Only a name at the very end, as in "sag dem chat hallo, jarvis"."""
        if self.front:
            return text
        match = re.search(r"[\s,;.!]*@?(\w+)[\s.!?]*(?:(?:bitte|danke|mal|pls)[\s.!?]*)?$", text)
        return text[:match.start()] if match and _persona(fold(match.group(1))) else text

    def _command(self):
        at = next((i for i, w in enumerate(self.words) if w.kind == "wort" and w.is_("BEFEHL")), None)
        if at is None:
            return ""
        words, heard = self.words, self.heard
        name = next((i for i, w in enumerate(words) if w.kind == "befehl"), None)
        if name is None and at + 1 < len(words):
            skip = {fold(w) for w in "mit namen dem den der die das namens names heißt"  .split()}
            follow = next((i for i in range(at + 1, len(words)) if words[i].key not in skip), None)
            if follow is not None and words[follow].kind in {"wort", "name"} and not words[follow].is_("WEG", "NEU", "NEGATION", "FUELL") and words[follow].key not in {"gibt", "gibts", "hast", "kanst", "sind", "es", "du", "kent", "man"}:
                name = follow
            elif at + 1 < len(words) and words[at + 1].is_("WEG", "NEU") and at + 2 < len(words):
                name = at + 2
        around = [w for i, w in enumerate(words) if name is None or i < name or (i == name + 1 and i == len(words) - 1)]
        ask = any(w.is_("NEU", "AENDERN", "WEG") for w in around)
        if name is None or (not ask and words[name].kind != "befehl"):
            if name is None and ask and any(w.is_("SPIEL_GEWINN") for w in words):
                return ""
            if name is None and not self.exact("gibt", "gibts", "welche", "was", "zeig", "hast", "ist"):  # The answer asks for the rest.
                if any(w.word in _REMOVE for w in words):
                    return "befehl_weg"
                if any(w.is_("NEU") and w.key not in {"mach", "mache", "leg", "lege", "fug", "fuge"} for w in words):
                    return "befehl_neu"
            return "befehle"
        heard.keyword = words[name].raw.lstrip("!").casefold()
        if any(w.is_("WEG") for w in around):
            return "befehl_weg"
        rest = self._without_name(self.text[words[name].end:]) if name + 1 < len(words) or self.front else ""
        rest = re.sub(r"(?i)^[\s:=,\-–>]*(?:(?:und\s+)?(?:der|die|das|du|er)?\s*(?:soll(?:st)?\s+)?(?:dann\s+)?(?:sagt|sagen|sagst|schreibt|schreiben|antwortet|antworten)\b|mit\s+(?:der\s+|dem\s+)?(?:antwort|text|inhalt)\b|antwort\b|text\b|hinzu\b)?[\s:=,\-–>]*", "", rest)
        heard.text = _tidy(rest)
        if any(w.is_("AENDERN") for w in around):
            heard.extra["aendern"] = True
        return "befehl_neu"

    def _thanks(self):
        words = [w for w in self.words if w.kind == "wort"]
        start = [w for w in words if not w.is_("FUELL") or w.is_("DANKE")][:2]
        if start and (start[0].is_("DANKE") or (len(start) > 1 and start[0].key in {"vielen", "viele"} and start[1].is_("DANKE"))) and not any(w.is_("SENDEN") for w in words if w.key not in {"gegeben"}):
            return "danke"
        for word in reversed(words):  # a polite "danke" at the end means nothing
            if not word.is_("DANKE"):
                break
            word.used = "ende"
        return ""

    def _moderation(self, person):
        heard = self.heard
        time, giveaway = heard.seconds, self.has("SPIEL_GEWINN")
        if giveaway and self.has("START", "ENDE", "ABBRUCH", "ZIEHEN", "WEG", "NOCHMAL") and not (person and self.has("PAUSE", "BANN")):
            return ""
        keys = [w.key for w in self.words if not w.used]
        last = max((i for i, w in enumerate(self.words) if not w.used), default=0)
        until = any(w.used == "dauer" for w in self.words[last + 1:])  # "setz die Pause auf 10 Minuten"
        up = self.has("AUFHEBEN") or self.has("NIMM") or (keys[-1:] == ["auf"] and not until)
        softly = self.has("WEG") or self.has("ENDE")
        no_more = self.has("NEGATION") and "mehr" in keys
        if self.has("ENTBANNEN") or ((self.has("BANN") or self.has("GEBANNT")) and (up or softly or no_more)):
            return "pause_ende" if self.has("PAUSE") else "entbannen"
        again = self.exact("wieder", "wider", "weiter") or "wieder" in {w.word for w in self.words}
        if self.has("PAUSE_WEG") or (self.has("PAUSE", "SPERREN") and (up or no_more or (softly and not time and not self.has("SENDEN")))):
            return "pause_ende"
        if person and "zuruk" in keys and not self.has("NACHRICHT"):
            return "pause_ende"
        if again and (self.has("SCHREIBEN") or self.exact("rein", "frei", "zuruk", "reinlasen")) and (self.has("DARF", "NIMM") or self.exact("las", "last", "kan", "schalt", "sol", "tu", "hol", "mach")):
            return "pause_ende"
        if self.has("BANN"):
            return "pause" if time else "bann"
        if self.has("GEBANNT"):
            wanted = self.exact("sol", "mus", "gehort", "werden", "wird")
            return ("pause" if time else "bann") if wanted else "bann" if not self.front else ""
        if self.has("STAMMGAST"):
            return ""
        thrown = any(w.is_("RAUS") and w.word not in {"wirf", "werf", "schmeis"} for w in self.words if not w.used)  # "wirf max ein bier zu"
        if self.has("PAUSE", "SPERREN") or (thrown and person):
            if self.has("IMMER") and not time:
                return "bann"
            if not time:
                heard.seconds = self._bare_number()
                if not heard.seconds and any(k.startswith(("verlanger", "verkurz")) or k in {"langer", "kurzer"} for k in keys):
                    return ""  # "mach die pause kürzer" without saying how long
            if any(k.startswith("verlang") for k in keys) and "auf" not in keys:
                heard.extra["dazu"] = True
            return "pause"
        known = any(w.name or w.kind == "at" for w in self.words if not w.used)
        silence = self.exact("klape", "maul", "mund", "gosch", "goschn") and self.exact("halt", "halte", "halten")
        if known and (silence or self.exact("mundtot") or (time and self.exact("ruhe", "eke", "trepe"))):  # "5 minuten ruhe für max", "auf die stille treppe"
            if not time:
                heard.extra["unsicher"] = True
            return "pause"
        if person and time and any(k.startswith("verlang") for k in keys):
            heard.extra["dazu"] = True  # "verlänger max um 5 minuten"
            return "pause"
        if person and time and self.has("NEGATION") and self.has("SCHREIBEN"):
            self.negation_belongs = True  # "max soll 5 minuten nicht schreiben"
            return "pause"
        if self.has("WEG") and not self.has("BEFEHL"):
            if self.has("NACHRICHT") or (person and (any(w.word in _REMOVE for w in self.words if not w.used) or "das" in keys)):
                return "loeschen"
        short = {fold(w) for w in "gib gieb gip geb gebe gibst gimma kannst könntest du mal ma bitte bidde für dem den der die eine jetzt sofort kurz mach einfach doch halt schick tu hau".split()}
        if self.persona == "ultron" and person and time and all(k in short for k in (w.key for w in self.words if w.kind == "wort" and not w.used and w.raw != person)):
            return "pause"
        return ""

    def _bare_number(self):
        for word in self.words:
            if word.kind == "wort" and not word.used and re.fullmatch(r"\d{1,6}", word.raw):
                word.used = "dauer"
                return bare_duration(int(word.raw))
        return 0

    def _giveaway(self):
        about, winner = self.has("SPIEL_GEWINN"), self.has("GEWINNER")
        draw, again, start = self.has("ZIEHEN"), self.has("NOCHMAL"), self.has("START")
        keys = [w.key for w in self.words]
        if "gewonen" in keys and "wer" in keys:
            return "gewinnspiel_stand"
        asks = keys[:1] and keys[0] in {"wie", "wo", "was", "wan", "wieviel", "wieviele", "wer"}
        if self.exact("mitmachen") and len(keys) <= 4 or asks and (self.exact("gewinen", "mitmachen") or (keys[-1] == "mit" and self.exact("mach", "mache", "machen", "macht"))):
            return "gewinnspiel_stand"  # "was gibts zu gewinnen", "wie kann ich mitmachen"
        if not (about or winner or draw or self.exact("reroll", "redraw")):
            return ""
        if any(k.startswith(("verlang", "verkurz")) for k in keys):
            return ""  # That is not possible, and it must not become a new one.
        if about and self.has("ABBRUCH", "WEG"):
            return "gewinnspiel_abbruch"
        if about and keys[-1] in {"aus", "zu"}:
            return "gewinnspiel_ende"
        if self.exact("reroll", "redraw") or ((again or "noch" in keys) and draw) or (again and winner and not about):
            return "gewinnspiel_neu"
        if about and (asks and not self.exact("wars", "war") or "gewonen" in keys or self.exact("stand", "status", "zwischenstand", "lauft", "teilnehmer") or keys[:1] in (["gibt"], ["gibts"])):
            return "gewinnspiel_stand"
        if draw and not about and not winner and any(w.kind == "wort" and not w.used and not w.is_("ZIEHEN", "START") and (not w.is_("FUELL") or w.key in {"dich", "mich", "dir", "an", "leine"}) for w in self.words):
            return ""  # "zieh dich warm an"
        if draw or (about and self.has("ENDE")):
            return "gewinnspiel_ende"
        if winner and not about:
            return "gewinnspiel_ende" if start or self.has("NIMM") or self.exact("wahl", "bestim", "such") else "gewinnspiel_stand"
        self._prize()
        if not start and not self.heard.seconds and not self.heard.keyword and self.exact("ist", "war", "find", "finde", "wird", "wan"):
            self.heard.text = ""
            return ""  # "das gewinnspiel ist toll"
        if start or again or self.heard.text or self.heard.seconds or self.heard.keyword or any(w.key in {"verlose", "verlosen", "verlos"} for w in self.words):
            return "gewinnspiel_start"
        return "gewinnspiel_stand"

    def _prize(self):
        """What can be won, how long, which word and how many people win."""
        heard, words = self.heard, self.words
        now = [t for t in self.times if not t[3]]
        if len(now) > 1:  # "für 7 tage vip 5 minuten": the last time is the running time.
            for seconds, begin, end, _ in now[:-1]:
                for word in words[begin:end]:
                    word.used = ""
            heard.seconds = now[-1][0]
        for i, word in enumerate(words):
            before = words[i - 1] if i else None
            if word.kind == "befehl" and not word.used:
                heard.keyword, word.used = "!" + word.raw.casefold(), "stichwort"
                if before and before.key in {"mit", "stichwort", "wort", "keyword", "codewort", "dem", "und", "befehl"}:
                    before.used = "stichwort"
            elif word.is_("GEWINNER") and before and _number(before.key) is not None and not before.used:
                heard.winners = max(1, min(20, int(_number(before.key))))
                word.used = before.used = "gewinner"
        if not heard.keyword:
            at = next((i for i, w in enumerate(words) if w.is_("STICHWORT") and not w.used and i + 1 < len(words)), None)
            if at is not None:
                follow = next((i for i in range(at + 1, len(words)) if words[i].key not in {"ist", "lautet", "mit", "das"}), None)
                if follow is not None and not words[follow].used:
                    heard.keyword = words[follow].raw.casefold()
                    for word in words[max(0, at - (words[at - 1].key in {"mit", "das", "dem"})):follow + 1]:
                        word.used = "stichwort"
        free = lambda w: not w.used or w.used == "link"
        about = next((i for i, w in enumerate(words) if w.is_("SPIEL_GEWINN")), 0)
        runs, run = [], []
        for i, word in enumerate(words):
            trigger = not word.used and (word.key in {"fur", "um", "uber", "fuhr"} or word.is_("PREIS") or (word.key in {"gibt", "gibts"}))
            if trigger or not free(word) or i == about:
                runs.append(run)
                run = [("für", i)] if trigger else []
            else:
                run.append(("", i))
        runs.append(run)
        best = []
        for run in runs:
            strong = bool(run) and run[0][0] == "für"
            places = [i for mark, i in run if not mark]
            empty = lambda i: words[i].kind == "wort" and words[i].key in _GROUPS["FUELL"] | _GROUPS["START"] | _GROUPS["SENDEN"] and _number(words[i].key) in {None, 1}
            while places and empty(places[0]):
                places.pop(0)
            while places and words[places[-1]].kind == "wort" and words[places[-1]].key in _GROUPS["FUELL"] | _GROUPS["START"]:
                places.pop()
            if places and (strong or places[0] > about) and (not best or strong > best[0] or (strong == best[0] and len(places) > len(best[1]))):
                best = [strong, places]
        if best:
            heard.text = _capital(self.raw(best[1][0], best[1][-1] + 1))[:150]

    def _people(self, person):
        if self.has("STAMMGAST"):
            keys = [w.key for w in self.words if not w.used]
            return "stammgast_weg" if self.has("WEG", "NIMM") or (self.has("NEGATION") and "mehr" in keys) or "raus" in keys else "stammgast"
        if self.has("SHOUTOUT") or (person and self.words[-1].key == "vor" and self.exact("stel", "stele") and not self.exact("dich", "euch")) or (person and self.exact("so") and len(self.words) <= 2):
            return "shoutout"
        if self.exact("ich") and self.exact("kan") and self.has("SENDEN") and self.has("LINK", "LINKS") and not self.links and not self.exact("haben", "mir", "den", "dein", "deinen"):
            self.asks_permission = True  # "kann ich hier links posten"
            return ""
        if self.exact("ich") and self.has("DARF", "ERLAUBEN"):
            if self.exact("haben", "sehen", "bekomen"):
                return "link" if self.has("LINK") or self.links else ""
            self.asks_permission = True
            return ""
        if person and (self.has("ERLAUBEN") or (self.has("LINK", "LINKS") and (self.has("DARF") or self.exact("las", "last")))):
            return "erlauben"
        return "erlauben" if self.has("ERLAUBEN") else ""

    def _cannot_change(self):
        self.heard.extra["warum"] = "titel"
        return ""

    def _information(self):
        keys = [w.key for w in self.words]
        if self.asks_permission:  # "darf ich einen link posten"
            return ""
        if self.has("LAUFZEIT") or (self.has("LAEUFT") or {"live", "life", "stream"}.intersection(keys)) and (self.exact("lange", "lang", "seit") or "wan" in keys):
            # "wann ist der nächste stream", "wann endet der stream": that we do not know
            return "" if "wan" in keys and self.exact("nachste", "nachsten", "nachster", "endet", "ende", "aus", "schlus", "vorbei", "wider", "morgen") else "laufzeit"
        if self.has("ZUSCHAUER") and not self.has("LINK"):
            return "zuschauer"
        if self.exact("wieviel", "viele", "viel") and "wie" in keys and self.exact("leute", "da", "personen"):
            return "zuschauer"
        if self.has("LINKS") or (self.has("LINK") and self.exact("welche", "ale")):
            if not self.links:
                if self.has("SENDEN"):
                    self.heard.extra["alle"] = True
                return "links"
        if self.has("LINK") or self.links:
            if self.has("WEG") or (self.has("NEGATION") and not self.exact("find", "finde", "finden")):
                self.heard.extra["warum"] = "verneint"  # "lösch den link", "schick nicht den link"
                return ""
            self.heard.link = self.links[0] if self.links else ""
            if len(self.links) > 1:
                self.heard.extra["links"] = list(self.links)
            if self.asked:
                self.heard.extra["gesucht"] = self.asked
            return "link"
        if self.has("TITEL") or ("worum" in keys and self.exact("geht", "gehts")):
            return self._cannot_change() if self.exact("ander", "andern", "andere", "setz", "setze", "stel", "stele", "mach") else "titel"
        if self.has("SPIEL"):
            if self.exact("ander", "andern", "andere", "setz", "setze", "stel", "stele") or (self.exact("mach") and "auf" in keys):
                return self._cannot_change()
            return "" if self.exact("musik", "lied", "song") else "spiel"
        if self.has("BEFEHL"):
            return "befehle"
        return ""

    def _talk(self):
        keys = [w.key for w in self.words]
        if self.has("WITZ") or ("lustiges" in keys):
            return "witz"
        if "bist" in keys and ("wer" in keys or "was" in keys) or self.exact("stel", "stele") and self.exact("dich", "euch") and "vor" in keys:
            return "wer_bist_du"
        if self.has("HILFE") or ("was" in keys and (self.exact("kanst", "kanste", "konen") or "machst" in keys)):
            return "was_kannst_du"
        if self.has("DANKE"):
            return "danke"
        if ("wie" in keys and ("gehts" in keys or "geht" in keys) or keys[:2] == ["was", "geht"]
                or keys == ["ales", "klar"] and self.text.rstrip().endswith("?")):
            self.heard.extra["wie_gehts"] = True
            return "hallo"
        if len(keys) <= 5 and ("bist" in keys and self.exact("da", "wach", "online", "on") or "horst" in keys and self.exact("mich", "uns", "mi")
                               or self.exact("lebst", "funktionierst") or keys[:1] == ["test"] or keys in (["on"], ["online"])):
            self.heard.extra["da"] = True  # "bist du da?": the first thing everybody tries
            return "hallo"
        if keys and not any(w.name for w in self.words) and (keys[0] in _BYE - {"bis", "bald", "dan", "spater"} or keys[0] == "bis" and len(keys) == 2 and keys[1] in _BYE | {"morgen", "gleich"}):
            self.heard.extra["gruss"] = "tschuess"
            return "hallo"
        if (self.has("HALLO") or (self.has("TAGESZEIT") and self.exact("guten", "gute", "guden"))) and len(self.words) <= 5:
            return "hallo"
        if self.exact(*_GROUPS["GUT"]) and len(self.words) <= 5 and not self.has("NEGATION"):
            self.heard.extra["lob"] = True
            return "danke"
        return ""


def understand(text, *, links=(), names=()):
    """What somebody wants from Jarvis or Ultron, or None if neither is addressed.

    links: [{name, words, url, main}]; names: viewers seen lately, exactly as they are written.
    Heard.target is the name as typed (or as known, if it is exactly the same). In `extra`:
      mehrere   [names]: more than one person was named
      unsicher  True: the name was guessed from the sentence, ask when it is about a punishment
      gesucht   name of a link that is not in the list; links [names]: several links at once
      aendern   True: change a command that already exists
      dazu      True: add the time to the pause that is running ("verlänger die Pause um 5 Minuten")
      alle      True: "schick meine links", the addresses are wanted and not only the names
      warum     for "unklar": verneint | frage | bedingung | spaeter | erzaehlt | ruhe
      gruss     "nacht" | "tschuess"; wie_gehts True; da True ("bist du da?"); lob True (with danke)
    """
    text = plain(text)
    words = _words(text, names)
    found = _address(text, words)
    if not found:
        return None
    persona, opening, words, front = found
    if not words or all(w.kind == "wort" and w.key in _TRAILERS for w in words):
        thanks = any(w.is_("DANKE") for w in [*opening, *words])
        heard = Heard("danke" if thanks else "hallo", persona, score=1.0)
    else:
        heard = _Request(text, persona, words, front, links).decide()
        if heard and heard.intent == "unklar" and "warum" not in heard.extra and any(w.is_("DANKE") for w in opening):
            heard.intent = "danke"
    if heard and heard.intent == "hallo" and any(w.key == "nacht" for w in [*opening, *words]):
        heard.extra["gruss"] = "nacht"
    elif heard and heard.intent == "hallo" and any(w.key in _BYE for w in opening):
        heard.extra["gruss"] = "tschuess"
    return heard


def giveaway_details(text):
    """For "!gewinnspiel Steam Key 5 min !win": prize, time, word and winners."""
    text = "gewinnspiel " + plain(text)
    request = _Request(text, "jarvis", _words(text), True, ())
    request._prize()
    return request.heard
