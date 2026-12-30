// Prüft, was bei jedem angemeldeten Konto mitläuft: node --test Webseite/tests/test_operator_live.mjs
// Der erste Teil braucht nur Node. Der zweite startet einen unsichtbaren Browser und läuft nur, wenn beides gesetzt ist:
//   OPERATOR_PLAYWRIGHT = Ordner des Pakets „playwright“, OPERATOR_BROWSER = Pfad zu chrome-headless-shell.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import http from 'node:http';
import path from 'node:path';
import {createRequire} from 'node:module';
import {fileURLToPath} from 'node:url';

const PUBLIC=fileURLToPath(new URL('../public/',import.meta.url)),STATIC=PUBLIC+'static/';
const lese=name=>fs.readFileSync(STATIC+name,'utf8');
const r=createRequire(import.meta.url)(STATIC+'operator-live.js');

/* Ein Feld, wie es im Browser aussieht, nur ohne Browser. */
function feld({tag='INPUT',type='text',label='',...attribute}={}){
 return {tagName:tag,type:tag==='TEXTAREA'?'textarea':type,name:attribute.name||'',id:attribute.id||'',labels:label?[{textContent:label}]:[],
  getAttribute:n=>attribute[n]??(n==='type'?type:null),closest:()=>null,value:'streng geheim 123'};
}

test('Passwort- und Schlüsselfelder werden nicht einmal beim Namen genannt',()=>{
 for(const f of [feld({type:'password',label:'Dein Passwort'}),feld({name:'password',label:'Neues Passwort'}),feld({label:'Kennwort'}),feld({name:'client_secret',label:'Clientschlüssel'}),feld({name:'client_id',label:'Client-ID'}),
  feld({id:'setup-key',label:'Einrichtungs-Schlüssel'}),feld({name:'access_token',label:'Zugang'}),feld({autocomplete:'one-time-code',label:'Zahl aus der Nachricht'}),feld({autocomplete:'current-password',label:'Text'}),feld({label:'PIN'}),feld({autocomplete:'cc-number',label:'Nummer'})]){
  assert.equal(r.geheimesFeld(f),true,JSON.stringify([f.name,f.labels[0]?.textContent]));assert.equal(r.feldName(f),'');
 }
});
test('Ein Passwortfeld bleibt geheim, auch wenn es gerade sichtbar geschaltet ist',()=>{
 const f=feld({type:'password',label:'Wort'});assert.equal(r.geheimesFeld(f),true);f.type='text';assert.equal(r.geheimesFeld(f),true);assert.equal(r.feldName(f),'');
});
test('Normale Felder: nur der Name, nie der Inhalt',()=>{
 for(const [f,name] of [[feld({tag:'TEXTAREA',label:'Antwort'}),'Antwort'],[feld({name:'keyword',label:'Was muss man schreiben?'}),'Was muss man schreiben?'],[feld({name:'prize',label:'Preis'}),'Preis'],[feld({}),'ein Textfeld']]){
  assert.equal(r.geheimesFeld(f),false);assert.equal(r.feldName(f),name);
 }
 assert.equal(r.feldName(feld({type:'checkbox',label:'An'})),'');
});
test('Gerade Getipptes verschwindet aus Knopfnamen',()=>{
 assert.equal(r.ohneGetipptes('Blumenkohl entfernen',['blumenkohl']),'… entfernen');
 assert.equal(r.ohneGetipptes('Speichern',['Hallo zusammen','ab']),'Speichern');
 assert.equal(r.kurz('a'.repeat(200)).length,60);
});
test('Ziele: nur bekannte Formen, sonst nichts',()=>{
 assert.deepEqual(r.zielTeile('#s-neu').map(t=>t.wert),['s-neu']);
 assert.deepEqual(r.zielTeile('[data-id="7"] > knopf:Löschen@2').map(t=>[t.art,t.wert,t.nr]),[['data','7',1],['knopf','Löschen',2]]);
 assert.equal(r.zielTeile('#mehr > feld:befehlszeichen')[1].art,'feld');
 for(const boese of ['','body','#a,script','[onclick="x"]','[data-id="a"]b"]','<img>','knopf:'])assert.equal(r.zielTeile(boese),null,boese);
 assert.equal(r.festeId('f12-name'),false);assert.equal(r.festeId('s-neu'),true);
 for(const tabu of ['data-kopie','data-copy-id','data-copy-name','data-wert','data-text','data-lies','data-chip-weg','data-placeholder'])assert.ok(!r.MERKMALE.includes(tabu),tabu);
});
test('Zurückgenommen und geladen: ein klarer Satz, auch wenn mehreres zusammenkommt',()=>{
 assert.deepEqual(r.standText({saetze:['Du hast !x gelöscht.'],wer:'Basti'}),{text:'Basti hat etwas zurückgenommen.',klein:'Du hast !x gelöscht. Es ist wieder wie vorher.'});
 assert.match(r.standText({saetze:['Du hast a geändert. Und noch 2 Sachen.','Du hast b geändert.']}).text,/4 Sachen/);
 const g=r.standText({geladen:'Vor dem Umbau',wer:'Basti'});assert.equal(g.text,'Basti hat einen früheren Stand geladen.');assert.match(g.klein,/wieder so wie bei „Vor dem Umbau“/);assert.ok(!/noch da/.test(g.klein));
 assert.match(r.standText({geladen:'A',saetze:['Du hast b geändert.'],wer:'Basti'}).klein,/Danach hat Basti noch eine Sache zurückgenommen/);
 for(const x of [{geladen:'A'},{saetze:['Du hast b geändert.']}])assert.match(r.standText({...x,offen:true}).klein,/ist noch da\. Sobald es gespeichert ist, siehst du den neuen Stand\.$/);
});
test('Mehrere Antworten auf Anfragen werden ein Satz',()=>{
 const a=(status,text='Du möchtest !x ändern',antwort='')=>({id:1,status,text,antwort});
 assert.deepEqual(r.ergebnisText([a('nein','Du möchtest !x ändern','Bitte so lassen.')],'Basti'),{text:'Basti hat Nein gesagt.',klein:'Du wolltest !x ändern. Bitte so lassen.'});assert.equal(r.ergebnisText([a('ja')],'Basti').klein,'Du wolltest !x ändern. Das gilt jetzt.');
 const n=r.ergebnisText([a('nein'),a('nein'),a('nein'),a('nein')],'Basti');assert.equal(n.text,'Basti hat zu 4 Änderungen Nein gesagt.');assert.match(n.klein,/Und noch 2 Sachen\. Es bleibt alles, wie es war\.$/);
 assert.match(r.ergebnisText([a('geht_nicht'),a('geht_nicht')]).text,/2 Änderungen haben nicht geklappt/);assert.match(r.ergebnisText([a('neu'),a('neu')]).text,/schiefgegangen/);
});
test('Die Sprechblase steht nie auf einer Leiste',()=>{
 const seiten={top:770,bottom:844},speichern={top:706,bottom:768},p=x=>r.blasenPlatz({h:237,unten:764,oben:85,...x});
 assert.deepEqual(p({leisten:[seiten]}),{oben:false,hub:0});assert.deepEqual(p({leisten:[seiten,speichern]}),{oben:false,hub:68});assert.deepEqual(p({leisten:[speichern,seiten],feld:{top:460,bottom:560}}),{oben:true,hub:0});
 // Auch oben wird gerade geschrieben: Dann bleibt sie unten, aber über der Leiste.
 assert.deepEqual(p({leisten:[seiten,speichern],feld:{top:100,bottom:700}}),{oben:false,hub:68});
 // Handy quer, kaum Platz: nach oben, wenn es unten nicht mehr passt.
 assert.equal(r.blasenPlatz({h:245,unten:380,oben:18,leisten:[{top:334,bottom:390},{top:272,bottom:332}]}).oben,true);
 // Eine Leiste weiter oben auf der Seite stört unten nicht.
 assert.deepEqual(p({leisten:[seiten,{top:300,bottom:360}]}),{oben:false,hub:0});
});
test('Restzeit und Uhrzeit',()=>{
 assert.equal(r.restZeit(272),'4:32');assert.equal(r.restZeit(5),'0:05');assert.equal(r.restZeit(-3),'0:00');assert.equal(r.restZeit(4320),'1 Std. 12 Min.');assert.equal(r.restZeit(86400*2+3600),'2 Tagen 1 Std.');
 assert.equal(r.restGesprochen(60),'einer Minute');assert.equal(r.restGesprochen(300),'5 Minuten');assert.equal(r.restGesprochen(5400),'einer Stunde und 30 Minuten');assert.equal(r.restGesprochen(86400),'einem Tag');
 const mittag=new Date(2026,5,1,12,0).getTime()/1000;
 assert.equal(r.wannWieder(mittag+5400,mittag),'um 13:30 Uhr');assert.equal(r.wannWieder(mittag+86400,mittag),'morgen um 12:00 Uhr');assert.match(r.wannWieder(mittag+86400*3,mittag),/^am 4\. Juni um 12:00 Uhr$/);
});
test('Es zählt die Uhr des Servers',()=>{
 assert.equal(r.neuerVersatz(null,{zeit:1800003600,date:null,mitte:1800000000}),3600);
 const date='Fri, 15 Jan 2027 08:00:00 GMT',mitte=Date.parse(date)/1000-100;
 assert.equal(r.neuerVersatz(null,{zeit:NaN,date,mitte}),100.5);assert.equal(r.neuerVersatz(100.9,{zeit:NaN,date,mitte}),100.9);assert.equal(r.neuerVersatz(7,{zeit:NaN,date:null,mitte}),7);
});
test('Wie oft gemeldet wird',()=>{
 assert.equal(r.pauseBis({takt:15}),15000);assert.equal(r.pauseBis({takt:1.5}),1500);assert.equal(r.pauseBis({takt:0}),15000);assert.equal(r.pauseBis({takt:15,gesperrt:true}),5000);
 assert.deepEqual([1,2,3,4,9].map(fehler=>r.pauseBis({takt:1.5,fehler})),[15000,30000,60000,120000,120000]);
 // Wer gerade etwas macht oder auf ein Ja wartet, fragt öfter. Beim Zuschauen bleibt es beim schnellen Takt.
 assert.deepEqual([[10],[300],[2000],[2000,true]].map(([ruhe,wartet])=>r.pauseBis({takt:15,ruhe,wartet})),[3000,6000,15000,3000]);assert.equal(r.pauseBis({takt:1.5,ruhe:10}),1500);assert.equal(r.pauseBis({takt:15,ruhe:10,fehler:1}),15000);
});
test('Die Seite sagt es ehrlich und lädt alles',()=>{
 const satz='Der Besitzer dieser Website kann sehen, was du hier machst, und Änderungen zurücknehmen.';
 assert.ok(lese('accounts.js').includes(satz));assert.ok(lese('operator-live.js').includes(satz));
 const index=fs.readFileSync(PUBLIC+'index.html','utf8');assert.match(index,/operator-live\.css/);assert.match(index,/operator-live\.js/);
 assert.match(lese('app.js'),/res\.status===423/);assert.match(lese('app.js'),/value\.wartet===true/);
});

/* ---------- Mit Browser ---------- */
const {OPERATOR_PLAYWRIGHT,OPERATOR_BROWSER}=process.env,ohne=!(OPERATOR_PLAYWRIGHT&&OPERATOR_BROWSER)&&'OPERATOR_PLAYWRIGHT und OPERATOR_BROWSER sind nicht gesetzt';
const ART={'.js':'text/javascript','.css':'text/css','.html':'text/html','.json':'application/json','.svg':'image/svg+xml','.webp':'image/webp','.png':'image/png'};
/* Zwei erfundene Seiten mit allem, was heikel ist. */
const PROBE=`registerPage('probe',{bereich:'allgemein',label:'Probe',render:()=>{$('#content').innerHTML=\`<section class="panel"><h2>Probe</h2><button type="button" id="probe-neu" class="primary">Neu</button>
 <ul id="probe-liste">\${[7,8].map(i=>\`<li data-id="\${i}"><button type="button">Bearbeiten</button><button type="button" class="danger">Löschen</button></li>\`).join('')}</ul>
 <form id="probe-form">\${feld({name:'antwort',label:'Antwort',typ:'textarea',wert:'alt'})}\${feld({name:'client_secret',label:'Clientschlüssel',typ:'password'})}<div>\${feld({name:'wort',label:'Neues Wort'})}<button type="button" id="probe-dazu">Dazu</button><p id="probe-chips"></p></div>\${speichern()}</form>
 <details id="probe-mehr"><summary>Mehr</summary><p style="height:1400px">…</p><button type="button" id="probe-tief">Ganz unten</button></details></section>\`;
 $('#probe-dazu').onclick=()=>{const w=$('[name=wort]');$('#probe-chips').insertAdjacentHTML('beforeend','<button type="button" data-chip-weg="'+esc(w.value)+'">'+esc(w.value)+' weg</button>');w.value='';};
 bindForm('#probe-form',async f=>{await post('/api/probe',{antwort:f.elements.antwort.value});toast('Gespeichert.');});}});
registerPage('probe-b',{bereich:'allgemein',label:'Zweite Probe',render:()=>{$('#content').innerHTML='<section class="panel"><h2>Hier</h2><button type="button" id="probe-ziel">Das ist es</button></section>';}});`;
const warte=ms=>new Promise(x=>setTimeout(x,ms));
async function bis(fn,text,ms=9000){const ende=Date.now()+ms;let e;while(Date.now()<ende){try{if(await fn())return;}catch(x){e=x;}await warte(60);}throw Error(`Nicht eingetreten: ${text}${e?` (${e.message})`:''}`);}

test('Im Browser',{skip:ohne,concurrency:4},async t=>{
 const {chromium}=createRequire(import.meta.url)(OPERATOR_PLAYWRIGHT);
 const dateien=http.createServer((req,res)=>{
  const p=new URL(req.url,'http://x').pathname;
  if(p==='/static/probe.js'){res.writeHead(200,{'Content-Type':ART['.js']});res.end(PROBE);return;}
  const datei=path.join(PUBLIC,p==='/'?'index.html':p);if(!datei.startsWith(path.join(PUBLIC))||!fs.existsSync(datei)||fs.statSync(datei).isDirectory()){res.writeHead(404);res.end();return;}
  let inhalt=fs.readFileSync(datei);if(p==='/')inhalt=String(inhalt).replace(/(<script src="\/static\/operator-live\.js)/,'<script src="/static/probe.js" defer></script>$1');
  res.writeHead(200,{'Content-Type':ART[path.extname(datei)]||'text/plain'});res.end(inhalt);
 });
 await new Promise(x=>dateien.listen(0,'127.0.0.1',x));const adresse=`http://127.0.0.1:${dateien.address().port}/`;
 const browser=await chromium.launch({executablePath:OPERATOR_BROWSER});
 t.after(async()=>{await browser.close();dateien.close();dateien.closeAllConnections?.();});

 /* Ein Konto mit nachgebautem Server. s ist der Stand auf dem Server, s.blicke alles, was gemeldet wurde. */
 async function konto({besitzer=false,uhrFalsch=0,hinweis=false,seite='probe',vorher}={}){
  const c=await browser.newContext({viewport:{width:1200,height:800},reducedMotion:'reduce'}),FREI={art:'frei',bis:null,grund:'',zustimmung:false};
  const s={status:FREI,zuschauer:false,post:[],schloesser:[],anfragen:[],takt:1,blicke:[],gelesen:[],geschrieben:[],antwortAuf:null,alt:false,weg:false,abgemeldet:false,fehler:[],jetzt:()=>Date.now()/1000};
  const user={id:'u1',username:'lena',display_name:'Lena',is_owner:besitzer,enabled:true,permissions:['view.overview'],preferences:{tours:['social']}};
  await c.route(u=>u.pathname.startsWith('/api/'),async route=>{
   const q=route.request(),p=new URL(q.url()).pathname,json=(json,status=200)=>route.fulfill({status,json});
   if(s.weg)return route.abort();
   if(p==='/api/auth')return json(s.abgemeldet?{configured:true,authenticated:false}:{configured:true,authenticated:true,csrf:'probe',user,permission_catalog:[],permission_parents:{}});
   if(s.abgemeldet)return json({error:'Bitte melde dich zuerst an.'},401);
   if(p==='/api/blick/gelesen'){const {id}=JSON.parse(q.postData());s.gelesen.push(id);s.post=s.post.filter(x=>x.id!==id);return json({ok:true});}
   if(p==='/api/blick'){
    s.blicke.push({...JSON.parse(q.postData()),um:Date.now(),roh:q.postData()});if(s.alt)return json({error:'Diese Seite gibt es nicht.'},404);
    if(s.status.bis&&s.status.bis<=s.jetzt())s.status=FREI;
    return json({status:s.status,zuschauer:s.zuschauer,takt:s.takt,zeit:s.jetzt(),post:s.post,schloesser:s.schloesser,anfragen:s.anfragen,rechte_zeit:[],rechte_stand:'1'});
   }
   if(['timeout','zu'].includes(s.status.art))return json({error:'Du hast gerade Pause.',sperre:s.status},423);
   if(q.method()!=='GET'){if(s.status.art==='eingefroren')return json({error:'Du kannst gerade nur schauen.',sperre:s.status},423);s.geschrieben.push(q.postData());if(s.antwortAuf)return json(...s.antwortAuf);return json({ok:true});}
   if(p==='/api/state')return json({bots:[],time:s.jetzt()});
   return json({error:'gibt es nicht'},404);
  });
  if(uhrFalsch)await c.addInitScript(ms=>{const echt=Date.now.bind(Date);Date.now=()=>echt()+ms;},uhrFalsch);
  if(!hinweis)await c.addInitScript(()=>{const alt=Storage.prototype.getItem,marke=String([...'probe'].reduce((h,x)=>(h*31+x.charCodeAt(0))>>>0,7));Storage.prototype.getItem=function(k){return k==='op-hinweis-u1'?marke:alt.call(this,k);};});
  vorher?.(s);
  const neu=async()=>{const p=await c.newPage();p.on('pageerror',e=>s.fehler.push(e.message));p.setDefaultTimeout(8000);await p.goto(adresse+'#'+seite);return p;};
  const p=await neu();if(!vorher){await p.waitForSelector('#content > *');if(!besitzer)await bis(()=>s.blicke.length,'erste Meldung');}
  return {c,p,s,neu,FREI};
 }
 const los=(name,fn)=>t.test(name,async()=>{const k=[];try{await fn(async(...a)=>{const x=await konto(...a);k.push(x);return x;});for(const x of k)assert.deepEqual(x.s.fehler,[]);}finally{for(const x of k)await x.c.close();}});
 const teile=[];const probe=(...a)=>teile.push(los(...a));

 probe('Nichts Getipptes und kein Passwort verlässt den Browser',async konto=>{
  const {p,s}=await konto();s.zuschauer=true;s.takt=1;
  await p.locator('[name=antwort]').pressSequentially('Mondscheinsonate',{delay:20});await bis(()=>s.blicke.some(b=>b.schreibt==='Antwort'&&b.ungespeichert),'schreibt in Antwort');
  await p.locator('[name=client_secret]').pressSequentially('GOCSPX-Himbeere',{delay:70});await p.locator('[name=wort]').pressSequentially('Rumpelstilz',{delay:20});await p.click('#probe-dazu');await p.click('#probe-chips button');await p.click('#probe-neu');
  await bis(()=>s.blicke.flatMap(b=>b.klicks).length>=3,'Klicks gemeldet');
  await p.evaluate(()=>geheZu('access'));await p.click('#confirm-yes');await p.click('#passwort-klappe summary');await p.locator('#account-password [name=password]').pressSequentially('Vogelhaus-Sieben',{delay:40});await p.click('#account-password .feld:nth-of-type(2) [data-passwort-zeigen]');await p.locator('#account-password [name=password]').pressSequentially('-Acht',{delay:200});await warte(1500);
  const alles=s.blicke.map(b=>b.roh).join('\n');for(const wort of ['Mondschein','sonate','GOCSPX','Himbeere','Rumpelstilz','Vogelhaus','Acht'])assert.ok(!alles.includes(wort),wort);
  assert.ok(!s.blicke.some(b=>/pass|schl|client/i.test(b.schreibt)),'geheimes Feld genannt');assert.ok(s.blicke.some(b=>b.klicks.some(k=>k.text==='… weg')));
  assert.deepEqual(Object.keys(s.blicke[0]).filter(k=>k!=='um'&&k!=='roh').sort(),['geraet','klicks','schreibt','seite','sichtbar','titel','ungespeichert']);
 });
 probe('Jeder Klick hat einen Namen und ein Ziel, das man wiederfindet',async konto=>{
  const {p,s}=await konto();
  for(const q of ['#probe-neu','#probe-liste li:nth-child(2) button.danger','#probe-liste li:nth-child(1) button','#probe-mehr summary','#navigation .nav-link[data-seite=home]']){
   const vorher=s.blicke.flatMap(b=>b.klicks).length;await p.evaluate(x=>{window.gemeint=document.querySelector(x);},q);const gleich=await p.evaluate(()=>operatorLive.findeZiel(operatorLive.zielVon(window.gemeint))===window.gemeint);assert.equal(gleich,true,q);
   await p.click(q);await bis(()=>s.blicke.flatMap(b=>b.klicks).length>vorher,'Klick '+q);
  }
  await p.evaluate(()=>geheZu('probe'));await p.waitForSelector('#probe-form');
  // Der Besitzer darf auch eine Überschrift, einen ganzen Kasten oder ein Feld zeigen.
  for(const [q,ziel] of [['#probe-form [name=wort]','#probe-form > feld:wort'],['#content h2','titel:Probe@2'],['#content .panel','kasten:Probe'],['#probe-chips','#probe-chips']])assert.deepEqual(await p.evaluate(x=>{const e=document.querySelector(x),z=operatorLive.zielVon(e);return [z,operatorLive.findeZiel(z)===e];},q),[ziel,true]);
  const k=s.blicke.flatMap(b=>b.klicks);assert.deepEqual(k.map(x=>[x.text,x.ziel]),[['Neu','#probe-neu'],['Löschen','[data-id="8"] > knopf:Löschen'],['Bearbeiten','[data-id="7"] > knopf:Bearbeiten'],['Mehr','#probe-mehr > knopf:Mehr > auf'],['Start','[data-seite="home"]']]);
 });
 probe('Nur melden, wenn die Seite zu sehen ist, und ohne etwas anzufassen',async konto=>{
  const {p,s}=await konto();await warte(900);await p.evaluate(()=>{window.nav=document.querySelector('#navigation').firstElementChild;window.anders=0;new MutationObserver(l=>window.anders+=l.length).observe(document.querySelector('#app'),{childList:true,subtree:true,attributes:true,characterData:true});});
  const n=s.blicke.length;await bis(()=>s.blicke.length>n+1,'weitere Meldungen');assert.deepEqual(await p.evaluate(()=>[window.anders,window.nav===document.querySelector('#navigation').firstElementChild]),[0,true]);
  await p.evaluate(()=>{Object.defineProperty(document,'hidden',{configurable:true,get:()=>true});document.dispatchEvent(new Event('visibilitychange'));});await bis(()=>s.blicke.at(-1).sichtbar===false,'Abschied');
  const m=s.blicke.length;await warte(2600);assert.equal(s.blicke.length,m);
  await p.evaluate(()=>{Object.defineProperty(document,'hidden',{configurable:true,get:()=>false});document.dispatchEvent(new Event('visibilitychange'));});await bis(()=>s.blicke.length>m&&s.blicke.at(-1).sichtbar,'wieder da');
 });
 probe('Der Takt kommt vom Server, und das Auge zeigt sich, solange jemand zuschaut',async konto=>{
  const {p,s}=await konto();s.takt=15;await warte(1300);const n=s.blicke.length;await warte(1200);assert.equal(s.blicke.length,n);
  s.takt=1;s.zuschauer=true;await p.click('#probe-neu');await bis(()=>s.blicke.length>n,'früher nach einem Klick');await p.waitForSelector('.op-auge:visible');assert.equal((await p.textContent('.op-auge')).trim(),'Basti schaut gerade zu');
  assert.equal(await p.evaluate(()=>document.querySelector('.op-band').getBoundingClientRect().height),0);s.zuschauer=false;await p.waitForSelector('.op-auge',{state:'hidden'});
 });
 probe('Pause: Uhr des Servers, Text bleibt, Jarvis begrüßt, Eingabe geht weiter',async konto=>{
  const {p,s}=await konto({uhrFalsch:3600000});await p.fill('[name=antwort]','Das ist noch nicht fertig');await p.focus('[name=antwort]');
  s.status={art:'timeout',bis:s.jetzt()+7,grund:'Kurz durchatmen',zustimmung:false};await p.waitForSelector('.op-pause[open]');
  assert.match(await p.textContent('.op-pause-karte'),/Du hast gerade Pause\..*Weiter geht es in.*0:0[1-7].*Kurz durchatmen.*danach noch da/s);
  await p.keyboard.press('Escape');await p.keyboard.press('Escape');await p.keyboard.type('xyz');assert.equal(await p.evaluate(()=>document.querySelector('.op-pause').open),true);
  await bis(async()=>/Willkommen zurück/.test(await p.textContent('#op-pause-titel')),'Begrüßung',14000);assert.match(await p.textContent('.op-pause-karte'),/Dein Text ist noch da/);
  await p.click('.op-pause [data-op=weiter]');assert.equal(await p.inputValue('[name=antwort]'),'Das ist noch nicht fertig');assert.equal(await p.evaluate(()=>document.activeElement.name),'antwort');assert.equal(await p.isEnabled('#probe-form .primary'),true);
 });
 probe('Pause schon beim Öffnen, danach lädt die Seite von selbst',async konto=>{
  const {p,s,FREI}=await konto({vorher:x=>{x.status={art:'timeout',bis:Date.now()/1000+600,grund:'',zustimmung:false};}});
  await p.waitForSelector('.op-pause[open]');assert.equal(await p.$('#boot-error'),null);await bis(()=>s.blicke.length,'Nachfrage');s.status=FREI;await p.waitForSelector('#probe-form',{timeout:9000});assert.equal(await p.$('.op-pause[open]'),null);
 });
 probe('Website ist zu: ein Auftrag genügt, dann ist es sofort zu sehen',async konto=>{
  const {p,s,FREI}=await konto();s.takt=15;await warte(1200);s.status={art:'zu',bis:null,grund:'',zustimmung:false};await p.fill('[name=antwort]','neu');await p.click('#probe-form .primary');await p.waitForSelector('.op-pause[open]',{timeout:2500});
  assert.match(await p.textContent('.op-pause-karte'),/Die Website ist gerade zu\./);assert.equal(await p.isHidden('#toast'),true);s.status=FREI;await bis(async()=>/wieder da/.test(await p.textContent('#op-pause-titel')),'wieder offen');assert.equal(await p.inputValue('[name=antwort]'),'neu');
 });
 probe('Nachricht: Figur, Text und „Alles klar“',async konto=>{
  const {p,s}=await konto();s.post=[{id:11,art:'nachricht',text:'Hallo <b>du</b>',von:'ultron',name:'Ultron'},{id:12,art:'nachricht',text:'Zweite',von:'besitzer',name:'Basti'}];
  await p.waitForSelector('.op-blase');assert.equal(await p.textContent('.op-text'),'Hallo <b>du</b>');assert.ok(await p.$('.op-blase .figur-ultron'));assert.match(await p.textContent('.op-mehr'),/noch eine Nachricht/);await bis(async()=>/Ultron: Hallo/.test(await p.textContent('div.op-nur-hoeren[role=status]')),'Ansage');
  await p.click('.op-blase [data-op=klar]');assert.match(await p.textContent('.op-wer'),/Nachricht von Basti/);await p.click('.op-blase [data-op=klar]');await bis(()=>s.gelesen.join()==='11,12','gelesen');await warte(1300);assert.equal(await p.$('.op-blase'),null);
 });
 probe('Zurückgenommen: die Person erfährt es, mehrere werden eine Nachricht',async konto=>{
  const {p,s}=await konto();s.post=[{id:13,art:'nachricht',text:'Zurückgenommen: Du hast !witz ausgeschaltet.',von:'besitzer',name:'Basti'}];await p.waitForSelector('.op-blase');
  assert.equal(await p.textContent('.op-text'),'Basti hat etwas zurückgenommen.');assert.match(await p.textContent('.op-klein'),/^Du hast !witz ausgeschaltet\. Es ist wieder wie vorher\.$/);
  s.post.push({id:14,art:'nachricht',text:'Zurückgenommen: Du hast den Befehl !x gelöscht.',von:'besitzer',name:'Basti'});await bis(async()=>/2 Sachen/.test(await p.textContent('.op-text')),'eine Nachricht für beide');
  await p.click('.op-blase [data-op=klar]');await bis(()=>s.gelesen.join()==='13,14','beide gelesen');assert.equal(await p.$('.op-blase'),null);
 });
 probe('Speicherpunkt geladen: eine Nachricht, die offene Seite holt sich den neuen Stand',async konto=>{
  const {p,s}=await konto();await p.evaluate(()=>{window.gezeichnet=0;new MutationObserver(l=>{if(l.some(x=>x.target.id==='content'))window.gezeichnet++;}).observe(document.querySelector('#content'),{childList:true});});
  s.post=[{id:17,art:'nachricht',text:'Zurückgenommen: Du hast !x gelöscht.',von:'besitzer',name:'Basti'},{id:18,art:'nachricht',text:'Geladen: Vor dem Umbau',von:'besitzer',name:'Basti'}];await p.waitForSelector('.op-blase');
  await bis(async()=>/früheren Stand geladen/.test(await p.textContent('.op-text')),'ein Satz');await bis(()=>p.evaluate(()=>window.gezeichnet>0),'neu gezeichnet');assert.match(await p.textContent('.op-klein'),/„Vor dem Umbau“/);assert.equal((await p.textContent('.op-mehr')).trim(),'');
  await p.click('.op-blase [data-op=klar]');await bis(()=>s.gelesen.join()==='17,18','beide gelesen');assert.equal(await p.$('.op-blase'),null);
 });
 probe('Speicherpunkt geladen, hier steht noch etwas: Der Text bleibt, danach kommt der neue Stand',async konto=>{
  const {p,s}=await konto();await p.fill('[name=antwort]','noch nicht fertig');await p.evaluate(()=>{window.meinFeld=document.querySelector('[name=antwort]');});
  s.post=[{id:19,art:'nachricht',text:'Geladen: Dienstag',von:'besitzer',name:'Basti'}];await p.waitForSelector('.op-blase');assert.match(await p.textContent('.op-klein'),/noch da\. Sobald es gespeichert ist/);await warte(1500);assert.equal(await p.evaluate(()=>window.meinFeld.isConnected&&window.meinFeld.value),'noch nicht fertig');
  await p.click('.op-blase [data-op=klar]');await p.click('#probe-form .primary');await bis(()=>s.geschrieben.length,'gespeichert');await bis(()=>p.evaluate(()=>!window.meinFeld.isConnected&&!!document.querySelector('[name=antwort]')),'danach neu geladen');
 });
 probe('Hinweis nach dem ersten Anmelden: nie auf „Speichern“, nie auf der Leiste am Handy',async konto=>{
  const {p}=await konto({hinweis:true});await p.waitForSelector('.op-blase');assert.match(await p.textContent('.op-text'),/Der Besitzer dieser Website kann sehen/);
  const frei=()=>p.evaluate(()=>{const b=document.querySelector('.op-blase').getBoundingClientRect();return b.top>=0&&b.bottom<=innerHeight&&[...document.querySelectorAll('form.geaendert .speichern,.mobile-bottom-bar')].map(e=>e.getBoundingClientRect()).filter(r=>r.width&&r.bottom>0&&r.top<innerHeight).every(r=>r.bottom<=b.top||r.top>=b.bottom);});
  for(const [width,height] of [[390,844],[360,640],[1200,800],[1440,900]]){
   await p.setViewportSize({width,height});await bis(frei,`frei bei ${width}, ohne Änderung`);await p.fill('[name=antwort]','neu '+width);await p.waitForSelector('form.geaendert');await bis(frei,`frei bei ${width}, beim Schreiben`);await p.evaluate(()=>document.activeElement.blur());await bis(frei,`frei bei ${width}, nach dem Schreiben`);
   await warte(400);assert.equal(await frei(),true,`bleibt frei bei ${width}`);await p.fill('[name=antwort]','alt');await p.waitForSelector('form.geaendert',{state:'detached'});
  }
 });
 probe('Hinweis bei späteren Anmeldungen: macht „Speichern“ Platz und kommt danach wieder',async konto=>{
  const {p}=await konto({hinweis:true,vorher:()=>{}});await p.waitForSelector('.op-blase');await p.evaluate(()=>{localStorage.setItem('op-hinweis-u1','frühere-anmeldung');});await p.reload();await p.waitForSelector('#toast:visible');assert.match(await p.textContent('#toast'),/Der Besitzer dieser Website/);assert.equal(await p.$('.op-blase'),null);
  await p.fill('[name=antwort]','neu');await p.waitForSelector('#toast',{state:'hidden',timeout:1500});await warte(1300);assert.equal(await p.isHidden('#toast'),true);await p.fill('[name=antwort]','alt');await p.waitForSelector('#toast:visible',{timeout:4000});
 });
 probe('Alle abgelehnt: eine Nachricht statt drei',async konto=>{
  const {p,s}=await konto(),a=(id,text)=>({id,text:`möchte ${text} ändern`,status:'offen',antwort:'',zeit:s.jetzt()});s.anfragen=[a(1,'!a'),a(2,'!b'),a(3,'!c')];await p.waitForSelector('.op-warten:visible');
  s.anfragen=s.anfragen.map(x=>({...x,status:'nein'}));await p.waitForSelector('.op-blase');assert.equal(await p.textContent('.op-text'),'Basti hat zu 3 Änderungen Nein gesagt.');await p.click('.op-blase [data-op=klar]');await warte(1300);assert.equal(await p.$('.op-blase'),null);
 });
 probe('Während der Pause: Nachrichten kommen an, Hingehen wartet',async konto=>{
  const {p,s,FREI}=await konto();s.status={art:'timeout',bis:Date.now()/1000+300,grund:'',zustimmung:false};await p.waitForSelector('.op-pause[open]');
  s.post=[{id:15,art:'holen',seite:'probe-b',text:'',von:'jarvis'},{id:16,art:'nachricht',text:'Komm in den Discord',von:'jarvis'}];await p.waitForSelector('.op-pause .op-blase');assert.equal(await p.textContent('.op-text'),'Komm in den Discord');
  await p.click('.op-pause .op-blase [data-op=klar]');await bis(()=>s.gelesen.includes(16),'gelesen');assert.ok(!s.gelesen.includes(15));s.status=FREI;await bis(()=>s.gelesen.includes(15),'danach hingegangen');
 });
 probe('Komm hierher: von selbst, wenn nichts offen ist',async konto=>{
  const {p,s}=await konto();s.post=[{id:21,art:'holen',seite:'probe-b',text:'',von:'jarvis'}];await p.waitForSelector('.op-blase');assert.match(await p.textContent('.op-text'),/Komm mit! Basti möchte dir „Zweite Probe“ zeigen/);
  await p.waitForSelector('#probe-ziel');await bis(()=>s.gelesen.includes(21),'angekommen');
 });
 probe('Komm hierher mit offenem Text: erst fragen, nach dem Speichern geht es los',async konto=>{
  const {p,s}=await konto();await p.fill('[name=antwort]','wichtig');s.post=[{id:22,art:'holen',seite:'probe-b',text:'',von:'jarvis'}];await p.waitForSelector('.op-blase');assert.match(await p.textContent('.op-klein'),/noch etwas nicht gespeichert/);
  await p.click('.op-blase [data-op=los]');await p.waitForSelector('#confirm-dialog[open]');await p.click('#confirm-cancel');await p.waitForSelector('.op-komm:visible');assert.equal(await p.inputValue('[name=antwort]'),'wichtig');assert.deepEqual(s.gelesen,[]);
  await p.click('#probe-form .primary');await bis(()=>s.geschrieben.length,'gespeichert');await p.waitForSelector('.op-blase');await p.click('.op-blase [data-op=los]');await p.waitForSelector('#probe-ziel');await bis(()=>s.gelesen.includes(22),'angekommen');
 });
 probe('Zeig ihm das: aufklappen, hinrollen, Rahmen',async konto=>{
  const {p,s}=await konto();s.post=[{id:31,art:'zeigen',seite:'probe',ziel:'#probe-tief',text:'Drück hier drauf.',von:'jarvis'}];await p.waitForSelector('.op-ring');await bis(()=>p.evaluate(()=>{const r=document.querySelector('.op-ring').getBoundingClientRect(),z=document.querySelector('#probe-tief').getBoundingClientRect(),b=document.querySelector('.op-blase').getBoundingClientRect();return Math.abs(r.top-z.top+7)<2&&z.top>0&&z.bottom<innerHeight&&(z.bottom<b.top||z.top>b.bottom);}),'Rahmen liegt frei');
  await p.evaluate(()=>render());await bis(()=>p.evaluate(()=>!document.querySelector('.op-ring').hidden||!document.querySelector('#probe-mehr').open),'Rahmen hält');await p.click('.op-blase [data-op=klar]');assert.equal(await p.$('.op-ring'),null);
  s.post=[{id:32,art:'zeigen',seite:'probe',ziel:'#gibt-es-nicht',text:'',von:'jarvis'}];await bis(async()=>/gerade nicht zu sehen/.test(await p.textContent('.op-klein')),'ehrlich');
 });
 probe('Nur schauen: Felder zu, Text bleibt, danach wie vorher',async konto=>{
  const {p,s,FREI}=await konto();await p.fill('[name=antwort]','halb fertig');s.status={art:'eingefroren',bis:null,grund:'',zustimmung:false};await p.waitForSelector('.op-nur:visible');assert.equal((await p.textContent('.op-nur')).trim(),'Du kannst gerade nur schauen, bis Basti dich wieder freigibt.');
  // Ein gesperrter Knopf sagt nichts, darum wackelt die Zeile oben.
  const k=await p.locator('#probe-form .primary').boundingBox();await p.mouse.click(k.x+8,k.y+8);await p.waitForSelector('.op-band .op-stups',{timeout:600});
  assert.deepEqual(await p.evaluate(()=>[...document.querySelectorAll('[name=antwort],#probe-form .primary,#probe-neu,#probe-liste .danger')].map(e=>e.disabled)),[true,true,true,true,true]);
  await p.evaluate(()=>{document.querySelector('#probe-form').classList.remove('geaendert');geheZu('access');});await p.waitForSelector('#account-password',{state:'attached'});assert.equal(await p.evaluate(()=>[...document.querySelectorAll('#account-password input,#ansicht-schalter input')].some(e=>e.disabled)),false);
  await p.evaluate(()=>geheZu('probe'));await p.waitForSelector('#probe-form');assert.equal(await p.isDisabled('[name=antwort]'),true);s.status=FREI;await bis(()=>p.isEnabled('[name=antwort]'),'wieder offen');assert.equal(await p.isDisabled('#probe-form .primary'),true);await p.fill('[name=antwort]','x');assert.equal(await p.isEnabled('#probe-form .primary'),true);
 });
 probe('Erst fragen: klarer Hinweis, Liste und später das Ergebnis',async konto=>{
  const {p,s,FREI}=await konto();s.status={...FREI,zustimmung:true};await p.waitForSelector('.op-blase');assert.match(await p.textContent('.op-text'),/schaut sich deine Änderungen ab jetzt zuerst an/);await p.click('.op-blase [data-op=klar]');s.antwortAuf=[{wartet:true,anfrage:41,text:'möchte die Antwort ändern'},202];await p.fill('[name=antwort]','neu');await p.click('#probe-form .primary');await p.waitForSelector('.op-warten:visible');
  assert.match(await p.textContent('.op-warten'),/Eine Änderung wartet auf Basti/);assert.equal(await p.textContent('#probe-form .speichern-status'),'Wartet auf Zustimmung');assert.equal(await p.evaluate(()=>document.querySelector('#toast').classList.contains('error')),false);assert.equal(await p.evaluate(()=>ungespeichert()),false);
  s.anfragen=[{id:41,text:'möchte die Antwort ändern',status:'offen',antwort:'',zeit:s.jetzt()}];await p.click('.op-warten');assert.match(await p.textContent('.op-liste'),/Du möchtest die Antwort ändern.*Wartet noch/s);
  s.anfragen=[{...s.anfragen[0],status:'nein',antwort:'Bitte so lassen.'}];await p.waitForSelector('.op-blase');assert.match(await p.textContent('.op-blase'),/Basti hat Nein gesagt.*Bitte so lassen/s);await p.click('.op-blase [data-op=klar]');await p.waitForSelector('.op-warten',{state:'hidden'});await warte(1300);assert.equal(await p.$('.op-blase'),null);
 });
 probe('Gesperrte Seite: ein Satz mit Schloss, ohne rote Meldung',async konto=>{
  const {p,s}=await konto();s.antwortAuf=[{error:'Basti hat das gesperrt.',schloss:{}},423];await p.fill('[name=antwort]','neu');await p.click('#probe-form .primary');await bis(async()=>await p.textContent('#toast')==='Basti hat das gesperrt.','Satz');assert.equal(await p.evaluate(()=>document.querySelector('#toast').classList.contains('error')),false);assert.equal(await p.inputValue('[name=antwort]'),'neu');
  s.schloesser=[{id:1,was:'seite',ziel:'probe',name:'Probe',grund:''}];await p.waitForSelector('.op-nur:visible');assert.match(await p.textContent('.op-nur'),/Basti hat diese Seite gesperrt/);assert.equal(await p.isDisabled('[name=antwort]'),true);s.schloesser=[];await bis(()=>p.isEnabled('[name=antwort]'),'wieder auf');
 });
 probe('Alter Server: still und ohne Spuren',async konto=>{
  const {p,s}=await konto({hinweis:true,vorher:x=>{x.alt=true;}});await p.waitForSelector('#probe-form');await bis(()=>s.blicke.length,'einmal gefragt');await p.click('#probe-neu');await warte(3000);assert.equal(s.blicke.length,1);assert.equal(await p.$('.op-live'),null);assert.equal(await p.isHidden('#toast'),true);
 });
 probe('Der Besitzer meldet nichts, die Hilfen für seine Seite sind da',async konto=>{
  const {p,s}=await konto({besitzer:true,hinweis:true});await p.click('#probe-neu');await warte(1500);assert.equal(s.blicke.length,0);assert.equal(await p.$('.op-blase'),null);assert.equal(await p.evaluate(()=>operatorLive.markiere('#probe-neu')),true);assert.ok(await p.$('.op-ring'));
  // „Ansehen als“ tauscht das Konto aus, ohne Anmeldung dazwischen. Auch dann bleibt es still.
  await p.evaluate(()=>{currentUser={...currentUser,id:'u2',is_owner:false};document.querySelector('#app').hidden=true;document.querySelector('#app').hidden=false;});await warte(1300);assert.equal(s.blicke.length,0);
 });
 probe('Zwei Fenster: eines meldet, beide wissen Bescheid',async konto=>{
  const {p,s,neu}=await konto();const q=await neu();await q.waitForSelector('#probe-form');await q.click('#probe-neu');await warte(700);await q.evaluate(()=>{geheZu('probe-b');});await warte(1300);const n=s.blicke.length;await warte(3000);
  assert.ok(s.blicke.slice(n).every(b=>b.seite==='probe-b'),'das andere Fenster meldet mit');s.zuschauer=true;await p.waitForSelector('.op-auge:visible');
  s.post=[{id:51,art:'nachricht',text:'Hi',von:'jarvis'}];await q.waitForSelector('.op-blase');await p.click('#probe-neu');await p.waitForSelector('.op-blase');await p.click('.op-blase [data-op=klar]');await q.waitForSelector('.op-blase',{state:'detached'});
 });
 probe('Verbindung weg: seltener fragen, nichts verlieren, keine Meldung',async konto=>{
  const {p,s}=await konto();s.weg=true;const n=s.blicke.length;await p.click('#probe-neu');await warte(2500);assert.equal(await p.isHidden('#toast'),true);s.weg=false;await p.evaluate(()=>window.dispatchEvent(new Event('online')));await bis(()=>s.blicke.slice(n).flatMap(b=>b.klicks).some(k=>k.text==='Neu'),'Klick nachgereicht');
 });
 probe('Abgemeldet: Anmeldung kommt, der Text bleibt',async konto=>{
  const {p,s}=await konto();await p.fill('[name=antwort]','bleibt hier');s.abgemeldet=true;await p.waitForSelector('#login-form:visible');assert.match(await p.textContent('#login-description'),/noch da/);assert.equal(await p.inputValue('[name=antwort]'),'bleibt hier');const n=s.blicke.length;await warte(1500);assert.equal(s.blicke.length,n);
 });
 probe('Einmal nach dem Anmelden: Der Besitzer kann zusehen',async konto=>{
  const {p}=await konto({hinweis:true});await p.waitForSelector('.op-blase');assert.match(await p.textContent('.op-text'),/Der Besitzer dieser Website kann sehen, was du hier machst/);await p.click('.op-blase [data-op=klar]');await p.reload();await p.waitForSelector('#probe-form');await warte(1300);assert.equal(await p.$('.op-blase'),null);assert.equal(await p.isHidden('#toast'),true);
 });
 await Promise.all(teile);
});
