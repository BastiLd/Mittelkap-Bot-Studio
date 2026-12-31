/* Seite „Freigaben“: oben Jarvis oder Ultron, darunter Twitch, YouTube und TikTok, darin Schritt für Schritt.
   Texte: [[Knopf]] = steht genau so auf der anderen Seite, **wichtig** = fett.
   Stand der Beschriftungen: 30.12.2026, gelesen in den offiziellen Hilfeseiten.
   Dieselben Texte stehen in Allgemein/FREIGABEN.md. Wer hier etwas ändert, ändert es dort mit. */
(function(){
'use strict';

/* --- Wer macht was ---------------------------------------------------------------- */
const BOTS={
 jarvis:{name:'Jarvis',kurz:'hilft im Chat',satz:'Jarvis hilft dir und deinen Zuschauern im Chat.',
  kann:[['blase','Er antwortet auf Befehle, zum Beispiel auf !discord.'],['kette','Er schickt deine Links in den Chat.'],['geschenk','Er macht Gewinnspiele.'],['glocke','Er sagt Bescheid, zum Beispiel wenn eine Pause vorbei ist.']],
  ohne:'Jarvis schickt dort keine Links und macht keine Gewinnspiele. Deine Befehle und deine automatischen Nachrichten übernimmt Ultron.',probe:'Hallo Max!'},
 ultron:{name:'Ultron',kurz:'beschützt den Chat',satz:'Ultron passt auf, dass es im Chat friedlich bleibt.',
  kann:[['schild','Er schützt deinen Chat vor Spam und bösen Wörtern.'],['uhr','Er gibt Leuten eine Pause, wenn sie stören.'],['eimer','Er entfernt schlimme Nachrichten.'],['sperre','Er sperrt jemanden, wenn du das willst.']],
  ohne:'Ultron entfernt dort nichts und gibt keine Pausen. Spam und böse Wörter bleiben dann stehen.',probe:'Max hat jetzt 5 Minuten Pause.'}
};
const WER=['jarvis','ultron'],anderer=w=>w==='jarvis'?'ultron':'jarvis';

/* --- Inhalte ---------------------------------------------------------------------- */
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
 {id:'tw-konsole',titel:'Die Entwickler-Seite von Twitch öffnen',text:['Dort meldest du Jarvis und Ultron an. Eine Anmeldung reicht für beide. Das kostet nichts.','Die Seite ist meistens auf Englisch. Du brauchst nur ein paar Knöpfe.'],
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
 {id:'tw-adresse',titel:'Die Adresse eintragen',text:['Wir benutzen diese Adresse nie. Twitch will nur, dass dort etwas steht.'],
  kopie:[{was:'Adresse',wert:'http://localhost:3000'}],
  tun:['Klick hier auf [[Kopieren]].','Füg die Adresse bei Twitch in das Feld [[OAuth Redirect URLs]] ein.','Klick daneben auf [[Add]].'],
  bild:formular(1),danach:'Die Adresse steht jetzt fest im Formular.',
  hilfe:[['Ich sehe kein [[Add]].','Dann lass die Adresse im Feld stehen und mach weiter.'],
   ['Jetzt ist da noch ein leeres Adress-Feld.','Lösch das leere Feld wieder weg. Sonst speichert Twitch am Ende vielleicht nicht.'],
   ['Twitch sagt, die Adresse stimmt nicht.','Kopier sie noch einmal von hier. Vorne steht [[http]] ohne s. Hinter der letzten 0 darf nichts mehr kommen.']]},
 {id:'tw-kategorie',titel:'Eine Kategorie wählen',
  tun:['Klick auf das Feld [[Category]].','Wähl [[Chat Bot]].'],
  bild:formular(2),danach:'Im Feld steht [[Chat Bot]].',
  hilfe:[['[[Chat Bot]] steht nicht in der Liste.','Nimm irgendeine andere Kategorie. Für uns ist das egal.'],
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
 {id:'tw-id',titel:'Die Client ID kopieren',text:['Die Client ID ist wie eine Ausweis-Nummer für deine Bots. Sie ist nicht geheim.'],
  tun:['Such in der Liste deinen neuen Namen.','Klick daneben auf [[Manage]].','Scroll nach unten zu [[Client ID]].','Kopier die lange Reihe aus Buchstaben und Zahlen.'],
  bild:{titel:'Die Seite von deiner App',zeilen:[['Name','Jarvis Ultron Chat 4821'],['Client Type','Public'],['Client ID','a1b2c3d4e5f6g7h8i9…']],an:2},
  danach:'Du hast die Client ID kopiert. Mach gleich mit dem nächsten Schritt weiter.',
  hilfe:[['Ich finde [[Manage]] nicht.','Klick oben auf [[Applications]]. Der Knopf steht in der Zeile mit deinem Namen. Er kann auch „Verwalten“ heißen.'],
   ['Ich soll irgendwo ein „Secret“ eintragen.','Das brauchst du bei Twitch nicht. Lass das Feld leer.'],
   ['Ich sehe einen Knopf [[New Secret]].','Dann ist deine App nicht [[Public]]. Leg eine neue an. Fang dafür noch einmal bei Schritt 3 an.']]},
 {id:'tw-verbinden',titel:'Deinen Kanal verbinden',text:['Jetzt geht es auf unserer eigenen Seite weiter.','Du verbindest nur deinen Kanal. Danach dürfen Jarvis und Ultron in deinen Chat. Jarvis darf damit auch nachsehen, ob du live bist, und es in deinem Discord melden.'],
  knopf:['Zur Seite „Verbinden“','#social-verbinden'],
  tun:['Auf unserer Seite gibt es einen Kasten „Twitch“. Füg dort die Client ID in das Feld „Client-ID“ ein. Klick auf [[Eintragen]].','Klick auf [[Mit Twitch verbinden]].','Du bekommst einen Code. Klick auf [[Twitch öffnen]].','Schau, ob bei Twitch derselbe Code steht. Bestätige ihn.','Twitch zeigt dir, was die Bots dürfen. Klick auf [[Autorisieren]]. Der Knopf kann auch etwas anders heißen.'],
  danach:'Twitch zeigt dir nur eine Seite mit Verbindungen und kein „Geschafft“. Das ist richtig so. Auf unserer Seite steht dann „Verbunden als“ und dein Name.',
  hilfe:[['Der Code ist abgelaufen.','Das macht nichts. Klick auf unserer Seite auf [[Neuen Code holen]].'],
   ['Es ist das falsche Konto verbunden.','Klick auf unserer Seite auf [[Trennen]]. Melde dich bei Twitch mit deinem Streamer-Konto an. Verbinde dann neu.'],BOT_AUS]}
];

/* Manchmal arbeiten zwei Leute zusammen: Einer trägt die Zugangsdaten ein, der andere verbindet seinen Kanal.
   Jeder sieht dann nur seinen Teil. Diese zwei Schritte gibt es nur dafür. */
const TW_WERTE={id:'tw-werte',titel:'Die Client ID bei uns eintragen',text:['Jetzt geht es auf unserer eigenen Seite weiter.'],
  knopf:['Zur Seite „Verbinden“','#social-verbinden'],
  tun:['Such auf unserer Seite den Kasten „Twitch“. Füg dort die Client ID in das Feld „Client-ID“ ein.','Klick auf [[Eintragen]].'],
  danach:'Unsere Seite sagt „Eingetragen“.',
  hilfe:[['Unsere Seite zeigt einen Fehler.','Meistens fehlt ein Zeichen. Kopier die Client ID bei Twitch noch einmal und füg sie neu ein.'],
   ['Ich habe jetzt etwas anderes kopiert.','Das macht nichts. Geh zurück zum Schritt davor und kopier die Client ID noch einmal.']]};
const ytNurVerbinden=chef=>{const s=ytCode('ya');return {...s,
  tun:[...s.tun.slice(0,3),'Wähl dein Google-Konto. Fragt Google nach einem Kanal, nimm den, auf dem du streamst.',`Warnt Google, dass es die App nicht geprüft hat? Das ist hier normal, denn ${chef} hat sie selbst angemeldet. Klick auf [[Weiter]].`,...s.tun.slice(-1)],
  hilfe:[['Google sagt, dass ich nicht darf.',`Schau zuerst, ob es das richtige Google-Konto ist. Stimmt es, dann sag ${chef} Bescheid. Google muss deine E-Mail-Adresse vorher kennen.`],...s.hilfe.slice(1)]};};

/* Eigenes Twitch-Konto für einen Bot. Diese Schritte gelten nur für ihn und sind freiwillig. */
const eigenerName=wer=>{const n=BOTS[wer].name,a=BOTS[anderer(wer)].name,k=wer==='jarvis'?'tj':'tu';return [
 {id:k+'-mail',titel:`Eine E-Mail-Adresse für ${n} bereitlegen`,text:['Nimm nicht deine eigene.','Der Grund: Sperrt Twitch einmal ein Konto, sperrt es auch alle anderen Konten mit derselben E-Mail-Adresse oder Handynummer. So bleibt dein Kanal sicher.'],
  knopf:['Neue Adresse bei Gmail anlegen','https://accounts.google.com/signup'],
  tun:['Klick auf den Knopf hier oben.','Mach, was Google dir zeigt.','Schreib dir die neue Adresse und das Passwort auf.'],
  danach:`Du hast eine Adresse nur für ${n} und kannst dort Mails lesen.`,
  hilfe:[['Ich habe schon eine freie Adresse.','Gut. Dann nimm die. Es darf nur kein anderes Twitch-Konto daran hängen.'],
   [`Kann ich die Adresse von ${a} nehmen?`,`Twitch erlaubt das. Wird aber ${a} gesperrt, ist ${n} dann auch gesperrt.`],
   ['Google will eine Handynummer.',`Die ist nur für Google. Beim Twitch-Konto von ${n} trägst du deine Nummer besser nicht ein.`]]},
 {id:k+'-konto',titel:`Ein Twitch-Konto für ${n} anlegen`,text:['Das machst du in einem privaten Fenster. So bleibst du im normalen Fenster mit deinem eigenen Konto angemeldet.'],
  kopie:[{was:'Adresse von Twitch',wert:'https://www.twitch.tv'}],
  tun:['Ist noch ein privates Fenster offen? Schließ es zuerst.','Öffne ein neues privates Fenster. In Chrome und Edge: [[Strg]] + [[Umschalt]] + [[N]]. In Firefox: [[Strg]] + [[Umschalt]] + [[P]].','Füg dort oben die Adresse von Twitch ein und drück die [[Eingabetaste]].','Klick auf [[Registrieren]].',`Denk dir einen Namen aus, zum Beispiel „${wer}_“ und dann deinen Kanalnamen. Er darf 4 bis 25 Zeichen haben.`,`Nimm die E-Mail-Adresse für ${n}.`,'Twitch schickt 6 Zahlen per Mail. Tipp sie in den nächsten 5 Minuten ein.'],
  danach:`Im privaten Fenster bist du jetzt als ${n} angemeldet. Lass es offen.`,
  hilfe:[['Der Name ist schon weg.','Häng noch etwas an, zum Beispiel „bot“ oder eine Zahl.'],
   ['Es kommt keine Mail.','Schau im Spam-Ordner nach. Warte 5 Minuten. Prüf, ob du die Adresse richtig geschrieben hast.'],
   [`Twitch zeigt mein eigenes Konto oder das von ${a}.`,'Dann war noch ein privates Fenster offen, oder es ist gar kein privates. Schließ alle und öffne ein neues. Private Fenster sind meistens dunkel und haben oben ein eigenes Zeichen.']]},
 {id:k+'-verbinden',titel:`Das Konto von ${n} verbinden`,text:['Jetzt geht es auf unserer eigenen Seite weiter.'],
  knopf:['Zur Seite „Verbinden“','#social-verbinden'],
  tun:[`Klick oben auf [[${n}]] und dann auf [[${n} soll mit eigenem Namen schreiben]].`,`Klick auf [[Konto für ${n} verbinden]].`,'Du bekommst einen Code. Klick mit der **rechten** Maustaste auf [[Twitch öffnen]] und kopier den Link.','Füg den Link im privaten Fenster oben ein und drück die [[Eingabetaste]].','Prüf den Code und klick auf [[Autorisieren]].'],
  danach:`Auf unserer Seite steht „Verbunden als“ und der Name vom ${n}-Konto.`,
  hilfe:[['Da steht jetzt mein eigener Name.','Dann war der Link im normalen Fenster offen. Klick auf [[Trennen]] und mach es noch einmal im privaten Fenster.'],
   ['Das private Fenster ist schon zu.',`Mach ein neues auf und melde dich dort bei Twitch als ${n} an.`],BOT_AUS]},
 {id:k+'-mod',titel:`${n} zum Moderator machen`,text:[wer==='jarvis'?'Als Moderator darf Jarvis Links schreiben, ohne dass Twitch sie aufhält.':'Als Moderator darf Ultron selbst Pausen geben und Nachrichten entfernen. Sonst macht das dein eigener Kanal für ihn.'],
  mod:wer,knopf:['Deinen Chat öffnen','https://dashboard.twitch.tv/stream-manager'],
  tun:[`Schreib hier unten den Namen vom ${n}-Konto hinein.`,'Kopier den fertigen Befehl. Füg ihn in deinen eigenen Twitch-Chat ein und drück die [[Eingabetaste]].'],
  danach:`Schreib [[/mods]] in deinen Chat. Dann zeigt Twitch dir alle Moderatoren. Der Name von ${n} ist dabei.`,
  hilfe:[['Twitch sagt, das geht nicht.','Vielleicht ist das Konto schon VIP. Schreib zuerst [[/unvip]] und den Namen. Danach geht [[/mod]].'],
   ['Ich finde meinen Chat nicht.','Es geht auch so: Öffne dein Creator-Dashboard. Klick auf [[Community]], dann auf [[Rollenverwaltung]] und auf [[Hinzufügen]].'],
   ['Twitch kennt den Namen nicht.','Schreib den Namen genau so wie beim Anlegen. Leerzeichen gibt es in Twitch-Namen nicht.']]}
];};
const NAMEN={jarvis:eigenerName('jarvis'),ultron:eigenerName('ultron')};
/* Auf YouTube ist ein eigenes Konto nicht nötig. Wer es trotzdem will, liest hier, wann es geht. */
const YT_NAME={kurz:n=>`Das ist auf YouTube nicht nötig. ${n} schreibt dort über deinen Kanal, und davor steht „${n}:“.`,
 geht_nicht:n=>`Auf dem kurzen Weg geht das nicht. Google lässt dort nur dein eigenes Konto verbinden. ${n} schreibt darum immer über deinen Kanal.`,
 geht:'Das geht, macht aber mehr Arbeit:',
 tun:n=>[`Leg ein eigenes Google-Konto für ${n} an. Es braucht auch einen eigenen YouTube-Kanal.`,'Trag die E-Mail-Adresse von diesem Konto bei den Testnutzern ein. Das geht so wie bei deiner eigenen.',`Klick auf unserer Seite „Verbinden“ oben auf [[${n}]] und dann auf [[${n} soll mit eigenem Namen schreiben]].`,`Klick auf [[Konto für ${n} verbinden]] und melde dich mit dem neuen Konto an.`,'Auch dieses Konto musst du alle 7 Tage neu verbinden.']};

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
const ytClient=weg=>({id:weg+'-client',titel:'Den Zugang für die Bots machen',text:['Google nennt so einen Zugang [[Client]]. Einer reicht für beide.'],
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
const ytCode=weg=>({id:weg+'-verbinden',titel:'Deinen Kanal verbinden',text:['Google fragt gleich, ob die App dein YouTube-Konto verwalten darf. Das ist die richtige Frage.','Du verbindest nur deinen Kanal. Danach dürfen Jarvis und Ultron in deinen Chat. Jarvis darf damit auch nachsehen, ob du live bist, und es in deinem Discord melden.'],
  knopf:['Zur Seite „Verbinden“','#social-verbinden'],
  tun:['Klick auf [[Mit YouTube verbinden]].','Du bekommst einen Code. Klick auf [[Code kopieren]] und dann auf [[YouTube öffnen]].','Füg den Code dort ein. Tippst du ihn ab, dann achte auf große und kleine Buchstaben.',
   weg==='ya'?'Wähl das Google-Konto mit deinem Kanal.':'Wähl dein Google-Konto. Fragt Google nach einem Kanal, nimm den, auf dem du streamst.',
   ...(weg==='yb'?['Google warnt, dass es die App nicht geprüft hat. Das stimmt, denn die App hast du selbst angemeldet. Klick auf [[Weiter]].']:[]),'Klick auf [[Zulassen]] oder [[Weiter]]. Der Knopf kann auch etwas anders heißen.'],
  danach:'Google sagt, dass es geklappt hat. Auf unserer Seite steht „Verbunden als“ und der Name von deinem Kanal.',
  hilfe:[weg==='ya'?['Google sagt, dass ich nicht darf.','Vielleicht steht da auch „client_user_mismatch“. Dann bist du im falschen Google-Konto. Nimm das Konto, mit dem du das Projekt angelegt hast.']:['Google sagt, dass ich nicht darf.','Dann fehlt deine E-Mail-Adresse bei den Testnutzern. Mach den Schritt „Dich selbst als Testnutzer eintragen“ noch einmal.'],
   ['Der Code ist falsch oder abgelaufen.','Hol dir auf unserer Seite einen neuen Code. Kopier ihn, statt ihn abzutippen.'],BOT_AUS]});
const YT_NORMAL=[
 {id:'ya-projekt',titel:'Ein Google-Projekt anlegen',text:['Das Projekt ist wie ein Ordner für deine Bots. Eins reicht für Jarvis und Ultron. Es kostet nichts. Du brauchst keine Kreditkarte.'],
  achtung:'Schau zuerst oben rechts: Ist dein Kanal-Konto angemeldet? Nur dieses Konto darf die Bots später verbinden. Das lässt sich nicht mehr ändern.',
  knopf:['Google-Projekt anlegen','https://console.cloud.google.com/auth/overview/personal'],
  tun:[LAND,'Bei [[Personal mode project]] steht schon ein Name. Lass ihn so.','Wähl bei [[Application type]] die [[Desktop app]].','Setz den Haken bei den [[Terms of Service]]. Das sind die Nutzungsbedingungen.','Klick auf [[Continue]]. Auf Deutsch: [[Weiter]].','Ein Fenster zeigt [[OAuth client created]]. Mach es zu. Diese Daten brauchst du nicht.'],
  danach:`Oben auf der Seite steht der Name von deinem Projekt, meistens [[${PROJEKT.ya}]].`,umweg:true,
  hilfe:[['Die Seite will zuerst den Handy-Code.','Mach Schritt 4 fertig und lade die Seite danach neu.'],TESTZEIT,
   ['Die Seite sieht ganz anders aus oder geht nicht auf.','Dann bietet Google dir den kurzen Weg nicht an. Klick hier auf „Bei mir gibt es diese Seite nicht“. Dann siehst du den anderen Weg.']]},
 ytApi('ya'),ytClient('ya'),ytWerte('ya'),ytCode('ya')
];
const YT_LANG=[
 {id:'yb-projekt',titel:'Ein Google-Projekt anlegen',text:['Das Projekt ist wie ein Ordner für deine Bots. Eins reicht für Jarvis und Ultron. Es kostet nichts. Du brauchst keine Kreditkarte.'],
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
 {id:'yb-test',titel:'Dich selbst als Testnutzer eintragen',text:['Nur Leute aus dieser Liste dürfen die Bots verbinden.'],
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
  nicht:'Dein Passwort sehen sie nie. An dein Geld kommen sie nicht. Und sie können deinen Stream nicht starten oder beenden.',
  gut:['Der Chat-Bot muss mindestens einmal im Monat laufen. Sonst musst du neu verbinden.','Wenn du dein Twitch-Passwort änderst, musst du auch neu verbinden.'],
  zurueck:['Klick auf unserer Seite „Verbinden“ auf [[Trennen]].','Öffne die Verbindungen bei Twitch.','Such den Namen von deiner App, zum Beispiel „Jarvis Ultron Chat“ mit Zahlen.','Klick daneben auf [[Trennen]]. Der Knopf kann auch etwas anders heißen.','Hatten Jarvis und Ultron eigene Konten? Schreib [[/unmod]] und den Namen in deinen Chat.'],
  knopf:['Verbindungen bei Twitch öffnen','https://www.twitch.tv/settings/connections']},
 youtube:{darf:['Den Live-Chat lesen und dort schreiben.','Leute pausieren oder sperren und eine Sperre wieder aufheben.','Einzelne Nachrichten löschen.','Sehen, ob du live bist.'],
  nicht:'Google hat dafür nur eine große Erlaubnis. Damit könnte man auch Videos ändern. Jarvis und Ultron machen das nicht. Sie benutzen nur den Live-Chat. Dein Passwort sehen sie nie.',
  gut:['YouTube erlaubt jeden Tag nur eine bestimmte Menge an Abfragen. Für 6 Stunden Stream am Tag reicht sie. Ist sie weg, machen Jarvis und Ultron Pause bis etwa 9 Uhr morgens.','Gibt Ultron jemandem auf YouTube eine Pause, kann man sie nicht früher beenden. Sie läuft von allein ab.'],
  zurueck:['Klick auf unserer Seite „Verbinden“ auf [[Trennen]].','Öffne die verknüpften Apps bei Google.','Klick auf den Namen von deiner App oder deinem Projekt.','Klick auf [[Zugriff entfernen]] und dann auf [[Bestätigen]].'],
  knopf:['Verknüpfte Apps bei Google öffnen','https://myaccount.google.com/linkedapps']}
};
const NUR_EINER='Soll nur einer von beiden aufhören? Dann musst du nichts trennen. Schalte ihn oben auf dieser Seite aus.';
const WOECHENTLICH='Auf diesem Weg musst du alle 7 Tage neu verbinden. Google will das so. Du machst dafür nur den letzten Schritt noch einmal.';
const TIKTOK_WARUM={
 kurz:'TikTok hat keinen offiziellen Weg, mit dem ein Bot im LIVE-Chat lesen, schreiben oder Leute stumm schalten darf. Das liegt nicht an dir und nicht an dieser Webseite.',
 risiko:'Im Internet gibt es Programme, die es trotzdem versuchen. Davon raten wir ab:',
 punkte:['TikTok verbietet in seinen Nutzungsbedingungen, Inhalte mit fremden Programmen auszulesen.','Wer öfter gegen die Regeln verstößt, kann gesperrt werden.','Macht ein fremdes Programm in deinem LIVE Probleme, bist du dafür verantwortlich. TikTok kann dir LIVE dann einschränken.','Manche Programme wollen deine TikTok-Anmeldung, zum Beispiel ein „Cookie“ oder eine „Session-ID“. Gib das nie her. Wer das hat, kommt in dein Konto.'],
 schluss:'TikTok hat gute eigene Werkzeuge gegen Spam und böse Wörter. Hier stellst du sie ein.'
};
const TABS=[['twitch','Twitch'],['youtube','YouTube'],['tiktok','TikTok']];
const plattform=k=>TABS.find(([t])=>t===k)[1];

/* --- Was schon erledigt ist (nur in diesem Browser) -------------------------------- */
const schluessel=()=>'freigaben:'+(currentUser?.username||'gast');
const neuerName=()=>'Jarvis Ultron Chat '+(1000+Math.floor(Math.random()*9000));
/* stand: Auswahl und Haken. verbunden, eingetragen und bots kommen vom Server.
   In verbunden steht der Name vom Konto oder true, wenn man den Namen mit seinem Zugang nicht sehen darf. */
let stand=null,standVon='',verbunden={},eingetragen={},bots=null,offen={},spricht=null;
const objekt=v=>v&&typeof v==='object'&&!Array.isArray(v)?v:{};
/* Früher galten die Schritte für eigene Namen für beide zusammen. Heute hat jeder Bot seine eigenen. */
const FRUEHER={'tn-mail':['tj-mail','tu-mail'],'tn-konto':['tj-konto'],'tn-verbinden':['tj-verbinden'],'tn-ultron':['tu-konto','tu-verbinden'],'tn-mod':['tj-mod','tu-mod']};
const nurEiner=id=>/^t[ju]-/.test(id);
function lade(){
 if(stand&&standVon===schluessel())return stand;
 let alt={};try{alt=objekt(JSON.parse(localStorage.getItem(schluessel())||'{}'));}catch(e){/* Privater Modus */}
 const fertig={...objekt(alt.fertig)},wo={...objekt(alt.wo)};
 for(const [k,neu] of Object.entries(FRUEHER))if(fertig[k]){neu.forEach(n=>{fertig[n]=true;});delete fertig[k];}
 for(const id of Object.keys(fertig))if(!nurEiner(id)&&!WER.includes(wo[id]))wo[id]='jarvis';
 standVon=schluessel();offen={};
 stand={bot:WER.includes(alt.bot)?alt.bot:'jarvis',tab:TABS.some(([k])=>k===alt.tab)?alt.tab:'',weg:['ya','yb'].includes(alt.weg)?alt.weg:'',fertig,wo,appName:typeof alt.appName==='string'&&alt.appName?alt.appName.slice(0,60):neuerName(),namen:{jarvis:String(alt.namen?.jarvis||''),ultron:String(alt.namen?.ultron||'')}};
 merke();return stand;
}
function merke(){try{localStorage.setItem(schluessel(),JSON.stringify(stand));}catch(e){/* Dann gilt es nur bis zum Neuladen. */}}
/* --- Wer was darf: Zugangsdaten eintragen und einen Kanal verbinden sind zwei verschiedene Rechte ------------------ */
/* Der Name kommt vom Server, wenn operator-live.js ihn hergibt. Das Hauptkonto heißt sonst immer so. */
const chef=()=>{const n=window.operatorLive?.besitzer;return typeof n==='function'&&n()||'Basti';};
const darfVerbinden=tab=>can('social.verbinden.'+tab),darfEintragen=()=>can('social.zugang');
const nurSchauen=()=>!darfEintragen()&&!darfVerbinden('twitch')&&!darfVerbinden('youtube');
function meinTeil(tab,alle){
 const verbindet=darfVerbinden(tab);
 if(darfEintragen())return verbindet?alle:[...alle.filter(s=>!letzter(s)),...(tab==='twitch'?[TW_WERTE]:[])];
 return verbindet?alle.filter(s=>/-(konto|live|verbinden)$/.test(s.id)).map(s=>!letzter(s)?s:tab==='twitch'?{...s,tun:s.tun.slice(1)}:ytNurVerbinden(chef())):[];
}
const schritteVon=tab=>tab==='tiktok'?TIKTOK:meinTeil(tab,tab==='twitch'?TWITCH:[...YT_START,...(stand.weg==='yb'?YT_LANG:YT_NORMAL)]);
/* Wer nur verbinden darf, ist erst dran, wenn die Zugangsdaten da sind. */
const nochNichtDran=tab=>!darfEintragen()&&!eingetragen[tab]&&!kanal(tab);
const kanal=tab=>verbunden[tab+':kanal'];
const plattformVon=id=>id[0]==='y'?'youtube':id.startsWith('tt')?'tiktok':'twitch';
const letzter=s=>s.id.endsWith('-verbinden');
/* Ist ein Konto wirklich verbunden, sind auch alle Schritte bis dahin erledigt, mit oder ohne Haken. */
function verbundenMit(s){
 if(!nurEiner(s.id))return kanal(plattformVon(s.id));
 return s.id.endsWith('-mod')?'':verbunden['twitch:'+(s.id[1]==='j'?'jarvis':'ultron')];
}
/* Stehen die Zugangsdaten schon auf der Seite „Verbinden“, fehlt nur noch das Verbinden selbst. */
const schonEingetragen=s=>!nurEiner(s.id)&&!letzter(s)&&(s.id!=='yt-live'||!darfVerbinden('youtube'))&&(darfEintragen()||!s.id.endsWith('-konto'))&&!!eingetragen[plattformVon(s.id)];
const echt=s=>!!verbundenMit(s)||schonEingetragen(s);
const istFertig=s=>!!stand.fertig[s.id]||echt(s);
const zaehle=liste=>liste.filter(istFertig).length;
/* Gemeinsame Schritte, die beim anderen Bot abgehakt wurden. */
const vomAnderen=s=>!nurEiner(s.id)&&!echt(s)&&!!stand.fertig[s.id]&&stand.wo[s.id]===anderer(stand.bot);
const an=(wer,tab)=>bots?.[tab]?.[wer]!==false;
const alleFertig=tab=>!!kanal(tab)||zaehle(schritteVon(tab))===schritteVon(tab).length;

/* --- Bausteine --------------------------------------------------------------------- */
const ZEICHEN={haken:'<path d="m5 12.5 4.5 4.5L19 7.5"/>',raus:'<path d="M14 4h6v6M20 4l-9 9M18 14v6H4V6h6"/>',kopie:'<rect x="9" y="9" width="11" height="11" rx="2"/><path d="M5 15H4V4h11v1"/>',ton:'<path d="M4 9v6h4l5 4V5L8 9zM16.5 9a4 4 0 0 1 0 6M19 6.5a8 8 0 0 1 0 11"/>',stopp:'<rect x="6" y="6" width="12" height="12" rx="2"/>',achtung:'<path d="M12 3.5 22 20H2zM12 10v4.5M12 17.3h.01"/>',weiter:'<path d="M5 12h14m-6-6 6 6-6 6"/>',
 blase:'<path d="M4 5h16v11h-8l-5 4v-4H4z"/><path d="M8.5 10.5h7"/>',kette:'<path d="M10 14a4 4 0 0 0 6 .4l3-3a4 4 0 0 0-5.7-5.7l-1.2 1.2M14 10a4 4 0 0 0-6-.4l-3 3a4 4 0 0 0 5.7 5.7l1.2-1.2"/>',geschenk:'<path d="M4 11h16v9H4zM3 7.5h18V11H3zM12 7.5V20M12 7.5C9 7.5 7 6.5 7 5s3.5-2 5 2.5C13.5 3 17 3.5 17 5s-2 2.5-5 2.5"/>',glocke:'<path d="M6 16.5V11a6 6 0 0 1 12 0v5.5l1.5 1.5h-15zM10 20.5h4"/>',
 schild:'<path d="m12 3 8 3v5.5c0 5-3.5 7.7-8 9.5-4.5-1.8-8-4.5-8-9.5V6z"/><path d="m8.5 12 2.5 2.5 4.5-5"/>',uhr:'<circle cx="12" cy="12" r="8.5"/><path d="M12 7v5l3.5 2"/>',eimer:'<path d="M4 6.5h16M9 6.5V4h6v2.5M6 6.5 7 20h10l1-13.5M10 10.5v6M14 10.5v6"/>',sperre:'<circle cx="12" cy="12" r="8.5"/><path d="m6 6 12 12"/>'};
const zeichen=k=>svgIcon(ZEICHEN[k]);
/* Das echte Logo kommt aus logos.js. Fehlt die Datei, steht nur der Name da. */
const logo=k=>typeof plattformLogo==='function'?plattformLogo(k):'';
const kopf=wer=>`<img class="fg-kopfbild" src="/static/figuren/${wer}-kopf.webp" width="640" height="640" alt="" aria-hidden="true" decoding="async" draggable="false">`;
/* Nur eigene Texte aus dieser Datei; trotzdem wird zuerst alles entschärft. */
const reich=t=>esc(t).replace(/\[\[(.+?)\]\]/g,'<b class="fg-taste">$1</b>').replace(/\*\*(.+?)\*\*/g,'<strong>$1</strong>');
const schlicht=t=>String(t).replace(/\[\[(.+?)\]\]/g,'„$1“').replace(/\*\*(.+?)\*\*/g,'$1');
function knopf([text,ziel],art='primary',karte=''){
 if(ziel[0]==='#'){
  const seite=ziel.slice(1);
  if(!pages[seite]||!pageAllowed(seite))return '';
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
const NAME_GEHT=/^[a-z0-9_]{3,25}$/;
const saubererName=v=>String(v).trim().replace(/^@/,'').replace(/\s+/g,'').toLowerCase();
/* Selbst getippt oder, wenn das Konto schon verbunden ist, von dort. */
function kontoName(wer){const konto=verbunden['twitch:'+wer],da=typeof konto==='string'?saubererName(konto):'';return stand.namen[wer]||(NAME_GEHT.test(da)?da:'');}
function modZeile(wer){
 const name=saubererName(kontoName(wer));
 if(!name)return '<p class="small muted">Hier steht dann der fertige Befehl.</p>';
 if(!NAME_GEHT.test(name))return '<p class="fg-fehler">In Twitch-Namen gibt es nur Buchstaben ohne ä, ö, ü und ß, Zahlen und den Strich _.</p>';
 return kopierZeile('Befehl für '+BOTS[wer].name,'/mod '+name);
}
const modFeld=wer=>`<div class="fg-mod">${feld({name:'fg-'+wer,label:`Name vom ${BOTS[wer].name}-Konto`,wert:kontoName(wer),platzhalter:wer+'_deinkanal',attr:`maxlength="40" autocomplete="off" autocapitalize="none" spellcheck="false" data-fg-name="${wer}"`})}<div data-fg-mod="${wer}">${modZeile(wer)}</div></div>`;
const vorlesenGeht=()=>'speechSynthesis' in window&&'SpeechSynthesisUtterance' in window;
const vorleser=id=>vorlesenGeht()?`<button type="button" class="quiet fg-vorlesen ${spricht===id?'an':''}" data-fg-vorlesen="${id}">${spricht===id?zeichen('stopp')+'<span>Stopp</span>':zeichen('ton')+'<span>Vorlesen</span>'}</button>`:'';
const punkte=l=>`<ul class="fg-punkte">${l.map(t=>`<li>${reich(t)}</li>`).join('')}</ul>`;
const reihe=l=>`<ol class="fg-tun">${l.map(t=>`<li><span>${reich(t)}</span></li>`).join('')}</ol>`;

function karte(s,nr,istOffen){
 const fertig=istFertig(s),id='fg-'+s.id,fest=echt(s),mit=letzter(s)?verbundenMit(s):'',woanders=vomAnderen(s),a=BOTS[anderer(stand.bot)].name;
 const marke=!fertig?'':woanders?`<span class="fg-stand"><span class="fg-lang">Schon bei ${a} erledigt</span><span class="fg-kurz">Erledigt</span></span>`:'<span class="fg-stand">Erledigt</span>';
 const oben=`<h3 class="fg-kopf"><button type="button" aria-expanded="${istOffen}" ${istOffen?`aria-controls="${id}"`:''} data-fg-auf="${s.id}"><span class="fg-nr" aria-hidden="true">${fertig?zeichen('haken'):nr}</span><span class="fg-titel"><span class="fg-unsichtbar">Schritt ${nr}: </span>${esc(s.titel)}</span>${marke}</button></h3>`;
 if(!istOffen)return `<li class="fg-schritt ${fertig?'fertig':''}">${oben}</li>`;
 const notiz=mit?`Verbunden${mit===true?'':` mit <strong>${esc(mit)}</strong>`}. Hier ist alles fertig.`:!verbundenMit(s)&&schonEingetragen(s)?'Die Zugangsdaten sind schon eingetragen. Diesen Schritt brauchst du nicht mehr.':woanders?`Schon bei ${a} erledigt. Das gilt für beide.`:'';
 return `<li class="fg-schritt offen ${fertig?'fertig':''}">${oben}<div class="fg-inhalt" id="${id}">
  ${notiz?`<p class="fg-schon">${zeichen('haken')}<span>${notiz}</span></p>`:''}
  ${(s.text||[]).map(t=>`<p>${reich(t)}</p>`).join('')}
  ${s.achtung?`<p class="fg-achtung">${zeichen('achtung')}<span>${reich(s.achtung)}</span></p>`:''}
  ${s.knopf&&knopf(s.knopf)?`<div class="fg-los">${knopf(s.knopf,'primary',plattformVon(s.id))}</div>`:''}
  ${s.pfad?pfad(s.pfad):''}
  ${(s.kopie||[]).map(k=>kopierZeile(k.was,typeof k.wert==='function'?k.wert(stand):k.wert,k.neu)).join('')}
  ${s.tun?reihe(s.tun):''}
  ${s.mod?modFeld(s.mod):''}
  ${s.bild?skizze(s.bild):''}
  ${s.frage?`<fieldset class="fg-frage"><legend>${esc(s.frage)}</legend>${[['ya','Nein, dort nicht'],['yb','Ja, er steht dort']].map(([w,t])=>`<button type="button" data-fg-weg="${w}" aria-pressed="${stand.weg===w}">${t}</button>`).join('')}</fieldset>`:''}
  <p class="fg-danach">${zeichen('haken')}<span><strong>Danach:</strong> ${reich(s.danach)}</span></p>
  <div class="fg-fuss">${s.frage?'':`<label class="fg-erledigt"><input type="checkbox" data-fg-fertig="${s.id}" ${fertig?'checked':''} ${fest?'disabled':''}><span>Erledigt</span></label>`}${vorleser(s.id)}</div>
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

/* --- Oben: Jarvis oder Ultron ------------------------------------------------------ */
/* Ein Satz, wo der Bot gerade mitmacht. Ohne Daten vom Server steht nichts da. */
function woAn(wer){
 if(!bots)return '';
 const da=['twitch','youtube'].filter(t=>an(wer,t)).map(plattform);
 return da.length===2?`An auf ${da.join(' und ')}`:da.length?`Nur auf ${da[0]} an`:'Überall aus';
}
function botLeiste(){
 return WER.map(w=>`<button type="button" role="tab" id="fg-bot-${w}" class="fg-bot fg-bot-${w}" aria-controls="fg-bot-seite" data-fg-bot="${w}">${figur(w,'hallo')}<span class="fg-bot-text"><strong>${BOTS[w].name}</strong><small>${BOTS[w].kurz}</small><small class="fg-bot-wo"></small></span></button>`).join('');
}
function botTeil(){
 const b=BOTS[stand.bot];
 return `<div class="fg-wer-kopf"><h2>Das macht ${b.name}</h2>${vorleser('bot')}</div><p>${b.satz}</p><ul>${b.kann.map(([z,t])=>`<li>${zeichen(z)}<span>${esc(t)}</span></li>`).join('')}</ul>`;
}
function tabStand(k){
 const s=schritteVon(k),n=zaehle(s);
 if(k!=='tiktok'&&!an(stand.bot,k))return 'ausgeschaltet';
 if(!s.length)return kanal(k)?'fertig':'nichts zu tun';
 if(k!=='tiktok'&&nochNichtDran(k))return 'kommt noch';
 return alleFertig(k)?'fertig':k==='tiktok'&&!n?'ohne Bots':`${n} von ${s.length}`;
}
function tabLeiste(){
 return TABS.map(([k,l])=>{const da=k===stand.tab,s=tabStand(k);return `<button type="button" role="tab" id="fg-tab-${k}" class="${s==='ausgeschaltet'?'fg-aus':s==='fertig'?'fg-gut':''}" aria-controls="fg-seite" aria-selected="${da}" tabindex="${da?0:-1}" data-fg-tab="${k}">${logo(k)}<span>${l}</span><small>${s==='fertig'?zeichen('haken'):''}${s}</small></button>`;}).join('');
}

/* --- Der Schalter „Jarvis auf YouTube benutzen“ ------------------------------------- */
const darfSchalten=()=>can('social.bots.schalten');
function schalterTeil(tab){
 if(!bots||!darfSchalten())return '';
 const w=stand.bot,n=BOTS[w].name,a=anderer(w),m=BOTS[a].name,p=plattform(tab),hier=an(w,tab),dort=an(a,tab);
 const satz=hier&&dort?(tab==='twitch'?'Jarvis und Ultron sind hier beide an. So ist es am besten.':w==='ultron'?'Jarvis und Ultron sind hier beide an. Willst du nur Jarvis? Dann schalte Ultron jetzt aus.':'Jarvis und Ultron sind hier beide an. Willst du nur Jarvis? Dann drück oben auf Ultron und schalte ihn dort aus.')
  :hier?`Hier ist nur ${n} an. ${m} ist aus.`:`${n} macht auf ${p} nichts mehr. Du kannst ihn jederzeit wieder einschalten.`;
 return `<div class="fg-schalter ${hier?'':'aus'}">${kopf(w)}${schalter({name:'fg-an',label:`${n} auf ${p} benutzen`,an:hier,hinweis:satz,attr:`data-fg-an="${tab}"`})}</div>`;
}
function ausTeil(tab){
 const w=stand.bot,b=BOTS[w],p=plattform(tab),dort=an(anderer(w),tab),m=BOTS[anderer(w)].name;
 return `<section class="fg-ausgeschaltet">${figur(w,'denken')}<div><h2>${b.name} ist auf ${p} aus</h2><p>${dort?`Auf ${p} macht dann nur ${m} etwas. ${b.ohne}`:`Auf ${p} macht jetzt keiner von beiden etwas.${darfSchalten()?` Willst du dort einen Bot haben? Dann schalte ${b.name} oder ${m} ein.`:''}`}</p><p>${darfSchalten()?'Deine Haken und Einstellungen bleiben gespeichert.':`Das stellt ${esc(chef())} ein. Du musst hier nichts tun.`}</p></div></section>`;
}
/* Hier gibt es für diesen Zugang nichts zu tun, jetzt oder überhaupt. Ein ruhiger Satz statt vieler Schritte. */
const ruhe=(wer,titel,satz)=>`<section class="fg-ausgeschaltet fg-ruhe">${figur(wer,'froh')}<div><h2>${esc(titel)}</h2><p>${esc(satz)}</p></div></section>`;
function ruheTeil(tab){
 const w=stand.bot,p=plattform(tab);
 if(!darfEintragen()&&!darfVerbinden(tab))return ruhe(w,kanal(tab)?`${p} ist verbunden`:`${p} verbinden`,`Das macht ${chef()}. Du musst hier nichts tun.`);
 return nochNichtDran(tab)?ruhe(w,'Gleich bist du dran',`Zuerst trägt ${chef()} die Zugangsdaten für ${p} ein. Danach verbindest du hier deinen Kanal.`):'';
}
function nurSchauenTeil(){
 const da=['twitch','youtube'].filter(t=>kanal(t)).map(plattform);
 return ruhe('jarvis',da.length?`${da.join(' und ')} ${da.length>1?'sind':'ist'} verbunden`:'Jarvis und Ultron einrichten',`Das macht ${chef()}. Du musst hier nichts tun.`);
}
async function schalte(tab,wert,feldchen){
 const w=stand.bot,vorher=bots;feldchen.disabled=true;
 try{
  const {settings}=await api('/api/social/settings',{method:'PATCH',body:JSON.stringify({bots:{[tab]:{[w]:wert}}})});
  bots=settings?.bots||{...vorher,[tab]:{...vorher[tab],[w]:wert}};toast(`${BOTS[w].name} ist auf ${plattform(tab)} jetzt ${wert?'an':'aus'}.`);
 }catch(e){toast(e.message,true);}
 if(page==='freigaben'){schweig();zeichne(`[data-fg-an="${tab}"]`);}
}

/* --- Unten: eine Plattform ---------------------------------------------------------- */
function danachTeil(tab){
 const d=DANACH[tab];if(!d)return '';
 return `<section class="fg-block"><h2>Gut zu wissen</h2>
 ${aufklapp('Was Jarvis und Ultron danach dürfen',`${punkte(d.darf)}<p>${reich(d.nicht)}</p>`)}
 ${!darfVerbinden(tab)?'':aufklapp('Worauf du achten musst',punkte(tab==='youtube'&&stand.weg==='yb'?[WOECHENTLICH,...d.gut]:d.gut))}
 ${!can('social.trennen')?'':aufklapp('So nimmst du die Erlaubnis zurück',`${bots&&darfSchalten()?`<p>${NUR_EINER}</p>`:''}${reihe(d.zurueck)}${knopf(d.knopf,'quiet')}`)}</section>`;
}
/* Kurz und immer an derselben Stelle: wie weit man ist und was als Nächstes kommt. */
function standTeil(tab,schritte){
 const w=stand.bot,b=BOTS[w],n=zaehle(schritte),von=schritte.length,alles=n===von,p=plattform(tab),mit=kanal(tab),tt=tab==='tiktok',ohne=!tt&&!darfVerbinden(tab);
 const titel=mit||alles&&tt?`${p} ist fertig`:alles&&ohne?'Dein Teil ist fertig':alles?'Geschafft!':n?`${n} von ${von} Schritten erledigt`:tt?'TikTok selbst schützen':`So kommt ${b.name} auf ${p}`;
 const text=mit?`${mit===true?'Dein Kanal ist verbunden':'Verbunden mit '+mit}. ${b.name} ist dabei, sobald du live bist.`:alles?(tt?'Dein LIVE ist jetzt gut geschützt.':ohne?`Den Kanal verbindet ${chef()}. Du musst hier nichts mehr tun.`:'Schau auf der Seite „Verbinden“ nach. Steht dort „Verbunden als“ und dein Name?')
  :ohne&&!n?`Du trägst die Zugangsdaten ein. Den Kanal verbindet danach ${chef()}.`:eingetragen[tab]&&!tt?'Fast geschafft. Du musst nur noch deinen Kanal verbinden.':n?'Mach dort weiter, wo du aufgehört hast.':tt?'Mach die Schritte am Handy, einen nach dem anderen.':'Am PC geht es am besten. Leg dein Handy daneben.';
 const weiter=(alles||mit)&&!tt?`<div class="button-row">${[...(ohne?[]:['social-verbinden']),'social-probe'].filter(k=>pages[k]&&pageAllowed(k)).map(k=>`<a class="knopf" href="#${k}" data-karte="${tab}">${k==='social-verbinden'?'Zur Seite „Verbinden“':'Bots ausprobieren'}</a>`).join('')}</div>`:'';
 return `<section class="fg-fortschritt">${alles||mit?figur(w,'froh'):''}<div><h2>${esc(titel)}</h2><p>${esc(text)}</p>${mit||!n?'':balken(n,von)}${weiter}</div></section>`;
}
/* Der Satz über den gemeinsamen Schritten. Er sagt auch, wer sie schon gemacht hat. */
function gemeinsamSatz(tab,schritte){
 const a=BOTS[anderer(stand.bot)].name,mit=kanal(tab),dort=schritte.filter(vomAnderen).length;
 if(mit)return [true,`Erledigt. Dein Kanal${mit===true?'':' '+mit} ist verbunden. Das gilt für beide.`];
 if(alleFertig(tab))return [true,dort?`Schon bei ${a} erledigt. Das gilt für beide.`:`Erledigt. Das gilt auch für ${a}.`];
 if(eingetragen[tab]&&tab!=='tiktok')return [true,'Die Zugangsdaten sind schon eingetragen. Das gilt für beide.'];
 if(dort)return [true,`${dort===1?'Einen Schritt':dort+' Schritte'} hast du schon bei ${a} erledigt. Das gilt für beide.`];
 return [false,tab==='tiktok'?TIKTOK_WARUM.schluss:'Diese Schritte machst du nur einmal. Sie gelten dann für Jarvis und Ultron.'];
}
function gemeinsamTeil(tab,schritte){
 const [gut,satz]=gemeinsamSatz(tab,schritte),l=liste(schritte,tab);
 return `<section class="fg-block fg-gemeinsam"><div class="fg-titelzeile"><span class="fg-koepfe">${tab==='tiktok'?`<span class="fg-kachel">${logo('tiktok')}</span>`:kopf('jarvis')+kopf('ultron')}</span><div><h2>${tab==='tiktok'?'Das kannst du selbst machen':'Einmal für beide'}</h2><p ${gut?'class="fg-gut"':''}>${gut?zeichen('haken'):''}<span>${esc(satz)}</span></p></div></div>
 ${alleFertig(tab)?aufklapp('Die Schritte noch einmal ansehen',l,{offen:offen.alteSchritte||false,klasse:'fg-alt',attr:'data-fg-alt'}):l}</section>`;
}
const chat=(wer,text,klasse='')=>`<p class="fg-chat"><b class="${klasse}">${esc(wer)}</b> ${esc(text)}</p>`;
function namenTeil(tab){
 if(!darfVerbinden(tab))return '';
 const w=stand.bot,b=BOTS[w],n=b.name,als=verbunden[`${tab}:${w}`],schreibt=als===true?`${n} hat hier ein eigenes Konto.`:`${n} schreibt hier als ${als}.`;
 const oben=text=>`<div class="fg-titelzeile"><span class="fg-koepfe">${kopf(w)}</span><div><h2>Nur für ${n}: ein eigener Name</h2><p ${als?'class="fg-gut"':''}>${als?zeichen('haken'):''}<span>${esc(text)}</span></p></div></div>`;
 if(tab==='youtube')return `<section class="fg-block fg-eigen">${oben(als?'Fertig. '+schreibt:YT_NAME.kurz(n))}${als?'':chat('DeinKanal',`${n}: ${b.probe}`)}
  ${als||!darfEintragen()?'':aufklapp('Ich will trotzdem einen eigenen Namen',stand.weg==='yb'?`<p>${YT_NAME.geht}</p>${reihe(YT_NAME.tun(n))}${knopf(['Zur Seite „Verbinden“','#social-verbinden'],'quiet','youtube')}`:`<p>${YT_NAME.geht_nicht(n)}</p>`,{rechts:'nicht nötig'})}</section>`;
 const s=NAMEN[w],f=zaehle(s),gruppe='name-'+w;
 return `<section class="fg-block fg-eigen">${oben(!als?'Das ist freiwillig. Du kannst es auch später machen.':f===s.length?'Fertig. '+schreibt:schreibt+' Mach ihn noch zum Moderator.')}
 ${als?'':`<div class="fg-vergleich"><div><span>Ohne eigenes Konto</span>${chat('DeinKanal',`${n}: ${b.probe}`)}</div><div><span>Mit eigenem Konto</span>${chat(w+'_deinkanal',b.probe,'fg-chat-'+w)}</div></div>`}
 ${aufklapp(f===s.length?'Die Schritte noch einmal ansehen':`${n} einen eigenen Namen geben`,`${alleFertig(tab)?'':'<p class="help-box">Mach zuerst die Schritte darüber fertig. Dann geht es hier weiter.</p>'}${liste(s,gruppe)}`,{offen:offen[gruppe+'-auf']??(f>0&&f<s.length&&!als),rechts:f===s.length?'Erledigt':f?`${f} von ${s.length} erledigt`:`${s.length} Schritte`,attr:`data-fg-namen="${gruppe}"`})}</section>`;
}
function inhalt(){
 const tab=stand.tab,schritte=schritteVon(tab),w=stand.bot;
 if(tab!=='tiktok'&&!an(w,tab))return `<div class="fg-raster">${schalterTeil(tab)}${ausTeil(tab)}</div>`;
 const still=tab==='tiktok'?'':ruheTeil(tab);if(still)return `<div class="fg-raster">${schalterTeil(tab)}${still}</div>`;
 let zuerst=schalterTeil(tab),oben=standTeil(tab,schritte),html='';
 if(tab==='tiktok')zuerst=`<div class="fg-zuerst"><section class="fg-warum">${figur('ultron','stopp')}<div><h2>Auf TikTok geht kein Bot</h2><p>${BOTS[w].name} kann hier nicht mitmachen, ${BOTS[anderer(w)].name} auch nicht. ${esc(TIKTOK_WARUM.kurz)}</p>${vorleser('tiktok')}</div></section>${aufklapp('Warum du keine fremden TikTok-Bots nehmen solltest',`<p>${reich(TIKTOK_WARUM.risiko)}</p>${punkte(TIKTOK_WARUM.punkte)}`)}</div>`;
 else if(!alleFertig(tab))oben+=`<p class="fg-achtung">${zeichen('achtung')}<span>Mach das nicht, während du live bist. Sonst sieht man deine Handynummer oder geheime Codes im Stream.</span></p>`;
 if(tab==='youtube'&&stand.weg==='yb'&&!kanal(tab)&&darfEintragen())html+=`<div class="help-box fg-weg"><span>Du gehst den längeren Weg. Damit musst du alle 7 Tage neu verbinden. Das ist dann nur der letzte Schritt.</span><button type="button" class="textknopf" data-fg-weg="ya">Doch den kurzen Weg nehmen</button></div>`;
 html+=gemeinsamTeil(tab,schritte);
 if(tab!=='tiktok')html+=namenTeil(tab);
 let unten=danachTeil(tab);
 if([...schritte,...(tab==='twitch'?NAMEN[w]:[])].some(s=>stand.fertig[s.id]))unten+='<p class="fg-ende"><button type="button" class="textknopf" data-fg-neu>Alle Haken hier löschen</button></p>';
 return `<div class="fg-raster">${zuerst}<div class="fg-oben">${oben}</div><div class="fg-haupt">${html}</div><div class="fg-unten">${unten}</div></div>`;
}

/* --- Zeichnen und Bedienen ---------------------------------------------------------- */
const ruhig=()=>matchMedia('(prefers-reduced-motion:reduce)').matches||document.documentElement.dataset.reducedMotion==='true';
/* Nur anfassen, was sich geändert hat. Sonst blitzen die Figuren bei jedem Klick auf. */
function setze(el,html){if(el.fgHtml!==html){el.fgHtml=html;el.innerHTML=html;}}
function zeichne(fokus){
 const wurzel=$('.fg',$('#content'));if(!wurzel)return;
 wurzel.dataset.wer=stand.bot;
 setze($('.fg-bots',wurzel),botLeiste());
 for(const b of $$('.fg-bot',wurzel)){const w=b.dataset.fgBot,da=w===stand.bot;b.setAttribute('aria-selected',String(da));b.tabIndex=da?0:-1;$('.fg-bot-wo',b).textContent=woAn(w);}
 $('#fg-bot-seite',wurzel).setAttribute('aria-labelledby','fg-bot-'+stand.bot);
 setze($('.fg-wer',wurzel),botTeil());
 if(nurSchauen()){
  setze($('.fg-ruheplatz',wurzel),nurSchauenTeil());
  const wo=['twitch','youtube'].map(schalterTeil).join(''),probe=pages['social-probe']&&pageAllowed('social-probe');
  setze($('#fg-seite',wurzel),`${wo?`<h2 class="fg-wo-titel">Wo soll ${BOTS[stand.bot].name} mitmachen?</h2>${wo}`:''}${probe?'<a class="knopf" href="#social-probe">Bots ausprobieren</a>':''}`);
  const ziel=fokus&&$(fokus,wurzel);if(ziel)ziel.focus({preventScroll:true});return;
 }
 setze($('.fg-wo-titel',wurzel),`Wo soll ${BOTS[stand.bot].name} mitmachen?`);
 setze($('.fg-tabs',wurzel),tabLeiste());
 const seite=$('#fg-seite',wurzel);seite.setAttribute('aria-labelledby','fg-tab-'+stand.tab);seite.fgHtml=null;setze(seite,inhalt());
 const ziel=fokus&&$(fokus,wurzel);if(ziel){ziel.focus({preventScroll:true});zeige(ziel);}
}
/* Nur rollen, wenn der Anfang vom Schritt nicht gut zu sehen ist. */
function zeige(el){
 const block=el.closest('.fg-schritt')||el,r=block.getBoundingClientRect();
 if(r.top<70||r.top>innerHeight*.5)block.scrollIntoView({block:'start',behavior:ruhig()?'auto':'smooth'});
}
const gruppeVon=id=>nurEiner(id)?'name-'+(id[1]==='j'?'jarvis':'ultron'):stand.tab;
const listeVon=gruppe=>gruppe.startsWith('name-')?NAMEN[gruppe.slice(5)]:schritteVon(gruppe);
function abhaken(id,wert){
 const gruppe=gruppeVon(id),eigen=nurEiner(id),schritte=listeVon(gruppe),i=schritte.findIndex(s=>s.id===id);
 if(wert){stand.fertig[id]=true;stand.wo[id]=stand.bot;}else{delete stand.fertig[id];delete stand.wo[id];}
 merke();schweig();
 if(!wert){zeichne(`[data-fg-fertig="${id}"]`);return;}
 // Weiter mit dem nächsten offenen Schritt, sonst mit dem ersten, der noch fehlt.
 const naechster=schritte.slice(i+1).find(s=>!istFertig(s))||schritte.find(s=>!istFertig(s));
 offen[gruppe]=naechster?naechster.id:'';if(eigen)offen[gruppe+'-auf']=true;
 zeichne(naechster?`[data-fg-auf="${naechster.id}"]`:eigen?`[data-fg-auf="${id}"]`:'[data-fg-alt]>summary');
 if(naechster)return;
 if(!eigen)scrollTo({top:0,behavior:ruhig()?'auto':'smooth'});
 toast(eigen?`Fertig. ${BOTS[stand.bot].name} hat jetzt einen eigenen Namen.`:stand.tab==='tiktok'?'Geschafft! Alle Schritte sind erledigt.':'Geschafft! Das gilt für Jarvis und Ultron.');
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
/* Was zu welchem Vorlesen-Knopf gehört: der Bot oben, TikTok oder ein Schritt. */
function vorlesetext(id){
 const b=BOTS[stand.bot],a=BOTS[anderer(stand.bot)].name;
 if(id==='bot')return [`Das macht ${b.name}.`,b.satz,...b.kann.map(([,t])=>t),(!nurSchauen()||bots&&darfSchalten())&&`Hier unten stellst du ein, wo ${b.name} mitmachen soll.`];
 if(id==='tiktok')return ['Auf TikTok geht kein Bot.',`${b.name} kann hier nicht mitmachen, ${a} auch nicht.`,TIKTOK_WARUM.kurz,TIKTOK_WARUM.schluss];
 const schritte=listeVon(gruppeVon(id)),i=schritte.findIndex(s=>s.id===id),s=schritte[i];if(!s)return [];
 return [`Schritt ${i+1}. ${s.titel}.`,vomAnderen(s)&&`Schon bei ${a} erledigt. Das gilt für beide.`,...(s.text||[]),s.achtung&&'Achtung. '+s.achtung,s.knopf&&`Klick zuerst auf den Knopf: ${s.knopf[0]}.`,...(s.tun||[]),s.frage,'Danach: '+s.danach];
}
function liesVor(id,button){
 if(spricht===id){schweig();return;}
 schweig();const saetze=vorlesetext(id).filter(Boolean).map(schlicht);if(!saetze.length)return;
 spricht=id;button.classList.add('an');button.innerHTML=zeichen('stopp')+'<span>Stopp</span>';
 const stimme=speechSynthesis.getVoices().find(v=>/^de/i.test(v.lang));
 saetze.forEach((t,n)=>{const u=new SpeechSynthesisUtterance(t);u.lang='de-DE';u.rate=.95;if(stimme)u.voice=stimme;u.onend=()=>{if(n===saetze.length-1&&spricht===id)schweig();};u.onerror=()=>{if(spricht===id)schweig();};speechSynthesis.speak(u);});
}
function waehle(tab){schweig();stand.tab=tab;merke();zeichne();$(`#fg-tab-${tab}`)?.focus({preventScroll:true});}
function waehleBot(wer){schweig();stand.bot=wer;merke();zeichne();$(`#fg-bot-${wer}`)?.focus({preventScroll:true});}
function waehleWeg(weg){
 stand.weg=weg;stand.fertig['yt-art']=true;stand.wo['yt-art']=stand.bot;merke();schweig();offen.youtube=undefined;zeichne();
 const z=$(`[data-fg-auf="${offen.youtube}"]`);if(z){z.focus({preventScroll:true});zeige(z);}
 toast(weg==='ya'?'Gut. Du gehst den kurzen Weg.':'Gut. Du siehst jetzt die Schritte für den längeren Weg.');
}
async function hakenLoeschen(){
 const tab=stand.tab,twitch=tab==='twitch';
 if(!await ask('Haken löschen',`Sollen alle Haken bei ${plattform(tab)} weg? Das gilt für Jarvis und Ultron.${tab==='tiktok'?'':' Deine Verbindung bleibt bestehen.'}`,'Haken löschen'))return;
 for(const s of tab==='youtube'?[...YT_START,...YT_NORMAL,...YT_LANG]:twitch?[...TWITCH,...NAMEN.jarvis,...NAMEN.ultron]:TIKTOK){delete stand.fertig[s.id];delete stand.wo[s.id];}
 if(tab==='youtube')stand.weg='';
 offen={};merke();zeichne();scrollTo(0,0);
}
function klick(e){
 const b=e.target.closest('button');if(!b)return;const d=b.dataset;
 if(d.fgBot)waehleBot(d.fgBot);
 else if(d.fgTab)waehle(d.fgTab);
 else if(d.fgAuf){const g=gruppeVon(d.fgAuf);offen[g]=offen[g]===d.fgAuf?'':d.fgAuf;if(nurEiner(d.fgAuf))offen[g+'-auf']=true;schweig();zeichne(`[data-fg-auf="${d.fgAuf}"]`);}
 else if('fgKopie' in d)kopiere(d.fgKopie,b);
 else if('fgNeuername' in d){stand.appName=neuerName();merke();zeichne('[data-fg-neuername]');toast('Hier ist ein neuer Name. Kopier ihn jetzt.');}
 else if(d.fgWeg)waehleWeg(d.fgWeg);
 else if(d.fgVorlesen)liesVor(d.fgVorlesen,b);
 else if('fgFragen' in d)window.helfer?.oeffnen?.();
 else if('fgNeu' in d)hakenLoeschen();
}
function tasten(e){
 if(!e.target.matches('[role=tab]'))return;
 const oben='fgBot' in e.target.dataset,alle=oben?WER:TABS.map(([k])=>k),i=alle.indexOf(oben?stand.bot:stand.tab),n={ArrowRight:i+1,ArrowLeft:i-1,Home:0,End:alle.length-1}[e.key];if(n===undefined)return;
 e.preventDefault();(oben?waehleBot:waehle)(alle[(n+alle.length)%alle.length]);
}
async function seite(){
 lade();if(!$('.fg',$('#content')))$('#content').innerHTML='<div class="panel laden">Einen Moment …</div>';
 const social=can('social.view')?await api('/api/social/state').catch(()=>null):null;if(page!=='freigaben')return;
 verbunden={};for(const c of social?.connections||[])if(c.status==='verbunden')verbunden[c.slot]=c.account_name||true;
 const {twitch,youtube}=social?.apps||{};eingetragen={twitch:!!twitch?.client_id,youtube:!!(youtube?.client_id&&youtube.has_secret)};
 bots=social?.settings?.bots||null;
 // Ohne eigene Auswahl zuerst das zeigen, was noch fehlt.
 const meine=['twitch','youtube'].filter(t=>darfEintragen()||darfVerbinden(t));
 if(!stand.tab)stand.tab=meine.find(t=>!kanal(t))||meine[0]||'twitch';
 const nur=nurSchauen(),reiter='<div class="fg-bots" role="tablist" aria-label="Jarvis oder Ultron"></div><div id="fg-bot-seite" role="tabpanel"><section class="fg-wer"></section>';
 $('#content').innerHTML=nur?`<div class="fg"><div class="fg-ruheplatz"></div><p class="fg-frage-oben">Drück auf Jarvis oder Ultron. Dann siehst du, was er macht.</p>${reiter}<div id="fg-seite"></div></div></div>`
  :`<div class="fg"><p class="fg-frage-oben">Wen möchtest du einrichten? Du kannst beide benutzen oder nur einen.</p>${reiter}<h2 class="fg-wo-titel"></h2><div class="fg-tabs" role="tablist" aria-label="Plattform"></div><div id="fg-seite" role="tabpanel"></div></div></div>`;
 const wurzel=$('.fg',$('#content'));zeichne();
 wurzel.addEventListener('click',klick);wurzel.addEventListener('keydown',tasten);
 wurzel.addEventListener('change',e=>{const {fgFertig,fgAn}=e.target.dataset||{};if(fgFertig)abhaken(fgFertig,e.target.checked);else if(fgAn)schalte(fgAn,e.target.checked,e.target);});
 wurzel.addEventListener('input',e=>{const w=e.target.dataset?.fgName;if(!w)return;stand.namen[w]=e.target.value;merke();$(`[data-fg-mod="${w}"]`,wurzel).innerHTML=modZeile(w);});
 wurzel.addEventListener('toggle',e=>{const g=e.target.dataset?.fgNamen;if(g)offen[g+'-auf']=e.target.open;else if(e.target.matches?.('[data-fg-alt]'))offen.alteSchritte=e.target.open;},true);
}
/* Beides ist freiwillig: ziele('youtube','jarvis'), ziele('youtube') oder ziele('','ultron'). */
function ziele(tab,wer){lade();if(TABS.some(([k])=>k===tab))stand.tab=tab;if(WER.includes(wer))stand.bot=wer;merke();}
document.addEventListener('seite',e=>{if(e.detail!=='freigaben')schweig();});
/* Knöpfe auf anderen Seiten sagen mit data-freigabe="youtube" und data-freigabe-bot="jarvis", was aufgehen soll. */
document.addEventListener('click',e=>{const d=e.target.closest('[data-freigabe],[data-freigabe-bot]')?.dataset;if(d)ziele(d.freigabe,d.freigabeBot);},true);

registerPage('freigaben',{bereich:'allgemein',label:'Freigaben',text:'Hier richtest du Jarvis und Ultron für deinen Chat ein. Schritt für Schritt.',icon:'<circle cx="8" cy="15" r="4.5"/><path d="M11.3 11.7 20 3m-4 4 3 3m-5.5-.5 2 2"/>',recht:['social.view','social.connect'],render:()=>seite()});
/* Wer nichts einrichten darf, liest oben auch nicht, dass er hier etwas einrichtet. */
const EINRICHTEN=pages.freigaben.text;Object.defineProperty(pages.freigaben,'text',{get:()=>currentUser&&nurSchauen()?'Das machen Jarvis und Ultron in deinem Chat.':EINRICHTEN});
/* Für andere Seiten und den Helfer: freigaben.oeffnen('youtube') oder freigaben.oeffnen('youtube','jarvis') */
window.freigaben={oeffnen(tab,wer){ziele(tab,wer);geheZu('freigaben');},daten:{BOTS,TWITCH,TW_WERTE,NAMEN,YT_START,YT_NORMAL,YT_LANG,YT_NAME,TIKTOK,DANACH,NUR_EINER,TIKTOK_WARUM,WOECHENTLICH}};
})();
