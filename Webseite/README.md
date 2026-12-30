# Webseite

`server.py` stellt das private API-Backend und die Oberfläche unter `static/` bereit. Der reguläre Start erfolgt über `python start.py --services zentrale` im Repository-Stamm, zusammen mit dem Chat-Bot und ohne die Discord-Bots. Alle Profile teilen das private Control-Verzeichnis.

| Datei | Aufgabe |
| --- | --- |
| `offline_state.py` | Letzter bekannter Stand oder Beispiel-Server, wenn ein Bot aus ist |
| `social_api.py` | Schnittstelle für den Bereich Social Media |
| `operator_api.py` | Operator-Bereich nur für den Besitzer: live zusehen, Timeout, Schlösser, Verlauf mit Rückgängig, Not-Aus |
| `helper_api.py` | Optionale KI-Antworten für den Helfer über ein eigenes Ollama |
| `public/` | Quelle der Oberfläche und Website-Ordner für WebHafen |
| `static/` | Automatische Kopie für das Backend, nicht von Hand ändern |

Die Oberfläche kann statisch gehostet werden, wenn derselbe Ursprung `/api/` an dieses Backend weiterleitet. `DASHBOARD_PUBLIC_URL`, Host/Origin und HTTPS entsprechend der [Repository-Anleitung](../README.md) konfigurieren. Spracheingabe funktioniert im Browser nur über HTTPS. API-Schlüssel oder Bot-Tokens gehören niemals in JavaScript oder statische Dateien.
