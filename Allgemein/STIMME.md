# Die Stimme von Jarvis und Ultron

Die Website liest Texte mit einer eigenen Stimme vor. Sie klingt auf jedem Gerät gleich, und kein Text verlässt dafür den Server.

| Teil | Aufgabe |
| --- | --- |
| `Webseite/public/static/stimme.js` | Teilt Texte in Sätze und spielt sie ab. Alle Vorlesen-Knöpfe benutzen `Stimme.lies` |
| `Webseite/stimme_api.py` | Nimmt einen Satz an und gibt eine Tondatei zurück. Hier stehen Tonhöhe, Tempo und die Aussprache-Liste `SAID` |
| `Webseite/stimme_arbeiter.py` | Eigener Prozess mit dem Sprachprogramm. Er startet erst, wenn jemand zuhört, und endet nach 15 Minuten Ruhe |
| `Allgemein/stimme_vorsprechen.py` | Spricht feste Sätze im Voraus |

## Einrichten

1. Im Profil **Zentrale** die Pakete aus `requirements.txt` installieren. Jarvis und Ultron brauchen sie nicht.
2. Die Stimme `de_DE-thorsten-high.onnx` und die gleichnamige `.onnx.json` von <https://huggingface.co/Thorsten-Voice/Piper> in den privaten Ordner legen: `DCBOTS_DASHBOARD_DIR/stimme/modell/`.
3. Vorgesprochene Sätze gehören nach `stimme/fest/`. Sie sind freiwillig und starten sofort.

Fehlt etwas davon oder ist der Server zu langsam, liest das Gerät mit seiner besten deutschen Stimme vor.

Was nur auf Wunsch gesprochen wurde, liegt in `stimme/frei/` und verschwindet nach sieben Tagen. Höchstens 200 MB werden behalten.

**Ein Wort klingt falsch?** In `SAID` eintragen, wie es auf Deutsch geschrieben klingen würde, zum Beispiel `"Stream": "Striem"`. Danach bekommen alle Sätze neue Dateinamen, und die festen Sätze müssen neu gesprochen werden.

**Lizenzen:** Piper (`piper-tts`) steht unter der GPL 3 oder neuer und läuft hier als eigenes Programm. Die Stimme „Thorsten“ stammt von Thorsten Müller, die Aufnahmen sind gemeinfrei (CC0), das Modell steht unter der MIT-Lizenz.
