// Prüft den Rundgang ohne Browser: node --test Webseite/tests/test_rundgang.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {createRequire} from 'node:module';
import {fileURLToPath} from 'node:url';

const STATIC=fileURLToPath(new URL('../public/static/',import.meta.url)),lese=name=>fs.readFileSync(STATIC+name,'utf8');
const {TOUREN,POSEN,RECHT,saetze,lageAus,stationenFuer,teileVon,abschluss,wert,sprecher,sprechteile,sprechtext,horbar}=createRequire(import.meta.url)(STATIC+'rundgang.js');
const S=TOUREN.social.stationen,seiten=lese('social.js')+lese('freigaben.js')+lese('bereiche.js');
const REIHE='willkommen uebersicht befehle-fertig befehle-eigene links automatisch gewinnspiel mitlesen ultron schutz chat texte wer-macht-was ausprobieren freigeben verbinden fertig'.split(' ');

/* Verschiedene Zustände, wie sie der Server liefert. */
const befehl=(name,reply,mehr={})=>({name,reply,enabled:true,level:'alle',persona:'jarvis',...mehr});
const NORMAL=[befehl('so','Schaut mal bei {ziel} vorbei',{level:'mod'}),befehl('laufzeit','{kanal} ist seit {laufzeit} live.'),befehl('discord','Hier geht’s zu unserem Discord: {link:discord}')];
const stand=(mehr={})=>({worker:{online:true},settings:{befehlszeichen:'!',kanalname:'',zuruf_aktiv:true,plaudern_aktiv:true},commands:NORMAL,links:[],connections:[{slot:'twitch:kanal',platform:'twitch',role:'kanal',status:'getrennt',account_name:''}],apps:{twitch:{client_id:''}},...mehr});
const verbunden=(...p)=>p.map(x=>({slot:x+':kanal',platform:x,role:'kanal',status:'verbunden',account_name:'Beispielkanal'}));
const LANG='a'.repeat(25),mitSetz=(settings,mehr={})=>stand({settings:{befehlszeichen:'!',zuruf_aktiv:true,plaudern_aktiv:true,...settings},...mehr});
const wer=(twitch,youtube=twitch)=>({bots:Object.fromEntries(Object.entries({twitch,youtube}).map(([p,liste])=>[p,{jarvis:liste.includes('jarvis'),ultron:liste.includes('ultron')}]))});
const schutz=(links,woerter,liste=['doof'])=>({schutz:{links:{aktiv:links},woerter:{aktiv:woerter,liste}}});
const LINK=[{name:'discord',words:['dc'],url:'https://discord.gg/beispiel',main:true}];
const ZUSTAENDE={
 ohneDaten:null,frisch:stand(),
 eingetragen:stand({apps:{twitch:{client_id:'abc'}}}),
 fertig:stand({connections:verbunden('twitch','youtube'),links:[{name:'discord',words:['dc'],url:'https://discord.gg/beispiel',main:true}]}),
 botAus:stand({worker:{online:false},connections:verbunden('twitch')}),
 leer:stand({commands:[]}),
 lang:stand({settings:{befehlszeichen:'?',kanalname:'K'.repeat(60)},commands:[befehl(LANG,'x'.repeat(450)),befehl(LANG+'b','{user} {anzahl} {unbekannt}')]}),
 stumm:stand({settings:{befehlszeichen:'!',zuruf_aktiv:false,plaudern_aktiv:false}}),
 live:stand({connections:verbunden('twitch'),links:LINK,worker:{online:true,live:{twitch:{live:true}}}}),
 nurYoutube:stand({connections:verbunden('youtube')}),
 schutzAus:mitSetz(schutz(false,false)),nurLinks:mitSetz(schutz(true,false)),nurWoerter:mitSetz(schutz(false,true)),
 nurJarvis:mitSetz(wer(['jarvis'])),nurUltron:mitSetz(wer(['ultron'])),keiner:mitSetz(wer([])),
 aufYoutubeNurJarvis:mitSetz(wer(['jarvis','ultron'],['jarvis']),{connections:verbunden('twitch','youtube')}),
 youtubeUndDaNurJarvis:mitSetz(wer(['jarvis','ultron'],['jarvis']),{connections:verbunden('youtube')}),
 aufgabenAus:mitSetz({aufgaben:Object.fromEntries('befehle links gewinnspiel automatisch schutz pausen bann'.split(' ').map(k=>[k,false]))}),
 allesAus:mitSetz({aktiv:false},{connections:verbunden('twitch')})
};
const RECHTE={alles:()=>true,schauen:()=>false,verbinden:r=>/verbinden/.test(r),team:r=>!/verbinden/.test(r),ohneZugang:r=>r!=='social.zugang'};
const jeder=tun=>{for(const [z,d] of Object.entries(ZUSTAENDE))for(const [r,darf] of Object.entries(RECHTE))for(const probiert of [false,true])for(const handy of [false,true])tun(lageAus(d,darf,{probiert,handy}),`${z}/${r}/${probiert}/${handy}`);};
const lage=(z,darf=RECHTE.alles,mehr={})=>lageAus(ZUSTAENDE[z],darf,mehr);
/* Die Karte einer Station, so wie sie beim jeweiligen Stand aussieht. undefined: Die Station gibt es dann nicht. */
const karte=(id,l)=>{const liste=stationenFuer(S,l),i=liste.findIndex(s=>s.id===id);return i<0?undefined:teileVon(liste,i,l);};
const ids=l=>stationenFuer(S,l).map(s=>s.id);

test('alle Stationen sind da, einmalig und in der abgemachten Reihenfolge',()=>{
 assert.deepEqual(S.map(s=>s.id),REIHE);assert.equal(new Set(S.map(s=>s.id)).size,S.length);
 // So nimmt der Server die Liste „tours“ an.
 for(const id of Object.keys(TOUREN))assert.match(id,/^[a-z0-9-]{1,40}$/);
});
test('jede Station führt auf eine Seite, die es gibt',()=>{
 for(const s of S.slice(1).filter(s=>s.id!=='ultron')){assert.ok(s.seite,s.id);assert.ok(seiten.includes(`neueSeite('${s.seite}'`)||seiten.includes(`registerPage('${s.seite}'`),`${s.id}: Seite ${s.seite}`);}
 assert.ok(!S[0].seite,'Die Begrüßung bleibt auf der Seite, die gerade offen ist.');
});
test('jede Auswahl kommt im Quelltext der Seiten vor',()=>{
 const da=teil=>{
  if(teil[0]==='#')return seiten.includes(`id="${teil.slice(1)}"`);
  if(teil[0]==='.')return new RegExp(`["'\`\\s]${teil.slice(1)}["'\`\\s$]`).test(seiten);
  const [,name,w]=teil.match(/^\[([\w-]+)(?:=([\w-]+))?\]$/);return seiten.includes(name)&&(!w||new RegExp(`\\b${w}\\b`).test(seiten));
 };
 for(const s of S){if(!s.ziel){assert.ok(['willkommen','ultron','fertig'].includes(s.id),s.id);continue;}
  assert.ok(s.ziel.length,s.id);for(const gruppe of s.ziel)for(const q of gruppe){const teile=q.match(/#[\w-]+|\.[a-z][\w-]*|\[[^\]]+\]/g);assert.ok(teile?.length,q);for(const t of teile)assert.ok(da(t),`${s.id}: ${t} (${q})`);}}
});
test('die Rechte gibt es wirklich',()=>{
 const katalog=fs.readFileSync(STATIC+'../../../Jarvis/botapp/dashboard_auth.py','utf8');for(const r of [...Object.values(RECHT),...S.map(s=>s.recht).filter(Boolean),'social.verbinden.youtube',TOUREN.social.recht])assert.ok(katalog.includes(`"${r}"`),r);
});
test('nur bekannte Haltungen, und die Bilder sind da',()=>{
 jeder((l,wo)=>{for(const s of S)for(const f of [wert(s.figur,l)].flat())if(f)assert.ok(POSEN.includes(f),`${wo} ${s.id}: ${f}`);});
 assert.equal(new Set(POSEN).size,POSEN.length);
 // jarvis-zeigen ist der Ersatz für alles andere und muss immer da sein.
 for(const n of [...POSEN,'jarvis-kopf','ultron-kopf'])assert.ok(fs.existsSync(`${STATIC}figuren/${n}.webp`),n);
});
test('Texte sind kurz, vollständig und ohne Fachwörter, egal wie es gerade steht',()=>{
 jeder((l,wo)=>{for(const s of stationenFuer(S,l)){
  const {titel,text,schritte,jeder:zeilen,tipp,beispiel,danach}=karte(s.id,l),alles=[titel,text,s.danach,danach?.text,tipp?.frage,tipp?.antwort,...(zeilen||[]).map(z=>z.text),...(schritte||[]),...(beispiel||[]).flatMap(b=>[b.von,b.text,b.notiz])].filter(x=>x!=null);
  assert.ok(titel.length>4&&titel.length<=36,`${wo} ${s.id}: Titel „${titel}“`);assert.ok(text.length>20&&text.length<=170,`${wo} ${s.id}: ${text.length} Zeichen „${text}“`);
  for(const t of schritte||[])assert.ok(t.length<=70,t);if(schritte)assert.ok(schritte.length<=3);
  if(tipp)assert.ok(tipp.frage.length<=50&&tipp.antwort.length<=90,`${wo} ${s.id}: ${tipp.antwort}`);if(zeilen){assert.deepEqual(zeilen.map(z=>z.wer),['beide','jarvis','ultron']);for(const z of zeilen)assert.ok(z.text.length<=45,z.text);}
  assert.ok([schritte,zeilen,tipp,beispiel].filter(Boolean).length<=1,`${wo} ${s.id}: Nur eins davon passt auf die Karte.`);
  for(const b of beispiel||[])assert.ok(b.notiz||(b.von||['jarvis','ultron'].includes(b.bot))&&b.text&&b.text.length<=110,`${wo} ${s.id}`);
  for(const t of alles){assert.doesNotMatch(String(t),/undefined|null|NaN|\[object|\{|\}/,`${wo} ${s.id}: ${t}`);assert.doesNotMatch(String(t),/OAuth|Token|Bann\b|\bAPI\b|Secret|Onboarding|Feature|Timeout|Tour\b/i,`${wo} ${s.id}: ${t}`);assert.doesNotMatch(String(t),/\p{Extended_Pictographic}/u,`${s.id}: ${t}`);}
  assert.ok(text.split(/[.!?:](?=\s|$|“)/).filter(x=>/[a-zäöüß]/i.test(x)).length<=5,`${wo} ${s.id}: zu viele Sätze`);
 }});
});
test('echte Befehle aus der Liste werden genannt',()=>{
 const l=lageAus(ZUSTAENDE.fertig,()=>true),s=S.find(x=>x.id==='befehle-fertig');
 assert.match(wert(s.text,l),/!discord und !laufzeit sind schon da/);assert.deepEqual(wert(s.beispiel,l),[{von:'Lena',text:'!discord'},{bot:'jarvis',text:'Hier geht’s zu unserem Discord: discord.gg/beispiel'}]);
 // Fehlt der Link noch, kommt ein Befehl als Beispiel, der wirklich schon geht.
 assert.equal(wert(s.beispiel,lageAus(ZUSTAENDE.frisch,()=>true))[0].text,'!laufzeit');
 assert.doesNotMatch(wert(s.text,lageAus(ZUSTAENDE.leer,()=>true)),/schon da/);
 assert.match(wert(s.text,lageAus(stand({commands:NORMAL.map(b=>({...b,enabled:b.name==='laufzeit'}))}),()=>true)),/!laufzeit ist schon da/);
});
test('zum Ausprobieren gibt es nur Sätze, auf die eine Antwort kommt',()=>{
 jeder((l,wo)=>{const liste=saetze(l);assert.ok(liste.length<=3,wo);assert.equal(liste.length>0,ids(l).includes('ausprobieren'),wo);if(!/^(keiner|aufgabenAus)/.test(wo))assert.ok(liste.length,wo);for(const [stufe,text,ort] of liste){assert.ok(['besitzer','alle'].includes(stufe));assert.ok(text.length>2&&!/undefined/.test(text),text);assert.ok(['twitch','youtube'].includes(ort),`${wo}: ${text}`);}});
 const texte=z=>saetze(lageAus(ZUSTAENDE[z],()=>true)).map(x=>x[1]).join('|');
 assert.match(texte('fertig'),/link/);assert.doesNotMatch(texte('frisch'),/link/);assert.equal(texte('stumm'),'!laufzeit|geht mal auf https://billige-follower.example');assert.doesNotMatch(texte('nurJarvis'),/ultron/);assert.doesNotMatch(texte('nurUltron'),/jarvis|javis/);
 // Ultron ist nur auf Twitch an: Dort wird auch geübt.
 assert.deepEqual(saetze(lageAus(mitSetz({...wer(['jarvis'],['ultron'])}),()=>true)).map(x=>x[2]),['twitch','twitch','youtube']);
});
test('am Ende führt der Hauptknopf zum nächsten sinnvollen Schritt',()=>{
 const ende=(z,darf=()=>true,probiert=true)=>abschluss(lageAus(ZUSTAENDE[z],darf,{probiert}));
 assert.equal(ende('frisch').weg[0],'freigaben');assert.equal(ende('eingetragen').weg[0],'social-verbinden');assert.equal(ende('fertig').weg[0],'social-befehle');
 assert.equal(ende('frisch',()=>false,false).weg[0],'social-probe');assert.equal(ende('frisch',()=>false,true).weg,null);assert.equal(ende('fertig',()=>false).weg[0],'social-chat');
 assert.equal(ende('frisch',RECHTE.ohneZugang).weg,null,'Ohne Zugangsdaten kann er noch nicht verbinden.');assert.equal(ende('eingetragen',RECHTE.ohneZugang).weg[0],'social-verbinden');
 assert.equal(abschluss(lage('frisch'),()=>false).weg,null,'Nie auf eine gesperrte Seite schicken');
});
test('am Ende steht für beide, für Jarvis und für Ultron, was noch offen ist',()=>{
 const ende=(z,darf,seite)=>{const zeilen=abschluss(lage(z,darf),seite).zeilen;assert.deepEqual(zeilen.map(x=>x.wer),['beide','jarvis','ultron']);return zeilen.map(x=>[x.f,x.text,x.ziel]);};
 assert.deepEqual(ende('frisch'),[[false,'Freigeben und verbinden.','freigaben'],[false,'Bei !discord fehlt noch dein Link.','social-links'],[true,'Ist eingeschaltet.','']]);
 assert.deepEqual(ende('eingetragen')[0],[false,'Du musst nur noch verbinden.','social-verbinden']);assert.deepEqual(ende('fertig').map(x=>x[0]),[true,true,true]);assert.equal(ende('fertig')[0][1],'Twitch und YouTube sind verbunden.');
 assert.deepEqual(ende('nurJarvis')[2],[false,'Ist aus. Einschalten geht unter „Verbinden“.','social-verbinden']);assert.deepEqual(ende('nurJarvis',RECHTE.schauen)[2],[false,'Ist aus. Basti kann ihn einschalten.','']);
 assert.match(ende('aufYoutubeNurJarvis')[2][1],/Auf YouTube ist er aus/);assert.match(ende('youtubeUndDaNurJarvis')[2][1],/^Ist aus/);
 assert.deepEqual(ende('schutzAus')[2],[false,'Der Schutz ist ausgeschaltet.','social-schutz']);assert.deepEqual(ende('aufgabenAus').slice(1).map(x=>x[1]),['Seine Aufgaben sind ausgeschaltet.','Der Schutz ist ausgeschaltet.']);
 assert.equal(abschluss(lageAus(mitSetz(schutz(true,true,[])),()=>true)).zeilen[2].text,'Sag ihm noch, welche Wörter verboten sind.');
 // Wer etwas nicht ändern darf oder die Seite nicht sieht, bekommt keinen Knopf dorthin.
 for(const [,,ziel] of [...ende('schutzAus',RECHTE.schauen),...ende('frisch',RECHTE.alles,()=>false)])assert.equal(ziel,'');
 jeder((l,wo)=>{for(const z of abschluss(l).zeilen){assert.ok(z.text.length<=62,`${wo}: ${z.text}`);assert.ok(!z.f||!z.ziel,wo);}});
});
test('höchstens 16 Stationen und etwa drei Minuten',()=>{
 jeder((l,wo)=>{const liste=stationenFuer(S,l),zeichen=liste.slice(1).reduce((n,s)=>n+sprechtext(karte(s.id,l)).length,0);assert.ok(liste.length<=16,`${wo}: ${liste.length}`);if(!/^lang/.test(wo))assert.ok(zeichen<=2900,`${wo}: ${zeichen} Zeichen zum Vorlesen`);});
});
test('Jarvis übergibt an Ultron, Ultron spricht selbst und gibt zurück',()=>{
 const l=lage('frisch'),liste=stationenFuer(S,l),seine=liste.filter(s=>sprecher(s)==='ultron');
 assert.deepEqual(seine.map(s=>s.id),['ultron','schutz','chat','texte']);assert.deepEqual(seine.map(s=>wert(s.figur,l)),['ultron-hallo','ultron-schild','ultron-stopp','ultron-denken']);
 assert.equal(karte('gewinnspiel',l).danach.text,'Jetzt ist Ultron dran.');assert.equal(karte('texte',l).danach.text,'Jetzt macht Jarvis weiter.');assert.equal(liste.filter(s=>karte(s.id,l).danach).length,2);
 assert.equal(karte('texte',l).titel,'Das sagen Jarvis und ich');assert.equal(karte('texte',lage('nurUltron')).titel,'Das sage ich im Chat');
 // In der Ich-Form: Ultron redet nicht über sich selbst, und Jarvis auch nicht.
 jeder((l,wo)=>{for(const s of stationenFuer(S,l)){const k=karte(s.id,l),ich=sprecher(s)==='ultron'?/Ultron/:/Jarvis/;assert.doesNotMatch(k.text.replace(/„[^“]*“/g,''),ich,`${wo} ${s.id}: ${k.text}`);}});
 // Auch wenn Seiten dazwischen fehlen, wird angesagt, wer als Nächstes spricht.
 const wenig=stationenFuer(S,l,seite=>['social','social-befehle','social-probe'].includes(seite));assert.deepEqual(wenig.map(s=>s.id),['willkommen','uebersicht','befehle-fertig','befehle-eigene','ultron','ausprobieren','fertig']);
 assert.equal(teileVon(wenig,3,l).danach.wer,'ultron');assert.equal(teileVon(wenig,4,l).danach.wer,'jarvis');
});
test('nur Jarvis: Ultron stellt sich kurz vor und sagt, wie man ihn einschaltet',()=>{
 for(const z of ['nurJarvis','youtubeUndDaNurJarvis']){
  const l=lage(z),liste=ids(l);for(const id of ['schutz','chat','texte'])assert.ok(!liste.includes(id),id);assert.ok(liste.includes('mitlesen'));assert.equal(liste.filter(id=>sprecher(S.find(s=>s.id===id))==='ultron').length,1);
  assert.match(karte('ultron',l).text,/Gerade bin ich aus\. .*schalt mich unter „Verbinden“ ein/);assert.match(karte('wer-macht-was',l).tipp.antwort,/tipp oben auf Ultron und schalte ihn ein/);assert.doesNotMatch(karte('fertig',l).text,/Ultron/);
 }
 assert.match(karte('ultron',lage('nurJarvis',RECHTE.schauen)).text,/Basti kann mich einschalten/);assert.match(karte('freigeben',lage('nurJarvis')).jeder[2].text,/aus/);
 assert.ok(!ids(lage('frisch')).includes('mitlesen'));
});
test('Jarvis aus: Ultron antwortet, und niemand verspricht zu viel',()=>{
 const l=lage('nurUltron');assert.match(karte('befehle-fertig',l).text,/Gerade antwortet Ultron für mich/);assert.equal(karte('befehle-fertig',l).beispiel[1].bot,'ultron');assert.equal(karte('automatisch',l).beispiel[1].bot,'ultron');
 assert.match(karte('links',l).text,/Ich bin gerade aus/);assert.equal(karte('links',l).beispiel,null);assert.match(karte('gewinnspiel',l).text,/weil ich aus bin/);assert.equal(karte('gewinnspiel',l).beispiel,null);assert.match(karte('fertig',l).text,/ist Ultron in deinem Chat/);
 assert.ok(!ids(lage('keiner')).includes('ausprobieren'));assert.match(karte('wer-macht-was',lage('keiner')).tipp.frage,/beide aus/);
 // Kein Beispiel zeigt jemanden, der gerade aus ist.
 jeder((l,wo)=>{if(l.jarvisAn||l.ultronAn)for(const s of stationenFuer(S,l))for(const b of karte(s.id,l).beispiel||[])if(b.bot)assert.ok(l.bot[b.bot].an.length,`${wo} ${s.id}: ${b.bot} ist aus`);});
});
test('Wer macht was: nur Jarvis auf YouTube, mit der Folge in einem Satz',()=>{
 const t=karte('wer-macht-was',lage('frisch')).tipp;assert.equal(t.frage,'Du willst auf YouTube nur Jarvis?');assert.match(t.antwort,/Ultron .*aus\. Spam bleibt dort dann stehen\.$/);assert.equal(t.logo,'youtube');
 assert.match(karte('wer-macht-was',lage('aufYoutubeNurJarvis')).tipp.frage,/Auf YouTube ist Ultron gerade aus/);assert.match(karte('wer-macht-was',lage('frisch',RECHTE.schauen)).tipp.antwort,/Basti/);
});
test('Schutz: Ultron sagt nur, was gerade wirklich an ist',()=>{
 const text=(z,darf)=>karte('schutz',lage(z,darf)).text,bsp=z=>karte('schutz',lage(z)).beispiel;
 assert.match(text('frisch'),/Fremde Links lösche ich\. Böse Wörter auch/);assert.match(text('nurLinks'),/Böse Wörter lasse ich gerade stehen/);assert.match(text('nurWoerter'),/Fremde Links lasse ich gerade stehen/);
 assert.match(text('schutzAus'),/kann ich löschen\. Schalt hier ein/);assert.match(text('schutzAus',RECHTE.schauen),/Das ist gerade ausgeschaltet\.$/);assert.match(text('aufgabenAus'),/Einschalten geht unter „Verbinden“/);
 assert.ok(bsp('frisch'));for(const z of ['schutzAus','nurWoerter','aufgabenAus'])assert.equal(bsp(z),null,z);
 assert.doesNotMatch(karte('schutz',lageAus(mitSetz({aufgaben:{pausen:false}}),()=>true)).text,/Pause/);assert.match(karte('chat',lage('aufgabenAus')).text,/ausgeschaltet/);assert.equal(karte('chat',lage('aufgabenAus')).beispiel,null);
});
test('Zuhören aus: keine gesprochenen Beispiele',()=>{
 const l=lage('stumm');assert.equal(karte('links',l).beispiel,null);assert.equal(karte('links',l).titel,'Deine Links');assert.equal(karte('chat',l).beispiel,null);assert.doesNotMatch(karte('chat',l).text,/sag es mir/);
});
test('Aufträge aus, Plaudern an: Nach Links darf man weiter fragen, Pausen gibt es nicht auf Zuruf',()=>{
 const l=lageAus(mitSetz({zuruf_aktiv:false},{links:LINK}),RECHTE.alles);assert.equal(karte('links',l).titel,'Sag es mir ganz normal');assert.equal(karte('chat',l).beispiel,null);
 const s=saetze(l).map(x=>x[1]);assert.ok(s.includes('javis schik ma mein link rein'));assert.ok(!s.some(x=>/^ultron/.test(x)),s.join());
});
test('Freigeben zeigt sich nur, wem es noch etwas nützt',()=>{
 // Alles verbunden und kein Recht dazu: Dann gibt es dort nichts zu tun.
 assert.equal(karte('freigeben',lage('fertig',RECHTE.schauen)),undefined);assert.equal(karte('freigeben',lage('live',RECHTE.schauen)),undefined);assert.ok(karte('freigeben',lage('frisch',RECHTE.schauen)));
 // Nach der zweiten Plattform fragt er nur, wenn man sie auch verbinden darf.
 assert.match(karte('freigeben',lage('live')).text,/Willst du auch YouTube\? Hier stehen die Schritte\.$/);
 const nurTwitch=karte('freigeben',lage('live',r=>r!=='social.verbinden.youtube')).text;assert.doesNotMatch(nurTwitch,/Willst du auch/);assert.doesNotMatch(karte('freigeben',lage('fertig')).text,/Willst du auch/);
});
test('wer als Nächstes spricht, steht als Letztes auf der Karte',()=>{
 const zeile=lese('rundgang.js').match(/ziel\.innerHTML=`<div class="rg-worte">.*/)[0];assert.ok(zeile.indexOf('rg-extra')>0&&zeile.indexOf('rg-extra')<zeile.indexOf('rg-danach'));
 // Der Hinweis „Jetzt schreibst du auf YouTube“ ist keine Antwort. Sonst wartet der Rundgang nicht mehr auf die echte.
 assert.match(lese('rundgang.js'),/!n\.matches\('\.s-ich,\.s-ort-notiz'\)/);assert.match(lese('social.js'),/s-notiz s-ort-notiz/);
});
test('live, nur YouTube, ausgeschaltet, Bot aus: Der Schluss passt',()=>{
 const text=z=>karte('fertig',lage(z)).text;assert.match(text('live'),/Du bist gerade live\. Ultron und ich sind schon/);assert.match(text('fertig'),/Alles ist bereit\. Geh live/);assert.match(text('botAus'),/Chat-Bot ist gerade aus/);assert.match(text('allesAus'),/gerade ausgeschaltet/);assert.match(text('frisch'),/noch offen/);
 assert.equal(text('youtubeUndDaNurJarvis'),'Alles ist bereit. Geh live, dann bin ich dabei.');
 const yt=lage('nurYoutube');assert.match(karte('freigeben',yt).text,/YouTube hat uns schon hereingelassen\. Willst du auch Twitch/);assert.match(karte('verbinden',yt).text,/^YouTube ist verbunden/);assert.deepEqual(wert(S.find(s=>s.id==='verbinden').vorrang,yt),[['[data-platt=youtube]']]);
 const nurYt=lage('frisch',r=>r!=='social.verbinden.twitch');assert.match(karte('verbinden',nurYt).schritte[1],/YouTube/);
});
test('Handy oder PC, und wer verbinden darf',()=>{
 assert.match(karte('freigeben',lage('frisch',RECHTE.alles,{handy:true})).text,/Am PC geht das leichter/);assert.doesNotMatch(karte('freigeben',lage('frisch')).text,/PC/);
 assert.equal(karte('freigeben',lage('frisch',RECHTE.team)).jeder,null);assert.match(karte('freigeben',lage('frisch',RECHTE.team)).text,/Dein Zugang darf das noch nicht/);
 assert.match(karte('verbinden',lage('frisch',RECHTE.ohneZugang)).text,/Zuerst muss Basti hier etwas eintragen/);assert.equal(karte('verbinden',lage('eingetragen',RECHTE.ohneZugang)).schritte.length,3);assert.doesNotMatch(karte('verbinden',lage('fertig',RECHTE.schauen)).text,/trennen/);
});
test('der Live-Chat kommt nur mit dem Recht, ihn zu sehen',()=>{
 for(const [z,id] of [['frisch','chat'],['nurJarvis','mitlesen']]){const l=lage(z),mit=darf=>stationenFuer(S,l,()=>true,darf).map(s=>s.id).includes(id);assert.ok(mit(()=>true));assert.ok(!mit(r=>r!=='social.view.chat'));}
});
test('Vorlesen: Befehle hört man, Adressen nicht',()=>{
 assert.equal(horbar('!discord und !laufzeit sind schon da.'),'Ausrufezeichen discord und Ausrufezeichen laufzeit sind schon da.');assert.equal(horbar('Fertig! Los.'),'Fertig! Los.');
 assert.equal(horbar('Hier: https://discord.gg/beispiel'),'Hier: dein Link');assert.equal(horbar('Hier ist der Link: discord.gg/beispiel'),'Hier ist der Link: dein Link');assert.equal(horbar('@Max hat Pause'),'Max hat Pause');
 jeder((l,wo)=>{for(const s of stationenFuer(S,l)){const t=sprechtext(karte(s.id,l));assert.doesNotMatch(t,/https?:|[„“@]|undefined|\s!\w/,`${wo} ${s.id}: ${t}`);assert.match(t,/[.!?:]$/);}});
});
test('Vorlesen: Jeder spricht mit seiner eigenen Stimme, auch im Beispiel',()=>{
 const l=lage('fertig');assert.deepEqual([...new Set(sprechteile(karte('schutz',l)).map(x=>x.wer))],['ultron']);
 assert.deepEqual(sprechteile(karte('gewinnspiel',l)).map(x=>x.wer),['jarvis']);assert.match(sprechtext(karte('gewinnspiel',l)),/Ich antworte: Glückwunsch/);
 const gemischt=sprechteile({wer:'jarvis',titel:'Schau',text:'So geht es.',beispiel:[{von:'Max',text:'ultron hilf'},{bot:'ultron',text:'Bin da'}]});assert.deepEqual(gemischt,[{wer:'jarvis',text:'Schau. So geht es. Zum Beispiel: Max schreibt: ultron hilf. Ultron antwortet:'},{wer:'ultron',text:'Bin da.'}]);
 assert.match(sprechtext(karte('freigeben',lage('frisch'))),/Für beide: .* Für Jarvis: .* Für Ultron: /);assert.match(sprechtext(karte('wer-macht-was',l)),/nur Jarvis\? Dann tipp auf Ultron/);
});
test('eingebunden: Seite und Zwischenspeicher kennen die Dateien',()=>{
 const seite=fs.readFileSync(STATIC+'../index.html','utf8'),sw=fs.readFileSync(STATIC+'../sw.js','utf8');
 assert.doesNotMatch(lese('rundgang.js').replace(/\/\*[\s\S]*?\*\//g,''),/static\/figuren/,'Figuren kommen nur aus figur().');
 for(const f of ['rundgang.js','rundgang.css']){assert.ok(seite.includes('/static/'+f),f);assert.ok(sw.includes('/static/'+f),f);}
 assert.ok(seite.indexOf('/static/helfer.js')<seite.indexOf('/static/rundgang.js'));assert.ok(seite.indexOf('/static/social.js')<seite.indexOf('/static/rundgang.js'));
 assert.match(lese('social.js'),/data-rundgang="social"/,'Auf der Übersicht muss man den Rundgang starten können. Darauf verweist der Hinweis am Ende.');
});
