/* Wer nur einzelne Rechte hat, bekommt vom Server nur einen Teil der Daten. Die Seiten für Social Media müssen das aushalten. */
import test from 'node:test';
import assert from 'node:assert/strict';
import {existsSync,readFileSync} from 'node:fs';

const lies=pfad=>readFileSync(new URL(pfad,import.meta.url),'utf8');
const social=lies('../public/static/social.js'),server=lies('../social_api.py'),rechte=lies('../../Jarvis/botapp/dashboard_auth.py');
const seiten=[...social.matchAll(/^neueSeite\('([\w-]+)',.*?,(\w+)((?:,'[\w.]+')*)\);$/gm)].map(m=>({id:m[1],rechte:[...m[3].matchAll(/'([\w.]+)'/g)].map(r=>r[1])}));

test('jede Seite hat ein eigenes Recht zum Ansehen, das es wirklich gibt',()=>{
 assert.equal(seiten.length,10);
 for(const s of seiten){
  assert.ok(s.rechte.length,`${s.id} hat kein Recht`);
  for(const r of s.rechte)assert.ok(rechte.includes(`("${r}", `)||rechte.includes(`"${r}": (`),`${s.id}: ${r} steht nicht im Katalog`);
 }
 // Nur die Übersicht ist für alle da, die irgendetwas im Bereich sehen dürfen.
 assert.deepEqual(seiten.filter(s=>s.rechte.includes('social.view')).map(s=>s.id),['social']);
});

test('was der Server weglassen kann, hat einen leeren Ersatz',()=>{
 const zustand=server.slice(server.indexOf('async def state_view'),server.indexOf('async def state(request)'));
 const teile=[...zustand.matchAll(/\("(\w+)", "\w+", store\.\w+\)/g)].map(m=>m[1]);
 assert.ok(teile.includes('commands')&&teile.includes('log')&&teile.length>=6,teile.join());
 const ersatz=social.match(/const NICHTS=\{([^}]*)\}/)[1];
 for(const teil of [...teile,'giveaway','entries','pauses','regulars'])assert.match(ersatz,new RegExp(`(^|,)${teil}:`),`${teil} fehlt in NICHTS`);
});

test('Einstellungen, die fehlen, kommen aus den Vorgaben und gehen beim Speichern nicht verloren',()=>{
 assert.match(social,/settings:\{\.\.\.neu\.catalog\?\.defaults,\.\.\.neu\.settings\}/);
 assert.match(social,/S\.settings=\{\.\.\.S\.settings,\.\.\.r\.settings\}/);
 assert.match(server,/"catalog": schema\.catalog\(\)/);
});

/* --- Einzelne Rechte --------------------------------------------------------------------------------- */
const css=lies('../public/static/social.css'),schema=lies('../../Chatbot/social/schema.py');
const blaetter=[...new Set([...rechte.matchAll(/\("(social\.[\w.]+)", "/g)].map(m=>m[1]))];
const genutzt=[...social.matchAll(/recht\('([\w.]+)'\)/g)].map(m=>'social.'+m[1]);

test('jeder Knopf fragt nach genau dem Recht, das auch der Server prüft',()=>{
 assert.ok(blaetter.length>=45,String(blaetter.length));
 for(const r of genutzt)assert.ok(blaetter.includes(r),`${r} gibt es nicht`);
 // Die groben Rechte heißen nur „darf irgendetwas davon“. Damit wird nichts mehr freigeschaltet.
 assert.doesNotMatch(social,/can\('social\.(edit|moderate|giveaway|connect|view)'\)|recht\('(edit|moderate|giveaway|connect)'\)/);
 // Diese werden aus zwei Teilen zusammengesetzt.
 const gebaut=[...['befehle','timer','links'].flatMap(a=>['neu','aendern','schalten','loeschen'].map(w=>`social.${a}.${w}`)),'social.verbinden.twitch','social.verbinden.youtube','social.pause.kurz','social.pause.lang',...['schalten','aufgaben'].map(w=>'social.bots.'+w),'social.zuruf','social.schutz.woerter','social.schutz.ausnahmen','social.schutz.regeln'];
 assert.match(social,/recht\(`\$\{a\}\.\$\{was\}`\)/);assert.match(social,/recht\('verbinden\.'\+p\)/);assert.match(social,/recht\(s<=600\?'pause\.kurz':'pause\.lang'\)/);
 for(const r of blaetter.filter(r=>!/^social\.(view\.|probe$)/.test(r)))assert.ok(genutzt.includes(r)||gebaut.includes(r),`${r} wird auf keiner Seite beachtet`);
});

test('jedes Feld beim Schutz hat dasselbe Recht wie auf dem Server',()=>{
 const feldRecht=new Function(social.match(/const feldRecht=[^\n]*\n/)[0]+'return feldRecht;')();
 for(const [,feld,recht] of server.match(/GUARD_RIGHTS = \{([^}]*)\}/)[1].matchAll(/"(\w+)": "social\.([\w.]+)"/g))if(feld!=='aktiv')assert.equal(feldRecht(feld),recht,feld);
 assert.equal(feldRecht('erlaubt_neu'),'schutz.ausnahmen');for(const n of ['stufe1','prozent','hoechstens'])assert.equal(feldRecht(n),'schutz.regeln',n);
});

test('Vorlagen mit einem Link gibt es nur, wenn der Link da ist oder man ihn eintragen darf',()=>{
 const quelle=social.match(/const linksIn=[^\n]*\nconst vorlageGeht=[^\n]*\n/)[0];
 const geht=(darf,da,sieht=true)=>new Function('befehlMit','recht','linksBekannt','linkDa',quelle+'return vorlageGeht;')(()=>null,()=>darf,()=>sieht,n=>da.includes(n))({name:'x',reply:'Schau: {link:instagram}'});
 assert.equal(geht(false,[]),false);assert.equal(geht(true,[]),true);assert.equal(geht(false,['instagram']),true);assert.equal(geht(false,['instagram'],false),false);
});

/* --- Jarvis und Ultron getrennt ------------------------------------------------------------------------ */
const aufgaben=[...schema.match(/^TASKS = \{([\s\S]*?)^\}/m)[1].matchAll(/^ {4}"(\w+)": \("(\w+)"/gm)].map(m=>({id:m[1],wer:m[2]}));
function mitStand(settings,verbunden=['twitch','youtube']){
 const von=social.indexOf('const PLATTFORMEN='),bis=social.indexOf('/* Kurzes Schild: wer das macht');
 return new Function('S','PLATTFORM','NAME','verbunden',social.slice(von,bis)+'return {gehtAuf,fehltAuf,botWo,aufgabeAn,WESSEN};')({settings},{twitch:'Twitch',youtube:'YouTube'},{jarvis:'Jarvis',ultron:'Ultron'},p=>verbunden.includes(p));
}

test('die Seite „Verbinden“ kennt jede Aufgabe, die der Chat-Bot nennt',()=>{
 assert.ok(aufgaben.length>=9);const block=social.match(/^const AUFGABE=\{([\s\S]*?)^\};/m)[1];
 for(const {id} of aufgaben){const zeile=block.match(new RegExp(`^ ${id}:\\{(.*)\\},?$`,'m'))?.[1];assert.ok(zeile,`${id} fehlt`);assert.match(zeile,/aus:'[^']+\.'/,`${id}: Satz, was dann fehlt`);
  const icon=zeile.match(/icon:'(\w+)'/)[1];assert.match(social,new RegExp(`^ ${icon}:'<`,'m'),`${id}: Bild ${icon}`);const ziel=zeile.match(/seite:'([\w-]+)'/)?.[1];if(ziel)assert.ok(seiten.some(s=>s.id===ziel),ziel);}
 for(const stelle of ['data-platt="${p}"','data-slot="${p}:kanal"','id="s-wo"','id="s-aufgaben"','id="s-kanal"','id="s-eigen"','data-bot-wahl='])assert.ok(social.includes(stelle),stelle);
 // „data-konto“ gehört der Seite „Operator“. Dort öffnet ein Klick darauf „Konto & Aussehen“.
 assert.ok(!social.includes('data-konto')&&!css.includes('data-konto'));
});

test('was aus ist, steht auch so da: je Plattform, je Aufgabe, mit Vertretung',()=>{
 const an={jarvis:true,ultron:true},aus={jarvis:false,ultron:false},frei={befehle:true,links:true,schutz:true,pausen:true};
 let s=mitStand({bots:{twitch:an,youtube:{jarvis:true,ultron:false}},aufgaben:frei});
 assert.deepEqual(s.gehtAuf('schutz'),['twitch']);assert.deepEqual(s.gehtAuf('links'),['twitch','youtube']);assert.deepEqual(s.fehltAuf('pausen'),['youtube']);
 s=mitStand({bots:{twitch:{jarvis:false,ultron:true},youtube:aus},aufgaben:frei});
 assert.deepEqual(s.gehtAuf('befehle'),['twitch'],'Ultron springt bei Befehlen ein');assert.deepEqual(s.gehtAuf('links'),[]);assert.deepEqual(s.botWo('jarvis'),[]);
 s=mitStand({bots:{twitch:an,youtube:an},aufgaben:{...frei,links:false},plaudern_aktiv:false});assert.deepEqual(s.gehtAuf('links'),[]);assert.equal(s.aufgabeAn('plaudern'),false);
 // Ohne Angaben vom Server gilt alles als an. Eine Plattform, die nicht verbunden ist, wird nicht angemahnt.
 assert.deepEqual(mitStand({}).fehltAuf('schutz'),[]);assert.deepEqual(mitStand({bots:{twitch:an,youtube:aus},aufgaben:frei},['twitch']).fehltAuf('schutz'),[]);
 for(const [a,wer] of Object.entries(s.WESSEN)){const echt=aufgaben.find(x=>x.id===a);assert.ok(echt,a);if(wer)assert.equal(wer,echt.wer,a);}
});

/* Holt Funktionen aus social.js und gibt ihnen nur das, was sie brauchen. */
function ausSocial(anfang,ende,namen,settings,verbunden=['twitch','youtube'],mehr={}){
 const von=social.indexOf('const PLATTFORMEN='),bis=social.indexOf('/* Kurzes Schild: wer das macht'),teil=social.slice(social.indexOf(anfang),social.indexOf(ende)),umgebung={
  S:{settings:{zuruf_aktiv:true,plaudern_aktiv:true,...settings},worker:{online:true,live:{}}},PLATTFORM:{twitch:'Twitch',youtube:'YouTube'},NAME:{jarvis:'Jarvis',ultron:'Ultron'},verbunden:p=>verbunden.includes(p),
  aufzaehlen:l=>l.join(' und '),an:()=>true,liveJetzt:()=>[],recht:()=>true,darfVerbinden:()=>true,pageAllowed:()=>true,esc:t=>t,beispielWerte:()=>({kanal:'Kanal'}),blase:b=>`[${b.persona||b.von}: ${b.html}]`,linkAntwort:(n,u)=>`Hier ist der Link: ${u}`,...mehr};
 assert.ok(teil.length>50,anfang);return new Function(...Object.keys(umgebung),`${social.slice(von,bis)}${teil}\nreturn {${namen}};`)(...Object.values(umgebung));
}
const BEIDE={jarvis:true,ultron:true},NUR_JARVIS={jarvis:true,ultron:false},KEINER={jarvis:false,ultron:false};

test('Übersicht: auf Twitch beide, auf YouTube nur Jarvis, und so steht es auch da',()=>{
 const lage=(bots,da,mehr)=>ausSocial('/* Nur wo wirklich etwas verbunden ist','/* Startet den Rundgang','lage',{aktiv:true,bots},da,mehr).lage();
 assert.equal(lage({twitch:BEIDE,youtube:NUR_JARVIS}).text,'Sobald du streamst, sind sie in deinem Chat. Auf YouTube ist nur Jarvis dabei.');
 assert.equal(lage({twitch:BEIDE,youtube:NUR_JARVIS},['twitch']).text,'Sobald du streamst, sind sie in deinem Chat.','YouTube ist nicht verbunden und muss niemanden kümmern');
 assert.match(lage({twitch:BEIDE,youtube:NUR_JARVIS},['youtube']).titel,/^Jarvis ist bereit/);assert.match(lage({twitch:KEINER,youtube:BEIDE},['twitch']).titel,/auf Twitch ausgeschaltet/);assert.match(lage({twitch:KEINER,youtube:KEINER}).titel,/überall ausgeschaltet/);
 assert.equal(lage({twitch:BEIDE,youtube:NUR_JARVIS},undefined,{liveJetzt:()=>[['youtube',{live:true}]]}).text,'Auf YouTube ist nur Jarvis dabei.');
});

test('„Einfach reden“ zeigt nur Sätze, auf die auch etwas passiert',()=>{
 const reden=(settings,da)=>ausSocial('/* Beispiele zum Reden','function kannHtml','redenHtml',settings,da).redenHtml('@Max hat jetzt 5 Minuten Pause.',{url:'https://discord.gg/beispiel'});
 let t=reden({bots:{twitch:BEIDE,youtube:BEIDE}});assert.match(t,/Jarvis, schik mal/);assert.match(t,/Ultron, gib Max/);assert.doesNotMatch(t,/s-warnung/);
 t=reden({bots:{twitch:NUR_JARVIS,youtube:NUR_JARVIS}});assert.doesNotMatch(t,/Ultron/);assert.match(t,/erzähl einen Witz/);
 t=reden({zuruf_aktiv:false});assert.match(t,/Jarvis, schik mal/);assert.doesNotMatch(t,/Ultron, gib/);assert.match(t,/Aufträge nehmen sie gerade nicht an/);
 assert.match(reden({bots:{twitch:KEINER,youtube:KEINER}}),/sind gerade ausgeschaltet\. <a href="#social-verbinden">/);assert.match(reden({zuruf_aktiv:false,plaudern_aktiv:false}),/Das ist gerade ausgeschaltet\. <a href="#social-stimme">/);
});

test('Aufträge und Plaudern: Der Satz am Schalter sagt, was noch geht',()=>{
 const satz=(id,settings)=>ausSocial('const AUFGABE={','const aufgabenVon=','ausText',settings).ausText(id);
 assert.match(satz('zuruf',{zuruf_aktiv:false}),/Kleine Fragen beantworten sie noch/);assert.match(satz('zuruf',{zuruf_aktiv:false,plaudern_aktiv:false}),/Auf Sätze hören sie nicht/);
 assert.match(satz('plaudern',{plaudern_aktiv:false,zuruf_stufe:'mod'}),/Links schickt er nur, wenn du oder deine Moderatoren es sagen\.$/);assert.doesNotMatch(satz('plaudern',{plaudern_aktiv:false,zuruf_aktiv:false}),/Links/);
 // Jede Stufe, die der Server kennt, hat ihren Satz.
 for(const [,wahl] of social.match(/name:'zuruf_stufe'.*?optionen:\[(.*?)\],wert/)[1].matchAll(/\['(\w+)',/g))assert.match(social.match(/const WER_SAGT=.*/)[0],new RegExp(`${wahl}:'`),wahl);
});

test('Logos kommen aus logos.js, auch auf den Kacheln',()=>{
 assert.match(social,/const logo=p=>plattformLogo\(p,/);assert.doesNotMatch(social,/const LOGO=/);assert.doesNotMatch(css,/s-kachel-(twitch|youtube|tiktok)|s-logo-/);
 assert.match(social,/logo\(plattformAusLink\(l\.url\)\)/,'Links zeigen das Logo der Seite, zu der sie führen');
});

/* --- Kacheln: eine Farbe und eine Figur je Thema ----------------------------------------------------- */
const bereiche=lies('../public/static/bereiche.js'),stile=lies('../public/static/stil.css')+lies('../public/static/studio5.css');
const kachelTeil=bereiche.slice(bereiche.indexOf('const THEMEN='),bereiche.indexOf("document.addEventListener('error'"));
const {THEMEN,kachel}=new Function('esc','figur',kachelTeil+'return {THEMEN,kachel};')(t=>String(t).replace(/</g,'&lt;'),(n,p)=>`<img src="${n}-${p}">`);

test('jedes Thema hat eine Farbe und eine Figur, und beide gibt es wirklich',()=>{
 assert.equal(Object.keys(THEMEN).length,11);
 for(const [thema,[wer,pose]] of Object.entries(THEMEN)){
  assert.ok(existsSync(new URL(`../public/static/figuren/${wer}-${pose}.webp`,import.meta.url)),`${thema}: ${wer}-${pose}`);
  const name=stile.match(new RegExp(`\\[data-thema=${thema}\\]\\{--thema:var\\((--[\\w-]+)\\)`))?.[1];assert.ok(name,`${thema} hat keine Farbe`);
  // Einmal für die hellen, einmal für die dunklen Designs. Darauf steht dunkle Schrift.
  const farben=[...stile.matchAll(new RegExp(`${name}:(#[0-9a-f]{6})\\b`,'g'))].map(m=>m[1]);assert.equal(farben.length,2,`${name}: hell und dunkel`);
  const hell=f=>[1,3,5].map(i=>parseInt(f.slice(i,i+2),16)/255).map(v=>v<=.03928?v/12.92:((v+.055)/1.055)**2.4).reduce((s,v,i)=>s+v*[.2126,.7152,.0722][i],0),tinte=stile.match(/--thema-tinte:(#[0-9a-f]{6})/)[1];
  for(const f of farben)assert.ok((hell(f)+.05)/(hell(tinte)+.05)>=5,`${thema} ${f}: Schrift zu blass`);
 }
});

test('auf der Übersicht hat jede Kachel ihr eigenes Thema und ihre eigene Figur',()=>{
 const liste=social.slice(social.indexOf(' const klein=['),social.indexOf('].filter(([k])=>pageAllowed(k));',social.indexOf(' const klein=['))),themen=[...liste.matchAll(/'(\w+)'\],?$/gm)].map(m=>m[1]);
 assert.deepEqual(themen,['gewinnspiel','links','automatisch','schutz','pausen','texte']);
 const oben=['befehle','reden'];for(const t of oben)assert.ok(social.includes(`karte-thema" data-thema="${t}"`)&&social.includes(`figur(...THEMEN.${t})`),t);
 assert.equal(new Set([...oben,...themen].map(t=>THEMEN[t].join('-'))).size,8,'keine Figur zweimal');
 // Alles außer den Texten trägt ein Schild. Das liest den Namen der Aufgabe.
 for(const t of themen.filter(t=>t!=='texte'))assert.match(social.match(/const WESSEN=\{([^}]*)\}/)[1],new RegExp(`\\b${t}:`),t);
});

test('eine Kachel ist ein Link mit Überschrift, Satz, Schild und Figur',()=>{
 const html=kachel({ziel:'social-links',thema:'links',titel:'Links <b>',text:'Ein Satz.',schilder:'<i>Jarvis</i>'});
 assert.match(html,/^<a class="weg" data-thema="links" href="#social-links" >/);assert.match(html,/<strong>Links &lt;b><\/strong><small>Ein Satz\.<\/small>/);assert.match(html,/<span class="s-schilder"><i>Jarvis<\/i><\/span><img src="jarvis-zeigen"><\/a>$/);
 assert.doesNotMatch(kachel({ziel:'x',thema:'texte',titel:'T',text:'t'}),/s-schilder/);assert.match(kachel({ziel:'x',thema:'allgemein',titel:'T',text:'t',bild:['ultron','froh']}),/ultron-froh/);
});

test('die farbigen Bühnen haben die Farbe ihres Themas',()=>{
 for(const [klasse,farbe] of [['s-buehne','--thema-gewinnspiel'],['s-probe-kopf','--thema-reden'],['s-lage','--bereich-social'],['s-start-figuren','--bereich-social']])assert.match(css,new RegExp(`\\.${klasse}\\{[^}]*background:var\\(${farbe}\\)`),klasse);
 assert.match(social,/class="s-szene" data-thema="links"/);assert.match(css,/\.s-szene\{[^}]*background:var\(--thema\)/);
});
