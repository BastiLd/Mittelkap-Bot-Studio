/* Läuft bei jedem angemeldeten Konto. Meldet dem Besitzer, was hier gerade passiert (Seite, gedrückte Knöpfe, in welchem
   Feld jemand schreibt), und zeigt, was von ihm kommt: Nachrichten, „Komm hierher“, Pause, „nur schauen“, „erst fragen“, Schlösser.
   Nie gemeldet wird, was in einem Feld steht. Passwort- und Schlüsselfelder werden gar nicht erst genannt.
   Teil 1 sind die Regeln dafür (läuft auch in Node zum Testen), Teil 2 die Meldungen, Teil 3 die Anzeige.
   Für andere Dateien: operatorLive.zielVon(el), .findeZiel(ziel), .markiere(ziel), .restZeit(sekunden), .jetzt(). */
(function(){
'use strict';

/* ---------- 1. Regeln ---------- */
const MAX_TEXT=60,MAX_ZIEL=160,MAX_KLICKS=20;
const glatt=t=>String(t??'').replace(/\s+/g,' ').trim();
const kurz=(t,max=MAX_TEXT)=>{const g=glatt(t);return g.length>max?g.slice(0,max-1).trimEnd()+'…':g;};
/* Felder, deren Namen wir nicht einmal nennen: Passwörter, Codes, Schlüssel, Zugangsdaten. */
const GEHEIM=/pass|kennwort|\bpin\b|\bpw\b|secret|geheim|token|schl(ü|ue|u)ssel|api.?key|client|zugangsdaten|\bcode\b|iban|kredit|karten.?nummer/i;
const warPasswort=typeof WeakSet==='function'?new WeakSet():{add(){},has(){return false;}};
const attr=(el,n)=>el?.getAttribute?.(n)||'';
function geheimesFeld(el){
 if(!el)return false;
 // „Anzeigen“ macht aus einem Passwortfeld ein Textfeld. Es bleibt trotzdem geheim.
 if(String(el.type||attr(el,'type')).toLowerCase()==='password'){warPasswort.add(el);return true;}
 if(warPasswort.has(el)||el.closest?.('[data-geheim]'))return true;
 if(/password|one-time-code|^cc-|\scc-/i.test(attr(el,'autocomplete')))return true;
 return GEHEIM.test([el.name||attr(el,'name'),el.id||attr(el,'id'),attr(el,'aria-label'),beschriftung(el)].join(' '));
}
function beschriftung(el){
 const l=el.labels?.[0];if(l){const c=l.cloneNode?.(true);c?.querySelectorAll?.('button,input,select,textarea,small').forEach(x=>x.remove());return glatt((c||l).textContent);}
 return glatt(attr(el,'aria-label'));
}
const TEXTFELD=/^(text|search|url|tel|email|number|password|time|date|datetime-local|month|week|)$/i;
const istTextfeld=el=>!!el&&(el.tagName==='TEXTAREA'||(el.tagName==='INPUT'&&TEXTFELD.test(el.type||''))||el.isContentEditable===true);
/* Nur der Name des Feldes. Geheime Felder: nichts. */
function feldName(el){return !istTextfeld(el)||geheimesFeld(el)?'':kurz(beschriftung(el),40)||'ein Textfeld';}
/* Steht im Namen eines Knopfes etwas, das gerade erst eingetippt wurde (zum Beispiel ein neues Wort zum Antippen), wird es ersetzt. */
function ohneGetipptes(text,getippt){
 let t=glatt(text);
 for(const w of [...new Set(getippt.map(glatt))].filter(w=>w.length>2).sort((a,b)=>b.length-a.length)){let i;while((i=t.toLowerCase().indexOf(w.toLowerCase()))>=0)t=t.slice(0,i)+'…'+t.slice(i+w.length);}
 return t;
}
/* Diese Merkmale sagen nur, welches Stück der Seite gemeint ist. Andere (etwa data-kopie mit einem Passwort darin) sind tabu. */
const MERKMALE=['data-seite','data-tab','data-bereich','data-bot','data-id','data-karte','data-platt','data-befehl','data-vorlage','data-konto','data-kanal','data-hin','data-freigabe','data-fg-tab','data-fg-auf','data-fg-an','data-filter','data-gruppe','data-zugang','data-edit-account','data-toggle-account','data-person','data-command','data-reiter','data-abschnitt','data-verbinden','data-trennen','data-theme-wahl','data-rundgang','data-open-bot','data-market-design','data-schnell','data-ansage','data-aufgabe','data-recht'];
const WERT=/^[A-Za-z0-9äöüÄÖÜß_:.-]{1,40}$/,KENNUNG=/^[A-Za-z][\w-]{1,50}$/;
const festeId=id=>KENNUNG.test(id||'')&&!/^f\d+-/.test(id)&&!/^(app|content|navigation|toast|login|warten|accounts-root|op-.*)$/.test(id);
/* Ein Ziel ist höchstens zwei Teile: „Rahmen > Stück“. Teile: #id · [data-x="wert"] · feld:name · knopf:Beschriftung ·
   titel:Überschrift · kasten:Überschrift darin, dahinter bei mehreren @2. Was sich aufklappen lässt, endet mit „ > auf“ oder „ > zu“. */
function zielTeile(ziel){
 const teile=glatt(ziel).replace(/ > (auf|zu)$/,'').split(' > ').slice(0,2).map(t=>{
  const m=/^(.*?)(?:@(\d{1,3}))?$/.exec(t),kern=m[1],nr=Number(m[2]||1);let x;
  if((x=/^#([A-Za-z][\w-]{0,60})$/.exec(kern)))return {art:'id',wert:x[1],nr};
  if((x=/^\[(data-[a-z-]{1,30})="([^"\\\]]{1,40})"\]$/.exec(kern)))return {art:'data',name:x[1],wert:x[2],nr};
  if((x=/^feld:([\w.-]{1,40})$/.exec(kern)))return {art:'feld',wert:x[1],nr};
  if((x=/^(knopf|titel|kasten):(.{1,80})$/.exec(kern)))return {art:x[1],wert:x[2],nr};
  return null;
 });
 return teile.length&&teile.every(Boolean)?teile:null;
}
/* Restzeit hinter dem Wort „in“: 4:32 · 1 Std. 12 Min. · 2 Tagen 3 Std. */
function restZeit(s){
 s=Math.max(0,Math.ceil(s));
 if(s<3600)return `${Math.floor(s/60)}:${String(s%60).padStart(2,'0')}`;
 if(s<86400){const m=Math.floor(s%3600/60);return `${Math.floor(s/3600)} Std.${m?` ${m} Min.`:''}`;}
 const t=Math.floor(s/86400),h=Math.floor(s%86400/3600);return `${t} ${t===1?'Tag':'Tagen'}${h?` ${h} Std.`:''}`;
}
/* Dasselbe zum Vorlesen: „in 5 Minuten“, „in einer Stunde und 12 Minuten“. */
function restGesprochen(s){
 s=Math.max(0,Math.ceil(s));const wort=(n,eins,viele)=>n===1?`einer ${eins}`:`${n} ${viele}`,und=(a,b)=>b?`${a} und ${b}`:a;
 if(s<60)return wort(s,'Sekunde','Sekunden');if(s<3600)return wort(Math.ceil(s/60),'Minute','Minuten');
 const t=Math.floor(s/86400),h=Math.floor(s%86400/3600),m=Math.floor(s%3600/60);
 return t?und(t===1?'einem Tag':`${t} Tagen`,h?wort(h,'Stunde','Stunden'):''):und(wort(h,'Stunde','Stunden'),m?wort(m,'Minute','Minuten'):'');
}
/* Wann es weitergeht: „um 14:35 Uhr“, „morgen um 14:35 Uhr“, „am 3. Jänner um 14:35 Uhr“. */
function wannWieder(bis,jetzt){
 const b=new Date(Math.round(bis/60)*60000),h=new Date(jetzt*1000),uhr=b.toLocaleTimeString('de-AT',{hour:'2-digit',minute:'2-digit'}),tag=d=>new Date(d.getFullYear(),d.getMonth(),d.getDate()).getTime(),tage=Math.round((tag(b)-tag(h))/86400000);
 return `${tage<=0?'':tage===1?'morgen ':`am ${b.toLocaleDateString('de-AT',{day:'numeric',month:'long'})} `}um ${uhr} Uhr`;
}
/* Der Server sagt, wie spät es ist. Die Uhr am Gerät darf falsch gehen. Die Kopfzeile Date kennt nur ganze Sekunden, kleine Sprünge zählen dann nicht. */
function neuerVersatz(alt,{zeit,date,mitte}){
 if(Number.isFinite(zeit)&&zeit>1e9)return zeit-mitte;
 const d=Date.parse(date||'')/1000;if(!Number.isFinite(d))return alt;
 const neu=d+.5-mitte;return alt===null||Math.abs(neu-alt)>1.2?neu:alt;
}
/* Wie lange bis zur nächsten Meldung (Millisekunden). Bei Fehlern immer seltener.
   Wer gerade etwas macht oder auf eine Antwort wartet (ruhe = Sekunden seit dem letzten Tippen), soll Nachrichten,
   Pausen und ein Ja sofort sehen. Darum fragt die Seite dann alle drei Sekunden. Liegt sie nur offen da, seltener. */
function pauseBis({takt=15,fehler=0,gesperrt=false,abgelaufen=false,ruhe=Infinity,wartet=false}={}){
 const t=Math.min(120,Math.max(1,Number(takt)||15));
 if(fehler&&!abgelaufen&&!gesperrt)return Math.max(t,15*2**Math.min(fehler-1,3))*1000;
 if(abgelaufen)return 3000;if(gesperrt)return Math.min(t,5)*1000;
 return Math.min(t,wartet||ruhe<120?3:ruhe<900?6:t)*1000;
}
/* Der Besitzer hat etwas zurückgenommen oder einen früheren Stand geladen. Alles zusammen wird eine einzige Nachricht.
   In einem Satz können schon mehrere Sachen stecken: „Du hast … Und noch 2 Sachen.“ offen = hier steht noch etwas Ungespeichertes. */
function standText({saetze=[],geladen='',wer='Basti',offen=false}){
 const REST=/ Und noch (eine|\d+) Sachen?\.$/;let n=saetze.length;for(const s of saetze){const m=REST.exec(s);if(m)n+=m[1]==='eine'?1:Number(m[1]);}
 const gezeigt=saetze.slice(-2).map(s=>s.replace(REST,'')),rest=n-gezeigt.length,danach=offen?' Was du hier gerade geschrieben hast, ist noch da. Sobald es gespeichert ist, siehst du den neuen Stand.':'';
 if(geladen)return {text:`${wer} hat einen früheren Stand geladen.`,klein:`Im Live-Chat ist alles wieder so wie bei „${geladen}“: Befehle, Links, automatische Nachrichten und Schutz.${n?` Danach hat ${wer} noch ${n===1?'eine Sache':`${n} Sachen`} zurückgenommen.`:''}${danach}`};
 return {text:n===1?`${wer} hat etwas zurückgenommen.`:`${wer} hat ${n} Sachen zurückgenommen.`,klein:`${gezeigt.join(' ')}${rest?` Und noch ${rest===1?'eine Sache':`${rest} Sachen`}.`:''} Es ist wieder wie vorher.${danach}`};
}
/* Was aus den eigenen Anfragen wurde. Mehrere mit derselben Antwort werden ein Satz. */
const ERGEBNIS={ja:['Erlaubt','hat Ja gesagt.','Das gilt jetzt.'],nein:['Abgelehnt','hat Nein gesagt.','Es bleibt, wie es war.'],geht_nicht:['Hat nicht geklappt','Deine Änderung hat nicht geklappt.','Es bleibt, wie es war.'],unklar:['Nicht sicher','Bei deiner Änderung ist etwas schiefgegangen.','Schau bitte nach, ob sie da ist.']};
const vorbei=a=>a.text.replace(/^Du möchtest /,'Du wolltest ');
function ergebnisText(liste,wer='Basti'){
 const a=liste.at(-1),art=ERGEBNIS[a.status]?a.status:'unklar',[,titel,ende]=ERGEBNIS[art],n=liste.length,satz=x=>vorbei(x)+(/[.!?]$/.test(x.text)?'':'.');
 if(n===1)return {text:/^hat /.test(titel)?`${wer} ${titel}`:titel,klein:`${satz(a)} ${a.antwort&&art!=='ja'?a.antwort:ende}`};
 return {text:art==='ja'||art==='nein'?`${wer} hat zu ${n} Änderungen ${art==='ja'?'Ja':'Nein'} gesagt.`:art==='geht_nicht'?`${n} Änderungen haben nicht geklappt.`:`Bei ${n} Änderungen ist etwas schiefgegangen.`,
  klein:`${liste.slice(0,2).map(satz).join(' ')}${n>2?` Und noch ${n===3?'eine Sache':`${n-2} Sachen`}.`:''} ${art==='ja'?'Das gilt jetzt alles.':art==='unklar'?'Schau bitte nach, was davon da ist.':'Es bleibt alles, wie es war.'}`};
}
/* Wohin mit der Sprechblase? Sie steht unten, aber nie auf einer Leiste (Speichern, Seiten am Handy). Reicht der Platz darüber nicht
   oder schreibt dort gerade jemand, geht sie nach oben. h = ihre Höhe, unten/oben = wo sie sonst steht, leisten und feld = {top,bottom}. */
function blasenPlatz({h,unten,oben,leisten=[],feld=null}){
 let u=unten;for(const l of [...leisten].sort((a,b)=>b.top-a.top))if(l.top<u+4&&l.bottom>u-h-4)u=l.top-10;
 const stoert=(o,r)=>!!r&&r.top<o+h+6&&r.bottom>o-6,unterPasst=u-h>=oben,obenPasst=!leisten.some(l=>stoert(oben,l));
 return obenPasst&&(!unterPasst||stoert(u-h,feld)&&!stoert(oben,feld))?{oben:true,hub:0}:{oben:false,hub:Math.max(0,unten-u)};
}
const regeln={standText,ergebnisText,blasenPlatz,kurz,geheimesFeld,feldName,ohneGetipptes,zielTeile,festeId,MERKMALE,restZeit,restGesprochen,wannWieder,neuerVersatz,pauseBis};
if(typeof module==='object'&&module.exports){module.exports=regeln;return;}

/* ---------- 2. Melden ---------- */
const kanal='BroadcastChannel' in window?new BroadcastChannel('operator-live'):null;
const merken=(ort,k,v)=>{try{if(v===undefined)return ort.getItem('op-'+k);if(v===null)ort.removeItem('op-'+k);else ort.setItem('op-'+k,v);}catch(e){/* Privater Modus */}return null;};
const ruhig=()=>matchMedia('(prefers-reduced-motion:reduce)').matches||document.documentElement.dataset.reducedMotion==='true';
const handy=matchMedia('(pointer:coarse) and (hover:none)');
const FREI={art:'frei',bis:null,grund:'',zustimmung:false};
let konto=null,versatz=null,takt=15,uhr=0,unterwegs=false,fehler=0,unbekannt=0,zuletzt=0,klicks=[],getippt=[],schreibt=null;
let stand={...FREI},zuschauer=false,schloesser=[],besitzer='Basti',chef=true,fremd=0,gemeldetSichtbar=false;
const jetzt=()=>Date.now()/1000+(versatz||0);
const gesperrt=()=>stand.art==='timeout'||stand.art==='zu';
/* Der Name der Seite, bei Discord auch der gewählte Bot. Läuft gerade der Rundgang, steht das dabei. Dann weiß der Besitzer, warum niemand etwas anderes drückt. */
const seitenName=()=>{const p=pages[page];return p?p.titel+(p.bereich==='allgemein'?'':' · '+BEREICHE[p.bereich].label)+(p.botwahl?bot==='ultron'?' · Ultron':' · Jarvis':'')+(window.rundgang?.laeuft?.()?RUNDGANG:''):'';};
const RUNDGANG=' · Rundgang';
let bewegt=0; // wann hier zuletzt getippt, gedrückt oder gescrollt wurde
for(const art of ['pointerdown','keydown','wheel','touchmove'])document.addEventListener(art,()=>{const lange=Date.now()-bewegt>120000;bewegt=Date.now();if(lange&&konto&&!konto.besitzer&&!fehler&&!unbekannt)planen(1000);},{capture:true,passive:true});

function planen(ms){clearTimeout(uhr);if(konto&&!document.hidden)uhr=setTimeout(()=>blicken(),ms??pauseBis({takt,fehler,gesperrt:gesperrt(),abgelaufen:gesperrt()&&!!stand.bis&&stand.bis<=jetzt(),ruhe:(Date.now()-bewegt)/1000,wartet:offeneAnfragen().length>0}));}
/* Eine kleine Meldung an den Server, zurück kommt der eigene Stand. Kennt der Server das noch nicht, bleibt alles still. */
async function blicken({ende=false}={}){
 if(!konto||konto.besitzer)return;
 if(unbekannt){if(Date.now()-unbekannt<600000)return;unbekannt=0;}
 if((unterwegs||document.hidden)&&!ende)return;
 // In einem anderen Fenster wird gerade gearbeitet: Das meldet für beide. Schweigt es, übernehmen wir.
 if(!ende&&!chef&&Date.now()-fremd<(takt*2+5)*1000){planen();return;}
 chef=true;clearTimeout(uhr);if(!ende)unterwegs=true;let bald=false;
 const wer=konto,schluessel=csrf,paket=klicks.splice(0,MAX_KLICKS),start=Date.now(),stopp=new AbortController(),frist=setTimeout(()=>stopp.abort(),12000);
 zuletzt=start;gemeldetSichtbar=!ende;
 try{
  const r=await fetch('/api/blick',{method:'POST',credentials:'same-origin',keepalive:ende,signal:stopp.signal,headers:{'Content-Type':'application/json','X-CSRF-Token':csrf},
   body:JSON.stringify({seite:page,titel:seitenName(),geraet:handy.matches?'handy':'pc',sichtbar:!ende,schreibt:schreibtGerade(),ungespeichert:!$('#app').hidden&&ungespeichert(),klicks:paket})});
  if(konto!==wer)return;
  if(r.status===404||r.status===405||r.status===501){unbekannt=Date.now();klicks=[];return;}
  if(r.status===401){if(schluessel===csrf&&!ende)anmeldungAbgelaufen();return;}
  if(r.status===403&&!ende){await neuerSchluessel(wer,schluessel);bald=konto===wer&&csrf!==schluessel;}
  if(!r.ok)throw Error();
  const antwort=await r.json();if(konto!==wer)return;
  versatz=neuerVersatz(versatz,{zeit:Number(antwort.zeit),date:r.headers.get('Date'),mitte:(start+Date.now())/2000});
  fehler=0;if(!ende){anwenden(antwort);kanal?.postMessage({art:'antwort',wer:wer.id,versatz,antwort:{...antwort,post:undefined}});}
 }catch(e){if(konto===wer){if(!bald)fehler++;klicks=[...paket,...klicks].slice(-MAX_KLICKS);}}
 finally{clearTimeout(frist);if(!ende)unterwegs=false;if(konto===wer&&!ende)planen(bald?300:undefined);}
}
/* In einem anderen Fenster neu angemeldet: den neuen Schlüssel holen. Gehört er jemand anderem, muss man sich hier neu anmelden. */
async function neuerSchluessel(wer,alt){
 if(alt!==csrf)return;const auth=await fetch('/api/auth',{credentials:'same-origin'}).then(r=>r.ok?r.json():null).catch(()=>null);if(!auth||konto!==wer)return;
 if(auth.authenticated&&auth.user?.id===wer.id)csrf=auth.csrf;else anmeldungAbgelaufen();
}
function schreibtGerade(){return schreibt&&Date.now()-schreibt.zeit<6000&&schreibt.el.isConnected?schreibt.name:'';}
/* Alles, was gerade in Feldern steht und noch nicht gespeichert ist. Bleibt hier im Browser und dient nur zum Unkenntlichmachen. */
function getipptes(){return [...$$('input,textarea').filter(e=>istTextfeld(e)&&e.value&&e.value!==e.defaultValue).map(e=>e.value),...getippt];}
/* Der sichtbare Text, Stück für Stück mit Leerzeichen dazwischen. Rechnet nichts am Bild aus und bremst deshalb nicht. */
function textVon(el,weglassen=''){
 const gang=document.createTreeWalker(el,NodeFilter.SHOW_TEXT),stuecke=[];
 while(gang.nextNode()){const n=gang.currentNode;if(n.data.trim()&&!n.parentElement.closest('[hidden],.op-nur-hoeren'+weglassen))stuecke.push(n.data);if(stuecke.length>12)break;}
 return glatt(stuecke.join(' '));
}
function knopfName(el,getippt=getipptes()){
 const k=el.matches('input,select,textarea')?beschriftung(el)||(/^(submit|button)$/.test(el.type)?el.value:''):attr(el,'aria-label')||$('strong',el)?.textContent||textVon(el,',small')||textVon(el)||attr(el,'title'); // Kleingedrucktes gehört nicht zum Namen.
 return kurz(ohneGetipptes(k,getippt));
}
const DRUECKBAR='button,a[href],summary,select,label,input[type=checkbox],input[type=radio],input[type=submit],input[type=button],input[type=range],input[type=color],input[type=file],[role=button],[role=tab],[role=switch],[role=radio],[role=option],[role=menuitem]';
const EIGENES='.op-live,.rg,#login',IM_RUNDGANG='.rg',TITEL='h1,h2,h3,h4,legend',KASTEN='section,.panel,.metric,fieldset,li,article';
function alleZu(teil,wurzel=document){
 if(teil.art==='id'){const e=document.getElementById(teil.wert);return e&&wurzel.contains(e)?[e]:[];}
 if(teil.art==='data')return $$(`[${teil.name}="${CSS.escape(teil.wert)}"]`,wurzel);
 if(teil.art==='feld')return $$(`[name="${CSS.escape(teil.wert)}"]`,wurzel);
 if(teil.art==='titel'||teil.art==='kasten'){const t=$$(TITEL,wurzel).filter(e=>textVon(e).slice(0,MAX_TEXT)===teil.wert);return teil.art==='titel'?t:t.map(e=>e.closest(KASTEN)).filter(Boolean);}
 const getippt=getipptes();return $$(DRUECKBAR,wurzel).filter(e=>!e.closest(EIGENES)&&knopfName(e,getippt)===teil.wert);
}
function merkmal(el){for(const n of MERKMALE){const w=attr(el,n);if(WERT.test(w)&&ohneGetipptes(w,getipptes())===w)return `[${n}="${w}"]`;}return '';}
/* Kurze, haltbare Beschreibung eines Elements. Nie ein Wert daraus. */
function zielVon(el){
 if(!el?.matches)return '';
 const gut=t=>t&&t.length<=MAX_ZIEL?t:'';
 if(festeId(el.id))return '#'+el.id;
 const eigen=merkmal(el);if(eigen&&alleZu(zielTeile(eigen)[0]).length===1)return eigen;
 const name=KENNUNG.test(el.name||'')&&el.matches('input,select,textarea')?'feld:'+el.name:'',ueber=!name&&!eigen&&!el.matches(DRUECKBAR)&&(el.matches(TITEL)?el:$(TITEL,el)),text=name||eigen||ueber?'':knopfName(el);
 const teil=eigen||name||(ueber?`${ueber===el?'titel':'kasten'}:${textVon(ueber).slice(0,MAX_TEXT)}`:text?'knopf:'+text:''),p=zielTeile(teil||'?');
 let rahmen='',wo=document;
 for(let v=el.parentElement;v&&v!==document.body;v=v.parentElement){const r=festeId(v.id)?'#'+v.id:merkmal(v);if(r&&alleZu(zielTeile(r)[0]).length===1){rahmen=r+' > ';wo=v;break;}}
 // Lässt sich das Stück selbst nicht benennen, genügt der Rahmen darum.
 const nr=p?alleZu(p[0],wo).indexOf(el)+1:0;return nr?gut(rahmen+teil+(nr>1?'@'+nr:'')):rahmen.replace(' > ','');
}
const zuSehen=e=>{const r=e.getBoundingClientRect();return r.width>0&&r.height>0&&getComputedStyle(e).visibility!=='hidden';};
function findeZiel(ziel){
 const t=zielTeile(ziel);if(!t)return null;
 const rahmen=t.length>1?alleZu(t[0]).find(zuSehen)||alleZu(t[0])[0]:document,stueck=t.at(-1);
 for(const wo of [rahmen,document]){if(!wo)continue;const alle=alleZu(stueck,wo),e=alle[stueck.nr-1]||alle.find(zuSehen)||alle[0];if(e)return e;}
 return rahmen===document?null:rahmen;
}
document.addEventListener('click',e=>{
 if(!konto||konto.besitzer||unbekannt||!e.isTrusted||!(e.target instanceof Element))return;
 const el=e.target.closest(DRUECKBAR),fuehrung=!!el?.closest(IM_RUNDGANG);if(!el||!fuehrung&&el.closest(EIGENES))return;
 // Der Klick auf eine Beschriftung löst gleich noch einen auf dem Feld aus. Nur der zählt.
 if(el.tagName==='LABEL'){if(el.control)return;}
 const text=geheimesFeld(el.matches('input,select')?el:null)?'':knopfName(el);if(!text)return;
 const klick={text,ziel:fuehrung?'':zielVon(el),zeit:Date.now()};klicks.push(klick);
 // Gleich danach steht fest, ob es jetzt offen oder zu ist. So sieht der Besitzer dasselbe.
 if(klick.ziel&&(el.matches('summary')||el.hasAttribute('aria-expanded')))setTimeout(()=>{const da=el.isConnected?el:findeZiel(klick.ziel);if(da)klick.ziel+=(da.matches('summary')?da.parentElement.open:da.getAttribute('aria-expanded')==='true')?' > auf':' > zu';},60);if(klicks.length>MAX_KLICKS)klicks.shift();
 // Wer gerade viel macht, wird etwas früher gemeldet, höchstens alle zweieinhalb Sekunden. Schaut jemand zu, dann gleich.
 if(!fehler)planen(takt>5?Math.max(800,2500-(Date.now()-zuletzt)):Math.max(120,450-(Date.now()-zuletzt)));
},{capture:true,passive:true});
document.addEventListener('focusin',e=>{if(e.target instanceof HTMLInputElement)geheimesFeld(e.target);},{capture:true,passive:true});
document.addEventListener('input',e=>{const el=e.target;if(!konto||konto.besitzer||!istTextfeld(el)||el.closest(EIGENES))return;if(schreibt?.el!==el)schreibt={el,name:feldName(el)};schreibt.zeit=Date.now();},{capture:true,passive:true});
document.addEventListener('focusout',e=>{
 if(schreibt?.el===e.target)schreibt=null;
 // Eingetippte Wörter merken wir uns kurz nur hier, damit sie in keinem Knopfnamen mitgeschickt werden.
 const el=e.target;if(istTextfeld(el)&&el.value&&!geheimesFeld(el)&&el.value!==el.defaultValue){getippt.push(el.value.slice(0,200));getippt=getippt.slice(-20);}
},{capture:true,passive:true});
document.addEventListener('keydown',e=>{const el=e.target;if((e.key==='Enter'||e.key===',')&&istTextfeld(el)&&el.value&&!geheimesFeld(el)){getippt.push(el.value.slice(0,200));getippt=getippt.slice(-20);}},{capture:true,passive:true});

/* Mehrere Fenster: Gemeldet wird das, in dem zuletzt jemand etwas gemacht hat. Der Stand gilt für alle. */
let ichBinDran=0;
function hierGehtsWeiter(){if(chef&&Date.now()-ichBinDran<4000)return;const neu=!chef;chef=true;ichBinDran=Date.now();if(konto){kanal?.postMessage({art:'aktiv',wer:konto.id});if(neu&&!konto.besitzer)blicken();}}
for(const art of ['pointerdown','keydown'])document.addEventListener(art,hierGehtsWeiter,{capture:true,passive:true});
addEventListener('focus',hierGehtsWeiter);
kanal?.addEventListener('message',({data:m})=>{
 if(!konto||m?.wer!==konto.id)return;
 if(m.art==='aktiv'){chef=false;fremd=Date.now();planen();}
 else if(m.art==='antwort'){fremd=Date.now();fehler=0;if(Number.isFinite(m.versatz))versatz=m.versatz;anwenden(m.antwort);if(!chef)planen();}
 else if(m.art==='weg'){if(!document.hidden){chef=true;planen(200);}}
 else if(m.art==='gelesen')postWeg(m.id);
});
document.addEventListener('visibilitychange',()=>{
 if(!konto)return;
 if(document.hidden)gehtWeg();
 else{ichBinDran=0;hierGehtsWeiter();blicken();sekunde();}
});
addEventListener('pagehide',()=>{if(konto)gehtWeg();});
function gehtWeg(){clearTimeout(uhr);schweig();if(!chef||!gemeldetSichtbar||konto.besitzer)return;blicken({ende:true});kanal?.postMessage({art:'weg',wer:konto.id});}
addEventListener('pageshow',e=>{if(e.persisted)blicken();});
addEventListener('online',()=>{fehler=0;blicken();});
document.addEventListener('seite',()=>{getippt=[];schreibt=null;schlossBand();if(konto&&takt<=5)planen(250);});

/* Wer angemeldet ist, zeigt der Wechsel zwischen Anmeldung und Seite. So stört „Ansehen als“ beim Besitzer nicht. */
function kontoPruefen(){
 if(!$('#login').hidden){if(konto){konto=null;clearTimeout(uhr);aufraeumen();}return;}
 if(!currentUser||konto?.id===currentUser.id||(konto&&$('#app').hidden))return;
 if(konto?.besitzer)return;
 aufraeumen();konto={id:currentUser.id,besitzer:!!currentUser.is_owner};if(konto.besitzer)return;
 chef=true;klicks=[];fehler=0;takt=15;bewegt=Date.now();blicken();
}
for(const id of ['#login','#app'])new MutationObserver(kontoPruefen).observe($(id),{attributes:true,attributeFilter:['hidden']});

/* ---------- 3. Anzeigen ---------- */
const ICON={
 auge:'<path d="M2 12s3.600-6.500 10-6.500S22 12 22 12s-3.600 6.500-10 6.500S2 12 2 12z"/><circle cx="12" cy="12" r="2.800"/>',
 schloss:'<rect x="5" y="10.500" width="14" height="10" rx="2.500"/><path d="M8 10.500V7.500a4 4 0 0 1 8 0v3M12 14.500v2.500"/>',
 uhr:'<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.500 2"/>',
 weg:'<path d="M5 12h13m-5-5 5 5-5 5"/>',
 ton:'<path d="M4 10v4h4l6 4V6l-6 4z"/><path d="M17 9.500a4 4 0 0 1 0 5M19.500 7a8 8 0 0 1 0 10"/>',
 ja:'<path d="m5 12.500 4.500 4.500L19 7.500"/>',nein:'<path d="m6 6 12 12M18 6 6 18"/>',pfeil:'<path d="m7 10 5 5 5-5"/>'
};
const tauschen=(el,text)=>{if(el&&el.textContent!==text)el.textContent=text;};

/* --- Vorlesen: dieselben Regeln und derselbe Merker wie bei „Frag Jarvis“ --- */
const kannReden='speechSynthesis' in window&&'SpeechSynthesisUtterance' in window;
const immerVorlesen=()=>{try{return kannReden&&localStorage.getItem('helfer-immer-vorlesen')==='1';}catch(e){return false;}};
let liest=null;
function stimme(){const d=speechSynthesis.getVoices().filter(v=>v.lang.replace('_','-').toLowerCase().startsWith('de'));return d.find(v=>v.localService&&/^de[-_]de/i.test(v.lang))||d.find(v=>v.localService)||d[0]||null;}
function schweig(){const l=liest;liest=null;if(l){clearTimeout(l.uhr);speechSynthesis.cancel();l.ende();}}
function lies(text,ende=()=>{}){
 if(!kannReden)return;schweig();const saetze=text.replace(/[„“]/g,'').match(/[^.!?:]+[.!?:]*\s*/g)?.map(s=>s.trim()).filter(Boolean)||[],l=liest={uhr:0,ende,alle:[]};
 const naechster=()=>{
  if(liest!==l)return;const s=saetze.shift();if(!s){liest=null;ende();return;}
  const u=new SpeechSynthesisUtterance(s),v=stimme();u.lang='de-DE';if(v)u.voice=v;u.rate=.98;l.alle.push(u);let los=false;
  u.onstart=()=>{los=true;clearTimeout(l.uhr);l.uhr=setTimeout(naechster,4000+s.length*140);};
  u.onend=()=>{clearTimeout(l.uhr);naechster();};u.onerror=()=>{clearTimeout(l.uhr);if(liest===l)schweig();};
  // Am iPhone mit Stumm-Schalter fängt es nie an und meldet auch keinen Fehler.
  l.uhr=setTimeout(()=>{if(!los&&liest===l){schweig();toast('Kein Ton? Schalte den Stumm-Modus aus und mach lauter.');}},2600);
  speechSynthesis.speak(u);
 };
 l.uhr=setTimeout(naechster,170);
}
const tonKnopf=()=>kannReden?`<button type="button" class="quiet op-ton" data-op="ton">${svgIcon(ICON.ton)}<span>Vorlesen</span></button>`:'';
function tonSchalten(knopf,text){const s=$('span',knopf);if(knopf.classList.contains('liest')){schweig();return;}lies(text,()=>{knopf.classList.remove('liest');s.textContent='Vorlesen';});knopf.classList.add('liest');s.textContent='Stopp';}

/* --- Was immer da ist: eine Zeile oben, ein Platz für die Figur unten, eine Stimme für Vorleseprogramme --- */
let band=null,buehne=null,stimmeWeg=null;
function geruest(){
 if(band)return;
 band=document.createElement('div');band.className='op-live op-band';band.hidden=true;
 band.innerHTML=`<div class="op-band-innen"><span class="op-stueck op-auge" hidden>${svgIcon(ICON.auge)}<span></span></span><span class="op-stueck op-nur" hidden>${svgIcon(ICON.schloss)}<span></span></span><span class="op-stueck op-komm" hidden>${svgIcon(ICON.weg)}<span></span><button type="button" data-op="hin">Hingehen</button></span><button type="button" class="op-stueck op-warten" data-op="liste" aria-expanded="false" hidden>${svgIcon(ICON.uhr)}<span></span>${svgIcon(ICON.pfeil)}</button></div><div class="op-liste" hidden></div>`;
 $('.main-wrap').insertBefore(band,$('main'));
 buehne=document.createElement('div');buehne.className='op-live op-buehne';document.body.append(buehne);
 stimmeWeg=document.createElement('div');stimmeWeg.className='op-live op-nur-hoeren';stimmeWeg.setAttribute('role','status');document.body.append(stimmeWeg);
 band.addEventListener('click',e=>{const b=e.target.closest('[data-op]');if(!b)return;if(b.dataset.op==='hin')hingehen(wartendesHolen);if(b.dataset.op==='liste')listeZeigen($('.op-liste',band).hidden);if(b.dataset.op==='liste-zu'){listeZeigen(false);$('.op-warten',band).focus();}});
 const kopf=$('.topbar');if('ResizeObserver' in window)new ResizeObserver(bandPlatz).observe(kopf);bandPlatz();addEventListener('resize',bandPlatz);
}
/* Am Handy klebt die Kopfzeile oben. Unsere Zeile hängt genau darunter. */
const kopfHoehe=()=>{const k=$('.topbar'),s=getComputedStyle(k);return s.display!=='none'&&s.position==='sticky'?k.offsetHeight:0;};
function bandPlatz(){const h=kopfHoehe()+'px';if(band.style.getPropertyValue('--op-oben')!==h)band.style.setProperty('--op-oben',h);}
function sage(text){geruest();stimmeWeg.textContent='';setTimeout(()=>{stimmeWeg.textContent=text;},60);}
function stueck(klasse,text){
 if(!text&&!band)return;geruest();const el=$('.'+klasse,band),s=$('span',el);if(text)tauschen(s,text);if(el.hidden===!text)return;el.hidden=!text;
 const da=$$('.op-stueck',band).filter(x=>!x.hidden);
 // Nur das Auge allein hängt klein am Rand und verschiebt nichts. Wichtigeres bekommt eine eigene Zeile.
 band.classList.toggle('nur-auge',da.length===1&&da[0].classList.contains('op-auge'));band.hidden=!da.length;if(!da.length)listeZeigen(false);bandPlatz();
}

/* --- Eine Figur sagt etwas --- */
let blaseJetzt=null;const blasen=[];
const ROLLE={jarvis:{figur:'jarvis',name:'Jarvis'},ultron:{figur:'ultron',name:'Ultron'}};
/* Vom Besitzer selbst: Jarvis bringt die Nachricht, darüber steht der Name. */
const absender=p=>ROLLE[p.von]||{figur:'jarvis',name:'Jarvis',fuer:kurz(p.name,30)||besitzer};
const kopfzeile=b=>b.wer.fuer?`Nachricht von ${b.wer.fuer}`:b.wer.name;
/* b: {id, wer, pose, text, klein, knoepfe:[{tun,text,art}], beiKlick(tun), zeigt(el), weg()} */
function blaseZeigen(b){geruest();if(b.id!==undefined&&(blaseJetzt?.id===b.id||blasen.some(x=>x.id===b.id)))return;blasen.push(b);if(!blaseJetzt)naechsteBlase();else mehrZeigen();}
function mehrZeigen(){const el=$('.op-mehr',buehne),n=blasen.length;if(el)el.textContent=!n?'':n===1?'Danach kommt noch eine Nachricht.':`Danach kommen noch ${n} Nachrichten.`;}
function naechsteBlase(){
 const b=blaseJetzt=blasen.shift()||null;schweig();clearTimeout(platzUhr);buehne.innerHTML='';buehne.classList.remove('oben');buehne.style.top=buehne.style.bottom='';delete buehne.dataset.fest;if(!b)return;
 // Ein offenes Fenster liegt über allem. Dann zieht die Figur mit hinein, sonst sieht sie niemand.
 // Auch eine Nachricht während der Pause steht dort, wo die Person gerade hinschaut.
 const oben=$$('dialog[open]').pop()||document.body;if(buehne.parentElement!==oben)oben.append(buehne);
 // Im Rundgang ist unten schon Jarvis. Zwei davon übereinander verwirren, darum kommt die Nachricht von oben.
 if(oben===document.body&&window.rundgang?.laeuft?.())blaseFest();
 buehne.innerHTML=`<section class="op-blase" role="group" aria-label="${esc(b.wer.fuer?kopfzeile(b):`Nachricht von ${b.wer.name}`)}"><div class="op-figur">${figur(b.wer.figur,b.pose||'hallo')}</div><div class="op-sprech"><p class="op-wer"><strong>${esc(kopfzeile(b))}</strong></p><p class="op-text">${esc(b.text)}</p><p class="op-klein">${esc(b.klein||'')}</p><div class="op-knoepfe">${b.knoepfe.map(k=>`<button type="button" class="${k.art||'primary'}" data-op="${k.tun}">${esc(k.text)}</button>`).join('')}${tonKnopf()}</div><p class="op-mehr op-klein"></p></div></section>`;
 const gesagt=()=>[b.text,b.klein].filter(Boolean).join(' ');mehrZeigen();sage(`${kopfzeile(b)}: ${gesagt()}`);
 buehne.firstElementChild.onclick=e=>{const k=e.target.closest('[data-op]');if(!k)return;if(k.dataset.op==='ton')tonSchalten(k,gesagt());else b.beiKlick?.(k.dataset.op);};
 blasePlatz();b.zeigt?.(buehne.firstElementChild);if(immerVorlesen()&&!document.hidden){const k=$('[data-op=ton]',buehne);if(k)tonSchalten(k,gesagt());}
}
/* Fest oben: im Rundgang und wenn unten gerade die Stelle ist, die gezeigt wird. */
function blaseFest(){buehne.classList.add('oben');buehne.dataset.fest='';buehne.style.top=buehne.style.bottom='';}
/* Solange eine Blase da ist, macht sie den Leisten unten Platz. Die mit „Speichern“ taucht ja erst auf, wenn jemand etwas ändert. */
const SPEICHERN='form.geaendert .speichern,.s-bereit .speichern,.rf-fuss,.editor-leiste',LEISTEN=SPEICHERN+',.mobile-bottom-bar';
const leistenHier=(welche,wurzel=document)=>$$(welche,wurzel).filter(zuSehen).map(e=>e.getBoundingClientRect()).filter(r=>r.bottom>0&&r.top<innerHeight);
let platzUhr=0;
function blasePlatz(){
 const el=buehne?.firstElementChild;clearTimeout(platzUhr);if(!el)return;platzUhr=setTimeout(blasePlatz,250);if('fest' in buehne.dataset||document.hidden)return;
 const war=buehne.classList.contains('oben');if(war)buehne.classList.remove('oben');
 const unten=innerHeight-(parseFloat(getComputedStyle(buehne).paddingBottom)||0),r=el.getBoundingClientRect(),im=buehne.parentElement,kopf=im===document.body?kopfHoehe():0,f=document.activeElement,feld=f&&im.contains(f)&&f.matches('input:not([type=checkbox],[type=radio]),textarea,select')?f.getBoundingClientRect():null;
 const p=blasenPlatz({h:el.offsetHeight,unten,oben:kopf+18,leisten:leistenHier(LEISTEN,im).filter(l=>l.left<r.right&&l.right>r.left),feld});
 if(p.oben)buehne.classList.add('oben');
 const oben=p.oben?kopf+'px':'',hub=p.hub?p.hub+'px':'';if(buehne.style.top!==oben)buehne.style.top=oben;if(buehne.style.bottom!==hub)buehne.style.bottom=hub;
}
for(const art of ['input','change','focusin'])document.addEventListener(art,()=>{if(blaseJetzt)requestAnimationFrame(blasePlatz);if(hinweisToast)setTimeout(hinweisWeicht,0);},{capture:true,passive:true});
addEventListener('resize',()=>{if(blaseJetzt)blasePlatz();});
/* Steht schon eine Blase da, die dasselbe Thema hat, wird nur ihr Text länger. */
function blaseText(b,neu){Object.assign(b,neu);const el=buehne?.firstElementChild;if(b!==blaseJetzt||!el)return;tauschen($('.op-text',el),b.text);tauschen($('.op-klein',el),b.klein);sage(`${kopfzeile(b)}: ${b.text} ${b.klein}`);blasePlatz();}
const blaseMit=passt=>[blaseJetzt,...blasen].find(b=>b&&passt(b));
function blaseWeg(b=blaseJetzt){
 if(!b)return;const i=blasen.indexOf(b);if(i>=0){blasen.splice(i,1);mehrZeigen();return;}if(b!==blaseJetzt)return;
 const drin=buehne.contains(document.activeElement);b.weg?.();naechsteBlase();if(drin&&!blaseJetzt)$('#page-title')?.focus({preventScroll:true});
}
document.addEventListener('close',e=>{if(buehne&&e.target!==buehne&&e.target.contains?.(buehne))document.body.append(buehne);},true);
/* Der Hinweis nach dem Anmelden eilt nicht. Er wartet, bis der Rundgang vorbei und nichts mehr zu speichern ist. */
const stoertGerade=()=>!!window.rundgang?.laeuft?.()||gesperrt()||$('#app').hidden||leistenHier(SPEICHERN).length>0;

/* --- Post vom Besitzer --- */
let gelesen=new Set();const gesehen=new Set();
async function alsGelesen(id){
 gelesen.add(String(id));kanal?.postMessage({art:'gelesen',wer:konto?.id,id});
 try{await fetch('/api/blick/gelesen',{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json','X-CSRF-Token':csrf},body:JSON.stringify({id})}).then(r=>{if(!r.ok&&r.status>=500)throw Error();});}
 catch(e){/* Kommt die Nachricht noch einmal, sagen wir es dem Server noch einmal. */}
}
function postWeg(id){gelesen.add(String(id));for(const b of [blaseJetzt,...blasen])if(b&&b.id===id)blaseWeg(b);if(wartendesHolen?.id===id){wartendesHolen=null;stueck('op-komm','');}}
let postfach=[];
function postAnnehmen(liste){
 for(const p of liste||[]){
  if(p?.id===undefined||gesehen.has(String(p.id))){if(p&&gelesen.has(String(p.id)))alsGelesen(p.id);continue;}
  gesehen.add(String(p.id));if(gelesen.has(String(p.id)))continue;postfach.push(p);
 }
 postVerteilen();
}
function postVerteilen(){
 // Während einer Pause kommt nur an, was man lesen kann. Hingehen und Zeigen warten, bis es weitergeht.
 const pause=gesperrt();if(!postfach.length||(pause?!schirm?.open:$('#app').hidden))return;
 const jetztDran=pause?postfach.filter(p=>p.art==='nachricht'):postfach;postfach=pause?postfach.filter(p=>p.art!=='nachricht'):[];
 for(const p of jetztDran){
  if(p.art==='holen'||p.art==='zeigen'){if(window.rundgang?.laeuft?.())window.rundgang.beenden();holen(p);}
  else if(STAND.test(p.text))standAnders(p);
  else blaseZeigen({id:p.id,wer:absender(p),pose:'hallo',text:glatt(p.text)||'Hallo!',knoepfe:[{tun:'klar',text:'Alles klar'}],beiKlick(){alsGelesen(p.id);blaseWeg(this);}});
 }
}
/* Der Besitzer hat etwas zurückgenommen oder einen Speicherpunkt geladen (operator.js schickt dann „Zurückgenommen: Du hast …“ oder
   „Geladen: Name“). Das soll niemand erst zufällig merken. Mehrere hintereinander werden eine einzige Nachricht. Die Seite holt sich
   gleich den neuen Stand. Steht hier noch etwas Ungespeichertes, bleibt sie stehen und holt ihn danach. */
const ZURUECK=/^Zurückgenommen: /,GELADEN=/^Geladen: /,STAND=/^(Zurückgenommen|Geladen): /;
let nachholen=false;
function standAnders(p){
 const neu=glatt(p.text),da=blaseMit(b=>b.saetze),b=da||{id:p.id,ids:[],saetze:[],geladen:'',wer:ROLLE.jarvis,pose:'denken',knoepfe:[{tun:'klar',text:'Alles klar'}],beiKlick(){this.ids.forEach(alsGelesen);blaseWeg(this);}};
 b.ids.push(p.id);if(GELADEN.test(neu)){b.geladen=neu.replace(GELADEN,'');b.saetze=[];}else b.saetze.push(neu.replace(ZURUECK,''));
 blaseText(b,standText({saetze:b.saetze,geladen:b.geladen,wer:besitzer,offen:!$('#app').hidden&&offenesHier()}));if(!da)blaseZeigen(b);frischZeichnen();
}

/* --- „Hierher holen“ und „Zeig ihm das“ --- */
let wartendesHolen=null;
const gibtEs=k=>typeof k==='string'&&Object.hasOwn(pages,k);
const seitenWort=k=>gibtEs(k)?`„${pages[k].titel}“${pages[k].bereich==='allgemein'?'':` bei ${BEREICHE[pages[k].bereich].label}`}`:'eine Seite';
/* Steht hier etwas, das verloren ginge? Formulare wissen das selbst. Bei losen Feldern zählt, ob jemand etwas hineingeschrieben hat. */
const offenesHier=()=>!$('#app').hidden&&(ungespeichert()||$$('input,textarea',$('#content')).some(e=>istTextfeld(e)&&e.type!=='search'&&!e.form?.formularGespeichert&&e.value.trim()&&e.value!==e.defaultValue));
function holen(p){
 const seite=gibtEs(p.seite)?p.seite:page,wer=absender(p),text=glatt(p.text);
 if(!pageAllowed(seite)){blaseZeigen({id:p.id,wer,pose:'denken',text:`${besitzer} wollte dir ${seitenWort(seite)} zeigen.${text?` ${text}`:''}`,klein:'Diese Seite darfst du gerade nicht sehen.',knoepfe:[{tun:'klar',text:'Alles klar'}],beiKlick(){alsGelesen(p.id);blaseWeg(this);}});return;}
 const auftrag={id:p.id,seite,ziel:p.art==='zeigen'?glatt(p.ziel):'',text,wer,zeigen:p.art==='zeigen'};
 if(seite===page){angekommen(auftrag);return;}
 if(offenesHier()){erstFertig(auftrag);return;}
 gleichGehts(auftrag);
}
/* Nichts offen: kurz ankündigen, dann gemeinsam hingehen. */
function gleichGehts(a){
 let n=4,takte=0;const zeile=()=>`In ${n} ${n===1?'Sekunde':'Sekunden'} geht es los.`;
 blaseZeigen({id:a.id,wer:a.wer,pose:'zeigen',text:`Komm mit! ${besitzer} möchte dir ${seitenWort(a.seite)} zeigen.`,klein:'Gleich geht es los.',knoepfe:[{tun:'los',text:'Los geht’s'},{tun:'warte',text:'Moment noch',art:'quiet'}],
  zeigt(el){this.el=el;takte=setInterval(()=>{
   if(document.hidden)return;if(offenesHier()){clearInterval(takte);blaseWeg(this);erstFertig(a);return;}
   if(--n<1){clearInterval(takte);blaseWeg(this);hingehen(a,true);}else tauschen($('.op-klein',el),zeile());},1000);},
  weg(){clearInterval(takte);},
  beiKlick(tun){clearInterval(takte);blaseWeg(this);if(tun==='los')hingehen(a);else spaeter(a);}});
}
/* Hier steht noch etwas, das nicht gespeichert ist. Weggeworfen wird nichts, die Person entscheidet. */
function erstFertig(a){
 blaseZeigen({id:a.id,wer:a.wer,pose:'zeigen',text:`${besitzer} möchte dir ${seitenWort(a.seite)} zeigen.`,klein:'Du hast hier noch etwas nicht gespeichert. Mach das ruhig zuerst fertig.',knoepfe:[{tun:'warte',text:'Erst fertig machen'},{tun:'los',text:'Jetzt hingehen',art:'quiet'}],beiKlick(tun){blaseWeg(this);if(tun==='los')hingehen(a);else spaeter(a);}});
}
function spaeter(a){wartendesHolen=a;a.warOffen=offenesHier();stueck('op-komm',`${besitzer} wartet bei ${seitenWort(a.seite)} auf dich.`);uhrAn();}
async function hingehen(a){
 if(!a)return;
 if(page!==a.seite){
  if(offenesHier()&&!await ask('Noch nicht gespeichert','Du hast hier etwas geschrieben oder geändert. Wenn du jetzt gehst, ist es weg.','Trotzdem gehen','Hier bleiben',true)){spaeter(a);return;}
  $$('form.geaendert').forEach(f=>f.classList.remove('geaendert'));$$('dialog[open]:not(.op-pause)').forEach(d=>d.close());
 }
 wartendesHolen=null;stueck('op-komm','');if(page!==a.seite)geheZu(a.seite);angekommen(a);
}
const warte=ms=>new Promise(r=>setTimeout(r,ms));
async function seiteBereit(seite){for(let i=0;i<40;i++){if(page===seite&&$('#content').childElementCount&&!$('#content > .laden,#content > .panel.laden'))return true;await warte(100);}return page===seite;}
async function angekommen(a){
 alsGelesen(a.id);await seiteBereit(a.seite);if(page!==a.seite||!konto)return;
 let ziel=null;if(a.ziel)for(let i=0;i<20&&!(ziel=findeZiel(a.ziel));i++)await warte(150);
 if(!ziel&&!a.zeigen){scrollTo({top:0,behavior:ruhig()?'auto':'smooth'});$('#page-title').focus({preventScroll:true});}
 const text=a.text||(ziel?'Schau mal, hier.':a.zeigen?`${besitzer} wollte dir hier etwas zeigen.`:'Da sind wir. Schau dich um.');
 blaseZeigen({id:'da-'+a.id,wer:a.wer,pose:'zeigen',text,klein:a.zeigen&&!ziel?'Die Stelle ist auf dieser Seite gerade nicht zu sehen.':'',knoepfe:[{tun:'klar',text:'Alles klar'}],zeigt(el){if(ziel)ringUm(a.ziel,el);},weg(){ringWeg();},beiKlick(){blaseWeg(this);}});
}
/* Ein Rahmen um die Stelle. Er liegt über der Seite und hält auch, wenn sie neu gezeichnet wird. */
let ring=null;
function ringWeg(){if(ring){cancelAnimationFrame(ring.bild);clearTimeout(ring.uhr);ring.el.remove();ring=null;}}
function ringUm(ziel,blase=null,dauer=0){
 ringWeg();let el=typeof ziel==='string'?findeZiel(ziel):ziel;if(!el)return false;
 for(let d=el.closest('details:not([open])');d;d=d.parentElement?.closest('details:not([open])'))d.open=true;
 const menue=$('.sidebar');if(menue.contains(el)&&menue.inert)el=$('.mobile-menu')||el;
 const r=document.createElement('div');r.className='op-live op-ring';r.setAttribute('aria-hidden','true');document.body.append(r);ring={el:r,bild:0,uhr:0};
 // Mitten in den Platz, den die Sprechblase frei lässt. Passt es unten nicht, geht die Blase nach oben.
 const k=el.getBoundingClientRect(),frei=innerHeight-(blase?blase.offsetHeight+30:0);if(!el.closest('.sidebar,.topbar,.mobile-bottom-bar'))scrollTo({top:Math.max(0,scrollY+k.top-Math.max(80,(frei-Math.min(k.height,frei-120))/2)),behavior:ruhig()?'auto':'smooth'});
 let ruhe=0,letzte='';
 const folge=()=>{
  if(!ring||ring.el!==r)return;if(!el.isConnected)el=(typeof ziel==='string'&&findeZiel(ziel))||el;
  const b=el.getBoundingClientRect(),da=el.isConnected&&b.width>0,neu=da?`${b.left-7}px,${b.top-7}px,${b.width+14}px,${b.height+14}px`:'';
  if(neu!==letzte){letzte=neu;ruhe=0;const [x,y,w,h]=neu.split(',');r.hidden=!da;if(da)r.style.cssText=`transform:translate(${x},${y});width:${w};height:${h}`;}
  else if(++ruhe===12&&blase?.isConnected&&!buehne.classList.contains('oben')){const s=blase.getBoundingClientRect();if(b.bottom>s.top&&b.top<s.bottom&&b.right>s.left&&b.left<s.right&&b.top>s.height+90)blaseFest();}
  ring.bild=requestAnimationFrame(folge);
 };
 folge();if(dauer)ring.uhr=setTimeout(ringWeg,dauer);return true;
}

/* --- Pause und „Website ist gerade zu“ --- */
let schirm=null,warSperre='';
function schirmBauen(){
 if(schirm)return;schirm=document.createElement('dialog');schirm.className='op-live op-pause';schirm.setAttribute('aria-labelledby','op-pause-titel');schirm.setAttribute('aria-describedby','op-pause-satz');
 schirm.innerHTML=`<div class="op-pause-karte"><div class="op-pause-figur"></div><h2 id="op-pause-titel" tabindex="-1" autofocus></h2><p class="op-pause-satz" id="op-pause-satz"></p><p class="op-pause-zeit" role="timer" aria-live="off"></p><p class="op-pause-grund"></p><p class="op-pause-klein"></p><div class="op-knoepfe">${tonKnopf()}<button type="button" class="quiet" data-op="raus">Abmelden</button><button type="button" class="primary" data-op="weiter" hidden>Weiter</button></div></div>`;
 document.body.append(schirm);
 // Mit Esc kommt man hier nicht weiter. Schließt etwas anderes das Fenster, geht es wieder auf.
 schirm.addEventListener('cancel',e=>e.preventDefault());schirm.addEventListener('keydown',e=>{if(e.key==='Escape')e.preventDefault();});
 schirm.addEventListener('close',()=>{if(gesperrt()&&konto&&$('#login').hidden&&!schirm.open)schirm.showModal();else document.documentElement.classList.remove('op-ruht');});
 schirm.addEventListener('click',e=>{const k=e.target.closest('[data-op]');if(!k)return;if(k.dataset.op==='ton')tonSchalten(k,schirmText());if(k.dataset.op==='raus')abmelden();if(k.dataset.op==='weiter')schirmZu();});
}
async function abmelden(){if(!$('#app').hidden&&ungespeichert()){await logout();return;}$$('form.geaendert').forEach(f=>f.classList.remove('geaendert'));await logout();}
function schirmText(){const zu=stand.art==='zu',s=stand.bis?stand.bis-jetzt():0;return [zu?'Die Website ist gerade zu.':'Du hast gerade Pause.',s>0?`Weiter geht es in ${restGesprochen(s)}.`:'',stand.grund&&!zu?`Der Grund: ${stand.grund}.`:'',zu?'Sobald sie wieder offen ist, geht es hier von selbst weiter.':''].filter(Boolean).join(' ').replace(/([.!?])\.$/,'$1');}
function schirmZeigen(){
 schirmBauen();const zu=stand.art==='zu',neu=!schirm.open||schirm.dataset.art!==stand.art;
 if(neu){
  schirm.dataset.art=stand.art;$('.op-pause-figur',schirm).innerHTML=figur('ultron',zu?'denken':'stopp');$('[data-op=weiter]',schirm).hidden=true;$('[data-op=raus]',schirm).hidden=false;const t=$('[data-op=ton]',schirm);if(t)t.hidden=false;
  schweig();if(window.rundgang?.laeuft?.())window.rundgang.beenden();
  if(!schirm.open){$$('dialog[open]').forEach(d=>{if(d.id==='confirm-dialog')d.close();});schirm.showModal();document.documentElement.classList.add('op-ruht');}
  sage(schirmText());if(immerVorlesen()&&!document.hidden&&t)setTimeout(()=>{if(schirm.open&&gesperrt())tonSchalten(t,schirmText());},400);
 }
 warSperre=stand.art;schirmFuellen();uhrAn();postVerteilen();
}
function schirmFuellen(){
 const zu=stand.art==='zu',s=stand.bis?stand.bis-jetzt():null,g=glatt(stand.grund),setze=(k,x)=>tauschen($('.op-pause-'+k,schirm),x);
 tauschen($('#op-pause-titel',schirm),zu?'Die Website ist gerade zu.':'Du hast gerade Pause.');
 setze('satz',s===null?(zu?'Sobald sie wieder offen ist, geht es hier von selbst weiter.':`Es geht weiter, sobald ${besitzer} die Pause beendet.`):s>0?'Weiter geht es in':'Gleich geht es weiter.');
 setze('zeit',s>0?restZeit(s):'');schirm.classList.toggle('mit-zeit',s>0);
 setze('grund',!g?'':zu?g:`Grund: ${g}`);
 setze('klein',[s>=3600?`Das ist ${wannWieder(stand.bis,jetzt())}.`:'',offenesHier()?'Was du gerade geschrieben hast, ist danach noch da.':''].filter(Boolean).join(' '));
 return s;
}
/* Vorbei: Jarvis begrüßt, und es geht genau dort weiter, wo die Person war. */
async function schirmEnde(){
 const art=warSperre;warSperre='';if(!schirm?.open)return;
 // Beim Start gesperrt: Die Seite wurde noch nie geladen. Einmal neu laden holt alles nach.
 if($('#app').hidden){location.reload();return;}
 const offen=offenesHier(),hoehe=scrollY;schweig();schirm.dataset.art='frei';
 $('.op-pause-figur',schirm).innerHTML=figur('jarvis','hallo');tauschen($('#op-pause-titel',schirm),art==='zu'?'Wir sind wieder da!':'Willkommen zurück!');tauschen($('.op-pause-satz',schirm),'Es geht genau da weiter, wo du warst.');tauschen($('.op-pause-zeit',schirm),'');tauschen($('.op-pause-grund',schirm),'');tauschen($('.op-pause-klein',schirm),offen?'Dein Text ist noch da.':'');
 $('[data-op=raus]',schirm).hidden=true;const t=$('[data-op=ton]',schirm);if(t)t.hidden=true;const w=$('[data-op=weiter]',schirm);w.hidden=false;w.focus();
 sage(`${art==='zu'?'Die Website ist wieder offen.':'Willkommen zurück!'} Es geht weiter.${offen?' Dein Text ist noch da.':''}`);
 // Wer etwas offen hat, dessen Seite bleibt unberührt. Sonst holen wir den neuesten Stand.
 if(!offen)nachholen=false;refresh(!offen).then(()=>{if(!offen&&!ruhigGescrollt(hoehe))scrollTo(0,hoehe);}).catch(()=>{});
 clearTimeout(schirm.uhr);schirm.uhr=setTimeout(schirmZu,offen?6000:3500);
}
const ruhigGescrollt=h=>Math.abs(scrollY-h)<2;
function schirmZu(){clearTimeout(schirm.uhr);if(gesperrt())return;if(schirm.open)schirm.close();postVerteilen();}

/* Eine Uhr für alles, was mitläuft. Sie geht nur, solange etwas zu zählen ist. */
let sekunden=0,letzterSchlag=0,minuteGesagt=true;
function uhrAn(){if(!sekunden){letzterSchlag=Date.now();sekunden=setInterval(sekunde,1000);}}
function sekunde(){
 // Der Computer hat geschlafen: gleich nachfragen, wie es steht.
 const weg=Date.now()-letzterSchlag>6000&&sekunden;letzterSchlag=Date.now();if(weg&&!document.hidden)blicken();
 let noetig=false;
 if(gesperrt()&&schirm?.open){
  noetig=true;const s=schirmFuellen();
  if(s>60)minuteGesagt=false;else if(s>50&&!minuteGesagt){minuteGesagt=true;sage('Noch eine Minute.');}
  if(s!==null&&s<=0&&!unterwegs&&Date.now()-zuletzt>2500)blicken();
 }
 if(wartendesHolen){noetig=true;const offen=offenesHier();if(wartendesHolen.warOffen&&!offen&&page!==wartendesHolen.seite){const a=wartendesHolen;wartendesHolen=null;stueck('op-komm','');gleichGehts(a);}else if(page===wartendesHolen.seite){const a=wartendesHolen;wartendesHolen=null;stueck('op-komm','');angekommen(a);}}
 if(postfach.length){noetig=true;postVerteilen();}
 if(hinweisOffen){noetig=true;hinweisZeigenWennRuhig();}
 if(hinweisToast){noetig=true;hinweisWeicht();}
 if(nachholen){noetig=true;frischZeichnen();}
 if(!noetig){clearInterval(sekunden);sekunden=0;}
}

/* --- Nur schauen und Schlösser --- */
/* Das eigene Passwort, das eigene Aussehen, Suche und Ausprobieren gehen immer. */
const IMMER_FREI='[type=search],.studio-info,[data-op-frei],[data-op-frei] *,#account-password *,#ansicht-schalter *,.designs *,.helfer-eingabe *';
const SPERRBAR='form :is(input,select,textarea,button:not([type=button])),input.schalter,button.primary:not([id*=nochmal]):not([data-rundgang]),button.danger,[data-loeschen],[data-chip-weg],[data-chip-dazu],.s-einf:not(.s-einf-mehr),.s-sprechen';
const FREIE_SEITEN=['social-probe','hilfe','start','home'];
let waechter=null;
function zumachen(wurzel){for(const el of $$(SPERRBAR,wurzel))if(!el.disabled&&!el.matches(IMMER_FREI)){el.disabled=true;el.dataset.opAus='1';}}
function aufmachen(){
 const alle=$$('[data-op-aus]'),formulare=new Set(alle.map(e=>e.form).filter(Boolean));
 for(const el of alle){el.disabled=false;delete el.dataset.opAus;}for(const f of formulare)f.formularGeaendert?.();
}
/* Ein gesperrter Knopf sagt nichts, wenn man ihn drückt. Darum meldet sich die Zeile oben kurz und sagt, warum. */
let gestupst=0;
document.addEventListener('pointerdown',e=>{
 const el=e.target instanceof Element?e.target.closest('[data-op-aus]')||document.elementsFromPoint(e.clientX,e.clientY).find(x=>x.matches('[data-op-aus]')):null;if(!el||Date.now()-gestupst<1500)return;gestupst=Date.now();
 const nur=$('.op-nur:not([hidden])',band||document);if(nur)stupsen();else{const s=schlossHier().find(x=>!x.ganz&&x.suche().some(y=>y.contains(el)));if(s)toast(s.satz);}
},{capture:true,passive:true});
function stupsen(){const el=$('.op-band-innen',band);el.classList.remove('op-stups');void el.offsetWidth;el.classList.add('op-stups');setTimeout(()=>el.classList.remove('op-stups'),700);}
const schlossHier=()=>schloesser.map(schlossLesen).filter(s=>s&&s.seite===page);
/* Welche Zeile gemeint ist. was: seite, befehl, link, automatisch, schutz; ziel: ihr Schlüssel. */
const ZEILE=id=>`#content .s-zeile[data-id="${id}"]`,SCHLOSS_ORT={befehl:['social-befehle',ZEILE],link:['social-links',ZEILE],automatisch:['social-timer',ZEILE],schutz:['social-schutz',id=>`#content .s-filter:has([data-filter="${id}"],[data-filter-an="${id}"])`]};
function schlossLesen(s){
 const ziel=String(s?.ziel??'');if(!ziel)return null;const grund=glatt(s.grund);
 if(s.was==='seite')return {seite:ziel,ganz:true,satz:`${besitzer} hat diese Seite gesperrt. Du kannst alles ansehen.${grund?` Grund: ${grund}`:''}`};
 const ort=SCHLOSS_ORT[s.was];return ort?{seite:ort[0],satz:`${besitzer} hat das gesperrt. Du kannst es ansehen, aber nicht ändern.${grund?` Grund: ${grund}`:''}`,suche:()=>$$(ort[1](CSS.escape(ziel)))}:null;
}
const PLATZ='.s-zeile-titel strong,.feld-kopf,summary .aufklapp-titel,h2,h3,strong';
function anwendenAufSeite(){
 if(stand.art==='eingefroren'&&!FREIE_SEITEN.includes(page))zumachen($('#content'));
 for(const s of schlossHier()){
  if(s.ganz){zumachen($('#content'));continue;}
  for(const el of s.suche()){
   zumachen(el);if($('.op-schloss',el))continue;
   const m=document.createElement('span');m.className='op-schloss';m.title=s.satz;m.innerHTML=`${svgIcon(ICON.schloss)}<span class="op-nur-hoeren">Gesperrt</span>`;(el.querySelector(PLATZ)||el).append(m);
  }
 for(const el of s.suche()){
   const kopf=$('.s-filter-kopf',el),innen=kopf?el:$('.s-zeile-inhalt:not([hidden])',el);if(!innen?.childElementCount||$('.op-schloss-satz',innen))continue;
   const p=document.createElement('p');p.className='op-schloss-satz';p.innerHTML=`${svgIcon(ICON.schloss)}<span>${esc(s.satz)}</span>`;if(kopf)kopf.after(p);else innen.prepend(p);
  }
 }
}
function schlossBand(){
 if(!konto)return;const ganz=schlossHier().find(s=>s.ganz);
 stueck('op-nur',stand.art==='eingefroren'?`Du kannst gerade nur schauen, bis ${besitzer} dich wieder freigibt.${glatt(stand.grund)?` Grund: ${glatt(stand.grund)}`:''}`:ganz?ganz.satz:'');
}
let sperrStand='';
function sperrenAnwenden(){
 const an=stand.art==='eingefroren'||schloesser.length>0,neu=JSON.stringify([stand.art==='eingefroren',schloesser]);schlossBand();
 if(neu===sperrStand)return;const vorher=sperrStand;sperrStand=neu;aufmachen();$$('.op-schloss,.op-schloss-satz').forEach(e=>e.remove());
 waechter?.disconnect();waechter=null;if(vorher.startsWith('[true')&&stand.art==='frei')toast('Du kannst wieder alles machen.');if(!an)return;
 // Vor dem nächsten Bild fertig, damit beim Neuzeichnen nichts aufblitzt.
 waechter=new MutationObserver(anwendenAufSeite);waechter.observe($('#content'),{childList:true,subtree:true,attributes:true,attributeFilter:['hidden']});anwendenAufSeite();
}

/* --- „Erst fragen“: was noch wartet und was daraus wurde --- */
let anfragen=[];
const listeSchluessel=()=>'anfragen-'+konto?.id;
function anfragenLaden(){try{anfragen=JSON.parse(merken(localStorage,listeSchluessel())||'[]').filter(a=>a&&a.id!==undefined&&jetzt()-a.zeit<7*86400);}catch(e){anfragen=[];}}
function anfragenMerken(){merken(localStorage,listeSchluessel(),anfragen.length?JSON.stringify(anfragen.slice(-30)):null);}
const offeneAnfragen=()=>anfragen.filter(a=>a.status==='offen');
/* Beim Besitzer steht „möchte einen Befehl löschen“. Hier heißt es „Du möchtest …“. */
const anfrageText=t=>{const g=glatt(t).replace(/^möchte /,'Du möchtest ').replace(/(„([^“]+)“[^„]*): \2$/,'$1');return g||'Eine Änderung';};
/* Der Server schickt die eigenen Anfragen mit. Was fertig ist, wird einmal gesagt. */
function anfragenVomServer(liste){
 const alt=new Map(anfragen.map(a=>[String(a.id),a])),fertig=new Map(); // Antwort -> alle, die sie bekommen haben
 anfragen=liste.map(a=>{
  const neu={id:a.id,text:anfrageText(a.text),zeit:Number(a.zeit)||jetzt(),status:a.status||'offen',antwort:glatt(a.antwort)};
  if(neu.status!=='offen'&&alt.get(String(a.id))?.status==='offen'&&!merkErledigt(a.id))fertig.set(neu.status,[...(fertig.get(neu.status)||[]),neu]);return neu;
 });
 anfragenMerken();anfragenZeigen();for(const l of fertig.values())ergebnis(l);if(fertig.size)frischZeichnen();
}
function merkErledigt(id){const k='erledigt-'+konto.id,l=(merken(localStorage,k)||'').split(',').filter(Boolean);if(l.includes(String(id)))return true;merken(localStorage,k,[...l,String(id)].slice(-60).join(','));return false;}
function ergebnis(fertig){
 const art=fertig[0].status,ja=art==='ja',da=blaseMit(b=>b.fertig===art),b=da||{id:'anfrage-'+fertig[0].id,fertig:art,liste:[],wer:ja?ROLLE.jarvis:ROLLE.ultron,pose:ja?'froh':'denken',knoepfe:[{tun:'klar',text:'Alles klar'}],beiKlick(){blaseWeg(this);}};
 b.liste.push(...fertig);blaseText(b,ergebnisText(b.liste,besitzer));if(!da)blaseZeigen(b);
}
/* Die offene Seite holt sich den neuen Stand. Steht dort noch etwas Ungespeichertes oder ist ein Fenster offen, dann erst danach. */
async function frischZeichnen(){
 if($('#app').hidden)return;if(offenesHier()||$('dialog[open]')){nachholen=true;uhrAn();return;}
 nachholen=false;const hoehe=scrollY,seite=page;
 try{await refresh(true);await seiteBereit(seite);if(page===seite&&!ruhigGescrollt(hoehe))scrollTo({top:hoehe,behavior:'instant'});}catch(e){/* Beim nächsten Laden steht es richtig da. */}
}
function anfragenZeigen(){
 const n=offeneAnfragen().length;stueck('op-warten',!n?'':n===1?`Eine Änderung wartet auf ${besitzer}.`:`${n} Änderungen warten auf ${besitzer}.`);
 if(band&&!$('.op-liste',band).hidden)listeZeigen(true);
}
function listeZeigen(an){
 if(!band)return;const l=$('.op-liste',band),k=$('.op-warten',band);l.hidden=!an;k.setAttribute('aria-expanded',String(an));if(!an)return;
 const html=`<ul>${[...anfragen].sort((a,b)=>b.zeit-a.zeit).slice(0,12).map(a=>`<li class="op-${esc(a.status)}"><span class="op-zeichen">${svgIcon(ICON[a.status==='offen'?'uhr':a.status==='ja'?'ja':'nein'])}</span><span><strong>${esc(a.status==='offen'?a.text:vorbei(a))}</strong><small>${esc(a.status==='offen'?'Wartet noch':(ERGEBNIS[a.status]||ERGEBNIS.unklar)[0]+(a.antwort&&a.status!=='ja'?`: ${a.antwort}`:''))} · ${esc(vorZeit(a.zeit-(versatz||0)))}</small></span></li>`).join('')}</ul><p>${esc(besitzer)} schaut sich das an. Bis dahin bleibt alles, wie es war.</p><button type="button" class="quiet" data-op="liste-zu">Schließen</button>`;
 if(l.stand!==html){l.stand=html;l.innerHTML=html;}
}
/* Einmal sagen, wenn der Besitzer „erst fragen“ ein- oder ausschaltet. Sonst wundert man sich erst beim Speichern. */
function zustimmungSagen(){
 const k='fragen-'+konto.id,an=!!stand.zustimmung,war=merken(localStorage,k)==='1';if(an===war||gesperrt()||$('#app').hidden)return;merken(localStorage,k,an?'1':null);
 blaseZeigen({id:'fragen'+an,wer:ROLLE.jarvis,pose:an?'denken':'froh',text:an?`${besitzer} schaut sich deine Änderungen ab jetzt zuerst an.`:'Deine Änderungen gelten jetzt wieder sofort.',klein:an?'Du kannst alles machen wie sonst. Es gilt aber erst, wenn er Ja sagt.':'',knoepfe:[{tun:'klar',text:'Alles klar'}],beiKlick(){blaseWeg(this);}});
}
/* Was gerade abgeschickt wurde, in einfachen Worten. Der Server weiß es meistens besser. */
function wasWar(pfad,art){
 const teile=[[/\/social\/commands/,'einen Befehl'],[/\/social\/links/,'einen Link'],[/\/social\/timers/,'eine automatische Nachricht'],[/\/social\/settings/,'eine Einstellung'],[/\/social\/regulars/,'einen Stammgast'],[/\/social\/actions/,'eine Aktion im Chat'],[/\/api\/actions/,'etwas im Discord'],[/\/api\/users/,'einen Zugang']],was=teile.find(([r])=>r.test(pfad))?.[1];
 return was?`Du möchtest ${was} ${art==='DELETE'?'löschen':/actions$/.test(pfad)&&was.startsWith('eine Aktion')?'machen':/commands$|links$|timers$|users$/.test(pfad)&&art==='POST'?'anlegen':'ändern'}`:`Änderung auf ${seitenWort(page)}`;
}

/* --- Einmal nach dem Anmelden sagen, dass der Besitzer zusehen kann --- */
let hinweisOffen=false,hinweisToast=null;
const HINWEIS='Der Besitzer dieser Website kann sehen, was du hier machst, und Änderungen zurücknehmen.';
function hinweisPruefen(){
 // Pro Anmeldung einmal. Der Schlüssel der Anmeldung selbst wird nicht aufgehoben, nur eine kurze Quersumme.
 const marke=String([...csrf].reduce((h,c)=>(h*31+c.charCodeAt(0))>>>0,7)),k='hinweis-'+konto.id;if(merken(localStorage,k)===marke)return;
 hinweisOffen={marke,k,neu:!merken(localStorage,k)};uhrAn();hinweisZeigenWennRuhig();
}
function hinweisZeigenWennRuhig(){
 const h=hinweisOffen;if(!h||!konto||document.hidden||stoertGerade()||blaseJetzt)return;hinweisOffen=false;merken(localStorage,h.k,h.marke);
 if(h.neu)blaseZeigen({id:'hinweis',wer:ROLLE.jarvis,pose:'hallo',text:HINWEIS,klein:'Passwörter sieht er nie. Auch nicht, was du schreibst, bevor du speicherst.',knoepfe:[{tun:'klar',text:'Alles klar'}],beiKlick(){blaseWeg(this);}});
 else{toast(HINWEIS);hinweisToast={...h,ab:Date.now()};uhrAn();}
}
/* Bei späteren Anmeldungen ist er nur eine kurze Zeile unten. Dort taucht auch „Speichern“ auf: Dann macht er Platz und kommt danach wieder, wenn er zu kurz da war. */
function hinweisWeicht(){
 const h=hinweisToast,t=$('#toast');if(!h)return;if(t.hidden||t.textContent!==HINWEIS){hinweisToast=null;return;}
 if(!leistenHier(SPEICHERN).length)return;hinweisToast=null;t.hidden=true;if(Date.now()-h.ab<4000){hinweisOffen=h;uhrAn();}
}

/* --- Rechte haben sich geändert (zum Beispiel für eine Stunde mehr) --- */
let rechteStand,rechteZeit=[];
async function rechtePruefen(a){
 if(a.rechte_stand===undefined)return;const alt=rechteStand,vorher=rechteZeit;rechteStand=a.rechte_stand;rechteZeit=Array.isArray(a.rechte_zeit)?a.rechte_zeit:[];
 if(alt===undefined||alt===rechteStand)return;const wer=konto;
 try{const auth=await api('/api/auth');if(konto!==wer||auth.user?.id!==wer.id)return;currentUser=auth.user;if(auth.permission_catalog)permissionCatalog=auth.permission_catalog;}catch(e){return;}
 applyPreferences();if($('#app').hidden)return;if(offenesHier()||$('dialog[open]'))seitenRahmen(page);else refresh(true).catch(()=>{});
 const kennt=l=>new Set(l.map(x=>x.name+x.bis)),davor=kennt(vorher),neu=rechteZeit.find(x=>!davor.has(x.name+x.bis));
 if(neu)blaseZeigen({id:'recht-'+neu.name+neu.bis,wer:ROLLE.jarvis,pose:'froh',text:`${besitzer} hat dir etwas freigegeben: ${glatt(neu.name)}.`,klein:`Das gilt bis ${wannWieder(neu.bis,jetzt()).replace(/^um /,'')}. Danach ist es wieder wie vorher.`,knoepfe:[{tun:'klar',text:'Alles klar'}],beiKlick(){blaseWeg(this);}});
 else toast(vorher.length>rechteZeit.length?`Was ${besitzer} dir kurz freigegeben hat, ist jetzt vorbei.`:`${besitzer} hat geändert, was du hier darfst.`);
}

/* --- Alles zusammen --- */
let ersteAntwort=true;
function anwenden(a){
 const vorher=stand.art;if(typeof a.besitzer==='string'&&a.besitzer)besitzer=kurz(a.besitzer,30);
 stand={...FREI,...(a.status||{})};takt=Number(a.takt)||15;schloesser=Array.isArray(a.schloesser)?a.schloesser:[];
 if(ersteAntwort){ersteAntwort=false;anfragenLaden();if(anfragen.length)anfragenZeigen();hinweisPruefen();}
 if(gesperrt())schirmZeigen();else if(vorher==='timeout'||vorher==='zu'||warSperre)schirmEnde();
 if(!!a.zuschauer!==zuschauer){zuschauer=!!a.zuschauer;if(zuschauer)sage(`${besitzer} schaut gerade zu.`);}
 stueck('op-auge',zuschauer?`${besitzer} schaut gerade zu`:'');
 if(stand.art==='eingefroren'&&vorher!=='eingefroren')sage('Du kannst gerade nur schauen. Ändern geht gerade nicht.');
 sperrenAnwenden();zustimmungSagen();
 if(Array.isArray(a.anfragen))anfragenVomServer(a.anfragen);
 rechtePruefen(a);if(a.post)postAnnehmen(a.post);
}
/* app.js ruft das bei zwei besonderen Antworten: 423 (Pause, nur schauen, Schloss) und 202 mit wartet:true (erst fragen). */
let eben={text:'',zeit:0};
function sonderAntwort(fehlerObjekt,wert,pfad,art){
 if(!konto&&currentUser)konto={id:currentUser.id,besitzer:!!currentUser.is_owner};if(!konto||konto.besitzer)return;
 eben={text:fehlerObjekt.message,zeit:Date.now()};
 if(fehlerObjekt.wartet){
  const id=wert.anfrage??'x'+Date.now();if(!anfragen.some(a=>String(a.id)===String(id)))anfragen.push({id,text:wert.text?anfrageText(wert.text):wasWar(pfad,art),zeit:jetzt(),status:'offen'});
  anfragenMerken();anfragenZeigen();toast(`Das wartet jetzt auf die Zustimmung von ${besitzer}.`);planen();
  // Der Knopf bleibt danach grau. motion.js hält ihn sonst für „arbeitet noch“, und der Kreis dreht sich für immer.
  setTimeout(()=>$$('form:not([data-laeuft]) button.is-busy:disabled').forEach(k=>k.classList.remove('is-busy')),500);return;
 }
 const s=wert.sperre||{};
 if(s.art==='timeout'||s.art==='zu'||s.art==='eingefroren'){
  const neu=stand.art!==s.art||(s.bis||null)!==(stand.bis||null);if(neu){anwenden({...{zuschauer,schloesser,takt},status:{...stand,...s}});if(versatz===null||s.art!=='eingefroren')blicken();}
  if(s.art==='eingefroren'){toast('Du kannst gerade nur schauen.');if(band)stupsen();}
 }else{toast(fehlerObjekt.message);blicken();}
}
/* Fehlermeldungen, die wir gerade selbst gezeigt haben, kommen nicht noch einmal in Rot. */
function schonGesagt(text,fehler=true){return (gesperrt()&&!!schirm?.open&&!/^Kein Ton/.test(text))||(fehler&&text===eben.text&&Date.now()-eben.zeit<4000);}
function aufraeumen(){
 klicks=[];getippt=[];schreibt=null;takt=15;fehler=0;zuschauer=false;stand={...FREI};schloesser=[];anfragen=[];postfach=[];gesehen.clear();gelesen=new Set();wartendesHolen=null;hinweisOffen=false;hinweisToast=null;nachholen=false;ersteAntwort=true;warSperre='';sperrStand='';rechteStand=undefined;rechteZeit=[];
 blasen.length=0;if(blaseJetzt){blaseJetzt.weg?.();blaseJetzt=null;}if(buehne)buehne.innerHTML='';ringWeg();schweig();waechter?.disconnect();waechter=null;aufmachen();$$('.op-schloss,.op-schloss-satz').forEach(e=>e.remove());
 if(band){for(const k of ['op-auge','op-nur','op-komm','op-warten'])stueck(k,'');}if(schirm?.open)schirm.close();clearInterval(sekunden);sekunden=0;
}
window.operatorLive={...regeln,zielVon,findeZiel,markiere:(ziel,dauer=2500)=>ringUm(ziel,null,dauer),jetzt,sonderAntwort,schonGesagt,HINWEIS};
kontoPruefen();
})();
