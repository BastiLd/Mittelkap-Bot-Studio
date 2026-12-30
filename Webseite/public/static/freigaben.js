/* Seite „Freigaben“: Schritt für Schritt zu Twitch, YouTube und TikTok.
   Texte: [[Knopf]] = steht genau so auf der anderen Seite, **wichtig** = fett.
   Stand der Beschriftungen: 30.12.2026, gelesen in den offiziellen Hilfeseiten.
   Dieselben Texte stehen in Allgemein/FREIGABEN.md. Wer hier etwas ändert, ändert es dort mit. */
(function(){
'use strict';

/* --- Inhalte --------------------------------------------------------------------- */
const TWITCH_FORMULAR=[['Name','Jarvis Ultron Chat 4821'],['OAuth Redirect URLs','http://localhost:3000','Add'],['Category','Chat Bot'],['Client Type','● Public     ○ Confidential'],['','','Create']];
const formular=an=>({titel:'Das Formular bei Twitch',zeilen:TWITCH_FORMULAR,an});
const BOT_AUS=['Der Knopf zum Verbinden ist grau.','Dann fehlt darüber noch ein Wert, oder der Chat-Bot ist gerade aus. Das steht auf der Seite dabei. Ist er aus, dann sag der Person Bescheid, die sich um die Bot-Zentrale kümmert.'];

const TWITCH=[
 {id:'tw-konto',titel:'Bei Twitch anmelden',text:['Nimm das Konto, mit dem du streamst.'],
  knopf:['Twitch öffnen','https://www.twitch.tv'],
  tun:['Klick oben rechts auf [[Anmelden]].','Melde dich mit deinem Streamer-Konto an.'],
  danach:'Oben rechts siehst du dein Profilbild.',
  hilfe:[['Ich bin schon angemeldet.','Gut. Klick oben rechts auf dein Bild und schau nach, ob es wirklich dein Streamer-Konto ist.'],
   ['Da ist ein anderes Konto drin.','Klick oben rechts auf das Bild und dann auf [[Abmelden]]. Melde dich danach mit dem richtigen Konto an.'],
   ['Ich weiß mein Passwort nicht mehr.','Klick beim Anmelden auf den Link unter dem Passwort-Feld. Twitch hilft dir dann mit einer E-Mail oder SMS.']]},
 {id:'tw-2fa',titel:'Den Handy-Code einschalten',text:['Twitch verlangt das. Ohne den Handy-Code geht es später nicht weiter. Bei Twitch heißt das [[Zwei-Faktor-Authentifizierung]] oder [[2FA]].','Ist das bei dir schon an? Dann hak den Schritt gleich ab.'],
  achtung:'Mach das nicht während eines Streams. Twitch meldet dich dabei auf allen anderen Geräten ab.',
  knopf:['Sicherheit bei Twitch öffnen','https://www.twitch.tv/settings/security'],
  tun:['Klick auf [[Zwei-Faktor-Authentifizierung einrichten]].','Klick auf [[2FA aktivieren]].','Tipp deine Handynummer ein und klick auf [[Weiter]].','Du bekommst eine SMS mit 7 Zahlen. Tipp sie ein und klick auf [[Weiter]].','Jetzt siehst du ein Bild mit schwarzen Kästchen. Das ist für eine Code-App. Hast du keine, dann überspring das und nimm SMS.','Fragt Twitch noch nach 6 Zahlen, tipp sie ein und klick auf [[Senden]].'],
  danach:'Auf der Seite steht, dass die Zwei-Faktor-Authentifizierung an ist.',
  hilfe:[['Es kommt keine SMS.','Schau, ob die Nummer stimmt. Warte 5 Minuten. Es muss eine echte Handynummer sein. Eine Internet-Nummer geht nicht.'],
   ['Twitch will zuerst meine E-Mail-Adresse bestätigen.','Schau in dein E-Mail-Postfach, auch in den Spam-Ordner. Dort ist eine Mail von Twitch. Mach, was darin steht. Danach geht es hier weiter.'],
   ['Am Handy oder an der Konsole bin ich jetzt abgemeldet.','Das ist normal. Melde dich dort einmal neu an.']]},
 {id:'tw-konsole',titel:'Die Entwickler-Seite von Twitch öffnen',text:['Dort meldest du den Bot an. Das kostet nichts. Die Seite ist meistens auf Englisch. Du brauchst nur ein paar Knöpfe.'],
  knopf:['Entwickler-Seite öffnen','https://dev.twitch.tv/console/apps'],
  tun:['Fragt die Seite nach einer Anmeldung, nimm wieder dein Streamer-Konto.','Klick auf [[Applications]].','Klick auf [[Register Your Application]].'],
  danach:'Ein leeres Formular geht auf. Ganz oben steht [[Name]].',
  hilfe:[['Die Seite sagt, ich brauche zuerst 2FA.','Mach Schritt 2 fertig. Lade die Entwickler-Seite danach neu. Am PC geht das mit der Taste [[F5]].'],
   ['Ich finde den Knopf nicht.','Klick zuerst auf [[Applications]]. Ist die Seite bei dir auf Deutsch, kann der Knopf etwas anders heißen. Such dann nach „Anwendung registrieren“.'],
   ['Da steht schon eine App in der Liste.','Das macht nichts. Lass die alte so, wie sie ist. Leg trotzdem eine neue an.']]},
 {id:'tw-name',titel:'Einen Namen eintragen',text:['Jeden Namen gibt es auf ganz Twitch nur einmal. Darum bekommst du hier einen mit Zahlen.'],
  kopie:[{was:'Name für die App',wert:s=>s.appName,neu:true}],
  tun:['Klick hier auf [[Kopieren]].','Klick bei Twitch in das Feld [[Name]].','Drück am PC [[Strg]] und [[V]] zusammen. Am Handy: Halt den Finger auf das Feld und tipp auf [[Einfügen]].'],
  bild:formular(0),danach:'Im Feld [[Name]] steht dein kopierter Name.',
  hilfe:[['Twitch nimmt den Namen nicht.','Dann hat ihn schon jemand. Klick hier auf [[Anderer Name]] und kopier den neuen.'],
   ['Ich möchte einen eigenen Namen.','Das geht. Das Wort „Twitch“ darf nicht darin vorkommen. Und niemand sonst darf den Namen schon haben.'],
   ['Das Einfügen klappt nicht.','Klick zuerst in das leere Feld. Drück dann die rechte Maustaste und wähl [[Einfügen]].']]},
 {id:'tw-adresse',titel:'Die Adresse eintragen',text:['Unser Bot benutzt diese Adresse nie. Twitch will nur, dass dort etwas steht.'],
  kopie:[{was:'Adresse',wert:'http://localhost:3000'}],
  tun:['Klick hier auf [[Kopieren]].','Füg die Adresse bei Twitch in das Feld [[OAuth Redirect URLs]] ein.','Klick daneben auf [[Add]].'],
  bild:formular(1),danach:'Die Adresse steht jetzt fest im Formular.',
  hilfe:[['Ich sehe kein [[Add]].','Dann lass die Adresse im Feld stehen und mach weiter.'],
   ['Jetzt ist da noch ein leeres Adress-Feld.','Lösch das leere Feld wieder weg. Sonst speichert Twitch am Ende vielleicht nicht.'],
   ['Twitch sagt, die Adresse stimmt nicht.','Kopier sie noch einmal von hier. Vorne steht [[http]] ohne s. Hinter der letzten 0 darf nichts mehr kommen.']]},
 {id:'tw-kategorie',titel:'Eine Kategorie wählen',
  tun:['Klick auf das Feld [[Category]].','Wähl [[Chat Bot]].'],
  bild:formular(2),danach:'Im Feld steht [[Chat Bot]].',
  hilfe:[['[[Chat Bot]] steht nicht in der Liste.','Nimm irgendeine andere Kategorie. Für den Bot ist das egal.'],
   ['Die Liste geht nicht auf.','Klick genau auf den kleinen Pfeil rechts im Feld.'],
   ['Ich habe mich verklickt.','Klick noch einmal auf das Feld und wähl neu.']]},
 {id:'tw-public',titel:'„Public“ anklicken',text:['Twitch fragt bei [[Client Type]], welche Art von App das ist.'],
  achtung:'Das kannst du später nicht mehr ändern. Schau lieber zweimal hin.',
  tun:['Klick auf [[Public]].'],
  bild:formular(3),danach:'Der Punkt ist bei [[Public]] und nicht bei [[Confidential]].',
  hilfe:[['Ich habe [[Confidential]] genommen und schon gespeichert.','Dann leg eine neue App an. Fang dafür noch einmal bei Schritt 3 an und nimm einen anderen Namen.'],
   ['Bei mir steht das auf Deutsch.','Nimm das Wort „Öffentlich“. Nimm nicht „Vertraulich“.'],
   ['Ich sehe die Auswahl nicht.','Scroll im Formular nach unten. Sie steht über dem Knopf [[Create]].']]},
 {id:'tw-create',titel:'Die App erstellen',
  tun:['Setz den Haken bei [[I\'m not a robot]]. Das heißt: Ich bin kein Roboter.','Klick auf [[Create]].'],
  bild:formular(4),danach:'Du siehst wieder eine Liste. Dein neuer Name steht darin.',
  hilfe:[['Ich klicke auf [[Create]] und nichts passiert.','Meistens ist der Name schon vergeben. Geh zurück zu Schritt 4 und hol dir einen anderen Namen. Schau auch, ob noch ein leeres Adress-Feld da ist.'],
   ['Es kommt ein Rätsel mit Bildern.','Das ist normal. Klick die passenden Bilder an und bestätige.'],
   ['Ein Feld ist rot.','Dort fehlt etwas. Vergleich dein Formular mit dem Bild hier.']]},
 {id:'tw-id',titel:'Die Client ID kopieren',text:['Die Client ID ist die Nummer von deinem Bot. Sie ist nicht geheim.'],
  tun:['Such in der Liste deinen neuen Namen.','Klick daneben auf [[Manage]].','Scroll nach unten zu [[Client ID]].','Kopier die lange Reihe aus Buchstaben und Zahlen.'],
  bild:{titel:'Die Seite von deiner App',zeilen:[['Name','Jarvis Ultron Chat 4821'],['Client Type','Public'],['Client ID','a1b2c3d4e5f6g7h8i9…']],an:2},
  danach:'Du hast die Client ID kopiert. Mach gleich mit dem nächsten Schritt weiter.',
  hilfe:[['Ich finde [[Manage]] nicht.','Klick oben auf [[Applications]]. Der Knopf steht in der Zeile mit deinem Namen. Er kann auch „Verwalten“ heißen.'],
   ['Ich soll irgendwo ein „Secret“ eintragen.','Das brauchst du bei Twitch nicht. Lass das Feld leer.'],
   ['Ich sehe einen Knopf [[New Secret]].','Dann ist deine App nicht [[Public]]. Leg eine neue an. Fang dafür noch einmal bei Schritt 3 an.']]},
 {id:'tw-verbinden',titel:'Deinen Kanal verbinden',text:['Jetzt geht es auf unserer eigenen Seite weiter.'],
  knopf:['Zur Seite „Verbinden“','#social-verbinden'],
  tun:['Auf unserer Seite gibt es einen Kasten „Twitch“. Füg dort die Client ID in das Feld „Client-ID“ ein. Klick auf [[Eintragen]].','Klick auf [[Mit Twitch verbinden]].','Du bekommst einen Code. Klick auf [[Twitch öffnen]].','Schau, ob bei Twitch derselbe Code steht. Bestätige ihn.','Twitch zeigt dir, was der Bot darf. Klick auf [[Autorisieren]]. Der Knopf kann auch etwas anders heißen.'],
  danach:'Twitch zeigt dir nur eine Seite mit Verbindungen und kein „Geschafft“. Das ist richtig so. Auf unserer Seite steht dann „Verbunden als“ und dein Name.',
  hilfe:[['Der Code ist abgelaufen.','Das macht nichts. Klick auf unserer Seite auf [[Neuen Code holen]].'],
   ['Es ist das falsche Konto verbunden.','Klick auf unserer Seite auf [[Trennen]]. Melde dich bei Twitch mit deinem Streamer-Konto an. Verbinde dann neu.'],BOT_AUS]}
];

const TWITCH_NAMEN=[
 {id:'tn-mail',titel:'Zwei E-Mail-Adressen bereitlegen',text:['Du brauchst eine für Jarvis und eine für Ultron. Nimm nicht deine eigene.','Der Grund: Sperrt Twitch einmal ein Konto, sperrt es auch alle anderen Konten mit derselben E-Mail-Adresse oder Handynummer. So bleibt dein Kanal sicher.'],
  knopf:['Neue Adresse bei Gmail anlegen','https://accounts.google.com/signup'],
  danach:'Du hast zwei Adressen und kannst dort Mails lesen.',
  hilfe:[['Ich habe schon freie Adressen.','Gut. Dann nimm die. Es darf nur kein anderes Twitch-Konto daran hängen.'],
   ['Kann ich eine Adresse für beide nehmen?','Twitch erlaubt das. Wird aber ein Bot gesperrt, ist der andere dann auch gesperrt.'],
   ['Google will eine Handynummer.','Die ist nur für Google. Bei den Twitch-Konten der Bots trägst du deine Nummer besser nicht ein.']]},
 {id:'tn-konto',titel:'Das Konto für Jarvis anlegen',text:['Das machst du in einem privaten Fenster. So bleibst du im normalen Fenster mit deinem eigenen Konto angemeldet.'],
  kopie:[{was:'Adresse von Twitch',wert:'https://www.twitch.tv'}],
  tun:['Öffne ein privates Fenster. In Chrome und Edge: [[Strg]] + [[Umschalt]] + [[N]]. In Firefox: [[Strg]] + [[Umschalt]] + [[P]].','Füg dort oben die Adresse von Twitch ein und drück die [[Eingabetaste]].','Klick auf [[Registrieren]].','Denk dir einen Namen aus, zum Beispiel „jarvis_“ und dann deinen Kanalnamen. Er darf 4 bis 25 Zeichen haben.','Nimm die E-Mail-Adresse für Jarvis.','Twitch schickt 6 Zahlen per Mail. Tipp sie in den nächsten 5 Minuten ein.'],
  danach:'Im privaten Fenster bist du jetzt als Jarvis angemeldet. Lass es offen.',
  hilfe:[['Der Name ist schon weg.','Häng noch etwas an, zum Beispiel „bot“ oder eine Zahl.'],
   ['Es kommt keine Mail.','Schau im Spam-Ordner nach. Warte 5 Minuten. Prüf, ob du die Adresse richtig geschrieben hast.'],
   ['Twitch zeigt mein eigenes Konto.','Dann ist es kein privates Fenster. Private Fenster sind meistens dunkel und haben oben ein eigenes Zeichen.']]},
 {id:'tn-verbinden',titel:'Jarvis verbinden',
  knopf:['Zur Seite „Verbinden“','#social-verbinden'],
  tun:['Klick im Kasten „Twitch“ auf [[Eigene Namen für Jarvis und Ultron im Chat]].','Klick auf [[Konto für Jarvis verbinden]].','Du bekommst einen Code. Klick mit der **rechten** Maustaste auf [[Twitch öffnen]] und kopier den Link.','Füg den Link im privaten Fenster oben ein und drück die [[Eingabetaste]].','Prüf den Code und klick auf [[Autorisieren]].'],
  danach:'Auf unserer Seite steht „Verbunden als“ und der Name von deinem Jarvis-Konto.',
  hilfe:[['Da steht jetzt mein eigener Name.','Dann war der Link im normalen Fenster offen. Klick auf [[Trennen]] und mach es noch einmal im privaten Fenster.'],
   ['Das private Fenster ist schon zu.','Mach ein neues auf und melde dich dort bei Twitch als Jarvis an.'],BOT_AUS]},
 {id:'tn-ultron',titel:'Das Gleiche für Ultron machen',text:['Mach die zwei Schritte davor noch einmal, nur jetzt für Ultron.'],
  tun:['Schließ alle privaten Fenster.','Öffne ein neues privates Fenster.','Leg das Konto für Ultron an. Nimm die zweite E-Mail-Adresse.','Klick auf der Seite „Verbinden“ auf [[Konto für Ultron verbinden]]. Mach dann weiter wie bei Jarvis.'],
  danach:'Bei Jarvis und bei Ultron steht „Verbunden als“ und der richtige Name.',
  hilfe:[['Im neuen Fenster bin ich noch als Jarvis angemeldet.','Dann war noch ein privates Fenster offen. Schließ wirklich alle und öffne ein neues.'],
   ['Brauche ich Ultron unbedingt?','Nein. Ohne eigenes Konto schreibt Ultron mit dem Konto von Jarvis oder mit deinem.'],
   ['Ich habe die Namen vertauscht.','Klick bei beiden auf [[Trennen]] und verbinde sie neu.']]},
 {id:'tn-mod',titel:'Beide zu Moderatoren machen',text:['Als Moderatoren dürfen Jarvis und Ultron selbst Leute pausieren. Und Twitch hält ihre Links nicht auf.'],
  mod:true,knopf:['Deinen Chat öffnen','https://dashboard.twitch.tv/stream-manager'],
  tun:['Schreib hier unten die Namen von den zwei Konten hinein.','Kopier den ersten Befehl. Füg ihn in deinen eigenen Twitch-Chat ein und drück die [[Eingabetaste]].','Mach das Gleiche mit dem zweiten.'],
  danach:'Schreib [[/mods]] in deinen Chat. Dann zeigt Twitch dir alle Moderatoren. Beide Namen sind dabei.',
  hilfe:[['Twitch sagt, das geht nicht.','Vielleicht ist das Konto schon VIP. Schreib zuerst [[/unvip]] und den Namen. Danach geht [[/mod]].'],
   ['Ich finde meinen Chat nicht.','Es geht auch so: Öffne dein Creator-Dashboard. Klick auf [[Community]], dann auf [[Rollenverwaltung]] und auf [[Hinzufügen]].'],
   ['Twitch kennt den Namen nicht.','Schreib den Namen genau so wie beim Anlegen. Leerzeichen gibt es in Twitch-Namen nicht.']]}
];

/* YouTube: der kurze Weg (ya, „Personal“ bei Google) und der längere (yb, für Brand-Konten). */
const YT_START=[
 {id:'yt-konto',titel:'Bei YouTube anmelden',text:['Nimm das Google-Konto, dem dein Kanal gehört.'],
  achtung:'Bleib bei allen Schritten in diesem Google-Konto. Mit einem anderen klappt es am Ende nicht.',
  knopf:['YouTube öffnen','https://www.youtube.com'],
  tun:['Klick oben rechts auf [[Anmelden]].','Wähl das Google-Konto mit deinem Kanal.'],
  danach:'Oben rechts siehst du das Bild von deinem Kanal.',
  hilfe:[['Ich habe mehrere Google-Konten.','Klick oben rechts auf dein Bild und dann auf [[Konto wechseln]]. Nimm das Konto, mit dem du auf YouTube streamst.'],
   ['Ich sehe einen anderen Kanal.','Klick oben rechts auf das Bild und wechsle zu dem Kanal, auf dem du streamst.'],
   ['Der Kanal gehört jemand anderem.','Dann muss diese Person die Schritte machen. Nur ihr Konto darf den Kanal freigeben.']]},
 {id:'yt-art',titel:'Nachsehen, was für ein Kanal es ist',text:['Bei YouTube gibt es normale Kanäle und Kanäle mit einem [[Brand-Konto]]. Davon hängt ab, wie es weitergeht.'],
  knopf:['Liste bei Google öffnen','https://myaccount.google.com/brandaccounts'],
  tun:['Such auf der Seite nach [[Meine Brand-Konten]].','Steht dort der Name von deinem Kanal? Klick hier unten auf die passende Antwort.'],
  frage:'Steht dein Kanal in der Liste?',
  danach:'Du siehst hier nur noch die Schritte, die zu deinem Kanal passen.',
  hilfe:[['Die Seite ist leer oder ich sehe keine Liste.','Dann hast du kein Brand-Konto. Klick auf „Nein“.'],
   ['Da steht ein Name, aber nicht mein Kanal.','Dann klick auf „Nein“. Es zählt nur der Kanal, auf dem du streamst.'],
   ['Ich bin im falschen Google-Konto.','Klick oben rechts auf das Bild und wechsle das Konto. Öffne die Liste danach noch einmal.']]},
 {id:'yt-live',titel:'Livestreams bei YouTube einschalten',text:['Hast du schon einmal auf YouTube gestreamt? Dann hak den Schritt gleich ab.'],
  knopf:['YouTube öffnen','https://www.youtube.com'],
  tun:['Klick oben rechts auf [[Erstellen]] und dann auf [[Livestream starten]].','Fragt YouTube nach deiner Handynummer, tipp sie ein. Du bekommst einen Code. Tipp ihn auch ein.'],
  danach:'YouTube schaltet Livestreams frei. Beim ersten Mal dauert das bis zu 24 Stunden. Du musst nicht warten. Mach die nächsten Schritte schon jetzt.',
  hilfe:[['Es kommt kein Code.','Warte ein paar Minuten. Nimm sonst den Anruf statt der SMS.'],
   ['YouTube sagt, die Nummer ist schon zu oft benutzt.','Eine Nummer geht im Jahr nur für zwei Kanäle. Nimm eine andere Nummer.'],
   ['YouTube lässt mich nicht streamen.','Du musst mindestens 16 Jahre alt sein. Und dein Kanal darf in den letzten 90 Tagen keine Sperre für Livestreams gehabt haben.']]},
 {id:'yt-2fa',titel:'Den Handy-Code bei Google einschalten',text:['Google lässt dich sonst nicht auf die nächste Seite. Bei Google heißt das [[2‑Faktor-Authentifizierung]].','Ist das bei dir schon an? Dann hak den Schritt gleich ab.'],
  knopf:['Sicherheit bei Google öffnen','https://myaccount.google.com/signinoptions/two-step-verification'],
  tun:['Melde dich an, wenn Google danach fragt.','Klick auf [[2‑Faktor-Authentifizierung aktivieren]].','Mach, was auf dem Bildschirm steht.'],
  danach:'Google zeigt an, dass die 2‑Faktor-Authentifizierung aktiviert ist.',
  hilfe:[['Ich kann das nicht einschalten.','Ist es ein Konto von der Schule oder der Arbeit? Dann geht es oft nicht. Der Kanal muss zu einem privaten Google-Konto gehören.'],
   ['Es kommt kein Code.','Prüf die Nummer und warte ein paar Minuten. Oft kann Google auch auf deinem Handy nachfragen. Dann tippst du dort auf [[Ja]].'],
   ['Google fragt jetzt öfter nach dem Handy.','Das ist richtig so. Es schützt dein Konto und deinen Kanal.']]}
];
const PROJEKT={ya:'personal-mode-app',yb:'Jarvis und Ultron'};
const LAND='Beim ersten Mal fragt Google nach deinem Land und zeigt dir Regeln. Lies sie und stimm zu, wenn das für dich passt.';
const TESTZEIT=['Google will mir einen kostenlosen Testzeitraum geben.','Den brauchst du nicht. Klick auf [[Ablehnen]]. Du brauchst auch keine Kreditkarte.'];
const ytApi=weg=>({id:weg+'-api',titel:'YouTube für dein Projekt einschalten',text:['Danach darf dein Projekt mit YouTube arbeiten.'],
  knopf:['YouTube Data API öffnen','https://console.cloud.google.com/apis/library/youtube.googleapis.com'],
  tun:[`Schau ganz oben: Dort muss dein Projekt stehen. Es heißt [[${PROJEKT[weg]}]].`,'Klick auf [[Aktivieren]]. Auf Englisch heißt der Knopf [[Enable]].'],
  danach:'Google lädt kurz. Danach steht dort nicht mehr [[Aktivieren]].',
  hilfe:[['Oben steht ein anderes Projekt.',`Klick oben auf den Namen. Wähl in der Liste [[${PROJEKT[weg]}]].`],TESTZEIT,
   ['Ich bin auf einer anderen Seite gelandet.','Such oben im Suchfeld nach „YouTube Data API v3“ und klick sie an.']]});
const ytClient=weg=>({id:weg+'-client',titel:'Den Zugang für den Bot machen',text:['Google nennt so einen Zugang [[Client]].'],
  achtung:'Nimm genau die Auswahl mit den Fernsehgeräten. Das klingt komisch, ist aber richtig. Mit einer anderen klappt es später nicht.',
  knopf:['Clients bei Google öffnen','https://console.cloud.google.com/auth/clients'],
  tun:['Klick auf [[Client erstellen]]. Auf Englisch: [[Create client]].','Klick auf das Feld [[Anwendungstyp]]. Auf Englisch: [[Application type]].','Wähl [[Fernsehgeräte und Geräte mit begrenzter Eingabe]]. Auf Englisch: [[TVs and Limited Input devices]].','Den Namen darunter kannst du so lassen.','Klick auf [[Erstellen]]. Auf Englisch: [[Create]].'],
  bild:{titel:'Das Formular bei Google',zeilen:[['Anwendungstyp','Fernsehgeräte und Geräte mit begrenzter Eingabe'],['Name','TV-Client 1'],['','','Erstellen']],an:0},
  danach:'Ein Fenster zeigt eine [[Client-ID]] und einen [[Clientschlüssel]]. **Lass dieses Fenster offen.**',
  hilfe:[['Ich habe das Fenster schon zugemacht.','Google zeigt den Clientschlüssel nur einmal. Mach diesen Schritt noch einmal. Dann bekommst du einen neuen.'],
   ['Da ist schon ein Client in der Liste.','Den brauchst du nicht. Mach trotzdem einen neuen mit den Fernsehgeräten.'],
   ['Die Auswahl mit den Fernsehgeräten fehlt.','Scroll in der Liste ganz nach unten. Schau auch, ob ganz oben dein Projekt steht.']]});
const ytWerte=weg=>({id:weg+'-werte',titel:'Die zwei Werte bei uns eintragen',text:['Das Fenster von Google bleibt offen. Du kopierst jetzt beides auf unsere Seite.'],
  achtung:'Der Clientschlüssel ist geheim. Zeig ihn nie im Stream und schick ihn niemandem.',
  knopf:['Zur Seite „Verbinden“','#social-verbinden'],
  tun:['Kopier bei Google die [[Client-ID]]. Füg sie auf unserer Seite im Kasten „YouTube“ in das Feld „Client-ID“ ein.','Kopier bei Google den [[Clientschlüssel]]. Auf Englisch: [[Client secret]]. Füg ihn in das Feld „Clientschlüssel“ ein.','Klick auf [[Eintragen]].'],
  bild:{titel:'So sehen die zwei Werte aus',zeilen:[['Client-ID','123456-abc….apps.googleusercontent.com'],['Clientschlüssel','GOCSPX-…']],an:-1},
  danach:'Unsere Seite sagt „Eingetragen“. Jetzt kannst du das Fenster von Google schließen.',
  hilfe:[['Ich weiß nicht, was wohin gehört.','Die Client-ID endet mit „.apps.googleusercontent.com“. Der Clientschlüssel fängt meistens mit „GOCSPX-“ an.'],
   ['Unsere Seite zeigt einen Fehler.','Meistens fehlt ein Zeichen. Klick bei Google auf das kleine Kopier-Zeichen und füg den Wert neu ein.'],
   ['Man hat den Clientschlüssel im Stream gesehen.','Mach bei Google einen neuen Client, so wie im Schritt davor. Lösch dort den alten. Trag dann die neuen Werte ein.']]});
const ytCode=weg=>({id:weg+'-verbinden',titel:'Deinen Kanal verbinden',text:['Google fragt gleich, ob der Bot dein YouTube-Konto verwalten darf. Das ist die richtige Frage.'],
  knopf:['Zur Seite „Verbinden“','#social-verbinden'],
  tun:['Klick auf [[Mit YouTube verbinden]].','Du bekommst einen Code. Klick auf [[Code kopieren]] und dann auf [[YouTube öffnen]].','Füg den Code dort ein. Tippst du ihn ab, dann achte auf große und kleine Buchstaben.',
   weg==='ya'?'Wähl das Google-Konto mit deinem Kanal.':'Wähl dein Google-Konto. Fragt Google nach einem Kanal, nimm den, auf dem du streamst.',
   ...(weg==='yb'?['Google warnt, dass es die App nicht geprüft hat. Das stimmt, denn die App hast du selbst angemeldet. Klick auf [[Weiter]].']:[]),'Klick auf [[Zulassen]] oder [[Weiter]]. Der Knopf kann auch etwas anders heißen.'],
  danach:'Google sagt, dass es geklappt hat. Auf unserer Seite steht „Verbunden als“ und der Name von deinem Kanal.',
  hilfe:[weg==='ya'?['Google sagt, dass ich nicht darf.','Vielleicht steht da auch „client_user_mismatch“. Dann bist du im falschen Google-Konto. Nimm das Konto, mit dem du das Projekt angelegt hast.']:['Google sagt, dass ich nicht darf.','Dann fehlt deine E-Mail-Adresse bei den Testnutzern. Mach den Schritt „Dich selbst als Testnutzer eintragen“ noch einmal.'],
   ['Der Code ist falsch oder abgelaufen.','Hol dir auf unserer Seite einen neuen Code. Kopier ihn, statt ihn abzutippen.'],BOT_AUS]});
const YT_NORMAL=[
 {id:'ya-projekt',titel:'Ein Google-Projekt anlegen',text:['Das Projekt ist wie ein Ordner für deinen Bot. Es kostet nichts. Du brauchst keine Kreditkarte.'],
  achtung:'Schau zuerst oben rechts: Ist dein Kanal-Konto angemeldet? Nur dieses Konto darf den Bot später verbinden. Das lässt sich nicht mehr ändern.',
  knopf:['Google-Projekt anlegen','https://console.cloud.google.com/auth/overview/personal'],
  tun:[LAND,'Bei [[Personal mode project]] steht schon ein Name. Lass ihn so.','Wähl bei [[Application type]] die [[Desktop app]].','Setz den Haken bei den [[Terms of Service]]. Das sind die Nutzungsbedingungen.','Klick auf [[Continue]]. Auf Deutsch: [[Weiter]].','Ein Fenster zeigt [[OAuth client created]]. Mach es zu. Diese Daten brauchst du nicht.'],
  danach:`Oben auf der Seite steht der Name von deinem Projekt, meistens [[${PROJEKT.ya}]].`,umweg:true,
  hilfe:[['Die Seite will zuerst den Handy-Code.','Mach Schritt 4 fertig und lade die Seite danach neu.'],TESTZEIT,
   ['Die Seite sieht ganz anders aus oder geht nicht auf.','Dann bietet Google dir den kurzen Weg nicht an. Klick hier auf „Bei mir gibt es diese Seite nicht“. Dann siehst du den anderen Weg.']]},
 ytApi('ya'),ytClient('ya'),ytWerte('ya'),ytCode('ya')
];
const YT_LANG=[
 {id:'yb-projekt',titel:'Ein Google-Projekt anlegen',text:['Das Projekt ist wie ein Ordner für deinen Bot. Es kostet nichts. Du brauchst keine Kreditkarte.'],
  knopf:['Google-Projekt anlegen','https://console.cloud.google.com/projectcreate'],kopie:[{was:'Name für das Projekt',wert:PROJEKT.yb}],
  tun:[LAND,'Füg bei [[Projektname]] den Namen von hier ein.','Klick auf [[Erstellen]].','Warte ein paar Sekunden. Wähl dein neues Projekt dann ganz oben aus.'],
  danach:`Ganz oben steht [[${PROJEKT.yb}]].`,
  hilfe:[['Die Seite will zuerst den Handy-Code.','Mach Schritt 4 fertig und lade die Seite danach neu.'],TESTZEIT,
   ['Oben steht ein anderes Projekt.',`Klick oben auf den Namen und wähl [[${PROJEKT.yb}]].`]]},
 ytApi('yb'),
 {id:'yb-app',titel:'Die App bei Google anmelden',text:['Google fragt dich ein paar Dinge zu deiner App.'],
  knopf:['Anmeldung öffnen','https://console.cloud.google.com/auth/overview'],kopie:[{was:'Name für die App',wert:'Jarvis und Ultron'}],
  tun:['Klick auf [[Get started]]. Der Knopf kann auch „Jetzt starten“ heißen.','Füg den Namen ein und wähl deine E-Mail-Adresse. Klick auf [[Weiter]].','Google fragt nach der Zielgruppe, auf Englisch [[Audience]]. Wähl [[External]] oder [[Extern]].','Trag noch einmal deine E-Mail-Adresse ein.','Lies die Regeln, setz den Haken und klick auf [[Erstellen]].'],
  danach:'Du siehst eine Übersicht von deiner App.',
  hilfe:[['Google nimmt den Namen nicht.','Das Wort „YouTube“ darf nicht im Namen stehen. Nimm den Namen von hier.'],
   ['Ich kann nur [[Internal]] sehen.','Dann ist es ein Konto von einer Firma oder Schule. Du brauchst ein privates Google-Konto.'],
   ['Den Knopf [[Get started]] gibt es nicht.','Dann ist die App in diesem Projekt schon angemeldet. Mach mit dem nächsten Schritt weiter.']]},
 {id:'yb-test',titel:'Dich selbst als Testnutzer eintragen',text:['Nur Leute aus dieser Liste dürfen den Bot verbinden.'],
  knopf:['Liste öffnen','https://console.cloud.google.com/auth/audience'],
  tun:['Scroll zu [[Test users]]. Auf Deutsch: [[Testnutzer]].','Klick auf [[Add users]]. Auf Deutsch: [[Nutzer hinzufügen]].','Schreib die E-Mail-Adresse von deinem Google-Konto hinein.','Klick auf [[Save]] oder [[Speichern]].'],
  danach:'Deine E-Mail-Adresse steht in der Liste.',
  hilfe:[['Welche E-Mail-Adresse soll ich nehmen?','Die von dem Google-Konto, mit dem du dich bei YouTube anmeldest.'],
   ['Ich sehe keine Testnutzer.','Schau, ob ganz oben das richtige Projekt steht. Bei der Zielgruppe muss [[External]] oder [[Extern]] stehen.'],
   ['Soll ich auf [[Publish app]] klicken?','Nein. Dafür will Google eine eigene öffentliche Internetseite und eine Datenschutzerklärung.']]},
 ytClient('yb'),ytWerte('yb'),ytCode('yb')
];

const TIKTOK=[
 {id:'tt-start',titel:'Die LIVE-Einstellungen öffnen',text:['Nimm dafür dein Handy. Die meisten Schalter gibt es nur in der TikTok-App. Du musst noch nicht live sein.'],
  pfad:['+','LIVE','Einstellungen'],
  tun:['Öffne die TikTok-App.','Tipp unten auf das [[+]].','Tipp unten auf [[LIVE]]. Vielleicht musst du dafür zur Seite wischen.','Tipp auf [[Einstellungen]].'],
  danach:'Du siehst eine Liste. Darin stehen [[Moderator*innen]] und [[Kommentareinstellungen]].',
  hilfe:[['Ich sehe kein [[LIVE]].','TikTok erlaubt LIVE nicht jedem Konto. Schau in der TikTok-Hilfe nach, was dir noch fehlt.'],
   ['Ich bin gerade live.','Tipp unten auf [[Mehr...]] und dann auf [[Einstellungen]].'],
   ['Bei mir heißt etwas anders.','TikTok ändert die App oft. Such nach einem Wort, das so ähnlich ist.']]},
 {id:'tt-mod',titel:'Einen Helfer dazuholen',text:['Das ist der beste Schutz. Ein Mensch liest mit, während du streamst.'],
  pfad:['+','LIVE','Einstellungen','Moderator*innen'],
  tun:['Tipp auf [[Moderator*innen]].','Füg eine Person hinzu, der du vertraust.','Gib ihr die Erlaubnis für die Kommentare.'],
  danach:'Die Person steht in deiner Liste.',
  hilfe:[['Mein Helfer findet die Einstellungen nicht.','Am Handy: im LIVE unten auf [[Teilen]] und dann auf [[Einstellungen]] tippen. Am PC: das LIVE im Browser öffnen, dann auf [[Einstellungen]] und [[Moderationseinstellungen]] klicken.'],
   ['Kann mein Helfer noch jemanden dazuholen?','Nein. Das kannst nur du.'],
   ['Ich habe niemanden.','Dann sind die nächsten drei Schritte besonders wichtig.']]},
 {id:'tt-filter',titel:'Spam und Gemeines filtern',
  pfad:['+','LIVE','Einstellungen','Kommentareinstellungen','Kommentare filtern'],
  tun:['Tipp auf [[Kommentareinstellungen]].','Tipp auf [[Kommentare filtern]].','Schalte alles ein, auch die Kommentare, die von der Community markiert wurden.'],
  danach:'Alle Schalter sind an. Zuschauer sehen solche Kommentare dann nicht mehr.',
  hilfe:[['Ein netter Kommentar ist verschwunden.','Tipp im LIVE neben dem Kommentar auf [[Kommentar überprüfen]] und dann auf [[Ja]]. Dann ist er wieder zu sehen.'],
   ['Mein Helfer sieht diesen Schalter nicht.','Den gibt es nur bei dir und nur in der App.'],
   ['Manches war schon an.','Das ist richtig. TikTok schaltet Spam und Unfreundliches von allein ein.']]},
 {id:'tt-woerter',titel:'Schimpfwörter sperren',
  pfad:['+','LIVE','Einstellungen','Kommentareinstellungen','Stichwörter sperren'],
  tun:['Tipp auf [[Kommentareinstellungen]] und dann auf [[Stichwörter sperren]].','Trag die Wörter ein, die du nicht sehen willst. Bis zu 500 gehen.'],
  danach:'Kommentare mit diesen Wörtern sieht niemand mehr, auch du nicht.',
  hilfe:[['Die Leute schreiben das Wort ein bisschen anders.','TikTok sperrt ähnliche Schreibweisen gleich mit. Steht „schlecht“ in der Liste, ist auch „schlechttt“ gesperrt.'],
   ['Jetzt ist zu viel gesperrt.','Schalte bei den Stichwörtern die ähnlichen Schreibweisen aus.'],
   ['Mein Wort ist zu lang.','Jeder Eintrag darf höchstens 30 Zeichen haben.']]},
 {id:'tt-dauer',titel:'Einstellen, wie lange eine Pause dauert',text:['TikTok sagt dazu [[Stummschaltung]]. Die Person darf dann zuschauen, aber nicht schreiben.'],
  pfad:['+','LIVE','Einstellungen','Kommentareinstellungen','Dauer der Stummschaltung'],
  tun:['Tipp auf [[Kommentareinstellungen]] und dann auf [[Dauer der Stummschaltung]].','Wähl eine Zeit oder das ganze LIVE.'],
  danach:'Deine Auswahl gilt, wenn du oder dein Helfer jemanden stumm schaltet.',
  hilfe:[['Was soll ich nehmen?','Nimm am Anfang eine kurze Zeit. Bei schlimmen Sachen kannst du jemanden immer noch blockieren.'],
   ['Kann TikTok Leute von allein stumm schalten?','Ja, mit [[Stummschaltungsregeln]]. Das klappt aber nur, wenn der Kommentar genau aus deinem Wort besteht. Und du musst es vor jedem LIVE neu einstellen.'],
   ['Bekommt die Person das mit?','Ja. TikTok sagt ihr Bescheid.']]},
 {id:'tt-live',titel:'Jemanden im LIVE stumm schalten',text:['Das brauchst du erst in deinem nächsten LIVE. Merk es dir oder zeig es deinem Helfer.'],
  tun:['Tipp auf den Kommentar von der Person.','Tipp auf [[Konto stummschalten]].'],
  achtung:'[[Blockieren]] ist viel härter. Die Person sieht deine LIVEs dann gar nicht mehr. Sie kann dir auch nicht mehr schreiben und nichts mehr zu deinen Videos sagen.',
  danach:'Die Person kann nicht mehr schreiben, bis die Zeit um ist.',
  hilfe:[['Ich habe den Falschen erwischt.','Tipp unten auf [[Mehr...]], dann auf [[Einstellungen]] und auf [[Stummgeschaltete Konten]]. Dort hebst du es wieder auf.'],
   ['Ich habe jemanden aus Versehen blockiert.','Geh denselben Weg und tipp auf [[Blockierte Konten]].'],
   ['Wie zeige ich allen einen Hinweis?','Schreib selbst einen Kommentar, tipp darauf und wähl [[Diesen Kommentar fixieren]]. Er bleibt kurz oben stehen.']]}
];

const DANACH={
 twitch:{darf:['Den Chat lesen und in den Chat schreiben.','Leute pausieren oder sperren und das wieder aufheben.','Einzelne Nachrichten löschen.','Andere Kanäle empfehlen.','Sehen, ob du live bist, dazu Titel, Spiel und Zuschauerzahl.'],
  nicht:'Dein Passwort sieht er nie. An dein Geld kommt er nicht. Und er kann deinen Stream nicht starten oder beenden.',
  gut:['Der Bot muss mindestens einmal im Monat laufen. Sonst musst du neu verbinden.','Wenn du dein Twitch-Passwort änderst, musst du auch neu verbinden.'],
  zurueck:['Klick auf unserer Seite „Verbinden“ auf [[Trennen]].','Öffne die Verbindungen bei Twitch.','Such den Namen von deiner App, zum Beispiel „Jarvis Ultron Chat“ mit Zahlen.','Klick daneben auf [[Trennen]]. Der Knopf kann auch etwas anders heißen.','Hatten Jarvis und Ultron eigene Konten? Schreib [[/unmod]] und den Namen in deinen Chat.'],
  knopf:['Verbindungen bei Twitch öffnen','https://www.twitch.tv/settings/connections']},
 youtube:{darf:['Den Live-Chat lesen und dort schreiben.','Leute pausieren oder sperren und eine Sperre wieder aufheben.','Einzelne Nachrichten löschen.','Sehen, ob du live bist.'],
  nicht:'Google hat dafür nur eine große Erlaubnis. Damit könnte man auch Videos ändern. Unser Bot macht das nicht. Er benutzt nur den Live-Chat. Dein Passwort sieht er nie.',
  gut:['YouTube gibt dem Bot jeden Tag nur eine bestimmte Menge an Abfragen. Für 6 Stunden Stream am Tag reicht sie. Ist sie weg, macht er Pause bis etwa 9 Uhr morgens.','Gibt der Bot jemandem auf YouTube eine Pause, kann er sie nicht früher beenden. Sie läuft von allein ab.'],
  zurueck:['Klick auf unserer Seite „Verbinden“ auf [[Trennen]].','Öffne die verknüpften Apps bei Google.','Klick auf den Namen von deiner App oder deinem Projekt.','Klick auf [[Zugriff entfernen]] und dann auf [[Bestätigen]].'],
  knopf:['Verknüpfte Apps bei Google öffnen','https://myaccount.google.com/linkedapps']}
};
const WOECHENTLICH='Auf diesem Weg musst du alle 7 Tage neu verbinden. Google will das so. Du machst dafür nur den letzten Schritt noch einmal.';
const TIKTOK_WARUM={
 kurz:'Auf TikTok können Jarvis und Ultron nicht mitmachen. TikTok hat keinen offiziellen Weg, mit dem ein Bot im LIVE-Chat lesen, schreiben oder Leute stumm schalten darf.',
 risiko:'Im Internet gibt es Programme, die es trotzdem versuchen. Davon raten wir ab:',
 punkte:['TikTok verbietet in seinen Nutzungsbedingungen, Inhalte mit fremden Programmen auszulesen.','Wer öfter gegen die Regeln verstößt, kann gesperrt werden.','Macht ein fremdes Programm in deinem LIVE Probleme, bist du dafür verantwortlich. TikTok kann dir LIVE dann einschränken.','Manche Programme wollen deine TikTok-Anmeldung, zum Beispiel ein „Cookie“ oder eine „Session-ID“. Gib das nie her. Wer das hat, kommt in dein Konto.'],
 schluss:'TikTok hat aber gute eigene Werkzeuge. Hier stellst du sie ein.'
};
const TABS=[['twitch','Twitch'],['youtube','YouTube'],['tiktok','TikTok']];

/* --- Was schon erledigt ist (nur in diesem Browser) ------------------------------ */
const schluessel=()=>'freigaben:'+(currentUser?.username||'gast');
const neuerName=()=>'Jarvis Ultron Chat '+(1000+Math.floor(Math.random()*9000));
let stand=null,standVon='',verbunden={},offen={},spricht=null;
function lade(){
 if(stand&&standVon===schluessel())return stand;
 let alt={};try{alt=JSON.parse(localStorage.getItem(schluessel())||'{}')||{};}catch(e){/* Privater Modus */}
 standVon=schluessel();offen={};
 stand={tab:TABS.some(([k])=>k===alt.tab)?alt.tab:'',weg:['ya','yb'].includes(alt.weg)?alt.weg:'',fertig:alt.fertig&&typeof alt.fertig==='object'?alt.fertig:{},appName:typeof alt.appName==='string'&&alt.appName?alt.appName.slice(0,60):neuerName(),namen:{jarvis:String(alt.namen?.jarvis||''),ultron:String(alt.namen?.ultron||'')}};
 merke();return stand;
}
function merke(){try{localStorage.setItem(schluessel(),JSON.stringify(stand));}catch(e){/* Dann gilt es nur bis zum Neuladen. */}}
const schritteVon=tab=>tab==='twitch'?TWITCH:tab==='tiktok'?TIKTOK:[...YT_START,...(stand.weg==='yb'?YT_LANG:YT_NORMAL)];
const kanal=tab=>verbunden[tab+':kanal'];
/* Ist ein Konto wirklich verbunden, sind auch alle Schritte bis dahin erledigt, mit oder ohne Haken. */
function verbundenMit(s){
 const art=s.id.slice(0,2);if(art==='tw')return kanal('twitch');if(art[0]==='y')return kanal('youtube');
 return ['tn-mail','tn-konto','tn-verbinden'].includes(s.id)?verbunden['twitch:jarvis']:s.id==='tn-ultron'?verbunden['twitch:ultron']:'';
}
const istFertig=s=>!!stand.fertig[s.id]||!!verbundenMit(s);
const zaehle=liste=>liste.filter(istFertig).length;

/* --- Bausteine ------------------------------------------------------------------- */
const ZEICHEN={haken:'<path d="m5 12.5 4.5 4.5L19 7.5"/>',raus:'<path d="M14 4h6v6M20 4l-9 9M18 14v6H4V6h6"/>',kopie:'<rect x="9" y="9" width="11" height="11" rx="2"/><path d="M5 15H4V4h11v1"/>',ton:'<path d="M4 9v6h4l5 4V5L8 9zM16.5 9a4 4 0 0 1 0 6M19 6.5a8 8 0 0 1 0 11"/>',stopp:'<rect x="6" y="6" width="12" height="12" rx="2"/>',achtung:'<path d="M12 3.5 22 20H2zM12 10v4.5M12 17.3h.01"/>',weiter:'<path d="M5 12h14m-6-6 6 6-6 6"/>'};
const zeichen=k=>svgIcon(ZEICHEN[k]);
/* Nur eigene Texte aus dieser Datei; trotzdem wird zuerst alles entschärft. */
const reich=t=>esc(t).replace(/\[\[(.+?)\]\]/g,'<b class="fg-taste">$1</b>').replace(/\*\*(.+?)\*\*/g,'<strong>$1</strong>');
const schlicht=t=>String(t).replace(/\[\[(.+?)\]\]/g,'„$1“').replace(/\*\*(.+?)\*\*/g,'$1');
function knopf([text,ziel],art='primary',karte=''){
 if(ziel[0]==='#'){
  const seite=ziel.slice(1);
  if(!pages[seite]||!pageAllowed(seite))return `<p class="help-box">Diese Seite darfst du mit deinem Zugang nicht öffnen. Frag die Person, die dir den Zugang gegeben hat.</p>`;
  return `<a class="knopf ${art}" href="${esc(ziel)}" ${karte?`data-karte="${karte}"`:''}>${esc(text)}${zeichen('weiter')}</a>`;
 }
 return `<a class="knopf ${art}" href="${esc(ziel)}" target="_blank" rel="noopener noreferrer">${esc(text)}${zeichen('raus')}<span class="fg-unsichtbar"> (neues Fenster)</span></a>`;
}
function kopierZeile(was,wert,neu=false){
 return `<div class="fg-kopie"><span class="fg-kopie-was">${esc(was)}</span><code>${esc(wert)}</code><div class="fg-kopie-knoepfe"><button type="button" class="fg-kopieren" data-fg-kopie="${esc(wert)}" aria-label="${esc(was)} kopieren">${zeichen('kopie')}<span>Kopieren</span></button>${neu?'<button type="button" class="quiet" data-fg-neuername>Anderer Name</button>':''}</div></div>`;
}
function skizze({titel,zeilen,an}){
 const thema=an>=0&&zeilen[an]?(zeilen[an][0]||zeilen[an][2]):'';
 return `<figure class="fg-skizze"><div role="img" aria-label="Zeichnung: ${esc(titel)}${thema?'. Es geht um '+esc(thema):''}"><div aria-hidden="true">${zeilen.map(([name,wert,k],i)=>`<div class="fg-skizze-zeile ${i===an?'an':''}">${name?`<span class="fg-skizze-name">${esc(name)}</span>`:''}${wert?`<span class="fg-skizze-feld">${esc(wert)}</span>`:''}${k?`<span class="fg-skizze-knopf">${esc(k)}</span>`:''}</div>`).join('')}</div></div><figcaption>${esc(titel)}. Nur nachgezeichnet, die echte Seite sieht etwas anders aus.</figcaption></figure>`;
}
const pfad=teile=>`<div class="fg-pfad"><span>Hier ist es:</span>${teile.map((t,i)=>`<span class="fg-pfad-teil">${i?`<i aria-hidden="true">${zeichen('weiter')}</i>`:''}<b class="fg-taste">${esc(t)}</b></span>`).join('')}</div>`;
const saubererName=v=>String(v).trim().replace(/^@/,'').replace(/\s+/g,'').toLowerCase();
function modZeile(wer){
 const name=saubererName(stand.namen[wer]);
 if(!name)return '<p class="small muted">Hier steht dann der fertige Befehl.</p>';
 if(!/^[a-z0-9_]{3,25}$/.test(name))return '<p class="fg-fehler">In Twitch-Namen gibt es nur Buchstaben ohne ä, ö, ü und ß, Zahlen und den Strich _.</p>';
 return kopierZeile('Befehl für '+(wer==='jarvis'?'Jarvis':'Ultron'),'/mod '+name);
}
function modFelder(){
 return `<div class="fg-mod">${['jarvis','ultron'].map(w=>`<div>${feld({name:'fg-'+w,label:`Name vom ${w==='jarvis'?'Jarvis':'Ultron'}-Konto`,wert:stand.namen[w],platzhalter:w+'_deinkanal',attr:`maxlength="40" autocomplete="off" autocapitalize="none" spellcheck="false" data-fg-name="${w}"`})}<div data-fg-mod="${w}">${modZeile(w)}</div></div>`).join('')}</div>`;
}
const vorlesenGeht=()=>'speechSynthesis' in window&&'SpeechSynthesisUtterance' in window;

function karte(s,nr,istOffen){
 const fertig=istFertig(s),id='fg-'+s.id,echt=!!verbundenMit(s),mit=s.id.endsWith('-verbinden')?verbundenMit(s):'';
 const kopf=`<h3 class="fg-kopf"><button type="button" aria-expanded="${istOffen}" ${istOffen?`aria-controls="${id}"`:''} data-fg-auf="${s.id}"><span class="fg-nr" aria-hidden="true">${fertig?zeichen('haken'):nr}</span><span class="fg-titel"><span class="fg-unsichtbar">Schritt ${nr}: </span>${esc(s.titel)}</span>${fertig?'<span class="fg-stand">Erledigt</span>':''}</button></h3>`;
 if(!istOffen)return `<li class="fg-schritt ${fertig?'fertig':''}">${kopf}</li>`;
 return `<li class="fg-schritt offen ${fertig?'fertig':''}">${kopf}<div class="fg-inhalt" id="${id}">
  ${mit?`<p class="help-box">Verbunden mit <strong>${esc(mit)}</strong>. Hier ist alles fertig.</p>`:''}
  ${(s.text||[]).map(t=>`<p>${reich(t)}</p>`).join('')}
  ${s.achtung?`<p class="fg-achtung">${zeichen('achtung')}<span>${reich(s.achtung)}</span></p>`:''}
  ${s.knopf?`<div class="fg-los">${knopf(s.knopf,'primary',s.id[0]==='y'?'youtube':'twitch')}</div>`:''}
  ${s.pfad?pfad(s.pfad):''}
  ${(s.kopie||[]).map(k=>kopierZeile(k.was,typeof k.wert==='function'?k.wert(stand):k.wert,k.neu)).join('')}
  ${s.tun?`<ol class="fg-tun">${s.tun.map(t=>`<li><span>${reich(t)}</span></li>`).join('')}</ol>`:''}
  ${s.mod?modFelder():''}
  ${s.bild?skizze(s.bild):''}
  ${s.frage?`<fieldset class="fg-frage"><legend>${esc(s.frage)}</legend>${[['ya','Nein, dort nicht'],['yb','Ja, er steht dort']].map(([w,t])=>`<button type="button" data-fg-weg="${w}" aria-pressed="${stand.weg===w}">${t}</button>`).join('')}</fieldset>`:''}
  <p class="fg-danach">${zeichen('haken')}<span><strong>Danach:</strong> ${reich(s.danach)}</span></p>
  <div class="fg-fuss">${s.frage?'':`<label class="fg-erledigt"><input type="checkbox" data-fg-fertig="${s.id}" ${fertig?'checked':''} ${echt?'disabled':''}><span>Erledigt</span></label>`}${vorlesenGeht()?`<button type="button" class="quiet fg-vorlesen" data-fg-vorlesen="${s.id}">${zeichen('ton')}<span>Vorlesen</span></button>`:''}</div>
  <details class="fg-hilfe"><summary>Ich komme nicht weiter</summary><dl>${s.hilfe.map(([f,a])=>`<div><dt>${reich(f)}</dt><dd>${reich(a)}</dd></div>`).join('')}</dl>${window.helfer?.oeffnen?'<button type="button" class="quiet" data-fg-fragen>Etwas anderes fragen</button>':''}</details>
  ${s.umweg?'<button type="button" class="quiet" data-fg-weg="yb">Bei mir gibt es diese Seite nicht</button>':''}
 </div></li>`;
}
function liste(schritte,gruppe){
 if(offen[gruppe]===undefined||(offen[gruppe]&&!schritte.some(s=>s.id===offen[gruppe])))offen[gruppe]=(schritte.find(s=>!istFertig(s))||{}).id||'';
 return `<ol class="fg-schritte">${schritte.map((s,i)=>karte(s,i+1,offen[gruppe]===s.id)).join('')}</ol>`;
}
function balken(n,von){
 return `<div class="fg-balken" role="progressbar" aria-valuemin="0" aria-valuemax="${von}" aria-valuenow="${n}" aria-label="${n} von ${von} Schritten erledigt"><span style="width:${Math.round(n/von*100)}%"></span></div>`;
}
const punkte=l=>`<ul class="fg-punkte">${l.map(t=>`<li>${reich(t)}</li>`).join('')}</ul>`;
function danachTeil(tab){
 const d=DANACH[tab];if(!d)return '';
 return `<section class="fg-block"><h2>Gut zu wissen</h2>
 ${aufklapp('Was der Bot danach darf',`${punkte(d.darf)}<p>${reich(d.nicht)}</p>`)}
 ${aufklapp('Worauf du achten musst',punkte(tab==='youtube'&&stand.weg==='yb'?[WOECHENTLICH,...d.gut]:d.gut))}
 ${aufklapp('So nimmst du die Erlaubnis zurück',`<ol class="fg-tun">${d.zurueck.map(t=>`<li><span>${reich(t)}</span></li>`).join('')}</ol>${knopf(d.knopf,'quiet')}`)}</section>`;
}
function kopfTeil(tab,schritte){
 const n=zaehle(schritte),von=schritte.length,alles=n===von,name=TABS.find(([k])=>k===tab)[1],mit=kanal(tab);
 const bild=alles||mit?figur('jarvis','froh'):tab==='tiktok'?figur('ultron','stopp'):figur('jarvis','zeigen');
 const titel=mit?`${name} ist verbunden`:alles?'Geschafft!':n?`${n} von ${von} Schritten erledigt`:tab==='tiktok'?'TikTok selbst schützen':`So gibst du ${name} frei`;
 const text=mit?`Jarvis und Ultron dürfen in den Chat von ${mit}. Du musst hier nichts mehr machen.`:alles?(tab==='tiktok'?'Dein LIVE ist jetzt gut geschützt.':'Alle Schritte sind abgehakt. Steht auf der Seite „Verbinden“ schon „Verbunden als“ und dein Name?'):n?'Mach dort weiter, wo du aufgehört hast.':tab==='tiktok'?'Mach die Schritte am Handy, einen nach dem anderen.':'Am PC geht es am besten. Öffne dort diese Seite und leg dein Handy daneben.';
 const weiter=(alles||mit)&&tab!=='tiktok'?`<div class="button-row">${['social-verbinden','social-probe'].filter(k=>pages[k]&&pageAllowed(k)).map(k=>`<a class="knopf" href="#${k}" data-karte="${tab}">${k==='social-verbinden'?'Zur Seite „Verbinden“':'Bots ausprobieren'}</a>`).join('')}</div>`:'';
 return `<section class="fg-kopfteil fg-${tab}">${bild}<div><h2>${esc(titel)}</h2><p>${esc(text)}</p>${mit?'':balken(n,von)}${weiter}</div></section>`;
}
function inhalt(){
 const tab=stand.tab,schritte=schritteVon(tab);let oben=kopfTeil(tab,schritte),html='';
 if(tab==='tiktok')html+=`<section class="fg-warum"><p>${reich(TIKTOK_WARUM.kurz)}</p>${aufklapp('Warum du keine fremden TikTok-Bots nehmen solltest',`<p>${reich(TIKTOK_WARUM.risiko)}</p>${punkte(TIKTOK_WARUM.punkte)}`)}<p>${reich(TIKTOK_WARUM.schluss)}</p></section>`;
 else if(!kanal(tab)&&zaehle(schritte)<schritte.length)oben+=`<p class="fg-achtung">${zeichen('achtung')}<span>Mach das nicht, während du live bist. Sonst sieht man deine Handynummer oder geheime Codes im Stream.</span></p>`;
 if(tab==='youtube'&&stand.weg==='yb'&&!kanal(tab))html+=`<div class="help-box fg-weg"><span>Du gehst den längeren Weg. Damit musst du alle 7 Tage neu verbinden. Das ist dann nur der letzte Schritt.</span><button type="button" class="textknopf" data-fg-weg="ya">Doch den kurzen Weg nehmen</button></div>`;
 html+=kanal(tab)?aufklapp('Die Schritte noch einmal ansehen',liste(schritte,tab),{offen:offen.alteSchritte||false,klasse:'fg-alt',attr:'data-fg-alt'}):liste(schritte,tab);
 if(tab==='twitch'){
  const n=zaehle(TWITCH_NAMEN),von=TWITCH_NAMEN.length;
  html+=`<section class="fg-block"><h2>Eigene Namen für Jarvis und Ultron</h2><p>Das ist freiwillig. Du kannst es auch später machen.</p>
  <div class="fg-vergleich"><div><span>Ohne eigene Konten</span><p class="fg-chat"><b>DeinKanal</b> Jarvis: Hallo Max!</p></div><div><span>Mit eigenen Konten</span><p class="fg-chat"><b class="fg-chat-jarvis">jarvis_deinkanal</b> Hallo Max!</p></div></div>
  ${aufklapp('Eigene Konten anlegen',liste(TWITCH_NAMEN,'namen'),{offen:offen.namenOffen??(n>0&&n<von),rechts:n===von?'Erledigt':n?`${n} von ${von} erledigt`:`${von} Schritte`,attr:'data-fg-namen'})}</section>`;
 }
 let unten=danachTeil(tab);
 if(schritte.some(s=>stand.fertig[s.id]))unten+='<p class="fg-ende"><button type="button" class="textknopf" data-fg-neu>Alle Haken hier löschen</button></p>';
 return `<div class="fg-raster"><div class="fg-oben">${oben}</div><div class="fg-haupt">${html}</div><div class="fg-unten">${unten}</div></div>`;
}
function tabLeiste(){
 return TABS.map(([k,l])=>{const s=schritteVon(k),n=zaehle(s),an=k===stand.tab;return `<button type="button" role="tab" id="fg-tab-${k}" aria-controls="fg-seite" aria-selected="${an}" tabindex="${an?0:-1}" data-fg-tab="${k}"><span>${l}</span><small>${kanal(k)||n===s.length?'fertig':`${n} von ${s.length}`}</small></button>`;}).join('');
}

/* --- Zeichnen und Bedienen ------------------------------------------------------- */
const ruhig=()=>matchMedia('(prefers-reduced-motion:reduce)').matches||document.documentElement.dataset.reducedMotion==='true';
function zeichne(fokus){
 const wurzel=$('.fg',$('#content'));if(!wurzel)return;
 $('.fg-tabs',wurzel).innerHTML=tabLeiste();
 const seite=$('#fg-seite',wurzel);seite.setAttribute('aria-labelledby','fg-tab-'+stand.tab);seite.innerHTML=inhalt();
 const ziel=fokus&&$(fokus,wurzel);if(ziel){ziel.focus({preventScroll:true});zeige(ziel);}
}
/* Nur rollen, wenn der Anfang vom Schritt nicht gut zu sehen ist. */
function zeige(el){
 const block=el.closest('.fg-schritt')||el,r=block.getBoundingClientRect();
 if(r.top<70||r.top>innerHeight*.5)block.scrollIntoView({block:'start',behavior:ruhig()?'auto':'smooth'});
}
const gruppeVon=id=>id.startsWith('tn-')?'namen':stand.tab;
const listeVon=gruppe=>gruppe==='namen'?TWITCH_NAMEN:schritteVon(gruppe);
function abhaken(id,an){
 const gruppe=gruppeVon(id),schritte=listeVon(gruppe),i=schritte.findIndex(s=>s.id===id);
 if(an)stand.fertig[id]=true;else delete stand.fertig[id];
 merke();schweig();
 if(!an){zeichne(`[data-fg-fertig="${id}"]`);return;}
 // Weiter mit dem nächsten offenen Schritt, sonst mit dem ersten, der noch fehlt.
 const naechster=schritte.slice(i+1).find(s=>!istFertig(s))||schritte.find(s=>!istFertig(s));
 offen[gruppe]=naechster?naechster.id:'';if(gruppe==='namen')offen.namenOffen=true;
 zeichne(naechster?`[data-fg-auf="${naechster.id}"]`:`[data-fg-auf="${id}"]`);
 if(naechster)return;
 if(gruppe!=='namen')scrollTo({top:0,behavior:ruhig()?'auto':'smooth'});
 toast(gruppe==='namen'?'Fertig. Jarvis und Ultron haben jetzt eigene Namen.':'Geschafft! Alle Schritte sind erledigt.');
}
async function kopiere(text,button){
 let ok=false;
 try{if(navigator.clipboard?.writeText&&isSecureContext){await navigator.clipboard.writeText(text);ok=true;}}catch(e){/* Dann der alte Weg. */}
 if(!ok){
  const t=document.createElement('textarea');t.value=text;t.setAttribute('readonly','');t.className='fg-unsichtbar';document.body.append(t);t.select();
  try{ok=document.execCommand('copy');}catch(e){ok=false;}t.remove();button.focus({preventScroll:true});
 }
 if(!ok){
  const code=button.closest('.fg-kopie')?.querySelector('code');if(code)getSelection().selectAllChildren(code);
  toast('Das ging nicht von selbst. Der Text ist jetzt markiert. Kopier ihn bitte selbst.',true);return;
 }
 const s=button.querySelector('span');button.classList.add('kopiert');s.textContent='Kopiert';toast('Kopiert. Jetzt kannst du es drüben einfügen.');
 setTimeout(()=>{button.classList.remove('kopiert');s.textContent='Kopieren';},2500);
}
function schweig(){
 if(spricht){spricht=null;speechSynthesis.cancel();}
 $$('.fg-vorlesen.an').forEach(b=>{b.classList.remove('an');b.innerHTML=zeichen('ton')+'<span>Vorlesen</span>';});
}
function liesVor(id,button){
 if(spricht===id){schweig();return;}
 schweig();const schritte=listeVon(gruppeVon(id)),i=schritte.findIndex(s=>s.id===id),s=schritte[i];if(!s)return;
 const saetze=[`Schritt ${i+1}. ${s.titel}.`,...(s.text||[]),s.achtung&&'Achtung. '+s.achtung,s.knopf&&`Klick zuerst auf den Knopf: ${s.knopf[0]}.`,...(s.tun||[]),s.frage,'Danach: '+s.danach].filter(Boolean).map(schlicht);
 spricht=id;button.classList.add('an');button.innerHTML=zeichen('stopp')+'<span>Stopp</span>';
 const stimme=speechSynthesis.getVoices().find(v=>/^de/i.test(v.lang));
 saetze.forEach((t,n)=>{const u=new SpeechSynthesisUtterance(t);u.lang='de-DE';u.rate=.95;if(stimme)u.voice=stimme;u.onend=()=>{if(n===saetze.length-1&&spricht===id)schweig();};u.onerror=()=>{if(spricht===id)schweig();};speechSynthesis.speak(u);});
}
function waehle(tab){schweig();stand.tab=tab;merke();zeichne();$(`#fg-tab-${tab}`)?.focus({preventScroll:true});}
function waehleWeg(weg){
 stand.weg=weg;stand.fertig['yt-art']=true;merke();schweig();offen.youtube=undefined;zeichne();
 const z=$(`[data-fg-auf="${offen.youtube}"]`);if(z){z.focus({preventScroll:true});zeige(z);}
 toast(weg==='ya'?'Gut. Du gehst den kurzen Weg.':'Gut. Du siehst jetzt die Schritte für den längeren Weg.');
}
async function hakenLoeschen(){
 const tab=stand.tab,name=TABS.find(([k])=>k===tab)[1];
 if(!await ask('Haken löschen',`Sollen alle Haken bei ${name} weg? Deine Verbindung bleibt bestehen.`,'Haken löschen'))return;
 const weg=tab==='youtube'?[...YT_START,...YT_NORMAL,...YT_LANG]:tab==='twitch'?[...TWITCH,...TWITCH_NAMEN]:TIKTOK;
 for(const s of weg)delete stand.fertig[s.id];if(tab==='youtube')stand.weg='';
 offen={};merke();zeichne();scrollTo(0,0);
}
function klick(e){
 const b=e.target.closest('button');if(!b)return;const d=b.dataset;
 if(d.fgTab)waehle(d.fgTab);
 else if(d.fgAuf){const g=gruppeVon(d.fgAuf);offen[g]=offen[g]===d.fgAuf?'':d.fgAuf;if(g==='namen')offen.namenOffen=true;schweig();zeichne(`[data-fg-auf="${d.fgAuf}"]`);}
 else if('fgKopie' in d)kopiere(d.fgKopie,b);
 else if('fgNeuername' in d){stand.appName=neuerName();merke();zeichne('[data-fg-neuername]');toast('Hier ist ein neuer Name. Kopier ihn jetzt.');}
 else if(d.fgWeg)waehleWeg(d.fgWeg);
 else if(d.fgVorlesen)liesVor(d.fgVorlesen,b);
 else if('fgFragen' in d)window.helfer?.oeffnen?.();
 else if('fgNeu' in d)hakenLoeschen();
}
function tasten(e){
 if(!e.target.matches('[role=tab]'))return;
 const i=TABS.findIndex(([k])=>k===stand.tab),n={ArrowRight:i+1,ArrowLeft:i-1,Home:0,End:TABS.length-1}[e.key];if(n===undefined)return;
 e.preventDefault();waehle(TABS[(n+TABS.length)%TABS.length][0]);
}
async function seite(){
 lade();const social=can('social.view')?await sozialLaden():null;if(page!=='freigaben')return;
 verbunden={};for(const c of social?.connections||[])if(c.status==='verbunden')verbunden[c.slot]=c.account_name||'deinem Kanal';
 // Ohne eigene Auswahl zuerst das zeigen, was noch fehlt.
 if(!stand.tab)stand.tab=kanal('twitch')&&!kanal('youtube')?'youtube':'twitch';
 $('#content').innerHTML='<div class="fg"><div class="fg-tabs" role="tablist" aria-label="Plattform"></div><div id="fg-seite" role="tabpanel"></div></div>';
 const wurzel=$('.fg',$('#content'));zeichne();
 wurzel.addEventListener('click',klick);wurzel.addEventListener('keydown',tasten);
 wurzel.addEventListener('change',e=>{const id=e.target.dataset?.fgFertig;if(id)abhaken(id,e.target.checked);});
 wurzel.addEventListener('input',e=>{const w=e.target.dataset?.fgName;if(!w)return;stand.namen[w]=e.target.value;merke();$(`[data-fg-mod="${w}"]`,wurzel).innerHTML=modZeile(w);});
 wurzel.addEventListener('toggle',e=>{if(e.target.matches?.('[data-fg-namen]'))offen.namenOffen=e.target.open;else if(e.target.matches?.('[data-fg-alt]'))offen.alteSchritte=e.target.open;},true);
}
document.addEventListener('seite',e=>{if(e.detail!=='freigaben')schweig();});
/* Knöpfe auf anderen Seiten sagen mit data-freigabe="tiktok", welcher Reiter aufgehen soll. */
document.addEventListener('click',e=>{const k=e.target.closest('[data-freigabe]')?.dataset.freigabe;if(TABS.some(([t])=>t===k)){lade();stand.tab=k;merke();}},true);

registerPage('freigaben',{bereich:'allgemein',label:'Freigaben',text:'Schritt für Schritt: So dürfen die Bots in deinen Chat.',icon:'<circle cx="8" cy="15" r="4.5"/><path d="M11.3 11.7 20 3m-4 4 3 3m-5.5-.5 2 2"/>',recht:['social.view','social.connect'],render:()=>seite()});
/* Für andere Seiten und den Helfer: freigaben.oeffnen('youtube') */
window.freigaben={oeffnen(tab){lade();if(TABS.some(([k])=>k===tab)){stand.tab=tab;merke();}geheZu('freigaben');},daten:{TWITCH,TWITCH_NAMEN,YT_START,YT_NORMAL,YT_LANG,TIKTOK,DANACH,TIKTOK_WARUM,WOECHENTLICH}};
})();
