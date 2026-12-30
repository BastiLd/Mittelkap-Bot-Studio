# Mittelkap · Jarvis, Ultron und Bot-Studio

Zwei Discord-Bots mit deutscher Bedienung und einer selbst gehosteten Verwaltungswebsite. Dieses öffentliche Repository enthält **Quellcode und bereinigte Beispiele**. Tokens, Webkonten, Passwörter, Serverdaten, Protokolle und persönliche Konfigurationen sind nicht enthalten.

## Fünf Bereiche

| Ordner | Aufgabe |
| --- | --- |
| [Jarvis](Jarvis) | Begrüßung, Profillinks, Geburtstage, Aktivität/Rangkarte, Inhaltsmeldungen und positive Moderationsaktionen |
| [Ultron](Ultron) | Abschiede, Banns, Kicks und zeitweises Stummschalten |
| [Webseite](Webseite) | Python-Backend und Oberfläche mit den Bereichen Allgemein, Discord und Social Media, Hilfe und Sprach-Helfer |
| [Chatbot](Chatbot) | Jarvis und Ultron im Live-Chat von Twitch und YouTube: Befehle, Links auf Zuruf, Gewinnspiele, Schutz und Pausen |
| [Allgemein](Allgemein) | Gemeinsame Anleitung, Environment-Beispiel, Paket-/Exportwerkzeuge und Font-/Prüfhinweise |

## Installation und Start

Python **3.12 oder 3.13** verwenden und `python -m pip install -r requirements.txt` ausführen. Die privaten Environment-Werte stehen beschrieben in [Allgemein/Manager.env.example](Allgemein/Manager.env.example); echte Werte im Prozessmanager oder einer privaten Umgebung hinterlegen. Die Beispieldatei wird nicht automatisch geladen.

Jeder Teil läuft für sich. Am besten bekommt jeder ein eigenes Profil im Prozessmanager, jeweils mit einem vollständigen Checkout dieses Repositorys:

| Profil | Startbefehl | Startet |
| --- | --- | --- |
| Zentrale | `python start.py --services zentrale` | Website mit Anmeldung und den Chat-Bot für Twitch und YouTube |
| Jarvis | `python start.py --services jarvis-bot` | nur den Discord-Bot Jarvis |
| Ultron | `python start.py --services ultron` | nur den Discord-Bot Ultron |

**Die Website braucht keinen laufenden Discord-Bot.** Man kann sich immer anmelden und alles ansehen. Ist ein Bot aus, zeigt die Website seinen letzten Stand; geänderte Einstellungen warten bis zu sieben Tage auf ihn. Moderation, Nachrichten und XP werden dagegen nie nachträglich ausgeführt. War noch nie ein Bot verbunden, erscheint ein deutlich markierter Beispiel-Server.

Alle Profile müssen denselben **absoluten** Pfad `DCBOTS_DASHBOARD_DIR` verwenden. Dort liegen Konten, Aufträge und die Daten des Chat-Bots. `--check` prüft Dateien, Variablen und Bibliotheken, ohne etwas zu starten. Weitere Betriebsarten: `jarvis` (Jarvis und Website zusammen), `chatbot` (nur Chat-Bot), `all` (alles in einem Profil). Dieselben Tokens nie in zwei Profilen gleichzeitig verwenden. Stürzt in einem Profil mit mehreren Teilen einer ab, startet nur dieser neu.

## Einrichtung

Die mitgelieferten Bot-Konfigurationen haben leere Links, Quellen, Rollen und Kanalziele. Diese nach dem Start über `/einstellungen` beziehungsweise die Website einrichten. Discord benötigt die Intents **Server Members** und **Message Content** sowie die jeweils erforderlichen Kanal-/Moderationsrechte.

`DASHBOARD_PUBLIC_URL` muss exakt zur Browseradresse passen. Weitere gezielt erlaubte Basisadressen können durch Komma getrennt in `DASHBOARD_ADDITIONAL_URLS` stehen; Host und Origin werden daraus freigegeben. HTTPS-Anmeldungen erhalten Secure-Cookies, vorhandene LAN-Adressen bleiben nutzbar. Das Backend hört standardmäßig auf Port 8765; ein Reverse-Proxy erhält Host/Origin und leitet `/api/` unverändert weiter. Für öffentlichen Zugriff HTTPS verwenden. Beim ersten Einrichten wird ein eigener zufälliger `DASHBOARD_SETUP_KEY` benötigt; anschließend im Browser das Passwort für das Inhaberkonto **basti** festlegen. Teammitglieder bekommen getrennte Konten und Rechte.

**Projektbindung:** Die bestehende Schutzregel für Bastis Discord-ID `965593518745731152` ist bewusst erhalten. Die ID ist kein Token. Dieses Projekt ist auf diesen Inhaber zugeschnitten; für einen unabhängigen Fork müssen Identitäts-/Schutzregeln bewusst geprüft werden. Der Bot kann Discords Rollenreihenfolge nicht umgehen.

## Social Media

Wie Twitch und YouTube freigegeben werden, steht Schritt für Schritt auf der Website unter „Freigaben“ und in [Allgemein/FREIGABEN.md](Allgemein/FREIGABEN.md). Wie der Chat-Bot arbeitet, beschreibt [Allgemein/CHATBOT.md](Allgemein/CHATBOT.md). TikTok bietet keinen offiziellen Zugang für Chat-Bots.

Der Helfer „Frag Jarvis“ beantwortet Fragen ohne fremde Dienste. Ein eigenes Ollama im Heimnetz (`HELPER_OLLAMA_URL`, `HELPER_OLLAMA_MODEL`) kann zusätzlich Schreibfehler in Chat-Texten ausbessern. Freie KI-Antworten sind aus und lassen sich mit `HELPER_KI_ANTWORTEN=1` einschalten; kleine Modelle erfinden dabei leicht etwas.

## Änderungen veröffentlichen

Bearbeitet wird nur `Webseite/public`. Vor jedem Commit `python Allgemein/abgleichen.py` ausführen: Das gleicht die Kopie des Backends ab, setzt die Versionsnummer der Oberfläche, prüft auf Zugangsdaten und schreibt die Prüfsummen. Tests: `python -m unittest discover -s tests` in `Webseite` und in `Chatbot`, außerdem `node --test tests/` in `Webseite`.

## Gestaltung und Daten

38 Kategorien mit Beispielen, 24 lokale Designs in sieben Layouts und ein PNG-Renderer für echte Schriften, Farben und Schatten. Auswahl und Vorschau speichern oder senden nichts automatisch. Funktionen und Grenzen beschreibt [Allgemein/STUDIO_V4.md](Allgemein/STUDIO_V4.md).

Laufzeitdaten liegen in den jeweiligen Bot-Datenordnern und dem privaten gemeinsamen Control-Verzeichnis. Sie gehören nicht in Git. Bestehende Datenbanken vor einem Umzug konsistent sichern und getrennt übertragen; nie mit diesem bereinigten Quellcode-Export überschreiben.

Die enthaltenen freien Schriften Archivo, Roboto und Roboto Mono enthalten ihre Original-OFL-Lizenzen und Herkunftsnachweise unter `Jarvis/assets/fonts` und `Ultron/assets/fonts`. Es werden keine Microsoft-Schriften oder Filmreferenzbilder verteilt. Die früheren Figuren-GIFs sind nicht Bestandteil dieses Exports.

Die öffentliche Exportprüfung steht in [Allgemein/export-scan.json](Allgemein/export-scan.json). Sie dokumentiert die ausgeführten statischen Prüfungen und ist keine Zusicherung, dass beliebige spätere Dateien geheimnisfrei sind. Änderungen erneut prüfen, bevor sie veröffentlicht werden. Eine laufende Bereitstellung wird durch dieses Repository nicht behauptet.
