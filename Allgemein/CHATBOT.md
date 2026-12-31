# Chat-Bot für Twitch und YouTube

Jarvis und Ultron moderieren hier den Live-Chat eines Streams. Jarvis hilft: Links, Antworten, Gewinnspiele, Ende einer Pause. Ultron setzt Grenzen: Pausen (Timeout), Löschen, Sperren.

Der Chat-Bot ist ein eigener Prozess und **braucht keinen der beiden Discord-Bots**. Er teilt sich mit der Website nur einen privaten Ordner. Die Anleitung für den Streamer steht in [FREIGABEN.md](FREIGABEN.md) und in der Bot-Zentrale auf der Seite „Freigaben“.

## Starten

```text
python start.py --services zentrale
```

Das startet die Website mit Anmeldung und den Chat-Bot, sonst nichts. Fällt einer der beiden Teile aus, startet ihn die Startsteuerung neu; der andere läuft weiter.

| Variable | Wofür |
| --- | --- |
| `DASHBOARD_PUBLIC_URL` | Pflicht. Genaue Adresse der Website im Browser |
| `DCBOTS_DASHBOARD_DIR` | Pflicht. Absoluter privater Ordner, in allen Profilen derselbe |

Alle Variablen mit Beispielwerten: [Manager.env.example](Manager.env.example). Zugänge zu Twitch und YouTube gehören **nicht** ins Environment. Man trägt sie auf der Seite „Verbinden“ ein.

Weitere Startarten:

- `python start.py --services zentrale --check` prüft Dateien, Variablen und Bibliotheken, ohne etwas zu starten.
- `python start.py --services chatbot` startet nur den Chat-Bot.
- `python Chatbot/bot.py` prüft nur, ob alle Teile da sind. Erst `--run` verbindet sich.

Pro privatem Ordner darf nur **ein** Chat-Bot laufen. Das sichert die Sperrdatei `social.lock`. Ein zweiter würde doppelt antworten und die Anmeldungen zerstören.

## So liest und schreibt er

Es gibt nur ausgehende Verbindungen. Öffentliche Adresse, Portfreigabe und Webhook sind nicht nötig. Angemeldet wird mit einem Code, den der Streamer bei Twitch oder Google bestätigt (Device Code Flow).

| | Twitch | YouTube |
| --- | --- | --- |
| Lesen | EventSub über WebSocket, `channel.chat.message` | `liveChat/messages/stream`, ersatzweise `liveChat/messages` |
| Schreiben, löschen, pausieren | Helix-API | YouTube Data API v3 |
| Stream finden | EventSub und Helix | `liveBroadcasts` des verbundenen Kanals |
| App-Typ | Public, ohne Secret | „TVs and Limited Input devices“, mit Secret |
| Nachricht höchstens | 500 Zeichen | 200 Zeichen |
| Pause höchstens | 14 Tage | 24 Stunden, nicht vorzeitig aufhebbar |

**Wer schreibt?** Das eigene Konto der Figur, sonst das des anderen Bots, sonst der Kanal selbst. Schreibt nicht das eigene Konto, steht „Jarvis:“ oder „Ultron:“ davor. Das eigene Konto des Streamers genügt also.

**Jarvis und Ultron einzeln:** Auf den Seiten „Freigaben“ und „Verbinden“ lässt sich jeder Bot pro Plattform ausschalten, zum Beispiel nur Jarvis auf YouTube. Ein ausgeschalteter Bot schreibt dort nichts, macht keine seiner Aufgaben und leiht sein Konto nicht her. Dann schreibt der Kanal selbst.

| Jarvis | Ultron |
| --- | --- |
| Befehle, Links, Gewinnspiele, automatische Nachrichten, Plaudern, Ende einer Pause ansagen | Schutz, Pausen, Sperren, Nachrichten entfernen |

Eigene Befehle gehen dabei nicht verloren: Ist der eingetragene Bot aus, antwortet der andere. Pausen gibt nur Ultron. Laufende Pausen enden immer. Einzelne Aufgaben lassen sich auf der Seite „Verbinden“ überall ausschalten.

**Grenzen vom Besitzer:** Schlösser, Einfrieren, Timeout und „Erst fragen“ aus dem Operator-Bereich gelten auch für Änderungen, die jemand im Chat bestellt. Sie stehen in `control.sqlite` neben `social.sqlite`. Solange ein Webkonto gebremst ist, ändert im Chat niemand Befehle. Pausen und Sperren gehen weiter.

**Ende einer Pause:** Läuft eine Pause von selbst ab, melden das weder Twitch noch YouTube. Der Bot merkt sich das Ende in der Datenbank und Jarvis sagt es genau einmal an, auch nach einem Neustart. Nur bei einer Flut automatischer Pausen lässt er die meisten Ansagen weg.

**Tageslimit bei YouTube:** 10.000 Einheiten pro Tag und Google-Projekt. Der Bot zählt mit und liest bei Bedarf seltener, damit sechs Stunden Stream in einen Tag passen. Neu gezählt wird ab Mitternacht pazifischer Zeit, bei uns meistens 9 Uhr.

**Stream-Meldungen im Discord:** Die schickt der Discord-Bot Jarvis, nicht der Chat-Bot. Er fragt Twitch mit der Anmeldung des Kanals (`twitch:kanal`) aus `social-zugang.json`, ob der eingetragene Kanal live ist. Jarvis liest diese Datei nur. Erneuern darf die Anmeldung allein der Chat-Bot, denn ein Schlüssel zum Erneuern gilt nur einmal. Darum muss das Profil Zentrale laufen. Die Schalter für den Live-Chat ändern an den Meldungen nichts. Wer den Chat-Bot nicht benutzt, kann stattdessen `JARVIS_TWITCH_CLIENT_ID` und `JARVIS_TWITCH_CLIENT_SECRET` eintragen.

Bei YouTube fragt Jarvis gar nicht selbst. Der Chat-Bot sucht ohnehin alle 90 Sekunden nach dem laufenden Stream und schreibt das Ergebnis unter `youtube_live` in `social.sqlite`. Während eines Streams sieht er dafür alle zwei Minuten noch einmal nach, und alle zehn Minuten nach geplanten Streams, damit sie nicht als neues Video gemeldet werden. Das kostet zusammen etwa 150 der 10.000 Einheiten am Tag und 30 je Streamstunde. Der Tagesplan rechnet das mit. Eingetragen werden nur öffentliche Streams, nicht gelistete und private nie. Ist die letzte Antwort von YouTube älter als zehn Minuten, gilt der Stand als unbekannt und nicht als „nicht live“. Mit `JARVIS_YOUTUBE_API_KEY` kann Jarvis zusätzlich Livestreams von Kanälen melden, die nicht verbunden sind. TikTok braucht einen eigenen freigegebenen Zugang.

**TikTok:** Für den LIVE-Chat gibt es keine offizielle Schnittstelle zum Lesen, Schreiben oder Stummschalten. Deshalb ist TikTok bewusst nicht eingebaut. Inoffizielle Wege verstoßen gegen die Nutzungsbedingungen, und manche verlangen das Anmelde-Cookie des Kontos.

## Dateien

| Datei | Aufgabe |
| --- | --- |
| `Chatbot/bot.py` | Start, Sperre, sauberes Beenden |
| `Chatbot/social/worker.py` | Verbindet Plattformen, Regeln und Website; Lebenszeichen und Aufträge |
| `Chatbot/social/twitch.py`, `youtube.py` | Anmelden, lesen, schreiben, moderieren |
| `Chatbot/social/engine.py` | Regeln: macht aus einer Nachricht eine Liste von Aktionen, ohne Netzwerk |
| `Chatbot/social/language.py` | Versteht Zurufe wie „Jarvis, schick mal meinen Link“, auch mit Tippfehlern und im Dialekt, ohne KI |
| `Chatbot/social/oversight.py` | Schlösser und Grenzen des Besitzers im Chat, Änderungen aus dem Chat im Verlauf |
| `Chatbot/social/filters.py` | Schutz vor Links, Spam und verbotenen Wörtern |
| `Chatbot/social/simulator.py` | Testchat der Website mit einer Kopie der Einstellungen |
| `Chatbot/social/schema.py`, `store.py`, `vault.py` | Vorgaben und Prüfung, Datenbank, Zugänge |
| `Webseite/social_api.py` | Schnittstelle der Website zum Chat-Bot |

Im privaten Ordner liegen `social.sqlite` (Einstellungen, Befehle, Verlauf) und `social-zugang.json` (App-Schlüssel und Anmeldungen, unter Linux nur für den eigenen Benutzer lesbar). Beide gehören nicht in Git. Geheime Werte gibt die Website nie wieder aus.

## Tests

```text
python -m unittest discover -s Chatbot/tests
```

Die Tests sprechen nur mit nachgebauten Gegenstellen auf demselben Rechner, nie mit Twitch oder YouTube.
