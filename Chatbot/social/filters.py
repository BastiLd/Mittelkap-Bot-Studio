"""The seven protection rules. Only looks at one message, never punishes by itself."""
from __future__ import annotations

import re
import unicodedata
from functools import lru_cache

from .language import fold
from .schema import level_at_least

# Endings that are common for real sites. Words that also start a sentence ("Hallo.Es geht") are handled apart.
_ENDINGS = frozenset("""com net org de at ch eu li io gg tv me ly to cc co uk us info biz xyz shop online site store app dev link live stream club top fun
    win ru su cn jp kr in it is fr es nl be pl cz sk hu ro bg gr tr se no dk fi pt br ar mx ca au nz za ua by kz ir id ph vn th my sg hk tw im am la gl gd vc ws
    ai so sh st tk ml ga cf gq pw icu vip bet casino poker games game chat email website web space tech world today news media video movie porn sex xxx
    cam click download zip mov cash money loans finance credit crypto nft market sale deals gift gifts promo bio page pro ltd agency network group zone quest sbs cfd cyou monster buzz bond gle fyi ink moe wiki bid loan webcam ee lt lv hr rs mx cl
    life love rocks ninja guru wtf lol party social center cloud host hosting blog art design tel mobi name jobs travel edu gov int cat asia""".split())
# Short words that people also type directly after a full stop.
_SENTENCE = frozenset("es in so am im it is be no la my st id by to me us at do ga game games chat live link stream top fun win love web name today news lol wtf app pro cat art "
                      "quest monster buzz bond fyi ink moe wiki bid loan webcam ee lt lv hr rs mx cl".split())
# "nice.gg" means "good game", "freeskins.gg" is an address.
_GOOD_GAME = frozenset(fold(w) for w in """nice gut ok okay ja nein lol wp game games runde gewonnen verloren vorbei stark super krass cool geil schade fertig spiel war glueck
    knapp easy ez haha hahaha match sieg win top hammer wow danke jungs leute team""".split())
# Accepted when somebody hides the dot: "example . com", "example punkt com".
_HIDDEN = r"com|net|org|de|at|ch|eu|ru|xyz|io|to|tv|me|ly|shop|online|site|store|club|biz|info|co|cc"
_HIDDEN_AFTER_SPACE = r"com|net|org|ru|xyz|io"
_LABEL = r"\w(?:[\w\-]{0,61}\w)?"  # also "a_b" and foreign letters that only look like ours
_URL = re.compile(r"(?i)\bh(?:tt|xx)ps?\s?:\s?/\s?/\s?([^\s/?#\\]+)([^\s]*)")
_DOMAIN = re.compile(rf"(?i)(?<![\w@])(?<!\w[.\-])((?:{_LABEL}\.)+)([a-z]{{2,24}})(?![\w\-])(?!\.[a-z0-9])(:\d+)?(/[^\s]*)?")
_DOT = r"(?:\s+\.\s*|\s*[(\[{]\s*(?:\.|dot|punkt|p)\s*[)\]}]\s*|\s+(?:dot|punkt)\s+)"
_TRICK = re.compile(rf"(?i)(?<![\w@.\-])((?:www{_DOT})?[a-z0-9äöüß][a-z0-9äöüß\-]{{1,61}}){_DOT}({_HIDDEN})(?![\w\-])\s*(/\s*[^\s]+)?")
_TRICK_AFTER = re.compile(rf"(?<![\w@.\-])([a-z0-9äöüß][a-z0-9äöüß\-]{{2,61}})\.\s+({_HIDDEN_AFTER_SPACE})(?![\w\-])\s*(/\s*[^\s]+)?")
_TRICK_GG = re.compile(rf"(?i)(?<![\w@.\-])(discord|dsc)(?:{_DOT}|\.\s*)(gg|com|me|io)(?![\w\-])\s*(?:/|slash|schrägstrich)?\s*([\w\-]*)")
_LETTER_BY_LETTER = re.compile(r"(?<!\w)(?:\w[ ]){2,}\w(?!\w)")
_MARKS = str.maketrans({"。": ".", "․": ".", "‧": ".", "．": ".", "·": ".", "／": "/", "∕": "/", "⁄": "/", "：": ":"})
_EMOJI = re.compile("(?:[\U0001F1E6-\U0001F1FF]{2})|(?:[\u2600-\u27BF\u2B00-\u2BFF\u2300-\u23FF\U0001F000-\U0001FAFF][\uFE0F\U0001F3FB-\U0001F3FF]*"
                    "(?:\u200D[\u2600-\u27BF\U0001F000-\U0001FAFF][\uFE0F\U0001F3FB-\U0001F3FF]*)*)")
REASONS = {"links": "fremder Link", "woerter": "verbotenes Wort", "gross": "zu viele Großbuchstaben", "zeichen": "zu viele Sonderzeichen",
           "emotes": "zu viele Emotes", "wiederholung": "immer dieselbe Nachricht", "laenge": "zu lange Nachricht"}
ORDER = ("woerter", "links", "wiederholung", "gross", "zeichen", "emotes", "laenge")


def _clean(text):
    text = unicodedata.normalize("NFKC", str(text).translate(_MARKS))
    return re.sub(r"[\u00ad\u200b-\u200f\u202a-\u202e\u2060-\u2069\ufeff]", "", text)


# --- links ------------------------------------------------------------------------------
def _host(value):
    host = value.rsplit("@", 1)[-1].split(":")[0].strip(".,;!?)('\"<>").casefold()
    return host.removeprefix("www.")


def find_links(text):
    """Every web address in the text as (host, path), also badly hidden ones."""
    text = _clean(text)
    found = []

    def take(host, path=""):
        host = _host(host)
        if host and (host, path) not in found:
            found.append((host, path))

    def plain_addresses(part):
        for match in _URL.finditer(part):
            if len(_host(match.group(1))) > 2:
                take(match.group(1), match.group(2) or "")
        for match in _DOMAIN.finditer(_URL.sub(" ", part)):
            labels, ending, path = match.group(1), match.group(2), match.group(4) or ""
            name = labels.rstrip(".").split(".")[-1]
            if ending.casefold() not in _ENDINGS or not re.search(r"[^\W\d_]", labels):
                continue
            if len(name) < 2 and not (path or (name + "." + ending).casefold() in {"t.me", "t.co", "x.com", "g.co"}):
                continue  # "z.b", "d.h"
            web = labels.casefold().startswith("www.")
            if not web and len(path) < 2:
                if ending.casefold() == "gg" and labels.count(".") == 1 and fold(name) in _GOOD_GAME:
                    continue
                after = part[match.end():].lstrip(" ")
                if ending[0].isupper() and ending[1:].islower() and not name.isupper():
                    if ending.casefold() in _SENTENCE or not name[0].isupper() and after:
                        continue  # "Hallo.Es geht mir gut", "ja.Info kommt"
                if ending.casefold() in _SENTENCE and after[:1].isalnum() and not re.search(r"[-\d]", name) and labels.count(".") == 1:
                    continue  # "bin da.in 5 min gehts los"
            take(labels + ending, path)

    plain_addresses(text)
    for pattern in (_TRICK, _TRICK_AFTER, _TRICK_GG):
        for match in pattern.finditer(text):
            take(re.sub(rf"(?i)^www{_DOT}", "", match.group(1)) + "." + match.group(2), "/" + (match.group(3) or "").strip(" /") if match.group(3) else "")
    if _LETTER_BY_LETTER.search(text):  # "e x a m p l e . c o m"
        together = _LETTER_BY_LETTER.sub(lambda m: m.group().replace(" ", ""), text)
        together = re.sub(r"\s*\.\s*", ".", together)
        for match in _DOMAIN.finditer(together):
            if match.group(2).casefold() in _HIDDEN.split("|") and len(match.group(1)) > 3:
                take(match.group(1) + match.group(2), match.group(4) or "")
    return found


def foreign_link(text, allowed, own=()):
    """The first address that is neither allowed nor one of the streamer's own links, or ""."""
    allowed = [a.casefold().removeprefix("www.") for a in allowed if a]
    mine = [re.sub(r"(?i)^(?:https?://)?(?:www\.)?", "", url).rstrip("/").casefold() for url in own if url]
    for host, path in find_links(text):
        if any(host == a or host.endswith("." + a) for a in allowed):
            continue
        address = (host + path).rstrip("/").casefold()
        if any(address == m or address.startswith((m + "/", m + "?")) for m in mine):
            continue
        return host
    return ""


# --- forbidden words ----------------------------------------------------------------------
_LEET = {"a": "a4@", "b": "b8", "e": "e3€", "g": "g9", "i": "i1!|", "l": "l1|", "o": "o0", "s": "s5$", "t": "t7", "z": "z2"}

# Cyrillic and Greek letters that look like ours.
_LOOKALIKES = str.maketrans("аеорсухіјѕԁһкмтвнαεοικνρτυχı", "aeopcyxijsdhkmtbhaeoikvptuxi")


@lru_cache(maxsize=2000)
def _word_pattern(entry):
    """Whole words only. "word*" also finds longer words that begin with it."""
    begins, ends = entry.startswith("*"), entry.endswith("*")
    body = unicodedata.normalize("NFKC", entry.strip("*").casefold()).strip()
    if not body:
        return None
    parts = []
    for match in re.finditer(r"(.)\1*", body):
        letter, amount = match.group(1), len(match.group())
        if letter.isspace():
            parts.append(r"[\s_\-.]+")
            continue
        options = {"ä": "(?:ä|ae)", "ö": "(?:ö|oe)", "ü": "(?:ü|ue)", "ß": "(?:ß|ss)"}.get(letter)
        one = options or (f"[{re.escape(_LEET[letter])}]" if letter in _LEET else re.escape(letter))
        # "ass" must stay different from "as", therefore a doubled letter has to be doubled.
        parts.append(f"{one}{{{amount},}}" if amount > 1 else f"{one}+")
    between = r"[.\-_*~'’]{0,3}"
    pattern = between.join(parts).replace(rf"{between}[\s_\-.]+{between}", r"[\s_\-.]+")
    edge = r"[^\W_]"
    return re.compile(("" if begins else rf"(?<!{edge})") + pattern + ("" if ends else rf"(?!{edge})"))


def forbidden_word(text, entries):
    text = _clean(text).casefold()
    variants = [text]
    if _LETTER_BY_LETTER.search(text):
        variants.append(_LETTER_BY_LETTER.sub(lambda m: m.group().replace(" ", ""), text))
    bare = "".join(c for c in text if unicodedata.category(c) != "Mn").translate(_LOOKALIKES)  # also without strokes through the letters
    if bare != text:
        variants.append(bare)
    for entry in entries:
        pattern = _word_pattern(entry)
        if pattern and any(pattern.search(v) for v in variants):
            return entry
    return ""


# --- how something is written ---------------------------------------------------------------
def same_text(text):
    """What counts as "the same message": case, spaces and repeated signs do not matter."""
    return re.sub(r"[\W_]+", "", fold(_clean(text))) or re.sub(r"\s+", "", _clean(text))[:80]


def _without_names(text):
    return re.sub(r"https?://\S+|@\S+", " ", text)


def _too_loud(text, rule):
    letters = [c for c in _without_names(text) if c.isalpha() and c.upper() != c.lower()]
    return len(letters) >= rule["ab_zeichen"] and sum(c.isupper() for c in letters) * 100 >= rule["prozent"] * len(letters)


def _too_many_signs(text, rule):
    text = re.sub(r"\s+", "", _EMOJI.sub("", _without_names(text)))
    signs = sum(not c.isalnum() and c not in "\u200d\ufe0f" for c in text)
    return len(text) >= rule["ab_zeichen"] and signs * 100 >= rule["prozent"] * len(text)


def count_emotes(message):
    return message.emotes + len(_EMOJI.findall(message.text))


def _repeated(message, rule, history):
    now, mine = message.created, same_text(message.text)
    if not mine:
        return False
    earlier = sum(1 for when, text in history if (not now or now - when <= rule["sekunden"]) and same_text(text) == mine)
    return earlier + 1 >= rule["anzahl"]


def check(message, settings, history=(), *, skip=(), own_links=()):
    """(rule, reason) for the first rule that is broken, else None.

    history: (time, text) of earlier messages by the same person, without this one.
    skip: rules that do not count this time, for example "links" after "Jarvis, erlaub Max einen Link".
    own_links: addresses from the streamer's link list; everybody may post them.
    """
    if message.own_bot or level_at_least(message.level, "mod"):
        return None
    protected = {n.lstrip("@").casefold() for n in settings["nie_bestrafen"]}
    if message.name.lstrip("@").casefold() in protected or (message.login and message.login.casefold() in protected):
        return None
    for key in ORDER:
        rule = settings["schutz"][key]
        if key in skip or not rule["aktiv"] or level_at_least(message.level, rule["frei_ab"]):
            continue
        broken = (foreign_link(message.text, rule["erlaubt"], own_links) if key == "links"
                  else forbidden_word(message.text, rule["liste"]) if key == "woerter"
                  else _repeated(message, rule, history) if key == "wiederholung"
                  else _too_loud(message.text, rule) if key == "gross"
                  else _too_many_signs(message.text, rule) if key == "zeichen"
                  else count_emotes(message) > rule["hoechstens"] if key == "emotes"
                  else len(message.text) > rule["hoechstens"])
        if broken:
            return key, REASONS[key]
    return None
