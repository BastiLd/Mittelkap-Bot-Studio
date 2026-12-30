/* „Frag Jarvis“: Hilfe zur ganzen Webseite, getippt oder gesprochen.
   Teil 1 ist die Suche (ohne Netz, verzeiht Tippfehler, läuft auch in Node zum Testen).
   Teil 2 ist das Fenster mit Mikrofon und Vorlesen, Teil 3 die Seite „Hilfe“. */
(function(){
'use strict';

/* ---------- 1. Suche ---------- */
const FUELL=new Set(`der die das den dem des dass ein eine einen einem einer eines nen nem ner ist is sind war waren bin bist sei wird werden wurde wuerde hat habe hab haben hast hatte
 ich du er sie es wir ihr ihm ihn ihnen uns euch mich mir dich dir sich man mein meine meinen meinem meiner meins mei dein deine deinen deinem deiner sein seine seinen ihre ihren unser unsere
 und oder aber auch noch nur mal ma bitte bidde bitt danke denn dann also halt eben so ja nein jo ok okay gerne gern doch sehr ganz echt wirklich etwa eigentlich irgendwie irgendwas irgendwo irgendwann vielleicht einfach sozusagen quasi eh hald
 wie wi wia was wat wo wer wann warum warom wieso weshalb woher wohin womit wofuer welche welcher welches welchen kann kan kannst kanst konnen koennen koennte koennt konnt will wil willst wollen wollte moechte moecht mocht muss mus musst muessen soll sol sollst sollte sollen darf duerfen lassen lass laesst
 zu zum zur in im ins an am auf aus bei beim mit von vom fuer fur vor nach um ueber uber unter durch gegen ohne bis seit ab als ob wenn weil damit da hier dort dahin hin her jetzt jez gerade grad heute immer wieder schon bald kurz bissl bisschen
 geht gehts gehen gibt gibts gib machen mache mach macht machn mocha gemacht tun tue tut etwas alles alle hey hi hallo ey ne na hm aeh ah oh digga bro alter bruder brudi leider weiss weis wissen
 finde find finden suche such brauche brauch brauchen krieg kriege bekomme fragen frage gefragt sagen sag sagst sage erklaer erklaere erklaeren zeig zeige zeigen hilf hilfst bring heisst heist hesst bedeutet bedeuted funktioniert funktionirt klappt funzt passiert
 a sin san wan furs voll mecht moecht solln werdn werden ham hams hob hod i des dem de mim aufm ausm oda oba koennen konen konnen koenntest wuerd wuerde bitteschoen nochma nomoi dazu dahin bissi immer imer imma sagn sagt lassn lasn gehn habn kriegn krieg kanns mus wil sol zeign obwohl wollt wolln nutzen nutzn benutzen benutzn verwenden diese dieser dieses diesen sowas mehr mer rein raus sachen sache ding dinge dings teil zeug dafuer dagegen davon daran damals thema steht stehen stand eingestellt gestern nochmal nomal einmal sonst eher viel viele paar richtig genau`.split(/\s+/).map(falten));
const LEER=[...FUELL].filter(w=>w.length>=4);
const NICHT=new Set('nicht nich ned net nit nix kein keine keinen nichts'.split(' '));
/* „mach den Bot aus“ -> ausschalten: im Deutschen steht der zweite Teil vom Verb ganz hinten. */
const GETRENNT=[[/^(mach|schalt|stell|dreh|knips)/,/^aus$/,'ausschalten'],[/^(mach|schalt|stell|dreh|knips)/,/^(an|ein)$/,'einschalten'],[/^(heb|hol|nimm|nehm)/,/^(auf|zurueck|zuruck)$/,'aufheben'],
 [/^(mach|nimm|nehm|tu|hau)/,/^(weg|raus)$/,'loschen'],[/^(leg|fug|trag|setz)/,/^(an|hinzu|ein)$/,'neu'],[/^(meld|log|logg)/,/^(an|ein)$/,'anmelden'],[/^(meld|log|logg)/,/^(ab|aus)$/,'abmelden'],[/^(les|lies|liest)/,/^vor$/,'vorlesen'],
 [/^(werf|wirf|schmeiss|schmeis|kick)/,/^(raus)$/,'rauswerfen'],[/^(lass|loss)/,/^(rein)$/,'reinlassen'],[/^(schick|send|post|stell)/,/^(rein)$/,'schicken']];

function falten(text){
 return String(text??'').toLowerCase().normalize('NFC').replace(/ß/g,'ss').replace(/ä/g,'a').replace(/ö/g,'o').replace(/ü/g,'u')
  .replace(/ae/g,'a').replace(/oe/g,'o').replace(/(^|[^aeiouq])ue/g,'$1u').normalize('NFD').replace(/[\u0300-\u036f]/g,'');
}
function norm(text){
 return falten(String(text??'').replace(/(^|[\s„"'(])\/(?=\p{L})/gu,'$1schragstrich ').replace(/(^|[\s„"'(])!(?=\p{L})/gu,'$1ausrufezeichen ').replace(/\{/g,' platzhalter '))
  .replace(/[^a-z0-9]+/g,' ').replace(/([a-z])\1{2,}/g,'$1').trim();
}
/* Kölner Phonetik: gleich klingende Wörter bekommen denselben Code. */
function koelner(wort){
 const w=falten(wort).replace(/[^a-z]/g,'');let o='';
 for(let i=0;i<w.length;i++){
  const c=w[i],p=w[i-1]||'',n=w[i+1]||'';let k='';
  if('aeijouy'.includes(c))k='0';else if(c==='b')k='1';else if(c==='p')k=n==='h'?'3':'1';else if(c==='d'||c==='t')k=n&&'csz'.includes(n)?'8':'2';
  else if('fvw'.includes(c))k='3';else if('gkq'.includes(c))k='4';
  else if(c==='c')k=i===0?(n&&'ahkloqrux'.includes(n)?'4':'8'):'sz'.includes(p)?'8':n&&'ahkoqux'.includes(n)?'4':'8';
  else if(c==='x')k=p&&'ckq'.includes(p)?'8':'48';else if(c==='l')k='5';else if(c==='m'||c==='n')k='6';else if(c==='r')k='7';else if(c==='s'||c==='z')k='8';
  o+=k;
 }
 o=o.replace(/(.)\1+/g,'$1');return o.slice(0,1)+o.slice(1).replace(/0/g,'');
}
/* Damerau-Levenshtein: Buchstabendreher zählen als ein Fehler. Bricht ab, sobald es mehr als max sind. */
function abstand(a,b,max){
 if(Math.abs(a.length-b.length)>max)return max+1;
 let vor=[],alt=Array.from({length:b.length+1},(_,i)=>i);
 for(let i=1;i<=a.length;i++){
  const neu=[i];let best=i;
  for(let j=1;j<=b.length;j++){
   let v=Math.min(alt[j]+1,neu[j-1]+1,alt[j-1]+(a[i-1]===b[j-1]?0:1));
   if(i>1&&j>1&&a[i-1]===b[j-2]&&a[i-2]===b[j-1])v=Math.min(v,vor[j-2]+1);
   neu[j]=v;if(v<best)best=v;
  }
  if(best>max)return max+1;vor=alt;alt=neu;
 }
 return alt[b.length];
}
const stamm=w=>{const s=w.replace(/(ungen|ung|enden|end|ern|em|er|en|est|es|et|st|e|n|s|t)$/,'');return s.length>=4?s:w;};
const klang=new Map();
function code(w){let k=klang.get(w);if(k===undefined){k=koelner(w);klang.set(w,k);}return k;}
/* 0 = hat nichts miteinander zu tun, 1 = dasselbe Wort. */
function aehnlich(a,b){
 if(a===b)return 1;
 const lang=Math.max(a.length,b.length),kurz=Math.min(a.length,b.length);if(kurz<3)return 0;
 if(kurz>=4&&stamm(a)===stamm(b))return .95;
 let s=0;const max=lang<=5?1:lang<=8?2:3,d=abstand(a,b,max);
 if(d<=max&&(lang>3||a[0]===b[0]))s=1-d/lang;
 const ka=code(a),kb=code(b);
 if(ka===kb){if(ka.length>=3)s=Math.max(s,abstand(a,b,4)/lang<=.34?.9:.74);else if(ka.length===2&&abstand(a,b,2)<=2&&(a[0]===b[0]||/^(ck|kc|fv|vf|sz|zs)$/.test(a[0]+b[0])))s=Math.max(s,.72);}
 if(kurz>=4&&(a.startsWith(b)||b.startsWith(a)))s=Math.max(s,kurz/lang>=.5?.88:.62);
 else if(kurz>=5&&kurz/lang>=.4&&(a.includes(b)||b.includes(a)))s=Math.max(s,.8);
 return s<.6?0:s;
}
function dreier(text){const r=new Set();for(const w of text.split(' ')){const x='  '+w+' ';for(let i=0;i<x.length-2;i++)r.add(x.slice(i,i+3));}return r;}
function wuerfel(a,b){let n=0;for(const x of a)if(b.has(x))n++;return a.size+b.size?2*n/(a.size+b.size):0;}

const P={fuell:.7,fremd:.6,a:.2,b:.3,c:.2,d:.08,deckt:.45,haupt:.1,sicher:.62,abstand:.065,klar:.73,knapp:.04,allein:.5,weit:.13,nah:.62,vielleicht:.36};
function suchmaschine(wissen){
 const gleich=new Map();for(const [k,liste] of Object.entries(wissen.synonyme||{}))for(const w of [k,...liste]){const n=norm(w);if(n&&!n.includes(' ')&&!gleich.has(n))gleich.set(n,norm(k));}
 const wort=w=>gleich.get(w)||w,namen=new Set(norm(wissen.namen||'').split(' ').filter(w=>w&&!gleich.has(w)));
 // Feste Wendungen aus den Daten: Füllwörter weg, Synonyme auf ein Wort.
 const zerlegt=text=>{const alle=norm(text).split(' ').filter(Boolean);const t=trennen(alle).filter(w=>!FUELL.has(w)&&!namen.has(w)).map(wort);return t.length?t:alle.filter(w=>!FUELL.has(w)).concat(alle.every(w=>FUELL.has(w))?alle:[]).map(wort);};
 function trennen(liste){
  for(const [verb,teil,neu] of GETRENNT){const i=liste.findIndex(w=>verb.test(w));if(i<0)continue;const j=liste.findIndex((w,n)=>n>i&&teil.test(w)&&liste.slice(n+1).every(x=>FUELL.has(x)));if(j>i){liste=liste.filter((_,n)=>n!==i&&n!==j);liste.splice(Math.min(i,liste.length),0,neu);}}
  if(liste.length>1&&/^(aus|off)$/.test(liste[liste.length-1]))liste=[...liste.slice(0,-1),'offline'];
  return liste;
 }
 // Jeder Beispielsatz: wichtige Wörter (w), alle Wörter samt Füllwörtern (r) und Dreier-Schnipsel für Tippfehler.
 const themen=wissen.themen.map(t=>{const saetze=[t.titel,...t.worte].map(s=>{const w=[...new Set(zerlegt(s))],r=[...new Set(norm(s).split(' ').filter(x=>x&&!namen.has(x)).map(wort))];return {s,w,r,k:[...w].sort().join(' '),d:dreier(r.join(' '))};});
  const sack=new Map();for(const e of saetze)for(const w of e.w)sack.set(w,(sack.get(w)||0)+1);return {t,saetze,sack};});
 const alleSaetze=themen.reduce((n,e)=>n+e.saetze.length,0),haeufig=new Map();for(const e of themen)for(const q of e.saetze)for(const w of q.r)haeufig.set(w,(haeufig.get(w)||0)+1);
 const wiegt=w=>Math.log(1+alleSaetze/(haeufig.get(w)||.5))*(FUELL.has(w)&&!NICHT.has(w)?P.fuell:1);
 const zahl=new Map();for(const e of themen)for(const w of e.sack.keys())zahl.set(w,(zahl.get(w)||0)+1);
 const vokabel=[...zahl.keys()],N=themen.length,gewicht=w=>Math.log(1+N/(zahl.get(w)||.5)),HOCH=Math.log(1+N/.5);
 const bekannt=new Set([...vokabel,...gleich.keys()]);
 const merken=new Map();
 // Alltagswörter, die nichts mit der Webseite zu tun haben. Sie sollen nicht wie ein Tippfehler aussehen.
 const alltag=new Set(norm(wissen.alltag||'').split(' ').filter(w=>w&&!zahl.has(w)&&!gleich.has(w)));
 function nah(w){ // alle ähnlichen Wörter aus den Daten, mit Güte
  let r=merken.get(w);if(r)return r;r=new Map();r.best=0;if(alltag.has(w)){merken.set(w,r);return r;}let best=0;
  for(const v of vokabel){const s=aehnlich(w,v);if(s){r.set(v,s<.78?s*.62:s);if(s>best)best=s;}}
  for(const [s,ziel] of gleich){if(!zahl.has(ziel))continue;const g=aehnlich(w,s)*.98;if(g>=.75&&g>(r.get(ziel)||0)){r.set(ziel,g);if(g>best)best=g;}}
  for(const [a,b] of wissen.nahe||[])for(const [x,y] of [[a,b],[b,a]])if(wort(norm(x))===w&&zahl.has(wort(norm(y)))&&(r.get(wort(norm(y)))||0)<.8){r.set(wort(norm(y)),.8);best=Math.max(best,.8);}
  r.best=best;if(merken.size>4000)merken.clear();merken.set(w,r);return r;
 }
 const haupt=t=>wort(norm(t.haupt));
 function woerter(frage){
  let roh=norm(frage).split(' ').filter(Boolean);
  // „gewinn spiel“, „you tube“, „time out“ wieder zusammensetzen
  for(let i=0;i<roh.length-1;i++){const zu=roh[i]+roh[i+1];if(zu.length>=6&&!(FUELL.has(roh[i])&&FUELL.has(roh[i+1])&&!gleich.has(zu))&&(bekannt.has(zu)||(roh[i].length>2&&!bekannt.has(roh[i])&&!FUELL.has(roh[i])&&!FUELL.has(roh[i+1])&&!alltag.has(roh[i+1])&&nah(zu).best>=.88&&nah(roh[i]).best<.86)))roh.splice(i,2,zu);}
  roh=trennen(roh);if(roh.some(w=>!namen.has(w)&&!FUELL.has(w)))roh=roh.filter(w=>!namen.has(w));
  const t=[];
  for(const w of roh){
   if(FUELL.has(w)&&!NICHT.has(w))continue;
   if(bekannt.has(w)){t.push(wort(w));continue;}
   if(w.length>=4&&!alltag.has(w)&&nah(w).best<.8&&LEER.some(f=>abstand(w,f,1)<=1))continue; // auch Füllwörter werden vertippt
   if(w.length>=6&&nah(w).best<.86){ // zusammengeschrieben: „timeoutaufheben“
    let best=0,teile=null;
    for(let i=3;i<=w.length-3;i++)for(const fuge of [0,1]){
     if(fuge&&!'se'.includes(w[i]))continue;const a=w.slice(0,i),b=w.slice(i+fuge);if(b.length<3)continue;
     const g=x=>FUELL.has(x)?.8:bekannt.has(x)?1:x.length>=5?nah(x).best*.95:0,s=Math.min(g(a),g(b))-(fuge?.02:0);
     if(s>best){best=s;teile=[a,b];}
    }
    if(best>=.78){t.push(...teile.filter(x=>!FUELL.has(x)).map(wort));continue;}
   }
   t.push(w);
  }
  return [...new Set(t)];
 }
 function werten(w,{seite='',bereich=null,frage='',ohne=''}={}){
  if(!w.length)return [];
  // Für den Vergleich mit ganzen Sätzen gilt das nächstliegende bekannte Wort, mit Abzug für Tippfehler.
  let treu=1;const nach=new Map(),echt=[...new Set(w.map(x=>{if(zahl.has(x))return x;let m=0,z=x;for(const [v,s] of nah(x))if(s>m){m=s;z=v;}if(m>=.78){treu*=.5+m/2;nach.set(x,z);return z;}return x;}))];
  const schluessel=[...echt].sort().join(' '),alle=[...new Set([...echt,...norm(frage).split(' ').filter(x=>x&&!namen.has(x)).map(x=>nach.get(x)||wort(x)).filter(x=>FUELL.has(x))])];
  const schnipsel=dreier(alle.join(' ')),qs=alle.reduce((n,x)=>n+wiegt(x),0);
  const g=w.map(x=>{const n=nah(x);if(!n.best)return alltag.has(x)?HOCH:P.fremd*HOCH;let b=null,m=0;for(const [v,s] of n)if(s>m){m=s;b=v;}return m<.78?Math.max(P.fremd*HOCH,gewicht(b)):gewicht(b)*(b==='kaputt'?.6:1);}),G=g.reduce((a,b)=>a+b,0);
  const hinweis=w.includes('discord')||w.includes('server')||w.includes('schragstrich')?'discord':w.some(x=>['twitch','youtube','stream','chat','ausrufezeichen'].includes(x))?'social':'';
  return themen.map(e=>{
   const eigen=ohne?e.saetze.find(s=>s.s===ohne):null; // nur beim Testen: den Satz selbst nicht mitzählen
   let deckt=0;w.forEach((x,i)=>{let m=0;for(const [v,s] of nah(x))if(s>m&&e.sack.has(v)&&!(eigen&&e.sack.get(v)===1&&eigen.w.includes(v)))m=s;deckt+=g[i]*m;});deckt/=G;
   let satz=0,wort2=0;
   if(deckt>.12)for(const s of e.saetze){
    if(s===eigen)continue;
    let r=0,R=0;for(const v of s.w){let m=0;for(const x of w)m=Math.max(m,nah(x).get(v)||0);const k=gewicht(v);r+=k*m;R+=k;}
    let n=0,N2=0;for(const v of s.r){const k=wiegt(v);N2+=k;if(alle.includes(v))n+=k;else if(!FUELL.has(v)){let m=0;for(const x of w)m=Math.max(m,nah(x).get(v)||0);n+=k*m;}}
    const nahDran=2*n/(N2+qs),gleich=s.k===schluessel?1:0;
    const wert=P.a*(r/R)+P.b*Math.min(1,nahDran)+P.c*wuerfel(schnipsel,s.d)+P.d*gleich*treu;
    if(wert>satz){satz=wert;wort2=nahDran;}
   }
   let p=P.deckt*deckt+(1-P.deckt)*satz;
   if(p>.3){
    if(e.t.haupt&&echt.length===1&&echt[0]===haupt(e.t))p+=P.haupt;
    if(seite&&e.t.seite===seite)p+=.05;
    const b=bereich?.(e.t.seite);if(b&&seite&&b===bereich(seite))p+=.02;
    if(hinweis&&b&&e.t.paar)p+=b===hinweis?.06:-.06;
   }
   return {id:e.t.id,thema:e.t,p,deckt,roh:wort2};
  }).sort((a,b)=>b.p-a.p);
 }
 const lexikon=(wissen.woerterbuch||[]).map(e=>({e,w:[e.wort.replace(/\(.*?\)/,''),...(e.auch||[])].map(norm)}));
 function erklaert(frage){ // „was ist ein Moderator“, „was heißt Timeout“
  const m=norm(frage).match(/^(?:und |hey |jarvis )*(?:was|wos|wat) (?:ist|is|sind|heisst|heist|hesst|bedeutet|bedeuted|meint)(?: denn| eigentlich| so| ein| eine| einen| der| die| das| mit)* (.+)$/)||norm(frage).match(/^(.+?) (?:was ist das|was heisst das|bedeutung|was bedeutet das|erklaren|erklarung)$/);
  if(!m)return null;const rest=m[1].split(' ').filter(x=>!FUELL.has(x)).join(' ');if(!rest)return null;
  let best=.8,e=null;for(const l of lexikon)for(const w of l.w){const s=w===rest?1:aehnlich(w.replace(/ /g,''),rest.replace(/ /g,''));if(s>best){best=s;e=l.e;}}return e;
 }
 /* Ergebnis: {art:'sicher',thema} | {art:'wort',wort} | {art:'auswahl',themen,paar} | {art:'nichts'} ; dazu immer beste:[ids] */
 function suche(frage,lage={}){
  const versuche=[frage,...(lage.alternativen||[])].filter(Boolean).slice(0,4);let r=null;
  for(const v of versuche){const e=einzeln(v,lage);if(!r||e.guete>r.guete+.05||(r.art!=='sicher'&&e.art==='sicher'))r={...e,frage:v};if(r.art==='sicher'&&r.guete>.8)break;}
  return r||{art:'nichts',beste:[],guete:0};
 }
 function einzeln(frage,lage){
  const w=woerter(frage),liste=werten(w,{...lage,frage}),a=liste[0],b=liste[1],beste=liste.slice(0,5).filter(x=>x.p>.25).map(x=>x.id);
  const e=erklaert(frage);
  if(!w.length&&!e){ // nur kleine Wörter („wie macht man da mit“): ganze Sätze vergleichen
   const roh=dreier(norm(frage).split(' ').map(wort).join(' ')),l=themen.map(x=>({t:x.t,m:Math.max(...x.saetze.map(s=>s.s===lage.ohne?0:wuerfel(roh,s.d)))+(lage.seite&&x.t.seite===lage.seite?.05:0)})).sort((x,y)=>y.m-x.m);
   if(l[0].m>=.86&&l[0].m-l[1].m>=.08)return {art:'sicher',thema:l[0].t,beste:l.slice(0,5).map(x=>x.t.id),guete:l[0].m,woerter:w};
   if(l[0].m>=.68)return {art:'auswahl',themen:l.slice(0,3).filter(x=>x.m>=.5).map(x=>x.t),beste:l.slice(0,5).map(x=>x.t.id),guete:l[0].m,woerter:w};
  }
  if(e&&!(a&&a.roh>.9&&a.deckt>.8))return {art:'wort',wort:e,beste,guete:.9};
  if(!a||a.p<P.vielleicht||a.deckt<.34)return {art:'nichts',beste,guete:a?.p||0,woerter:w};
  const vorne=a.p-(b?.p||0);
  if(b&&a.thema.paar&&a.thema.paar===b.thema.paar&&vorne<.1&&b.p>=.5){
   const ba=lage.bereich?.(a.thema.seite),bb=lage.bereich?.(b.thema.seite),hier=lage.seite?lage.bereich?.(lage.seite):'';
   if(ba!==bb&&(hier===ba||hier===bb)&&a.p>=.55)return {art:'sicher',thema:hier===ba?a.thema:b.thema,beste,guete:a.p,woerter:w};
   return {art:'auswahl',themen:[a.thema,b.thema],paar:true,beste,guete:a.p,woerter:w};
  }
  if(a.deckt>=P.nah&&(a.p>=P.sicher&&vorne>=P.abstand||a.p>=P.klar&&vorne>=P.knapp)||a.p>=P.allein&&a.deckt>=.5&&vorne>=P.weit)return {art:'sicher',thema:a.thema,beste,guete:a.p,woerter:w};
  return {art:'auswahl',themen:liste.slice(0,3).filter(x=>x.p>=Math.max(P.vielleicht-.04,a.p-.22)).map(x=>x.thema),beste,guete:a.p,woerter:w};
 }
 return {suche,woerter,werten,themen:wissen.themen,thema:id=>wissen.themen.find(t=>t.id===id)};
}
/* Kurze Sätze, die zum Gespräch gehören und kein eigenes Thema sind. */
function gespraech(frage){
 const t=' '+norm(frage)+' ',n=t.trim().split(' ').length;
 if(/^ (jarvis )?(danke|dankeschon|thx|merci|vielen dank|dank dir|super|perfekt|cool|top|passt|geil|nice)( (dir|jarvis|sehr|schon|dich|du|bist|der|das|beste|fur|die|hilfe|alles|danke|ja|gemacht|geklappt|hat))* $/.test(t))return 'danke';
 if(/^ (hallo|hi|hey|servus|moin|gruss dich|guten (tag|morgen|abend)|na)( jarvis)?( du)?( wie gehts( dir)?)? $/.test(t))return 'hallo';
 if(/^ (ja|jo|jap|genau|richtig|stimmt|ja genau|ja bitte|das erste|jawohl) $/.test(t))return 'ja';
 if(/^ (nein|ne|na|nope|falsch|keins|keins davon|nicht das|das nicht|nein keins|nein das nicht|nein nicht das|nein falsch) $/.test(t))return 'nein';
 if(/ wo bin ich( hier| da| gerade| jetzt)* $| (erklar|erklare)( mir)?( mal)? (die|diese) seite $/.test(t))return 'hier';
 if(n<=9&&/ (bring|fuhr|zeig|mach|offne|geh)\w* .*\b(hin|dahin|auf|dort|dorthin|zeigen)\b| zeig( es| mir)?( das| mal)? $| (hin da|da hin|dahin|dorthin|bring mich) /.test(t)&&!/timeout|pause|bann|anzeigen/.test(t)&&t.split(' ').filter(w=>w.length>3&&!FUELL.has(w)).length<=1)return 'hin';
 if(n<=8&&/ (wo|wohin) /.test(t)&&t.split(' ').filter(w=>w.length>2&&!FUELL.has(w)&&!/^(steht|stehen|ist|seh|sehe|genau|knopf|stelle|seite)$/.test(w)).length===0)return 'wo';
 if(n<=7&&/ (nochmal|noch mal|nomal|noch einmal|wiederhol\w*|langsam\w*) /.test(t)&&t.split(' ').filter(w=>w.length>3&&!FUELL.has(w)&&!/^(wiederhol|langsam)/.test(w)).length===0)return 'nochmal';
 if(n<=8&&/ (beispiel|beispielsweise|zum beispiel) /.test(t)&&t.split(' ').filter(w=>w.length>3&&!FUELL.has(w)&&!/^beispiel/.test(w)).length===0)return 'beispiel';
 if(n<=9&&/ (wie|was|und) /.test(t)&&/ (genau|genauer|schritte|weiter|danach|dann|als nachstes) /.test(t)&&t.split(' ').filter(w=>w.length>3&&!FUELL.has(w)&&!/^(genau|schritt|weiter|danach|nachst)/.test(w)).length===0)return 'nochmal';
 if(n<=9&&/ (hier|diese seite|der seite|dieser seite|auf der seite) /.test(t)&&t.split(' ').filter(w=>w.length>3&&!FUELL.has(w)&&!/^(seite|diese|dieser|hier)$/.test(w)).length===0)return 'hier';
 return '';
}
if(typeof module==='object'&&module.exports){module.exports={suchmaschine,norm,koelner,abstand,aehnlich,gespraech,P};return;}

/* ---------- 2. Fenster ---------- */
const BILD={mikro:'<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5.500 11a6.500 6.500 0 0 0 13 0M12 17.500V21M8.500 21h7"/>',stopp:'<rect x="6.500" y="6.500" width="11" height="11" rx="2"/>',senden:'<path d="M5 12h13m-5-5 5 5-5 5"/>',
 ton:'<path d="M4 10v4h4l6 4V6l-6 4zM17.500 9a4 4 0 0 1 0 6M20 6.500a8 8 0 0 1 0 11"/>',stumm:'<path d="M4 10v4h4l6 4V6l-6 4zM17.500 9.500l4 5m0-5-4 5"/>',zu:'<path d="m6 6 12 12M18 6 6 18"/>',hin:'<path d="M12 21s-6.500-5.600-6.500-10.500a6.500 6.500 0 0 1 13 0C18.500 15.400 12 21 12 21z"/><circle cx="12" cy="10.500" r="2.300"/>',tastatur:'<rect x="3" y="6" width="18" height="12" rx="2"/><path d="M7 10h.01M11 10h.01M15 10h.01M8 14h8"/>'};
const bild=name=>svgIcon(BILD[name]);
const schmal=matchMedia('(max-width:800px),(max-height:520px) and (pointer:coarse)'),breit=matchMedia('(min-width:1400px)');
const ruhig=()=>matchMedia('(prefers-reduced-motion:reduce)').matches||document.documentElement.dataset.reducedMotion==='true';
const merke={lies(k){try{return localStorage.getItem('helfer-'+k);}catch(e){return null;}},setze(k,v){try{localStorage.setItem('helfer-'+k,v);}catch(e){/* Privater Modus */}}};
const bereichVon=key=>pages[key]?.bereich||'';
const seitenName=key=>{const p=pages[key];if(!p)return '';return p.bereich==='allgemein'||key==='social'||key==='overview'?`${key==='social'||key==='overview'?BEREICHE[p.bereich].label+', ':''}${p.label}`:`${BEREICHE[p.bereich].label}, ${p.label}`;};

/* Wissen erst holen, wenn es gebraucht wird. Die Themen unter „besitzer“ kommen nur dazu, solange wirklich der Besitzer angemeldet ist. */
let maschine=null,ladend=null,wissen=null,fuerChef=false;
function wissenBauen(){
 const chef=!!currentUser?.is_owner;if(maschine&&fuerChef===chef)return maschine;
 fuerChef=chef;maschine=suchmaschine(chef?{...wissen,themen:[...wissen.themen,...(wissen.besitzer||[])]}:wissen);maschine.wissen=wissen;return maschine;
}
function wissenLaden(){
 if(wissen)return Promise.resolve(wissenBauen());
 if(!ladend)ladend=fetch('/static/helfer-wissen.json',{credentials:'same-origin'}).then(r=>{if(!r.ok)throw Error();return r.json();}).then(w=>{wissen=w;return wissenBauen();}).catch(()=>{ladend=null;throw Error('Ich konnte die Hilfe nicht laden. Prüf dein Internet und versuch es noch einmal.');});
 return ladend;
}
// Freie KI-Antworten sind nur an, wenn der Server sie ausdrücklich erlaubt (HELPER_KI_ANTWORTEN=1). Kleine Modelle erfinden zu viel.
let ki=false,kiGefragt=0,kiWartet=null;
function kiPruefen(){if(Date.now()-kiGefragt<60000)return;kiGefragt=Date.now();const w=kiWartet=api('/api/helper').then(r=>{ki=!!r.antworten;},()=>{ki=false;}).finally(()=>{if(kiWartet===w)kiWartet=null;});}
const kiKurz=()=>kiWartet&&Promise.race([kiWartet,new Promise(r=>setTimeout(r,900))]); // die Antwort soll nie lange darauf warten

/* --- Vorlesen --- */
const kannReden='speechSynthesis' in window&&'SpeechSynthesisUtterance' in window;
let immer=merke.lies('immer-vorlesen')==='1',liest=null;
if(kannReden){speechSynthesis.getVoices();speechSynthesis.addEventListener?.('voiceschanged',()=>speechSynthesis.getVoices());}
function stimme(){const deutsch=speechSynthesis.getVoices().filter(v=>v.lang.replace('_','-').toLowerCase().startsWith('de'));return deutsch.find(v=>v.localService&&/^de[-_]de/i.test(v.lang))||deutsch.find(v=>v.localService)||deutsch[0]||null;}
function leseStopp(){const l=liest;liest=null;if(l){clearTimeout(l.uhr);speechSynthesis.cancel();l.ende?.();}}
/* Satz für Satz: lange Texte brechen in manchen Browsern sonst einfach ab. */
function lies(text,{ende,stumm}={}){
 if(!kannReden)return;const warAn=!!liest;leseStopp();
 const saetze=text.replace(/[„“]/g,'').match(/[^.!?:]+[.!?:]*\s*/g)?.map(s=>s.trim()).filter(Boolean)||[],l=liest={ende,uhr:0,alle:[]};if(!saetze.length){leseStopp();return;}
 const naechster=()=>{
  if(liest!==l)return;const satz=saetze.shift();if(!satz){leseStopp();return;}
  const u=new SpeechSynthesisUtterance(satz),v=stimme();u.lang='de-DE';if(v)u.voice=v;u.rate=.98;l.alle.push(u);
  let los=false;u.onstart=()=>{los=true;clearTimeout(l.uhr);l.uhr=setTimeout(()=>{if(liest===l)naechster();},4000+satz.length*140);};
  u.onend=()=>{clearTimeout(l.uhr);naechster();};u.onerror=e=>{clearTimeout(l.uhr);if(liest===l){leseStopp();if(!['canceled','interrupted'].includes(e.error))stumm?.();}};
  // Am iPhone mit Stumm-Schalter fängt es nie an und meldet auch keinen Fehler.
  l.uhr=setTimeout(()=>{if(!los&&liest===l){leseStopp();stumm?.();}},2600);
  speechSynthesis.speak(u);
 };
 if(warAn)setTimeout(naechster,140);else naechster();
}

/* --- Zuhören --- */
const Erkennung=window.isSecureContext&&(window.SpeechRecognition||window.webkitSpeechRecognition)||null;
const apfel=/iPhone|iPad|iPod/.test(navigator.userAgent)||(/Macintosh/.test(navigator.userAgent)&&navigator.maxTouchPoints>1),android=/Android/.test(navigator.userAgent);
let hoert=null,taub=false;try{taub=sessionStorage.getItem('helfer-taub')==='1';}catch(e){/* Privater Modus */}
const HOERFEHLER={
 'not-allowed':'Ich darf dein Mikrofon nicht benutzen. Erlaube es im Browser. Oder nimm das Mikrofon auf deiner Tastatur.',
 'service-not-allowed':'Das Sprechen ist auf deinem Gerät ausgeschaltet. Nimm das Mikrofon auf deiner Tastatur.',
 'no-speech':'Ich habe nichts gehört. Drück noch einmal und sprich etwas lauter.',
 'audio-capture':'Ich finde kein Mikrofon. Ist eins angeschlossen?',
 network:'Zum Zuhören brauche ich Internet. Du kannst deine Frage auch tippen.',
 'language-not-supported':'Dein Browser versteht hier kein Deutsch. Nimm das Mikrofon auf deiner Tastatur.',
 taub:'Von deinem Mikrofon kommt gerade kein Ton. Nimm das Mikrofon auf deiner Tastatur, das klappt.'
};
/* Eine Aufnahme. Der Text wird jedes Mal ganz neu gebaut, sonst stehen Wörter doppelt da. */
function hoeren({zwischen,start,fertig}){
 const r=new Erkennung();r.lang='de-DE';r.continuous=false;r.interimResults=true;r.maxAlternatives=3;
 let sicher='',vorlaeufig='',andere=[],gehoert=false,aus=false,uhr=0,notfall=0;
 const ende=warum=>{if(aus)return;aus=true;clearTimeout(uhr);clearTimeout(notfall);if(hoert===h)hoert=null;fertig((sicher||vorlaeufig).trim(),warum,andere);};
 const wache=ms=>{clearTimeout(uhr);uhr=setTimeout(()=>{if(gehoert)return;taub=true;try{sessionStorage.setItem('helfer-taub','1');}catch(e){/* Privater Modus */}ende('taub');try{r.stop();}catch(e){/* war schon zu Ende */}},ms);};
 r.onstart=()=>{start?.();wache(apfel?9000:12000);};
 r.onaudiostart=()=>wache(apfel?5500:9000);
 r.onspeechstart=()=>{gehoert=true;clearTimeout(uhr);};
 r.onresult=e=>{
  gehoert=true;clearTimeout(uhr);sicher='';vorlaeufig='';andere=[];
  for(const x of e.results){const a=x[0];if(x.isFinal&&!(android&&a.confidence===0)){sicher+=a.transcript;for(let i=1;i<x.length;i++)andere.push(x[i].transcript);}else vorlaeufig=a.transcript;}
  if(taub){taub=false;try{sessionStorage.removeItem('helfer-taub');}catch(err){/* Privater Modus */}}
  zwischen?.((sicher+' '+vorlaeufig).trim());
 };
 r.onerror=e=>ende(e.error);r.onend=()=>ende('ende');
 const h={
  // Am iPhone macht ein hartes Ende die nächste Aufnahme taub. Darum: Text nehmen und das Mikrofon von selbst auslaufen lassen.
  stopp(){ende('stopp');if(apfel)setTimeout(()=>{try{r.stop();}catch(e){/* war schon zu Ende */}},2500);else try{r.stop();}catch(e){/* war schon zu Ende */}},
  abbruch(){aus=true;clearTimeout(uhr);clearTimeout(notfall);if(hoert===h)hoert=null;try{r.abort();}catch(e){/* war schon zu Ende */}}
 };
 hoert?.abbruch();hoert=h;notfall=setTimeout(()=>{ende('no-speech');try{r.stop();}catch(e){/* war schon zu Ende */}},40000);
 const los=()=>{if(aus)return;try{r.start();}catch(e){ende(e.name==='NotAllowedError'?'not-allowed':'taub');}};
 // Nach einer tauben Aufnahme hilft am iPhone ein kurzes gesprochenes „Ja?“ davor.
 if(apfel&&taub&&kannReden){let lief=false;const einmal=()=>{if(!lief){lief=true;los();}};leseStopp();const u=new SpeechSynthesisUtterance('Ja?');u.lang='de-DE';u.onend=einmal;u.onerror=einmal;setTimeout(einmal,1500);speechSynthesis.speak(u);}
 else if(liest){leseStopp();setTimeout(los,150);}
 else los();
 return h;
}

/* --- Antworten --- */
let letztes=null,letzteAuswahl=[],letzteFrage='';
function seitenThema(key=page){
 const s=window.hilfeEinfach?.seiten?.[key],p=pages[key];if(!p)return null;
 return {id:'seite:'+key,titel:p.titel,kurz:s?.kurz||p.text,schritte:s?.schritte||[],beispiel:s?.beispiel||'',seite:key,felder:[]};
}
function antworte(frage,alternativen=[]){
 letzteFrage=frage;const art=gespraech(frage),lage={seite:page,bereich:bereichVon,alternativen};
 if(art==='danke')return {art:'text',text:'Gern! Frag mich jederzeit wieder.'};
 if(art==='hallo')return {art:'text',text:'Hallo! Was möchtest du wissen?',vorschlaege:true};
 if(art==='ja'&&letzteAuswahl.length)return merken({art:'sicher',thema:letzteAuswahl[0],beste:letzteAuswahl.map(t=>t.id)});
 if(art==='nein'&&(letzteAuswahl.length||letztes))return {art:'nichts',text:'Okay. Sag es mit anderen Worten, dann suche ich noch einmal.',beste:[]};
 if(letztes){
  if(art==='wo'||art==='hin')return {art:'wo',thema:letztes,sofort:art==='hin'};
  if(art==='nochmal')return {art:'sicher',thema:letztes,beste:[letztes.id]};
  if(art==='beispiel'&&letztes.beispiel)return {art:'text',text:letztes.beispiel,titel:'Zum Beispiel'};
 }
 if(art==='hier'&&seitenThema())return merken({art:'sicher',thema:seitenThema(),beste:[]});
 return merken(maschine.suche(frage,lage));
}
function merken(a){if(a.thema){letztes=a.thema;letzteAuswahl=[];}else if(a.art==='auswahl')letzteAuswahl=a.themen;return a;}
const darf=t=>!t.seite||pageAllowed(t.seite),nurSehen=t=>darf(t)&&!!t.recht?.length&&!t.recht.some(can);
function sprechtext(t){return [t.kurz,...(t.schritte||[]).map((s,i)=>(i===0?'Zuerst: ':i===t.schritte.length-1&&i>0?'Zum Schluss: ':'Dann: ')+s),t.beispiel?'Zum Beispiel: '+t.beispiel:''].filter(Boolean).join(' ');}
function themaHtml(t,{knapp=false,beste=[],titel=true}={}){
 const da=t.seite&&t.seite===page,ziel=t.seite||stelle(t.felder); // ohne Seite nur, wenn man es gerade zeigen kann
 const hin=!darf(t)?'':ziel?`<button type="button" class="primary" data-hin="${esc(t.id)}">${bild('hin')}<span>${da||!t.seite?'Zeig es mir':'Bring mich hin'}</span></button>`:'';
 // Der Knopf steht gleich unter dem ersten Satz: Wer nicht lesen mag, drückt einfach.
 return `${titel?`<h3>${esc(t.titel)}</h3>`:''}<p class="helfer-kurz">${esc(t.kurz)}</p>
 ${darf(t)?'':'<p class="helfer-recht">Dein Zugang darf das noch nicht. Basti kann es dir erlauben.</p>'}${nurSehen(t)?'<p class="helfer-recht">Du kannst das ansehen, aber noch nicht ändern. Basti kann es dir erlauben.</p>':''}
 <div class="helfer-knoepfe">${hin}${kannReden?`<button type="button" class="quiet" data-lies="${esc(t.id)}">${bild('ton')}<span>Vorlesen</span></button>`:''}</div>
 ${t.schritte?.length?`<ol class="hilfe-schritte">${t.schritte.map(s=>`<li>${esc(s)}</li>`).join('')}</ol>`:''}
 ${t.beispiel?`<div class="hilfe-beispiel"><strong>Beispiel</strong><p>${esc(t.beispiel)}</p></div>`:''}
 ${knapp?'':`<button type="button" class="textknopf helfer-anders" data-anders="${esc(beste.join(' '))}">Das meine ich nicht</button>`}`;
}
const themaVon=id=>id.startsWith('seite:')?seitenThema(id.slice(6)):maschine?.thema(id);
function knopfListe(themen){return `<div class="helfer-wahl">${themen.map(t=>`<button type="button" class="helfer-weg" data-thema="${esc(t.id)}"><strong>${esc(t.titel)}</strong>${t.seite?`<small>${esc(seitenName(t.seite))}</small>`:''}</button>`).join('')}</div>`;}
const START=['start-seite','twitch-verbinden','gewinnspiel','jarvis-ultron'],VORSCHLAG={start:START,home:['start-seite','twitch-freigeben','gewinnspiel','zuruf'],hilfe:START,access:['design','passwort-aendern','zugang-anlegen'],social:['chatbot-aus','twitch-verbinden','befehl-neu','zuruf'],freigaben:['twitch-freigeben','youtube-freigeben','client-id','tiktok'],overview:['jarvis-ultron','kanaele','discord-aus'],moderation:['dc-pause','dc-bannen','dc-entbannen'],xp:['was-ist-xp','xp-geben','doppel-xp'],'social-chat':['pause-geben','live-bannen','live-entbannen','als-bot-schreiben']};
function vorschlaege(){const ids=VORSCHLAG[page]||maschine.themen.filter(t=>t.seite===page).slice(0,4).map(t=>t.id);return (ids.length?ids:START).map(id=>maschine.thema(id)).filter(t=>t&&darf(t)).slice(0,4);}
/* Seiten, deren Name oder Beschreibung zur Frage passt: für „Das weiß ich nicht“. */
function seitenSuche(frage){
 const w=norm(frage).split(' ').filter(x=>x.length>3&&!FUELL.has(x));if(!w.length)return [];
 return Object.keys(pages).filter(k=>!pages[k].versteckt&&pageAllowed(k)).map(k=>{const s=norm(pages[k].label+' '+pages[k].text).split(' ');return {k,g:Math.max(...w.map(x=>Math.max(...s.map(y=>y.length>3?aehnlich(x,y):0))))};}).filter(x=>x.g>=.8).sort((a,b)=>b.g-a.g).slice(0,3).map(x=>x.k);
}
function kiKnopf(beste){return ki?`<button type="button" class="quiet" data-ki="${esc(beste.slice(0,5).join(' '))}">Genauer nachfragen</button>`:'';}
function antwortHtml(a,frage){
 if(a.art==='text')return `${a.titel?`<h3>${esc(a.titel)}</h3>`:''}<p class="helfer-kurz">${esc(a.text)}</p>${a.vorschlaege?knopfListe(vorschlaege()):''}`;
 if(a.art==='wort')return `<h3>${esc(a.wort.wort)}</h3><p class="helfer-kurz">${esc(a.wort.text)}</p>${a.beste?.length?`<p class="helfer-klein">Dazu passt:</p>${knopfListe(a.beste.map(themaVon).filter(t=>t&&darf(t)).slice(0,2))}`:''}`;
 if(a.art==='sicher')return themaHtml(a.thema,{beste:(a.beste||[]).filter(id=>id!==a.thema.id)});
 if(a.art==='wo'){const t=a.thema;return t.seite?`<p class="helfer-kurz">${darf(t)?`Das ist auf der Seite „${esc(pages[t.seite].label)}“${pages[t.seite].bereich==='allgemein'?'':` bei ${esc(BEREICHE[pages[t.seite].bereich].label)}`}.`:'Diese Seite ist für deinen Zugang noch zu. Basti kann sie dir erlauben.'}</p>${darf(t)?`<div class="helfer-knoepfe"><button type="button" class="primary" data-hin="${esc(t.id)}">${bild('hin')}<span>${t.seite===page?'Zeig es mir':'Bring mich hin'}</span></button></div>`:''}`:`<p class="helfer-kurz">${esc(t.schritte?.[0]||t.kurz)}</p>${stelle(t.felder)?`<div class="helfer-knoepfe"><button type="button" class="primary" data-hin="${esc(t.id)}">${bild('hin')}<span>Zeig es mir</span></button></div>`:''}`;}
 if(a.art==='auswahl')return `<p class="helfer-kurz">${a.paar?'Wo meinst du das?':'Meinst du …?'}</p>${knopfListe(a.themen)}<div class="helfer-knoepfe">${kiKnopf(a.beste||[])}<button type="button" class="textknopf" data-nichts>Nichts davon</button></div>`;
 const seiten=a.text?[]:seitenSuche(frage);
 return `<p class="helfer-kurz">${esc(a.text||'Das weiß ich nicht.')}</p>${a.text?'':`<p class="helfer-klein">${seiten.length?'Vielleicht hilft dir eine von diesen Seiten:':'Frag mich etwas zu dieser Webseite. Oder schau in die Liste mit allen Themen.'}</p>`}
 ${seiten.length?`<div class="helfer-wahl">${seiten.map(k=>`<button type="button" class="helfer-weg" data-seite-hin="${k}"><strong>${esc(pages[k].label)}</strong><small>${esc(pages[k].text)}</small></button>`).join('')}</div>`:''}
 <div class="helfer-knoepfe">${kiKnopf(a.beste||[])}${page==='hilfe'?'':'<button type="button" class="quiet" data-seite-hin="hilfe">Alle Themen ansehen</button>'}</div>`;
}
function vorleseText(a){return a.art==='sicher'?sprechtext(a.thema):a.art==='wort'?a.wort.text:a.art==='text'?a.text:a.art==='auswahl'?(a.paar?'Wo meinst du das? ':'Meinst du: ')+a.themen.map(t=>t.titel).join('? Oder: ')+'?':a.art==='wo'?(a.thema.seite?`Das ist auf der Seite ${pages[a.thema.seite].label}.`:a.thema.schritte?.[0]||a.thema.kurz):a.text||'Das weiß ich nicht.';}

/* --- Zeigen, wo es ist --- */
const sichtbar=el=>{if(!el)return false;const r=el.getBoundingClientRect();return r.width>0&&r.height>0&&getComputedStyle(el).visibility!=='hidden';};
function stelle(felder){
 const inhalt=$('#content');
 for(const f of felder||[]){
  if(/^[#.[]|^input/.test(f)){const alle=$$(f,$('#app')),el=alle.find(sichtbar)||alle.find(e=>e.closest('details:not([open])')||e.closest('.sidebar'));if(el)return el;continue;}
  const ziel=norm(f),kandidat=$$('button,label,summary,legend,h2,h3,a.knopf',inhalt).filter(e=>!e.closest('#h-antwort,.helfer-themen')).map(e=>{const kopie=e.cloneNode(true);kopie.querySelectorAll('small,.studio-info,svg,input,select').forEach(x=>x.remove());const t=norm(kopie.textContent);return {e,g:t===ziel?3:t.startsWith(ziel)?2:t.includes(ziel)&&t.length<ziel.length+25?1:0};}).filter(x=>x.g&&(sichtbar(x.e)||x.e.closest('details:not([open])')));
  if(kandidat.length)return kandidat.sort((a,b)=>b.g-a.g)[0].e;
 }
 return null;
}
let zeigUhr=0;
async function zeigen(felder){
 if(!felder?.length)return;let el=null;
 for(let i=0;i<24&&!el;i++){await new Promise(r=>setTimeout(r,i?170:60));el=stelle(felder);}
 if(!el)return;
 for(let d=el.closest('details:not([open])');d;d=d.parentElement?.closest('details:not([open])'))if(d!==el.parentElement||el.tagName!=='SUMMARY')d.open=true;
 if(schmal.matches&&el.closest('.sidebar')&&!document.body.classList.contains('mobile-nav-open'))$('.mobile-menu')?.click();
 const ziel=el.closest('.feld,.schalter-zeile')||(el.matches('input,select,textarea')?el.closest('label')||el:/^(H2|H3|LEGEND)$/.test(el.tagName)?el.closest('section,fieldset,.panel')||(sichtbar(el.nextElementSibling)?el.nextElementSibling:el):el);
 $$('.helfer-zeig').forEach(x=>x.classList.remove('helfer-zeig'));clearTimeout(zeigUhr);
 const hoch=ziel.getBoundingClientRect().height>innerHeight*.7;ziel.scrollIntoView({block:hoch?'start':'center',behavior:ruhig()?'auto':'smooth'});ziel.classList.add('helfer-zeig');
 zeigUhr=setTimeout(()=>ziel.classList.remove('helfer-zeig'),6500);
}
async function hinbringen(t){
 leseStopp();
 if(t.seite&&!pageAllowed(t.seite)){toast('Dein Zugang darf diese Seite noch nicht öffnen. Basti kann es dir erlauben.',true);return;}
 const wechsel=t.seite&&t.seite!==page,andererBot=t.bot&&t.bot!==bot&&pages[t.seite]?.botwahl;
 if(wechsel||andererBot){
  if(!await darfWeg())return;$$('form.geaendert').forEach(f=>f.classList.remove('geaendert'));
  if(andererBot)bot=t.bot;
  if(wechsel){geheZu(t.seite,ansicht==='allgemein'?undefined:pages[t.seite].bereich);scrollTo(0,0);}else render();
 }
 if(offen()&&!breit.matches)schliessen(false);
 zeigen(t.felder);
}

/* --- Eingabe: Feld, Senden, großes Mikrofon. Wird im Fenster und auf der Seite „Hilfe“ benutzt. --- */
let nummer=0;
function eingabeHtml(platz){const n=++nummer;return `<form class="helfer-eingabe" data-lage="bereit" novalidate>
 <p class="helfer-status" role="status"></p>
 <div class="helfer-zeile"><label class="helfer-weglesen" for="helfer-frage-${n}">Deine Frage</label><textarea id="helfer-frage-${n}" name="frage" rows="1" maxlength="400" lang="de" autocapitalize="sentences" enterkeyhint="send" placeholder="${esc(platz)}"></textarea><button class="primary helfer-senden" aria-label="Fragen" title="Fragen">${bild('senden')}</button></div>
 <button type="button" class="helfer-mikro"><span class="helfer-mikro-bild">${bild('mikro')}</span><span class="helfer-mikro-text">Drück und sprich</span><span class="helfer-wellen" aria-hidden="true"><i></i><i></i><i></i><i></i><i></i></span></button></form>`;}
function eingabeBinden(form,fragen){
 const feld=form.elements.frage,mikro=$('.helfer-mikro',form),status=$('.helfer-status',form);
 const lage=(name,text)=>{form.dataset.lage=name;$('.helfer-mikro-text',form).textContent={bereit:'Drück und sprich',startet:'Einen Moment …',hoert:'Ich höre zu'}[name];$('.helfer-mikro-bild',form).innerHTML=bild(name==='hoert'?'stopp':'mikro');mikro.setAttribute('aria-label',name==='hoert'?'Ich höre zu. Drücken, wenn du fertig bist.':'Drück und sprich');status.innerHTML=text||'';};
 const hoch=()=>{feld.style.height='auto';feld.style.height=Math.min(feld.scrollHeight+2,132)+'px';};
 const los=(text,andere)=>{text=text.trim();if(!text){feld.focus();return;}feld.value='';hoch();lage('bereit');fragen(text,andere);};
 form.addEventListener('submit',e=>{e.preventDefault();hoert?.abbruch();los(feld.value);});
 feld.addEventListener('input',()=>{hoch();if(form.dataset.lage==='bereit')status.textContent='';});
 feld.addEventListener('keydown',e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();form.requestSubmit();}});
 const tastatur=grund=>{
  const handy=matchMedia('(pointer:coarse)').matches;
  lage('bereit',`<span>${esc(grund||'Hier kann ich dich nicht direkt hören. So geht es trotzdem:')}</span><span class="helfer-tipp">${bild(handy?'mikro':'tastatur')}<span>${handy?'Tipp in das Feld und dann auf das Mikrofon auf deiner Tastatur. Sprich einfach.':'Klick in das Feld und drück die Windows-Taste und H zusammen. Dann sprich einfach.'}</span></span>`);feld.focus();
 };
 const aufnehmen=()=>{
  lage('startet');feld.blur();
  hoeren({start:()=>lage('hoert','<span class="helfer-leise">Drück noch einmal, wenn du fertig bist.</span>'),zwischen:t=>{status.innerHTML=`<span class="helfer-gehoert">${esc(t)}</span>`;},
   fertig:(text,warum,andere)=>{if(text){lage('bereit');los(text,andere);return;}if(['aborted','stopp'].includes(warum)){lage('bereit');return;}
    const f=HOERFEHLER[warum]||HOERFEHLER['no-speech'];if(['taub','not-allowed','service-not-allowed','language-not-supported'].includes(warum))tastatur(f);else lage('bereit',`<span>${esc(f)}</span>`);}});
 };
 mikro.onclick=()=>{
  if(hoert){hoert.stopp();return;}
  if(!Erkennung){tastatur();return;}
  if(merke.lies('sprach-hinweis')!=='1'){
   lage('bereit',`<span>Deine Stimme wird von Apple oder Google in Text verwandelt. Diese Webseite speichert keine Aufnahme.</span><span class="helfer-knoepfe"><button type="button" class="primary" data-verstanden>Alles klar, los</button></span>`);
   $('[data-verstanden]',form).onclick=()=>{merke.setze('sprach-hinweis','1');aufnehmen();};$('[data-verstanden]',form).focus();return;
  }
  aufnehmen();
 };
 return {feld,setze(text){feld.value=text;hoch();feld.focus();},ruhe(){hoert?.abbruch();lage('bereit');}};
}

/* --- Knöpfe in Antworten --- */
let kiLauf=null;
async function kiFragen(frage,ids,platz){
 kiLauf?.abort();const lauf=kiLauf=new AbortController();
 platz.innerHTML=`<p class="helfer-kurz helfer-ki" aria-live="polite">Ich denke nach …</p><p class="helfer-klein">Von der KI geschrieben, kann Fehler haben.</p>`;const feld=$('.helfer-ki',platz);
 try{
  const r=await fetch('/api/helper/fragen',{method:'POST',credentials:'same-origin',signal:lauf.signal,headers:{'Content-Type':'application/json','X-CSRF-Token':csrf},body:JSON.stringify({question:frage,page,topics:ids})});
  if(!r.ok||!r.body){const f=await r.json().catch(()=>({}));throw Error(f.error||'Das hat gerade nicht geklappt. Bitte versuch es gleich noch einmal.');}
  const leser=r.body.getReader(),d=new TextDecoder();let text='';
  for(;;){const {done,value}=await leser.read();if(done)break;text+=d.decode(value,{stream:true});feld.textContent=text;platz.dispatchEvent(new CustomEvent('helfer-waechst',{bubbles:true}));}
  if(!text.trim())throw Error('Mir ist gerade nichts eingefallen. Frag bitte noch einmal.');
  const schon=new Set($$('[data-thema]',platz.parentElement).map(x=>x.dataset.thema)),themen=schon.size?[]:ids.map(themaVon).filter(t=>t&&darf(t)).slice(0,2);if(themen.length)platz.insertAdjacentHTML('beforeend',knopfListe(themen));if(immer)lies(text);
 }catch(e){if(e.name==='AbortError')return;platz.innerHTML=`<p class="helfer-kurz">${esc(e.message||'Das hat gerade nicht geklappt.')}</p>`;}
 finally{if(kiLauf===lauf)kiLauf=null;}
}
/* ort: {neu(html, vorgelesen)} hängt eine Antwort an; frageStellen(text) stellt eine Frage. */
function antwortKlick(e,ort){
 const b=e.target.closest('button');if(!b||!maschine)return;const d=b.dataset;
 if(d.hin){const t=themaVon(d.hin);if(t)hinbringen(t);}
 else if(d.lies){const t=themaVon(d.lies),text=$('span',b);if(b.classList.contains('liest')){leseStopp();return;}b.classList.add('liest');text.textContent='Stopp';lies(sprechtext(t),{ende:()=>{b.classList.remove('liest');text.textContent='Vorlesen';},stumm:()=>toast('Kein Ton? Schalte den Stumm-Modus aus und mach lauter.')});}
 else if(d.thema){const t=themaVon(d.thema);if(t){letztes=t;letzteAuswahl=[];ort.neu(t.titel,{art:'sicher',thema:t,beste:[]});}}
 else if(d.anders!==undefined){const andere=d.anders.split(' ').map(themaVon).filter(t=>t&&t.id!==letztes?.id).slice(0,3);letzteAuswahl=andere;ort.neu('',andere.length?{art:'auswahl',themen:andere,beste:andere.map(t=>t.id)}:{art:'nichts',text:'Okay. Sag es mit anderen Worten, dann suche ich noch einmal.',beste:[]});}
 else if(d.nichts!==undefined){letzteAuswahl=[];ort.neu('',{art:'nichts',text:'Okay. Sag es mit anderen Worten, dann suche ich noch einmal.',beste:[]});}
 else if(d.ki!==undefined){const box=document.createElement('div');box.className='helfer-ki-antwort';b.closest('.helfer-knoepfe').replaceWith(box);kiFragen(ort.frage||letzteFrage,d.ki.split(' ').filter(Boolean),box);}
 else if(d.seiteHin)hinbringen({seite:d.seiteHin,felder:[]});
}

/* --- Das Fenster selbst --- */
const kopfBild=()=>`<span class="helfer-kopf">${figur('jarvis','kopf')}</span>`;
const knopf=document.createElement('button');knopf.type='button';knopf.id='helfer-knopf';knopf.className='helfer-knopf';knopf.setAttribute('aria-expanded','false');knopf.setAttribute('aria-controls','helfer');knopf.setAttribute('aria-label','Frag Jarvis: Hilfe zur Webseite');
knopf.innerHTML=`${kopfBild()}<span class="helfer-knopf-text">Frag Jarvis</span>`;
const fenster=document.createElement('aside');fenster.id='helfer';fenster.className='helfer';fenster.hidden=true;fenster.setAttribute('role','dialog');fenster.setAttribute('aria-labelledby','helfer-titel');
fenster.innerHTML=`<header class="helfer-oben">${kopfBild()}<h2 id="helfer-titel">Frag Jarvis</h2>${kannReden?`<button type="button" class="quiet helfer-immer" id="helfer-immer" aria-pressed="${immer}"></button>`:''}<button type="button" class="icon-button" id="helfer-zu" aria-label="Schließen" title="Schließen">${bild('zu')}</button></header>
<div class="helfer-verlauf" id="helfer-verlauf" aria-live="polite" tabindex="-1"></div>${eingabeHtml('Schreib deine Frage')}`;
$('#app').append(knopf,fenster);
// Wischen im Fenster darf weder das Menü öffnen noch die Seite neu laden.
for(const art of ['touchstart','touchmove'])fenster.addEventListener(art,e=>e.stopPropagation(),{passive:true});
const verlauf=$('#helfer-verlauf'),eingabe=eingabeBinden($('.helfer-eingabe',fenster),(text,andere)=>frageImFenster(text,andere));
const offen=()=>!fenster.hidden;
function immerZeigen(){const b=$('#helfer-immer');if(!b)return;b.setAttribute('aria-pressed',String(immer));b.innerHTML=`${bild(immer?'ton':'stumm')}<span>Immer vorlesen</span>`;b.title=immer?'Ich lese jede Antwort vor. Drücken zum Ausschalten.':'Ich lese nichts von selbst vor. Drücken zum Einschalten.';}
immerZeigen();
if($('#helfer-immer'))$('#helfer-immer').onclick=()=>{immer=!immer;merke.setze('immer-vorlesen',immer?'1':'0');immerZeigen();if(immer)lies('Okay, ich lese dir ab jetzt alles vor.',{stumm:()=>toast('Kein Ton? Schalte den Stumm-Modus aus und mach lauter.')});else leseStopp();};
function eintrag(klasse,html){const el=document.createElement('div');el.className=klasse;el.innerHTML=html;verlauf.append(el);return el;}
function hinrollen(el){verlauf.scrollTo({top:el.offsetTop-14,behavior:ruhig()?'auto':'smooth'});}
const ortFenster={frage:'',neu(frage,a){
 $('.helfer-start',verlauf)?.remove();const ich=frage?eintrag('helfer-ich',`<p>${esc(frage)}</p>`):null,el=eintrag('helfer-er',antwortHtml(a,this.frage));
 while(verlauf.children.length>40)verlauf.firstElementChild.remove();
 hinrollen(ich||el);if(immer)lies(vorleseText(a),{stumm:()=>{}});if(a.sofort&&a.thema)hinbringen(a.thema);
}};
async function frageImFenster(text,andere){
 kiLauf?.abort();leseStopp();
 try{await wissenLaden();}catch(e){ortFenster.neu(text,{art:'text',text:e.message});return;}
 if(kiWartet)await kiKurz();
 ortFenster.frage=text;ortFenster.neu(text,antworte(text,andere));
}
verlauf.addEventListener('click',e=>antwortKlick(e,ortFenster));
verlauf.addEventListener('helfer-waechst',()=>{if(verlauf.scrollHeight-verlauf.scrollTop-verlauf.clientHeight<140)verlauf.scrollTop=verlauf.scrollHeight;});
function begruessen(){
 $('.helfer-start',verlauf)?.remove();if(verlauf.children.length&&!maschine)return;if(verlauf.children.length)return;
 eintrag('helfer-er helfer-start',`<p class="helfer-kurz">Hallo! Was möchtest du wissen?</p><p class="helfer-klein">Drück auf das Mikrofon oder schreib einfach drauflos.</p>${maschine?knopfListe(vorschlaege()):''}`);
}
function masse(){const v=window.visualViewport;fenster.style.setProperty('--helfer-hoch',(v?.height||innerHeight)+'px');fenster.style.setProperty('--helfer-oben',(v?.offsetTop||0)+'px');fenster.classList.toggle('knapp',(v?.height||innerHeight)<540);}
window.visualViewport?.addEventListener('resize',()=>{if(offen())masse();});window.visualViewport?.addEventListener('scroll',()=>{if(offen())masse();});addEventListener('resize',()=>{if(offen())masse();});
let vorher=null;
function oeffnen(frage){
 if($('#app').hidden)return;
 if(!offen()){
  vorher=document.activeElement;fenster.hidden=false;masse();knopf.hidden=true;knopf.setAttribute('aria-expanded','true');document.body.classList.add('helfer-offen');
  if(schmal.matches){fenster.setAttribute('aria-modal','true');$('.main-wrap').inert=true;const leiste=$('.mobile-bottom-bar');if(leiste)leiste.inert=true;}
  kiPruefen();
 }
 begruessen();wissenLaden().then(()=>{if(offen()){begruessen();if(typeof frage==='string'&&frage.trim())frageImFenster(frage.trim());}}).catch(e=>toast(e.message,true));
 // Am Handy nicht ins Feld springen: sonst verdeckt die Tastatur sofort alles.
 if(schmal.matches||matchMedia('(pointer:coarse)').matches)$('#helfer-zu').focus({preventScroll:true});else eingabe.feld.focus({preventScroll:true});
}
function schliessen(zurueck=true){
 if(!offen())return;hoert?.abbruch();eingabe.ruhe();leseStopp();kiLauf?.abort();
 fenster.hidden=true;knopf.setAttribute('aria-expanded','false');document.body.classList.remove('helfer-offen');fenster.removeAttribute('aria-modal');$('.main-wrap').inert=false;const leiste=$('.mobile-bottom-bar');if(leiste)leiste.inert=false;
 knopfPlatz();if(zurueck)(vorher?.isConnected&&sichtbar(vorher)?vorher:knopf).focus({preventScroll:true});
}
knopf.onclick=()=>oeffnen();$('#helfer-zu').onclick=()=>schliessen();
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&offen()&&!$('dialog[open]')){if(hoert)eingabe.ruhe();else schliessen();}});
new MutationObserver(()=>{if($('#app').hidden){schliessen(false);verlauf.innerHTML='';letztes=null;letzteAuswahl=[];kiGefragt=0;}}).observe($('#app'),{attributes:true,attributeFilter:['hidden']});
document.addEventListener('visibilitychange',()=>{if(document.hidden){hoert?.abbruch();eingabe.ruhe();leseStopp();}});

/* Steht unter dem Knopf gerade Text? Angesehen wird nur, was genau dort liegt. */
function textDarunter(k){
 const inhalt=$('main'),strecke=document.createRange(),schon=new Set();
 for(let x=k.left+3;x<k.right;x+=14)for(let y=k.top+3;y<k.bottom;y+=14)for(const el of document.elementsFromPoint(x,y)){
  if(schon.has(el)||!inhalt.contains(el))continue;schon.add(el);
  for(const n of el.childNodes){if(n.nodeType!==3||!n.data.trim())continue;strecke.selectNodeContents(n);for(const r of strecke.getClientRects())if(r.width>2&&r.left<k.right-2&&r.right>k.left+2&&r.top<k.bottom-2&&r.bottom>k.top+2)return true;}
 }
 return false;
}
/* Der Knopf macht Platz: über der Speichern-Zeile, und zur Seite, wenn er sonst einen anderen Knopf verdeckt. Am Handy auch, wenn er auf Text liegt. */
function knopfPlatz(){
 const tippt=schmal.matches&&document.activeElement?.matches?.('#content input:not([type=checkbox]):not([type=radio]),#content textarea,#content select');
 knopf.hidden=offen()||page==='hilfe'||tippt||document.body.classList.contains('mobile-nav-open');if(knopf.hidden)return;
 const zeile=$$('form.geaendert .speichern',$('#content')).find(sichtbar);let hub=0;
 knopf.style.setProperty('--helfer-hub','0px');knopf.classList.remove('beiseite');
 const r0=knopf.getBoundingClientRect(),unten=parseFloat(getComputedStyle(knopf).bottom)||0,w=knopf.offsetWidth,h=knopf.offsetHeight;
 const kasten={left:innerWidth-w-parseFloat(getComputedStyle(knopf).right||0),right:innerWidth,top:innerHeight-unten-h,bottom:innerHeight-unten};
 const trifft=r=>r.left<kasten.right&&r.right>kasten.left-6&&r.top<kasten.bottom+6&&r.bottom>kasten.top-6;
 if(zeile){const z=zeile.getBoundingClientRect();if(trifft(z))hub=Math.max(0,kasten.bottom-z.top+12);}
 if(hub){kasten.top-=hub;kasten.bottom-=hub;}
 const eng=$$('button,select,input,textarea,a.knopf,[role=button],summary',$('#content')).some(el=>{
  if(el.closest('.speichern')&&zeile&&zeile.contains(el))return false;const r=el.getBoundingClientRect();if(!r.width||!r.height||r.bottom<0||r.top>innerHeight||!trifft(r)||!sichtbar(el))return false;
  if(el.matches('button,select,.schalter,a.knopf'))return r.width<innerWidth*.72||el.matches('.primary,select');
  return Math.min(r.right,kasten.right)-Math.max(r.left,kasten.left)>r.width*.3;})||schmal.matches&&textDarunter(kasten);
 knopf.style.setProperty('--helfer-hub',hub+'px');knopf.classList.toggle('beiseite',eng);void r0;
}
let platzUhr=0;const platzBald=(ms=180)=>{clearTimeout(platzUhr);platzUhr=setTimeout(knopfPlatz,ms);};
addEventListener('scroll',()=>platzBald(),{passive:true});addEventListener('resize',()=>platzBald());
for(const art of ['focusin','focusout','input','change','toggle'])document.addEventListener(art,()=>platzBald(art==='focusin'?0:140),true);
new MutationObserver(()=>platzBald()).observe($('#content'),{childList:true,subtree:true,attributes:true,attributeFilter:['class','hidden','open']});
new MutationObserver(()=>platzBald(0)).observe(document.body,{attributes:true,attributeFilter:['class']});
document.addEventListener('seite',()=>{leseStopp();if(offen()&&$('.helfer-start',verlauf)&&maschine){verlauf.innerHTML='';begruessen();}platzBald(0);});
window.helfer={oeffnen,schliessen,hinbringen:id=>wissenLaden().then(()=>{const t=themaVon(id);if(t)return hinbringen(t);})};

/* ---------- 3. Seite „Hilfe“ ---------- */
const REIHE=['','home','operator','freigaben','hilfe','access','overview','channels','sources','commands','embeds','settings','members','moderation','xp','logs','social','social-verbinden','social-befehle','social-links','social-timer','social-schutz','social-stimme','social-chat','social-gewinnspiel','social-probe'];
async function hilfeSeite(){
 const inhalt=$('#content');inhalt.innerHTML='<div class="panel laden">Einen Moment …</div>';
 try{await wissenLaden();}catch(e){inhalt.innerHTML=empty('Die Hilfe lädt gerade nicht.',e.message);return;}
 if(page!=='hilfe')return;kiPruefen();
 const gruppen=b=>REIHE.filter(k=>b==='allgemein'?!k||bereichVon(k)===b:bereichVon(k)===b).map(k=>({k,t:maschine.themen.filter(t=>t.seite===k)})).filter(g=>g.t.length&&(!g.k||pageAllowed(g.k)));
 inhalt.innerHTML=`<section class="panel helfer-suche"><div class="helfer-suche-figur">${figur('jarvis','zeigen')}</div><div class="helfer-suche-text"><h2>Was möchtest du wissen?</h2>${eingabeHtml('Schreib deine Frage')}</div></section>
 <section class="panel helfer-er" id="h-antwort" aria-live="polite" hidden></section>
 <h2>Alle Themen</h2>
 <div class="helfer-themen">${Object.keys(BEREICHE).map(b=>{const g=gruppen(b),n=g.reduce((s,x)=>s+x.t.length,0);return n?aufklapp(esc(BEREICHE[b].label),`<div class="helfer-gruppen">${g.map(x=>`<section><h3>${esc(x.k?pages[x.k].label:'Diese Webseite')}</h3>${x.t.map(t=>`<details class="helfer-frage" data-frage-thema="${esc(t.id)}"><summary>${esc(t.titel)}</summary><div></div></details>`).join('')}</section>`).join('')}</div>`,{rechts:`${n} Themen`,klasse:'helfer-bereich'}):'';}).join('')}
 ${aufklapp('Was heißt das?',`<dl class="helfer-woerter">${maschine.wissen.woerterbuch.map(w=>`<div><dt>${esc(w.wort)}</dt><dd>${esc(w.text)}</dd></div>`).join('')}</dl>`,{rechts:`${maschine.wissen.woerterbuch.length} Wörter`})}</div>`;
 const kasten=$('#h-antwort'),ort={frage:'',neu(frage,a){kasten.hidden=false;kasten.innerHTML=`${frage&&a.art!=='sicher'?`<p class="helfer-gefragt">Du: ${esc(frage)}</p>`:''}${antwortHtml(a,this.frage)}`;kasten.scrollIntoView({block:'nearest',behavior:ruhig()?'auto':'smooth'});if(immer)lies(vorleseText(a));if(a.sofort&&a.thema)hinbringen(a.thema);}};
 eingabeBinden($('.helfer-eingabe',inhalt),(text,andere)=>{kiLauf?.abort();leseStopp();ort.frage=text;ort.neu(text,antworte(text,andere));});
 kasten.onclick=e=>antwortKlick(e,ort);
 $$('.helfer-frage',inhalt).forEach(d=>d.addEventListener('toggle',()=>{const platz=d.lastElementChild;if(d.open&&!platz.childElementCount){const t=themaVon(d.dataset.frageThema);platz.innerHTML=themaHtml(t,{knapp:true,titel:false});platz.onclick=e=>antwortKlick(e,ort);}if(!d.open)leseStopp();}));
}
registerPage('hilfe',{bereich:'allgemein',label:'Hilfe',text:'Frag mich etwas. Oder such dir unten ein Thema aus.',icon:'<circle cx="12" cy="12" r="9"/><path d="M9.300 9.300a2.800 2.800 0 0 1 5.400.900c0 1.900-2.700 2.200-2.700 4M12 17.300h.01"/>',render:hilfeSeite});
})();
