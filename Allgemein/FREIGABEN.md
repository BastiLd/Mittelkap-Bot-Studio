# Freigaben: So dürfen Jarvis und Ultron in deinen Chat

Diese Anleitung ist für dich als Streamer. Sie zeigt dir jeden Klick.
Dieselben Schritte gibt es auch in der Bot-Zentrale auf der Seite **Freigaben**. Dort kannst du sie abhaken, vorlesen lassen und Texte mit einem Klick kopieren.

**Das brauchst du:**

- einen PC und dein Handy
- deine Anmeldung bei Twitch und bei Google
- die Bot-Zentrale, offen in einem eigenen Fenster

> **Achtung:** Mach das nicht, während du live bist. Sonst sieht man deine Handynummer oder geheime Codes im Stream.

**Gut zu wissen:**

- Alles hier kostet nichts.
- Was **fett** gedruckt ist, steht so auf der anderen Seite.
- Twitch und Google ändern ihre Seiten manchmal. Heißt ein Knopf bei dir etwas anders, nimm den, der am ähnlichsten klingt.
- Stand: 30. Dezember 2026.

**Inhalt:**

1. [Twitch](#twitch)
2. [Eigene Namen für Jarvis und Ultron](#eigene-namen-für-jarvis-und-ultron) (freiwillig)
3. [YouTube](#youtube)
4. [TikTok](#tiktok)

---

## Twitch

### Schritt 1: Bei Twitch anmelden

Nimm das Konto, mit dem du streamst.

**Hier öffnen:** <https://www.twitch.tv>

1. Klick oben rechts auf **Anmelden**.
2. Melde dich mit deinem Streamer-Konto an.

**Danach:** Oben rechts siehst du dein Profilbild.

**Ich komme nicht weiter:**

- *Ich bin schon angemeldet.* Gut. Klick oben rechts auf dein Bild und schau nach, ob es wirklich dein Streamer-Konto ist.
- *Da ist ein anderes Konto drin.* Klick oben rechts auf das Bild und dann auf **Abmelden**. Melde dich danach mit dem richtigen Konto an.
- *Ich weiß mein Passwort nicht mehr.* Klick beim Anmelden auf den Link unter dem Passwort-Feld. Twitch hilft dir dann mit einer E-Mail oder SMS.

### Schritt 2: Den Handy-Code einschalten

Twitch verlangt das. Ohne den Handy-Code geht es später nicht weiter. Bei Twitch heißt das **Zwei-Faktor-Authentifizierung** oder **2FA**.

Ist das bei dir schon an? Dann mach mit dem nächsten Schritt weiter.

> **Achtung:** Mach das nicht während eines Streams. Twitch meldet dich dabei auf allen anderen Geräten ab.

**Hier öffnen:** <https://www.twitch.tv/settings/security>

1. Klick auf **Zwei-Faktor-Authentifizierung einrichten**.
2. Klick auf **2FA aktivieren**.
3. Tipp deine Handynummer ein und klick auf **Weiter**.
4. Du bekommst eine SMS mit 7 Zahlen. Tipp sie ein und klick auf **Weiter**.
5. Jetzt siehst du ein Bild mit schwarzen Kästchen. Das ist für eine Code-App. Hast du keine, dann überspring das und nimm SMS.
6. Fragt Twitch noch nach 6 Zahlen, tipp sie ein und klick auf **Senden**.

**Danach:** Auf der Seite steht, dass die Zwei-Faktor-Authentifizierung an ist.

**Ich komme nicht weiter:**

- *Es kommt keine SMS.* Schau, ob die Nummer stimmt. Warte 5 Minuten. Es muss eine echte Handynummer sein. Eine Internet-Nummer geht nicht.
- *Twitch will zuerst meine E-Mail-Adresse bestätigen.* Schau in dein E-Mail-Postfach, auch in den Spam-Ordner. Dort ist eine Mail von Twitch. Mach, was darin steht. Danach geht es hier weiter.
- *Am Handy oder an der Konsole bin ich jetzt abgemeldet.* Das ist normal. Melde dich dort einmal neu an.

### Schritt 3: Die Entwickler-Seite von Twitch öffnen

Dort meldest du den Bot an. Das kostet nichts. Die Seite ist meistens auf Englisch. Du brauchst nur ein paar Knöpfe.

**Hier öffnen:** <https://dev.twitch.tv/console/apps>

1. Fragt die Seite nach einer Anmeldung, nimm wieder dein Streamer-Konto.
2. Klick auf **Applications**.
3. Klick auf **Register Your Application**.

**Danach:** Ein leeres Formular geht auf. Ganz oben steht **Name**.

**Ich komme nicht weiter:**

- *Die Seite sagt, ich brauche zuerst 2FA.* Mach Schritt 2 fertig. Lade die Entwickler-Seite danach neu. Am PC geht das mit der Taste **F5**.
- *Ich finde den Knopf nicht.* Klick zuerst auf **Applications**. Ist die Seite bei dir auf Deutsch, kann der Knopf etwas anders heißen. Such dann nach „Anwendung registrieren“.
- *Da steht schon eine App in der Liste.* Das macht nichts. Lass die alte so, wie sie ist. Leg trotzdem eine neue an.

### Schritt 4: Einen Namen eintragen

Jeden Namen gibt es auf ganz Twitch nur einmal. Nimm darum hinten vier eigene Zahlen. Die 4821 ist nur ein Beispiel.

Name für die App zum Kopieren:

```text
Jarvis Ultron Chat 4821
```

1. Kopier den Text aus dem Kasten.
2. Klick bei Twitch in das Feld **Name**.
3. Drück am PC **Strg** und **V** zusammen. Am Handy: Halt den Finger auf das Feld und tipp auf **Einfügen**.

**Danach:** Im Feld **Name** steht dein kopierter Name.

**Ich komme nicht weiter:**

- *Twitch nimmt den Namen nicht.* Dann hat ihn schon jemand. Nimm hinten andere Zahlen.
- *Ich möchte einen eigenen Namen.* Das geht. Das Wort „Twitch“ darf nicht darin vorkommen. Und niemand sonst darf den Namen schon haben.
- *Das Einfügen klappt nicht.* Klick zuerst in das leere Feld. Drück dann die rechte Maustaste und wähl **Einfügen**.

### Schritt 5: Die Adresse eintragen

Unser Bot benutzt diese Adresse nie. Twitch will nur, dass dort etwas steht.

Adresse zum Kopieren:

```text
http://localhost:3000
```

1. Kopier den Text aus dem Kasten.
2. Füg die Adresse bei Twitch in das Feld **OAuth Redirect URLs** ein.
3. Klick daneben auf **Add**.

**Danach:** Die Adresse steht jetzt fest im Formular.

**Ich komme nicht weiter:**

- *Ich sehe kein „Add“.* Dann lass die Adresse im Feld stehen und mach weiter.
- *Jetzt ist da noch ein leeres Adress-Feld.* Lösch das leere Feld wieder weg. Sonst speichert Twitch am Ende vielleicht nicht.
- *Twitch sagt, die Adresse stimmt nicht.* Kopier sie noch einmal von hier. Vorne steht **http** ohne s. Hinter der letzten 0 darf nichts mehr kommen.

### Schritt 6: Eine Kategorie wählen

1. Klick auf das Feld **Category**.
2. Wähl **Chat Bot**.

**Danach:** Im Feld steht **Chat Bot**.

**Ich komme nicht weiter:**

- *„Chat Bot“ steht nicht in der Liste.* Nimm irgendeine andere Kategorie. Für den Bot ist das egal.
- *Die Liste geht nicht auf.* Klick genau auf den kleinen Pfeil rechts im Feld.
- *Ich habe mich verklickt.* Klick noch einmal auf das Feld und wähl neu.

### Schritt 7: „Public“ anklicken

Twitch fragt bei **Client Type**, welche Art von App das ist.

> **Achtung:** Das kannst du später nicht mehr ändern. Schau lieber zweimal hin.

1. Klick auf **Public**.

**Danach:** Der Punkt ist bei **Public** und nicht bei **Confidential**.

**Ich komme nicht weiter:**

- *Ich habe „Confidential“ genommen und schon gespeichert.* Dann leg eine neue App an. Fang dafür noch einmal bei Schritt 3 an und nimm einen anderen Namen.
- *Bei mir steht das auf Deutsch.* Nimm das Wort „Öffentlich“. Nimm nicht „Vertraulich“.
- *Ich sehe die Auswahl nicht.* Scroll im Formular nach unten. Sie steht über dem Knopf **Create**.

### Schritt 8: Die App erstellen

1. Setz den Haken bei **I'm not a robot**. Das heißt: Ich bin kein Roboter.
2. Klick auf **Create**.

**Danach:** Du siehst wieder eine Liste. Dein neuer Name steht darin.

**Ich komme nicht weiter:**

- *Ich klicke auf „Create“ und nichts passiert.* Meistens ist der Name schon vergeben. Geh zurück zu Schritt 4 und hol dir einen anderen Namen. Schau auch, ob noch ein leeres Adress-Feld da ist.
- *Es kommt ein Rätsel mit Bildern.* Das ist normal. Klick die passenden Bilder an und bestätige.
- *Ein Feld ist rot.* Dort fehlt etwas. Geh die Schritte 4 bis 7 noch einmal durch.

### Schritt 9: Die Client ID kopieren

Die Client ID ist die Nummer von deinem Bot. Sie ist nicht geheim.

1. Such in der Liste deinen neuen Namen.
2. Klick daneben auf **Manage**.
3. Scroll nach unten zu **Client ID**.
4. Kopier die lange Reihe aus Buchstaben und Zahlen.

**Danach:** Du hast die Client ID kopiert. Mach gleich mit dem nächsten Schritt weiter.

**Ich komme nicht weiter:**

- *Ich finde „Manage“ nicht.* Klick oben auf **Applications**. Der Knopf steht in der Zeile mit deinem Namen. Er kann auch „Verwalten“ heißen.
- *Ich soll irgendwo ein „Secret“ eintragen.* Das brauchst du bei Twitch nicht. Lass das Feld leer.
- *Ich sehe einen Knopf „New Secret“.* Dann ist deine App nicht **Public**. Leg eine neue an. Fang dafür noch einmal bei Schritt 3 an.

### Schritt 10: Deinen Kanal verbinden

Jetzt geht es auf unserer eigenen Seite weiter.

Öffne in der Bot-Zentrale die Seite **Verbinden**. Du findest sie links bei **Social Media**.

1. Auf unserer Seite gibt es einen Kasten „Twitch“. Füg dort die Client ID in das Feld „Client-ID“ ein. Klick auf **Eintragen**.
2. Klick auf **Mit Twitch verbinden**.
3. Du bekommst einen Code. Klick auf **Twitch öffnen**.
4. Schau, ob bei Twitch derselbe Code steht. Bestätige ihn.
5. Twitch zeigt dir, was der Bot darf. Klick auf **Autorisieren**. Der Knopf kann auch etwas anders heißen.

**Danach:** Twitch zeigt dir nur eine Seite mit Verbindungen und kein „Geschafft“. Das ist richtig so. Auf unserer Seite steht dann „Verbunden als“ und dein Name.

**Ich komme nicht weiter:**

- *Der Code ist abgelaufen.* Das macht nichts. Klick auf unserer Seite auf **Neuen Code holen**.
- *Es ist das falsche Konto verbunden.* Klick auf unserer Seite auf **Trennen**. Melde dich bei Twitch mit deinem Streamer-Konto an. Verbinde dann neu.
- *Der Knopf zum Verbinden ist grau.* Dann fehlt darüber noch ein Wert, oder der Chat-Bot ist gerade aus. Das steht auf der Seite dabei. Ist er aus, dann sag der Person Bescheid, die sich um die Bot-Zentrale kümmert.

### Was der Bot auf Twitch danach darf

- Den Chat lesen und in den Chat schreiben.
- Leute pausieren oder sperren und das wieder aufheben.
- Einzelne Nachrichten löschen.
- Andere Kanäle empfehlen.
- Sehen, ob du live bist, dazu Titel, Spiel und Zuschauerzahl.

Dein Passwort sieht er nie. An dein Geld kommt er nicht. Und er kann deinen Stream nicht starten oder beenden.

### Worauf du bei Twitch achten musst

- Der Bot muss mindestens einmal im Monat laufen. Sonst musst du neu verbinden.
- Wenn du dein Twitch-Passwort änderst, musst du auch neu verbinden.

### So nimmst du die Erlaubnis bei Twitch zurück

1. Klick auf unserer Seite „Verbinden“ auf **Trennen**.
2. Öffne die Verbindungen bei Twitch.
3. Such den Namen von deiner App, zum Beispiel „Jarvis Ultron Chat“ mit Zahlen.
4. Klick daneben auf **Trennen**. Der Knopf kann auch etwas anders heißen.
5. Hatten Jarvis und Ultron eigene Konten? Schreib **/unmod** und den Namen in deinen Chat.

Hier öffnen: <https://www.twitch.tv/settings/connections>

---

## Eigene Namen für Jarvis und Ultron

Das ist freiwillig. Du kannst es auch später machen.

- **Ohne** eigene Konten schreibt der Bot mit deinem Konto. Im Chat steht: DeinKanal: „Jarvis: Hallo Max!“
- **Mit** eigenen Konten steht im Chat: jarvis_deinkanal: „Hallo Max!“

### Schritt 1: Zwei E-Mail-Adressen bereitlegen

Du brauchst eine für Jarvis und eine für Ultron. Nimm nicht deine eigene.

Der Grund: Sperrt Twitch einmal ein Konto, sperrt es auch alle anderen Konten mit derselben E-Mail-Adresse oder Handynummer. So bleibt dein Kanal sicher.

**Hier öffnen:** <https://accounts.google.com/signup>

**Danach:** Du hast zwei Adressen und kannst dort Mails lesen.

**Ich komme nicht weiter:**

- *Ich habe schon freie Adressen.* Gut. Dann nimm die. Es darf nur kein anderes Twitch-Konto daran hängen.
- *Kann ich eine Adresse für beide nehmen?* Twitch erlaubt das. Wird aber ein Bot gesperrt, ist der andere dann auch gesperrt.
- *Google will eine Handynummer.* Die ist nur für Google. Bei den Twitch-Konten der Bots trägst du deine Nummer besser nicht ein.

### Schritt 2: Das Konto für Jarvis anlegen

Das machst du in einem privaten Fenster. So bleibst du im normalen Fenster mit deinem eigenen Konto angemeldet.

Adresse von Twitch zum Kopieren:

```text
https://www.twitch.tv
```

1. Öffne ein privates Fenster. In Chrome und Edge: **Strg** + **Umschalt** + **N**. In Firefox: **Strg** + **Umschalt** + **P**.
2. Füg dort oben die Adresse von Twitch ein und drück die **Eingabetaste**.
3. Klick auf **Registrieren**.
4. Denk dir einen Namen aus, zum Beispiel „jarvis_“ und dann deinen Kanalnamen. Er darf 4 bis 25 Zeichen haben.
5. Nimm die E-Mail-Adresse für Jarvis.
6. Twitch schickt 6 Zahlen per Mail. Tipp sie in den nächsten 5 Minuten ein.

**Danach:** Im privaten Fenster bist du jetzt als Jarvis angemeldet. Lass es offen.

**Ich komme nicht weiter:**

- *Der Name ist schon weg.* Häng noch etwas an, zum Beispiel „bot“ oder eine Zahl.
- *Es kommt keine Mail.* Schau im Spam-Ordner nach. Warte 5 Minuten. Prüf, ob du die Adresse richtig geschrieben hast.
- *Twitch zeigt mein eigenes Konto.* Dann ist es kein privates Fenster. Private Fenster sind meistens dunkel und haben oben ein eigenes Zeichen.

### Schritt 3: Jarvis verbinden

Öffne in der Bot-Zentrale die Seite **Verbinden**. Du findest sie links bei **Social Media**.

1. Klick im Kasten „Twitch“ auf **Eigene Namen für Jarvis und Ultron im Chat**.
2. Klick auf **Konto für Jarvis verbinden**.
3. Du bekommst einen Code. Klick mit der **rechten** Maustaste auf **Twitch öffnen** und kopier den Link.
4. Füg den Link im privaten Fenster oben ein und drück die **Eingabetaste**.
5. Prüf den Code und klick auf **Autorisieren**.

**Danach:** Auf unserer Seite steht „Verbunden als“ und der Name von deinem Jarvis-Konto.

**Ich komme nicht weiter:**

- *Da steht jetzt mein eigener Name.* Dann war der Link im normalen Fenster offen. Klick auf **Trennen** und mach es noch einmal im privaten Fenster.
- *Das private Fenster ist schon zu.* Mach ein neues auf und melde dich dort bei Twitch als Jarvis an.
- *Der Knopf zum Verbinden ist grau.* Dann fehlt darüber noch ein Wert, oder der Chat-Bot ist gerade aus. Das steht auf der Seite dabei. Ist er aus, dann sag der Person Bescheid, die sich um die Bot-Zentrale kümmert.

### Schritt 4: Das Gleiche für Ultron machen

Mach die zwei Schritte davor noch einmal, nur jetzt für Ultron.

1. Schließ alle privaten Fenster.
2. Öffne ein neues privates Fenster.
3. Leg das Konto für Ultron an. Nimm die zweite E-Mail-Adresse.
4. Klick auf der Seite „Verbinden“ auf **Konto für Ultron verbinden**. Mach dann weiter wie bei Jarvis.

**Danach:** Bei Jarvis und bei Ultron steht „Verbunden als“ und der richtige Name.

**Ich komme nicht weiter:**

- *Im neuen Fenster bin ich noch als Jarvis angemeldet.* Dann war noch ein privates Fenster offen. Schließ wirklich alle und öffne ein neues.
- *Brauche ich Ultron unbedingt?* Nein. Ohne eigenes Konto schreibt Ultron mit dem Konto von Jarvis oder mit deinem.
- *Ich habe die Namen vertauscht.* Klick bei beiden auf **Trennen** und verbinde sie neu.

### Schritt 5: Beide zu Moderatoren machen

Als Moderatoren dürfen Jarvis und Ultron selbst Leute pausieren. Und Twitch hält ihre Links nicht auf.

**Hier öffnen:** <https://dashboard.twitch.tv/stream-manager>

Die zwei Befehle:

```text
/mod jarvis_deinkanal
/mod ultron_deinkanal
```

1. Nimm die zwei Befehle aus dem Kasten. Ersetz die Namen durch die Namen von deinen zwei Konten.
2. Schreib den ersten Befehl in deinen eigenen Twitch-Chat und drück die **Eingabetaste**.
3. Mach das Gleiche mit dem zweiten.

**Danach:** Schreib **/mods** in deinen Chat. Dann zeigt Twitch dir alle Moderatoren. Beide Namen sind dabei.

**Ich komme nicht weiter:**

- *Twitch sagt, das geht nicht.* Vielleicht ist das Konto schon VIP. Schreib zuerst **/unvip** und den Namen. Danach geht **/mod**.
- *Ich finde meinen Chat nicht.* Es geht auch so: Öffne dein Creator-Dashboard. Klick auf **Community**, dann auf **Rollenverwaltung** und auf **Hinzufügen**.
- *Twitch kennt den Namen nicht.* Schreib den Namen genau so wie beim Anlegen. Leerzeichen gibt es in Twitch-Namen nicht.

---

## YouTube

Die Schritte 1 bis 4 macht jeder. Danach gibt es zwei Wege. Schritt 2 zeigt dir, welcher deiner ist.

### Schritt 1: Bei YouTube anmelden

Nimm das Google-Konto, dem dein Kanal gehört.

> **Achtung:** Bleib bei allen Schritten in diesem Google-Konto. Mit einem anderen klappt es am Ende nicht.

**Hier öffnen:** <https://www.youtube.com>

1. Klick oben rechts auf **Anmelden**.
2. Wähl das Google-Konto mit deinem Kanal.

**Danach:** Oben rechts siehst du das Bild von deinem Kanal.

**Ich komme nicht weiter:**

- *Ich habe mehrere Google-Konten.* Klick oben rechts auf dein Bild und dann auf **Konto wechseln**. Nimm das Konto, mit dem du auf YouTube streamst.
- *Ich sehe einen anderen Kanal.* Klick oben rechts auf das Bild und wechsle zu dem Kanal, auf dem du streamst.
- *Der Kanal gehört jemand anderem.* Dann muss diese Person die Schritte machen. Nur ihr Konto darf den Kanal freigeben.

### Schritt 2: Nachsehen, was für ein Kanal es ist

Bei YouTube gibt es normale Kanäle und Kanäle mit einem **Brand-Konto**. Davon hängt ab, wie es weitergeht.

**Hier öffnen:** <https://myaccount.google.com/brandaccounts>

1. Such auf der Seite nach **Meine Brand-Konten**.
2. Steht dort der Name von deinem Kanal? Merk dir die Antwort.

**Danach:** Steht dein Kanal **nicht** in der Liste, nimmst du nach Schritt 4 den kurzen Weg. Steht er in der Liste, nimmst du den längeren Weg.

**Ich komme nicht weiter:**

- *Die Seite ist leer oder ich sehe keine Liste.* Dann hast du kein Brand-Konto. Nimm den kurzen Weg.
- *Da steht ein Name, aber nicht mein Kanal.* Dann nimm den kurzen Weg. Es zählt nur der Kanal, auf dem du streamst.
- *Ich bin im falschen Google-Konto.* Klick oben rechts auf das Bild und wechsle das Konto. Öffne die Liste danach noch einmal.

### Schritt 3: Livestreams bei YouTube einschalten

Hast du schon einmal auf YouTube gestreamt? Dann mach mit dem nächsten Schritt weiter.

**Hier öffnen:** <https://www.youtube.com>

1. Klick oben rechts auf **Erstellen** und dann auf **Livestream starten**.
2. Fragt YouTube nach deiner Handynummer, tipp sie ein. Du bekommst einen Code. Tipp ihn auch ein.

**Danach:** YouTube schaltet Livestreams frei. Beim ersten Mal dauert das bis zu 24 Stunden. Du musst nicht warten. Mach die nächsten Schritte schon jetzt.

**Ich komme nicht weiter:**

- *Es kommt kein Code.* Warte ein paar Minuten. Nimm sonst den Anruf statt der SMS.
- *YouTube sagt, die Nummer ist schon zu oft benutzt.* Eine Nummer geht im Jahr nur für zwei Kanäle. Nimm eine andere Nummer.
- *YouTube lässt mich nicht streamen.* Du musst mindestens 16 Jahre alt sein. Und dein Kanal darf in den letzten 90 Tagen keine Sperre für Livestreams gehabt haben.

### Schritt 4: Den Handy-Code bei Google einschalten

Google lässt dich sonst nicht auf die nächste Seite. Bei Google heißt das **2‑Faktor-Authentifizierung**.

Ist das bei dir schon an? Dann mach mit dem nächsten Schritt weiter.

**Hier öffnen:** <https://myaccount.google.com/signinoptions/two-step-verification>

1. Melde dich an, wenn Google danach fragt.
2. Klick auf **2‑Faktor-Authentifizierung aktivieren**.
3. Mach, was auf dem Bildschirm steht.

**Danach:** Google zeigt an, dass die 2‑Faktor-Authentifizierung aktiviert ist.

**Ich komme nicht weiter:**

- *Ich kann das nicht einschalten.* Ist es ein Konto von der Schule oder der Arbeit? Dann geht es oft nicht. Der Kanal muss zu einem privaten Google-Konto gehören.
- *Es kommt kein Code.* Prüf die Nummer und warte ein paar Minuten. Oft kann Google auch auf deinem Handy nachfragen. Dann tippst du dort auf **Ja**.
- *Google fragt jetzt öfter nach dem Handy.* Das ist richtig so. Es schützt dein Konto und deinen Kanal.

---

## YouTube: der kurze Weg

Für normale Kanäle. Du verbindest einmal und dann läuft es.

### Schritt 5: Ein Google-Projekt anlegen

Das Projekt ist wie ein Ordner für deinen Bot. Es kostet nichts. Du brauchst keine Kreditkarte.

> **Achtung:** Schau zuerst oben rechts: Ist dein Kanal-Konto angemeldet? Nur dieses Konto darf den Bot später verbinden. Das lässt sich nicht mehr ändern.

**Hier öffnen:** <https://console.cloud.google.com/auth/overview/personal>

1. Beim ersten Mal fragt Google nach deinem Land und zeigt dir Regeln. Lies sie und stimm zu, wenn das für dich passt.
2. Bei **Personal mode project** steht schon ein Name. Lass ihn so.
3. Wähl bei **Application type** die **Desktop app**.
4. Setz den Haken bei den **Terms of Service**. Das sind die Nutzungsbedingungen.
5. Klick auf **Continue**. Auf Deutsch: **Weiter**.
6. Ein Fenster zeigt **OAuth client created**. Mach es zu. Diese Daten brauchst du nicht.

**Danach:** Oben auf der Seite steht der Name von deinem Projekt, meistens **personal-mode-app**.

**Ich komme nicht weiter:**

- *Die Seite will zuerst den Handy-Code.* Mach Schritt 4 fertig und lade die Seite danach neu.
- *Google will mir einen kostenlosen Testzeitraum geben.* Den brauchst du nicht. Klick auf **Ablehnen**. Du brauchst auch keine Kreditkarte.
- *Die Seite sieht ganz anders aus oder geht nicht auf.* Dann bietet Google dir den kurzen Weg nicht an. Nimm den längeren Weg. Er steht weiter unten.

### Schritt 6: YouTube für dein Projekt einschalten

Danach darf dein Projekt mit YouTube arbeiten.

**Hier öffnen:** <https://console.cloud.google.com/apis/library/youtube.googleapis.com>

1. Schau ganz oben: Dort muss dein Projekt stehen. Es heißt **personal-mode-app**.
2. Klick auf **Aktivieren**. Auf Englisch heißt der Knopf **Enable**.

**Danach:** Google lädt kurz. Danach steht dort nicht mehr **Aktivieren**.

**Ich komme nicht weiter:**

- *Oben steht ein anderes Projekt.* Klick oben auf den Namen. Wähl in der Liste **personal-mode-app**.
- *Google will mir einen kostenlosen Testzeitraum geben.* Den brauchst du nicht. Klick auf **Ablehnen**. Du brauchst auch keine Kreditkarte.
- *Ich bin auf einer anderen Seite gelandet.* Such oben im Suchfeld nach „YouTube Data API v3“ und klick sie an.

### Schritt 7: Den Zugang für den Bot machen

Google nennt so einen Zugang **Client**.

> **Achtung:** Nimm genau die Auswahl mit den Fernsehgeräten. Das klingt komisch, ist aber richtig. Mit einer anderen klappt es später nicht.

**Hier öffnen:** <https://console.cloud.google.com/auth/clients>

1. Klick auf **Client erstellen**. Auf Englisch: **Create client**.
2. Klick auf das Feld **Anwendungstyp**. Auf Englisch: **Application type**.
3. Wähl **Fernsehgeräte und Geräte mit begrenzter Eingabe**. Auf Englisch: **TVs and Limited Input devices**.
4. Den Namen darunter kannst du so lassen.
5. Klick auf **Erstellen**. Auf Englisch: **Create**.

**Danach:** Ein Fenster zeigt eine **Client-ID** und einen **Clientschlüssel**. **Lass dieses Fenster offen.**

**Ich komme nicht weiter:**

- *Ich habe das Fenster schon zugemacht.* Google zeigt den Clientschlüssel nur einmal. Mach diesen Schritt noch einmal. Dann bekommst du einen neuen.
- *Da ist schon ein Client in der Liste.* Den brauchst du nicht. Mach trotzdem einen neuen mit den Fernsehgeräten.
- *Die Auswahl mit den Fernsehgeräten fehlt.* Scroll in der Liste ganz nach unten. Schau auch, ob ganz oben dein Projekt steht.

### Schritt 8: Die zwei Werte bei uns eintragen

Das Fenster von Google bleibt offen. Du kopierst jetzt beides auf unsere Seite.

> **Achtung:** Der Clientschlüssel ist geheim. Zeig ihn nie im Stream und schick ihn niemandem.

Öffne in der Bot-Zentrale die Seite **Verbinden**. Du findest sie links bei **Social Media**.

1. Kopier bei Google die **Client-ID**. Füg sie auf unserer Seite im Kasten „YouTube“ in das Feld „Client-ID“ ein.
2. Kopier bei Google den **Clientschlüssel**. Auf Englisch: **Client secret**. Füg ihn in das Feld „Clientschlüssel“ ein.
3. Klick auf **Eintragen**.

**Danach:** Unsere Seite sagt „Eingetragen“. Jetzt kannst du das Fenster von Google schließen.

**Ich komme nicht weiter:**

- *Ich weiß nicht, was wohin gehört.* Die Client-ID endet mit „.apps.googleusercontent.com“. Der Clientschlüssel fängt meistens mit „GOCSPX-“ an.
- *Unsere Seite zeigt einen Fehler.* Meistens fehlt ein Zeichen. Klick bei Google auf das kleine Kopier-Zeichen und füg den Wert neu ein.
- *Man hat den Clientschlüssel im Stream gesehen.* Mach bei Google einen neuen Client, so wie im Schritt davor. Lösch dort den alten. Trag dann die neuen Werte ein.

### Schritt 9: Deinen Kanal verbinden

Google fragt gleich, ob der Bot dein YouTube-Konto verwalten darf. Das ist die richtige Frage.

Öffne in der Bot-Zentrale die Seite **Verbinden**. Du findest sie links bei **Social Media**.

1. Klick auf **Mit YouTube verbinden**.
2. Du bekommst einen Code. Klick auf **Code kopieren** und dann auf **YouTube öffnen**.
3. Füg den Code dort ein. Tippst du ihn ab, dann achte auf große und kleine Buchstaben.
4. Wähl das Google-Konto mit deinem Kanal.
5. Klick auf **Zulassen** oder **Weiter**. Der Knopf kann auch etwas anders heißen.

**Danach:** Google sagt, dass es geklappt hat. Auf unserer Seite steht „Verbunden als“ und der Name von deinem Kanal.

**Ich komme nicht weiter:**

- *Google sagt, dass ich nicht darf.* Vielleicht steht da auch „client_user_mismatch“. Dann bist du im falschen Google-Konto. Nimm das Konto, mit dem du das Projekt angelegt hast.
- *Der Code ist falsch oder abgelaufen.* Hol dir auf unserer Seite einen neuen Code. Kopier ihn, statt ihn abzutippen.
- *Der Knopf zum Verbinden ist grau.* Dann fehlt darüber noch ein Wert, oder der Chat-Bot ist gerade aus. Das steht auf der Seite dabei. Ist er aus, dann sag der Person Bescheid, die sich um die Bot-Zentrale kümmert.

---

## YouTube: der längere Weg

Nimm diesen Weg nur, wenn dein Kanal ein Brand-Konto ist oder wenn Google dir die Seite aus dem kurzen Weg nicht zeigt.

> **Achtung:** Auf diesem Weg musst du alle 7 Tage neu verbinden. Google will das so. Du machst dafür nur den letzten Schritt noch einmal.

### Schritt 5: Ein Google-Projekt anlegen

Das Projekt ist wie ein Ordner für deinen Bot. Es kostet nichts. Du brauchst keine Kreditkarte.

**Hier öffnen:** <https://console.cloud.google.com/projectcreate>

Name für das Projekt zum Kopieren:

```text
Jarvis und Ultron
```

1. Beim ersten Mal fragt Google nach deinem Land und zeigt dir Regeln. Lies sie und stimm zu, wenn das für dich passt.
2. Füg bei **Projektname** den Namen von hier ein.
3. Klick auf **Erstellen**.
4. Warte ein paar Sekunden. Wähl dein neues Projekt dann ganz oben aus.

**Danach:** Ganz oben steht **Jarvis und Ultron**.

**Ich komme nicht weiter:**

- *Die Seite will zuerst den Handy-Code.* Mach Schritt 4 fertig und lade die Seite danach neu.
- *Google will mir einen kostenlosen Testzeitraum geben.* Den brauchst du nicht. Klick auf **Ablehnen**. Du brauchst auch keine Kreditkarte.
- *Oben steht ein anderes Projekt.* Klick oben auf den Namen und wähl **Jarvis und Ultron**.

### Schritt 6: YouTube für dein Projekt einschalten

Danach darf dein Projekt mit YouTube arbeiten.

**Hier öffnen:** <https://console.cloud.google.com/apis/library/youtube.googleapis.com>

1. Schau ganz oben: Dort muss dein Projekt stehen. Es heißt **Jarvis und Ultron**.
2. Klick auf **Aktivieren**. Auf Englisch heißt der Knopf **Enable**.

**Danach:** Google lädt kurz. Danach steht dort nicht mehr **Aktivieren**.

**Ich komme nicht weiter:**

- *Oben steht ein anderes Projekt.* Klick oben auf den Namen. Wähl in der Liste **Jarvis und Ultron**.
- *Google will mir einen kostenlosen Testzeitraum geben.* Den brauchst du nicht. Klick auf **Ablehnen**. Du brauchst auch keine Kreditkarte.
- *Ich bin auf einer anderen Seite gelandet.* Such oben im Suchfeld nach „YouTube Data API v3“ und klick sie an.

### Schritt 7: Die App bei Google anmelden

Google fragt dich ein paar Dinge zu deiner App.

**Hier öffnen:** <https://console.cloud.google.com/auth/overview>

Name für die App zum Kopieren:

```text
Jarvis und Ultron
```

1. Klick auf **Get started**. Der Knopf kann auch „Jetzt starten“ heißen.
2. Füg den Namen ein und wähl deine E-Mail-Adresse. Klick auf **Weiter**.
3. Google fragt nach der Zielgruppe, auf Englisch **Audience**. Wähl **External** oder **Extern**.
4. Trag noch einmal deine E-Mail-Adresse ein.
5. Lies die Regeln, setz den Haken und klick auf **Erstellen**.

**Danach:** Du siehst eine Übersicht von deiner App.

**Ich komme nicht weiter:**

- *Google nimmt den Namen nicht.* Das Wort „YouTube“ darf nicht im Namen stehen. Nimm den Namen von hier.
- *Ich kann nur „Internal“ sehen.* Dann ist es ein Konto von einer Firma oder Schule. Du brauchst ein privates Google-Konto.
- *Den Knopf „Get started“ gibt es nicht.* Dann ist die App in diesem Projekt schon angemeldet. Mach mit dem nächsten Schritt weiter.

### Schritt 8: Dich selbst als Testnutzer eintragen

Nur Leute aus dieser Liste dürfen den Bot verbinden.

**Hier öffnen:** <https://console.cloud.google.com/auth/audience>

1. Scroll zu **Test users**. Auf Deutsch: **Testnutzer**.
2. Klick auf **Add users**. Auf Deutsch: **Nutzer hinzufügen**.
3. Schreib die E-Mail-Adresse von deinem Google-Konto hinein.
4. Klick auf **Save** oder **Speichern**.

**Danach:** Deine E-Mail-Adresse steht in der Liste.

**Ich komme nicht weiter:**

- *Welche E-Mail-Adresse soll ich nehmen?* Die von dem Google-Konto, mit dem du dich bei YouTube anmeldest.
- *Ich sehe keine Testnutzer.* Schau, ob ganz oben das richtige Projekt steht. Bei der Zielgruppe muss **External** oder **Extern** stehen.
- *Soll ich auf „Publish app“ klicken?* Nein. Dafür will Google eine eigene öffentliche Internetseite und eine Datenschutzerklärung.

### Schritt 9: Den Zugang für den Bot machen

Google nennt so einen Zugang **Client**.

> **Achtung:** Nimm genau die Auswahl mit den Fernsehgeräten. Das klingt komisch, ist aber richtig. Mit einer anderen klappt es später nicht.

**Hier öffnen:** <https://console.cloud.google.com/auth/clients>

1. Klick auf **Client erstellen**. Auf Englisch: **Create client**.
2. Klick auf das Feld **Anwendungstyp**. Auf Englisch: **Application type**.
3. Wähl **Fernsehgeräte und Geräte mit begrenzter Eingabe**. Auf Englisch: **TVs and Limited Input devices**.
4. Den Namen darunter kannst du so lassen.
5. Klick auf **Erstellen**. Auf Englisch: **Create**.

**Danach:** Ein Fenster zeigt eine **Client-ID** und einen **Clientschlüssel**. **Lass dieses Fenster offen.**

**Ich komme nicht weiter:**

- *Ich habe das Fenster schon zugemacht.* Google zeigt den Clientschlüssel nur einmal. Mach diesen Schritt noch einmal. Dann bekommst du einen neuen.
- *Da ist schon ein Client in der Liste.* Den brauchst du nicht. Mach trotzdem einen neuen mit den Fernsehgeräten.
- *Die Auswahl mit den Fernsehgeräten fehlt.* Scroll in der Liste ganz nach unten. Schau auch, ob ganz oben dein Projekt steht.

### Schritt 10: Die zwei Werte bei uns eintragen

Das Fenster von Google bleibt offen. Du kopierst jetzt beides auf unsere Seite.

> **Achtung:** Der Clientschlüssel ist geheim. Zeig ihn nie im Stream und schick ihn niemandem.

Öffne in der Bot-Zentrale die Seite **Verbinden**. Du findest sie links bei **Social Media**.

1. Kopier bei Google die **Client-ID**. Füg sie auf unserer Seite im Kasten „YouTube“ in das Feld „Client-ID“ ein.
2. Kopier bei Google den **Clientschlüssel**. Auf Englisch: **Client secret**. Füg ihn in das Feld „Clientschlüssel“ ein.
3. Klick auf **Eintragen**.

**Danach:** Unsere Seite sagt „Eingetragen“. Jetzt kannst du das Fenster von Google schließen.

**Ich komme nicht weiter:**

- *Ich weiß nicht, was wohin gehört.* Die Client-ID endet mit „.apps.googleusercontent.com“. Der Clientschlüssel fängt meistens mit „GOCSPX-“ an.
- *Unsere Seite zeigt einen Fehler.* Meistens fehlt ein Zeichen. Klick bei Google auf das kleine Kopier-Zeichen und füg den Wert neu ein.
- *Man hat den Clientschlüssel im Stream gesehen.* Mach bei Google einen neuen Client, so wie im Schritt davor. Lösch dort den alten. Trag dann die neuen Werte ein.

### Schritt 11: Deinen Kanal verbinden

Google fragt gleich, ob der Bot dein YouTube-Konto verwalten darf. Das ist die richtige Frage.

Öffne in der Bot-Zentrale die Seite **Verbinden**. Du findest sie links bei **Social Media**.

1. Klick auf **Mit YouTube verbinden**.
2. Du bekommst einen Code. Klick auf **Code kopieren** und dann auf **YouTube öffnen**.
3. Füg den Code dort ein. Tippst du ihn ab, dann achte auf große und kleine Buchstaben.
4. Wähl dein Google-Konto. Fragt Google nach einem Kanal, nimm den, auf dem du streamst.
5. Google warnt, dass es die App nicht geprüft hat. Das stimmt, denn die App hast du selbst angemeldet. Klick auf **Weiter**.
6. Klick auf **Zulassen** oder **Weiter**. Der Knopf kann auch etwas anders heißen.

**Danach:** Google sagt, dass es geklappt hat. Auf unserer Seite steht „Verbunden als“ und der Name von deinem Kanal.

**Ich komme nicht weiter:**

- *Google sagt, dass ich nicht darf.* Dann fehlt deine E-Mail-Adresse bei den Testnutzern. Mach den Schritt „Dich selbst als Testnutzer eintragen“ noch einmal.
- *Der Code ist falsch oder abgelaufen.* Hol dir auf unserer Seite einen neuen Code. Kopier ihn, statt ihn abzutippen.
- *Der Knopf zum Verbinden ist grau.* Dann fehlt darüber noch ein Wert, oder der Chat-Bot ist gerade aus. Das steht auf der Seite dabei. Ist er aus, dann sag der Person Bescheid, die sich um die Bot-Zentrale kümmert.

### Was der Bot auf YouTube danach darf

- Den Live-Chat lesen und dort schreiben.
- Leute pausieren oder sperren und eine Sperre wieder aufheben.
- Einzelne Nachrichten löschen.
- Sehen, ob du live bist.

Google hat dafür nur eine große Erlaubnis. Damit könnte man auch Videos ändern. Unser Bot macht das nicht. Er benutzt nur den Live-Chat. Dein Passwort sieht er nie.

### Worauf du bei YouTube achten musst

- YouTube gibt dem Bot jeden Tag nur eine bestimmte Menge an Abfragen. Für 6 Stunden Stream am Tag reicht sie. Ist sie weg, macht er Pause bis etwa 9 Uhr morgens.
- Gibt der Bot jemandem auf YouTube eine Pause, kann er sie nicht früher beenden. Sie läuft von allein ab.
- Nur beim längeren Weg: Du musst alle 7 Tage neu verbinden. Google will das so. Du machst dafür nur den letzten Schritt noch einmal.

### So nimmst du die Erlaubnis bei YouTube zurück

1. Klick auf unserer Seite „Verbinden“ auf **Trennen**.
2. Öffne die verknüpften Apps bei Google.
3. Klick auf den Namen von deiner App oder deinem Projekt.
4. Klick auf **Zugriff entfernen** und dann auf **Bestätigen**.

Hier öffnen: <https://myaccount.google.com/linkedapps>

---

## TikTok

Auf TikTok können Jarvis und Ultron nicht mitmachen. TikTok hat keinen offiziellen Weg, mit dem ein Bot im LIVE-Chat lesen, schreiben oder Leute stumm schalten darf.

Im Internet gibt es Programme, die es trotzdem versuchen. Davon raten wir ab:

- TikTok verbietet in seinen Nutzungsbedingungen, Inhalte mit fremden Programmen auszulesen.
- Wer öfter gegen die Regeln verstößt, kann gesperrt werden.
- Macht ein fremdes Programm in deinem LIVE Probleme, bist du dafür verantwortlich. TikTok kann dir LIVE dann einschränken.
- Manche Programme wollen deine TikTok-Anmeldung, zum Beispiel ein „Cookie“ oder eine „Session-ID“. Gib das nie her. Wer das hat, kommt in dein Konto.

TikTok hat aber gute eigene Werkzeuge. Hier stellst du sie ein.

### Schritt 1: Die LIVE-Einstellungen öffnen

Nimm dafür dein Handy. Die meisten Schalter gibt es nur in der TikTok-App. Du musst noch nicht live sein.

**Hier ist es:** + → LIVE → Einstellungen

1. Öffne die TikTok-App.
2. Tipp unten auf das **+**.
3. Tipp unten auf **LIVE**. Vielleicht musst du dafür zur Seite wischen.
4. Tipp auf **Einstellungen**.

**Danach:** Du siehst eine Liste. Darin stehen **Moderator\*innen** und **Kommentareinstellungen**.

**Ich komme nicht weiter:**

- *Ich sehe kein „LIVE“.* TikTok erlaubt LIVE nicht jedem Konto. Schau in der TikTok-Hilfe nach, was dir noch fehlt.
- *Ich bin gerade live.* Tipp unten auf **Mehr...** und dann auf **Einstellungen**.
- *Bei mir heißt etwas anders.* TikTok ändert die App oft. Such nach einem Wort, das so ähnlich ist.

### Schritt 2: Einen Helfer dazuholen

Das ist der beste Schutz. Ein Mensch liest mit, während du streamst.

**Hier ist es:** + → LIVE → Einstellungen → Moderator\*innen

1. Tipp auf **Moderator\*innen**.
2. Füg eine Person hinzu, der du vertraust.
3. Gib ihr die Erlaubnis für die Kommentare.

**Danach:** Die Person steht in deiner Liste.

**Ich komme nicht weiter:**

- *Mein Helfer findet die Einstellungen nicht.* Am Handy: im LIVE unten auf **Teilen** und dann auf **Einstellungen** tippen. Am PC: das LIVE im Browser öffnen, dann auf **Einstellungen** und **Moderationseinstellungen** klicken.
- *Kann mein Helfer noch jemanden dazuholen?* Nein. Das kannst nur du.
- *Ich habe niemanden.* Dann sind die nächsten drei Schritte besonders wichtig.

### Schritt 3: Spam und Gemeines filtern

**Hier ist es:** + → LIVE → Einstellungen → Kommentareinstellungen → Kommentare filtern

1. Tipp auf **Kommentareinstellungen**.
2. Tipp auf **Kommentare filtern**.
3. Schalte alles ein, auch die Kommentare, die von der Community markiert wurden.

**Danach:** Alle Schalter sind an. Zuschauer sehen solche Kommentare dann nicht mehr.

**Ich komme nicht weiter:**

- *Ein netter Kommentar ist verschwunden.* Tipp im LIVE neben dem Kommentar auf **Kommentar überprüfen** und dann auf **Ja**. Dann ist er wieder zu sehen.
- *Mein Helfer sieht diesen Schalter nicht.* Den gibt es nur bei dir und nur in der App.
- *Manches war schon an.* Das ist richtig. TikTok schaltet Spam und Unfreundliches von allein ein.

### Schritt 4: Schimpfwörter sperren

**Hier ist es:** + → LIVE → Einstellungen → Kommentareinstellungen → Stichwörter sperren

1. Tipp auf **Kommentareinstellungen** und dann auf **Stichwörter sperren**.
2. Trag die Wörter ein, die du nicht sehen willst. Bis zu 500 gehen.

**Danach:** Kommentare mit diesen Wörtern sieht niemand mehr, auch du nicht.

**Ich komme nicht weiter:**

- *Die Leute schreiben das Wort ein bisschen anders.* TikTok sperrt ähnliche Schreibweisen gleich mit. Steht „schlecht“ in der Liste, ist auch „schlechttt“ gesperrt.
- *Jetzt ist zu viel gesperrt.* Schalte bei den Stichwörtern die ähnlichen Schreibweisen aus.
- *Mein Wort ist zu lang.* Jeder Eintrag darf höchstens 30 Zeichen haben.

### Schritt 5: Einstellen, wie lange eine Pause dauert

TikTok sagt dazu **Stummschaltung**. Die Person darf dann zuschauen, aber nicht schreiben.

**Hier ist es:** + → LIVE → Einstellungen → Kommentareinstellungen → Dauer der Stummschaltung

1. Tipp auf **Kommentareinstellungen** und dann auf **Dauer der Stummschaltung**.
2. Wähl eine Zeit oder das ganze LIVE.

**Danach:** Deine Auswahl gilt, wenn du oder dein Helfer jemanden stumm schaltet.

**Ich komme nicht weiter:**

- *Was soll ich nehmen?* Nimm am Anfang eine kurze Zeit. Bei schlimmen Sachen kannst du jemanden immer noch blockieren.
- *Kann TikTok Leute von allein stumm schalten?* Ja, mit **Stummschaltungsregeln**. Das klappt aber nur, wenn der Kommentar genau aus deinem Wort besteht. Und du musst es vor jedem LIVE neu einstellen.
- *Bekommt die Person das mit?* Ja. TikTok sagt ihr Bescheid.

### Schritt 6: Jemanden im LIVE stumm schalten

Das brauchst du erst in deinem nächsten LIVE. Merk es dir oder zeig es deinem Helfer.

> **Achtung:** **Blockieren** ist viel härter. Die Person sieht deine LIVEs dann gar nicht mehr. Sie kann dir auch nicht mehr schreiben und nichts mehr zu deinen Videos sagen.

1. Tipp auf den Kommentar von der Person.
2. Tipp auf **Konto stummschalten**.

**Danach:** Die Person kann nicht mehr schreiben, bis die Zeit um ist.

**Ich komme nicht weiter:**

- *Ich habe den Falschen erwischt.* Tipp unten auf **Mehr...**, dann auf **Einstellungen** und auf **Stummgeschaltete Konten**. Dort hebst du es wieder auf.
- *Ich habe jemanden aus Versehen blockiert.* Geh denselben Weg und tipp auf **Blockierte Konten**.
- *Wie zeige ich allen einen Hinweis?* Schreib selbst einen Kommentar, tipp darauf und wähl **Diesen Kommentar fixieren**. Er bleibt kurz oben stehen.

Die Hilfe von TikTok dazu: <https://www.tiktok.com/support>. Such dort nach „Moderation bei TikTok LIVE“ und nach „Kommentare bei TikTok LIVE“.
