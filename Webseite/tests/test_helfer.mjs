// Prüft „Frag Jarvis“ ohne Browser: node --test Webseite/tests/test_helfer.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import {createRequire} from 'node:module';
import {fileURLToPath} from 'node:url';

const STATIC=fileURLToPath(new URL('../public/static/',import.meta.url));
const lese=name=>fs.readFileSync(STATIC+name,'utf8');
const helfer=createRequire(import.meta.url)(STATIC+'helfer.js');
const wissen=JSON.parse(lese('helfer-wissen.json'));
const maschine=helfer.suchmaschine(wissen);
const SEITEN='home freigaben hilfe access overview channels sources commands xp embeds settings logs members moderation social social-chat social-befehle social-links social-timer social-schutz social-gewinnspiel social-stimme social-probe social-verbinden'.split(' ');
const bereich=seite=>!seite?'':/^(home|freigaben|hilfe|access)$/.test(seite)?'allgemein':seite.startsWith('social')?'social':'discord';
const hilfe=(()=>{const w={};vm.runInNewContext(lese('hilfe-einfach.js'),{window:w});return w.hilfeEinfach;})();
const saetze=text=>text.replace(/\d+\./g,'0').split(/[.!?](?=\s|$|“)/).filter(s=>/[a-zäöüß]/i.test(s)).length;

/* [Frage, erwartetes Thema (oder mehrere), Seite, auf der man gerade ist] – wörtlich so getippt oder von einer
   Spracherkennung geschrieben. „wort:…“ meint das kleine Wörterbuch. */
const FRAGEN=[
 ["wi mach ich ein gewinspil","gewinnspiel"],["givewey startn","gewinnspiel"],["ich will was verlosn","gewinnspiel"],
 ["ferlosung machen wie geht das","gewinnspiel"],["gewiner ziehn","gewinnspiel-ziehen"],["wer hat den gewonen","gewinnspiel-ziehen"],
 ["der gewiner meldet sich nich","gewinnspiel-neu"],["givaway abbrechn","gewinnspiel-abbrechen"],["pasword vergesn","passwort-vergessen"],
 ["ich weis mein paswort nich mer","passwort-vergessen"],["wie ender ich mein passwort","passwort-aendern"],["kan mich nich einlogen","anmelden"],
 ["bot is aus",["chatbot-aus","discord-aus"]],["der bot is ofline","chatbot-aus","social"],["jarvis antwortet nich","jarvis-antwortet-nicht","social"],
 ["warum antwortet jarvis nich","jarvis-antwortet-nicht","social-chat"],["twitsch verbindn","twitch-verbinden"],["jutub verbinden","youtube-verbinden"],
 ["tick tock geht nich","tiktok"],["wo steht der kod","code-eingeben"],["klient ei di wo find ich die","client-id"],
 ["wie sperr ich wen",["live-bannen","dc-bannen"]],["wie sperr ich wen","dc-bannen","moderation"],["wie sperr ich wen","live-bannen","social-chat"],
 ["taimaut geben",["pause-geben","dc-pause"]],["taimaut aufhebn","pause-weg","social-chat"],["was is ixpe","was-ist-xp"],
 ["was ist xp","was-ist-xp"],["dopel xp wochenende","doppel-xp"],["jemand punkte gebn","xp-geben"],
 ["level zurück setzen","xp-abziehen"],["befel hinzufügn",["befehl-neu"]],["neuer komando","befehl-neu"],
 ["comand löschn","befehl-weg"],["eigene befele machen im chat","befehl-neu"],["befehl umbennen discord","discord-befehle"],
 ["slesh befele werden nich angezeigt","befehle-aktualisieren"],["link schiken","link-schicken"],["jarvis sol mein link schikn","link-schicken"],
 ["diskord link reinschiken","link-schicken"],["wo trag ich meine links ein","link-speichern","social"],["teimer einstelln","timer-neu"],
 ["nachicht automatisch wiederholn","timer-neu"],["bot sol jede 20 minuten was schreibn","timer-neu"],["schimpfwörta blokieren","schutz-woerter"],
 ["wörta verbiten","schutz-woerter"],["leute schreiben schlimme wörter","schutz-woerter"],["leute posten imer links","schutz-links"],
 ["alle spamen im chat","schutz-spam"],["jemand anderen reinlassn","zugang-anlegen"],["mein kumpel sol auch reinkommen","zugang-anlegen"],
 ["wer darf was sehn","rechte"],["seite dunkel machn","design"],["darkmod","design"],
 ["is zu hell","design"],["wo is das menü","menue"],["ap aufs handy","app-aufs-handy"],
 ["geburstag eintragn","geburtstag-eintragen"],["wan gratuliert jarvis","geburtstag-uhrzeit"],["wilkommens nachricht ändern","willkommen"],
 ["bot schreibt in falschen kanal","kanaele"],["neues video im diskord meldn","videos-melden"],["diskord soll wissen das ich live bin","stream-melden"],
 ["farbe von der nachricht ändern","nachricht-farbe"],["bild einfügn","nachricht-bild"],["kan ich das testen ohne live zu sein","ausprobieren"],
 ["was sagt ultron ändern","ansagen"],["jarvis redet zu viel","ansage-aus"],["mikro geht nich","mikrofon"],
 ["ließ mir das vor","vorlesen"],["speichern knopf is grau","speichern-grau"],["seite lädt nich","nicht-erreichbar"],
 ["was macht ultron","jarvis-ultron"],["was is ein mod","wort:Moderator"],["was heist teimout","wort:Pause"],
 ["mach den bot aus","chatbot-ausschalten"],["heb die pause von max auf","pause-weg","social-chat"],["hey jarvis ich wollt mal fragen wie man so ein gewinnspiel macht für meine zuschauer","gewinnspiel"],
 ["kanst du mir sagen wie ich jemanden stum schalten kann","pause-geben","social-chat"],["tüp nervt im chat was tun","pause-geben","social-chat"],["ich komm nich auf meine seite","anmelden"],
 ["kenwort weg","passwort-vergessen"],["ich brauch ein neues pw","passwort-aendern"],["wo kan ich mich auslogen","abmelden"],
 ["farbn von der webseite ändan","design"],["es bewegt sich alles so viel","bewegungen"],["wo find ich die nummer von jemand","ids-zeigen"],
 ["mein mod brauch auch ein zugang","zugang-anlegen"],["ich wil einem das recht wegnehmen","rechte"],["ein konto sperren damit der nich mehr rein kommt","zugang-sperren"],
 ["mein freund hat sein paswort vergesen","passwort-anderer"],["wieso darf ich da nix ändern","recht-fehlt"],["mus ich da speichern","speichern"],
 ["es passiert nix obwohl ich gespeichert hab","aenderung-kommt-nicht"],["wie kom ich zu soschal media","bereich-wechseln"],["ich wil auf ultron umschalten","bot-wechseln"],
 ["wie krieg ich die app","app-aufs-handy"],["die webseite is kaputt","nicht-erreichbar"],["leuft alles","start-seite"],
 ["was fehlt den noch","start-seite"],["kan ich da was kapput machn","kaputt-machen"],["wer is lena","beispiel-server"],
 ["wi geht das mit den freigabn","freigaben"],["twich freigebn","twitch-freigeben"],["gugl konsole","youtube-freigeben"],
 ["twitch wil so einen code von mir","code-eingeben"],["der code is abgelaufn","code-eingeben"],["bot mit mein twitch konto verknüpfn","twitch-verbinden"],
 ["youtub kanal verbindn","youtube-verbinden"],["twitch is nich mehr verbundn","nicht-verbunden"],["ich hab das falsche konto verbundn","trennen"],
 ["der bot schreibt mit meinem namen das wil ich nich","bot-konto"],["wie mach ich den bot zum moderater","bot-mod"],["get das auch bei tiktok","tiktok"],
 ["und instagramm","andere-plattformen"],["ich wil das der bot auf ein wort antwortet","befehl-neu"],["kommando ändern","befehl-aendern","social"],
 ["nur mods sollen den befehl nutzn dürfen","befehl-wer"],["der befehl komt zu oft","befehl-wartezeit"],["wie setz ich den namen von der person ein","platzhalter"],
 ["welche befele gibts","befehlsliste","social-befehle"],["jemand anders empfelen","shoutout"],["jarvis schickt den falschen link","hauptlink"],
 ["die automatische nachricht komt nich","timer-abstand"],["werbung verbieten im chat","schutz-links"],["lena soll einen link schicken dürfen","link-erlauben"],
 ["imer die gleiche nachricht","schutz-spam"],["die schreien alle in gros buchstaben","schutz-spam"],["wie lange krigt man pause beim zweiten mal","strafen"],
 ["ultron löscht einfach alles","schutz-zu-streng"],["mein freund sol nie gebannt werden","nie-bestrafen"],["key verlosen auf twitch","gewinnspiel"],
 ["auslosn","gewinnspiel-ziehen"],["wie macht man da mit","gewinnspiel-mitmachen","social-gewinnspiel"],["nochma ziehen","gewinnspiel-neu"],
 ["mute wegmachen","pause-weg","social-chat"],["für imer aus dem chat werfen","live-bannen"],["aus versehn gebant",["live-entbannen","dc-entbannen"]],
 ["twitch und jutub chat zusamen sehn","chat-lesen"],["jarvis soll was in den chat schreiben","als-bot-schreiben"],["wer hat den max gebannt","chat-verlauf","social-chat"],
 ["ultron sol die nachricht löschen","nachricht-loeschen"],["treue zuschauer belohnen","stammgast"],["andere sprüche für ultron","ansagen"],
 ["warum steht da jarvis doppelpunkt","name-davor"],["was kan ich zu jarvis sagn","zuruf"],["jarvis sol nur auf mich hörn","zuruf-wer"],
 ["bot soll nur schreibn wenn ich streame","nur-live"],["bot abstelln","chatbot-ausschalten"],["ausprobirn","ausprobieren"],
 ["jarvis is ofline im diskord","discord-aus"],["wer schreibt am meisten","discord-uebersicht"],["channel für geburtstage","kanaele"],
 ["ich seh den kanal nich in der liste","kanal-fehlt"],["neue leute begrüsen","willkommen"],["wen einer geht sol ultron tschüss sagen","abschied"],
 ["mein video wurde nich gepostet","video-kommt-nicht"],["jarvis soll warten bis das thambnail fertig is","stream-wartezeit"],["insta link im discord anzeigen","profillinks"],
 ["discord zeigt noch die alten befehle","befehle-aktualisieren"],["nur ich will die antwort sehn","antwort-sichtbar"],["rang befehl nur im bot channel","befehl-kanal"],
 ["was kann man alles im discord eintippen","discord-befehlsliste"],["text von der nachricht schöner machn","nachricht-gestalten"],["eine durchsage im discord machn","nachricht-senden"],
 ["ich hab am 29 februar geburtstag","geburtstag-schaltjahr"],["xp ganz ausmachen","aufgaben"],["ab level 10 eine rolle bekomen","stufenrolle"],
 ["zu viel xp pro nachricht","xp-werte"],["hört jarvis im voice mit","xp-sprachchat"],["welche rolle darf den bot einstellen","verwaltungsrollen"],
 ["wo find ich ein mitglied","mitglied-suchen"],["zeig mir alle mods","rollen-filter"],["jemand aus dem diskord schmeisen",["dc-bannen","dc-kicken"]],
 ["was is der unterschied zwischen kick und bann","dc-kicken"],["jemand im discord stumm machn","dc-pause"],["max wieder in den discord lassn",["dc-entbannen","dc-einladen"]],
 ["einladung verschikn","dc-einladen"],["der name is nich in der liste zum bannen","person-fehlt","moderation"],["was sol ich bei grund hinschreiben","grund"],
 ["punkte wegnemen","xp-abziehen"],["alle sollen dopelte punkte kriegen","doppel-xp"],["dopel xp ausmachen","booster-beenden"],
 ["welches level hab ich","rang"],["wer hat was gelöscht im discord","protokoll"],["was is ein forum","wort:Forum"],
 ["was bedeutet cooldown","wort:Wartezeit"],["was isn das i da","i-knopf"],["kannst du auch reden","vorlesen"],
 ["er hört mich nich","mikrofon"],["ich möchte gern ein giveaway starten was muss ich da machen","gewinnspiel"],["wie kan man bei mir gewinen lassen","gewinnspiel"],
 ["jez den gewinner auslosen bitte","gewinnspiel-ziehen"],["gewinnspil stopen","gewinnspiel-abbrechen"],["stichwort vom gewinspiel ändern","gewinnspiel-mitmachen"],
 ["da schreibt einer nur mist wie mach ich den stumm","pause-geben","social-chat"],["timaut für jemand","pause-geben","social-chat"],["ich hab aus versen timeout gegeben","pause-weg","social-chat"],
 ["zuschauer blokieren","live-bannen","social-chat"],["den max wieder entsperrn","live-entbannen","social-chat"],["jarvis schreibt nix mehr","jarvis-antwortet-nicht","social"],
 ["bot reagirt nich im stream","jarvis-antwortet-nicht"],["der tschat bot is off","chatbot-aus"],["twitch acount anschliesn","twitch-verbinden"],
 ["wie verbinde ich mein juhtjub","youtube-verbinden"],["youtube is getrent","nicht-verbunden"],["wo krig ich die cleint id her","client-id"],
 ["was mach ich mit dem code von twitch","code-eingeben"],["kann jarvis auch auf tik tok","tiktok"],["wie gibt man twitch frei","twitch-freigeben"],
 ["bot moderator machen auf twitch","bot-mod"],["ich will ein ausrufezeichen befehl","befehl-neu"],["neuen comand für meine socials","befehl-neu"],
 ["befehl rausnehmen","befehl-weg"],["die antwort bei discord befehl is falsch","befehl-aendern","social-befehle"],["instagram link hinterlegn","link-speichern"],
 ["jarvis schick link","link-schicken"],["alle halbe stunde soll was im chat stehn","timer-neu"],["auto nachricht einstellen","timer-neu"],
 ["die automatische nachricht nervt weil die kommt so oft","timer-abstand"],["keine fremden links","schutz-links"],["böse wörter sperren","schutz-woerter"],
 ["leute beleidign mich im chat","schutz-woerter"],["zu viele smileys","schutz-spam"],["bot is zu hart","schutz-zu-streng"],
 ["meine freundin soll der bot in ruhe lassen","nie-bestrafen"],["ich will das jarvis andere sachen sagt","ansagen"],["ultron soll ruhig sein","ansage-aus"],
 ["wie red ich mit dem jarvis","zuruf"],["chat von twitch angucken","chat-lesen"],["kann ich erstmal üben","ausprobieren"],
 ["test ob jarvis geht","ausprobieren"],["schau mal ob die bots laufen","start-seite"],["wo soll ich anfangn","start-seite"],
 ["wo is die liste mit den seiten","menue"],["ich will zurück zum discord","bereich-wechseln"],["hintergrund schwarz machen","design"],
 ["wo änder ich mein paswort","passwort-aendern"],["passwort falsch","passwort-vergessen"],["mein team soll auch zugriff ham","zugang-anlegen"],
 ["er soll keine gewinnspiele starten dürfen","rechte"],["wieso is der knopf so blass","speichern-grau"],["seite hängt sich auf","nicht-erreichbar"],
 ["willkommens text","willkommen"],["wo landen die geburtstage","kanaele"],["youtube videos solln im discord kommen","videos-melden"],
 ["bescheid sagen wenn ich live gehe","stream-melden"],["jarvis hat mein stream nich gemeldet","video-kommt-nicht"],["slash befehl anders nennen","discord-befehle"],
 ["bot nachricht hübscher machen","nachricht-gestalten"],["ankündigung an alle im server","nachricht-senden"],["gif in die begrüßung","nachricht-bild"],
 ["mein geburtstag is falsch","geburtstag-eintragen"],["jarvis hat nich gratuliert","geburtstag-uhrzeit"],["rolle automatisch bei level 5","stufenrolle"],
 ["wozu sind die punkte da","was-ist-xp"],["max 500 punkte geben","xp-geben"],["doppelte punkte am samstag","doppel-xp"],
 ["wie viel punkte hab ich","rang"],["user aus dem server kicken","dc-kicken"],["timeout auf dem discord server","dc-pause"],
 ["unban im discord machen","dc-entbannen"],["wer ist gestern dem server beigetretn","protokoll"],["wer sind meine mods","rollen-filter"],
 ["was heißt cooldown","wort:Wartezeit"],["was is ein embed","wort:Embed"],["was bedeutet shoutout","wort:Shoutout"],
 ["hallo jarvis kannst du mir helfen ein giveaway zu machen","gewinnspiel"],["ich möchte einen gutschein verlosen","gewinnspiel"],["wie viele leute machen beim gewinnspiel mit","gewinnspiel-mitmachen"],
 ["der hat gewonnen aber antwortet nicht","gewinnspiel-neu"],["ultron soll dem eine auszeit geben","pause-geben","social-chat"],["einer beleidigt mich dauernd","schutz-woerter"],
 ["kann man die auszeit früher beenden","pause-weg","social-chat"],["ich will den nie wieder in meinem chat sehen","live-bannen"],["hab den falschen gesperrt","live-entbannen","social-chat"],
 ["ultron macht gar nix","jarvis-antwortet-nicht","social"],["wie krieg ich den bot in mein stream","twitch-verbinden"],["mein youtube kanal einbinden","youtube-verbinden"],
 ["ich muss mich bei twitch nochmal anmelden","nicht-verbunden"],["wo gebe ich den aktivierungs code ein","code-eingeben"],["die nummer von twitch zum eintragen","client-id"],
 ["geht der bot auch bei kick","andere-plattformen"],["tiktok live schutz","tiktok"],["bot soll eigenen namen haben","bot-konto"],
 ["wenn jemand hallo schreibt soll jarvis antworten","befehl-neu"],["ein befehl für meinen instagram","befehl-neu"],["befehl funktioniert nicht im stream","jarvis-antwortet-nicht"],
 ["nur abonenten dürfen den befehl","befehl-wer"],["was heißt das mit den klammern user","platzhalter"],["mein discord link hat sich geändert","link-speichern"],
 ["jarvis soll youtube link posten","link-schicken"],["bot soll alle zehn minuten an discord erinnern","timer-neu"],["links von fremden löschen","schutz-links"],
 ["wort auf die verbotsliste","schutz-woerter"],["leute schreiben alles groß","schutz-spam"],["der bot straft meine mods","nie-bestrafen"],
 ["ich mag den text von ultron nicht","ansagen"],["jarvis schreibt zu viel in den chat","ansage-aus"],["wer darf dem bot was sagen","zuruf-wer"],
 ["bot aus wenn stream aus","nur-live"],["ohne zuschauer testen","ausprobieren"],["was sind meine nächsten schritte","start-seite"],
 ["wo sind die einstellungen von ultron","bot-wechseln"],["wie komm ich zu twitch sachen","bereich-wechseln"],["ich seh das menü nicht","menue"],
 ["kannst du alles dunkler machen","design"],["neues passwort setzen","passwort-aendern"],["meine freundin will sich auch anmelden können","zugang-anlegen"],
 ["wie kann ich moderatoren rechte auf der seite geben","rechte"],["alles was ich änder ist nachher wieder weg","aenderung-kommt-nicht"],["ich kann auf nichts drücken","recht-fehlt"],
 ["seite öffnet nicht","nicht-erreichbar"],["muss ich hier noch auf speichern drücken","speichern"],["begrüßung für neue leute ändern","willkommen"],
 ["bot schreibt alles in den hauptchat","kanaele"],["discord benachrichtigen bei neuem video","videos-melden"],["twitch live im discord anzeigen","stream-melden"],
 ["niemand hat gesehen dass ich live war","video-kommt-nicht"],["befehl hilfe umbenennen im discord","discord-befehle"],["bild von der geburtstagskarte ändern","nachricht-farbe"],
 ["was in den discord schreiben als jarvis","nachricht-senden"],["wo steht mein geburtstag","geburtstag-eintragen"],["um wie viel uhr kommt der geburtstagsgruß","geburtstag-uhrzeit"],
 ["aktive leute sollen eine rolle kriegen","stufenrolle"],["wie bekommt man xp","was-ist-xp"],["einem mitglied punkte schenken","xp-geben"],
 ["alle xp auf null","xp-abziehen"],["wochenende doppelt punkte","doppel-xp"],["jemanden vom discord runterwerfen","dc-kicken"],
 ["jemand soll im discord nicht mehr reden","dc-pause"],["wer ist neu auf dem server","protokoll"],["wo sehe ich alle mitglieder","mitglied-suchen"],
 ["was ist ein vip","wort:VIP"],["was heißt spam","wort:Spam"],["was ist ein booster","wort:Booster"],
 ["ich will im streem was verlossen","gewinnspiel"],["kan ich ein gewinnspil mit zwei gewinner machen","gewinnspiel"],["wan is das gewinnspiel zu ende","gewinnspiel-ziehen"],
 ["der gewinner komt nich mehr","gewinnspiel-neu"],["ein zuschauer schreibt die ganze zeit müll wie krieg ich den ruhig","pause-geben","social-chat"],["zuschauer muten","pause-geben","social-chat"],
 ["die pause soll jez aufhören","pause-weg","social-chat"],["ich möchte den typen für immer loswerdn","live-bannen","social-chat"],["den gebantn wieder reinlassn","live-entbannen","social-chat"],
 ["jarvis reagirt nich wen ich ihn rufe","jarvis-antwortet-nicht","social-chat"],["is der bot an","start-seite"],["twitsch konto anmelden","twitch-verbinden"],
 ["mein yt kanal dazu tun","youtube-verbinden"],["twitch sagt nich verbunden","nicht-verbunden"],["wo find ich den code für twitch","code-eingeben"],
 ["was trag ich bei klient id ein","client-id"],["tiktok bot geht der","tiktok"],["bot soll mod sein","bot-mod"],
 ["bot hat meinen namen","bot-konto"],["ich möchte ein neuen befehl habn","befehl-neu"],["chat soll !insta schreiben könen","befehl-neu"],
 ["den befehl brauch ich nimmer","befehl-weg"],["text vom befehl is falsch","befehl-aendern","social-befehle"],["jarvis soll discord link raushauen","link-schicken"],
 ["meine internet seite speichern","link-speichern","social"],["alle 15 minuten soll jarvis was sagn","timer-neu"],["automatische nachichten ausmachen","timer-abstand"],
 ["fremde sollen keine links postn","schutz-links"],["trottel verbieten","schutz-woerter"],["beleidigungen solln weg","schutz-woerter"],
 ["die spammen den chat voll","schutz-spam"],["ultron is zu hart eingestellt","schutz-zu-streng"],["max soll niemals bestraft werden","nie-bestrafen"],
 ["ultron soll was lustiges sagn beim timeout","ansagen"],["bot soll die klappe halten","ansage-aus"],["wie sag ich dem jarvis was er machn soll","zuruf"],
 ["ich will vorher ma probiern","ausprobieren"],["was muss ich als erstes tun","start-seite"],["menü auf dem handy","menue"],
 ["wie komm ich zu discord","bereich-wechseln"],["ich will es dunkel","design"],["anderes passwort nehmen","passwort-aendern"],
 ["pw vergessn","passwort-vergessen"],["freund zugang geben","zugang-anlegen"],["ich krieg das nich gespeichert","speichern-grau"],
 ["homepage geht nich auf","nicht-erreichbar"],["neue leute solln begrüst werdn","willkommen"],["jarvis postet im falschen channel","kanaele"],
 ["jarvis soll meine neuen videos teiln","videos-melden"],["im dc sagen wenn ich on bin","stream-melden"],["dc befehle umbenenen","discord-befehle"],
 ["nachrichten farbe","nachricht-farbe"],["nachricht an alle im dc","nachricht-senden"],["geburtstach eintragn","geburtstag-eintragen"],
 ["wan kommt der geburtstags gruss","geburtstag-uhrzeit"],["rolle bei stufe 10 bekommen","stufenrolle"],["was sin des für punkte","was-ist-xp"],
 ["lena 200 xp schenkn","xp-geben"],["doppelte ixpe","doppel-xp"],["mein rang sehn","rang"],
 ["einen vom dc kicken","dc-kicken"],["dc timeout","dc-pause"],["auf dem dc entbannen","dc-entbannen"],
 ["wer hat den server verlasn",["protokoll","abschied"]],["wo sin alle mitglieder","mitglied-suchen"],["was heist vip","wort:VIP"],
 ["was bedeutet embed","wort:Embed"],["ich mecht gern a gewinnspiel starten","gewinnspiel"],["wo stell ich den preis fürs gewinnspiel ein","gewinnspiel"],
 ["gewinnspiel jez aufhörn und auslosn","gewinnspiel-ziehen"],["einer is voll toxisch im stream chat","pause-geben","social-chat"],["dem zuschauer 10 min pause gebn","pause-geben","social-chat"],
 ["timeout zurück nehmen","pause-weg","social-chat"],["jemand im stream sperren","live-bannen"],["bot schreibt nix im twitch chat","jarvis-antwortet-nicht"],
 ["wie tu ich twitch da rein","twitch-verbinden"],["youtube einloggen","youtube-verbinden"],["twitch verbindung is weg","nicht-verbunden"],
 ["den code von twitch eingeben","code-eingeben"],["was is mit tiktok","tiktok"],["einen befehl dazu machen","befehl-neu"],
 ["!discord befehl ändern","befehl-aendern"],["nur subs dürfen den befehl","befehl-wer"],["meinen insta link rein tun","link-speichern","social"],
 ["jarvis soll mein link posten","link-schicken"],["nachricht alle 30 minuten","timer-neu"],["werbung von anderen verbieten","schutz-links"],
 ["schimpfwort liste","schutz-woerter"],["spam einstellen","schutz-spam"],["bot löscht zu fiel","schutz-zu-streng"],
 ["andere texte für die bots","ansagen"],["bots solln weniger reden","ansage-aus"],["testen ob der bot antwortet","ausprobieren"],
 ["wie steht es um die bots","start-seite"],["wo find ich das menü","menue"],["farbe von der seite","design"],
 ["passwort wechseln","passwort-aendern"],["ich weiß mein pw nimmer","passwort-vergessen"],["meinem mod einen zugang machen","zugang-anlegen"],
 ["wer darf was machn","rechte"],["webseite lädt nicht","nicht-erreichbar"],["begrüßungs text ändern","willkommen"],
 ["wo schreibt jarvis hin","kanaele"],["mein neues video im discord zeigen","videos-melden"],["wen ich live geh soll es im discord stehn","stream-melden"],
 ["befehle im discord sind alt","befehle-aktualisieren"],["schönere nachrichten machen","nachricht-gestalten"],["meinen geburtstag eintragen","geburtstag-eintragen"],
 ["um 9 uhr zum geburtstag gratulieren","geburtstag-uhrzeit"],["rolle für aktive","stufenrolle"],["wie krieg ich mehr punkte","was-ist-xp"],
 ["punkte verschenkn","xp-geben"],["doppel punkte event","doppel-xp"],["welcher rang bin ich","rang"],
 ["jemand vom server schmeißen",["dc-kicken","dc-bannen"]],["jemand im discord muten","dc-pause"],["ban im discord wegmachen","dc-entbannen"],
 ["was war los im discord","protokoll"],["einen user suchen","mitglied-suchen"],["was is a kick","wort:Kick"],
 ["was heißt shoutout","wort:Shoutout"]
];
/* Hat nichts mit der Webseite zu tun: Hier darf nie eine sichere Antwort kommen. */
const UNSINN=[
 "wie wird das wetter morgen","was kostet ein auto","pizza bestellen","wer ist bundeskanzler",
 "rechne 5 mal 7","ich habe hunger","wann spielt bayern","schreib mir ein gedicht",
 "welches handy ist gut","wie lange kocht man nudeln","asdfgh jklö","wo ist der nächste bahnhof",
 "wie heißt die hauptstadt von frankreich","mein hund ist krank","was soll ich heute anziehen","rezept für apfelkuchen",
 "wie viel ist ein euro in dollar","ich liebe dich","flugzeug nach spanien buchen","fahrrad reifen flicken",
 "wie werde ich reich","wann ist weihnachten","bla bla bla","fenster putzen",
 "hausaufgaben in mathe","wie groß ist der mond","kaffeemaschine entkalken","minecraft server kaufen",
 "fortnite skin","welche schuhe soll ich kaufen","netflix kündigen","wie alt ist die erde",
 "wo kann man gut essen gehen","wie repariere ich meine waschmaschine","erzähl mir was über dinosaurier","wann fährt der letzte bus",
 "was ist die wurzel aus 81","ich brauche neue schuhe","wie macht man pfannkuchen","wer hat die wm gewonnen",
 "übersetze das auf spanisch","wie lange lebt eine schildkröte","kannst du mir ein lied singen","was läuft heute im fernsehen",
 "gute zahncreme","wie wechsle ich ein rad","horoskop für löwe","aktien kaufen",
 "warum ist der himmel blau","mein rücken tut weh","wie schreibt man eine bewerbung","lottozahlen",
 "wie baue ich ein regal auf","wo gibt es günstige flüge","was reimt sich auf haus","wie viele einwohner hat hamburg",
 "mein auto springt nicht an","empfiehl mir ein buch","wie lange braucht ein ei","wann hat der supermarkt offen",
 "wie lerne ich gitarre","was ist der sinn des lebens","kannst du kochen","warum bellt mein hund",
 "wie bindet man eine krawatte","wer hat das telefon erfunden","ich kann nicht schlafen","wie viel wiegt ein elefant",
 "was ist dein lieblingsessen","wie wird man pilot","kannst du mir geld leihen","wann beginnt der frühling",
 "wo wohnt der papst","wie faltet man ein papierflugzeug","ich will einen hamster","sag mal was auf chinesisch",
 "wie funktioniert ein kühlschrank","welcher tag ist heute","mein zahn tut weh","wie heißt der höchste berg",
 "mach mir einen kaffee","was kostet eine wohnung in wien","wie schnell läuft ein gepard","ich möchte abnehmen",
 "wann ist die nächste mondfinsternis","wie strickt man socken","wo kann ich parken","erklär mir quantenphysik",
 "kennst du gute filme"
];

function fragen(liste){
 const r={richtig:0,vorschlag:0,falsch:[],verfehlt:[]};
 for(const [frage,soll,seite] of liste){
  const a=maschine.suche(frage,{seite,bereich}),ziel=[].concat(soll);
  const ids=a.art==='sicher'?[a.thema.id]:a.art==='wort'?['wort:'+a.wort.wort]:(a.themen||[]).map(t=>t.id);
  const ok=ziel.some(z=>ids.some(id=>id===z||(z.startsWith('wort:')&&id.startsWith(z)))),fest=a.art==='sicher'||a.art==='wort';
  if(ok)fest?r.richtig++:r.vorschlag++;else (fest?r.falsch:r.verfehlt).push(`${frage} -> ${ids.join(', ')||'nichts'} (soll ${ziel.join(' | ')})`);
 }
 return r;
}

test('findet zu vertippten und gesprochenen Fragen das richtige Thema',t=>{
 assert.ok(FRAGEN.length>=80);
 const start=performance.now(),r=fragen(FRAGEN),ms=(performance.now()-start)/FRAGEN.length,n=FRAGEN.length,p=x=>(x/n*100).toFixed(1)+' %';
 t.diagnostic(`${n} Fragen: ${p(r.richtig+r.vorschlag)} gefunden, davon ${p(r.richtig)} direkt und ${p(r.vorschlag)} als Vorschlag; falsch ${r.falsch.length}, nicht gefunden ${r.verfehlt.length}; ${ms.toFixed(1)} ms je Frage`);
 for(const x of [...r.falsch,...r.verfehlt])t.diagnostic(x);
 assert.ok((r.richtig+r.vorschlag)/n>=.95,'weniger als 95 Prozent gefunden');
 assert.ok(r.richtig/n>=.8,'zu selten direkt beantwortet');
 assert.ok(r.falsch.length/n<=.02,'zu oft sicher und falsch');
 assert.ok(ms<60,'zu langsam');
});
test('gibt bei fremden Fragen keine sichere Antwort',t=>{
 const sicher=UNSINN.filter(f=>['sicher','wort'].includes(maschine.suche(f,{bereich}).art)),nichts=UNSINN.filter(f=>maschine.suche(f,{bereich}).art==='nichts');
 t.diagnostic(`${UNSINN.length} fremde Fragen: ${sicher.length} sicher beantwortet, ${nichts.length} mal „Das weiß ich nicht“`);
 assert.deepEqual(sicher,[]);assert.ok(nichts.length/UNSINN.length>=.7);
});
test('fragt nach, wenn es das im Discord und im Live-Chat gibt',()=>{
 const a=maschine.suche('wie sperr ich wen',{bereich});assert.equal(a.art,'auswahl');assert.ok(a.paar);assert.deepEqual(a.themen.map(x=>x.id).sort(),['dc-bannen','live-bannen']);
 assert.equal(maschine.suche('wie sperr ich wen',{bereich,seite:'moderation'}).thema.id,'dc-bannen');
 assert.equal(maschine.suche('wie sperr ich wen',{bereich,seite:'social-chat'}).thema.id,'live-bannen');
});
test('nimmt andere Vorschläge der Spracherkennung dazu',()=>{
 const a=maschine.suche('wie mach ich ein gewinnt spiel ab',{bereich,alternativen:['wie mache ich ein gewinnspiel']});assert.equal(a.art,'sicher');assert.equal(a.thema.id,'gewinnspiel');
});
test('versteht Nachfragen und kurze Sätze',()=>{
 for(const [satz,soll] of [['und wo ist das?','wo'],['wo find ich das','wo'],['wo denn','wo'],['bring mich hin','hin'],['bring mich da hin','hin'],['zeig mal','hin'],['noch mal bitte','nochmal'],['zum beispiel?','beispiel'],['danke','danke'],['danke dir jarvis','danke'],['hallo','hallo'],['ja','ja'],['nein','nein'],['was kann ich hier machen','hier'],['was ist das hier','hier'],
  ['wo steht der code',''],['wie mach ich ein gewinnspiel',''],['zeig mir alle mods',''],['wo ist das menü',''],['danke nachricht einstellen','']])assert.equal(helfer.gespraech(satz),soll,satz);
});
test('Kölner Phonetik und Buchstabendreher stimmen',()=>{
 assert.equal(helfer.koelner('Müller-Lüdenscheidt'),'65752682');assert.equal(helfer.koelner('Wikipedia'),'3412');assert.equal(helfer.koelner('Breschnew'),'17863');
 assert.equal(helfer.abstand('gewinnspiel','gewinnpsiel',3),1);assert.equal(helfer.abstand('abc','xyz',1),2);assert.equal(helfer.norm('Löschen, LOESCHEN!'),'loschen loschen');
});
test('Wissen ist vollständig und einfach geschrieben',()=>{
 assert.ok(wissen.themen.length>=90);const ids=new Set();
 for(const t of wissen.themen){
  assert.ok(!ids.has(t.id),'doppelt: '+t.id);ids.add(t.id);
  assert.ok(t.titel&&t.kurz&&Array.isArray(t.schritte)&&Array.isArray(t.felder)&&t.worte.length>=5,t.id);assert.ok(t.seite===''||SEITEN.includes(t.seite),t.id+': Seite '+t.seite);
  assert.ok(saetze(t.kurz)<=2,t.id+': zu lang: '+t.kurz);assert.ok(t.schritte.length<=4,t.id);
  assert.doesNotMatch([t.titel,t.kurz,...t.schritte,t.beispiel].join(' '),/OAuth|Token|API|Tippfehler|Rechtschreib/i,t.id);
 }
 for(const s of SEITEN.filter(s=>s!=='hilfe'))assert.ok(wissen.themen.some(t=>t.seite===s),'kein Thema zu '+s);
 for(const w of ['Moderator','Pause','Client-ID','XP','Rolle','Forum'])assert.ok(wissen.woerterbuch.some(e=>e.wort.startsWith(w)),w);
});
test('Knöpfe und Felder aus der Hilfe gibt es auf den Seiten wirklich',()=>{
 const eigene=/^(helfer|hilfe-einfach|help)\.js$/,quelle=fs.readdirSync(STATIC).filter(f=>f.endsWith('.js')&&!eigene.test(f)).map(lese).join('\n')+fs.readFileSync(STATIC+'../index.html','utf8');
 const fehlt=wissen.themen.flatMap(t=>t.felder.filter(f=>!/^[#.[]|^input/.test(f)&&!quelle.includes(f)).map(f=>t.id+': '+f));
 assert.deepEqual(fehlt,[],'Beschriftung wurde geändert – bitte auch in helfer-wissen.json ändern');
});
test('jede Seite und jedes i hat eine einfache Erklärung',()=>{
 for(const s of ['start',...SEITEN])assert.ok(hilfe.seiten[s]?.kurz,'Seite '+s);
 const block=lese('help.js').match(/const fields=\{([\s\S]*?)\n \};/)[1],felder=[...block.matchAll(/^ (\w+):/gm)].map(m=>m[1]);assert.ok(felder.length>40);
 for(const f of felder)assert.ok(hilfe.felder[f]?.kurz&&hilfe.felder[f].beispiel,'Feld '+f);
 for(const datei of fs.readdirSync(STATIC).filter(f=>f.endsWith('.js')))for(const m of lese(datei).matchAll(/hilfe:'([a-z][a-z0-9_]*)'/g))assert.ok(hilfe.felder[m[1]],datei+': hilfe '+m[1]);
 for(const [name,h] of [...Object.entries(hilfe.seiten),...Object.entries(hilfe.felder)])assert.ok(saetze(h.kurz)<=2,name+': '+h.kurz);
});
