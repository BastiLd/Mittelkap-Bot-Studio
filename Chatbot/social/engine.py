"""The rules behind Jarvis and Ultron: turns chat messages into a list of actions.

No network. Everything that has to survive a restart goes through the store, short-lived
things (cooldowns, open questions, permissions for one link) stay in memory.
"""
from __future__ import annotations

import random
import re
import time
import unicodedata
from collections import OrderedDict, deque
from dataclasses import replace

from . import filters, schema
from .core import Action, ChatMessage, Heard, StreamInfo
from .language import CHANGING, TALK, distance, fold, giveaway_details, mentions, named, plain, read_duration, similar, understand
from .oversight import Oversight

DEFAULT_PAUSE = 300          # "gib Max eine Pause" without a time
LONGEST_PAUSE = {"youtube": 24 * 3600}  # YouTube allows one day at most
PERMIT_SECONDS = 60
QUESTION_SECONDS = 45        # how long "ja" answers "Meinst du ...?"
QUIET_BELOW = 10             # shorter pauses are not announced
LATE = 600                   # pauses that ended longer ago are closed without a word
SELF_LIMIT, SELF_WINDOW = 15, 30
VIEWER_LIMIT = 10            # what viewers can cause; the rest stays free for the team and announcements
GIVE_UP = 86400              # a giveaway waits this long for its chat to come back
KEYWORD = "!mitmachen"
SAY_AGAIN = 60               # how often the team hears in the chat that something is switched off
# What an order or a question needs: (task that must be switched on, bot whose work it is). Without a bot either of them does it:
# what the streamer has set up himself still works, and whoever is there may always let people back in.
WORK = {"link": ("links", "jarvis"), "links": ("links", "jarvis"), "befehle": ("befehle", ""), "befehl_neu": ("befehle", ""), "befehl_weg": ("befehle", ""),
        "pause": ("pausen", "ultron"), "bann": ("bann", "ultron"), "loeschen": ("", "ultron"), "shoutout": ("", "jarvis"),
        **{f"gewinnspiel_{step}": ("gewinnspiel", "jarvis") for step in ("start", "ende", "neu", "abbruch", "stand")}}
WHOSE = {"links": "Links schickt nur Jarvis.", "gewinnspiel": "Gewinnspiele macht nur Jarvis.", "shoutout": "Andere Kanäle empfiehlt nur Jarvis.",
         "pausen": "Pausen gibt nur Ultron.", "bann": "Sperren kann nur Ultron.", "loeschen": "Nachrichten entfernt nur Ultron."}
TASK_OFF = {"befehle": "Befehle sind gerade ausgeschaltet.", "links": "Links schicken ist gerade ausgeschaltet.", "gewinnspiel": "Gewinnspiele sind gerade ausgeschaltet.",
            "pausen": "Pausen geben ist gerade ausgeschaltet.", "bann": "Sperren ist gerade ausgeschaltet.", "schutz": "Der Schutz ist gerade ausgeschaltet.",
            "automatisch": "Automatische Nachrichten sind gerade ausgeschaltet.",
            "plaudern": "Plaudern ist gerade ausgeschaltet.", "zuruf": "Jarvis und Ultron hören gerade nicht zu, wenn man sie anspricht."}
CHANGE_IT = "Das änderst du auf der Webseite."  # in the chat; whoever is on the website already hears which page it is
PAGES = {**dict.fromkeys(TASK_OFF.values(), "Das änderst du auf der Seite „Verbinden“."),
         TASK_OFF["plaudern"]: "Das änderst du auf der Seite „Was sie sagen“.", TASK_OFF["zuruf"]: "Das änderst du auf der Seite „Was sie sagen“."}
BOTS_PAGE = "Das änderst du auf der Seite „Verbinden“."
# Answering another bot could start an endless conversation.
OTHER_BOTS = {"nightbot", "streamelements", "streamlabs", "moobot", "fossabot", "wizebot", "botrixoficial", "sery_bot", "soundalerts", "streamstickers", "kofistreambot"}
BUILT_IN = {"befehle": "befehle", "befehl": "befehl", "pause": "pause", "timeout": "pause", "untimeout": "pause_ende", "bann": "bann", "ban": "bann",
            "entbannen": "entbannen", "unban": "entbannen", "erlauben": "erlauben", "permit": "erlauben", "gewinnspiel": "gewinnspiel",
            "giveaway": "gewinnspiel", "ziehen": "ziehen", "stammgast": "stammgast"}
NEEDS = {"befehl": "befehl_neu", "gewinnspiel": "gewinnspiel_stand", "ziehen": "gewinnspiel_ende"}  # the others are called like their intent
WHO = {"vip": "VIPs und Moderatoren", "mod": "Moderatoren", "besitzer": "der Besitzer des Kanals"}
WAIT = "Das ging zu schnell hintereinander. Damit der Chat nicht vollläuft, gibt es darauf nicht jedes Mal eine Antwort. Schreib es gleich noch einmal."
YES = {fold(w) for w in "ja jo jap jep yes yep genau richtig klar stimmt korrekt mach j jup sicher ok okay oke passt freilich jawohl natürlich eh".split()}
NO = {fold(w) for w in "nein ne nee nö no na nope falsch abbrechen stopp nicht egal vergiss".split()}
SMALL_WORDS = {fold(w) for w in "bitte mal der die den das dem ich meine meinte mein doch danke jarvis ultron so ist es und für link oida oide alter digga bro".split()}
JOKES = (
    "Was macht ein Pirat am Computer? Er drückt die Enter-Taste.",
    "Was ist orange und geht über die Berge? Eine Wanderine.",
    "Was sagt ein großer Stift zum kleinen Stift? Wachs-mal-stift.",
    "Treffen sich zwei Magnete. Sagt der eine: Was soll ich heute bloß anziehen?",
    "Was ist grün und klopft an die Tür? Ein Klopfsalat.",
    "Wie nennt man einen Bumerang, der nicht zurückkommt? Stock.",
    "Was liegt am Strand und spricht undeutlich? Eine Nuschel.",
    "Warum können Geister so schlecht lügen? Man sieht sofort durch sie hindurch.",
)


# --- text helpers ---------------------------------------------------------------------
def shorten(text, limit):
    """Cut at a word boundary; an address is never cut in half."""
    if len(text) <= limit:
        return text
    cut = text[:limit - 1]
    space = cut.rfind(" ")
    broken = text[space + 1:].split(" ")[0]
    if space > 0 and (space >= limit // 2 or "://" in broken):
        cut = cut[:space]
    return cut.rstrip(" ,;:-–(") + "…"


def safe_text(text):
    """One line that no platform reads as a command such as "/ban"."""
    text = plain(text, 4000)
    while text and (text[0] in "/.\\" or unicodedata.category(text[0]) in {"Cf", "Cc", "Zs"}):
        text = text[1:]
    return text


def inserted(value):
    """Text by a viewer inside an answer. A "!" in front could trigger other bots."""
    return safe_text(value).lstrip("!/.\\ ")


def match_name(typed, names):
    """(name, []) only for the same name or one single very close match, else (None, suggestions)."""
    low = typed.lstrip("@").strip().casefold()
    names = [n for n in dict.fromkeys(names) if n]
    exact = [n for n in names if n.casefold() == low]
    if exact:
        return exact[0], []
    if not low:
        return None, []
    names = [n for n in names if abs(len(n) - len(low)) <= .4 * max(len(n), len(low)) or low in n.casefold() or n.casefold() in low]
    ranked = sorted(((1 - distance(low, n.casefold()) / max(len(low), len(n)), n) for n in names), key=lambda r: (-r[0], r[1].casefold()))
    digits = lambda n: re.sub(r"\D", "", n)
    if ranked and ranked[0][0] >= .9 and (len(ranked) < 2 or ranked[0][0] - ranked[1][0] >= .1) and digits(ranked[0][1]) == digits(low):
        return ranked[0][1], []
    near = [(score + (.3 if len(low) >= 3 and (low in n.casefold() or (len(n) >= 3 and n.casefold() in low)) else 0), n) for score, n in ranked]
    return None, [n for score, n in sorted(near, key=lambda r: -r[0]) if score >= .6][:3]


def for_website(why, place="", more=""):
    """A sentence from Engine._obstacle for somebody who is on the website: with the place and the page."""
    return f"{why.format(ort=place)}{more} {PAGES.get(why, BOTS_PAGE)}"


def listed(names, last="oder"):
    names = [str(n) for n in names]
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + f" {last} " + names[-1] if names else ""


class Engine:
    def __init__(self, store, *, rng=random, clock=time.time, explain=False, oversight=None):
        self.store, self.rng, self.clock = store, rng, clock
        self.oversight = oversight or Oversight()  # Without it nobody has locked or limited anything.
        self.explain, self.silence = explain, ""  # The test chat wants to know why nobody answers.
        self.connected, self._streams = [], {}
        self._seen, self._history, self._last_message = OrderedDict(), OrderedDict(), OrderedDict()
        self._levels, self._logins = {}, {}
        self._used, self._permits, self._questions = {}, {}, {}
        self._own_pauses, self._sent, self._times, self._later = deque(maxlen=200), {}, {}, deque(maxlen=50)
        self._count, self._timer_base, self._timer_seen, self._live = {}, {}, {}, {}
        self._team = store.meta("team", {}) or {}
        self.reload()
        self._last_timer = max([t["last_run"] for t in self.timers], default=0)

    def reload(self):
        """Read settings, commands, links and timers again. Call when store.revision() changed."""
        self.revision = self.store.revision()
        self.settings = self.store.settings()
        self.commands, self.links, self.timers = self.store.commands(), self.store.links(), self.store.timers()
        self._by_name = {name: c for c in self.commands if c["enabled"] for name in (c["name"], *c["aliases"])}
        self._accounts = {(c["platform"], str(v).lstrip("@").casefold()) for c in self.store.connections() for v in (c["account_id"], c["account_name"]) if v}
        for timer in self.timers:
            if timer["id"] not in self._timer_seen:
                self._timer_seen[timer["id"]] = self.clock()
                self._timer_base[timer["id"]] = {p: self._count.get(p, 0) - self._written_since(p, timer["last_run"]) for p in schema.PLATFORMS}
        self._regulars_by_count()

    def _written_since(self, platform, moment):
        return sum(r["platform"] == platform and r["note"] != "bot" and r["created"] > moment for r in self.store.chat(limit=400)) if moment else 0

    def _regulars_by_count(self):
        """Everybody who already wrote enough when the number is changed. Later handle() looks after it."""
        needed = self.settings["stammgast_ab_nachrichten"]
        if self.store.meta("stammgast_ab", 0) == needed:
            return
        for platform in schema.PLATFORMS if needed else ():
            for viewer in self.store.recent_viewers(platform, 100000):
                if viewer["messages"] >= needed and not viewer["regular"]:
                    self.store.set_regular(platform, viewer["user_id"], True)
        self.store.set_meta("stammgast_ab", needed)

    # --- who does what where ------------------------------------------------------------
    def _on(self, platform, persona):
        return self.settings["bots"][platform][persona]

    def _voice(self, platform, persona="jarvis"):
        return schema.voice(self.settings, platform, persona)

    def _guards(self, platform):
        """Whether Ultron looks at the messages on this platform."""
        return self.settings["aufgaben"]["schutz"] and self._on(platform, "ultron")

    def _hosts(self, platform):
        """Whether a giveaway can take place on this platform."""
        return self.settings["aufgaben"]["gewinnspiel"] and self._on(platform, "jarvis")

    def _obstacle(self, intent, platform):
        """Why nobody does this on the platform, or "". "{ort}" stands for "hier" or "auf YouTube"."""
        task, owner = WORK.get(intent, ("", ""))
        if task and not self.settings["aufgaben"][task]:
            return TASK_OFF[task]
        if not self._voice(platform):
            return "Jarvis und Ultron sind {ort} ausgeschaltet."
        return f"{WHOSE[task or intent]} Er ist {{ort}} ausgeschaltet." if owner and not self._on(platform, owner) else ""

    def _nothing(self, why=""):
        """No answer. The first reason counts, the test chat on the website shows it."""
        self.silence = self.silence or why
        return []

    def _refuse(self, message, why, persona="jarvis", platform=""):
        """Something is switched off. The team hears that once in a while, viewers hear nothing."""
        place = f"auf {schema.PLATFORMS[platform or message.platform]}"
        self._nothing(for_website(why, place))
        if not (self._boss(message) or schema.level_at_least(message.level, "mod")) or not self._free(("aus", message.platform, why), SAY_AGAIN):
            return []
        return self._reply(message, persona, f"{why.format(ort=place if platform else 'hier')} {CHANGE_IT}")

    def _log(self, platform, kind, text, *, persona="", user=""):
        """Nobody appears in the log of a platform where he is switched off."""
        places = [platform] if platform else schema.PLATFORMS
        if persona and not any(self._on(p, persona) for p in places):
            persona = max(self._voice(p) for p in places)  # the other one, or nobody
        self.store.log(platform, kind, text, persona=persona, user=user)

    # --- incoming messages ------------------------------------------------------------
    def handle(self, message: ChatMessage, stream: StreamInfo | None = None) -> list[Action]:
        """What follows from one chat message. Never raises because of what somebody wrote."""
        stream = stream or self._streams.get(message.platform) or StreamInfo()
        self._streams[message.platform], self.silence = stream, ""
        if message.message_id:
            key = (message.platform, message.message_id)
            if key in self._seen:
                return []  # The platforms may deliver a message twice.
            self._remember(self._seen, key, True, 2000)
        message = replace(message, text=plain(message.text or "", 2000), name=plain(message.name or "", 100).lstrip("@") or "Unbekannt",
                          user_id=plain(message.user_id or "", 200), login=plain(message.login or "", 100),
                          level=message.level if message.level in schema.LEVELS else "alle", created=message.created or self.clock())
        if not message.text:
            return []
        person = (message.platform, message.user_id)
        if message.own_bot or self._is_echo(message):
            self._levels[person] = "bot"
            self.store.add_chat(message.platform, message.user_id, message.name, message.level, message.text, "bot")
            return []
        viewer = self._greet_viewer(message)
        if viewer["regular"] and message.level == "alle":
            message = replace(message, level="stamm")
        chat_id = self.store.add_chat(message.platform, message.user_id, message.name, message.level, message.text)
        self._count[message.platform] = self._count.get(message.platform, 0) + 1
        self._remember(self._last_message, person, message.message_id, 3000)
        history = self._history.get(person) or deque(maxlen=20)
        self._remember(self._history, person, history, 3000)
        try:
            if not self._voice(message.platform):  # Both are off: the website still shows the chat, that is all.
                return self._nothing(for_website(self._obstacle("", message.platform), f"auf {schema.PLATFORMS[message.platform]}"))
            punished = self._protect(message, history, chat_id)
            return self._react(message, stream, chat_id) if punished is None else punished
        finally:
            history.append((message.created, message.text))

    @staticmethod
    def _remember(table, key, value, limit):
        table[key] = value
        table.move_to_end(key)
        while len(table) > limit:
            table.popitem(last=False)

    def _greet_viewer(self, message):
        platform, identity = message.platform, message.user_id
        viewer = self.store.saw(platform, identity, message.name)
        if viewer["messages"] == self.settings["stammgast_ab_nachrichten"] and not viewer["regular"]:
            self.store.set_regular(platform, identity, True)
            viewer["regular"] = 1
        self._levels[(platform, identity)] = message.level
        if message.login:
            self._logins[(platform, message.login.casefold())] = identity
        team = self._team.setdefault(platform, {})
        rank = message.level if message.level in {"mod", "besitzer"} else None
        if team.get(identity) != rank:  # survives a restart, so a moderator is never paused by request
            team.pop(identity, None)
            if rank:
                team[identity] = rank
            self.store.set_meta("team", self._team)
        return viewer

    def _is_echo(self, message):
        """Our own text comes back although the platform did not mark it (we speak through the streamer's account)."""
        mine = message.level == "besitzer" or (message.platform, message.user_id.casefold()) in self._accounts or (message.platform, message.name.casefold()) in self._accounts
        if not mine:
            return False
        text, sent = re.sub(r"^(?:Jarvis|Ultron): ", "", message.text), self._sent.get(message.platform, ())
        hit = next((entry for entry in sent if entry[1] == text and self.clock() - entry[0] < 60), None)
        if hit:
            sent.remove(hit)  # Only once: afterwards the person may write the same.
        return bool(hit)

    # --- protection ---------------------------------------------------------------------
    def _protect(self, message, history, chat_id):
        """None if the message is fine, else what happens to it."""
        guarded = self._guards(message.platform)
        if not self.settings["aktiv"] or not (guarded or self.explain):
            return None
        skip, own = [], [link["url"] for link in self.links]
        permit = next((key for key in ((message.platform, message.name.casefold()), (message.platform, message.login.casefold())) if self._permits.get(key, 0) > self.clock()), None)
        if permit and filters.foreign_link(message.text, self.settings["schutz"]["links"]["erlaubt"], own):
            del self._permits[permit]
            skip.append("links")
        giveaway = self.store.giveaway()
        if giveaway and self._takes_place(giveaway, message.platform) and self._enters(message.text, giveaway["keyword"]):
            skip.append("wiederholung")
        broken = filters.check(message, self.settings, history, skip=skip, own_links=own)
        if broken and not guarded:
            off = TASK_OFF["schutz"] if self._on(message.platform, "ultron") else "Ultron ist {ort} ausgeschaltet."
            self._nothing(for_website(off, f"auf {schema.PLATFORMS[message.platform]}", f" Sonst hätte Ultron diese Nachricht entfernt ({broken[1]})."))
        if not broken or not guarded:
            return None
        rule, reason = broken
        person = {"platform": message.platform, "user_id": message.user_id, "name": message.name}
        steps = self.settings["schutz"][rule]["stufen"]
        seconds = steps[min(self.store.strike(message.platform, message.user_id, rule), len(steps)) - 1]
        if not self.settings["aufgaben"]["pausen"]:
            seconds = 0  # Then the message only disappears.
        actions = [Action("delete", message.platform, "ultron", user_id=message.user_id, user_name=message.name, reason=reason,
                          message_id=message.message_id, actor="Automatik")] if message.message_id else []
        if seconds:
            actions += self._pause(person, seconds, reason, "Automatik")
        else:
            self._log(message.platform, "schutz", f"Nachricht von {message.name} entfernt: {reason}.", persona="ultron", user=message.name)
            actions += self._announce("geloescht", [message.platform], needs_success=bool(actions), by_viewer=True, user=message.name, grund=reason)
        self.store.note_chat(chat_id, f"entfernt: {reason}" + (f", {schema.duration_text(seconds)} Pause" if seconds else ""))
        return actions

    # --- reactions ------------------------------------------------------------------------
    def _react(self, message, stream, chat_id):
        if not self.settings["aktiv"] or message.name.casefold() in OTHER_BOTS:
            return []
        entry = self._takes_part(message, chat_id)
        if entry is not None:
            return entry
        try:
            answered = self._answered(message, stream)
            if answered is not None:
                return answered
            sign = re.escape(self.settings["befehlszeichen"])
            match = re.match(rf"^{sign}\s?([\w-]+)\s*(.*)$", message.text)
            if match and mentions(match.group(1)):  # "!jarvis schick den link"
                return self._request(replace(message, text=message.text[1:]), stream)
            if match and not match.group(1).isdigit():
                return self._command(message, stream, match.group(1).casefold(), match.group(2).strip())
            return self._request(message, stream)
        except schema.InputError as exc:
            return self._reply(message, "jarvis", str(exc))

    def _boss(self, message):
        return schema.level_at_least(message.level, self.settings["zuruf_stufe"])

    def _free(self, key, seconds):
        """True at most once per `seconds`."""
        now = self.clock()
        if now - self._used.get(key, -1e12) < seconds:
            return False
        if len(self._used) > 5000:
            self._used = {k: t for k, t in self._used.items() if now - t < 3600}
        self._used[key] = now
        return True

    def _sleeps(self, message, stream):
        """With "nur wenn live" only the team is answered while the stream is off. Protection stays on."""
        return self.settings["nur_wenn_live"] and not stream.live and not schema.level_at_least(message.level, "mod")

    # --- giveaways: entering ---------------------------------------------------------------
    def _enters(self, text, keyword):
        said, keyword = (plain(t).casefold().replace("\ufe0f", "") for t in (text, keyword))
        if said == keyword:  # also "!!!" or an emoji
            return True
        said = re.sub(r"[\s.!?,;:]+$", "", said).lstrip("@")
        words = said.split()
        if not words or not keyword:
            return False
        if said == keyword.rstrip(".!?,;:") or words[0] == keyword:
            return True
        if not keyword[0].isalnum():
            bare = keyword[1:]
            if said == bare or said.replace(" ", "") == keyword:
                return True
            typed = said[1:] if said[0] == keyword[0] else ""
            return bool(typed) and len(words) == 1 and len(bare) >= 3 and typed not in self._by_name and typed not in BUILT_IN and distance(typed, bare) <= (1 if len(bare) < 8 else 2)
        return (len(words) <= 3 and keyword in [w.strip(".,!?") for w in words]) or (len(words) == 1 and len(keyword) >= 5 and similar(said, keyword) >= .85)

    def _takes_part(self, message, chat_id):
        """None if this is no entry. Entries stay without an answer, otherwise the chat would be flooded."""
        giveaway = self.store.giveaway()
        if not giveaway or giveaway["ends"] <= self.clock() or not self._enters(message.text, giveaway["keyword"]):
            return None
        if not self._takes_place(giveaway, message.platform):
            obstacle = self._obstacle("gewinnspiel_stand", message.platform)
            self._nothing(f"Hier kann man beim Gewinnspiel nicht mitmachen. {for_website(obstacle, 'auf ' + schema.PLATFORMS[message.platform])}" if obstacle
                          else f"Dieses Gewinnspiel gibt es nur auf {listed([schema.PLATFORMS[p] for p in giveaway['platforms']], 'und')}.")
            return None
        if not schema.level_at_least(message.level, giveaway["level"]):
            self.store.note_chat(chat_id, "darf beim Gewinnspiel nicht mitmachen")
            return self._reply(message, "jarvis", f"Bei diesem Gewinnspiel dürfen nur mitmachen: {schema.LEVEL_LABELS[giveaway['level']]}.") if self._free(("gewinnspiel", message.platform), 30) else []
        if self.store.enter_giveaway(giveaway["id"], message.platform, message.user_id, message.name):
            self.store.note_chat(chat_id, "macht beim Gewinnspiel mit")
        return []

    def _takes_place(self, giveaway, platform):
        return self._hosts(platform) and (not giveaway["platforms"] or platform in giveaway["platforms"])

    # --- open questions ------------------------------------------------------------------------
    def _ask(self, message, persona, text, heard, options, kind="person"):
        """Ask back. The same person can answer with "ja" or with one of the names."""
        asked = self._reply(message, persona, text)
        if asked:  # Nobody can mean a question that was never sent.
            self._questions[(message.platform, message.user_id)] = (self.clock() + QUESTION_SECONDS, kind, heard, options)
        return asked

    def _answered(self, message, stream):
        question = self._questions.pop((message.platform, message.user_id), None)
        if not question or question[0] < self.clock():
            return None
        _, kind, heard, options = question
        words = [fold(w) for w in re.findall(r"\w+", message.text)]
        core = [w for w in words if w not in SMALL_WORDS]
        if core[:2] == ["na", "klar"]:  # "na" alone is a no in Austria
            core = core[1:]
        if not words and re.search("[\U0001f44d\u2705]", message.text):  # thumbs up
            words = core = ["ja"]
        said = message.text.casefold().replace("@", "").strip(" .!?")
        picked = next((o for o in options if o.casefold() == said), None) or next((o for o in options if core == [fold(o)] or core == [fold(p) for p in re.findall(r"\w+", o)]), None)
        if not picked and len(options) == 1 and core and len(words) <= 4 and all(w in YES for w in core):
            picked = options[0]
        if not picked:
            return self._reply(message, heard.persona, "Gut, dann mache ich nichts.") if core and len(words) <= 3 and core[0] in NO else None
        if kind == "link":
            obstacle = self._obstacle("link", message.platform)  # It may have been switched off since the question.
            return self._refuse(message, obstacle, heard.persona) if obstacle else self._send_links(message, heard.persona, [picked])
        if not self._boss(message):
            return []
        heard.target = picked
        heard.extra.pop("unsicher", None)
        heard.extra.pop("mehrere", None)
        return self._order(message, stream, heard)

    # --- commands with "!" ----------------------------------------------------------------------
    def _command(self, message, stream, name, args):
        command, built_in = self._by_name.get(name), BUILT_IN.get(name)
        if not command and not built_in:
            name = self._close_command(name)
            command, built_in = self._by_name.get(name), BUILT_IN.get(name)
        if command and command["platforms"] and message.platform not in command["platforms"]:
            return self._nothing(f"Diesen Befehl gibt es nur auf {listed([schema.PLATFORMS[p] for p in command['platforms']], 'und')}.")
        if command:
            if not self.settings["aufgaben"]["befehle"]:
                return self._nothing(for_website(TASK_OFF["befehle"]))
            return self._custom(message, stream, command, args)
        if not built_in:
            return self._nothing("Diesen Befehl gibt es nicht.")
        if self._sleeps(message, stream):
            return []
        if obstacle := self._obstacle(NEEDS.get(built_in, built_in), message.platform):
            return self._refuse(message, obstacle)
        if built_in == "befehle" or (built_in == "gewinnspiel" and (not args or not self._boss(message))):
            if not self._boss(message) and not self._free(("befehl", built_in, message.platform), 15):
                return self._nothing(WAIT)
            return self._list_commands(message) if built_in == "befehle" else self._giveaway_state(message, "jarvis")
        if not self._boss(message):  # Not a word: otherwise everybody could make the bot talk.
            return self._nothing(f"Das {self._allowed()}.")
        return getattr(self, "_do_" + built_in)(message, stream, args)

    def _close_command(self, name):
        """"!diskord" means "!discord". Bans must be written correctly."""
        if len(name) < 5:
            return ""
        names = [n for n in (*self._by_name, *BUILT_IN) if len(n) >= 5]
        ranked = sorted(((similar(name, n), n) for n in names), reverse=True)
        return ranked[0][1] if ranked and ranked[0][0] >= .8 and (len(ranked) < 2 or ranked[0][0] > ranked[1][0]) else ""

    def _custom(self, message, stream, command, args):
        team = schema.level_at_least(message.level, "mod")
        if not schema.level_at_least(message.level, command["level"]):
            return self._nothing(f"Diesen Befehl dürfen nicht alle benutzen. Eingestellt ist: {schema.LEVEL_LABELS[command['level']]}.")
        if self._sleeps(message, stream):
            return []
        key = ("eigen", command["id"], message.platform)
        if not team and self.clock() - self._used.get(key, -1e12) < command["cooldown"]:
            return self._nothing(WAIT)
        self._used[key] = self.clock()
        template = command["reply"]
        problem = self._missing(template, stream, args)
        if problem:
            return self._reply(message, command["persona"], problem)
        text = self._fill(template, message.platform, stream, user=self._called(message.name), target=args.split()[0] if args else "", text=args, anzahl=self.store.used(command["id"]))
        return self._say(message.platform, command["persona"], text, by_viewer=not team)

    def _missing(self, template, stream, args="-"):
        """A friendly sentence when an answer would have a hole in it."""
        for name in re.findall(r"\{link:([^{}]+)\}", template):
            if not self._link(name):
                return f"Den Link „{name}“ gibt es noch nicht. Man kann ihn auf der Webseite bei Links eintragen."
        if re.search(r"\{(?:laufzeit|zuschauer)\}", template) and not stream.live:
            return "Der Stream ist gerade nicht live."
        if "{ziel}" in template and not re.search(r"\w", args):
            return "Schreib bitte noch einen Namen dahinter."
        return ""

    def _do_pause(self, message, stream, args):
        name, rest = self._split_name(message, args)
        seconds, reason = read_duration(rest)
        return self._order(message, stream, self._heard("pause", name, seconds=seconds, reason=reason))

    def _do_pause_ende(self, message, stream, args):
        return self._order(message, stream, self._heard("pause_ende", self._split_name(message, args)[0]))

    def _do_bann(self, message, stream, args):
        name, reason = self._split_name(message, args)
        return self._order(message, stream, self._heard("bann", name, reason=reason))

    def _do_entbannen(self, message, stream, args):
        return self._order(message, stream, self._heard("entbannen", self._split_name(message, args)[0]))

    def _do_erlauben(self, message, stream, args):
        return self._order(message, stream, self._heard("erlauben", self._split_name(message, args)[0]))

    def _do_stammgast(self, message, stream, args):
        words = args.split()
        away = [w for w in words if w.casefold() in {"weg", "raus", "entfernen", "lösch", "löschen", "nein"}] if len(words) > 1 else []
        name = " ".join(w for w in words if w not in away)
        return self._order(message, stream, self._heard("stammgast_weg" if away else "stammgast", self._split_name(message, name)[0]))

    def _do_ziehen(self, message, stream, args):
        again = any(fold(w) in {"nochmal", "noch", "neu", "erneut", "wieder"} for w in args.split())
        return self._order(message, stream, self._heard("gewinnspiel_neu" if again else "gewinnspiel_ende"))

    def _do_gewinnspiel(self, message, stream, args):
        first, single = fold(args.split()[0]), len(args.split()) == 1
        orders = {"gewinnspiel_ende": "ende stop beenden beende ziehen auslosen schluss fertig", "gewinnspiel_abbruch": "abbruch abbrechen weg lösch löschen cancel",
                  "gewinnspiel_neu": "nochmal neu reroll", "gewinnspiel_stand": "stand status"}
        intent = next((i for i, words in orders.items() if single and first in {fold(w) for w in words.split()}), "")
        if intent == "gewinnspiel_stand":
            return self._giveaway_state(message, "jarvis")
        heard = self._heard(intent) if intent else giveaway_details(re.sub(r"(?i)^(?:start|starte|starten|neu|neues)\s+", "", args))
        heard.intent = intent or "gewinnspiel_start"
        return self._order(message, stream, heard)

    def _do_befehl(self, message, stream, args):
        match = re.match(r"(\w+)\s+!?([\w-]+)\s*(.*)$", args)
        kind = fold(match.group(1)) if match else ""
        change = kind in {fold(w) for w in ("änder", "ändern", "ändere", "edit")}
        intent = ("befehl_neu" if change or kind in {fold(w) for w in ("neu", "neuer", "anlegen", "add", "hinzufügen")}
                  else "befehl_weg" if kind in {fold(w) for w in ("weg", "lösch", "lösche", "löschen", "entfernen", "del", "delete")} else "")
        if not intent:
            return self._reply(message, "jarvis", "So geht es: !befehl neu name Antwort. Oder: !befehl ändern name Antwort. Oder: !befehl weg name.")
        heard = self._heard(intent, keyword=match.group(2).casefold(), text=match.group(3).lstrip(" :"))
        if change:
            heard.extra["aendern"] = True
        return self._order(message, stream, heard)

    @staticmethod
    def _heard(intent, target="", **values):
        ultron = intent in {"pause", "bann", "loeschen"}
        return Heard(intent, "ultron" if ultron else "jarvis", target=target, score=1.0, **values)

    def _split_name(self, message, args):
        """(name, rest) for "!pause Max Mustermann 5 spam"; known names may contain spaces."""
        args = args.lstrip("@ ")
        low = args.casefold()
        for name in sorted(self._names(message.platform), key=len, reverse=True):
            if " " in name and low.startswith(name.casefold()) and not low[len(name):len(name) + 1].isalnum():
                return args[:len(name)], args[len(name):].strip()
        name, _, rest = args.partition(" ")
        return name.rstrip(",:;"), rest.strip()

    # --- requests in plain words ---------------------------------------------------------------------
    def _names(self, platform):
        names = [v["name"] for v in self.store.recent_viewers(platform)]
        return list(dict.fromkeys(names + [p["name"] for p in self.store.running_pauses() if p["platform"] == platform]))

    def _request(self, message, stream):
        heard = understand(message.text, links=self.links, names=self._names(message.platform)) if mentions(message.text) else None
        if not heard or self._sleeps(message, stream):
            return []
        boss, orders, chatty = self._boss(message), self.settings["zuruf_aktiv"], self.settings["plaudern_aktiv"]
        intent, platform = heard.intent, message.platform
        if not (orders if intent in CHANGING or intent == "unklar" else chatty or intent not in TALK and boss and orders):
            return self._nothing(for_website(TASK_OFF["plaudern" if orders else "zuruf"]))
        if not self._on(platform, heard.persona):
            other = self._voice(platform)
            if intent not in {"hallo", "danke"} or other not in named(message.text):  # "hallo Jarvis und Ultron"
                return self._refuse(message, f"{schema.PERSONAS[heard.persona]} ist {{ort}} ausgeschaltet.", other)
            heard.persona = other
        if intent in CHANGING and boss:
            return self._order(message, stream, heard)
        if intent == "unklar":
            return self._not_understood(message, heard) if boss else []
        if obstacle := self._obstacle(intent, platform):
            return self._refuse(message, obstacle, heard.persona)
        if intent in CHANGING:
            if chatty and self._free(("nein", platform), 30):
                return self._reply(message, heard.persona, f"Netter Versuch. Das {self._allowed('hier ')}." if heard.persona == "ultron" else f"Das {self._allowed('hier ')}. Bei Fragen helfe ich dir gern.")
            return self._nothing(f"Das {self._allowed()}.")
        if not boss and not (self._free(("frage", platform, intent), 10) and self._free(("frage", platform, message.user_id), 5)):
            return self._nothing(WAIT)
        return self._chat(message, stream, heard)

    def _allowed(self, here=""):
        who = WHO[self.settings["zuruf_stufe"]]
        return f"{'darf' if who.startswith('der') else 'dürfen'} {here}nur {who}"

    def _not_understood(self, message, heard):
        why = heard.extra.get("warum")
        if not self._free(("unklar", message.platform), 5):
            return []
        if why == "verneint":
            return self._reply(message, heard.persona, "Gut, dann mache ich nichts.")
        if why == "spaeter":
            return self._reply(message, heard.persona, "Das geht nur sofort. Sag es mir einfach, wenn es so weit ist.")
        if why == "bedingung":
            return self._reply(message, heard.persona, "Ich kann nicht auf etwas warten. Sag es mir einfach, wenn es passiert.")
        if why == "titel":
            return self._reply(message, heard.persona, "Titel und Spiel kann ich nicht ändern. Das stellst du bei Twitch oder YouTube ein.")
        if why == "ruhe":
            return self._reply(message, heard.persona, "Ausschalten kannst du uns auf der Webseite, ganz unten in der Übersicht.")
        example = self._example(message.platform, heard.persona)
        return self._reply(message, heard.persona, f"Das habe ich nicht verstanden. Sag zum Beispiel: {example} Oder frag mich: Was kannst du?")

    def _example(self, platform, persona):
        """Something this bot really does here."""
        works = lambda intent: not self._obstacle(intent, platform)
        if persona == "ultron":
            return "Ultron, gib @Name 5 Minuten Pause." if works("pause") else "Ultron, lösch die Nachricht von @Name."
        return "Jarvis, schick meinen Link." if works("link") else "Jarvis, starte ein Gewinnspiel für einen Skin." if works("gewinnspiel_start") else "Jarvis, wie lange läuft der Stream?"

    def _called(self, name):
        """A name that is an address or a forbidden word is not repeated in small talk."""
        rules = self.settings["schutz"]
        return "du" if filters.foreign_link(name, rules["links"]["erlaubt"]) or filters.forbidden_word(name, rules["woerter"]["liste"]) else name

    def _chat(self, message, stream, heard):
        """Questions and small talk. Nothing here changes anything."""
        persona, name, dry = heard.persona, self._called(message.name), heard.persona == "ultron"
        reply = lambda *texts: self._reply(message, persona, self.rng.choice(texts))
        if heard.intent == "link":
            return self._link_request(message, heard)
        if heard.intent == "links":
            names = [link["name"] for link in self.links]
            addresses = " · ".join(f"{_capital(link['name'])}: {link['url']}" for link in self.links)
            if names and heard.extra.get("alle") and len(addresses) <= self._room_for_text(message.platform):
                return reply(addresses)
            return reply(f"Diese Links kenne ich: {', '.join(names)}." if names else "Es sind noch keine Links eingetragen.")
        if heard.intent == "befehle":
            return self._list_commands(message)
        if heard.intent == "gewinnspiel_stand":
            return self._giveaway_state(message, persona)
        if heard.intent == "laufzeit":
            return reply(f"Der Stream läuft seit {self._uptime(stream)}." if stream.live and stream.started else "Der Stream ist gerade live." if stream.live else "Der Stream ist gerade nicht live.")
        if heard.intent == "titel":
            return reply(f"Der Titel ist: {inserted(stream.title)}" if stream.title else "Es gibt gerade keinen Titel.")
        if heard.intent == "spiel":
            return reply(f"Gerade läuft: {inserted(stream.game)}" if stream.game else "Es ist gerade kein Spiel eingetragen.")
        if heard.intent == "zuschauer":
            return reply(("Gerade schaut eine Person zu." if stream.viewers == 1 else f"Gerade schauen {stream.viewers} Leute zu.") if stream.live else "Der Stream ist gerade nicht live.")
        if heard.intent == "danke":
            if heard.extra.get("lob"):
                return reply("Danke. Ich tue nur meine Arbeit.", "Das höre ich nicht oft. Danke.") if dry else reply("Danke, das freut mich!", "Oh, danke dir!")
            return reply("Kein Problem. Ordnung muss sein.", "Gern. Weitermachen.") if dry else reply("Gern geschehen!", "Immer gern!", f"Gern, {name}!")
        works = lambda intent: not self._obstacle(intent, message.platform)
        if heard.intent == "wer_bist_du":
            helps = [word for word, needed in (("Links", "link"), ("Gewinnspielen", "gewinnspiel_start"), ("Antworten", "")) if works(needed)]
            return reply("Ich bin Ultron. Ich achte darauf, dass es hier im Chat nett bleibt.") if dry else reply(f"Ich bin Jarvis. Ich helfe hier im Chat mit {listed(helps, 'und')}.")
        if heard.intent == "was_kannst_du":
            example = self._example(message.platform, persona).replace("meinen", "den")
            if dry:
                does = ["gebe Pausen"] * works("pause") + ["entferne Nachrichten"] + ["passe auf Links auf"] * bool(self._guards(message.platform))
                return reply(f"Ich {listed(does, 'und')}. Zum Beispiel: {example}")
            does = ["schicke Links"] * works("link") + ["starte Gewinnspiele"] * works("gewinnspiel_start") + ["beantworte Fragen"]
            return reply(f"Ich {listed(does, 'und')}. Zum Beispiel: {example}" + (f" Alle Befehle: {self.settings['befehlszeichen']}befehle" if works("befehle") else ""))
        if heard.intent == "witz":
            return reply(*JOKES)
        if heard.extra.get("gruss") == "nacht":
            return reply(f"Gute Nacht, {name}!")
        if heard.extra.get("gruss") == "tschuess":
            return reply(f"Bis bald, {name}!")
        if heard.extra.get("da"):
            return reply("Ich bin da. Ich habe alles im Blick.") if dry else reply("Ja, ich bin da!", f"Ja, {name}, ich höre dich!")
        if heard.extra.get("wie_gehts"):
            return reply("Gut. Bisher benehmen sich alle.", "Alles ruhig. So mag ich das.") if dry else reply(f"Mir geht es gut, {name}. Und dir?", "Sehr gut, danke der Nachfrage!")
        return reply(f"Hallo {name}. Schön brav bleiben.", f"Hallo {name}. Ich habe alles im Blick.") if dry else reply(f"Hallo {name}! Schön, dass du da bist.", f"Hi {name}! Wie kann ich helfen?")

    # --- links --------------------------------------------------------------------------------------------
    def _link(self, name):
        wanted = fold(re.sub(r"[\W_]+", "", name))
        return next((link for link in self.links if wanted in {fold(re.sub(r"[\W_]+", "", w)) for w in (link["name"], *link["words"])}), None)

    def _link_request(self, message, heard):
        names = [link["name"] for link in self.links]
        if not names:
            return self._reply(message, heard.persona, "Es sind noch keine Links eingetragen. Das geht auf der Webseite bei Links.")
        if heard.extra.get("gesucht"):
            wanted = f" „{inserted(heard.extra['gesucht'])}“" if self._boss(message) else ""  # A viewer must not choose our words.
            return self._ask(message, heard.persona, f"Den Link{wanted} kenne ich nicht. Ich habe: {', '.join(names)}. Welchen meinst du?", heard, names, "link")
        main = next((link["name"] for link in self.links if link["main"]), names[0] if len(names) == 1 else "")
        wanted = heard.extra.get("links") or [heard.link or main]
        if not wanted[0]:
            return self._ask(message, heard.persona, f"Welchen Link meinst du? Ich habe: {', '.join(names)}.", heard, names, "link")
        return self._send_links(message, heard.persona, wanted[:3])

    def _send_links(self, message, persona, names):
        links = [link for name in names if (link := self._link(name))]
        if not links:
            return self._reply(message, persona, "Den Link gibt es nicht mehr.")
        result, limit = [], self._room_for_text(message.platform)
        for link in links:
            text = f"{_capital(link['name'])}: {link['url']}" if len(links) > 1 or not link["main"] else f"Hier ist der Link: {link['url']}"
            result += self._say(message.platform, persona, text if len(text) <= limit else link["url"] if len(link["url"]) <= limit else "Der Link ist zu lang für diesen Chat.",
                                by_viewer=not schema.level_at_least(message.level, "mod"))
        self._log(message.platform, "link", f"{message.name} wollte den Link {listed(names, 'und')}.", persona=persona, user=message.name)
        return result

    def _list_commands(self, message):
        sign = self.settings["befehlszeichen"]
        names = [sign + c["name"] for c in self.commands if c["enabled"] and schema.level_at_least(message.level, c["level"]) and (not c["platforms"] or message.platform in c["platforms"])]
        return self._reply(message, "jarvis", f"Das kannst du schreiben: {', '.join(names)}" if names else "Es gibt gerade keine Befehle.")

    # --- orders ------------------------------------------------------------------------------------------------
    def _order(self, message, stream, heard):
        """Somebody who is allowed to wants something changed."""
        kind = heard.intent
        if obstacle := self._obstacle(kind, message.platform):
            return self._refuse(message, obstacle, heard.persona)
        if no := self.oversight.refusal(kind):
            return self._reply(message, heard.persona, no)
        if kind == "sagen":
            self._log(message.platform, "ansage", f"{message.name} ließ schreiben: {heard.text}", persona=heard.persona, user=message.name)
            return self._say(message.platform, heard.persona, inserted(heard.text), free=True, actor=message.name)
        if kind.startswith("gewinnspiel_"):
            return self._order_giveaway(message, heard)
        if kind.startswith("befehl_"):
            return self._order_command(message, heard)
        if kind == "shoutout":
            return self._order_shoutout(message, heard)
        if kind == "pause_ende":
            pause, question = self._running_pause(message, heard)
            if question is not None:
                return question
            if pause:
                elsewhere = self._obstacle(kind, pause["platform"])
                return self._refuse(message, elsewhere, heard.persona, pause["platform"]) if elsewhere else self._ordered(message, self._unpause(pause, message.name))
        person, question = self._who(message, heard)
        if question is not None:
            return question
        if elsewhere := self._obstacle(kind, person["platform"]):  # The owner can reach over to the other chat.
            return self._refuse(message, elsewhere, heard.persona, person["platform"])
        if kind in {"pause", "bann", "loeschen"} and (shield := self._shield(person)):
            return self._reply(message, "ultron", shield)
        if kind == "pause":
            running = self._pause_of(person["platform"], person["user_id"]) if heard.extra.get("dazu") else None
            more = max(0, round(running["ends"] - self.clock())) if running else 0
            return self._ordered(message, self._pause(person, (heard.seconds or DEFAULT_PAUSE) + more, heard.reason, message.name))
        if kind == "bann":
            return self._ordered(message, self._ban(person, heard.reason, message.name))
        if kind == "entbannen":
            return self._ordered(message, self._unban(person, message.name))
        if kind == "pause_ende":  # A pause we know nothing about, for example from before the start.
            return self._ordered(message, self._unpause({**person, "id": 0}, message.name))
        if kind == "loeschen":
            return self._remove(message, person, heard.reason)
        if kind == "erlauben":
            if not self._guards(person["platform"]):
                return self._reply(message, "jarvis", "Das ist gerade nicht nötig. Der Schutz ist hier aus, also darf jeder Links schicken.")
            self._permits[(person["platform"], person["name"].casefold())] = self.clock() + PERMIT_SECONDS
            self._log(person["platform"], "erlaubt", f"{message.name} hat {person['name']} einen Link erlaubt.", persona="jarvis", user=person["name"])
            return self._say(person["platform"], "jarvis", f"@{person['name']}, du darfst jetzt {PERMIT_SECONDS} Sekunden lang einen Link schicken.")
        on, before = kind == "stammgast", self.store.is_regular(person["platform"], person["user_id"])
        self.store.set_regular(person["platform"], person["user_id"], on)
        self.oversight.regular_changed(message, person, before, on)
        self._log(person["platform"], "stammgast", f"{person['name']} ist jetzt {'' if on else 'kein '}Stammgast{'' if on else ' mehr'} ({message.name}).", persona="jarvis", user=person["name"])
        return self._say(message.platform, "jarvis", f"@{person['name']} ist jetzt Stammgast!" if on else f"{person['name']} ist kein Stammgast mehr.")

    def _ordered(self, message, actions):
        """Ordered in the chat, so the owner finds it in his history. The first action is the order itself."""
        self.oversight.ordered(message, actions[0])
        return actions

    def _find(self, platform, typed):
        """(person, suggestions, note). A person only for the exact name or one very close match."""
        viewers = self.store.recent_viewers(platform, 5000)
        low = typed.lstrip("@").strip().casefold()
        same = [v for v in viewers if v["name"].casefold() == low]
        if not same and (identity := self._logins.get((platform, low))):
            same = [v for v in viewers if v["user_id"] == identity]
        if len(same) > 1:  # YouTube allows two people with the same name.
            active = [v for v in same if self.clock() - v["last_seen"] < 12 * 3600]
            if len(active) != 1:
                return None, [], f"Es gibt mehrere Leute mit dem Namen {inserted(typed)}. Klick bitte direkt bei {schema.PLATFORMS[platform]} auf die richtige Person."
            same = active
        if same:
            return same[0], [], ""
        name, near = match_name(typed, [v["name"] for v in viewers[:1000]])
        close = [v for v in viewers if v["name"] == name] if name else []
        return (close[0], [], "") if len(close) == 1 else (None, near, "")

    def _who(self, message, heard):
        """(person, None) or (None, question for the chat)."""
        persona = "ultron" if heard.intent in {"pause", "bann", "loeschen"} else heard.persona
        if heard.extra.get("mehrere"):
            return None, self._reply(message, persona, "Bitte immer nur eine Person auf einmal.")
        if not heard.target:
            return None, self._reply(message, persona, "Wen meinst du? Schreib den Namen bitte dazu, am besten mit @ davor.")
        person, near, note = self._find(message.platform, heard.target)
        if not person and not near and not note and message.level == "besitzer":
            # Only the owner may reach over to the other platform: a Twitch moderator has no say on YouTube.
            for other in self.connected:
                if other != message.platform and any(v["name"].casefold() == heard.target.casefold() for v in self.store.recent_viewers(other, 5000)):
                    person, near, note = self._find(other, heard.target)
        if note:
            return None, self._reply(message, persona, note)
        if person and heard.extra.get("unsicher"):
            person, near = None, [person["name"]]
        if person:
            return {"platform": person["platform"], "user_id": person["user_id"], "name": person["name"]}, None
        if near:
            return None, self._ask(message, persona, f"Meinst du {listed(['@' + n for n in near])}?" + (" Schreib ja oder den richtigen Namen." if len(near) == 1 else ""), heard, near)
        if heard.intent == "erlauben":
            return {"platform": message.platform, "user_id": "", "name": inserted(heard.target)}, None
        return None, self._reply(message, persona, f"Ich finde hier niemanden mit dem Namen „{inserted(heard.target)}“. Schreib ihn bitte genau so wie im Chat.")

    def _shield(self, person):
        """Why this person must not be punished, or ""."""
        key, name = (person["platform"], person["user_id"]), person["name"].casefold()
        level = self._levels.get(key) or self._team.get(person["platform"], {}).get(person["user_id"])
        if level == "bot" or (person["platform"], name) in self._accounts or (person["platform"], person["user_id"].casefold()) in self._accounts:
            return "Das ist ein eigenes Konto. Da mache ich nichts."
        if level in {"mod", "besitzer"} or self._team.get(person["platform"], {}).get(person["user_id"]):
            return f"{person['name']} gehört zum Team. Da mache ich nichts."
        if name in {n.lstrip("@").casefold() for n in self.settings["nie_bestrafen"]}:
            return f"{person['name']} ist geschützt. Das kannst du auf der Webseite ändern."
        return ""

    def _running_pause(self, message, heard):
        running = [p for p in self.store.running_pauses() if p["platform"] == message.platform or message.level == "besitzer"]
        if not heard.target:
            if len(running) == 1:
                return running[0], None
            if not running:
                return None, self._reply(message, "jarvis", "Gerade hat niemand eine Pause.")
            names = [p["name"] for p in running][:5]
            return None, self._ask(message, "jarvis", f"Wen meinst du? Gerade haben Pause: {', '.join(names)}.", heard, names)
        low = heard.target.casefold()
        exact = [p for p in running if p["name"].casefold() == low]
        if exact:
            return next((p for p in exact if p["platform"] == message.platform), exact[0]), None
        if any(v.casefold() == low for v in self._names(message.platform)):
            return None, None
        ranked = sorted(((similar(low, p["name"]), p["id"], p) for p in running), key=lambda r: -r[0])
        # Ending a pause hurts nobody, so a clear near match is enough here.
        if ranked and ranked[0][0] >= .7 and (len(ranked) < 2 or ranked[0][0] - ranked[1][0] >= .15):
            return ranked[0][2], None
        return None, None

    # --- pauses, bans, removed messages --------------------------------------------------------------------------
    def _pause_of(self, platform, user_id):
        return next((p for p in self.store.running_pauses() if (p["platform"], p["user_id"]) == (platform, user_id)), None)

    def _resume(self, pause):
        """A pause that is still running on the platform because the change was refused."""
        left = pause["ends"] - self.clock() if pause else 0
        if left > 1:
            self.store.add_pause(pause["platform"], pause["user_id"], pause["name"], round(left), pause["reason"], pause["actor"])

    def _pause(self, person, seconds, reason, actor, persona="ultron"):
        platform = person["platform"]
        seconds = max(1, min(LONGEST_PAUSE.get(platform, schema.MAX_TIMEOUT), int(seconds)))
        reason = _capital(inserted(reason)[:150])
        row = self.store.add_pause(platform, person["user_id"], person["name"], seconds, reason, actor)
        self._own_pauses.append((platform, person["user_id"], seconds, self.clock()))
        length = schema.duration_text(seconds)
        self._log(platform, "pause", f"{person['name']} hat {length} Pause bekommen ({actor}).{f' Grund: {reason}' if reason else ''}", persona=persona, user=person["name"])
        actions = [Action("pause", platform, persona, user_id=person["user_id"], user_name=person["name"], seconds=seconds, reason=reason, actor=actor, pause_id=row)]
        if seconds >= QUIET_BELOW:
            actions += self._announce("pause_start", [platform], needs_success=True, by_viewer=actor == "Automatik", user=person["name"], dauer=length, grund=reason)
        return actions

    def _unpause(self, pause, actor):
        if pause["id"]:
            self.store.finish_pause(pause["id"], "aufgehoben")
        self._log(pause["platform"], "pause_ende", f"Die Pause von {pause['name']} wurde aufgehoben ({actor}).", persona="jarvis", user=pause["name"])
        return [Action("unpause", pause["platform"], self._voice(pause["platform"]), user_id=pause["user_id"], user_name=pause["name"], actor=actor, pause_id=pause["id"]),
                *self._announce("pause_aufgehoben", [pause["platform"]], needs_success=True, user=pause["name"])]

    def _ban(self, person, reason, actor):
        platform, reason = person["platform"], _capital(inserted(reason)[:150])
        for pause in self.store.running_pauses():
            if (pause["platform"], pause["user_id"]) == (platform, person["user_id"]):
                self.store.finish_pause(pause["id"], "ersetzt")
        self._log(platform, "bann", f"{person['name']} wurde gebannt ({actor}).{f' Grund: {reason}' if reason else ''}", persona="ultron", user=person["name"])
        return [Action("ban", platform, "ultron", user_id=person["user_id"], user_name=person["name"], reason=reason, actor=actor),
                *self._announce("bann", [platform], needs_success=True, user=person["name"], grund=reason)]

    def _unban(self, person, actor):
        self._log(person["platform"], "entbannt", f"Der Bann von {person['name']} wurde aufgehoben ({actor}).", persona="jarvis", user=person["name"])
        return [Action("unban", person["platform"], self._voice(person["platform"]), user_id=person["user_id"], user_name=person["name"], actor=actor),
                *self._announce("entbannt", [person["platform"]], needs_success=True, user=person["name"])]

    def _remove(self, message, person, reason):
        last = self._last_message.get((person["platform"], person["user_id"]))
        if not last:
            return self._reply(message, "ultron", f"Von {person['name']} habe ich gerade keine Nachricht, die ich entfernen kann.")
        reason = inserted(reason) or "Entscheidung vom Team"
        self._log(person["platform"], "schutz", f"Nachricht von {person['name']} entfernt ({message.name}).", persona="ultron", user=person["name"])
        return [Action("delete", person["platform"], "ultron", user_id=person["user_id"], user_name=person["name"], reason=reason, message_id=last, actor=message.name),
                *self._announce("geloescht", [person["platform"]], needs_success=True, user=person["name"], grund=reason)]

    def pause_seen(self, platform, user_id, name, seconds, reason="", actor=""):
        """A pause given on the platform itself. Jarvis announces its end like any other.

        Returns the announcement for the chat. seconds = 0 means a ban without an end.
        """
        now, seconds = self.clock(), int(seconds or 0)
        if seconds <= 0:
            for pause in self.store.running_pauses():
                if (pause["platform"], pause["user_id"]) == (platform, user_id):
                    self.store.finish_pause(pause["id"], "ersetzt")
            return []
        for own in list(self._own_pauses):
            if own[:2] == (platform, user_id) and abs(own[2] - seconds) <= 2 and now - own[3] < 120:
                self._own_pauses.remove(own)
                return []  # The platform only repeats what we did.
        if any((p["platform"], p["user_id"]) == (platform, user_id) and abs(p["ends"] - now - seconds) <= 15 for p in self.store.running_pauses()):
            return []
        name = plain(name or "", 100).lstrip("@") or next((v["name"] for v in self.store.recent_viewers(platform, 5000) if v["user_id"] == user_id), "Jemand")
        reason, actor = inserted(reason or "")[:150], plain(actor or "", 100)
        self.store.add_pause(platform, user_id, name, seconds, reason, actor or "Moderation")
        length = schema.duration_text(seconds)
        self._log(platform, "pause", f"{name} hat {length} Pause bekommen ({actor or 'Moderation'}).{f' Grund: {reason}' if reason else ''}", persona="ultron", user=name)
        if seconds < QUIET_BELOW or not self.settings["aktiv"] or self._obstacle("pause", platform):
            return []  # Telling the start of a pause is Ultron's work. The end is told in any case.
        return self._announce("pause_start", [platform], user=name, dauer=length, grund=reason)

    def unpause_seen(self, platform, user_id, name=""):
        """A pause was lifted on the platform itself. Returns the announcement, nothing for our own."""
        pause = next((p for p in self.store.running_pauses() if (p["platform"], p["user_id"]) == (platform, user_id)), None)
        if not pause or not self.store.finish_pause(pause["id"], "aufgehoben"):
            return []
        self._log(platform, "pause_ende", f"Die Pause von {pause['name']} wurde aufgehoben.", persona="jarvis", user=pause["name"])
        if pause["seconds"] < QUIET_BELOW or not self.settings["aktiv"]:
            return []
        return self._announce("pause_aufgehoben", [platform], user=pause["name"])

    def failed(self, action, text=""):
        """Call when the platform refused an action, so that Jarvis does not announce the end of a pause that never was.

        Returns a short notice for the chat if a person gave the order. text: the reason in plain German, if known.
        """
        self.oversight.failed(action)
        if action.kind == "pause" and action.pause_id:
            if self.store.finish_pause(action.pause_id, "fehler"):  # The pause it should have replaced goes on.
                self._resume(next((p for p in self.store.pauses(500) if p["id"] < action.pause_id and p["status"] == "ersetzt"
                                   and (p["platform"], p["user_id"]) == (action.platform, action.user_id)), None))
            self._own_pauses = deque((o for o in self._own_pauses if o[:3] != (action.platform, action.user_id, action.seconds)), maxlen=200)
        elif action.kind == "unpause" and action.pause_id:
            self._resume(next((p for p in self.store.pauses(500) if p["id"] == action.pause_id), None))
        what = {"pause": f"Die Pause für {action.user_name}", "unpause": f"Das Aufheben der Pause von {action.user_name}", "ban": f"Der Bann von {action.user_name}",
                "unban": f"Das Entbannen von {action.user_name}", "delete": f"Das Entfernen der Nachricht von {action.user_name}", "say": "Eine Nachricht"}.get(action.kind)
        if not what:
            return []
        notice = f"{what} hat nicht geklappt.{' ' + text if text else ''}"
        self._log(action.platform, "fehler", notice, persona=action.persona, user=action.user_name)
        return [] if action.kind == "say" or action.actor in {"", "Automatik"} else self._say(action.platform, action.persona, notice)

    # --- shoutout, own commands --------------------------------------------------------------------------------------
    def _order_shoutout(self, message, heard):
        if not heard.target:
            return self._reply(message, "jarvis", "Für wen? Sag zum Beispiel: Jarvis, Shoutout für @Name.")
        person, near, _ = self._find(message.platform, heard.target)
        if not person and near and similar(heard.target, near[0]) >= .75:
            return self._ask(message, "jarvis", f"Meinst du {listed(['@' + n for n in near])}?", heard, near)
        name = re.sub(r"[^\w.\-]", "", person["name"] if person else heard.target)
        url = f"https://twitch.tv/{name.lower()}" if message.platform == "twitch" else f"https://www.youtube.com/@{name}"
        self._log(message.platform, "shoutout", f"{message.name} hat auf {name} hingewiesen.", persona="jarvis", user=name)
        return [*self._announce("shoutout", [message.platform], ziel=name, url=url, user=message.name),
                Action("shoutout", message.platform, "jarvis", user_id=person["user_id"] if person else "", user_name=name, actor=message.name)]

    def _order_command(self, message, heard):
        name, sign = heard.keyword.lstrip("!"), self.settings["befehlszeichen"]
        old = next((c for c in self.store.commands() if name in (c["name"], *c["aliases"])), None)
        if old and (no := self.oversight.refusal(heard.intent, old["id"], sign + old["name"])):
            return self._reply(message, "jarvis", no)
        before = self.store.command_row(old["id"]) if old else None
        if heard.intent == "befehl_weg":
            if not old:
                return self._reply(message, "jarvis", f"Den Befehl {sign}{inserted(name)} gibt es nicht." if name else "Welchen Befehl? Sag zum Beispiel: Jarvis, lösch den Befehl !discord.")
            self.store.delete("commands", old["id"])
            self.oversight.command_changed(message, old["id"], before, None, sign)
            done = f"Den Befehl {sign}{old['name']} gibt es nicht mehr."
        else:
            if not name or not heard.text:
                return self._reply(message, "jarvis", f"Und was soll ich antworten? Sag zum Beispiel: Jarvis, neuer Befehl !{inserted(name) or 'insta'}: Folgt mir auf Instagram.")
            if old and not heard.extra.get("aendern"):
                return self._reply(message, "jarvis", f"Den Befehl {sign}{old['name']} gibt es schon. Sag „ändere den Befehl !{old['name']}“, wenn ich ihn ändern soll.")
            base = {k: v for k, v in old.items() if k not in {"id", "uses"}} if old else {"name": name, "aliases": [], "persona": heard.persona, "level": "alle", "cooldown": 10}
            saved = self.store.save_command({**base, "reply": heard.text}, old["id"] if old else None)
            self.oversight.command_changed(message, saved["id"], before, self.store.command_row(saved["id"]), sign)
            done = f"Der Befehl {sign}{saved['name']} ist {'geändert' if old else 'fertig'}. Probier ihn gleich aus."
        self.reload()
        self._log(message.platform, "befehl", f"{message.name}: {done}", persona="jarvis", user=message.name)
        return self._reply(message, "jarvis", done)

    # --- giveaways --------------------------------------------------------------------------------------------------------
    def _order_giveaway(self, message, heard):
        running, kind = self.store.giveaway(), heard.intent
        def noted(actions, identity=None):
            """Only what really happened gets this far: everything else has already ended with a sentence."""
            self.oversight.giveaway_changed(message, kind, self.store.giveaway(identity))
            return actions
        if kind == "gewinnspiel_start":
            if running:
                return self._giveaway_state(message, "jarvis")
            if not heard.text:
                return self._reply(message, "jarvis", "Was gibt es zu gewinnen? Sag zum Beispiel: Jarvis, starte ein Gewinnspiel für einen Steam-Key, 5 Minuten.")
            return noted(self._start_giveaway({"prize": heard.text, "keyword": heard.keyword[:25] or KEYWORD, "minutes": max(1, min(1440, round((heard.seconds or 300) / 60))),
                                               "winners": heard.winners, "level": "alle", "platforms": []}, message.name, message.platform))
        ended = next((g for g in self.store.giveaways() if g["status"] == "beendet"), None)
        if kind == "gewinnspiel_neu":
            if running:
                return self._reply(message, "jarvis", "Das Gewinnspiel läuft noch. Sag „zieh den Gewinner“, dann beende ich es.")
            if not ended:
                return self._reply(message, "jarvis", "Es gab noch kein Gewinnspiel.")
            return noted(self._draw(ended["id"], message.name, again=True, also=message.platform), ended["id"])
        if not running:
            hint = " Für einen neuen Gewinner sag: Jarvis, zieh nochmal." if ended and self.clock() - ended["ends"] < 3600 else ""
            return self._reply(message, "jarvis", "Es läuft gerade kein Gewinnspiel." + hint)
        if kind == "gewinnspiel_abbruch":
            return noted(self._cancel_giveaway(running, message.name, message.platform), running["id"])
        return noted(self._draw(running["id"], message.name, also=message.platform), running["id"])

    def _start_giveaway(self, data, actor, also=""):
        giveaway = self.store.start_giveaway({**data, "prize": inserted(data["prize"])}, actor)
        self._log(also, "gewinnspiel", f"{actor} hat ein Gewinnspiel gestartet: {giveaway['prize']}.", persona="jarvis", user=actor)
        if not self._announces("gewinnspiel_start"):
            return []
        own, usual = (table["ansagen"]["gewinnspiel_start"] for table in (self.settings, schema.DEFAULT_SETTINGS))
        values = {"stichwort": giveaway["keyword"], "dauer": schema.duration_text(giveaway["minutes"] * 60)}
        more, actions = f" Es gewinnen {giveaway['winners']} Leute." if giveaway["winners"] > 1 else "", []
        for p in self._stages(giveaway, also):
            text = self._with_prize(own, p, giveaway["prize"], **values) or self._with_prize(usual, p, giveaway["prize"], **values)
            actions += self._say(p, "jarvis", text + more if len(text + more) <= self._room_for_text(p) else text, important=True)
        return actions

    def _stages(self, giveaway, also="", *, ending=False):
        """Where people hear about a giveaway. Whoever has entered also hears the end if Jarvis was switched off meanwhile."""
        entered = {e["platform"] for e in self.store.entries(giveaway["id"])} if ending else set()
        return [p for p in self._targets(giveaway["platforms"], also) if self._hosts(p) or p in entered and self._voice(p)]

    def _cancel_giveaway(self, giveaway, actor, also=""):
        places = self._stages(giveaway, also, ending=True)
        self.store.cancel_giveaway(giveaway["id"])
        self._log(also, "gewinnspiel", f"{actor} hat das Gewinnspiel abgebrochen.", persona="jarvis", user=actor)
        return [a for p in places for a in self._say(p, "jarvis", "Das Gewinnspiel wurde abgebrochen. Es gibt keinen Gewinner.", important=True)]

    def _draw(self, identity, actor, *, again=False, also=""):
        giveaway, winners = self.store.draw_giveaway(identity, self.rng, again=again)
        places = self._stages(giveaway, also, ending=True)
        self._log(also, "gewinnspiel", f"Gewonnen: {', '.join(w['name'] for w in winners) or 'niemand'} ({giveaway['prize']}).", persona="jarvis", user=actor)
        if not winners:
            return self._announce("gewinnspiel_leer", places, important=True, preis=giveaway["prize"])
        if not self._announces("gewinnspiel_ende"):
            return []
        actions = []
        own, usual = (table["ansagen"]["gewinnspiel_ende"] for table in (self.settings, schema.DEFAULT_SETTINGS))
        for platform in places:
            names = [f"@{w['name']}" if w["platform"] == platform else f"{w['name']} ({schema.PLATFORMS[w['platform']]})" for w in winners]
            told = lambda part, template: self._with_prize(template, platform, giveaway["prize"], gewinner=listed(names[:part], "und"))
            while names:  # Twenty winners do not fit into one YouTube message.
                template = own if told(1, own) else usual
                part = next((n for n in range(len(names), 0, -1) if told(n, template)), 1)
                actions += self._say(platform, "jarvis", told(part, template), important=True)
                names = names[part:]
        return actions

    def _with_prize(self, template, platform, prize, **values):
        """The whole announcement, if necessary with a shorter prize. "" if it does not fit at all: the word to write or a winner must not be cut off."""
        for length in (len(prize), 60, 20):
            text = self._fill(template, platform, self._streams.get(platform) or StreamInfo(), extra={**values, "preis": shorten(prize, length)}).replace("….", "…")
            if len(text) <= self._room_for_text(platform):
                return text
        return ""

    def _giveaway_state(self, message, persona):
        giveaway = self.store.giveaway()
        if giveaway:
            left = max(1, int(giveaway["ends"] - self.clock()))
            left = schema.duration_text(left - left % 60 if left >= 60 else left)
            count = {0: "Noch macht niemand mit", 1: "Eine Person macht mit"}.get(giveaway["entries"], f"{giveaway['entries']} Leute machen mit")
            return self._reply(message, persona, f"Es gibt: {shorten(giveaway['prize'], self._room_for_text(message.platform) - 110)}. Schreib {giveaway['keyword']} in den Chat. {count}, noch {left}.".replace("….", "…"))
        last = next((g for g in self.store.giveaways(5) if g["status"] == "beendet" and g["winner_list"] and self.clock() - g["ends"] < 86400), None)
        return self._reply(message, persona, "Gerade läuft kein Gewinnspiel." + (f" Zuletzt gewonnen: {listed([w['name'] for w in last['winner_list']], 'und')}." if last else ""))

    # --- once per second -----------------------------------------------------------------------------------------------------
    def tick(self, stream_by_platform: dict[str, StreamInfo], connected: list[str]) -> list[Action]:
        self._streams.update(stream_by_platform)
        self.connected = [p for p in schema.PLATFORMS if p in connected]
        actions = []
        self.oversight.tick()
        for _ in range(len(self._later)):
            when, platform, persona, text = self._later.popleft()
            if self.settings["aktiv"] and self.clock() - when < LATE:
                actions += self._say(platform, persona, text, important=True, since=when)
        actions += self._end_pauses()
        if self.settings["aktiv"]:
            giveaway = self.store.giveaway()
            if giveaway and giveaway["ends"] <= self.clock():
                chats = set(self.connected).intersection(self._stages(giveaway, ending=True))
                forgotten = not giveaway["entries"] and not any(self._takes_place(giveaway, p) for p in schema.PLATFORMS)  # switched off before anybody entered
                if chats or forgotten or self.clock() - giveaway["ends"] > GIVE_UP:  # Drawn without a chat, nobody would hear who won.
                    actions += self._draw(giveaway["id"], "Automatik")
            actions += self._stream_started()
            actions += self._run_timers()
        return actions

    def _end_pauses(self):
        actions = []
        for pause in self.store.due_pauses():
            late = self.clock() - pause["ends"]
            if pause["platform"] not in self.connected and late <= LATE:
                continue  # Say it as soon as the chat is back.
            if not self.store.finish_pause(pause["id"]):
                continue
            self._log(pause["platform"], "pause_ende", f"Die Pause von {pause['name']} ist vorbei.", persona="jarvis", user=pause["name"])
            if self.settings["aktiv"] and late <= LATE and pause["seconds"] >= QUIET_BELOW:
                # During a flood of spam nobody has to welcome back every single spammer.
                actions += self._announce("pause_ende", [pause["platform"]], important=pause["actor"] != "Automatik", user=pause["name"], dauer=schema.duration_text(pause["seconds"]), grund=pause["reason"])
        return actions

    def _stream_started(self):
        actions = []
        for platform in self.connected:
            stream = self._streams.get(platform) or StreamInfo()
            before, self._live[platform] = self._live.get(platform), stream.live
            fresh = before is False or (before is None and stream.started and self.clock() - stream.started < 300)
            if stream.live and fresh and not before:
                announced = self.store.meta("live_angesagt", {}) or {}
                if not stream.started or announced.get(platform) != stream.started:
                    self.store.set_meta("live_angesagt", {**announced, platform: stream.started})
                    if self.settings["aufgaben"]["automatisch"]:
                        actions += self._announce("live_start", [platform], titel=stream.title, spiel=stream.game, kanal=self._channel(stream))
        return actions

    def _run_timers(self):
        now = self.clock()
        if now - self._last_timer < 60 or not self.settings["aufgaben"]["automatisch"]:
            return []
        waiting = sorted((t for t in self.timers if t["enabled"]), key=lambda t: t["last_run"] or self._timer_seen[t["id"]])
        for timer in waiting:
            live = [p for p in (timer["platforms"] or schema.PLATFORMS) if p in self.connected and self._voice(p) and (self._streams.get(p) or StreamInfo()).live]
            if not live:
                continue
            started = min(self._streams[p].started for p in live)
            if now - max(timer["last_run"] or self._timer_seen[timer["id"]], started) < timer["minutes"] * 60:
                continue
            base = self._timer_base[timer["id"]]
            if sum(self._count.get(p, 0) - base.get(p, 0) for p in live) < timer["min_messages"]:
                continue
            actions = [a for p in live if not self._missing(timer["text"], self._streams[p]) for a in self._say(p, timer["persona"], self._fill(timer["text"], p, self._streams[p]))]
            if not actions:
                continue
            self.store.timer_ran(timer["id"])
            timer["last_run"] = self._last_timer = now
            self._timer_base[timer["id"]] = dict(self._count)
            self._log("", "timer", f"Automatische Nachricht „{timer['name']}“ geschickt.", persona=actions[0].persona)
            return actions
        return []

    # --- buttons on the website -------------------------------------------------------------------------------------------------
    def web_action(self, kind, payload, actor) -> list[Action]:
        """Raises schema.InputError with a sentence for the website if it is not possible."""
        if not isinstance(payload, dict):
            raise schema.InputError("Da fehlen Angaben. Bitte lade die Seite neu.")
        if kind == "say":
            places = self._targets(schema.platforms(payload.get("platforms")))
            if not places:
                raise schema.InputError("Gerade ist kein Chat verbunden.")
            persona = schema.choice(str(payload.get("persona", "jarvis")), "Wer schreibt", schema.PERSONAS)
            places = self._where(places, lambda p: "" if self._on(p, persona) else f"{schema.PERSONAS[persona]} ist {{ort}} ausgeschaltet."
                                 + (f" Nimm dort {schema.PERSONAS[other]}, oder schalte {schema.PERSONAS[persona]} wieder ein." if (other := self._voice(p)) else ""))
            text = plain(schema.text_field(payload.get("text", ""), "Nachricht", 450))
            problems = {p: self._missing(text, self._streams.get(p) or StreamInfo()) for p in places}
            if all(problems.values()):
                raise schema.InputError(problems[places[0]])
            actions = [a for p in places if not problems[p] for a in self._say(p, persona, self._fill(text, p, self._streams.get(p) or StreamInfo()), free=True, actor=actor)]
            if not actions:
                raise schema.InputError("Diese Nachricht ist leer. Bitte schreib noch etwas dazu.")
            self._log("", "ansage", f"{actor} ließ schreiben: {text}", persona=persona, user=actor)
            return actions
        if kind == "gewinnspiel_start":
            data = schema.validate_giveaway(payload)
            places = self._targets(data["platforms"])
            if not places:
                raise schema.InputError("Gerade ist kein Chat verbunden.")
            self._where(places, lambda p: self._obstacle(kind, p))
            return self._start_giveaway(data, actor)
        if kind in {"gewinnspiel_ende", "gewinnspiel_neu", "gewinnspiel_abbruch"}:
            giveaway = self.store.giveaway(str(payload["id"])) if payload.get("id") else None
            if not giveaway:
                raise schema.InputError("Dieses Gewinnspiel gibt es nicht mehr.")
            if kind == "gewinnspiel_neu" and (places := self._targets(giveaway["platforms"])):  # Ending one that runs is always possible.
                self._where(places, lambda p: self._obstacle(kind, p))
            return self._cancel_giveaway(giveaway, actor) if kind == "gewinnspiel_abbruch" else self._draw(giveaway["id"], actor, again=kind == "gewinnspiel_neu")
        if kind not in {"pause", "unpause", "ban", "unban"}:
            raise schema.InputError("Diese Aktion gibt es nicht.")
        platform = schema.choice(str(payload.get("platform")), "Plattform", schema.PLATFORMS)
        name = plain(schema.text_field(payload.get("name", ""), "Name", 100)).lstrip("@ ")
        if not name:
            raise schema.InputError("Bitte schreib einen Namen dazu.")
        if self.connected and platform not in self.connected:
            raise schema.InputError(f"{schema.PLATFORMS[platform]} ist gerade nicht verbunden.")
        self._where([platform], lambda p: self._obstacle({"ban": "bann"}.get(kind, kind), p))
        if kind == "unpause" and (pause := self.store.find_pause(platform, name)):
            return self._unpause(pause, actor)
        person, near, note = self._find(platform, name)
        if note:
            raise schema.InputError(note)
        if not person or person["name"].casefold() != name.casefold() and self._logins.get((platform, name.casefold())) != person["user_id"]:
            near = near or ([person["name"]] if person else [])
            raise schema.InputError(f"Meinst du {listed(near)}? Bitte schreib den Namen genau so." if near else f"„{name}“ hat hier noch nichts geschrieben. Bitte prüfe den Namen.")
        if kind in {"pause", "ban"} and (shield := self._shield(person)):
            raise schema.InputError(shield)
        if kind == "pause":
            return self._pause(person, schema.whole(payload.get("seconds", DEFAULT_PAUSE), "Dauer", 1, schema.MAX_TIMEOUT), payload.get("reason") or "", actor)
        if kind == "ban":
            return self._ban(person, payload.get("reason") or "", actor)
        return self._unban(person, actor) if kind == "unban" else self._unpause({**person, "id": 0}, actor)

    @staticmethod
    def _where(places, obstacle):
        """The places without an obstacle. If there is none, the person on the website learns why."""
        why = {p: obstacle(p) for p in places}
        free = [p for p in places if not why[p]]
        if not free:
            same = [p for p in places if why[p] == why[places[0]]]
            raise schema.InputError(for_website(why[places[0]], "auf " + listed([schema.PLATFORMS[p] for p in same], "und")))
        return free

    def left_out(self, kind, payload):
        """For a message or a giveaway from the website: which chat got nothing because its bot is switched off."""
        persona = {"say": str(payload.get("persona", "jarvis")), "gewinnspiel_start": "jarvis"}.get(kind)
        silent = [schema.PLATFORMS[p] for p in self._targets(schema.platforms(payload.get("platforms"))) if persona and not self._on(p, persona)]
        return f"Auf {listed(silent, 'und')} nicht, dort ist {schema.PERSONAS[persona]} ausgeschaltet." if silent else ""

    def still(self, action):
        """Call directly before the platform gets an action: a slow chat may be seconds behind, and a bot may have been switched off meanwhile.

        Somebody else can say it or let a person back in. Everything else is dropped (None).
        """
        if action.platform not in schema.PLATFORMS or self._on(action.platform, action.persona):
            return action
        persona = self._voice(action.platform) if action.kind in {"say", "unpause", "unban"} else ""
        return replace(action, persona=persona) if persona else None

    # --- speaking ------------------------------------------------------------------------------------------------------------------
    def _targets(self, wanted=None, also=""):
        """Platforms to write to: the wanted ones that are connected, plus the one the order came from."""
        ready = set(self.connected) or {c["platform"] for c in self.store.connections() if c["role"] == "kanal" and c["status"] == "verbunden"}
        if also:
            ready.add(also)
        return [p for p in schema.PLATFORMS if p in ready and (not wanted or p in wanted)]

    def _room_for_text(self, platform):
        """The platform may put "Jarvis: " in front (see the speaker choice of the connectors)."""
        return schema.CHAT_LIMIT[platform] - (0 if self.settings["namen_zeigen"] == "nie" else len("Jarvis: "))

    def _say(self, platform, persona, text, *, reply_to="", needs_success=False, important=False, free=False, by_viewer=False, actor="Automatik", since=None):
        """One message, or nothing when the bot already wrote too much. `important` ones wait, `free` ones always go."""
        text, persona = shorten(safe_text(text), self._room_for_text(platform)), self._voice(platform, persona)
        if not text or not persona:
            return []
        now, times = self.clock(), self._times.setdefault(platform, deque())
        while times and now - times[0] >= SELF_WINDOW:
            times.popleft()
        if not free:
            if len(times) >= (VIEWER_LIMIT if by_viewer else SELF_LIMIT):
                if important and not needs_success:
                    self._later.append((since or now, platform, persona, text))
                return []
            times.append(now)
        self._sent.setdefault(platform, deque(maxlen=40)).append((now, text))
        return [Action("say", platform, persona, text=text, reply_to=reply_to, needs_success=needs_success, actor=actor)]

    def _reply(self, message, persona, text):
        return self._say(message.platform, persona, text, reply_to=message.message_id, by_viewer=not schema.level_at_least(message.level, "mod"))

    def _announcement(self, key, platform, **values):
        template = self.settings["ansagen"][key]
        if "grund" in values and not values["grund"]:
            template = re.sub(r"\s*(?:Grund|Wegen|Weil)?\s*:?\s*\{grund\}\s*[.!]?", "", template, flags=re.I)
        return self._fill(template, platform, self._streams.get(platform) or StreamInfo(), extra=values)

    def _announces(self, key):
        return self.settings["ansagen_aktiv"][key] and bool(self.settings["ansagen"][key].strip())

    def _announce(self, key, platforms, *, needs_success=False, important=False, by_viewer=False, **values):
        if not self._announces(key):
            return []
        return [a for p in platforms for a in self._say(p, schema.SPEAKER[key], self._announcement(key, p, **values), needs_success=needs_success, important=important, by_viewer=by_viewer)]

    def _fill(self, template, platform, stream, *, user="", target="", text="", anzahl=0, extra=None):
        """Replace {variables} in one pass, so inserted text is never searched for variables again."""
        def value(match):
            name, detail = match.group(1), match.group(2)
            if extra and name in extra:
                return inserted(str(extra[name])) if name != "stichwort" else str(extra[name])
            if name == "zufall" and detail and (numbers := re.fullmatch(r"\s*(\d{1,9})\s*-\s*(\d{1,9})\s*", detail)):
                return str(self.rng.randint(*sorted(map(int, numbers.groups()))))
            if name == "link" and detail:
                link = self._link(detail)
                return link["url"] if link else ""
            if detail:
                return match.group()
            if name == "ziel":
                return re.sub(r"[^\w.\-]", "", target.lstrip("@"))[:60]
            known = {"user": lambda: inserted(user), "text": lambda: inserted(text), "kanal": lambda: self._channel(stream), "anzahl": lambda: str(anzahl),
                     "titel": lambda: inserted(stream.title) or "noch kein Titel", "spiel": lambda: inserted(stream.game) or "noch kein Spiel",
                     "laufzeit": lambda: self._uptime(stream), "zuschauer": lambda: str(stream.viewers)}
            return known[name]() if name in known else match.group()
        return re.sub(r"\{([a-zäöüß]+)(?::([^{}]{1,40}))?\}", value, template)

    def _channel(self, stream):
        return inserted(self.settings["kanalname"] or stream.channel) or "Der Kanal"

    def _uptime(self, stream):
        seconds = max(0, int(self.clock() - stream.started)) if stream.started else 0
        if seconds < 60:
            return schema.duration_text(seconds)
        hours, minutes = seconds // 3600, seconds % 3600 // 60  # "137 Minuten" would be hard to read
        return " und ".join(schema.duration_text(part) for part in (hours * 3600, minutes * 60) if part)


def _capital(text):
    return text[:1].upper() + text[1:]
