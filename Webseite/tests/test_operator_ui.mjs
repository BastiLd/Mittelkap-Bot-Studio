// Prüft den Operator-Bereich ohne Browser: node --test Webseite/tests/test_operator_ui.mjs
// Befehlszeile (versteht Tippfehler, sagt vorher, was passiert), Uhren und das Ordnen der Server-Antwort.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {createRequire} from 'node:module';
import {fileURLToPath} from 'node:url';

const STATIC=fileURLToPath(new URL('../public/static/',import.meta.url));
const lese=name=>fs.readFileSync(STATIC+name,'utf8');
const op=createRequire(import.meta.url)(STATIC+'operator.js');
const quelle=lese('operator.js'),stil=lese('operator.css');

const seiten=[['commands','Befehle','Discord','discord'],['social-befehle','Befehle','Social Media','social'],['social-chat','Chat & Pausen','Social Media','social'],['overview','Übersicht','Discord','discord'],['social','Übersicht','Social Media','social'],['social-gewinnspiel','Gewinnspiel','Social Media','social']].map(([key,label,bereich,bereichId])=>({key,label,bereich,bereichId}));
const eine={personen:[{id:'1',benutzer:'freund',name:'Beispiel Freund',online:true}],seiten,
 ziele:[{wert:'befehl:regeln',art:'befehl',id:'a1',name:'regeln',text:'Befehl !regeln'},{wert:'seite:social-befehle',art:'seite',id:'social-befehle',name:'Befehle',text:'Seite „Befehle“'}],
 schloesser:[{wert:'link:shop',art:'link',id:'s1',name:'shop',text:'Link „shop“'}],punkte:[{id:'p2',name:'Vor dem Umbau'},{id:'p1',name:'Dienstag'}]};
const drei={...eine,personen:[...eine.personen,{id:'2',benutzer:'lena',name:'Lena',online:false},{id:'3',benutzer:'leon',name:'Leon',online:true}]};
const d=(zeile,k=eine)=>op.deuten(zeile,k);

test('Zeiten: so, wie man sie eben tippt',()=>{
 for(const [text,sekunden] of [['10m',600],['10 min',600],['5',300],['2h',7200],['2 stunden',7200],['1,5h',5400],['eine stunde',3600],['halbe stunde',1800],['1 tag',86400],['3 Tage',259200],['30 sek',30],['1w',604800],['999d',30*86400]])
  assert.equal(op.dauer(text.split(' '))?.sekunden,sekunden,text);
 for(const text of ['spam','m','10x','','-5'])assert.equal(op.dauer([text]),null,text);
 assert.equal(op.dauer(['heute'],new Date(2026,11,30,22,30)).sekunden,5400);
 assert.equal(op.dauerText(600),'10 Minuten');assert.equal(op.dauerText(3660),'1 Stunde 1 Minute');assert.equal(op.dauerText(86400),'1 Tag');assert.equal(op.dauerText(1),'1 Sekunde');
 assert.equal(op.restUhr(599.2),'10:00');assert.equal(op.restUhr(65),'1:05');assert.equal(op.restUhr(3723),'1:02:03');assert.equal(op.restUhr(-4),'0:00');
 assert.equal(op.vorText(1),'gerade eben');assert.equal(op.vorText(75),'vor 1 Min.');assert.equal(op.vorText(90000),'gestern');
});

test('Zeiten, wie man sie spricht',()=>{
 const spaet=new Date(2026,11,30,21,30);
 for(const [text,sekunden,worte] of [['zehn minuten',600,2],['eine halbe stunde',1800,3],['anderthalb stunden',5400,2],['für zwei stunden',7200,3],['fünf min',300,2],['drei',180,1],['bis 22 uhr',1800,3],['bis 22:15',2700,2],['bis 8 uhr',37800,3]]){const e=op.dauer(text.split(' '),spaet);assert.equal(e?.sekunden,sekunden,text);assert.equal(e.worte,worte,text);}
 for(const text of ['bis später','bis 99 uhr','bis','für dich','zwei neue befehle'])assert.equal(op.dauer(text.split(' '),spaet),null,text);
 assert.equal(d('timeout für freund zehn minuten').werte.sekunden,600);assert.equal(d('/pause freund bis morgen').werte.text,'bis morgen');
 // „aus“ allein ist der Not-Aus, ein ganzer Satz ist eine Nachricht.
 assert.equal(d('aus').befehl,'stop');assert.equal(d('aus die maus').befehl,'say');
});

test('Was passiert: nichts doppelt, und die Person erfährt vom Zurücknehmen',()=>{
 const l=[{nr:1,art:'seite',seite:'start',ort:'Start',zeit:1},{nr:2,art:'seite',seite:'start',ort:'Start',zeit:2},{nr:3,art:'klick',text:'Befehle',zeit:9.5},{nr:4,art:'seite',seite:'social-befehle',ort:'Social Media Befehle',zeit:10},{nr:5,art:'klick',text:'Speichern',zeit:11}];
 assert.deepEqual(op.ohneDoppelte(l).map(e=>e.nr),[1,4,5]);
 assert.equal(op.zurueckBrief([{text:'hat den Befehl !x gelöscht'}]),'Zurückgenommen: Du hast den Befehl !x gelöscht.');assert.match(op.zurueckBrief([{text:'hat a geändert'},{text:'hat b geändert'},{text:'hat c geändert'}]),/Und noch 2 Sachen\.$/);assert.equal(op.zurueckBrief([]),'');
 assert.ok(lese('operator-live.js').includes('/^Zurückgenommen: /'),'operator-live.js erkennt den Anfang');
 assert.equal(op.aenderungOrdnen({text:'hat den Schutz „Links“ geändert: Links'}).text,'hat den Schutz „Links“ geändert');
 const weg=op.aenderungOrdnen({vorgang:'geloescht',felder:[{name:'Antwort',vorher:'Hallo',nachher:'leer'}],schloss:{was:'befehl',ziel:'c1'}});assert.equal(weg.felder[0].nachher,'');assert.deepEqual(weg.stelle,{was:'befehl',ziel:'c1'});
 const [p]=op.ordnen({personen:[{id:'a',name:'A',titel:'Einstellungen · Discord · Ultron · Rundgang',post:[{id:'m',art:'nachricht',text:'Hi',zeit:5,gelesen:6}]}]}).personen;assert.equal(p.bot,'ultron');assert.equal(p.rundgang,true);assert.equal(p.post[0].gelesen,6);
});

test('Was nicht zurückgeht: wie viele, welche und warum, in der Frage und danach',()=>{
 assert.deepEqual(op.bleibt([]),{anzahl:0,zeilen:'',satz:''});assert.equal(op.bleibt(undefined).anzahl,0);
 const name='Beispiel Freund',grund='Dieser Discord-Server ist gerade nicht bekannt.',x=(id,text,g=grund)=>({id,text:`${name} ${text}`,grund:g,trotzdem:false});
 const eins=op.bleibt([x(1,'hat den Kanal für Willkommen geändert')],name);
 assert.equal(eins.zeilen,'Eine Änderung geht nicht zurück:\n• Hat den Kanal für Willkommen geändert\nDer Grund: '+grund);
 assert.equal(eins.satz,'Eine Änderung geht nicht zurück: Hat den Kanal für Willkommen geändert. Der Grund: '+grund);
 // Dieselbe Änderung steht in der Vorschau und im Ergebnis. Sie zählt nur einmal.
 const viele=op.bleibt([...[1,2,3,4,5,6,7].map(i=>x(i,`hat ${i} geändert`)),x(7,'hat 7 geändert')],name);assert.equal(viele.anzahl,7);assert.equal((viele.zeilen.match(/•/g)||[]).length,5);assert.match(viele.zeilen,/\nund 2 mehr\nDer Grund: /);assert.match(viele.satz,/^7 Änderungen gehen nicht zurück: Hat 1 geändert\. Hat 2 geändert\. Und noch 5\. Der Grund: /);
 // Verschiedene Gründe: Jeder steht bei seiner Änderung.
 const zwei=op.bleibt([x(1,'hat a geändert'),x(2,'hat b geändert','Den Namen „b“ benutzt jetzt ein anderer Eintrag')],name);assert.match(zwei.zeilen,/• Hat a geändert\. Dieser Discord-Server ist gerade nicht bekannt\.\n• Hat b geändert\. Den Namen „b“ benutzt jetzt ein anderer Eintrag\./);assert.ok(!zwei.satz.includes('Der Grund'));
 // In allen drei Fällen: eine Änderung, mehrere und alles seit einem Zeitpunkt gehen durch dieselbe Stelle.
 assert.equal((quelle.match(/art:'rueckgaengig'|art='rueckgaengig'/g)||[]).length,1,'Zurücknehmen gibt es nur an einer Stelle');assert.match(quelle,/\[zeigen,danach,rest\.zeilen\]/);assert.match(quelle,/\[fertig,offen\.satz\]/);
});

test('Im Chat geändert ist eine eigene Gruppe, ein älterer Server kennt sie nicht',()=>{
 assert.equal(op.ordnen({}).imChat,null);
 const s=op.ordnen({chat:{id:'chat',name:'Im Chat',letzte_aenderung:{id:3,person:{id:'chat:twitch:kai',name:'Kai (im Chat auf Twitch)'},text:'hat den Befehl !x angelegt',rueckgaengig:{moeglich:true,grund:'',zeit:null,hinweis:'Der Bot hat das abgelehnt.'}}}});
 assert.equal(s.imChat.id,'chat');assert.equal(s.imChat.aenderung.geht,true);assert.equal(s.imChat.aenderung.hinweis,'Der Bot hat das abgelehnt.');assert.deepEqual(s.personen,[]);
});

test('Alle ablehnen: ab zwei Anfragen von derselben Person',()=>{
 const a=(id,person,name)=>({id,person,name,text:'möchte x ändern'});assert.deepEqual(op.stapel([a(1,'p','Lena')]),[]);assert.deepEqual(op.stapel([a(1,'p','Lena'),a(2,'q','Max')]),[]);
 const s=op.stapel([a(1,'p','Lena'),a(2,'q','Max'),a(3,'p','Lena'),a(4,'q','Max'),a(5,'p','Lena')]);assert.deepEqual(s.map(x=>[x.name,x.liste.map(y=>y.id)]),[['Lena',[1,3,5]],['Max',[2,4]]]);
 assert.match(quelle,/art:'alle_ablehnen'/);assert.match(quelle,/ablehnen\?`,/,'vorher wird einmal gefragt');
});

test('Seiten: nur echte, auch wenn der andere Browser etwas anderes meldet',()=>{
 assert.match(quelle,/Object\.hasOwn\(pages,k\)/);
 for(const m of quelle.matchAll(/pages\[([^\]]+)\]/g))assert.ok(['k','page'].includes(m[1]),`pages[${m[1]}] ohne Prüfung`);
 assert.match(lese('operator-live.js'),/Object\.hasOwn\(pages,k\)/);
});

test('Genau einstellen führt zu den Rechten von genau dieser Person',()=>{
 assert.match(quelle,/<a class="or-macht" href="#access" data-k="genau" data-rechte-fuer="\$\{esc\(p\.id\)\}">/);assert.match(lese('accounts.js'),/closest\('\[data-rechte-fuer\]'\)/);
});

test('Nach dem Laden eines Speicherpunkts wissen es die anderen',()=>{
 assert.equal(op.geladenBrief('Vor dem Umbau'),'Geladen: Vor dem Umbau');assert.equal(op.geladenBrief(),'Geladen: Speicherpunkt');assert.ok(op.geladenBrief('x'.repeat(300)).length<100);
 assert.ok(lese('operator-live.js').includes('GELADEN=/^Geladen: /'),'operator-live.js erkennt den Anfang');assert.match(quelle,/art==='laden'&&r\.anzahl!==0/);
});

test('Alle Befehle aus dem Plan gibt es, auch auf Deutsch',()=>{
 const ids=op.BEFEHLE.map(b=>b.id);
 for(const id of 'timeout untimeout freeze unfreeze kick ban unban watch tp say undo op deop lock unlock save load stop start online help'.split(' '))assert.ok(ids.includes(id),id);
 for(const [wort,id] of [['einfrieren','freeze'],['auftauen','unfreeze'],['abmelden','kick'],['sperren','ban'],['entsperren','unban'],['zuschauen','watch'],['holen','tp'],['sagen','say'],['rückgängig','undo'],['zurueck','undo'],['abschließen','lock'],['speichern','save'],['laden','load'],['notaus','stop'],['hilfe','help'],['?','help'],['wer','online']])
  assert.equal(d('/'+wort).befehl,id,wort);
 const alle=op.BEFEHLE.flatMap(b=>b.namen.map(op.falten).filter(Boolean));assert.equal(new Set(alle).size,alle.length,'ein Wort steht für zwei Befehle');
 for(const b of op.BEFEHLE)assert.ok(b.satz.length<60&&b.satz.endsWith(b.satz.includes('?')?'?':'.'),b.id);
});

test('Tippfehler bei Befehl und Name',()=>{
 for(const zeile of ['/timeout freund 10m spam','/tiemout fruend 10m spam','/timeuot freudn 10 min spam','/TIMEOUT Beispiel Freund 10m spam','timeout beispielfreund 10m spam','/auszeit freund 10 minuten spam']){
  const r=d(zeile);assert.equal(r.befehl,'timeout',zeile);assert.equal(r.werte.person?.id,'1',zeile);assert.equal(r.werte.sekunden,600,zeile);assert.equal(r.werte.text,'spam',zeile);assert.ok(r.bereit,zeile);
 }
 assert.equal(d('/timeout freund').werte.sekunden,600);
 assert.equal(d('/bann freund').befehl,'ban');assert.equal(d('/unfrezze freund').befehl,'unfreeze');assert.equal(d('/qwertz').befehl,null);assert.match(d('/qwertz').fehler,/gibt es nicht/);
});

test('Mit nur einer Person darf der Name fehlen, mit mehreren wird gefragt',()=>{
 assert.equal(d('/timeout 5m').werte.person.id,'1');assert.equal(d('/freeze').werte.person.id,'1');assert.equal(d('/tp chat').werte.seite.key,'social-chat');
 assert.equal(d('/freeze',drei).bereit,false);assert.match(d('/freeze',drei).vorschau,/Wen/);
 const r=d('/freeze le',drei);assert.equal(r.bereit,false);assert.match(r.fehler,/Lena oder Leon/);
 assert.match(d('/freeze karl',drei).fehler,/karl/);assert.match(d('/freeze',{personen:[]}).fehler,/niemand/);
});

test('Folgenreiches ist markiert, Erratenes auch: dann fragt die Zeile noch einmal',()=>{
 for(const z of ['/ban freund','/kick freund','/undo freund 3','/load dienstag','/stop'])assert.ok(d(z).gefahr&&d(z).bereit&&!d(z).geraten,z);
 for(const z of ['/bann fruend','/ban','/stpo'])assert.ok(d(z).geraten,z);
 assert.ok(!d('/say freund hallo').gefahr);
});

test('Die Vorschau sagt in einem Satz, was passiert',()=>{
 for(const [z,muster] of [['/timeout freund 10m zu laut',/^Timeout für Beispiel Freund: 10 Minuten\. Grund: „zu laut“$/],['/undo freund 3',/letzten 3 Änderungen von Beispiel Freund/],['/tp freund social-befehle',/„Befehle“ \(Social Media\)/],['/op freund mod 1h',/„Moderator“, für 1 Stunde/],['/lock regeln',/Befehl !regeln/],['/unlock',/Link „shop“/],['/load',/Vor dem Umbau/],['/stop',/still/]]){assert.match(d(z).vorschau,muster,z);assert.ok(d(z).bereit,z);assert.ok(!d(z).vorschau.includes('\n'));}
});

test('Seiten, die es zweimal gibt: gemeint ist der Bereich, in dem man gerade ist',()=>{
 assert.equal(d('/tp freund befehle').werte.seite.key,'social-befehle');assert.equal(d('/tp freund befehle',{...eine,hier:'discord'}).werte.seite.key,'commands');assert.equal(d('/tp freund discord befehle').werte.seite.key,'commands');
});

test('Ohne / ist es eine Nachricht, wie in Minecraft',()=>{
 const r=d('komm mal bitte');assert.equal(r.befehl,'say');assert.equal(r.werte.text,'komm mal bitte');assert.equal(r.werte.person.id,'1');
 assert.equal(d('lena wie gehts',drei).werte.person.id,'2');assert.equal(d('hallo ihr',drei).bereit,false);
});

test('Vorschläge ergänzen die ganze Zeile',()=>{
 assert.equal(d('/').vorschlaege.length,op.BEFEHLE.length);assert.equal(d('/ti').vorschlaege[0].zeile,'/timeout ');
 assert.equal(d('/timeout ').vorschlaege[0].zeile,'/timeout freund ');assert.deepEqual(d('/timeout freund ').vorschlaege.map(v=>v.zeigt),['5m','10m','1h','1d']);
 assert.deepEqual(d('/tp freund bef').vorschlaege.map(v=>v.zeile),['/tp freund commands','/tp freund social-befehle']);assert.equal(d('/op freund ').vorschlaege.length,op.PAKETE.length);
 // Was vorgeschlagen wird, muss danach auch verstanden werden.
 for(const anfang of ['/','/timeout ','/tp freund ','/op freund ','/lock ','/unlock ','/load ','/ask freund '])for(const v of d(anfang,drei).vorschlaege){const r=d(v.zeile,drei);assert.equal(r.fehler.includes('kenne ich nicht'),false,v.zeile);}
});

test('Pakete geben nie das Verwalten von Zugängen oder das Verbinden von Konten weiter',()=>{
 for(const p of op.PAKETE)for(const recht of ['users.create','users.permissions','social.verbinden.twitch','social.trennen','social.zugang','social.connect'])assert.equal(!!p.nimmt(recht),false,`${p.id}: ${recht}`);
 const mod=op.PAKETE.find(p=>p.id==='moderator');for(const recht of ['moderate.timeout.kurz','social.pause.kurz','social.bann','social.view.chat'])assert.ok(mod.nimmt(recht),recht);assert.ok(!mod.nimmt('social.befehle.loeschen'));
});

test('Antwort vom Server: alles da, auch wenn etwas fehlt',()=>{
 const leer=op.ordnen({});assert.deepEqual([leer.personen,leer.anfragen,leer.schloesser,leer.punkte,leer.notaus,leer.nurIch],[[],[],[],[],false,false]);
 const s=op.ordnen({zeit:1000,personen:[
   {id:'a',name:'Alt',username:'alt',aktiv:false,online:true,status:{art:'timeout',bis:1100}},
   {id:'b',name:'Neu',username:'neu',aktiv:true,online:true,zuletzt:990,seite:'social',status:{art:'timeout',bis:1100,grund:'Pause',zustimmung:true},klicks:[{id:9,zeit:980,art:'seite',seite:'social'},{id:8,zeit:970,art:'klick',text:'Speichern'}],letzte_aenderung:{id:4,person:{id:'b',name:'Neu'},text:'hat x geändert',felder:[{name:'An',vorher:true,nachher:false}],rueckgaengig:{moeglich:true}},rechte_zeit:[{id:'r',name:'Moderator',bis:1200}]}],
  anfragen:[{id:'q',person:{id:'b',name:'Neu'},text:'möchte y ändern',felder:[{name:'Wörter',vorher:'',nachher:'',dazu:['a'],weg:['b']}]}],schloesser:[{id:'l',was:'befehl',ziel:'c1',name:'!regeln',text:'…'}],schalter:{notaus:{an:true,seit:900},nur_ich:{an:false,seit:null}},speicherpunkte:[{id:'1',name:'A',zeit:1},{id:'2',name:'B',zeit:2,art:'taeglich'}]});
 assert.deepEqual(s.personen.map(p=>p.id),['b','a']);const [b,a]=s.personen;assert.equal(a.art,'gesperrt');assert.equal(a.online,false);
 assert.equal(b.art,'timeout');assert.equal(b.zustimmung,true);assert.equal(b.klick.text,'Speichern');assert.equal(b.aenderung.geht,true);assert.deepEqual([b.aenderung.felder[0].vorher,b.aenderung.felder[0].nachher],['an','aus']);
 assert.deepEqual(s.anfragen[0].felder[0].dazu,['a']);assert.equal(s.schloesser[0].text,'Befehl !regeln');assert.equal(s.notaus,true);assert.deepEqual(s.punkte.map(p=>p.name),['B','A']);
});

test('Nur für den Besitzer, und in den Ansichten wird nichts geschrieben',()=>{
 assert.match(quelle,/recht:\['operator'\]/);const rechte=fs.readFileSync(fileURLToPath(new URL('../../Jarvis/botapp/dashboard_auth.py',import.meta.url)),'utf8');assert.ok(!/["']operator["']\s*[,:]/.test(rechte),'„operator“ darf kein vergebbares Recht sein');
 assert.match(quelle,/if\(!\/\^\(GET\|HEAD\)\$\/\.test\(methode\)\)return Promise\.resolve\(antwort\(423/);
});

test('Sprache und Aussehen: einfache Wörter, keine Bildzeichen, eigene Klassen',()=>{
 assert.ok(!/\p{Extended_Pictographic}/u.test(quelle.replace(/[↳→]/g,'')),'Emoji gefunden');
 const texte=[...quelle.matchAll(/'([A-ZÄÖÜ][^'`$<>]{12,})'/g)].map(m=>m[1]);assert.ok(texte.length>40);for(const t of texte)assert.ok(!/\b(User|Account|Session|Request|Token|API|Backend|Feature)\b/.test(t),t);
 // Klassen, die es auf anderen Seiten auch gibt, sehen dort anders aus: „weg“ ist eine Karte zum Antippen.
 assert.ok(!/class="[^"]*\$\{[^}]*\?'weg'/.test(quelle),'Klasse „weg“ gehört studio5.css');assert.match(stil,/body:not\(\.or-besitzer\) \.or-knopf\{display:none!important\}/);
 assert.ok(!/(^|[\s,}(])\.op-/m.test(stil),'op- gehört operator-live.css');assert.ok(!/border-radius:(999|50%)/.test(stil),'keine ganz runden Knöpfe');
});
