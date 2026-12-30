# Logos der Plattformen

Stand: 30.12.2026. Die Logos stehen in `Webseite/public/static/logos.js` (für die Seiten) und einzeln in `Webseite/public/static/logos/` (zum Beispiel für `<img>`).
Beide zeigen dasselbe Bild. Das prüft `node --test Webseite/tests/test_logos.mjs`.

**Die Marken gehören ihren Inhabern.** Wir zeigen sie nur, um auf einen Kanal, einen Link oder eine Verbindung bei dieser Plattform hinzuweisen.
Es gibt keine Partnerschaft und keine Freigabe durch die Firmen. Die freie Lizenz dieses Projekts gilt nicht für die Logos.

## Woher sie sind

Übernommen wurden nur Pfade und Farben, umgerechnet auf ein Feld von 48 × 48. Skripte, fremde Adressen und unnötige Angaben wurden entfernt.

| Logo | Quelle | Farbe |
| --- | --- | --- |
| YouTube | brand.youtube, Paket „YouTube Icon“, Datei `yt_icon_red_digital` | #FF0033 (das heutige YouTube-Rot; früher war es #FF0000), Dreieck immer weiß |
| Twitch | brand.twitch.com, Paket „Twitch Brand“, `glitch_flat_purple.svg` | #9146FF, innen weiß |
| TikTok | developers.tiktok.com, „Dev Portal Logo Pack“, `TikTok_Icon_Black.ai` | #25F4EE und #FE2C55, Note schwarz oder weiß |
| Discord | discord.com/branding, `Discord-Symbol-Blurple.svg` | #5865F2 |
| Instagram | about.meta.com/brand, „IG brand asset pack 2023“, Form aus `Instagram_Glyph_Black.svg` | Verlauf nach dem offiziellen Bild `Instagram_Glyph_Gradient.png` nachgebaut (das Original ist ein 10 MB großes Foto-Bild) |
| X | Zeichen von x.com | schwarz oder weiß |
| Facebook | about.meta.com/brand, „Facebook Brand Asset Pack“, `Facebook_Logo_Primary.ai` | #0866FF |
| PlayStation | Zeichen von playstation.com | #0070D1 |
| Xbox | Form aus simple-icons 9.21.0 (CC0), verglichen mit dem Zeichen von xbox.com | Grün nach dem heutigen Zeichen von xbox.com (seit April 2026 hellgrün); der Glas-Rand fehlt, weil man ihn klein nicht sieht |
| Nintendo | Schriftzug von nintendo.com, in Weiß auf rotem Feld wie dort | #E60012 |
| Linktree | Zeichen von linktr.ee | #45E55F, schwarz |
| GitHub | brand.github.com, `GitHub_Invertocat_Black.svg` | schwarz oder weiß |
| Google | developers.google.com, „Sign in with Google“, Muster-Knopf | #4285F4, #34A853, #FBBC04, #E94235. Google benutzt daneben auch eine Fassung mit weichen Übergängen. |
| Steam | Form von store.steampowered.com, Verlauf nach dem Zeichen im Browser-Tab dort | Dunkelblau bis Blau, innen weiß |
| Kick | static.kick.com, `kick-logo-k.svg`, auf dunklem Feld wie das App-Zeichen | #53FC18 auf #141414 |
| PayPal | paypalobjects.com, `paypal-mark-color.svg` | #002991, #60CDFF, #008CFF |
| Spotify | developer.spotify.com/documentation/design, `Primary_Logo_Green_RGB.svg` | #1ED760 |
| Threads | about.meta.com/brand, „Threads Brand Resource Center“ | schwarz oder weiß |
| Bluesky | Zeichen von bsky.app | #006AFF |

## Regeln beim Benutzen

- Form und Farbe nicht ändern, nicht drehen, nicht verzerren. Ein Logo je Zeile, mit etwas Platz drum herum.
- Neben dem Logo steht der Name. Steht es allein, dann `plattformLogo('twitch',{titel:true})`, damit es vorgelesen wird.
- Farbige Logos nicht auf kräftige Farben setzen. Auf einem grünen Knopf bekommt das Logo ein kleines weißes Feld und die Klasse `auf-hell`.
- TikTok, X, GitHub und Threads sind schwarz und werden in den dunklen Designs von selbst weiß. Für `<img>` gibt es dafür die Dateien mit `-hell`.
- Instagram, Steam und Xbox haben einen Verlauf mit eigener Kennung. Ihr Text ist deshalb bei jedem Aufruf ein bisschen anders. Wer Texte vergleicht, um nur bei Änderungen neu zu zeichnen, vergleicht besser den Namen der Plattform.
- YouTube wünscht sich für eigene Werbung mindestens 100 Pixel Höhe. Als kleiner Hinweis neben dem Namen ist es hier kleiner, so wie auf den meisten Webseiten.

## Ein Logo dazunehmen oder austauschen

1. Das Zeichen von der Marken-Seite der Firma holen und mit dem Original vergleichen.
2. In `logos.js` bei `MARKEN` eintragen (Name in richtiger Schreibweise und der Inhalt des SVG) und die Adressen bei `ADRESSEN`.
3. Dieselbe Zeichnung als `logos/<name>.svg` ablegen, bei schwarzen Logos auch als `<name>-hell.svg`.
4. Den Test laufen lassen und die Tabelle oben ergänzen.
