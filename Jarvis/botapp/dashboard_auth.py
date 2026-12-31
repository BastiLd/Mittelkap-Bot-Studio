"""Local web identities and the same authorization rules at HTTP and bot execution."""
from __future__ import annotations

import copy
import hashlib
import hmac
import json
import re
import secrets
import time
import uuid

OWNER_ACCOUNT_ID = "owner"
# "tours": guided tours this person has already seen, so none starts twice on another device.
DEFAULT_PREFERENCES = {"identity_order": "name", "theme": "retro", "reduced_motion": False, "tours": []}
# Every right that can be handed out: group -> (id, label, what the person can then do). Only these small rights are stored.
RIGHTS = {
    "Discord: ansehen": (
        ("view.overview", "Übersicht ansehen", "Sieht, ob Jarvis und Ultron laufen und wie viele Leute auf dem Server sind."),
        ("view.analytics.zahlen", "Zahlen ansehen", "Sieht, wie viel geschrieben und gesprochen wurde und wie viele Punkte (XP) es gibt."),
        ("view.analytics.rangliste", "Rangliste ansehen", "Sieht, wer die meisten Punkte (XP) hat."),
        ("view.logs.nachrichten", "Gelöschte und geänderte Nachrichten ansehen", "Sieht im Protokoll, was jemand gelöscht oder geändert hat."),
        ("view.logs.moderation", "Strafen im Protokoll ansehen", "Sieht, wer eine Pause bekommen hat oder rausgeworfen wurde und warum."),
        ("view.logs.mitglieder", "Sehen, wer kommt und geht", "Sieht im Protokoll, wer dazukommt, wer geht und welche Rollen sich ändern."),
        ("view.members", "Mitglieder und Rollen ansehen", "Sieht alle Leute auf dem Server und ihre Rollen."),
        ("view.settings", "Alle Einstellungen ansehen", "Sieht, wie Jarvis und Ultron eingestellt sind, kann aber nichts ändern."),
    ),
    "Discord: einstellen": (
        ("edit.channels.jarvis", "Kanäle für Jarvis aussuchen", "Bestimmt, in welche Discord-Kanäle Jarvis schreibt."),
        ("edit.channels.ultron", "Kanäle für Ultron aussuchen", "Bestimmt, in welche Discord-Kanäle Ultron schreibt."),
        ("edit.links", "Links zu den Profilen ändern", "Ändert die Links zu YouTube, Twitch und den anderen Seiten."),
        ("edit.sources.liste", "Videos und Streams zum Melden eintragen", "Bestimmt, von welchen Kanälen neue Videos und Streams gemeldet werden und wohin."),
        ("edit.sources.tempo", "Einstellen, wie schnell gemeldet wird", "Bestimmt, wie oft nach neuen Videos und Streams geschaut wird und wie lange die Meldung wartet."),
        ("edit.activity.text", "Punkte fürs Schreiben einstellen", "Bestimmt, wie viele Punkte (XP) es für Nachrichten gibt."),
        ("edit.activity.sprache", "Punkte fürs Sprechen einstellen", "Bestimmt, wie viele Punkte (XP) es für Sprachkanäle und Sprachnachrichten gibt."),
        ("edit.birthdays", "Geburtstagsgrüße einstellen", "Bestimmt, um wie viel Uhr die Grüße kommen."),
        ("edit.commands.schalten", "Discord-Befehle an- und ausschalten", "Schaltet einzelne Befehle in Discord an oder aus."),
        ("edit.commands.sichtbarkeit", "Bestimmen, wo Discord-Befehle gehen", "Bestimmt, in welchen Kanälen ein Befehl geht und wer die Antwort sieht."),
        ("edit.commands.namen", "Discord-Befehle umbenennen", "Ändert den Namen und die Beschreibung von Befehlen in Discord."),
        ("edit.embeds.texte", "Texte der Nachrichten ändern", "Ändert, was in den Nachrichten von Jarvis und Ultron steht."),
        ("edit.embeds.karten", "Bilder und Karten gestalten", "Ändert die Bilder und Karten in den Nachrichten."),
        ("edit.embeds.farbe", "Farben der Nachrichten ändern", "Ändert die Farben der Nachrichten."),
        ("edit.general.name", "Den Namen des Streamers ändern", "Ändert den Namen, der in den Meldungen steht."),
        ("edit.general.funktionen", "Aufgaben in Discord an- und ausschalten", "Bestimmt, was Jarvis und Ultron in Discord überhaupt tun."),
        ("edit.general.protokoll", "Bestimmen, ob gelöschte Texte im Protokoll stehen", "Schaltet an oder aus, dass der Text gelöschter Nachrichten aufgeschrieben wird."),
        ("edit.roles", "Rollen als Belohnung vergeben lassen", "Bestimmt, welche Rolle jemand ab welcher Stufe von allein bekommt."),
    ),
    "Discord: ausführen": (
        ("manage.xp.geben", "Punkte (XP) schenken", "Gibt Leuten Punkte dazu."),
        ("manage.xp.nehmen", "Punkte (XP) wegnehmen", "Zieht Leuten Punkte ab."),
        ("manage.xp.booster", "Punkte-Booster starten und beenden", "Lässt alle oder einzelne Leute eine Zeit lang mehr Punkte sammeln."),
        ("run.scan.starten", "Ältere Nachrichten nachladen", "Lässt den Bot seine alten Nachrichten noch einmal einlesen."),
        ("run.scan.einstellen", "Einstellen, wie viel nachgeladen wird", "Bestimmt, wie viele alte Nachrichten der Bot nach einem Neustart einliest."),
        ("run.sync", "Befehle in Discord aktualisieren", "Überträgt neue Namen von Befehlen zu Discord."),
        ("send.messages", "Als Bot in Discord schreiben", "Schickt Nachrichten mit Jarvis oder Ultron in einen Kanal."),
    ),
    "Discord: Moderation": (
        ("moderate.timeout.kurz", "In Discord kurze Pausen geben (bis 1 Stunde)", "Gibt jemandem bis zu 1 Stunde Pause (Timeout) in Discord."),
        ("moderate.timeout.lang", "In Discord lange Pausen geben (über 1 Stunde)", "Gibt jemandem bis zu 28 Tage Pause (Timeout) in Discord."),
        ("moderate.untimeout", "Pausen in Discord vorzeitig beenden", "Lässt jemanden in Discord wieder schreiben, bevor die Pause vorbei ist."),
        ("moderate.kick", "Leute vom Server werfen", "Wirft jemanden vom Discord-Server. Mit einer Einladung kann die Person wiederkommen."),
        ("moderate.ban", "Leute vom Server sperren", "Sperrt jemanden vom Discord-Server (Bann). Die Person kommt nicht mehr herein."),
        ("moderate.unban", "Gesperrte Leute wieder auf den Server lassen", "Hebt eine Sperre (Bann) in Discord auf."),
        ("moderate.reinvite", "Leute wieder einladen", "Schickt jemandem eine neue Einladung zum Discord-Server."),
    ),
    "Live-Chat: ansehen": (
        ("social.view.chat", "Den Live-Chat mitlesen", "Sieht den Chat von Twitch und YouTube und wer gerade Pause hat."),
        ("social.view.befehle", "Befehle ansehen", "Sieht alle Befehle für den Live-Chat und ihre Antworten."),
        ("social.view.links", "Links ansehen", "Sieht die Liste mit deinen Links."),
        ("social.view.timer", "Automatische Nachrichten ansehen", "Sieht, welche Nachrichten von allein in den Chat kommen."),
        ("social.view.schutz", "Schutz ansehen", "Sieht die Regeln gegen Spam, die verbotenen Wörter und die Stammgäste."),
        ("social.view.gewinnspiel", "Gewinnspiele ansehen", "Sieht, was es zu gewinnen gibt, wer mitmacht und wer gewonnen hat."),
        ("social.view.verlauf", "Verlauf ansehen", "Sieht, was Jarvis und Ultron im Live-Chat getan haben."),
        ("social.view.bots", "Einstellungen von Jarvis und Ultron ansehen", "Sieht, wo die beiden an sind, was sie sagen und welche Konten verbunden sind."),
        ("social.probe", "Im Test-Chat ausprobieren", "Schreibt zum Üben mit Jarvis und Ultron. Im echten Chat sieht das niemand."),
    ),
    "Live-Chat: Befehle und Links": (
        ("social.befehle.neu", "Neue Befehle anlegen", "Legt neue Befehle für den Live-Chat an."),
        ("social.befehle.aendern", "Befehle ändern", "Ändert bei einem Befehl den Namen, die Antwort und wer ihn benutzen darf."),
        ("social.befehle.schalten", "Befehle an- und ausschalten", "Schaltet einzelne Befehle an oder aus, ohne sie zu ändern."),
        ("social.befehle.loeschen", "Befehle löschen", "Löscht Befehle für immer."),
        ("social.links.neu", "Neue Links eintragen", "Trägt neue Links in die Liste ein."),
        ("social.links.aendern", "Links ändern", "Ändert Links und bestimmt, welcher der Hauptlink ist."),
        ("social.links.loeschen", "Links löschen", "Löscht Links für immer."),
        ("social.timer.neu", "Neue automatische Nachrichten anlegen", "Legt Nachrichten an, die von allein in den Chat kommen."),
        ("social.timer.aendern", "Automatische Nachrichten ändern", "Ändert den Text und wie oft die Nachricht kommt."),
        ("social.timer.schalten", "Automatische Nachrichten an- und ausschalten", "Schaltet einzelne automatische Nachrichten an oder aus, ohne sie zu ändern."),
        ("social.timer.loeschen", "Automatische Nachrichten löschen", "Löscht automatische Nachrichten für immer."),
    ),
    "Live-Chat: Schutz und Texte": (
        ("social.schutz.schalten", "Schutz an- und ausschalten", "Schaltet einzelne Regeln an oder aus, zum Beispiel die gegen fremde Links."),
        ("social.schutz.regeln", "Einstellen, wie streng der Schutz ist", "Bestimmt, ab wann eine Nachricht zu viel ist und wie lang die Pause dafür wird."),
        ("social.schutz.woerter", "Verbotene Wörter ändern", "Ändert die Liste mit Wörtern, die niemand schreiben darf."),
        ("social.schutz.ausnahmen", "Ausnahmen beim Schutz festlegen", "Bestimmt, für wen eine Regel nicht gilt und welche Seiten jeder verlinken darf."),
        ("social.stammgaeste", "Stammgäste verwalten", "Bestimmt, wer ein Stammgast ist und ab wann jemand einer wird."),
        ("social.texte", "Ändern, was Jarvis und Ultron sagen", "Ändert die Texte der beiden, zum Beispiel wenn eine Pause vorbei ist."),
        ("social.sagen", "Als Jarvis oder Ultron schreiben", "Schickt sofort eine Nachricht in den echten Live-Chat."),
    ),
    "Live-Chat: Moderation": (
        ("social.pause.kurz", "Im Live-Chat kurze Pausen geben (bis 10 Minuten)", "Gibt jemandem im Live-Chat bis zu 10 Minuten Pause (Timeout)."),
        ("social.pause.lang", "Im Live-Chat lange Pausen geben (über 10 Minuten)", "Gibt jemandem im Live-Chat bis zu 14 Tage Pause (Timeout)."),
        ("social.pause.beenden", "Pausen im Live-Chat vorzeitig beenden", "Lässt jemanden im Live-Chat wieder schreiben, bevor die Pause vorbei ist."),
        ("social.bann", "Leute aus dem Chat werfen", "Sperrt jemanden im Live-Chat ohne Ende (Bann)."),
        ("social.entbannen", "Gesperrte Leute wieder in den Chat lassen", "Hebt eine Sperre (Bann) im Live-Chat auf."),
    ),
    "Live-Chat: Gewinnspiele": (
        ("social.gewinnspiel.starten", "Gewinnspiele starten", "Startet ein Gewinnspiel im Live-Chat."),
        ("social.gewinnspiel.ziehen", "Gewinner ziehen", "Beendet das Gewinnspiel und zieht den Gewinner."),
        ("social.gewinnspiel.neu", "Noch einmal ziehen", "Zieht nach dem Ende noch einen Gewinner."),
        ("social.gewinnspiel.abbrechen", "Gewinnspiele abbrechen", "Bricht ein Gewinnspiel ab. Dann gewinnt niemand."),
    ),
    "Live-Chat: Jarvis und Ultron": (
        ("social.bots.schalten", "Jarvis und Ultron einzeln an- und ausschalten", "Bestimmt, wer von den beiden auf Twitch und auf YouTube dabei ist."),
        ("social.bots.aufgaben", "Aufgaben der beiden an- und ausschalten", "Bestimmt, was die beiden tun, zum Beispiel Links schicken, plaudern oder den Chat sauber halten."),
        ("social.zuruf", "Einstellen, auf wen die beiden hören", "Bestimmt, wer Jarvis und Ultron im Chat etwas auftragen darf."),
        ("social.einstellungen", "Allgemeines für den Live-Chat einstellen", "Ändert zum Beispiel den Kanalnamen und das Zeichen vor den Befehlen."),
        ("social.anaus", "Alles auf einmal an- und ausschalten", "Schaltet Jarvis und Ultron im Live-Chat ganz an oder ganz aus."),
    ),
    "Konten verbinden": (
        ("social.verbinden.twitch", "Twitch verbinden", "Meldet Twitch-Konten für den Kanal, Jarvis und Ultron an."),
        ("social.verbinden.youtube", "YouTube verbinden", "Meldet YouTube-Konten für den Kanal, Jarvis und Ultron an."),
        ("social.trennen", "Konten trennen", "Meldet verbundene Konten wieder ab. Dann ist es im Chat still, und im Discord fehlen die Stream-Meldungen."),
        ("social.zugang", "Zugangsdaten eintragen", "Trägt die Schlüssel von Twitch und Google ein, die zum Verbinden nötig sind."),
    ),
    "Zugänge verwalten": (
        ("users.create", "Neue Zugänge anlegen", "Legt für andere Leute einen Zugang zu dieser Website an."),
        ("users.edit", "Namen von Zugängen ändern", "Ändert, wie andere Leute auf dieser Website heißen."),
        ("users.password", "Passwörter von anderen neu setzen", "Gibt anderen Leuten ein neues Passwort für diese Website."),
        ("users.permissions", "Eigene Rechte weitergeben", "Gibt anderen Leuten Rechte, die man selbst hat, und nimmt sie wieder weg."),
        ("users.disable", "Zugänge sperren und wieder freigeben", "Sperrt andere Leute von dieser Website aus oder lässt sie wieder hinein."),
    ),
}
LABELS = {key: label for entries in RIGHTS.values() for key, label, _ in entries}
PERMISSIONS = set(LABELS)
# The broad rights from before. They are never stored any more and mean "has at least one of these". That is enough
# to decide whether somebody sees a page; every change needs its exact small right, see allow().
PARENTS = {
    "view.analytics": ("Zahlen und Rangliste ansehen", ("view.analytics.zahlen", "view.analytics.rangliste")),
    "view.logs": ("Protokoll ansehen", ("view.logs.nachrichten", "view.logs.moderation", "view.logs.mitglieder")),
    "edit.channels": ("Kanäle aussuchen", ("edit.channels.jarvis", "edit.channels.ultron")),
    "edit.sources": ("Videos und Streams einstellen", ("edit.sources.liste", "edit.sources.tempo")),
    "edit.activity": ("Punkte (XP) einstellen", ("edit.activity.text", "edit.activity.sprache")),
    "edit.commands": ("Befehle in Discord ändern", ("edit.commands.schalten", "edit.commands.sichtbarkeit", "edit.commands.namen")),
    "edit.embeds": ("Nachrichten gestalten", ("edit.embeds.texte", "edit.embeds.karten", "edit.embeds.farbe")),
    "edit.general": ("Allgemeines in Discord einstellen", ("edit.general.name", "edit.general.funktionen", "edit.general.protokoll")),
    "manage.xp": ("Punkte (XP) verwalten", ("manage.xp.geben", "manage.xp.nehmen", "manage.xp.booster")),
    "run.scan": ("Ältere Nachrichten nachladen", ("run.scan.starten", "run.scan.einstellen")),
    "moderate.timeout": ("Pausen in Discord geben", ("moderate.timeout.kurz", "moderate.timeout.lang")),
    "social.view": ("Den Bereich Social Media ansehen", ("social.view.chat", "social.view.befehle", "social.view.links", "social.view.timer",
        "social.view.schutz", "social.view.gewinnspiel", "social.view.verlauf", "social.view.bots", "social.probe")),
    "social.edit": ("Im Live-Chat etwas ändern", ("social.befehle.neu", "social.befehle.aendern", "social.befehle.schalten", "social.befehle.loeschen",
        "social.links.neu", "social.links.aendern", "social.links.loeschen", "social.timer.neu", "social.timer.aendern", "social.timer.schalten", "social.timer.loeschen",
        "social.schutz.schalten", "social.schutz.regeln", "social.schutz.woerter", "social.schutz.ausnahmen", "social.texte", "social.sagen", "social.zuruf",
        "social.stammgaeste", "social.einstellungen", "social.anaus", "social.bots.schalten", "social.bots.aufgaben")),
    "social.moderate": ("Leute im Live-Chat pausieren oder rauswerfen", ("social.pause.kurz", "social.pause.lang", "social.pause.beenden", "social.bann", "social.entbannen")),
    "social.giveaway": ("Gewinnspiele machen", ("social.gewinnspiel.starten", "social.gewinnspiel.ziehen", "social.gewinnspiel.neu", "social.gewinnspiel.abbrechen")),
    "social.connect": ("Konten verbinden", ("social.verbinden.twitch", "social.verbinden.youtube", "social.trennen", "social.zugang")),
}
# Whoever may change something also has to see it. Discord pages show a person their own part of the settings anyway.
NEEDS = {
    "moderate.timeout.lang": ("moderate.timeout.kurz",), "social.pause.lang": ("social.pause.kurz",),
    **{f"social.{area}.{what}": (f"social.view.{area}",) for area in ("befehle", "links", "timer") for what in ("neu", "aendern", "schalten", "loeschen")
       if f"social.{area}.{what}" in LABELS},
    **{f"social.schutz.{what}": ("social.view.schutz",) for what in ("schalten", "regeln", "woerter", "ausnahmen")}, "social.stammgaeste": ("social.view.schutz",),
    **{key: ("social.view.chat",) for key in ("social.sagen", "social.pause.kurz", "social.pause.beenden", "social.bann", "social.entbannen")},
    **{key: ("social.view.gewinnspiel",) for key in PARENTS["social.giveaway"][1]},
    **{key: ("social.view.bots",) for key in ("social.texte", "social.zuruf", "social.einstellungen", "social.anaus", "social.bots.schalten", "social.bots.aufgaben", *PARENTS["social.connect"][1])},
}
DANGER = {"moderate.timeout.lang", "moderate.ban", "moderate.kick", "edit.roles", "social.befehle.loeschen", "social.links.loeschen", "social.timer.loeschen",
          "social.anaus", "social.bann", *PARENTS["social.connect"][1], "users.create", "users.edit", "users.password", "users.permissions", "users.disable"}
PARENT_OF = {leaf: parent for parent, (_, leaves) in PARENTS.items() for leaf in leaves}
USER_PERMISSIONS = {key for key in PERMISSIONS if key.startswith("users.")}
MODERATION_PERMISSIONS = {key for key in PERMISSIONS if key.startswith("moderate.")}
SHORT_TIMEOUT = 3600  # Seconds. Everything longer is a long pause.
# Each value of a Discord setting -> its right. Ordinary settings are one value; cards and commands have several inside.
SETTING_RIGHTS = {
    "links": "edit.links", "sources": "edit.sources.liste",
    "stream_delay_seconds": "edit.sources.tempo", "poll_seconds": "edit.sources.tempo", "live_poll_seconds": "edit.sources.tempo",
    "text_xp": "edit.activity.text", "minimum_message_length": "edit.activity.text", "text_cooldown_seconds": "edit.activity.text",
    "voice_enabled": "edit.activity.sprache", "voice_xp_per_minute": "edit.activity.sprache",
    "voice_message_xp_per_minute": "edit.activity.sprache", "voice_minimum_members": "edit.activity.sprache",
    "birthday_time": "edit.birthdays", "timezone": "edit.birthdays", "leap_day": "edit.birthdays",
    "messages": "edit.embeds.texte", "color": "edit.embeds.farbe",
    "creator_name": "edit.general.name", "features": "edit.general.funktionen", "log_message_content": "edit.general.protokoll",
    "level_roles": "edit.roles", "history_scan_limit": "run.scan.einstellen", "history_scan_overrides": "run.scan.einstellen",
}
PART_RIGHTS = {
    "command_settings": {"enabled": "edit.commands.schalten", "ephemeral": "edit.commands.sichtbarkeit", "allowed_channel_ids": "edit.commands.sichtbarkeit",
                         "name": "edit.commands.namen", "description": "edit.commands.namen"},
    "embed_templates": {**{field: "edit.embeds.texte" for field in ("title", "description", "footer", "author", "fields", "section_divider")},
                        **{field: "edit.embeds.karten" for field in ("image_url", "thumbnail_url", "use_default_banner", "image_style")}, "color": "edit.embeds.farbe"},
}
OWNER_SETTINGS = {"admin_role_ids", "moderator_role_ids", "protected_role_ids"}
SETTING_KEYS = {"channels", *SETTING_RIGHTS, *PART_RIGHTS}
XP_RIGHTS = {"add": ("manage.xp.geben",), "remove": ("manage.xp.nehmen",), "set": ("manage.xp.geben", "manage.xp.nehmen"),
             "boost": ("manage.xp.booster",), "cancel_boost": ("manage.xp.booster",)}
# The bots write these titles, see event_log() in discord_client.py. A title that is not listed is only shown to people who may see everything.
EVENT_RIGHTS = {
    **{title: "view.logs.nachrichten" for title in ("Nachricht gelöscht", "Nachricht bearbeitet")},
    **{title: "view.logs.mitglieder" for title in ("Mitglied beigetreten", "Mitglied ausgetreten", "Mitglied geändert", "Mitgliedsrollen geändert",
                                                   "Rolle erstellt", "Rolle geändert", "Rolle gelöscht")},
    **{title: "view.logs.moderation" for title in ("Mitglied gebannt", "Mitglied entbannt", "Bann", "Entbannung", "Kick", "Timeout geändert")},
}


class AuthorizationError(ValueError):
    pass


def catalog():
    return [{"id": key, "label": label, "group": group, "help": text, "parent": PARENT_OF.get(key, ""), "danger": key in DANGER, "needs": sorted(needed([key]))}
            for group, entries in RIGHTS.items() for key, label, text in entries]


def permission_parents():
    return {parent: list(leaves) for parent, (_, leaves) in PARENTS.items()}


def needed(permissions):
    """Everything these rights need as well, also in several steps, without the rights themselves."""
    found, waiting = set(), list(permissions)
    while waiting:
        fresh = set(NEEDS.get(waiting.pop(), ())) - found
        found |= fresh
        waiting += fresh
    return found - set(permissions)


def small_permissions(stored):
    """(small rights, unknown ones). A broad right means all of its parts: that is what an older version or an old browser tab had in mind."""
    known, unknown = set(), []
    for key in stored if isinstance(stored, list) else []:
        if isinstance(key, str) and key in PARENTS:
            known.update(PARENTS[key][1])
        elif isinstance(key, str) and key in PERMISSIONS:
            known.add(key)
        else:
            unknown.append(str(key)[:80])
    return sorted(known), unknown


def hash_password(password, salt):
    return hashlib.scrypt(password.encode("utf-8"), salt=salt, n=16384, r=8, p=1, dklen=32).hex()


def password_record(password):
    if not isinstance(password, str) or not 12 <= len(password) <= 256:
        raise ValueError("Bitte ein Passwort mit 12 bis 256 Zeichen wählen.")
    salt = secrets.token_bytes(16)
    return json.dumps({"salt": salt.hex(), "hash": hash_password(password, salt)})


def password_matches(password, record):
    if not isinstance(password, str) or len(password) > 256 or not record:
        return False
    try:
        data = json.loads(record)
        return hmac.compare_digest(hash_password(password, bytes.fromhex(data["salt"])), data["hash"])
    except (ValueError, KeyError, TypeError):
        return False


def validate_permissions(value):
    if not isinstance(value, list) or len(value) > 500 or small_permissions(value)[1]:
        raise ValueError("Mindestens eins dieser Rechte gibt es nicht. Bitte lade die Seite neu.")
    return small_permissions(value)[0]


def validate_preferences(value, current=None):
    if not isinstance(value, dict) or set(value) - set(DEFAULT_PREFERENCES):
        raise ValueError("Unbekannte persönliche Einstellung.")
    result = {**DEFAULT_PREFERENCES, **(current or {}), **value}
    if result["identity_order"] not in {"name", "id"} or result["theme"] not in {"retro", "dark", "midnight", "graphite", "paper"} or type(result["reduced_motion"]) is not bool:
        raise ValueError("Bitte gültige Anzeige-Reihenfolge, Design und Animationseinstellung wählen.")
    tours = result["tours"]
    if not isinstance(tours, list) or len(tours) > 50 or any(not isinstance(t, str) or not re.fullmatch(r"[a-z0-9-]{1,40}", t) for t in tours):
        raise ValueError("Diese Liste von Rundgängen ist ungültig.")
    result["tours"] = list(dict.fromkeys(tours))
    return result


def _display(value):
    if not isinstance(value, str) or not 1 <= len(value.strip()) <= 64 or any(ord(c) < 32 for c in value):
        raise ValueError("Der Anzeigename braucht 1–64 druckbare Zeichen.")
    return value.strip()


def has(user, permission):
    """A small right: the person has it. A broad one: the person has at least one of its parts."""
    if not user or not user.get("enabled"):
        return False
    held = user.get("permissions", [])
    return bool(user.get("is_owner") or any(key in held for key in (PARENTS[permission][1] if permission in PARENTS else (permission,))))


def missing_text(permissions):
    names = [LABELS.get(key) or PARENTS.get(key, (key,))[0] for key in permissions]
    return (f"Dafür fehlt dir das Recht: {names[0]}." if len(names) == 1 else f"Dafür fehlen dir diese Rechte: {', '.join(names)}.") + " Frag die Person, die dir den Zugang gegeben hat."


def require(user, permission):
    """For reading and for showing pages. Changes use allow()."""
    if not has(user, permission):
        raise AuthorizationError(missing_text([permission]))


def allow(user, *permissions):
    """For changes: every one of these exact rights. A broad right is far too much here, so it is refused even for the owner and shows up in every test."""
    if not permissions or not PERMISSIONS.issuperset(permissions):
        raise AuthorizationError("Diese Änderung gehört zu keinem Recht. Bitte sag dem Bescheid, der die Website betreut.")
    missing = [key for key in dict.fromkeys(permissions) if not has(user, key)]
    if missing:
        raise AuthorizationError(missing_text(missing))


def begin(user, *permissions):
    """For changes where the exact right depends on what is inside: without any of these nobody gets as far as that. allow() has to follow."""
    if not any(has(user, key) for key in permissions):
        allow(user, permissions[0])


def is_user_manager(user):
    return bool(user and user.get("enabled") and (user.get("is_owner") or USER_PERMISSIONS.intersection(user.get("permissions", []))))


def manageable_reason(actor, target):
    if not is_user_manager(actor):
        return "Dir wurde keine Webkonto-Verwaltung freigegeben."
    if actor.get("is_owner"):
        return "Bastis Vollzugriff und Anmeldename bleiben unveränderbar." if target.get("is_owner") else None
    if actor["id"] == target["id"]:
        return "Deine eigenen Rechte kannst du nicht über die Benutzerverwaltung ändern."
    if target.get("is_owner"):
        return "Bastis Konto ist dauerhaft geschützt."
    if USER_PERMISSIONS.intersection(target.get("permissions", [])):
        return "Andere Webverwalter kann ausschließlich Basti verwalten."
    if set(target.get("permissions", [])) - set(actor.get("permissions", [])):
        return "Dieses Konto hat Rechte außerhalb deiner Freigaben. Nur Basti kann es verwalten."
    return None


def management_capabilities(actor):
    return {**{"can_" + name: has(actor, "users." + name) for name in ("create", "edit", "password", "permissions", "disable")},
            "grantable_permissions": sorted(PERMISSIONS if actor.get("is_owner") else set(actor.get("permissions", [])) - USER_PERMISSIONS),
            "rules": ("Nur Basti vergibt Rechte zur Webkonto-Verwaltung. Delegierte Verwalter bearbeiten nur fremde normale Konten, "
                      "deren Rechte innerhalb ihrer eigenen Freigaben liegen. Sie dürfen nur eigene Funktionsrechte weitergeben; "
                      "Basti, das eigene Konto und andere Verwalter sind geschützt. Discord-Verwaltungs- und Schutzrollen bleiben Basti vorbehalten.")}


def validate_grant(actor, permissions):
    perms = validate_permissions(permissions)
    own = PERMISSIONS if actor.get("is_owner") else set(actor.get("permissions", [])) - USER_PERMISSIONS
    if not actor.get("is_owner"):
        if USER_PERMISSIONS.intersection(perms):
            raise AuthorizationError("Rechte zur Webkonto-Verwaltung darf ausschließlich Basti vergeben.")
        if set(perms) - own:
            raise AuthorizationError("Du kannst nur Funktionsrechte weitergeben, die du selbst besitzt.")
    return sorted(set(perms) | needed(perms) & own)


def duration_seconds(value):
    """One reading of "10m" for the check of the right and for the pause itself."""
    parts = re.findall(r"(\d+)([smhd])", value.casefold()) if len(value) <= 60 else []
    if not parts or "".join(n + unit for n, unit in parts) != value.casefold():
        raise ValueError("Dauer mit s, m, h oder d angeben, zum Beispiel 10m, 2h oder 1h30m.")
    seconds = sum(int(n) * {"s": 1, "m": 60, "h": 3600, "d": 86400}[unit] for n, unit in parts)
    if not 1 <= seconds <= 28 * 86400:
        raise ValueError("Ein Timeout muss zwischen einer Sekunde und 28 Tagen liegen.")
    return seconds


def setting_rights(key, bot=None):
    """Every right that belongs to this setting. Without a bot both sides are needed."""
    if key == "channels":
        return ("edit.channels." + bot,) if bot in {"jarvis", "ultron"} else PARENTS["edit.channels"][1]
    return tuple(sorted(set(PART_RIGHTS[key].values()))) if key in PART_RIGHTS else (SETTING_RIGHTS[key],)


def setting_parts(patch, bot=None):
    """[(path, value, rights)] for every single value of a change. An unusual shape would replace everything below it, so it needs all rights for that."""
    if not isinstance(patch, dict) or not patch:
        raise ValueError("Einstellungen fehlen.")
    unknown, parts = ValueError("Diese Einstellung kann hier nicht geändert werden."), []
    for key, value in patch.items():
        if key in OWNER_SETTINGS:
            parts.append(((key,), value, ()))
        elif key not in SETTING_KEYS:
            raise unknown
        elif key not in PART_RIGHTS or not isinstance(value, dict) or not value:
            parts.append(((key,), value, setting_rights(key, bot)))
        else:
            for name, entry in value.items():
                if not isinstance(entry, dict) or not entry:
                    parts.append(((key, name), entry, setting_rights(key)))
                    continue
                for field, item in entry.items():
                    if field not in PART_RIGHTS[key]:
                        raise unknown
                    parts.append(((key, name, field), item, (PART_RIGHTS[key][field],)))
    return parts


def _refused(user, rights):
    """Rights this person lacks for one value; None stands for a value that belongs to the owner."""
    if user.get("is_owner"):
        return []
    return [key for key in rights if not has(user, key)] if rights else [None]


def _refuse(missing):
    if None in missing:
        raise AuthorizationError("Verwaltungs- und Schutzrollen darf nur Basti ändern.")
    raise AuthorizationError(missing_text(list(dict.fromkeys(missing))))


def _plain(value):
    """Discord numbers arrive as a number or as text."""
    if isinstance(value, dict):
        return {str(key): _plain(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(item) for item in value]
    return str(value) if type(value) is int else value


def _same(current, value, path):
    """Would saving this change anything? Named entries are merged, except for the reward roles."""
    if isinstance(current, dict) and isinstance(value, dict) and path[0] != "level_roles":
        return all(key in current and _same(current[key], item, (*path, key)) for key, item in value.items())
    return type(current) is type(value) and current == value


def own_part(user, patch, current, bot=None):
    """The part of a settings change this person may save.

    Forms send a whole card although only one field was changed. A value the person may see but not change is left out while it is
    the same as now, so it can never turn back what somebody else saves in the meantime. A real change without its right is refused,
    and so is a value the person cannot see: otherwise the answer would tell whether a guess was right."""
    if user.get("is_owner"):
        return patch
    result, refused, left_out, visible = {}, [], [], readable_settings(user, bot)
    for path, value, rights in setting_parts(patch, bot):
        missing = _refused(user, rights)
        if not missing:
            place = result
            for key in path[:-1]:
                place = place.setdefault(key, {})
            place[path[-1]] = value
            continue
        now = current
        for key in path:
            now = now.get(key) if isinstance(now, dict) else None
        if path[0] in visible and now is not None and _same(_plain(now), _plain(value), path):
            left_out += missing
        else:
            refused += missing
    if refused or not result:
        _refuse(refused or left_out)
    return result


def readable_settings(user, bot=None):
    """Whoever may change a part of a setting also sees that setting."""
    if has(user, "view.settings"):
        return SETTING_KEYS | OWNER_SETTINGS
    return {key for key in SETTING_KEYS if any(has(user, right) for right in setting_rights(key, bot))}


def authorize_action(user, kind, payload, bot=None):
    """The exact rights for an order. The website asks before storing it, the bot asks again before doing it."""
    if not user or not user.get("enabled"):
        raise AuthorizationError("Dieses Webkonto ist nicht aktiv.")
    if kind == "settings":
        missing = [key for _, _, rights in setting_parts(payload.get("patch"), bot) for key in _refused(user, rights)]
        if missing:
            _refuse(missing)
    elif kind == "xp":
        operation = payload.get("operation")
        if not isinstance(operation, str) or operation not in XP_RIGHTS:
            raise ValueError("Bitte wähle aus, was mit den Punkten passieren soll.")
        allow(user, *XP_RIGHTS[operation])
    elif kind == "moderation":
        command = payload.get("command", payload.get("action"))
        if not isinstance(command, str) or command not in {"ban", "unban", "timeout", "kick", "untimeout", "reinvite"}:
            raise ValueError("Unbekannte Moderationsaktion.")
        if command == "timeout":
            begin(user, *PARENTS["moderate.timeout"][1])
            long = duration_seconds(str(payload.get("duration", "10m"))) > SHORT_TIMEOUT
            allow(user, "moderate.timeout.lang" if long else "moderate.timeout.kurz")
        else:
            allow(user, "moderate." + command)
        if command == "unban" and payload.get("notify") is True:
            allow(user, "moderate.reinvite")
    elif kind in {"scan", "sync", "send_embed"}:
        allow(user, {"scan": "run.scan.starten", "sync": "run.sync", "send_embed": "send.messages"}[kind])
    else:
        raise ValueError("Unbekannte Funktion.")


def public_user(user):
    if not user:
        return None
    return {key: user[key] for key in ("id", "username", "display_name", "is_owner", "enabled", "permissions", "preferences")}


def _stored(text):
    try:
        value = json.loads(text)
    except (TypeError, ValueError):
        return []
    return value if isinstance(value, list) else []


def _changed(old, new):
    old, new = {str(key) for key in old}, set(new)
    return {"added": sorted(new - old), "removed": sorted(old - new)}


class DashboardAuth:
    def __init__(self, db):
        self.db = db
        # The bot and web process may start at the same time; schema changes are serialized.
        with db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("""CREATE TABLE IF NOT EXISTS dashboard_users (
                id TEXT PRIMARY KEY, username TEXT NOT NULL COLLATE NOCASE UNIQUE, display_name TEXT NOT NULL,
                password TEXT NOT NULL, is_owner INTEGER NOT NULL DEFAULT 0, enabled INTEGER NOT NULL DEFAULT 1,
                permissions TEXT NOT NULL DEFAULT '[]', preferences TEXT NOT NULL DEFAULT '{}',
                auth_version INTEGER NOT NULL DEFAULT 1, created REAL NOT NULL, updated REAL NOT NULL)""")
            db.execute("""CREATE TABLE IF NOT EXISTS dashboard_audit (
                id INTEGER PRIMARY KEY AUTOINCREMENT, created REAL NOT NULL, actor_id TEXT,
                actor_username TEXT, operation TEXT NOT NULL, target TEXT, details TEXT NOT NULL DEFAULT '{}')""")
            for table, column, sql in (
                ("dashboard_sessions", "user_id", "TEXT"), ("dashboard_sessions", "user_version", "INTEGER NOT NULL DEFAULT 0"),
                ("dashboard_actions", "actor_id", "TEXT"), ("dashboard_actions", "actor_version", "INTEGER NOT NULL DEFAULT 0"),
                ("dashboard_actions", "actor_username", "TEXT")):
                columns = {row[1] for row in db.execute(f"PRAGMA table_info({table})")}
                if column not in columns:
                    db.execute(f"ALTER TABLE {table} ADD COLUMN {column} {sql}")
            version = db.execute("SELECT value FROM dashboard_meta WHERE key='auth_schema'").fetchone()
            if not version or version[0] != "2":
                legacy = db.execute("SELECT value FROM dashboard_meta WHERE key='password'").fetchone()
                if legacy:
                    now = time.time()
                    db.execute("INSERT OR IGNORE INTO dashboard_users VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                               (OWNER_ACCOUNT_ID, "basti", "Basti", legacy[0], 1, 1, "[]", json.dumps(DEFAULT_PREFERENCES), 1, now, now))
                db.execute("DELETE FROM dashboard_sessions")
                db.execute("UPDATE dashboard_actions SET status='cancelled',result=?,updated=? WHERE actor_id IS NULL AND status IN ('pending','running')",
                           (json.dumps({"text": "Alter Auftrag ohne Webkonto wurde bei der Benutzerumstellung verworfen."}), time.time()))
                db.execute("INSERT OR REPLACE INTO dashboard_meta VALUES ('auth_schema','2')")
            self._split_permissions()
            db.execute("CREATE UNIQUE INDEX IF NOT EXISTS dashboard_one_owner ON dashboard_users(is_owner) WHERE is_owner=1")
            db.execute("""CREATE TRIGGER IF NOT EXISTS dashboard_owner_identity_insert BEFORE INSERT ON dashboard_users
                WHEN NEW.is_owner=1 AND (NEW.id!='owner' OR NEW.username!='basti')
                BEGIN SELECT RAISE(ABORT,'Nur Basti kann Owner sein'); END""")
            db.execute("""CREATE TRIGGER IF NOT EXISTS dashboard_owner_identity_update BEFORE UPDATE ON dashboard_users
                WHEN NEW.is_owner=1 AND (NEW.id!='owner' OR NEW.username!='basti')
                BEGIN SELECT RAISE(ABORT,'Nur Basti kann Owner sein'); END""")
            db.execute("""CREATE TRIGGER IF NOT EXISTS dashboard_protect_owner_update BEFORE UPDATE ON dashboard_users
                WHEN OLD.id='owner' AND (NEW.id!='owner' OR NEW.username!='basti' OR NEW.is_owner!=1 OR NEW.enabled!=1)
                BEGIN SELECT RAISE(ABORT,'Owner-Konto ist unveraenderbar'); END""")
            db.execute("""CREATE TRIGGER IF NOT EXISTS dashboard_protect_owner_delete BEFORE DELETE ON dashboard_users
                WHEN OLD.id='owner' BEGIN SELECT RAISE(ABORT,'Owner-Konto kann nicht geloescht werden'); END""")

    def _split_permissions(self):
        """Broad rights become all of their parts, so nobody loses anything. Runs inside the transaction of every start: a second process
        finds nothing left to do, and what an older website saved in between is put right as well. Sign-ins and waiting orders stay valid."""
        for row in self.db.execute("SELECT id,permissions FROM dashboard_users WHERE is_owner=0").fetchall():
            old = _stored(row[1])
            new, unknown = small_permissions(old)
            if new == old:
                continue
            self.db.execute("UPDATE dashboard_users SET permissions=? WHERE id=?", (json.dumps(new), row[0]))
            self.db.execute("INSERT INTO dashboard_audit(created,operation,target,details) VALUES (?,'permissions_split',?,?)",
                            (time.time(), row[0], json.dumps({"before": old, **_changed(old, new), "unknown": unknown}, ensure_ascii=False)))

    def get(self, identity):
        row = self.db.execute("SELECT * FROM dashboard_users WHERE id=?", (identity,)).fetchone()
        if not row:
            return None
        value = dict(row)
        value["is_owner"], value["enabled"] = bool(value["is_owner"]), bool(value["enabled"])
        value["permissions"] = sorted(PERMISSIONS) if value["is_owner"] else small_permissions(_stored(value["permissions"]))[0]
        value["preferences"] = {**DEFAULT_PREFERENCES, **json.loads(value["preferences"])}
        return value

    def by_username(self, username):
        if not isinstance(username, str):
            return None
        row = self.db.execute("SELECT id FROM dashboard_users WHERE username=? COLLATE NOCASE", (username.strip(),)).fetchone()
        return self.get(row[0]) if row else None

    def users(self, actor=None):
        if actor is not None:
            actor = self.get(actor.get("id")) or {}
            if not is_user_manager(actor):
                raise AuthorizationError("Dir wurde keine Webkonto-Verwaltung freigegeben.")
        result = [public_user(self.get(row[0])) for row in self.db.execute("SELECT id FROM dashboard_users ORDER BY is_owner DESC,username")]
        if actor is not None:
            for user in result:
                reason = manageable_reason(actor, user)
                user.update(manageable=reason is None, management_reason=reason)
        return result

    def audit(self, actor, operation, target=None, details=None):
        with self.db:
            self.db.execute("INSERT INTO dashboard_audit(created,actor_id,actor_username,operation,target,details) VALUES (?,?,?,?,?,?)",
                (time.time(), actor.get("id") if actor else None, actor.get("username") if actor else None, operation, target, json.dumps(details or {}, ensure_ascii=False)))

    def setup_owner(self, record):
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            if self.db.execute("SELECT 1 FROM dashboard_users WHERE id=?", (OWNER_ACCOUNT_ID,)).fetchone():
                return False
            now = time.time()
            self.db.execute("INSERT INTO dashboard_users VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (OWNER_ACCOUNT_ID, "basti", "Basti", record, 1, 1, "[]", json.dumps(DEFAULT_PREFERENCES), 1, now, now))
            self.db.execute("INSERT OR REPLACE INTO dashboard_meta VALUES ('password',?)", (record,))
        self.audit(self.get(OWNER_ACCOUNT_ID), "owner_setup", OWNER_ACCOUNT_ID)
        return True

    def create_user(self, actor, *, username, display_name, record, permissions, enabled=True):
        with self.db:  # Checked and saved in one step: a right taken away at the same moment counts already.
            self.db.execute("BEGIN IMMEDIATE")
            actor, identity, perms = self._create(actor, username, display_name, record, permissions, enabled)
        self.audit(actor, "user_create", identity, {"username": username, "permissions": perms, "enabled": enabled, "added": perms, "removed": []})
        return self.get(identity)

    def _create(self, actor, username, display_name, record, permissions, enabled):
        actor = self.get(actor.get("id")) or {}
        allow(actor, "users.create")
        if not isinstance(username, str) or not re.fullmatch(r"[a-z0-9][a-z0-9._-]{2,31}", username):
            raise ValueError("Benutzername: 3–32 Kleinbuchstaben, Ziffern, Punkt, _ oder -.")
        if username in {"basti", "owner"} or self.by_username(username):
            raise ValueError("Dieser Benutzername ist bereits vergeben oder reserviert.")
        if type(enabled) is not bool:
            raise ValueError("Aktiviert muss wahr oder falsch sein.")
        if not enabled:
            allow(actor, "users.disable")
        perms, name = validate_grant(actor, permissions), _display(display_name)
        if perms:
            allow(actor, "users.permissions")
        identity, now = uuid.uuid4().hex, time.time()
        self.db.execute("INSERT INTO dashboard_users VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (identity, username, name, record, 0, int(enabled), json.dumps(perms), json.dumps(DEFAULT_PREFERENCES), 1, now, now))
        return actor, identity, perms

    def update_user(self, actor, identity, patch, record=None):
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            actor, details = self._update(actor, identity, patch, record)
        self.audit(actor, "user_update", identity, details)
        return self.get(identity)

    def _update(self, actor, identity, patch, record):
        actor = self.get(actor.get("id")) or {}
        if not is_user_manager(actor):
            raise AuthorizationError("Dir wurde keine Webkonto-Verwaltung freigegeben.")
        if not isinstance(patch, dict) or set(patch) - {"display_name", "password", "permissions", "enabled"}:
            raise ValueError("Unbekannte Kontoeinstellung. Benutzername und Owner-Status bleiben unverändert.")
        user = self.get(identity)
        if not user:
            raise ValueError("Webkonto wurde nicht gefunden.")
        reason = manageable_reason(actor, user)
        if not actor.get("is_owner") and reason:
            raise AuthorizationError(reason)
        if user["is_owner"] and ({"permissions", "enabled", "password"} & set(patch)):
            raise ValueError("Bastis Rechte bleiben vollständig aktiv. Das eigene Passwort wird mit dem aktuellen Passwort geändert.")
        for key in patch:
            allow(actor, {"display_name": "users.edit", "password": "users.password", "permissions": "users.permissions", "enabled": "users.disable"}[key])
        name = _display(patch.get("display_name", user["display_name"]))
        perms = validate_grant(actor, patch["permissions"]) if "permissions" in patch else user["permissions"]
        enabled = patch.get("enabled", user["enabled"])
        if type(enabled) is not bool:
            raise ValueError("Aktiviert muss wahr oder falsch sein.")
        revoke = bool({"password", "permissions", "enabled"} & set(patch))
        if "password" in patch and not record:
            raise ValueError("Neues Passwort fehlt.")
        self.db.execute("UPDATE dashboard_users SET display_name=?,password=?,permissions=?,enabled=?,auth_version=?,updated=? WHERE id=?",
            (name, record or user["password"], json.dumps(perms), int(enabled), user["auth_version"] + int(revoke), time.time(), identity))
        if revoke:
            self.db.execute("DELETE FROM dashboard_sessions WHERE user_id=?", (identity,))
        return actor, {"fields": sorted(patch), "sessions_revoked": revoke, **(_changed(user["permissions"], perms) if "permissions" in patch else {})}

    def change_password(self, identity, record):
        user = self.get(identity)
        with self.db:
            self.db.execute("UPDATE dashboard_users SET password=?,auth_version=auth_version+1,updated=? WHERE id=?", (record, time.time(), identity))
            self.db.execute("DELETE FROM dashboard_sessions WHERE user_id=?", (identity,))
            if identity == OWNER_ACCOUNT_ID:
                self.db.execute("INSERT OR REPLACE INTO dashboard_meta VALUES ('password',?)", (record,))
        self.audit(user, "password_change", identity)
        return self.get(identity)

    def preferences(self, identity, patch):
        user = self.get(identity)
        preferences = validate_preferences(patch, user["preferences"])
        with self.db:
            self.db.execute("UPDATE dashboard_users SET preferences=?,updated=? WHERE id=?", (json.dumps(preferences), time.time(), identity))
        return self.get(identity)


def may_see_event(user, event):
    right = EVENT_RIGHTS.get(str(event.get("title") or "")) if isinstance(event, dict) else None
    return has(user, right) if right else all(has(user, key) for key in PARENTS["view.logs"][1])


def filter_snapshots(snapshots, user):
    if user.get("is_owner"):
        return copy.deepcopy(snapshots)
    if not user.get("permissions"):
        return []
    output = []
    moderates = any(has(user, permission) for permission in MODERATION_PERMISSIONS)
    for raw in snapshots:
        readable = readable_settings(user, raw.get("bot"))
        bot = {key: raw[key] for key in ("bot", "updated", "online", "name", "owner_id", "waiting") if key in raw}
        bot["guilds"] = []
        if "feeds" in raw and {"sources", "channels"} & set(readable):
            bot["feeds"] = {key: value for key, value in raw["feeds"].items() if key != "youtube_andere" or "sources" in readable}
        if readable:
            bot["schema"] = {key: value for key, value in raw.get("schema", {}).items() if key in readable}
        for key, setting, permission in (("command_defaults", "command_settings", "run.sync"), ("channel_labels", "channels", None), ("template_labels", "embed_templates", "send.messages")):
            if setting in readable or permission and has(user, permission):
                bot[key] = copy.deepcopy(raw.get(key, {}))
        for source in raw.get("guilds", []):
            guild = {key: source[key] for key in ("id", "name", "icon", "owner_present", "example") if key in source}
            if readable:
                guild["settings"] = {key: copy.deepcopy(value) for key, value in source.get("settings", {}).items() if key in readable}
            if has(user, "view.analytics.zahlen"):
                guild["stats"] = copy.deepcopy(source.get("stats", {}))
            elif has(user, "view.overview"):
                guild["stats"] = {key: value for key, value in source.get("stats", {}).items() if key in {"members", "active_members"}}
            if has(user, "view.analytics.rangliste"):
                guild["leaders"] = copy.deepcopy(source.get("leaders", []))
            if has(user, "view.logs") and "events" in source:
                guild["events"] = [copy.deepcopy(event) for event in source["events"] if may_see_event(user, event)]
            if has(user, "view.logs.moderation") and "moderation" in source:
                guild["moderation"] = copy.deepcopy(source["moderation"])
            if has(user, "view.logs") or has(user, "run.scan"):
                for key in ("index_count", "scans"):
                    if key in source:
                        guild[key] = copy.deepcopy(source[key])
            if has(user, "manage.xp"):
                guild["xp_admin"] = copy.deepcopy(source.get("xp_admin", {}))
            if has(user, "view.logs.moderation") or moderates:
                guild["moderation_history"] = copy.deepcopy(source.get("moderation_history", []))
            if has(user, "view.members") or has(user, "manage.xp") or moderates:
                member_fields = {"id", "name", "username", "display_name", "role_ids", "admin", "bot", "protected", "owner", "timed_out_until"}
                guild["members"] = [{key: copy.deepcopy(value) for key, value in member.items() if key in member_fields}
                                    for member in source.get("members", [])]
                if "member_sync" in source:
                    guild["member_sync"] = copy.deepcopy(source["member_sync"])
            if has(user, "manage.xp") or has(user, "view.members") or has(user, "edit.roles") or has(user, "view.settings") or moderates:
                guild["roles"] = copy.deepcopy(source.get("roles", []))
            if readable or has(user, "send.messages") or has(user, "moderate.reinvite"):
                guild["channels"] = copy.deepcopy(source.get("channels", []))
            bot["guilds"].append(guild)
        output.append(bot)
    return output
