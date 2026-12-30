"""One place for names, defaults and validation. Used by the chat worker and by the website."""
from __future__ import annotations

import copy
import re
from urllib.parse import urlsplit

PLATFORMS = {"twitch": "Twitch", "youtube": "YouTube"}
PERSONAS = {"jarvis": "Jarvis", "ultron": "Ultron"}
# Ordered from least to most trusted. A higher level includes every lower one.
LEVELS = ("alle", "stamm", "abo", "vip", "mod", "besitzer")
LEVEL_LABELS = {
    "alle": "Alle im Chat", "stamm": "Stammgäste", "abo": "Abonnenten und Kanalmitglieder",
    "vip": "VIPs", "mod": "Moderatoren", "besitzer": "Nur du selbst",
}
# One connected account per slot. "kanal" is the streamer's own account.
SLOTS = {
    "twitch:kanal": ("twitch", "kanal", "Dein Twitch-Kanal"),
    "twitch:jarvis": ("twitch", "jarvis", "Twitch-Konto für Jarvis"),
    "twitch:ultron": ("twitch", "ultron", "Twitch-Konto für Ultron"),
    "youtube:kanal": ("youtube", "kanal", "Dein YouTube-Kanal"),
    "youtube:jarvis": ("youtube", "jarvis", "YouTube-Konto für Jarvis"),
    "youtube:ultron": ("youtube", "ultron", "YouTube-Konto für Ultron"),
}
VARIABLES = {
    "{user}": "Name der Person, die geschrieben hat",
    "{ziel}": "Name hinter dem Befehl, zum Beispiel bei !so Name",
    "{text}": "Alles, was hinter dem Befehl steht",
    "{kanal}": "Name des Kanals",
    "{titel}": "Aktueller Streamtitel",
    "{spiel}": "Aktuelles Spiel oder Thema",
    "{laufzeit}": "Wie lange der Stream schon läuft",
    "{zuschauer}": "Aktuelle Zuschauerzahl",
    "{anzahl}": "Wie oft dieser Befehl schon benutzt wurde",
    "{zufall:1-100}": "Eine Zufallszahl zwischen den beiden Werten",
    "{link:discord}": "Ein Link aus deiner Linkliste",
}
FILTERS = {
    "links": ("Fremde Links", "Links dürfen nur Leute posten, denen du das erlaubst."),
    "woerter": ("Verbotene Wörter", "Nachrichten mit Wörtern von deiner Liste verschwinden."),
    "gross": ("Alles in Großbuchstaben", "Lange Nachrichten fast nur in Großbuchstaben."),
    "zeichen": ("Zeichen-Spam", "Sehr viele Sonderzeichen hintereinander."),
    "emotes": ("Emote-Flut", "Zu viele Emotes oder Emojis in einer Nachricht."),
    "wiederholung": ("Immer dieselbe Nachricht", "Dieselbe Nachricht immer wieder."),
    "laenge": ("Sehr lange Nachrichten", "Nachrichten über einer bestimmten Länge."),
}
# What Jarvis and Ultron do: id -> (who, label, help, example). Every task belongs to one of them.
# A bot can be switched off for one platform (settings "bots"), a task for both platforms (settings "aufgaben").
TASKS = {
    "befehle": ("jarvis", "Befehle beantworten", "Jemand schreibt einen Befehl und bekommt deine Antwort. Ist Jarvis irgendwo aus, antwortet dort Ultron.", "!discord"),
    "links": ("jarvis", "Links schicken", "Jarvis schickt einen Link aus deiner Liste, wenn jemand danach fragt.", "Jarvis, schick den Link."),
    "gewinnspiel": ("jarvis", "Gewinnspiele machen", "Jarvis startet das Gewinnspiel, zählt alle mit und zieht den Gewinner.", "Jarvis, starte ein Gewinnspiel für einen Skin."),
    "automatisch": ("jarvis", "Automatische Nachrichten", "Deine fertigen Nachrichten kommen von allein in den Chat. Ist Jarvis irgendwo aus, schreibt sie dort Ultron.", "Folgt mir auch auf Instagram!"),
    "plaudern": ("jarvis", "Plaudern", "Er grüßt zurück, beantwortet kleine Fragen und erzählt Witze.", "Jarvis, erzähl einen Witz."),
    "schutz": ("ultron", "Chat sauber halten", "Ultron entfernt Nachrichten, die gegen deine Regeln sind. Zum Beispiel fremde Links.", "Schaut mal auf example.com"),
    "pausen": ("ultron", "Pausen geben", "Wer eine Pause (Timeout) hat, darf kurz nicht schreiben. Ist das aus, entfernt Ultron nur noch Nachrichten.", "Ultron, gib Max 5 Minuten Pause."),
    "bann": ("ultron", "Leute ganz rauswerfen", "Ultron wirft jemanden aus dem Chat (Bann). Das macht er nie von allein, nur wenn du es sagst.", "Ultron, bann Max."),
    "zuruf": ("beide", "Auf dich hören", "Du sprichst Jarvis oder Ultron einfach mit Namen an und sagst, was sie tun sollen.", "Jarvis, zieh den Gewinner."),
}
# These two are older than the others and have a switch of their own in the settings.
OWN_SWITCH = {"plaudern": "plaudern_aktiv", "zuruf": "zuruf_aktiv"}
# What happens for the first, second and every further violation (seconds; 0 = only delete).
DEFAULT_STEPS = [0, 60, 600]
MAX_TIMEOUT = 14 * 24 * 3600
CHAT_LIMIT = {"twitch": 500, "youtube": 200}

DEFAULT_SETTINGS = {
    "aktiv": True,
    # Who is there on which platform, and what the two do at all.
    "bots": {platform: {persona: True for persona in PERSONAS} for platform in PLATFORMS},
    "aufgaben": {task: True for task in TASKS if task not in OWN_SWITCH},
    "kanalname": "",
    "befehlszeichen": "!",
    # Natural requests such as "Jarvis, schick mal bitte meinen Link rein".
    "zuruf_aktiv": True,
    "zuruf_stufe": "mod",
    "plaudern_aktiv": True,
    "namen_zeigen": "auto",  # auto | immer | nie: "Jarvis:" in front of a message
    "nur_wenn_live": False,
    "ansagen": {
        "pause_start": "@{user} hat jetzt {dauer} Pause. Grund: {grund}",
        "pause_ende": "@{user}, deine Pause ist vorbei. Schön, dass du wieder da bist!",
        "pause_aufgehoben": "@{user}, deine Pause wurde aufgehoben. Weiter geht's!",
        "geloescht": "@{user}, diese Nachricht habe ich entfernt: {grund}",
        "bann": "{user} wurde aus dem Chat entfernt. Grund: {grund}",
        "entbannt": "{user} darf wieder mitschreiben.",
        "gewinnspiel_start": "Gewinnspiel! Es gibt: {preis}. Schreib {stichwort} in den Chat. Du hast {dauer} Zeit.",
        "gewinnspiel_ende": "Glückwunsch {gewinner}! Du hast gewonnen: {preis}",
        "gewinnspiel_leer": "Das Gewinnspiel ist vorbei. Leider hat niemand mitgemacht.",
        "live_start": "",
        "shoutout": "Schaut mal bei {ziel} vorbei: {url}",
    },
    "ansagen_aktiv": {
        "pause_start": True, "pause_ende": True, "pause_aufgehoben": True, "geloescht": True,
        "bann": True, "entbannt": True, "gewinnspiel_start": True, "gewinnspiel_ende": True,
        "gewinnspiel_leer": True, "live_start": False, "shoutout": True,
    },
    "schutz": {
        "links": {"aktiv": True, "frei_ab": "abo", "erlaubt": ["youtube.com", "youtu.be", "twitch.tv", "discord.gg"], "stufen": [0, 60, 600]},
        "woerter": {"aktiv": True, "frei_ab": "mod", "liste": [], "stufen": [0, 300, 1800]},
        "gross": {"aktiv": False, "frei_ab": "vip", "ab_zeichen": 15, "prozent": 80, "stufen": [0, 60, 600]},
        "zeichen": {"aktiv": False, "frei_ab": "vip", "ab_zeichen": 15, "prozent": 60, "stufen": [0, 60, 600]},
        "emotes": {"aktiv": False, "frei_ab": "abo", "hoechstens": 12, "stufen": [0, 60, 600]},
        "wiederholung": {"aktiv": True, "frei_ab": "vip", "anzahl": 3, "sekunden": 60, "stufen": [0, 60, 600]},
        "laenge": {"aktiv": False, "frei_ab": "vip", "hoechstens": 350, "stufen": [0, 60, 600]},
    },
    "stammgast_ab_nachrichten": 0,  # 0 = only by hand
    "nie_bestrafen": [],            # names that no filter and no request may punish
}
# Speaker per announcement: Ultron sets limits, Jarvis helps.
SPEAKER = {"pause_start": "ultron", "geloescht": "ultron", "bann": "ultron",
           "pause_ende": "jarvis", "pause_aufgehoben": "jarvis", "entbannt": "jarvis",
           "gewinnspiel_start": "jarvis", "gewinnspiel_ende": "jarvis", "gewinnspiel_leer": "jarvis",
           "live_start": "jarvis", "shoutout": "jarvis"}
RESERVED_COMMANDS = {"befehl", "befehle", "pause", "timeout", "untimeout", "bann", "ban", "entbannen", "unban",
                     "erlauben", "permit", "gewinnspiel", "giveaway", "ziehen", "stammgast"}
STARTER_COMMANDS = [
    {"name": "discord", "aliases": ["dc"], "reply": "Hier geht's zu unserem Discord: {link:discord}", "persona": "jarvis", "level": "alle", "cooldown": 15},
    {"name": "laufzeit", "aliases": ["uptime"], "reply": "{kanal} ist seit {laufzeit} live.", "persona": "jarvis", "level": "alle", "cooldown": 15},
    {"name": "titel", "aliases": ["title"], "reply": "Heute: {titel}", "persona": "jarvis", "level": "alle", "cooldown": 15},
    {"name": "spiel", "aliases": ["game"], "reply": "Gerade läuft: {spiel}", "persona": "jarvis", "level": "alle", "cooldown": 15},
    {"name": "so", "aliases": ["shoutout"], "reply": "Schaut mal bei {ziel} vorbei: https://twitch.tv/{ziel}", "persona": "jarvis", "level": "mod", "cooldown": 5},
]


class InputError(ValueError):
    """A message that can be shown to the person as is."""


def text_field(value, label, limit, *, empty=False):
    if not isinstance(value, str):
        raise InputError(f"{label}: Bitte Text eingeben.")
    value = value.encode("utf-8", "ignore").decode("utf-8")  # Half an emoji, cut off while typing.
    value = re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", "", value.replace("\r", "")).strip()
    if not value and not empty:
        raise InputError(f"{label}: Dieses Feld darf nicht leer sein.")
    if len(value) > limit:
        raise InputError(f"{label}: Höchstens {limit} Zeichen, das sind gerade {len(value)}.")
    return value


def whole(value, label, low, high):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or int(value) != value:
        raise InputError(f"{label}: Bitte eine ganze Zahl eingeben.")
    if not low <= value <= high:
        raise InputError(f"{label}: Bitte eine Zahl von {low} bis {high} eingeben.")
    return int(value)


def choice(value, label, options):
    if value not in options:
        raise InputError(f"{label}: Diese Auswahl gibt es nicht.")
    return value


def flag(value, label):
    if not isinstance(value, bool):
        raise InputError(f"{label}: Bitte an oder aus wählen.")
    return value


def platforms(value):
    """An empty list means every connected platform."""
    if value is None:
        return []
    if not isinstance(value, list) or any(p not in PLATFORMS for p in value):
        raise InputError("Plattform: Diese Auswahl gibt es nicht.")
    return [p for p in PLATFORMS if p in value]


def command_name(value, label="Befehl"):
    name = text_field(value, label, 30).lstrip("!").casefold()
    if not re.fullmatch(r"[a-z0-9äöüß_-]{1,25}", name):
        raise InputError(f"{label}: Bitte ein einzelnes Wort aus Buchstaben und Zahlen, zum Beispiel discord.")
    return name


def web_link(value, label="Link"):
    value = text_field(value, label, 300)
    if "://" not in value:
        value = "https://" + value
    parts = urlsplit(value)
    if parts.scheme not in {"http", "https"} or not parts.hostname or "." not in parts.hostname or parts.username or parts.password or re.search(r"\s", value):
        raise InputError(f"{label}: Das sieht nicht wie eine Internetadresse aus. Beispiel: https://discord.gg/abc")
    return value


def validate_command(data):
    if not isinstance(data, dict):
        raise InputError("Befehl: Bitte die Felder ausfüllen.")
    name = command_name(data.get("name", ""))
    aliases = data.get("aliases") or []
    if not isinstance(aliases, list) or len(aliases) > 10:
        raise InputError("Andere Namen: Höchstens zehn Stück.")
    aliases = [a for a in dict.fromkeys(command_name(a, "Anderer Name") for a in aliases) if a != name]
    if RESERVED_COMMANDS.intersection([name, *aliases]):
        raise InputError("Diesen Namen braucht der Bot selbst. Bitte einen anderen nehmen.")
    return {
        "name": name, "aliases": aliases,
        "reply": text_field(data.get("reply", ""), "Antwort", 450),
        "persona": choice(data.get("persona", "jarvis"), "Wer antwortet", PERSONAS),
        "level": choice(data.get("level", "alle"), "Wer darf", LEVELS),
        "cooldown": whole(data.get("cooldown", 10), "Wartezeit", 0, 3600),
        "enabled": flag(data.get("enabled", True), "Eingeschaltet"),
        "platforms": platforms(data.get("platforms")),
    }


def validate_timer(data):
    if not isinstance(data, dict):
        raise InputError("Automatische Nachricht: Bitte die Felder ausfüllen.")
    return {
        "name": text_field(data.get("name", ""), "Name", 60),
        "text": text_field(data.get("text", ""), "Nachricht", 450),
        "persona": choice(data.get("persona", "jarvis"), "Wer schreibt", PERSONAS),
        "minutes": whole(data.get("minutes", 20), "Alle wie viel Minuten", 5, 1440),
        "min_messages": whole(data.get("min_messages", 5), "Mindestens Nachrichten dazwischen", 0, 1000),
        "enabled": flag(data.get("enabled", True), "Eingeschaltet"),
        "platforms": platforms(data.get("platforms")),
    }


def validate_link(data):
    if not isinstance(data, dict):
        raise InputError("Link: Bitte die Felder ausfüllen.")
    words = data.get("words") or []
    if not isinstance(words, list) or len(words) > 12:
        raise InputError("Andere Wörter: Höchstens zwölf Stück.")
    return {
        "name": command_name(data.get("name", ""), "Kurzname"),
        "url": web_link(data.get("url", "")),
        "words": list(dict.fromkeys(text_field(w, "Anderes Wort", 40).casefold() for w in words)),
        "main": flag(data.get("main", False), "Hauptlink"),
    }


def validate_giveaway(data):
    if not isinstance(data, dict):
        raise InputError("Gewinnspiel: Bitte die Felder ausfüllen.")
    keyword = text_field(data.get("keyword", "!mitmachen"), "Stichwort", 25).casefold()
    if re.search(r"\s", keyword):
        raise InputError("Stichwort: Bitte nur ein Wort, zum Beispiel !mitmachen")
    return {
        "prize": text_field(data.get("prize", ""), "Was gibt es zu gewinnen", 150),
        "keyword": keyword,
        "minutes": whole(data.get("minutes", 5), "Dauer in Minuten", 1, 1440),
        "winners": whole(data.get("winners", 1), "Anzahl Gewinner", 1, 20),
        "level": choice(data.get("level", "alle"), "Wer darf mitmachen", LEVELS),
        "platforms": platforms(data.get("platforms")),
    }


def _names(value, label, limit):
    if not isinstance(value, list) or len(value) > limit:
        raise InputError(f"{label}: Höchstens {limit} Einträge.")
    return list(dict.fromkeys(text_field(v, label, 80).lstrip("@").casefold() for v in value if str(v).strip()))


def _filter(key, value, current):
    if not isinstance(value, dict) or set(value) - set(DEFAULT_SETTINGS["schutz"][key]):
        raise InputError(f"{FILTERS[key][0]}: Unbekannte Einstellung.")
    result = {**current, **value}
    title = FILTERS[key][0]
    result["aktiv"] = flag(result["aktiv"], title)
    result["frei_ab"] = choice(result["frei_ab"], title, LEVELS)
    steps = result["stufen"]
    if not isinstance(steps, list) or len(steps) != 3:
        raise InputError(f"{title}: Bitte drei Stufen angeben.")
    result["stufen"] = [whole(s, f"{title}, Pause", 0, MAX_TIMEOUT) for s in steps]
    for field, low, high in (("ab_zeichen", 5, 500), ("prozent", 10, 100), ("hoechstens", 1, 500), ("anzahl", 2, 20), ("sekunden", 5, 3600)):
        if field in result:
            result[field] = whole(result[field], title, low, high)
    if "erlaubt" in result:
        result["erlaubt"] = [re.sub(r"^(https?://)?(www\.)?", "", v).split("/")[0] for v in _names(result["erlaubt"], title, 100)]
    if "liste" in result:
        result["liste"] = _names(result["liste"], title, 500)
    return result


def merge_settings(current, patch):
    """Validate a partial change and return the complete new settings."""
    if not isinstance(patch, dict) or not patch or set(patch) - set(DEFAULT_SETTINGS):
        raise InputError("Diese Einstellung gibt es nicht.")
    result = copy.deepcopy(current)
    for key, value in patch.items():
        if key in {"aktiv", "zuruf_aktiv", "plaudern_aktiv", "nur_wenn_live"}:
            result[key] = flag(value, "Schalter")
        elif key == "kanalname":
            result[key] = text_field(value, "Kanalname", 60, empty=True)
        elif key == "befehlszeichen":
            result[key] = choice(value, "Zeichen vor Befehlen", {"!", "?", "."})
        elif key == "zuruf_stufe":
            result[key] = choice(value, "Wer darf den Bots etwas auftragen", {"vip", "mod", "besitzer"})
        elif key == "namen_zeigen":
            result[key] = choice(value, "Name vor der Nachricht", {"auto", "immer", "nie"})
        elif key == "stammgast_ab_nachrichten":
            result[key] = whole(value, "Stammgast ab", 0, 100000)
        elif key == "nie_bestrafen":
            result[key] = _names(value, "Geschützte Namen", 200)
        elif key == "ansagen":
            if not isinstance(value, dict) or set(value) - set(DEFAULT_SETTINGS["ansagen"]):
                raise InputError("Diese Ansage gibt es nicht.")
            for name, text in value.items():
                result["ansagen"][name] = text_field(text, "Ansage", 400, empty=True)
        elif key == "ansagen_aktiv":
            if not isinstance(value, dict) or set(value) - set(DEFAULT_SETTINGS["ansagen_aktiv"]):
                raise InputError("Diese Ansage gibt es nicht.")
            for name, on in value.items():
                result["ansagen_aktiv"][name] = flag(on, "Ansage")
        elif key == "bots":
            if not isinstance(value, dict) or set(value) - set(PLATFORMS) or any(not isinstance(v, dict) or set(v) - set(PERSONAS) for v in value.values()):
                raise InputError("Jarvis und Ultron: Diese Auswahl gibt es nicht.")
            for platform, change in value.items():
                for persona, on in change.items():
                    result["bots"][platform][persona] = flag(on, f"{PERSONAS[persona]} auf {PLATFORMS[platform]}")
        elif key == "aufgaben":
            if not isinstance(value, dict) or set(value) - set(DEFAULT_SETTINGS["aufgaben"]):
                raise InputError("Diese Aufgabe gibt es nicht.")
            for task, on in value.items():
                result["aufgaben"][task] = flag(on, TASKS[task][1])
        elif key == "schutz":
            if not isinstance(value, dict) or set(value) - set(FILTERS):
                raise InputError("Diesen Schutz gibt es nicht.")
            for name, change in value.items():
                result["schutz"][name] = _filter(name, change, result["schutz"][name])
    return result


def complete_settings(stored):
    """Fill gaps after an update; unknown old keys are ignored."""
    result = copy.deepcopy(DEFAULT_SETTINGS)
    for key, value in (stored or {}).items():
        if key not in result:
            continue
        if isinstance(result[key], dict) and not isinstance(value, dict):
            continue
        if key in {"schutz", "bots"}:
            for name, entry in value.items():
                if name in result[key] and isinstance(entry, dict):
                    result[key][name].update({k: v for k, v in entry.items() if k in result[key][name] and (key != "bots" or isinstance(v, bool))})
        elif isinstance(result[key], dict):
            result[key].update({k: v for k, v in value.items() if k in result[key] and (key != "aufgaben" or isinstance(v, bool))})
        else:
            result[key] = value
    return result


def voice(settings, platform, persona="jarvis"):
    """Who speaks for `persona` on this platform: he himself, the other one while he is switched off there, "" if both are off."""
    on = settings["bots"][platform]
    return next((one for one in (persona, *PERSONAS) if on.get(one)), "")


def may_say(settings, platform, action):
    """Ask right before a message goes out. It may have waited its turn for many seconds, and meanwhile somebody pressed the emergency stop."""
    return bool(settings["bots"][platform].get(action.persona)) and (settings["aktiv"] or action.website)


def level_at_least(level, needed):
    return LEVELS.index(level) >= LEVELS.index(needed)


def duration_text(seconds):
    seconds = max(0, int(seconds))
    for size, one, many in ((86400, "Tag", "Tage"), (3600, "Stunde", "Stunden"), (60, "Minute", "Minuten")):
        if seconds >= size and seconds % size == 0:
            amount = seconds // size
            return f"{amount} {one if amount == 1 else many}"
    if seconds >= 3600:
        return f"{seconds // 3600} Std. {seconds % 3600 // 60} Min."
    if seconds >= 60:
        return f"{seconds // 60} Min. {seconds % 60} Sek."
    return f"{seconds} Sekunde{'' if seconds == 1 else 'n'}"


def catalog():
    """Everything the website needs to build its forms."""
    return {
        "platforms": PLATFORMS, "personas": PERSONAS, "levels": [{"id": k, "label": LEVEL_LABELS[k]} for k in LEVELS],
        "slots": [{"id": k, "platform": p, "role": r, "label": label} for k, (p, r, label) in SLOTS.items()],
        "variables": VARIABLES, "filters": {k: {"label": a, "help": b} for k, (a, b) in FILTERS.items()},
        "aufgaben": [{"id": k, "persona": who, "label": label, "help": text, "beispiel": example, **({"setting": OWN_SWITCH[k]} if k in OWN_SWITCH else {})}
                     for k, (who, label, text, example) in TASKS.items()],
        "speaker": SPEAKER, "chat_limit": CHAT_LIMIT, "reserved": sorted(RESERVED_COMMANDS), "defaults": DEFAULT_SETTINGS,
    }
