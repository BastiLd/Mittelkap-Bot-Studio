// Prüft die Logos der Plattformen ohne Browser: node --test Webseite/tests/test_logos.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import {fileURLToPath} from 'node:url';

const PUBLIC=fileURLToPath(new URL('../public/',import.meta.url)),STATIC=PUBLIC+'static/';
const lese=name=>fs.readFileSync(STATIC+name,'utf8');
const stile=[];
const seite={createElement:()=>({}),head:{prepend:el=>stile.push(el.textContent)}};
const w={};vm.runInNewContext(lese('logos.js'),{window:w,document:seite,URL});
const {plattformLogo,plattformName,plattformAusLink}=w;
const NAMEN={twitch:'Twitch',youtube:'YouTube',tiktok:'TikTok',discord:'Discord',instagram:'Instagram',twitter:'X (Twitter)',facebook:'Facebook',playstation:'PlayStation',xbox:'Xbox',nintendo:'Nintendo',linktree:'Linktree',github:'GitHub',google:'Google',steam:'Steam',kick:'Kick',paypal:'PayPal',spotify:'Spotify',threads:'Threads',bluesky:'Bluesky'};
const dateien=fs.readdirSync(STATIC+'logos').sort();

/* Kleiner, strenger Leser: Nur diese Elemente und Eigenschaften dürfen in einem Logo vorkommen. */
const ERLAUBT={svg:'xmlns viewBox class data-plattform focusable role aria-label aria-hidden',title:'',g:'fill stroke stroke-width stroke-linecap stroke-linejoin',path:'fill fill-rule d',rect:'x y width height rx fill',circle:'cx cy r fill',defs:'',
 linearGradient:'id gradientUnits x1 y1 x2 y2',radialGradient:'id gradientUnits cx cy r',stop:'offset stop-color stop-opacity'};
const ZAHLEN={m:2,l:2,h:1,v:1,c:6,s:4,q:4,t:2,a:7,z:0};
const ZAHL='-?(?:\\d+\\.?\\d*|\\.\\d+)',BOGEN=new RegExp('\\s*'+[ZAHL,ZAHL,ZAHL,'[01]','[01]',ZAHL,ZAHL].map(z=>`(${z})`).join('[ ,]?'),'g');
function pfadPruefen(d,wo){
 assert.match(d,/^M/,wo+': Ein Pfad fängt mit M an');
 for(const [,befehl,rest] of d.matchAll(/([a-z])([^a-df-z]*)/gi)){
  const n=ZAHLEN[befehl.toLowerCase()];assert.notEqual(n,undefined,`${wo}: unbekannter Befehl ${befehl}`);
  // Bei Bögen dürfen die beiden Schalter (0 oder 1) ohne Abstand an der nächsten Zahl kleben.
  const werte=befehl.toLowerCase()==='a'?[...rest.matchAll(BOGEN)].flatMap(m=>m.slice(1)):rest.match(new RegExp(ZAHL,'g'))||[];
  if(n===0)assert.equal(werte.length,0,wo+': nach z kommt nichts');
  else assert.ok(werte.length>0&&werte.length%n===0,`${wo}: ${befehl} hat ${werte.length} Zahlen`);
  for(const z of werte)assert.ok(Number.isFinite(Number(z)),`${wo}: ${z}`);
 }
}
function svgPruefen(svg,wo){
 const offen=[],kennungen=[],verweise=[];let ende=0;
 for(const m of svg.matchAll(/<(\/?)([a-zA-Z]+)((?:\s+[\w:-]+="[^"<>]*")*)\s*(\/?)>/g)){
  const dazwischen=svg.slice(ende,m.index);ende=m.index+m[0].length;
  assert.ok(!/[<>]/.test(dazwischen),wo+': kaputtes Element '+dazwischen);
  if(dazwischen.trim())assert.equal(offen.at(-1),'title',wo+': Text steht nur im Titel');
  const [,zu,name,rest,selbst]=m;
  if(zu){assert.equal(offen.pop(),name,`${wo}: </${name}> passt nicht`);continue;}
  assert.ok(name in ERLAUBT,`${wo}: <${name}> hat in einem Logo nichts zu suchen`);
  if(!offen.length)assert.equal(name,'svg',wo+': außen steht svg');
  for(const [,k,v] of rest.matchAll(/([\w:-]+)="([^"]*)"/g)){
   assert.ok(ERLAUBT[name].split(' ').includes(k),`${wo}: ${k} an <${name}>`);
   if(k==='xmlns')assert.equal(v,'http://www.w3.org/2000/svg');else assert.ok(!/javascript:|https?:|data:|\/\//i.test(v),`${wo}: fremde Adresse in ${k}`);
   if(k==='id')kennungen.push(v);if(k==='d')pfadPruefen(v,wo);
   const u=/url\(([^)]*)\)/.exec(v);if(u)verweise.push(u[1]);
  }
  if(!selbst)offen.push(name);
 }
 assert.equal(svg.slice(ende).trim(),'',wo+': nach dem Ende steht noch etwas');assert.deepEqual(offen,[],wo+': nicht alles ist geschlossen');
 assert.match(svg,/^<svg [^>]*viewBox="0 0 48 48"/,wo+': viewBox fehlt');
 assert.equal(new Set(kennungen).size,kennungen.length,wo+': doppelte Kennung');
 for(const v of verweise)assert.ok(v[0]==='#'&&kennungen.includes(v.slice(1)),`${wo}: Verweis ${v} führt ins Leere`);
 return kennungen;
}
const innen=svg=>svg.replace(/^<svg[^>]*>/,'').replace(/<\/svg>\s*$/,'');

test('Jede Datei ist ein sauberes, kleines SVG',()=>{
 assert.ok(dateien.length>=19);
 for(const f of dateien){assert.match(f,/^[a-z]+(-hell)?\.svg$/);const svg=lese('logos/'+f);svgPruefen(svg,f);assert.ok(svg.length<4096,`${f} ist mit ${svg.length} Zeichen zu groß`);}
});

test('Alle Plattformen sind da und richtig geschrieben',()=>{
 assert.deepEqual([...plattformLogo.namen].sort(),Object.keys(NAMEN).sort());
 for(const [k,name] of Object.entries(NAMEN)){assert.equal(plattformName(k),name);assert.equal(plattformName(' '+k.toUpperCase()+' '),name);svgPruefen(plattformLogo(k),k);assert.ok(dateien.includes(k+'.svg'),k+'.svg fehlt');}
 assert.equal(plattformName('x'),'X');assert.equal(plattformLogo('x'),plattformLogo('twitter'));
});

test('logos.js und die Dateien zeigen dasselbe Bild',()=>{
 for(const k of plattformLogo.namen){
  const js=innen(plattformLogo(k)).replace(new RegExp(`logo-${k}-\\d+`,'g'),k);
  assert.equal(innen(lese(`logos/${k}.svg`)),js.replaceAll('var(--marke-schwarz,#000)','#000'),k);
  assert.equal(dateien.includes(k+'-hell.svg'),js.includes('--marke-schwarz'),k+': Fassung für dunklen Grund');
  if(js.includes('--marke-schwarz'))assert.equal(innen(lese(`logos/${k}-hell.svg`)),js.replaceAll('var(--marke-schwarz,#000)','#fff'),k+'-hell');
 }
});

test('Die Farben sind die der Marken',()=>{
 const FARBEN={youtube:['#ff0033','#ffffff'],twitch:['#9146ff','#fff'],tiktok:['#25f4ee','#fe2c55'],discord:['#5865f2'],facebook:['#0866ff'],playstation:['#0070d1'],nintendo:['#e60012'],linktree:['#45e55f'],google:['#4285f4','#34a853','#fbbc04','#e94235'],kick:['#53fc18'],paypal:['#002991','#60cdff','#008cff'],spotify:['#1ed760'],bluesky:['#006aff']};
 for(const [k,farben] of Object.entries(FARBEN))for(const f of farben)assert.ok(plattformLogo(k).toLowerCase().includes(f),`${k} ohne ${f}`);
 // Schwarze Logos wären auf dunklem Grund weg. Sie wechseln mit dem Design.
 for(const k of ['tiktok','twitter','github','threads'])assert.match(plattformLogo(k),/fill="var\(--marke-schwarz,#000\)"/,k);
 for(const design of ['dark','midnight','graphite'])assert.ok(stile[0].includes(`[data-theme=${design}]`),design);
 for(const design of ['retro','paper'])assert.ok(!stile[0].includes(`[data-theme=${design}]`),design);
});

test('Mehrere gleiche Logos auf einer Seite stören sich nicht',()=>{
 const viele=['instagram','instagram','steam','xbox','steam','xbox','instagram'].map(k=>svgPruefen(plattformLogo(k),k)).flat();
 assert.ok(viele.length>=7);assert.equal(new Set(viele).size,viele.length);
 // Ohne Verlauf bleibt der Text gleich. Dann malt eine Seite nichts neu, wenn sich nichts geändert hat.
 for(const k of ['twitch','youtube','tiktok','discord'])assert.equal(plattformLogo(k),plattformLogo(k));
});

test('Unbekannte Namen geben eine Weltkugel und nie einen Fehler',()=>{
 const kugel=innen(plattformLogo('gibt es nicht'));
 for(const n of [undefined,null,'','  ',0,{},[],'constructor','__proto__','toString','hasOwnProperty','<script>alert(1)</script>','"><img src=x>','mastodon']){
  const svg=plattformLogo(n);svgPruefen(svg,String(n));assert.equal(innen(svg),kugel,String(n));assert.match(svg,/data-plattform=""/);assert.match(svg,/stroke="currentColor"/);
 }
 assert.equal(plattformName('mastodon'),'Mastodon');assert.equal(plattformName(undefined),'');assert.equal(plattformName('constructor'),'Constructor');
});

test('Mit Titel wird das Logo vorgelesen, ohne nicht',()=>{
 assert.match(plattformLogo('youtube'),/aria-hidden="true"/);assert.doesNotMatch(plattformLogo('youtube'),/role="img"|<title>/);
 const mit=plattformLogo('youtube',{titel:true});assert.match(mit,/role="img" aria-label="YouTube"><title>YouTube<\/title>/);assert.doesNotMatch(mit,/aria-hidden/);
 assert.match(plattformLogo('',{titel:true}),/aria-label="Webseite"/);
 const boese=plattformLogo('twitch',{titel:'"><script>',klasse:'gross" onload="x'});svgPruefen(boese,'böse Angaben');assert.doesNotMatch(boese,/<script|" onload/);
 assert.match(plattformLogo('twitch',{klasse:'gross'}),/class="plattform-logo gross"/);
});

test('Aus einem Link wird die richtige Plattform',()=>{
 for(const [link,k] of [['https://www.youtube.com/@name','youtube'],['youtu.be/abc','youtube'],['https://m.twitch.tv/name','twitch'],['https://vm.tiktok.com/x','tiktok'],['https://discord.gg/abc','discord'],['http://x.com/name','twitter'],['https://twitter.com/name','twitter'],['https://open.spotify.com/artist/1','spotify'],['https://linktr.ee/name','linktree'],['https://store.steampowered.com/','steam'],['https://bsky.app/profile/x','bluesky'],['https://www.paypal.me/name','paypal']])assert.equal(plattformAusLink(link),k,link);
 for(const link of ['','kein link','https://youtube.com.beispiel.de/','https://notyoutube.com','https://beispiel.de/youtube.com','javascript:alert(1)','mailto:a@twitch.tv',undefined,null,'https://netflix.com'])assert.equal(plattformAusLink(link),'',String(link));
});

test('Jede Seite bekommt die Logos vor allen anderen Skripten',()=>{
 const html=fs.readFileSync(PUBLIC+'index.html','utf8'),skripte=[...html.matchAll(/<script src="\/static\/([\w-]+\.js)/g)].map(m=>m[1]);
 assert.equal(skripte[0],'logos.js');assert.match(fs.readFileSync(PUBLIC+'sw.js','utf8'),/'\/static\/logos\.js/);
});

test('Die Discord-Seiten nehmen die echten Logos',()=>{
 const seiten=lese('discord-seiten.js'),liste=/const PLATTFORMEN=(\[[^\]]+\])/.exec(seiten);assert.ok(liste);
 for(const k of JSON.parse(liste[1].replaceAll("'",'"')))assert.ok(plattformLogo.namen.includes(k),k);
 assert.match(seiten,/plattformLogo\(/);assert.doesNotMatch(seiten,/const plattformName=/);
});
