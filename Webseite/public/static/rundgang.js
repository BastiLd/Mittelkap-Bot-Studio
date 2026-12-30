/* Rundgang: Jarvis führt durch einen Bereich, zeigt auf die Stellen und erklärt sie. Seinen Teil erzählt Ultron selbst.
   Teil 1 sind die Texte und Ziele (läuft auch in Node zum Testen), Teil 2 die Vorführung.
   Starten: ein Element mit data-rundgang="social" (und data-rundgang-ab="links") oder rundgang.starten('social'). */
(function(){
'use strict';

/* ---------- 1. Stationen ---------- */
/* wer = wer spricht (sonst Jarvis). seite = welche Seite offen sein muss. recht = zusätzliches Recht, ohne das es die Station
   nicht gibt. wenn = ob es sie beim jetzigen Stand gibt. ziel = Liste von Möglichkeiten, die erste vorhandene gilt; stehen mehrere
   Auswahlen zusammen, wird alles davon hervorgehoben. vorrang = Auswahlen, die je nach Stand davor kommen. figur = feste Haltung
   (oder zwei), sonst zeigt Jarvis zum Ziel. Alles darf vom Stand abhängen (l, siehe lageAus).
   text: höchstens 170 Zeichen, besser 110. Darunter kommt eins davon: beispiel (kleiner Chat), schritte, jeder (Zeilen für beide,
   Jarvis, Ultron) oder tipp (Frage und Antwort). Höchstens 16 Stationen auf einmal, zusammen etwa drei Minuten. */
const PLATTFORM={twitch:'Twitch',youtube:'YouTube'},NAME={jarvis:'Jarvis',ultron:'Ultron'};
const BASTI='Basti kann es dir erlauben.',VORNE='#s-liste .s-zeile:nth-child(-n+4)';
const und=liste=>liste.length<2?liste[0]||'':liste.slice(0,-1).join(', ')+' und '+liste.at(-1);
/* Etwas ist unter „Verbinden“ abgeschaltet. Wer es darf, liest auch, wo es wieder angeht. */
const aus=l=>`Das ist gerade ausgeschaltet.${l.darf.aufgaben?' Einschalten geht unter „Verbinden“.':''}`;
const SOCIAL=[
 {id:'willkommen',figur:'jarvis-hallo',titel:'Hi, ich bin Jarvis.',text:l=>`Soll ich dir zeigen, was du hier alles machen kannst?${l.ultronAn?' Ultron hilft mir dabei.':''}`},
 {id:'uebersicht',seite:'social',ziel:[['#s-kann'],['#s-start'],['#s-lage']],titel:'Das ist deine Übersicht',
  text:'Hier steht alles, was Ultron und ich können. Tipp einfach auf das, was du brauchst.'},
 {id:'befehle-fertig',seite:'social-befehle',figur:'jarvis-befehl',ziel:[[VORNE],['#s-leer']],titel:l=>l.fertig.length?'Diese Befehle gibt es schon':'So geht ein Befehl',
  text:l=>{
   const wort=l.z==='!'?'Wort mit Rufzeichen':`Wort mit „${l.z}“ davor`,da=l.jarvisAn?l.fertig:l.fertig.slice(0,1);
   if(!l.tut.befehle)return `Schreibt jemand so ein ${wort}, kommt die Antwort von selbst. ${aus(l)}`;
   return `${da.length?`${und(da.map(b=>l.z+b.name))} ${da.length>1?'sind':'ist'} schon da. Schreibt jemand so ein ${wort}, kommt sofort die Antwort.`:`Ein Befehl ist ein ${wort}. Schreibt es jemand in deinen Chat, kommt sofort die Antwort.`}${l.jarvisAn?'':' Gerade antwortet Ultron für mich.'}`;
  },
  beispiel:l=>{const b=l.bsp;return !l.tut.befehle?null:[{von:'Lena',text:l.z+b.name},{bot:l.spricht(b.persona),text:l.ausfuellen(b.reply)}];}},
 {id:'befehle-eigene',seite:'social-befehle',auf:true,vorrang:l=>l.darf.befehle?[]:[['#s-eingebaut']],ziel:[['#s-neu'],[VORNE],['#s-leer']],titel:l=>l.darf.befehle?'Mach eigene Befehle':'Noch mehr Befehle',
  text:l=>l.darf.befehle?'Drück auf „Neuer Befehl“. Schreib ein Wort und deine Antwort. Keine Idee? Weiter unten liegen fertige Vorlagen.':`Die hier sind fest eingebaut, zum Beispiel ${l.z}pause. Eigene anlegen darf dein Zugang noch nicht. ${BASTI}`,
  beispiel:l=>!l.darf.befehle||!l.tut.befehle?null:[{von:'Max',text:l.z+'zeit'},{bot:l.spricht('jarvis'),text:'Ich bin jeden Freitag ab 18 Uhr live.'}]},
 {id:'links',seite:'social-links',figur:'jarvis-ohr',ziel:[['#s-neu','#s-liste'],['#s-neu','#s-leer'],['#s-liste'],['#s-leer']],titel:l=>l.tut.links?'Sag es mir ganz normal':'Deine Links',
  text:l=>`${l.darf.links?'Trag hier deine Links ein.':'Hier stehen die Links.'} ${l.tut.links?'Im Chat schreibst du dann „Jarvis“ und was du willst. Tippfehler machen nichts.':l.jarvisAn?'Deine Befehle können sie dann in den Chat schicken.':'Ich bin gerade aus. Bin ich an, schicke ich sie in deinen Chat.'}`,
  beispiel:l=>!l.tut.links?null:[{von:l.kanal,text:'javis schik ma mein link rein'},{bot:'jarvis',text:`Hier ist der Link: ${l.link}`}]},
 {id:'automatisch',seite:'social-timer',ziel:[['#s-neu','#s-liste'],['#s-neu','#s-leer'],['#s-liste'],['#s-leer']],titel:l=>l.beideAn?'Das schreiben wir von selbst':l.ultronAn?'Das schreibt Ultron von selbst':'Das schreibe ich von selbst',
  text:l=>`Solche Nachrichten kommen immer wieder, solange du live bist. ${!l.tut.automatisch?aus(l):l.darf.timer?'Du sagst, was drinsteht und wie oft.':'Hier siehst du, welche es gibt.'}`,
  beispiel:l=>!l.tut.automatisch?null:[{notiz:'Alle 20 Minuten'},{bot:l.spricht('jarvis'),text:'Kennt ihr schon unseren Discord?'}]},
 {id:'gewinnspiel',seite:'social-gewinnspiel',figur:'jarvis-geschenk',ziel:[['#g-form>.panel','#g-buehne'],['#g-buehne']],titel:l=>l.darf.gewinnspiel?'Verlose etwas':'Gewinnspiele',
  text:l=>!l.tut.gewinnspiel?`Du sagst den Preis und ich lose aus, wer gewinnt. ${l.jarvisAn?aus(l):'Gerade geht das nicht, weil ich aus bin.'}`:l.darf.gewinnspiel?'Schreib den Preis hinein und drück auf „Gewinnspiel starten“. Ich lose dann aus, wer gewinnt.':`Hier siehst du, wenn ein Gewinnspiel läuft. Starten darf dein Zugang noch nicht. ${BASTI}`,
  beispiel:l=>!l.tut.gewinnspiel?null:[{von:'Lena',text:'!mitmachen'},{bot:'jarvis',text:'Glückwunsch @Lena! Du hast gewonnen.'}]},
 /* Ohne Ultron zeigt Jarvis den Live-Chat selbst. */
 {id:'mitlesen',seite:'social-chat',recht:'social.view.chat',wenn:l=>!l.ultronAn,ziel:[['.s-chat']],titel:'Dein Live-Chat',
  text:l=>`Hier liest du mit, was die Leute schreiben.${l.darf.sagen&&l.jarvisAn?' Unten kannst du mich etwas schreiben lassen.':''}`},
 {id:'ultron',wer:'ultron',figur:l=>l.ultronAn?'ultron-hallo':'ultron-denken',titel:'Hi, ich bin Ultron.',
  text:l=>l.ultronAn?'Ich passe auf deinen Chat auf. Ich lösche Spam und gebe Pausen, wenn jemand stört.':`Ich schütze deinen Chat vor Spam. Gerade bin ich aus. ${l.darf.bots?'Willst du mich dabeihaben? Dann schalt mich unter „Verbinden“ ein.':'Basti kann mich einschalten.'}`},
 {id:'schutz',wer:'ultron',seite:'social-schutz',wenn:l=>l.ultronAn,figur:'ultron-schild',ziel:[['.s-filter-paar:has([data-filter-an=links])'],['.s-filter']],titel:'Was stört, lösche ich',
  text:l=>{
   const dann=l.tut.pausen?' Wer weitermacht, bekommt eine Pause.':'';
   if(!l.schutzTask)return `Fremde Links und böse Wörter kann ich löschen. ${aus(l)}`;
   if(l.linkSchutz&&l.wortSchutz)return `Fremde Links lösche ich. ${l.darf.schutz?'Böse Wörter auch, du sagst mir welche.':'Böse Wörter von der Liste auch.'}${dann}`;
   if(l.linkSchutz)return `Fremde Links lösche ich. Böse Wörter lasse ich gerade stehen.${dann}`;
   if(l.wortSchutz)return `Böse Wörter lösche ich. Fremde Links lasse ich gerade stehen.${dann}`;
   return `Fremde Links und böse Wörter kann ich löschen. ${l.darf.schutz?'Schalt hier ein, was du willst.':'Das ist gerade ausgeschaltet.'}`;
  },
  beispiel:l=>!l.schutzTask||!l.linkSchutz?null:[{von:'Tom',text:'geht mal auf billige-follower.example',weg:true},{bot:'ultron',text:'@Tom, diese Nachricht habe ich entfernt: fremder Link'}]},
 {id:'chat',wer:'ultron',seite:'social-chat',recht:'social.view.chat',wenn:l=>l.ultronAn,figur:'ultron-stopp',ziel:[['.s-chat']],titel:'Dein Live-Chat',
  text:l=>!l.tut.pausen?`Hier liest du mit. Pausen kann ich auch geben. ${aus(l)}`:l.darf.pause?`Hier liest du mit. Nervt jemand? Drück bei ihm auf „Pause“${l.hoert?' oder sag es mir':''}.`:`Hier liest du mit, was die Leute schreiben. Pausen geben darf dein Zugang noch nicht. ${BASTI}`,
  beispiel:l=>l.darf.pause&&l.hoert&&l.tut.pausen?[{von:l.kanal,text:'ultron gib max 5 min pause'},{bot:'ultron',text:'@Max hat jetzt 5 Minuten Pause.'}]:null},
 {id:'texte',wer:'ultron',seite:'social-stimme',wenn:l=>l.ultronAn,figur:'ultron-denken',ziel:[['.s-ansagen:has([data-ansage=pause_start]) .s-zeile:nth-child(-n+4)'],['.s-ansagen']],titel:l=>l.jarvisAn?'Das sagen Jarvis und ich':'Das sage ich im Chat',
  text:l=>l.darf.texte?'Gefällt dir ein Satz nicht? Tipp drauf und schreib ihn um. Der Schalter macht ihn ganz aus.':'Hier liest du alle Sätze für den Chat. Man kann jeden davon ändern.'},
 {id:'wer-macht-was',seite:'social-verbinden',ziel:[['.fg-bots','.fg-schalter'],['.fg-bots'],['.s-platt-paar']],titel:'Wer macht was?',
  text:l=>`Ich helfe im Chat. Ultron beschützt ihn. ${l.darf.bots?'Tipp oben auf einen von uns. Darunter schaltest du ihn ein oder aus.':'Tipp oben auf einen von uns. Dann siehst du, was er macht.'}`,
  tipp:l=>!l.darf.bots?{logo:'youtube',frage:'Auf YouTube nur Jarvis?',antwort:`Das geht. ${BASTI}`}
   :!l.jarvisAn&&!l.ultronAn?{frage:'Gerade sind wir beide aus.',antwort:'Schalte hier ein, wen du haben willst.'}
   :!l.ultronAn?{frage:'Du willst Ultron auch?',antwort:'Dann tipp oben auf Ultron und schalte ihn ein. Bis dahin bleibt Spam stehen.'}
   :!l.jarvisAn?{frage:'Du willst mich auch?',antwort:'Dann tipp oben auf Jarvis und schalte mich ein.'}
   :l.bot.ultron.aus.length?{logo:l.bot.ultron.aus[0],frage:`Auf ${PLATTFORM[l.bot.ultron.aus[0]]} ist Ultron gerade aus.`,antwort:'Spam bleibt dort stehen. Du kannst ihn hier wieder einschalten.'}
   :l.bot.jarvis.aus.length?{logo:l.bot.jarvis.aus[0],frage:`Auf ${PLATTFORM[l.bot.jarvis.aus[0]]} bin ich gerade aus.`,antwort:'Links und Gewinnspiele gibt es dort nicht. Du kannst mich hier wieder einschalten.'}
   :{logo:'youtube',frage:'Du willst auf YouTube nur Jarvis?',antwort:'Dann tipp auf Ultron und schalte ihn hier aus. Spam bleibt dort dann stehen.'}},
 {id:'ausprobieren',seite:'social-probe',art:'probe',nutzbar:true,wenn:l=>saetze(l).length>0,ziel:[['.s-probe-kopf','#u-liste'],['#u-liste'],['.s-probe']],titel:'Ausprobieren: Jetzt du!',
  text:'Tipp auf einen Satz oder schreib selbst etwas. Niemand sieht es.',danach:'Super! Genau so geht es in deinem echten Chat.'},
 /* Ist schon alles verbunden, hat hier nur noch zu tun, wer selbst verbinden darf. */
 {id:'freigeben',seite:'freigaben',figur:'jarvis-schluessel',frisch:true,wenn:l=>!l.verbunden.length||l.darf.verbinden||l.darf.zugang,ziel:[['.fg-tabs','.fg-schritte'],['.fg-tabs'],['.fg']],
  titel:l=>l.app||l.verbunden.length?'Freigeben: schon erledigt':l.bereit?'Freigeben: Das machst du':'So geht das Freigeben',
  text:l=>l.verbunden.length?`${und(l.verbunden)} ${l.verbunden.length>1?'haben':'hat'} uns schon hereingelassen. ${l.auch?`Willst du auch ${l.auch}? Hier stehen die Schritte.`:'Hier stehen die Schritte, falls du sie noch einmal brauchst.'}`:l.app?'Das hast du schon. Hier stehen die Schritte, falls du sie noch einmal brauchst.':!l.darf.verbinden?`Twitch und YouTube müssen uns erst hereinlassen. Dein Zugang darf das noch nicht machen. ${BASTI}`:!l.bereit?'Twitch und YouTube müssen uns erst hereinlassen. Das macht Basti für dich. Danach kannst du verbinden.':`Twitch oder YouTube muss uns erst hereinlassen.${l.handy?' Am PC geht das leichter.':''}`,
  jeder:l=>l.verbunden.length||l.app||!l.bereit?null:[{wer:'beide',text:'Mach diese Schritte. Einmal reicht.'},...Object.keys(NAME).map((b,i)=>({wer:b,text:!l.bot[b].an.length?'Nichts. Er ist gerade aus.':i&&l.jarvisAn?'Genauso, wenn du willst.':'Eigener Name, wenn du willst.'}))]},
 {id:'verbinden',seite:'social-verbinden',figur:'jarvis-stecker',frisch:true,vorrang:l=>l.nurYoutube?[['[data-platt=youtube]']]:[],ziel:[['[data-platt=twitch]'],['.s-platt-paar']],
  titel:l=>l.verbunden.length?'Verbinden: schon erledigt':l.bereit?'Verbinden: Das machst du':'So geht das Verbinden',
  text:l=>l.verbunden.length?`${und(l.verbunden)} ${l.verbunden.length>1?'sind':'ist'} verbunden. ${l.darf.trennen?'Hier kannst du das auch wieder trennen.':'Hier siehst du immer, ob alles klappt.'}`:!l.darf.verbinden?'Hier wird der Kanal mit uns verbunden. Dein Zugang darf das noch nicht. Du siehst aber, ob es geklappt hat.':!l.bereit?`Zuerst muss Basti hier etwas eintragen. Danach drückst du auf „Mit ${l.nurYoutube?'YouTube':'Twitch'} verbinden“.`:`Das ist der letzte Schritt.${l.beideAn?' Er gilt für uns beide.':''}`,
  schritte:l=>l.verbunden.length||!l.bereit?null:[l.app?'Die Client-ID ist schon eingetragen.':'Füg die Client-ID ein. Die bekommst du beim Freigeben.',`Drück auf „Mit ${l.nurYoutube?'YouTube':'Twitch'} verbinden“.`,'Bestätige dort den Code. Fertig.']},
 {id:'fertig',seite:'social',art:'fertig',figur:l=>l.ultronAn?['jarvis-froh','ultron-froh']:'jarvis-froh',frisch:true,titel:'Geschafft! Jetzt kennst du alles.',
  text:l=>!l.verbunden.length?`Das ist noch offen. ${l.sind?`Danach ${l.sind} in deinem Chat.`:'Dann geht es los.'}`
   :!l.aktiv?`Dein Kanal ist verbunden. Ultron und ich sind gerade ausgeschaltet. ${l.darf.anaus?'Ganz unten auf der Übersicht schaltest du uns ein.':'Basti kann uns einschalten.'}`
   :!l.sind?`Dein Kanal ist verbunden. Ultron und ich sind aber beide aus. ${l.darf.bots?'Einschalten geht unter „Verbinden“.':'Basti kann uns einschalten.'}`
   :!l.botAn?`Dein Kanal ist verbunden. Nur der Chat-Bot ist gerade aus. Sobald er läuft, ${l.sind} dabei.`
   :l.live?`Du bist gerade live. ${l.beideAn?'Ultron und ich sind':l.jarvisAn?'Ich bin':'Ultron ist'} schon in deinem Chat.`:`Alles ist bereit. Geh live, dann ${l.sind} dabei.`}
];
const TOUREN={social:{recht:'social.view',bereich:'social',ort:'Übersicht',knopf:'Jarvis zeigt dir alles',stationen:SOCIAL}};
const POSEN=['jarvis-hallo','jarvis-zeigen','jarvis-denken','jarvis-froh','jarvis-hoch','jarvis-runter','jarvis-befehl','jarvis-ohr','jarvis-geschenk','jarvis-schluessel','jarvis-stecker','ultron-hallo','ultron-stopp','ultron-denken','ultron-froh','ultron-schild'];
/* Fertige Sätze zum Ausprobieren: wer schreibt, was er schreibt und wo. Nur solche, auf die gerade wirklich eine Antwort kommt.
   Die Pause bekommt Lisa: Als Zuschauer schreibt man dort als Max, und der soll danach noch schreiben können. */
function saetze(l){
 const j=l.bot.jarvis.an[0],u=l.bot.ultron.an[0],b=l.bsp,wo=[...new Set([...l.bot.jarvis.an,...l.bot.ultron.an])].find(p=>!b.platforms?.length||b.platforms.includes(p));
 return [l.tut.links&&l.links?['besitzer','javis schik ma mein link rein',j]:l.plaudert&&j&&['alle','jarvis erzähl mal einen witz',j],l.tut.befehle&&wo&&['alle',l.z+b.name,wo],
  l.hoert&&l.tut.pausen&&['besitzer','ultron gib lisa 5 min pause',u],l.schutzTask&&l.linkSchutz&&['alle','geht mal auf https://billige-follower.example',u]].filter(Boolean).slice(0,3);
}
/* Was man können muss, damit ein Text „du“ sagt und nicht nur „hier sieht man“. */
const RECHT={befehle:'social.befehle.neu',links:'social.links.neu',timer:'social.timer.neu',schutz:'social.schutz.regeln',texte:'social.texte',sagen:'social.sagen',pause:'social.pause.kurz',gewinnspiel:'social.gewinnspiel.starten',bots:'social.bots.schalten',aufgaben:'social.bots.aufgaben',anaus:'social.anaus',verbinden:'social.verbinden.twitch',zugang:'social.zugang',trennen:'social.trennen'};
const wert=(v,l)=>typeof v==='function'?v(l):v;
/* Welche Stationen jemand sieht: Seite erlaubt, Recht da und zum Stand passend. */
const stationenFuer=(stationen,l,seiteErlaubt=()=>true,darfRecht=()=>true)=>stationen.filter(s=>(!s.seite||seiteErlaubt(s.seite))&&(!s.recht||darfRecht(s.recht))&&(!s.wenn||s.wenn(l)));
const sprecher=s=>s?.wer||'jarvis';
/* Alles, was auf der Karte steht. Spricht danach der andere, sagt er es an. */
function teileVon(liste,i,l){
 const s=liste[i],da=liste[i+1]&&sprecher(liste[i+1])!==sprecher(s)?sprecher(liste[i+1]):'';
 return {wer:sprecher(s),titel:wert(s.titel,l),text:wert(s.text,l),schritte:wert(s.schritte,l),jeder:wert(s.jeder,l),tipp:wert(s.tipp,l),beispiel:wert(s.beispiel,l),
  danach:da&&{wer:da,text:da==='ultron'?'Jetzt ist Ultron dran.':'Jetzt macht Jarvis weiter.'}};
}

/* Aus dem Stand vom Server wird das, was die Texte brauchen. Ohne Stand gelten die normalen Vorgaben. */
function lageAus(S,darfRecht,{probiert=false,handy=false}={}){
 const s=S?.settings||{},z=s.befehlszeichen||'!',links=S?.links||[],haupt=links.find(x=>x.main)||links[0],kurz=u=>String(u||'').replace(/^https?:\/\/(www\.)?/,'').replace(/\/$/,'');
 const kanalSlot=(S?.connections||[]).filter(c=>c.role==='kanal'),dran=kanalSlot.filter(c=>c.status==='verbunden'&&PLATTFORM[c.platform]).map(c=>c.platform),verbunden=dran.map(p=>PLATTFORM[p]);
 const kanal=s.kanalname||kanalSlot.find(c=>c.account_name)?.account_name||'Du',werte={user:'Lena',ziel:'Max',text:'Max',kanal:kanal==='Du'?'Dein Kanal':kanal,titel:'Wir bauen eine Burg',spiel:'Minecraft',laufzeit:'1 Stunde und 20 Minuten',zuschauer:'42',anzahl:'7'};
 const kern=t=>String(t||'').toLowerCase().replace(/[^a-z0-9äöüß]/g,''),linkVon=n=>links.find(x=>[x.name,...(x.words||[])].some(w=>kern(w)===kern(n)));
 const ausfuellen=text=>{const t=String(text||'').replace(/\{([^{}]{1,40})\}/g,(_,n)=>{if(n.startsWith('link:')){const l=linkVon(n.slice(5));return l?kurz(l.url):'(dein Link)';}const zufall=n.match(/^zufall:\s*(\d+)/);return zufall?zufall[1]:werte[n]??'…';});return t.length>110?t.slice(0,107).trimEnd()+' …':t;};
 const linksDa=b=>[...String(b.reply).matchAll(/\{link:([^{}]+)\}/g)].every(m=>linkVon(m[1]));
 // Wo wer mitmacht. Ist schon etwas verbunden, zählt nur das. „Nur YouTube, und dort nur Jarvis“ heißt dann: Ultron ist aus.
 const plaetze=dran.length?dran:Object.keys(PLATTFORM),istAn=(b,p)=>s.bots?.[p]?.[b]!==false,bot=Object.fromEntries(Object.keys(NAME).map(b=>[b,{an:plaetze.filter(p=>istAn(b,p)),aus:plaetze.filter(p=>!istAn(b,p))}]));
 const jarvisAn=bot.jarvis.an.length>0,ultronAn=bot.ultron.an.length>0,beideAn=jarvisAn&&ultronAn,hoert=s.zuruf_aktiv!==false,plaudert=s.plaudern_aktiv!==false,aufgabe=k=>s.aufgaben?.[k]!==false;
 const tut={befehle:aufgabe('befehle')&&(jarvisAn||ultronAn),automatisch:aufgabe('automatisch')&&(jarvisAn||ultronAn),links:aufgabe('links')&&jarvisAn&&(hoert||plaudert),gewinnspiel:aufgabe('gewinnspiel')&&jarvisAn,pausen:aufgabe('pausen')&&ultronAn};
 // Was einer sagen soll, der gerade aus ist, sagt der andere.
 const spricht=b=>bot[b]?.an.length||!jarvisAn&&!ultronAn?b:b==='ultron'?'jarvis':'ultron';
 // Zuerst die bekannten Befehle, die jeder benutzen darf. Fehlt einem noch der Link, kommt er zuletzt.
 const reihe=['discord','laufzeit','titel','spiel'],offen=(S?S.commands||[]:reihe.slice(0,2).map(name=>({name,enabled:true,level:'alle',persona:'jarvis',reply:name==='discord'?'Hier geht’s zu unserem Discord: {link:discord}':'{kanal} ist seit {laufzeit} live.'}))).filter(b=>b.enabled!==false&&(b.level||'alle')==='alle');
 const rang=b=>{const i=reihe.indexOf(b.name);return (i<0?9:i)+(linksDa(b)?0:20);},sortiert=[...offen].sort((a,b)=>rang(a)-rang(b)),fertig=sortiert.slice(0,2);
 // Das Beispiel soll so im Chat passieren: ohne fehlenden Link und ohne Namen dahinter.
 const bsp=sortiert.find(b=>!/\{(ziel|text)\}/.test(b.reply)&&linksDa(b))||fertig[0]||{name:'laufzeit',persona:'jarvis',reply:'{kanal} ist seit {laufzeit} live.'};
 const darf=Object.fromEntries(Object.entries(RECHT).map(([k,r])=>[k,!!darfRecht(r)]));const nurYt=!darf.verbinden&&!!darfRecht('social.verbinden.youtube');darf.verbinden||=nurYt;
 const apps=Object.entries(S?.apps||{}).filter(([,a])=>a?.client_id).map(([p])=>p),nurYoutube=verbunden.length?!verbunden.includes('Twitch'):nurYt||apps.length===1&&apps[0]==='youtube';
 // Welche Plattform noch dazukommen könnte, wenn dieser Zugang sie auch verbinden darf.
 const rest=Object.keys(PLATTFORM).filter(p=>!dran.includes(p)),auch=dran.length&&rest.length&&darfRecht('social.verbinden.'+rest[0])?PLATTFORM[rest[0]]:'';
 return {z,fertig,bsp,handy,nurYoutube,auch,botAn:!S||!!S.worker?.online,aktiv:s.aktiv!==false,live:Object.values(S?.worker?.live||{}).some(x=>x?.live),
  bot,jarvisAn,ultronAn,beideAn,tut,spricht,sind:beideAn?'sind Ultron und ich':jarvisAn?'bin ich':ultronAn?'ist Ultron':'',
  schutzTask:aufgabe('schutz')&&ultronAn,linkSchutz:s.schutz?.links?.aktiv!==false,wortSchutz:s.schutz?.woerter?.aktiv!==false,wortFehlt:Array.isArray(s.schutz?.woerter?.liste)&&!s.schutz.woerter.liste.length,
  ohneLink:S?.links&&offen.find(b=>!linksDa(b))?.name||'',links:links.length,hoert,plaudert,kanal,link:haupt?kurz(haupt.url):'discord.gg/…',verbunden,app:apps.length>0,bereit:darf.verbinden&&(apps.length>0||darf.zugang),wartet:(S?.connections||[]).some(c=>c.status==='wartet'),probiert,darf,ausfuellen};
}
/* Was am Ende noch offen ist, für beide und für jeden einzeln, und welcher Knopf dann der richtige ist. f = nichts mehr zu tun. */
function abschluss(l,seiteErlaubt=()=>true){
 const da=l.verbunden.length>0,ort=b=>und(l.bot[b].aus.map(p=>PLATTFORM[p])),teils=b=>l.bot[b].aus.length?` Auf ${ort(b)} ist er aus.`:'';
 const ausText=l.darf.bots?'Ist aus. Einschalten geht unter „Verbinden“.':'Ist aus. Basti kann ihn einschalten.';
 const zeilen=[
  {wer:'beide',f:da,ziel:l.bereit&&(l.app?'social-verbinden':'freigaben'),text:da?`${und(l.verbunden)} ${l.verbunden.length>1?'sind':'ist'} verbunden.`:!l.darf.verbinden?'Der Kanal ist noch nicht verbunden. Das kann Basti machen.':!l.bereit?'Zuerst muss Basti etwas eintragen. Dann kannst du verbinden.':l.app?'Du musst nur noch verbinden.':'Freigeben und verbinden.'},
  !l.jarvisAn?{wer:'jarvis',f:false,ziel:l.darf.bots&&'social-verbinden',text:ausText}
   :!l.tut.befehle&&!l.tut.links&&!l.tut.gewinnspiel&&!l.tut.automatisch?{wer:'jarvis',f:false,ziel:l.darf.aufgaben&&'social-verbinden',text:'Seine Aufgaben sind ausgeschaltet.'}
   :l.ohneLink&&l.tut.befehle?{wer:'jarvis',f:false,ziel:l.darf.links&&'social-links',text:`Bei ${l.z}${l.ohneLink} fehlt noch dein Link.`}
   :{wer:'jarvis',f:true,text:(da?'Bereit.':'Ist eingeschaltet.')+teils('jarvis')},
  !l.ultronAn?{wer:'ultron',f:false,ziel:l.darf.bots&&'social-verbinden',text:ausText}
   :!l.schutzTask?{wer:'ultron',f:false,ziel:l.darf.aufgaben&&'social-verbinden',text:'Der Schutz ist ausgeschaltet.'}
   :!l.linkSchutz&&!l.wortSchutz?{wer:'ultron',f:false,ziel:l.darf.schutz&&'social-schutz',text:'Der Schutz ist ausgeschaltet.'}
   :l.wortSchutz&&l.wortFehlt&&l.darf.schutz?{wer:'ultron',f:false,ziel:'social-schutz',text:'Sag ihm noch, welche Wörter verboten sind.'}
   :{wer:'ultron',f:true,text:(da?'Bereit.':'Ist eingeschaltet.')+teils('ultron')}
 ].map(x=>({...x,ziel:!x.f&&x.ziel&&seiteErlaubt(x.ziel)?x.ziel:''}));
 const weg=da?(l.darf.befehle?['social-befehle','Eigenen Befehl anlegen']:['social-chat','Chat ansehen']):!l.bereit?(l.probiert||!saetze(l).length?null:['social-probe','Ausprobieren']):l.app?['social-verbinden','Jetzt verbinden']:['freigaben','Jetzt freigeben'];
 return {zeilen,weg:weg&&seiteErlaubt(weg[0])?weg:null};
}
/* Vorlesen: Befehle und Adressen so, dass man sie hören kann. Heraus kommt, wer was sagt. Was ein Bot im Chat antwortet, sagt er selbst. */
const horbar=t=>String(t||'').replace(/(^|\s)!(?=[a-zäöüß])/gi,'$1Ausrufezeichen ').replace(/https?:\/\/\S+|(?<![\w@])[\w-]+(?:\.[\w-]+)*\.(?:com|gg|tv|at|de|be|example)\b(?:\/\S*)?/gi,'dein Link').replace(/\(dein Link\)/g,'dein Link').replace(/@(?=\w)/g,'').replace(/[„“…]/g,'').replace(/\s+/g,' ').trim();
const satz=t=>{const x=horbar(t);return !x||/[.!?:]$/.test(x)?x:x+'.';};
const FUER={beide:'Für beide',jarvis:'Für Jarvis',ultron:'Für Ultron'};
function sprechteile({wer='jarvis',titel,text,schritte,jeder,tipp,beispiel,danach}){
 const alle=[[wer,titel],[wer,text],...(schritte||[]).map((s,i)=>[wer,`${['Erstens','Zweitens','Drittens'][i]||'Dann'}: ${s}`]),...(jeder||[]).map(z=>[wer,`${FUER[z.wer]}: ${z.text}`]),...(tipp?[[wer,tipp.frage],[wer,tipp.antwort]]:[]),
  ...(beispiel?[[wer,'Zum Beispiel:'],...beispiel.flatMap((b,i,liste)=>b.notiz?[[wer,b.notiz+':']]:b.bot?[...(liste[i-1]?.notiz?[]:[[wer,b.bot===wer?'Ich antworte:':`${NAME[b.bot]} antwortet:`]]),[b.bot,b.text]]:[[wer,`${b.von==='Du'?'Du schreibst':b.von+' schreibt'}: ${b.text}`]])]:[]),...(danach?[[wer,danach.text]]:[])];
 return alle.map(([w,t])=>({wer:w,text:satz(t)})).filter(x=>x.text).reduce((l,x)=>{if(l.at(-1)?.wer===x.wer)l.at(-1).text+=' '+x.text;else l.push(x);return l;},[]);
}
const sprechtext=teile=>sprechteile(teile).map(x=>x.text).join(' ');

if(typeof module==='object'&&module.exports){module.exports={TOUREN,POSEN,RECHT,PLATTFORM,saetze,lageAus,stationenFuer,teileVon,abschluss,wert,sprecher,sprechteile,sprechtext,horbar};return;}

/* ---------- 2. Vorführung ---------- */
const BILD={zu:'<path d="m6 6 12 12M18 6 6 18"/>',ton:'<path d="M4 10v4h4l6 4V6l-6 4zM17.500 9a4 4 0 0 1 0 6M20 6.500a8 8 0 0 1 0 11"/>',hin:'<path d="m9 5 7 7-7 7"/>',stumm:'<path d="M4 10v4h4l6 4V6l-6 4zM17.500 9.500l4 5m0-5-4 5"/>',haken:'<path d="m5 12.500 4.500 4.500L19 7.500"/>',senden:'<path d="M4 12 20 5l-5 15-3.500-6z"/>'};
const schmal=matchMedia('(max-width:800px),(max-height:520px) and (pointer:coarse)');
const ruhig=()=>matchMedia('(prefers-reduced-motion:reduce)').matches||document.documentElement.dataset.reducedMotion==='true';
const warten=ms=>new Promise(r=>setTimeout(r,ms)),klemme=(v,a,b)=>Math.max(a,Math.min(b,v));
const sichtbar=el=>{const r=el.getBoundingClientRect();return r.width>0&&r.height>0;};
const helferOffen=()=>document.body.classList.contains('helfer-offen');
let lauf=null,bild=0;

/* --- Gemerktes: gesehen (am Konto) und wo jemand stehen geblieben ist (auf diesem Gerät) --- */
const lokal=()=>'rundgang-gesehen:'+(currentUser?.id||'');
function lokalListe(){try{const l=JSON.parse(localStorage.getItem(lokal())||'[]');return Array.isArray(l)?l:[];}catch(e){return [];}}
const amKonto=id=>(currentUser?.preferences?.tours||[]).includes(id);
const gesehen=id=>amKonto(id)||lokalListe().includes(id);
async function merkeGesehen(id){
 if(!currentUser||amKonto(id))return;
 try{localStorage.setItem(lokal(),JSON.stringify([...new Set([...lokalListe(),id])]));}catch(e){/* Privater Modus */}
 const wer=currentUser.id,tours=[...new Set([...(currentUser.preferences?.tours||[]),id])];
 try{const r=await api('/api/preferences',{method:'PATCH',body:JSON.stringify({tours})});if(currentUser?.id===wer&&r.user)currentUser=r.user;}catch(e){/* Dann gilt es nur auf diesem Gerät. Beim nächsten Mal wird es noch einmal versucht. */}
}
const HALT='rundgang-halt',speicher=art=>{try{return window[art];}catch(e){return null;/* Privater Modus */}};
/* In diesem Fenster geht es nach dem Neuladen gleich weiter. In einem neuen Fenster, auch Tage später, erst auf Knopfdruck (aus). */
function halt(){
 for(const art of ['sessionStorage','localStorage'])try{const h=JSON.parse(speicher(art)?.getItem(HALT)||'null');if(h&&h.wer===currentUser?.id&&TOUREN[h.id]?.stationen.some(s=>s.id===h.station))return art==='localStorage'?{...h,aus:true}:h;}catch(e){/* Dann eben von vorn */}
 return null;
}
function haltSetzen(h){for(const art of ['sessionStorage','localStorage'])try{if(h)speicher(art)?.setItem(HALT,JSON.stringify({...h,wer:currentUser?.id}));else speicher(art)?.removeItem(HALT);}catch(e){/* Privater Modus */}}

/* --- Vorlesen: dieselben Regeln und derselbe Merker wie bei „Frag Jarvis“ --- */
const kannReden='speechSynthesis' in window&&'SpeechSynthesisUtterance' in window,helferTon=()=>$('#helfer-immer');
const immer=()=>{if(!kannReden)return false;const b=helferTon();if(b)return b.getAttribute('aria-pressed')==='true';try{return localStorage.getItem('helfer-immer-vorlesen')==='1';}catch(e){return false;}};
let liest=null,tonGesagt=false;
/* Jarvis klingt wie bei „Frag Jarvis“. Ultron bekommt eine andere deutsche Stimme vom Gerät, am liebsten eine tiefe. Gibt es nur eine, spricht er damit tiefer. */
function stimme(wer){
 const d=speechSynthesis.getVoices().filter(v=>v.lang.replace('_','-').toLowerCase().startsWith('de')),eins=d.find(v=>v.localService&&/^de[-_]de/i.test(v.lang))||d.find(v=>v.localService)||d[0]||null;
 if(wer!=='ultron')return {v:eins,hoehe:1,tempo:.98};
 const andere=d.filter(v=>v!==eins&&v.voiceURI!==eins.voiceURI&&(v.localService||!eins.localService)),zwei=andere.find(v=>/stefan|conrad|killian|markus|martin|viktor|yannick|klaus|ralf|florian|bernd|christoph|jonas|\bmale|männlich/i.test(v.name))||andere.find(v=>/^de[-_]de/i.test(v.lang))||andere[0];
 return zwei?{v:zwei,hoehe:.85,tempo:.95}:{v:eins,hoehe:.55,tempo:.95};
}
function schweig(){const l=liest;liest=null;if(l){clearTimeout(l.uhr);speechSynthesis.cancel();}}
/* teile = wer was sagt, siehe sprechteile */
function lies(teile){
 if(!kannReden)return;schweig();const saetze=teile.flatMap(({wer,text})=>(text.match(/[^.!?:]+[.!?:]*\s*/g)||[]).map(s=>[wer,s.trim()]).filter(x=>x[1])),l=liest={uhr:0,alle:[]};
 const naechster=()=>{
  if(liest!==l)return;const [wer,s]=saetze.shift()||[];if(!s){liest=null;return;}
  const u=new SpeechSynthesisUtterance(s),{v,hoehe,tempo}=stimme(wer);u.lang='de-DE';if(v)u.voice=v;u.rate=tempo;u.pitch=hoehe;l.alle.push(u);let los=false;
  u.onstart=()=>{los=true;clearTimeout(l.uhr);l.uhr=setTimeout(naechster,4000+s.length*140);};
  u.onend=()=>{clearTimeout(l.uhr);naechster();};u.onerror=()=>{clearTimeout(l.uhr);if(liest===l)liest=null;};
  // Am iPhone mit Stumm-Schalter fängt es nie an und meldet auch keinen Fehler.
  l.uhr=setTimeout(()=>{if(los||liest!==l)return;schweig();if(!tonGesagt){tonGesagt=true;toast('Kein Ton? Schalte den Stumm-Modus aus und mach lauter.');}},2600);
  speechSynthesis.speak(u);
 };
 // Kurz warten: Das Abbrechen davor meldet sich erst gleich, sonst schneidet es den neuen Satz ab.
 l.uhr=setTimeout(naechster,170);
}
/* Schaltet das Vorlesen für alles um. „Frag Jarvis“ sagt dabei kurz Bescheid, danach kommt die Station. */
function tonUmschalten(){
 const l=lauf,an=!immer(),b=helferTon();schweig();
 if(b)b.click();else try{localStorage.setItem('helfer-immer-vorlesen',an?'1':'0');}catch(e){/* Privater Modus */}
 tonZeigen();if(!an)return;const nr=l.nr;let n=0;
 const uhr=setInterval(()=>{if(lauf!==l||l.nr!==nr||!immer()){clearInterval(uhr);return;}if(++n<4||(speechSynthesis.speaking||speechSynthesis.pending)&&n<45)return;clearInterval(uhr);vorlesen();},130);
}
function vorlesen(){if(lauf?.sagt&&immer()&&!document.hidden)lies(lauf.sagt);}
function tonZeigen(){for(const b of $$('[data-rg=ton]',lauf?.wurzel)){const an=immer();b.setAttribute('aria-pressed',String(an));$('span',b).textContent=b.dataset.lang?(an?'Ich lese dir alles vor':'Lies mir alles vor'):'Vorlesen';$('svg',b).outerHTML=svgIcon(BILD[an?'ton':'stumm']);b.title=an?'Ich lese dir jede Station vor. Drücken zum Ausschalten.':'Drücken, dann lese ich dir jede Station vor.';}}

/* --- Aufbau und Abbau --- */
const knopf=(tun,text,klasse,mehr='')=>`<button type="button" class="${klasse}" data-rg="${tun}" ${mehr}>${esc(text)}</button>`;
function aufbauen(id,daten){
 const t=TOUREN[id],w=document.createElement('div');w.className='rg';w.id='rundgang';w.dataset.art='';
 w.innerHTML=`<div class="rg-decke dunkel"></div><div class="rg-loch" hidden></div>
 <section class="rg-karte" role="dialog" aria-modal="true" aria-labelledby="rg-titel" tabindex="-1"><div class="rg-figur" aria-hidden="true"><div class="rg-bild"></div><b class="rg-name"></b></div>
 <div class="rg-blase"><header class="rg-kopf"><div class="rg-stand"><span class="rg-zahl"></span><span class="rg-balken" aria-hidden="true"><i></i></span></div>${kannReden?`<button type="button" class="quiet rg-ton" data-rg="ton" aria-pressed="false">${svgIcon(BILD.stumm)}<span></span></button>`:''}<button type="button" class="icon-button rg-zu" data-rg="zu" aria-label="Rundgang beenden" title="Rundgang beenden">${svgIcon(BILD.zu)}</button></header>
 <div class="rg-inhalt" aria-live="polite"></div><footer class="rg-fuss"></footer></div></section>`;
 const platz=document.createElement('div');platz.className='rg-platz';$('.main-wrap').append(platz);$('#app').append(w);document.body.classList.add('rg-an');$('#toast').hidden=true; // Eine alte Meldung gehört nicht hierher.

 lauf={id,t,wurzel:w,karte:$('.rg-karte',w),loch:$('.rg-loch',w),decke:$('.rg-decke',w),platz,daten,vorher:document.activeElement,ansicht,liste:stationenFuer(t.stationen,lageAus(daten,can),pageAllowed,can),i:-1,s:null,nr:0,soll:page,el:[],elZeit:0,ort:null,rechteck:null,weg:null,offen:[],beobachter:null,bild:'',sagt:''};
 w.addEventListener('click',klick);w.addEventListener('submit',e=>{e.preventDefault();probeTippen(e.target);});
 document.addEventListener('keydown',taste,true);document.addEventListener('focusin',fokus);addEventListener('resize',gedreht);addEventListener('scroll',gerollt,{passive:true});
 for(const art of ['resize','scroll'])window.visualViewport?.addEventListener(art,tastatur);
 // Wischen soll währenddessen weder das Menü öffnen noch die Seite neu laden.
 for(const art of ['touchstart','touchmove','wheel'])$('#app').addEventListener(art,halteFest,{passive:true});
 cancelAnimationFrame(bild);bild=requestAnimationFrame(schleife);tonZeigen();return lauf;
}
const halteFest=e=>{if(e.type!=='wheel')e.stopPropagation();if(e.type!=='touchstart'&&lauf)lauf.vonHand=true;};
function abbauen(){
 const l=lauf;if(!l)return;lauf=null;schweig();cancelAnimationFrame(bild);clearTimeout(l.uhr);clearTimeout(l.rollUhr);clearTimeout(l.wartUhr);clearTimeout(l.nachUhr);l.beobachter?.disconnect();
 document.removeEventListener('keydown',taste,true);document.removeEventListener('focusin',fokus);removeEventListener('resize',gedreht);removeEventListener('scroll',gerollt);
 for(const art of ['resize','scroll'])window.visualViewport?.removeEventListener(art,tastatur);
 for(const art of ['touchstart','touchmove','wheel'])$('#app').removeEventListener(art,halteFest);
 zuklappen(l);l.wurzel.remove();l.platz.remove();document.body.classList.remove('rg-an','rg-seite');
}
function zuklappen(l){for(const d of l.offen)d.open=false;l.offen=[];}
/* merken: Wer aufhört, kann dort später weitermachen. */
function beenden({merken=true,sagen=true}={}){
 const l=lauf;if(!l)return;const mitten=l.i>0&&l.s?.id!=='fertig';
 if(l.s?.auf)l.offen=[]; // Wer hier aufhört, will die offene Stelle meistens gleich benutzen.
 abbauen();
 haltSetzen(merken&&mitten?{id:l.id,station:l.s.id,aus:true}:null);
 const zurueck=l.vorher;(zurueck?.isConnected&&zurueck!==document.body&&sichtbar(zurueck)?zurueck:$('#page-title'))?.focus({preventScroll:true});
 if(sagen)toast(`Alles klar. Du findest mich auf der ${l.t.ort} bei „${l.t.knopf}“.`);
}

/* --- Inhalt einer Karte --- */
const kopfBild=wer=>`<span class="rg-kopfbild rg-${wer}" aria-hidden="true">${figur(wer,'kopf')}</span>`;
/* Eine Zeile für beide, für Jarvis oder für Ultron. Mit Ziel ist sie ein Knopf, der dorthin führt. */
const jederHtml=(liste,vorne='Für ')=>`<ul class="rg-jeder">${liste.map(z=>{
 const innen=`<span class="rg-koepfe">${z.wer==='beide'?kopfBild('jarvis')+kopfBild('ultron'):kopfBild(z.wer)}</span><span class="rg-jeder-text"><b>${z.wer==='beide'?'Für beide':vorne+NAME[z.wer]}</b><span>${esc(z.text)}</span></span>${'f' in z?`<span class="rg-stand-zeichen" aria-hidden="true">${z.f?svgIcon(BILD.haken):z.ziel?svgIcon(BILD.hin):''}</span><span class="helfer-weglesen">${z.f?'Erledigt.':'Noch offen.'}</span>`:''}`;
 return `<li class="${z.f?'fertig':'f' in z?'offen':''}">${z.ziel?`<button type="button" data-rg="hin" data-ziel="${esc(z.ziel)}">${innen}</button>`:`<div>${innen}</div>`}</li>`;}).join('')}</ul>`;
const tippHtml=t=>`<div class="rg-tipp">${t.logo?plattformLogo(t.logo):''}<p><b>${esc(t.frage)}</b> <span>${esc(t.antwort)}</span></p></div>`;
const chatHtml=liste=>`<div class="rg-chat">${liste.map(b=>b.notiz?`<p class="rg-notiz">${esc(b.notiz)}</p>`:`<div class="rg-zeile ${b.weg?'rg-weg':''}">${b.bot?kopfBild(b.bot):`<span class="rg-kopfbild" aria-hidden="true">${esc([...b.von][0].toUpperCase())}</span>`}<p><b>${esc(b.bot?NAME[b.bot]:b.von)}</b> <span>${esc(b.text)}</span></p></div>`).join('')}</div>`;
const probeHtml=d=>`<div class="rg-probe"><div class="rg-saetze">${saetze(d).map(([s,t,ort])=>`<button type="button" data-rg-satz="${esc(t)}" data-stufe="${s}" data-ort="${ort}">${esc(t)}</button>`).join('')}</div>
 <form class="rg-schreiben"><input type="text" name="text" maxlength="300" placeholder="Oder selbst schreiben" aria-label="Selbst etwas schreiben" autocomplete="off" enterkeyhint="send"><button class="quiet" aria-label="Senden" title="Senden">${svgIcon(BILD.senden)}</button></form></div>`;
function inhalt({titel,text,extra='',klein='',danach=null,fuss}){
 const l=lauf,w=l.wurzel,ziel=$('.rg-inhalt',w);w.classList.toggle('mit-extra',!!extra);
 ziel.innerHTML=`<div class="rg-worte"><h2 id="rg-titel">${esc(titel)}</h2><p class="rg-text">${esc(text)}</p>${klein?`<p class="rg-klein">${esc(klein)}</p>`:''}</div>${extra?`<div class="rg-extra">${extra}</div>`:''}${danach?`<p class="rg-danach">${kopfBild(danach.wer)}<span>${esc(danach.text)}</span></p>`:''}`;
 // Die Knöpfe unten bleiben dieselben, wenn sie gleich heißen. So verliert die Tastatur ihren Platz nicht.
 const unten=$('.rg-fuss',w);if(l.fuss!==fuss){const war=unten.contains(document.activeElement);l.fuss=fuss;unten.innerHTML=fuss;if(war)($('.primary',unten)||l.karte).focus({preventScroll:true});}
}
/* Wer gerade spricht, sieht man am Namensschild und an der Farbe. */
function sprecherZeigen(wer){lauf.wurzel.dataset.wer=wer;$('.rg-name',lauf.wurzel).textContent=NAME[wer];}
function kopfZeigen(){
 const l=lauf,n=l.liste.length-1,mit=l.i>0,z=$('.rg-zahl',l.wurzel);l.wurzel.classList.toggle('ohne-stand',!mit);
 if(mit){z.textContent=`${l.i} von ${n}`;$('.rg-balken i',l.wurzel).style.transform=`scaleX(${l.i/n})`;}else z.textContent='';
}
function zeige(){
 const l=lauf,s=l.s,d=lageJetzt(),teile=teileVon(l.liste,l.i,d);
 const zurueck=l.i>1?knopf('zurueck','Zurück','quiet'):'';l.ende=false;kopfZeigen();
 if(s.id==='willkommen'){
  const min=Math.max(1,Math.round((l.liste.length-1)*12/60));
  inhalt({...teile,klein:`Das dauert etwa ${min} ${min===1?'Minute':'Minuten'}. Du kannst jederzeit aufhören.`,extra:kannReden?`<button type="button" class="quiet rg-ton rg-ton-gross" data-rg="ton" data-lang="1" aria-pressed="false">${svgIcon(BILD.stumm)}<span></span></button>`:'',fuss:knopf('spaeter','Später','quiet')+knopf('weiter','Los geht’s','primary')});tonZeigen();
 }else if(s.art==='probe')inhalt({...teile,extra:probeHtml(d),fuss:zurueck+knopf('weiter','Überspringen','quiet')});
 else if(s.art==='fertig'){
  const a=abschluss(d,pageAllowed);l.wegZiel=a.weg?.[0]||'';
  inhalt({...teile,extra:jederHtml(a.zeilen,''),fuss:a.weg?knopf('schluss','Schließen','quiet')+knopf('hin',a.weg[1],'primary'):zurueck+knopf('schluss','Fertig','primary')});
  teile.jeder=a.zeilen;konfetti();
 }else inhalt({...teile,extra:teile.schritte?`<ol class="rg-schritte">${teile.schritte.map(x=>`<li>${esc(x)}</li>`).join('')}</ol>`:teile.jeder?jederHtml(teile.jeder):teile.tipp?tippHtml(teile.tipp):teile.beispiel?chatHtml(teile.beispiel):'',fuss:zurueck+knopf('weiter','Weiter','primary')});
 l.sagt=sprechteile(teile);neuBewegen();
}
function neuBewegen(){const el=$('.rg-inhalt',lauf.wurzel);el.classList.remove('neu');if(ruhig())return;void el.offsetWidth;el.classList.add('neu');}
function konfetti(){
 if(ruhig())return;const box=document.createElement('div');box.className='rg-konfetti';box.setAttribute('aria-hidden','true');
 box.innerHTML=Array.from({length:44},(_,i)=>`<i style="--x:${Math.round(Math.random()*100)}%;--d:${(Math.random()*.9).toFixed(2)}s;--r:${Math.round(Math.random()*720-360)}deg;--f:${['#e8942f','#d2434a','#8ea6ef','#f0cf86','#5aa58a'][i%5]}"></i>`).join('');
 lauf.wurzel.insertBefore(box,lauf.karte);setTimeout(()=>box.remove(),4600);
}
const lageJetzt=()=>{let probiert=false;try{probiert=localStorage.getItem('social-probiert')==='1';}catch(e){/* Privater Modus */}return lageAus(lauf?.daten,can,{probiert:probiert||!!lauf?.probiert,handy:schmal.matches});};
const datenHolen=(ms=1800)=>Promise.race([api('/api/social/state').catch(()=>null),warten(ms).then(()=>null)]);

/* --- Figur --- */
const fehlt=new Set();
/* Die Bilder kommen immer aus figur(). Das alte bleibt, bis das neue geladen ist. So blitzt nichts auf, und bewegte Figuren fangen von selbst an. */
function figurSetzen(name,spiegeln=false){
 const l=lauf,namen=[name].flat().filter(n=>!fehlt.has(n)),stand=namen.join('+')+(spiegeln?'<':'');if(!namen.length||l.bild===stand)return;l.bild=stand;
 const box=$('.rg-bild',l.wurzel),neu=document.createElement('div');neu.className=`rg-pose kommt ${spiegeln?'gespiegelt':''} ${namen.length>1?'zwei':''}`;neu.innerHTML=namen.map(n=>figur(...n.split('-'))).join('');
 $$('.kommt',box).forEach(e=>e.remove());const bilder=$$('img',neu);let offen=bilder.length;
 const da=()=>{if(--offen||!neu.isConnected)return;for(const e of [...box.children])if(e!==neu)e.remove();neu.classList.remove('kommt');};
 bilder.forEach((img,i)=>{
  img.addEventListener('load',da,{once:true});
  // Fehlt ein Bild, nimmt er eine andere Haltung. Fehlt auch die, bleibt die gezeichnete Figur aus bereiche.js.
  img.addEventListener('error',()=>{fehlt.add(namen[i]);if(lauf!==l||l.bild!==stand)return;if(namen[i]==='jarvis-zeigen'){da();return;}neu.remove();l.bild='';figurZeigen();},{once:true});
 });
 box.append(neu);
}
function figurZeigen(){
 const l=lauf,d=l.wurzel.dataset,geht=(...namen)=>namen.find(n=>n&&!fehlt.has(n));
 // Fehlt ein Bild, zeigt Jarvis einfach zum Ziel. Fehlt auch das, bleibt es bei der normalen Zeige-Hand.
 const will=wert(l.s?.figur,lageJetzt());if(Array.isArray(will)){figurSetzen(will);return;}
 const fest=sprecher(l.s)==='ultron'?geht(will,'ultron-hallo','ultron-stopp'):geht(will);if(fest){figurSetzen(fest);return;}
 const wo=!l.rect0?'jarvis-hallo':d.art==='blatt'||d.art==='frei'&&d.lage==='unten'?'jarvis-hoch':d.lage==='oben'?'jarvis-runter':'';
 // Steht Jarvis neben dem Ziel, aber viel tiefer oder höher, zeigt er schräg hinauf oder hinunter.
 const b=l.letzte,mitte=b&&(b.figurOrt==='oben'?b.y+66:b.y+b.h-86),neben=l.rect0&&b&&d.art==='frei'&&/links|rechts/.test(d.lage)?mitte>b.o+l.hoehe+24?'jarvis-hoch':mitte<b.o-24?'jarvis-runter':'':'';
 if(geht(neben))figurSetzen(neben,d.lage==='rechts');else if(geht(wo))figurSetzen(wo);else figurSetzen('jarvis-zeigen',!!l.rect0&&d.art!=='blatt'&&d.lage==='rechts');
}
function vorladen(){const d=document.createElement('div');for(const n of [wert(lauf.liste[lauf.i+1]?.figur,lageJetzt()),'jarvis-hoch','jarvis-zeigen'].flat())if(n&&!fehlt.has(n)){d.innerHTML=figur(...n.split('-'));$('img',d).onerror=()=>fehlt.add(n);}}

/* --- Ziel finden, hinrollen, Karte daneben stellen --- */
function suchen(s){
 for(const gruppe of [...(wert(s?.vorrang,lageJetzt())||[]),...(s?.ziel||[])]){
  const alle=gruppe.map(q=>$$(q,$('#content')).filter(e=>sichtbar(e)||e.closest('details:not([open])')));
  if(alle.every(x=>x.length))return alle.flat();
 }
 return [];
}
function elemente(){
 const l=lauf,jetzt=performance.now();
 if(l.s?.ziel&&(jetzt-l.elZeit>500||l.el.some(e=>!e.isConnected))){l.elZeit=jetzt;if(page===l.s.seite)l.el=suchen(l.s).filter(sichtbar);}
 return l.el;
}
function rahmen(){
 let r=null;for(const e of elemente()){if(!e.isConnected)continue;const k=e.getBoundingClientRect();if(!k.width||!k.height)continue;r=r?{l:Math.min(r.l,k.left),o:Math.min(r.o,k.top),r:Math.max(r.r,k.right),u:Math.max(r.u,k.bottom)}:{l:k.left,o:k.top,r:k.right,u:k.bottom};}
 return r;
}
const modus=()=>!schmal.matches?'frei':innerHeight<=560&&innerWidth>=520?'seite':'blatt';
const RAND=18,LUFT=20;let POLSTER=10;
/* Platz am Handy: unter der oberen Leiste und über dem Blatt samt dem Kopf der Figur. */
function feld(){
 const l=lauf,leiste=$('.topbar'),fest=leiste&&/sticky|fixed/.test(getComputedStyle(leiste).position),oben=fest?Math.max(0,leiste.getBoundingClientRect().bottom):0;
 if(l.wurzel.dataset.art==='seite')return {o:oben+6,u:innerHeight-6};
 const unter=parseFloat(getComputedStyle(l.karte).bottom)||0;return {o:oben+6,u:innerHeight-unter-l.karte.offsetHeight-(parseFloat(getComputedStyle(l.wurzel).getPropertyValue('--rg-kopf'))||0)-6};
}
function rollen(um){if(Math.abs(um)<2)return;lauf.rollt=performance.now()+700;scrollBy({top:um,behavior:ruhig()?'instant':'smooth'});}
function lege({mitRollen=true}={}){
 const l=lauf;if(!l||!l.zeigt)return;const w=l.wurzel,d=w.dataset,art=modus(),neu=d.art!==art;d.art=art;document.body.classList.toggle('rg-seite',art==='seite');POLSTER=art==='frei'?10:6;
 const z=rahmen();l.rect0=z;l.hoehe=z?z.u-z.o:0;l.gelegt=performance.now();d.ziel=z?'da':'';
 if(art!=='frei'){
  d.lage=art==='blatt'?'unten':'rechts';d.figur='oben';l.ort=null;l.karte.style.translate='';figurZeigen();if(!z)return;
  const f=feld(),h=l.hoehe+2*POLSTER,platz=f.u-f.o,soll=h<=platz?f.o+(platz-h)/2+POLSTER:l.ende?f.u-h+POLSTER:f.o+POLSTER,drin=z.o-POLSTER>=f.o-1&&z.u+POLSTER<=f.u+1;
  if(mitRollen&&!drin)rollen(z.o-soll);return;
 }
 const vb=document.documentElement.clientWidth,vh=innerHeight,x0=($('.sidebar')?.getBoundingClientRect().right||0)+RAND,k=l.karte;
 const setzen=(x,y,b,h)=>{l.ort={x,y,b,h};k.style.translate=`${Math.round(x)}px ${Math.round(y)}px`;if(!l.stand){l.stand=true;k.style.transition='none';void k.offsetWidth;k.style.transition='';}figurZeigen();};
 if(!z){d.lage='mitte';d.figur='links';const b=k.offsetWidth,h=k.offsetHeight;setzen((vb-b)/2,Math.max(RAND,(vh-h)/2),b,h);return;}
 const P={l:z.l-POLSTER,r:z.r+POLSTER,h:l.hoehe+2*POLSTER},hoechst=z.o+scrollY;let best=null;
 for(const [lage,figurOrt] of [['rechts','links'],['links','rechts'],['rechts','oben'],['links','oben'],['unten','links'],['oben','links']]){
  if(best&&best.lage!=='unten')break;d.lage=lage;d.figur=figurOrt;const b=k.offsetWidth,h=k.offsetHeight;let von,bis,x,y;
  if(lage==='rechts'||lage==='links'){
   x=lage==='rechts'?P.r+LUFT:P.l-LUFT-b;if(x<x0||x+b>vb-RAND||h>vh-2*RAND)continue;
   von=RAND+POLSTER;bis=Math.max(von,vh-RAND-P.h+POLSTER);
  }else{
   x=klemme((P.l+P.r)/2-b/2,x0,Math.max(x0,vb-RAND-b));
   von=lage==='unten'?RAND+POLSTER:RAND+h+LUFT+POLSTER;bis=(lage==='unten'?vh-RAND-h-LUFT:vh-RAND)-P.h+POLSTER;if(bis<von||von>hoechst+1&&lage==='oben')continue;
  }
  if(!mitRollen&&(z.o<von-2||z.o>bis+2)&&lage!=='rechts'&&lage!=='links')continue;
  const o=mitRollen?klemme(z.o,von,bis):z.o,weg=Math.abs(z.o-o);
  if(lage==='unten')y=o-POLSTER+P.h+LUFT;else if(lage==='oben')y=o-POLSTER-LUFT-h;else y=klemme(o-POLSTER+(Math.min(P.h,vh-2*RAND)-h)/2,RAND,vh-RAND-h);
  if(!best||best.weg>weg+140)best={lage,figurOrt,x,y,b,h,o,weg};
 }
 if(!best){
  if(!mitRollen&&l.ort&&!neu){d.lage=l.letzte?.lage||'unten';d.figur=l.letzte?.figurOrt||'links';return;}
  // Sehr großes Ziel: Der Anfang bleibt sichtbar, die Karte steht darunter.
  d.lage='unten';d.figur='links';const b=k.offsetWidth,h=k.offsetHeight;best={lage:'unten',figurOrt:'links',x:klemme((P.l+P.r)/2-b/2,x0,Math.max(x0,vb-RAND-b)),y:Math.max(RAND,vh-RAND-h),b,h,o:RAND+POLSTER};if(l.ende)best.o=best.y-LUFT-P.h+POLSTER;
 }
 d.lage=best.lage;d.figur=best.figurOrt;l.letzte=best;setzen(best.x,best.y,best.b,best.h);if(mitRollen)rollen(z.o-best.o);
}
/* Bei jedem Bild: Der Lichtkegel folgt dem Ziel, auch beim Rollen, Drehen oder wenn sich die Seite ändert. */
function schleife(){
 bild=requestAnimationFrame(schleife);const l=lauf;if(!l||!l.zeigt)return;
 const z=l.sucht?null:rahmen(),jetzt=performance.now();
 if(!l.sucht&&jetzt-l.gelegt>250){const da=!!z,h=z?z.u-z.o:0;if(da!==!!l.rect0?jetzt-(l.anders||=jetzt)>700:Math.abs(h-l.hoehe)>4?jetzt-(l.anders||=jetzt)>220:(l.anders=0)){l.anders=0;lege();}}
 let r=null;
 if(z){
  const vb=document.documentElement.clientWidth,o=l.ort;r={x:Math.max(4,z.l-POLSTER),y:z.o-POLSTER,r:Math.min(vb-4,z.r+POLSTER),u:z.u+POLSTER};
  if(l.wurzel.dataset.art!=='frei'){const f=feld();r.y=Math.max(f.o,r.y);r.u=Math.min(f.u,r.u);if(l.wurzel.dataset.art==='seite')r.r=Math.min(r.r,l.karte.offsetLeft-6);}
  else{r.y=Math.max(4,r.y);r.u=Math.min(innerHeight-4,r.u);if(o&&r.r>o.x&&r.x<o.x+o.b&&r.u>o.y-8&&r.y<o.y+o.h){if(l.wurzel.dataset.lage==='oben')r.y=Math.max(r.y,o.y+o.h+12);else r.u=Math.min(r.u,o.y-12);}}
  if(r.u-r.y<16||r.r-r.x<16)r=null;
 }
 if(r&&l.weg){ // gleiten: vom alten Platz zum neuen
  const t=ruhig()?1:Math.min(1,(jetzt-l.weg.ab)/360),e=1-Math.pow(1-t,3),a=l.weg.von||{x:(r.x+r.r)/2-(r.r-r.x)*.3,r:(r.x+r.r)/2+(r.r-r.x)*.3,y:(r.y+r.u)/2-(r.u-r.y)*.3,u:(r.y+r.u)/2+(r.u-r.y)*.3};
  if(t>=1)l.weg=null;else r={x:a.x+(r.x-a.x)*e,y:a.y+(r.y-a.y)*e,r:a.r+(r.r-a.r)*e,u:a.u+(r.u-a.u)*e};
 }
 const stand=r?[r.x,r.y,r.r,r.u].map(Math.round).join():'';if(stand===l.lochStand)return;l.lochStand=stand;l.rechteck=r;
 l.loch.hidden=!r;l.decke.classList.toggle('dunkel',!r);
 if(r){const [x,y,re,un]=stand.split(',').map(Number);l.loch.style.cssText=`left:${x}px;top:${y}px;width:${re-x}px;height:${un-y}px`;l.decke.style.clipPath=l.s?.nutzbar?`polygon(evenodd,0 0,100% 0,100% 100%,0 100%,0 0,${x}px ${y}px,${x}px ${un}px,${re}px ${un}px,${re}px ${y}px,${x}px ${y}px)`:'';}else l.decke.style.clipPath='';
}
function gedreht(){const l=lauf;if(!l)return;clearTimeout(l.uhr);l.uhr=setTimeout(()=>{if(lauf===l){tastatur();lege();}},90);}
function gerollt(){const l=lauf;if(!l||performance.now()<(l.rollt||0))return;clearTimeout(l.rollUhr);l.rollUhr=setTimeout(()=>{if(lauf===l&&modus()==='frei')lege({mitRollen:false});},160);}
/* Tastatur am Handy offen: Das Blatt rutscht darüber und zeigt nur noch das Eingabefeld. */
function tastatur(){
 const l=lauf,v=window.visualViewport;if(!l||!v)return;const zu=innerHeight-v.height-v.offsetTop,offen=zu>110&&v.scale<1.05;
 l.wurzel.style.setProperty('--rg-unten',offen?Math.round(zu)+'px':'0px');if(l.wurzel.classList.contains('tippt')!==offen){l.wurzel.classList.toggle('tippt',offen);requestAnimationFrame(()=>{if(lauf===l)lege();});}
}

/* --- Von Station zu Station --- */
/* Die Seiten holen zuerst ihre Daten. Bis dahin steht noch das Alte da, darum wird auf den Austausch gewartet. */
async function bereit(key,alt,gilt){
 for(let i=0;i<320&&gilt();i++){
  const c=$('#content'),erstes=c.firstElementChild;
  if(page===key&&erstes&&(!alt||!alt.isConnected)&&!$('.laden',c))return true;
  await warten(i<40?25:50);
 }
 return false;
}
async function gehe(i){
 const l=lauf,s=l?.liste[i];if(!s||l.wechselt)return;
 schweig();
 if(s.seite&&s.seite!==page&&ungespeichert()){const weg=await darfWeg();if(lauf!==l)return;if(!weg){if(!l.zeigt)abbauen();return;}$$('form.geaendert').forEach(f=>f.classList.remove('geaendert'));}
 const nr=++l.nr,gilt=()=>lauf===l&&l.nr===nr,gleich=!s.seite||s.seite===page;l.wechselt=true;
 l.wartUhr=setTimeout(()=>{if(!gilt())return;if(l.zeigt)$('.rg-zahl',l.wurzel).textContent='Einen Moment …';else{l.s={id:'warten',figur:'jarvis-denken'};sprecherZeigen('jarvis');l.zeigt=true;kopfZeigen();inhalt({titel:'Einen Moment …',text:'Ich hole kurz alles für dich.',fuss:''});lege();l.wurzel.classList.add('da');}},450);
 try{
  zuklappen(l);l.beobachter?.disconnect();const daten=s.frisch?datenHolen():null;
  if(!gleich){
   l.sucht=true;const alt=$('#content').firstElementChild;l.soll=s.seite;
   geheZu(s.seite,l.ansicht==='allgemein'?undefined:pages[s.seite].bereich);await bereit(s.seite,alt,gilt);
  }else if(s.seite)await bereit(s.seite,null,gilt);
  if(!gilt())return;
  if(daten){const neu=await daten;if(!gilt())return;if(neu)l.daten=neu;}
  let el=[];for(let n=0;s.ziel&&n<16&&!(el=suchen(s)).length;n++){await warten(90);if(!gilt())return;}
  for(const e of el)for(let k=e.closest('details:not([open])');k;k=k.parentElement?.closest('details:not([open])'))if(k!==e||s.auf){k.open=true;l.offen.push(k);}
  l.el=el.filter(sichtbar);l.elZeit=performance.now();
 }finally{clearTimeout(l.wartUhr);if(gilt()){l.wechselt=false;l.sucht=false;}}
 const war=l.rechteck&&gleich?l.rechteck:null;l.i=i;l.s=s;sprecherZeigen(sprecher(s));l.anders=0;l.weg={von:war,ab:performance.now()};l.lochStand='-';l.zeigt=true;l.seit=performance.now();
 zeige();lege();l.wurzel.classList.add('da');
 // Beim Öffnen gleiten die Teile der Seite noch an ihren Platz. Danach wird einmal nachgemessen.
 l.vonHand=false;clearTimeout(l.nachUhr);l.nachUhr=setTimeout(()=>{if(gilt()&&!l.vonHand&&!l.ende)lege();},780);
 haltSetzen(i>0?{id:l.id,station:s.id}:null);if(s.id==='fertig')haltSetzen(null);
 if(!l.karte.contains(document.activeElement))l.karte.focus({preventScroll:true});
 if(s.art==='probe')probeBeobachten();vorladen();vorlesen();
}
/* Ein Doppelklick darf keine Station überspringen. */
const zuSchnell=()=>performance.now()-(lauf?.seit||0)<300;
const weiter=()=>{const l=lauf;if(!l||l.wechselt||zuSchnell())return;if(l.frage){l.frage();return;}if(l.i===0)merkeGesehen(l.id);if(l.i<l.liste.length-1)gehe(l.i+1);else schluss();};
const zurueck=()=>{const l=lauf;if(l&&!l.wechselt&&!l.frage&&l.i>1&&!zuSchnell())gehe(l.i-1);};
function spaeter(){const id=lauf.id,h=lauf.frage&&halt();merkeGesehen(id);beenden({merken:false});if(h)haltSetzen({...h,aus:true});}
function schluss(ziel=''){merkeGesehen(lauf.id);beenden({merken:false,sagen:false});haltSetzen(null);if(ziel)geheZu(ziel);}
async function fragen(){if(lauf&&await ask('Rundgang beenden?',`Weitermachen geht jederzeit: auf der ${lauf.t.ort} bei „${lauf.t.knopf}“.`,'Beenden','Weitermachen'))beenden({sagen:false});}

function klick(e){
 const l=lauf,b=e.target.closest('[data-rg]'),s=e.target.closest('[data-rg-satz]');
 if(s){probeSchicken(s.dataset.rgSatz,s.dataset.stufe,s.dataset.ort);return;}
 if(b){const tun=b.dataset.rg;
  if(tun==='weiter')weiter();else if(tun==='zurueck')zurueck();else if(tun==='ton')tonUmschalten();else if(tun==='spaeter')spaeter();
  else if(tun==='zu'){if(l.frage||l.i===0)spaeter();else beenden();}else if(tun==='schluss')schluss();else if(tun==='hin')schluss(b.dataset.ziel||l.wegZiel);else if(tun==='vorn'){l.frage=null;gehe(1);}
  return;
 }
 if(e.target!==l.decke)return;
 // Ein Klick daneben macht nichts kaputt. Die Karte wackelt kurz, damit man den Knopf findet.
 const r=l.rechteck;if(r&&l.i>0&&e.clientX>=r.x&&e.clientX<=r.r&&e.clientY>=r.y&&e.clientY<=r.u)toast('Das kannst du nach dem Rundgang gleich machen. Drück jetzt auf „Weiter“.');
 l.karte.classList.remove('stups');void l.karte.offsetWidth;l.karte.classList.add('stups');
}
function taste(e){
 const l=lauf,z=e.target;if(!l||!l.zeigt||$('dialog[open]')||helferOffen())return;
 if(e.repeat&&/^(Arrow|Enter)/.test(e.key)&&!z.matches?.('input')){e.preventDefault();return;}
 if(e.key==='Escape'){e.preventDefault();e.stopPropagation();if(l.i===0||l.frage)spaeter();else fragen();return;}
 if(z.closest?.('.op-live'))return; // Eine Nachricht vom Besitzer liegt darüber und hat eigene Knöpfe.
 if(e.key==='Tab'){
  const alle=$$('button,input,a[href]',l.karte).filter(x=>!x.disabled&&sichtbar(x)),i=alle.indexOf(document.activeElement);
  if(!alle.length||i<0||(e.shiftKey?i===0:i===alle.length-1)){e.preventDefault();alle[e.shiftKey?alle.length-1:0]?.focus();}
  return;
 }
 if(e.ctrlKey||e.altKey||e.metaKey||z.matches?.('input,textarea,select,[contenteditable],[role=tab]')||z!==document.body&&!l.karte.contains(z))return;
 if(e.key==='ArrowRight'){e.preventDefault();weiter();}else if(e.key==='ArrowLeft'){e.preventDefault();zurueck();}else if(e.key==='Enter'&&!z.closest('button')){e.preventDefault();weiter();}
}
function fokus(e){const l=lauf;if(!l||!l.zeigt||helferOffen()||l.karte.contains(e.target)||e.target.closest('dialog,#toast,.login-screen,.op-live')||e.target===document.body)return;l.karte.focus({preventScroll:true});}

/* --- Ausprobieren: benutzt den echten Übungs-Chat der Seite --- */
function probeSchicken(text,stufe='besitzer',ort=''){
 const l=lauf,form=$('#u-form');text=text.trim();if(!text||!form)return;
 const wo=$('#u-ort'),d=lageJetzt(),dort=ort||[...d.bot.ultron.an,...d.bot.jarvis.an].sort((a,b)=>(b===wo?.value)-(a===wo?.value))[0]; // Dort, wo auch jemand antwortet.
 if(wo&&dort&&wo.value!==dort){wo.value=dort;wo.dispatchEvent(new Event('change',{bubbles:true}));}
 if(form.elements.level)form.elements.level.value=stufe;form.elements.text.value=text;l.wartet=true;form.requestSubmit();
 // Die Seite springt danach in ihr eigenes Feld. Am Handy ginge sonst die Tastatur auf.
 l.karte.focus({preventScroll:true});setTimeout(()=>{if(lauf===l)lege();},60);
}
function probeTippen(form){const f=form.elements.text;if(!f.value.trim()){f.focus();return;}const text=f.value;f.value='';f.blur();probeSchicken(text);}
function probeBeobachten(){
 const l=lauf,ol=$('#u-liste');if(!ol)return;
 l.beobachter=new MutationObserver(liste=>{
  if(lauf!==l||!l.wartet)return;const neu=liste.flatMap(m=>[...m.addedNodes]).filter(n=>n.nodeType===1&&!n.matches('.s-ich,.s-ort-notiz'));if(!neu.length)return;
  const bot=neu.find(n=>n.classList.contains('s-vonbot'));l.wartet=false;l.probiert=true;
  // Die Antwort steht ganz unten im Übungs-Chat. Passt nicht alles hin, zählt das Ende.
  l.ende=true;setTimeout(()=>{if(lauf===l)lege();},80);
  const text=$('.rg-text',l.wurzel);if(bot)text.textContent=l.s.danach;
  const fuss=$('[data-rg=weiter]',l.wurzel);if(fuss){fuss.className='primary';fuss.textContent='Weiter';l.fuss='';}
  l.sagt=bot?[{wer:/ultron/i.test($('strong',bot)?.textContent)?'ultron':'jarvis',text:satz($('p',bot)?.textContent)},{wer:'jarvis',text:satz(l.s.danach)}]:[{wer:'jarvis',text:satz(l.s.text)}];vorlesen();
 });
 l.beobachter.observe(ol,{childList:true});
}

/* --- Starten --- */
async function starten(id='social',ab=''){
 const t=TOUREN[id];if(!t||!currentUser||$('#app').hidden)return false;
 if(!can(t.recht)){toast(`Dein Zugang darf diese Seiten noch nicht öffnen. ${BASTI}`,true);return false;}
 if(lauf){const i=ab?lauf.liste.findIndex(s=>s.id===ab):-1;if(i>0)gehe(i);return true;}
 const nr=++versuch,vorher=document.activeElement;
 if(helferOffen())window.helfer?.schliessen?.(false);$$('dialog[open]').forEach(d=>d.close());if(document.body.classList.contains('mobile-nav-open'))$('.mobile-close')?.click();
 const daten=await datenHolen(1500);
 // Liegt noch eine Nachricht vom Besitzer da, liest man zuerst die. Sonst verdeckt sie die Karte.
 while(nr===versuch&&!lauf&&$('.op-buehne:not(:empty)'))await warten(400);
 if(nr!==versuch||lauf||$('#app').hidden)return false;
 const l=aufbauen(id,daten),h=halt();if(vorher?.isConnected)l.vorher=vorher;merkeGesehen(id);
 const i=ab?l.liste.findIndex(s=>s.id===ab):-1;
 if(i>=0)gehe(i);else if(!ab&&h?.id===id&&l.liste.findIndex(s=>s.id===h.station)>1)weitermachen(h);else gehe(1);
 return true;
}
/* „Wir waren bei Schritt 5“: nach dem Neuladen, nach einer neuen Anmeldung oder wenn jemand mittendrin aufgehört hat. */
function weitermachen(h){
 const l=lauf,i=l.liste.findIndex(s=>s.id===h.station);if(i<1){gehe(1);return;}
 const war=wert(l.liste[i].titel,lageJetzt()),titel='Machen wir weiter?',text=`Wir waren bei Schritt ${i} von ${l.liste.length-1}: „${war}“${/[.!?]$/.test(war)?'':'.'}`;
 l.i=-1;l.s={id:'weiter',figur:'jarvis-hallo'};sprecherZeigen('jarvis');l.zeigt=true;l.el=[];kopfZeigen();l.frage=()=>{l.frage=null;gehe(i);};
 inhalt({titel,text,fuss:knopf('vorn','Von vorn','quiet')+knopf('weiter','Weitermachen','primary')});l.sagt=sprechteile({titel,text});
 lege();l.wurzel.classList.add('da');l.karte.focus({preventScroll:true});vorlesen();
}

/* --- Von selbst: beim ersten Mal im Bereich, wenn die Seite fertig gezeichnet ist --- */
let versuch=0,letzteSeite='',letztesKonto='',zweck=0;
// Wer gezielt zu einer Stelle geschickt wird, soll dort auch etwas tun können.
document.addEventListener('click',e=>{if(e.target.closest('a[data-karte],[data-hin],[data-seite-hin]'))zweck=Date.now();},true);
const stoert=()=>document.hidden||$('#app').hidden||$('dialog[open]')||helferOffen()||document.body.classList.contains('mobile-nav-open')||ungespeichert()||$$('input:not([type=checkbox]):not([type=radio]):not([type=hidden]),textarea',$('#content')).some(e=>e===document.activeElement&&e.value!==e.defaultValue);
async function vonSelbst(key,id){
 const nr=++versuch,gilt=()=>nr===versuch&&!lauf&&page===key;if(!await bereit(key,null,gilt))return;
 await warten(450);while(gilt()&&$('.op-buehne:not(:empty)'))await warten(400); // Erst die Nachricht vom Besitzer, dann der Rundgang.
 if(!gilt()||stoert())return;
 // Vielleicht wurde er gerade auf einem anderen Gerät gesehen.
 const [auth,daten]=await Promise.all([api('/api/auth').catch(()=>null),api('/api/social/state').catch(()=>null)]);if(!gilt()||!auth?.user||!daten)return;
 if((auth.user.preferences?.tours||[]).includes(id)){currentUser={...currentUser,preferences:{...currentUser.preferences,tours:auth.user.preferences.tours}};return;}
 if(stoert()||$('#content #s-nochmal')||daten.connections?.some(c=>c.status==='wartet'&&!(c.details?.expires&&c.details.expires<=daten.time)))return;
 aufbauen(id,daten);gehe(0);
}
async function anbieten(key,h){
 const nr=++versuch,gilt=()=>nr===versuch&&!lauf&&page===key;if(!await bereit(key,null,gilt))return;await warten(250);if(!gilt()||stoert())return;
 const daten=await datenHolen();if(!gilt()||stoert())return;aufbauen(h.id,daten);weitermachen(h);
}
function seiteGewechselt(key){
 const l=lauf;if(key===l.soll)return;
 // Zurück oder Vor im Browser: Der Rundgang geht mit. Führt es ganz woanders hin, macht er Pause.
 const wege=l.liste.map((s,i)=>[s,i]).filter(([s,i])=>i>0&&s.seite===key).sort((a,b)=>Math.abs(a[1]-l.i)-Math.abs(b[1]-l.i)||a[1]-b[1]);
 if(!wege.length||l.i<1){const h=l.i>0?{id:l.id,station:l.s.id}:null;abbauen();haltSetzen(h);return;}
 l.nr++;l.wechselt=false;l.sucht=false;l.soll=key;const alt=$('#content').firstElementChild,nr=l.nr;l.sucht=true;
 bereit(key,alt,()=>lauf===l&&l.nr===nr).then(()=>{if(lauf===l&&l.nr===nr){l.sucht=false;gehe(wege[0][1]);}});
}
document.addEventListener('seite',e=>{
 const key=e.detail,konto=currentUser?.id||'';if(konto!==letztesKonto){letztesKonto=konto;letzteSeite='';}
 const neu=key!==letzteSeite,gezielt=Date.now()-zweck<4000;letzteSeite=key;if(neu)zweck=0;
 if(lauf){seiteGewechselt(key);return;}
 if(!neu)return;const h=halt();
 if(h&&!h.aus&&!gezielt&&can(TOUREN[h.id].recht)&&TOUREN[h.id].stationen.some(s=>s.seite===key)){anbieten(key,h);return;}
 for(const [id,t] of Object.entries(TOUREN)){
  if(pages[key]?.bereich!==t.bereich||!can(t.recht)||amKonto(id))continue;
  if(gesehen(id)){merkeGesehen(id);continue;}
  if(!gezielt)vonSelbst(key,id);
 }
});
document.addEventListener('click',e=>{const b=e.target.closest('[data-rundgang]');if(!b)return;e.preventDefault();starten(b.dataset.rundgang||'social',b.dataset.rundgangAb||'');});
// Abgemeldet oder Anmeldung abgelaufen: alles weg, die Station bleibt gemerkt.
new MutationObserver(()=>{if($('#app').hidden){versuch++;letzteSeite='';if(lauf)abbauen();}}).observe($('#app'),{attributes:true,attributeFilter:['hidden']});
document.addEventListener('visibilitychange',()=>{if(document.hidden)schweig();});
window.rundgang={starten,beenden:()=>beenden({sagen:false}),laeuft:()=>!!lauf,gesehen};
})();
