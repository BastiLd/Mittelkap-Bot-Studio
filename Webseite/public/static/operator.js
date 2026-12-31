/* Operator: der Kontrollraum für den Besitzer. Nur er sieht ihn, der Server prüft das bei jedem Aufruf noch einmal.
   1 Verstehen und Ordnen (läuft auch in Node zum Testen)   2 Stand vom Server   3 Mächte und kleine Fenster
   4 Seite „Operator“   5 Schnellzugriff auf jeder Seite   6 Zuschauen und Ansehen als   7 Befehlszeile */
(function(){
'use strict';

/* ================= 1. Verstehen und Ordnen ================= */
const falten=t=>String(t??'').toLowerCase().replace(/ä/g,'ae').replace(/ö/g,'oe').replace(/ü/g,'ue').replace(/ß/g,'ss').normalize('NFD').replace(/[^a-z0-9]/g,'');
/* Wie viele Tippfehler liegen zwischen zwei Wörtern? Vertauschte Buchstaben zählen als einer. */
function abstand(a,b){
 const z=Array.from({length:a.length+1},(_,i)=>[i]);for(let j=1;j<=b.length;j++)z[0][j]=j;
 for(let i=1;i<=a.length;i++)for(let j=1;j<=b.length;j++){
  z[i][j]=Math.min(z[i-1][j]+1,z[i][j-1]+1,z[i-1][j-1]+(a[i-1]===b[j-1]?0:1));
  if(i>1&&j>1&&a[i-1]===b[j-2]&&a[i-2]===b[j-1])z[i][j]=Math.min(z[i][j],z[i-2][j-2]+1);
 }
 return z[a.length][b.length];
}
/* 1 = genau, .9 = Anfang stimmt, .8 = kommt darin vor, darunter = vertippt, 0 = etwas anderes */
function gleicht(eingabe,name){
 const a=falten(eingabe),b=falten(name);if(!a||!b)return 0;
 if(a===b)return 1;if(b.startsWith(a))return .9;if(a.length>2&&b.includes(a))return .8;
 const erlaubt=b.length<3?0:b.length<5?1:b.length<9?2:3,d=Math.abs(a.length-b.length)>erlaubt?99:abstand(a,b);
 return d<=erlaubt&&d<Math.min(a.length,b.length)?.7-d*.1:0;
}
function suche(eingabe,liste,namen){
 const treffer=liste.map(x=>({x,p:Math.max(0,...namen(x).map(n=>gleicht(eingabe,n)))})).filter(t=>t.p).sort((a,b)=>b.p-a.p);
 if(!treffer.length)return {treffer:null,alle:[]};
 const gleichauf=treffer.filter(t=>t.p===treffer[0].p).map(t=>t.x);
 return {treffer:gleichauf.length===1?gleichauf[0]:null,genau:treffer[0].p===1,mehrere:gleichauf.length>1?gleichauf:null,alle:treffer.map(t=>t.x)};
}

const EINHEITEN=[[/^(s|sec|sek|sekunden?)$/,1],[/^(m|min|mins|minuten?)$/,60],[/^(h|std|stunden?|hours?)$/,3600],[/^(d|t|tage?n?|days?)$/,86400],[/^(w|wochen?|weeks?)$/,604800]];
const einheit=w=>EINHEITEN.find(([r])=>r.test(String(w||'').toLowerCase().replace(/\.$/,'')))?.[1]||0;
const ZAHLWORT={zwei:2,zwo:2,drei:3,vier:4,fuenf:5,sechs:6,sieben:7,acht:8,neun:9,zehn:10,zwoelf:12,fuenfzehn:15,zwanzig:20,dreissig:30,vierzig:40,fuenfundvierzig:45,fuenfzig:50,sechzig:60};
/* „10m“, „10 min“, „2 Stunden“, „eine Stunde“, „zehn Minuten“, „für 5 min“, „bis 22 Uhr“, „heute“. Eine Zahl allein sind Minuten. */
function dauer(worte,jetzt=new Date()){
 let w=String(worte[0]||'').toLowerCase().replace(',','.');
 if(/^(für|fuer)$/.test(w)){const d=dauer(worte.slice(1),jetzt);return d&&{...d,worte:d.worte+1};}
 if(w==='bis'){
  const m=String(worte[1]||'').match(/^(\d{1,2})(?:[:.](\d{2}))?(uhr)?$/i),uhr=/^uhr$/i.test(worte[2]||'');if(!m||Number(m[1])>24||Number(m[2]||0)>59||!m[2]&&!m[3]&&!uhr)return null;
  const ende=new Date(jetzt);ende.setHours(Number(m[1]),Number(m[2]||0),0,0);if(ende<=jetzt)ende.setDate(ende.getDate()+1);
  return {sekunden:Math.max(60,Math.round((ende-jetzt)/1000)),worte:uhr?3:2};
 }
 if(/^ein(e|er)?$/.test(w)&&/^halbe?n?$/i.test(worte[1]||'')&&einheit(worte[2])===3600)return {sekunden:1800,worte:3};
 if(/^(anderthalb|eineinhalb)$/.test(w)&&einheit(worte[1])===3600)return {sekunden:5400,worte:2};
 if(ZAHLWORT[falten(w)]&&(einheit(worte[1])||worte.length===1))w=String(ZAHLWORT[falten(w)]);
 if(w==='heute'){const ende=new Date(jetzt);ende.setHours(24,0,0,0);return {sekunden:Math.max(60,Math.round((ende-jetzt)/1000)),worte:1,heute:true};}
 if(/^halbe?n?$/.test(w)&&einheit(worte[1])===3600)return {sekunden:1800,worte:2};
 if(/^ein(e|en)?$/.test(w)&&einheit(worte[1]))return {sekunden:einheit(worte[1]),worte:2};
 const m=w.match(/^(\d+(?:\.\d+)?)([a-z]*)\.?$/);if(!m)return null;
 let mal=60,n=1;
 if(m[2]){mal=einheit(m[2]);if(!mal)return null;}else if(einheit(worte[1])){mal=einheit(worte[1]);n=2;}
 const sekunden=Math.round(Number(m[1])*mal);return sekunden>0?{sekunden:Math.min(sekunden,30*86400),worte:n}:null;
}
function dauerText(sekunden){
 const s=Math.max(1,Math.round(sekunden)),teile=[];
 for(const [n,eins,viele] of [[86400,'Tag','Tage'],[3600,'Stunde','Stunden'],[60,'Minute','Minuten'],[1,'Sekunde','Sekunden']]){
  const rest=s-teile.reduce((x,t)=>x+t[0],0),k=Math.floor(rest/n);if(k&&teile.length<2&&(n>1||s<120))teile.push([k*n,`${k} ${k===1?eins:viele}`]);
 }
 return teile.map(t=>t[1]).join(' ');
}
/* Restzeit als Uhr: 9:59, 1:02:03. Ab zwei Tagen reicht „2 Tage 3 Std.“ */
function restUhr(sekunden){
 const s=Math.max(0,Math.ceil(sekunden)),zwei=n=>String(n).padStart(2,'0'),h=Math.floor(s/3600);
 if(s>=172800)return `${Math.floor(s/86400)} Tage ${Math.floor(s%86400/3600)} Std.`;
 return h?`${h}:${zwei(Math.floor(s%3600/60))}:${zwei(s%60)}`:`${Math.floor(s/60)}:${zwei(s%60)}`;
}
function vorText(sekunden){
 const s=Math.max(0,sekunden);if(s<4)return 'gerade eben';if(s<60)return `vor ${Math.floor(s)} Sek.`;if(s<3600)return `vor ${Math.floor(s/60)} Min.`;
 if(s<86400)return `vor ${Math.floor(s/3600)} Std.`;const d=Math.floor(s/86400);return d===1?'gestern':`vor ${d} Tagen`;
}

/* Rechtepakete für „Rechte auf Zeit“. Welche Rechte dazugehören, sagt der Rechtekatalog vom Server. */
const PAKETE=[
 {id:'moderator',name:'Moderator',namen:['mod','moderation','moderator'],satz:'Pausen geben, sperren und wieder reinlassen.',nimmt:r=>/^moderate\.|^social\.(pause|bann|entbannen|moderate)\b/.test(r)||['view.overview','view.members','view.logs.moderation','social.view','social.view.chat','social.view.verlauf'].includes(r)},
 {id:'live-chat',name:'Live-Chat',namen:['chat','social','livechat','befehle'],satz:'Befehle, Links, Gewinnspiele und Schutz im Live-Chat.',nimmt:r=>r.startsWith('social.')&&!/^social\.(connect|verbinden|trennen|zugang)\b/.test(r)},
 {id:'discord',name:'Discord',namen:['dc','server'],satz:'Alles, was auf dem Discord-Server geht.',nimmt:r=>/^(view|edit|manage|run|send|moderate)\./.test(r)},
 {id:'alles',name:'Fast alles',namen:['alles','all','op','fast'],satz:'Alles, außer Konten verbinden und Zugänge verwalten.',nimmt:r=>!/^users\.|^social\.(connect|verbinden|trennen|zugang)\b/.test(r)}
];

/* Die Befehle. teile = was der Reihe nach kommt; ein ? heißt: darf fehlen. */
const BEFEHLE=[
 {id:'timeout',namen:['timeout','to','auszeit','pause','mute'],teile:['person','dauer?','text?'],muster:'NAME 10m Grund',satz:'Kann so lange nichts machen.'},
 {id:'untimeout',namen:['untimeout','unmute','timeoutende','pauseende'],teile:['person'],muster:'NAME',satz:'Timeout sofort beenden.'},
 {id:'freeze',namen:['freeze','einfrieren','frieren','eis'],teile:['person'],muster:'NAME',satz:'Darf schauen, aber nichts ändern.'},
 {id:'unfreeze',namen:['unfreeze','auftauen','tauen'],teile:['person'],muster:'NAME',satz:'Darf wieder ändern.'},
 {id:'kick',namen:['kick','abmelden','rauswerfen','raus','logout'],teile:['person'],muster:'NAME',satz:'Auf allen Geräten abmelden.',gefahr:true},
 {id:'ban',namen:['ban','bann','bannen','sperren'],teile:['person'],muster:'NAME',satz:'Kommt nicht mehr rein.',gefahr:true},
 {id:'unban',namen:['unban','entbannen','entsperren'],teile:['person'],muster:'NAME',satz:'Darf wieder rein.'},
 {id:'watch',namen:['watch','zuschauen','schauen','beobachten','spectate'],teile:['person'],muster:'NAME',satz:'Live zuschauen.'},
 {id:'als',namen:['als','ansehen','view'],teile:['person'],muster:'NAME',satz:'Die Website mit diesen Rechten ansehen.'},
 {id:'tp',namen:['tp','holen','hol','teleport','bring'],teile:['person','seite'],muster:'NAME SEITE',satz:'Auf eine Seite holen.'},
 {id:'say',namen:['say','sagen','sag','nachricht','msg','tell','schreib'],teile:['person','text'],muster:'NAME TEXT',satz:'Nachricht auf den Bildschirm.'},
 {id:'ask',namen:['ask','fragen','erstfragen','zustimmung'],teile:['person','schalter?'],muster:'NAME an',satz:'Änderungen warten auf dein Ja.'},
 {id:'undo',namen:['undo','rückgängig','zurück','zurücknehmen'],teile:['person','anzahl?'],muster:'NAME 3',satz:'Die letzten Änderungen zurücknehmen.',gefahr:true},
 {id:'op',namen:['op','rechte','gib','geben'],teile:['person','paket','dauer?'],muster:'NAME PAKET 1h',satz:'Rechte auf Zeit geben.'},
 {id:'deop',namen:['deop','wegnehmen','entziehen'],teile:['person'],muster:'NAME',satz:'Rechte auf Zeit wegnehmen.'},
 {id:'lock',namen:['lock','abschließen','schloss','zusperren'],teile:['ziel'],muster:'WAS',satz:'Etwas für alle anderen abschließen.'},
 {id:'unlock',namen:['unlock','aufschließen','aufsperren'],teile:['schloss'],muster:'WAS',satz:'Wieder aufschließen.'},
 {id:'save',namen:['save','speichern','sichern','speicherpunkt'],teile:['text?'],muster:'Name',satz:'Speicherpunkt machen.'},
 {id:'load',namen:['load','laden','wiederherstellen'],teile:['punkt'],muster:'SPEICHERPUNKT',satz:'Einen Speicherpunkt laden.',gefahr:true},
 {id:'stop',namen:['stop','stopp','notaus','ruhe','aus'],teile:[],muster:'',satz:'Not-Aus: Alle Chat-Bots sind still.',gefahr:true},
 {id:'start',namen:['start','an','notausende','anmachen'],teile:[],muster:'',satz:'Not-Aus beenden.'},
 {id:'online',namen:['online','wer','liste','list','who'],teile:[],muster:'',satz:'Wer ist gerade da?'},
 {id:'help',namen:['help','hilfe','?'],teile:['befehl?'],muster:'',satz:'Alle Befehle zeigen.'}
];
const FRAGE={person:'Wen meinst du?',seite:'Auf welche Seite?',text:'Was soll dastehen?',paket:'Welche Rechte?',ziel:'Was soll zu?',schloss:'Was soll wieder auf?',punkt:'Welcher Speicherpunkt?'};
const personNamen=p=>[p.benutzer,p.name,...(String(p.name).includes(' ')?String(p.name).split(/\s+/):[])].filter(Boolean);
const seitenNamen=s=>[s.key,s.label,`${s.bereich} ${s.label}`,`${s.label} ${s.bereich}`,...(s.auch||[])];
const zielNamen=z=>[z.name,`${z.art} ${z.name}`,z.wert,z.text||'',z.auch||''].filter(Boolean);
const punktNamen=p=>[p.name,p.kurz||''].filter(Boolean);
const paketNamen=p=>[p.id,p.name,...p.namen];

/* Liest eine Zeile. k = {personen, seiten, ziele, schloesser, punkte, jetzt, hier}. Es wird nie etwas ausgeführt. */
function deuten(zeile,k={}){
 const personen=k.personen||[],roh=String(zeile||''),schraeg=/^\s*\//.test(roh),rein=roh.replace(/^\s*\/+\s*/,'');
 const worte=rein.trim()?rein.trim().split(/\s+/):[],offen=!worte.length||/\s$/.test(rein);
 const r={befehl:null,werte:{},bereit:false,gefahr:false,geraten:false,fehler:'',fehlt:'',vorschau:'',vorschlaege:[],muster:''};
 const vorschlag=(teile,zeigt,satz)=>({zeile:'/'+teile.join(' '),zeigt,satz});
 const erstes=worte[0]||'',genau=BEFEHLE.find(b=>b.namen.some(n=>erstes==='?'?n==='?':falten(n)===falten(erstes)&&falten(erstes)));
 const alsBefehle=(eingabe)=>{
  if(!eingabe)return BEFEHLE;
  const wert=b=>Math.max(...b.namen.map((n,i)=>gleicht(eingabe,n)-(i?.05:0)));
  return BEFEHLE.map(b=>[b,wert(b)]).filter(([,w])=>w>0).sort((a,b)=>b[1]-a[1]).map(([b])=>b);
 };
 const mitBefehl=b=>vorschlag([b.id,...(b.teile.length?['']:[])],`/${b.id}${b.muster?' '+b.muster:''}`,b.satz);
 if(!worte.length){r.vorschlaege=alsBefehle('').map(mitBefehl);return r;}
 // Ohne / ist es wie in Minecraft eine Nachricht, außer das erste Wort ist genau ein Befehl. „aus dem Haus“ ist keiner.
 if(!schraeg&&(!genau||!genau.teile.length&&worte.length>1)){
  if(worte.length===1&&!offen)r.vorschlaege=alsBefehle(erstes).slice(0,6).map(mitBefehl);
  let person=null,text=worte;const erster=suche(erstes,personen,personNamen);
  if(erster.treffer&&erster.genau&&worte.length>1){person=erster.treffer;text=worte.slice(1);}else if(personen.length===1)person=personen[0];
  r.befehl='say';if(!person){r.fehler=personen.length?'An wen? Schreib zuerst den Namen.':'Hier ist noch niemand außer dir.';return r;}
  r.werte={person,text:text.join(' ')};r.bereit=true;r.vorschau=satzVor('say',r.werte,k);return r;
 }
 let b=genau;
 if(!b){const liste=alsBefehle(erstes);r.vorschlaege=worte.length===1&&!offen?liste.map(mitBefehl):[];
  const erstesB=liste[0],klar=erstesB&&(liste.length===1||Math.max(...erstesB.namen.map(n=>gleicht(erstes,n)))>Math.max(...liste[1].namen.map(n=>gleicht(erstes,n))));
  if(!klar){r.fehler=liste.length?'':`Den Befehl „/${erstes}“ gibt es nicht. /help zeigt dir alle.`;return r;}
  b=erstesB;r.geraten=true;}
 else if(worte.length===1&&!offen)r.vorschlaege=[mitBefehl(b),...alsBefehle(erstes).filter(x=>x!==b).map(mitBefehl)];
 r.befehl=b.id;r.gefahr=!!b.gefahr;r.muster=b.muster;
 // Teil für Teil. aktiv = der Teil, in dem gerade geschrieben wird.
 let i=1,aktiv=null,ab=worte.length;const n=()=>worte.length-i,w=r.werte;
 for(const teil of b.teile){
  const art=teil.replace('?',''),darfFehlen=teil.endsWith('?'),start=i;
  if(art==='person'){
   let p=null;
   // „timeout für freund“, „nachricht an freund“: Das kleine Wort davor gehört nicht zum Namen.
   if(n()>1&&/^(für|fuer|an|von|dem|den|der|die)$/i.test(worte[i])&&!personen.some(x=>personNamen(x).some(y=>falten(y)===falten(worte[i])))&&suche(worte[i+1],personen,personNamen).alle.length)i++;
   for(let l=Math.min(4,n());l>1&&!p;l--){p=personen.find(x=>falten(x.name)===falten(worte.slice(i,i+l).join(' ')))||null;if(p)i+=l;}
   if(!p){
    const s=n()?suche(worte[i],personen,personNamen):{},rest=worte.slice(i);
    if(s.treffer){p=s.treffer;i++;if(!s.genau)r.geraten=true;}
    else if(s.mehrere)r.fehler=`Wen meinst du: ${s.mehrere.map(x=>x.name).join(' oder ')}?`;
    // Gibt es nur eine Person, darf der Name fehlen.
    else if(personen.length===1&&(!rest.length||b.id==='say'||dauer(rest)||/^(\d+|an|aus)$/.test(rest[0])||passtSpaeter(b,rest,k))){p=personen[0];r.geraten=true;}
    else if(!personen.length)r.fehler='Hier ist noch niemand außer dir.';
    else if(rest.length)r.fehler=`„${rest[0]}“ kenne ich nicht.`;else r.fehlt='person';
   }
   w.person=p;
  }else if(art==='dauer'){
   const d=n()?dauer(worte.slice(i),k.jetzt):null;if(d){w.sekunden=d.sekunden;w.heute=!!d.heute;i+=d.worte;}else w.sekunden=b.id==='op'?3600:600;
  }else if(art==='text'){
   w.text=worte.slice(i).join(' ');i=worte.length;if(!w.text&&!darfFehlen&&!r.fehlt)r.fehlt='text';
  }else if(art==='anzahl'){
   if(/^\d+$/.test(worte[i]||'')){w.anzahl=Math.min(200,Math.max(1,Number(worte[i])));i++;}else{w.anzahl=1;if(n())r.fehler=`„${worte[i]}“ ist keine Zahl.`;}
  }else if(art==='schalter'){
   const t=falten(worte[i]);if(/^(aus|off|nein|weg)$/.test(t)){w.an=false;i++;}else if(/^(an|on|ja|ein)$/.test(t)){w.an=true;i++;}else w.an=!w.person?.zustimmung;
  }else if(art==='befehl'){
   if(n()){w.befehl=alsBefehle(worte[i])[0]||null;i=worte.length;}
  }else{
   const [liste,namen]={seite:[k.seiten||[],seitenNamen],paket:[PAKETE,paketNamen],ziel:[k.ziele||[],zielNamen],schloss:[k.schloesser||[],zielNamen],punkt:[k.punkte||[],punktNamen]}[art];
   if(!n()){if(art==='schloss'&&liste.length===1)w.schloss=liste[0];else if(art==='punkt'&&liste.length)w.punkt=liste[0];else if(!r.fehlt)r.fehlt=art;
    if(art==='schloss'&&!liste.length){r.fehlt='';r.fehler='Gerade ist nichts abgeschlossen.';}if(art==='punkt'&&!liste.length){r.fehlt='';r.fehler='Es gibt noch keinen Speicherpunkt.';}}
   else{
    const bis=art==='paket'?i+1:worte.length,s=suche(worte.slice(i,bis).join(' '),liste,namen);let t=s.treffer;
    if(!t&&s.mehrere)t=art==='seite'?s.mehrere.find(x=>x.bereichId===k.hier)||s.mehrere.find(x=>x.bereichId==='social')||s.mehrere[0]:null;
    if(!t&&s.mehrere)r.fehler=r.fehler||`Was meinst du: ${s.mehrere.slice(0,3).map(x=>x.text||x.name).join(' oder ')}?`;
    else if(!t)r.fehler=r.fehler||`„${worte.slice(i,bis).join(' ')}“ kenne ich nicht.`;
    else if(!s.genau)r.geraten=true;
    if(t)w[art]=t;i=bis;
   }
  }
  // Der letzte Teil, der schon ein Wort hat (oder der erste leere), bekommt die Vorschläge.
  if(offen?start===worte.length&&aktiv===null:start<worte.length){aktiv=art;ab=start;}
 }
 if(aktiv&&!(worte.length===1&&!offen)){
  const wort=worte.slice(ab).join(' '),davor=[b.id,...worte.slice(1,ab)],mit=(liste,namen,zeile)=>(wort?suche(wort,liste,namen).alle:liste).slice(0,30).map(zeile);
  r.vorschlaege=aktiv==='person'?mit([...personen].sort((x,y)=>y.online-x.online),personNamen,p=>vorschlag([...davor,p.benutzer,...(b.teile.length>1?['']:[])],p.benutzer,`${p.name}${p.online?', ist da':''}`))
   :aktiv==='dauer'?['5m','10m','1h','1d'].filter(d=>d.startsWith(wort)).map(d=>vorschlag([...davor,d,...(b.teile.at(-1)==='text?'?['']:[])],d,dauerText(dauer([d]).sekunden)))
   :aktiv==='seite'?mit(k.seiten||[],seitenNamen,s=>vorschlag([...davor,s.key],s.key,`${s.label} (${s.bereich})`))
   :aktiv==='paket'?mit(PAKETE,paketNamen,p=>vorschlag([...davor,p.id,''],p.id,p.satz))
   :aktiv==='ziel'?mit(k.ziele||[],zielNamen,z=>vorschlag([...davor,z.wert],z.wert,z.text||z.name))
   :aktiv==='schloss'?mit(k.schloesser||[],zielNamen,z=>vorschlag([...davor,z.wert],z.wert,z.text||z.name))
   :aktiv==='punkt'?mit(k.punkte||[],punktNamen,p=>vorschlag([...davor,p.name],p.name,p.wann||''))
   :aktiv==='schalter'?['an','aus'].filter(x=>x.startsWith(wort)).map(x=>vorschlag([...davor,x],x,x==='an'?'Änderungen warten auf dich.':'Änderungen gelten sofort.'))
   :aktiv==='befehl'?BEFEHLE.filter(x=>!wort||gleicht(wort,x.id)).map(x=>vorschlag([...davor,x.id],x.id,x.satz)):[];
 }
 if(r.fehlt&&!r.fehler)r.vorschau=FRAGE[r.fehlt]||'';
 r.bereit=!r.fehler&&!r.fehlt;if(r.bereit)r.vorschau=satzVor(b.id,w,k);
 return r;
}
function passtSpaeter(b,rest,k){
 const art=b.teile[1]?.replace('?','');if(art==='seite')return !!suche(rest.join(' '),k.seiten||[],seitenNamen).alle.length;if(art==='paket')return !!suche(rest[0],PAKETE,paketNamen).alle.length;return false;
}
/* Ein Satz, der sagt, was gleich passiert. Steht in der Zeile, bevor man Enter drückt. */
function satzVor(id,w,k={}){
 const wer=w.person?.name||'',lang=w.sekunden?(w.heute?'bis heute um Mitternacht':dauerText(w.sekunden)):'';
 switch(id){
  case 'timeout':return `Timeout für ${wer}: ${lang}.${w.text?` Grund: „${w.text}“`:''}`;
  case 'untimeout':return `${wer} darf sofort wieder.`;
  case 'freeze':return `${wer} darf nur noch schauen.`;
  case 'unfreeze':return `${wer} darf wieder ändern.`;
  case 'kick':return `${wer} wird auf allen Geräten abgemeldet.`;
  case 'ban':return `${wer} kommt nicht mehr rein, bis du entsperrst.`;
  case 'unban':return `${wer} darf sich wieder anmelden.`;
  case 'watch':return `Du schaust ${wer} live zu.`;
  case 'als':return `Du siehst die Website mit den Rechten von ${wer}.`;
  case 'tp':return `Holt ${wer} auf „${w.seite?.label}“ (${w.seite?.bereich}).`;
  case 'say':return `Nachricht an ${wer}: „${w.text}“`;
  case 'ask':return w.an?`Änderungen von ${wer} warten ab jetzt auf dein Ja.`:`Änderungen von ${wer} gelten wieder sofort.`;
  case 'undo':return w.anzahl>1?`Nimmt die letzten ${w.anzahl} Änderungen von ${wer} zurück.`:`Nimmt die letzte Änderung von ${wer} zurück.`;
  case 'op':return `${wer} bekommt „${w.paket?.name}“, ${w.heute?lang:'für '+lang}.`;
  case 'deop':return `Nimmt ${wer} alle Rechte auf Zeit weg.`;
  case 'lock':return `Schließt ab: ${w.ziel?.text||w.ziel?.name}. Dann änderst nur du es.`;
  case 'unlock':return `Schließt auf: ${w.schloss?.text||w.schloss?.name}.`;
  case 'save':return w.text?`Macht den Speicherpunkt „${w.text}“.`:'Macht jetzt einen Speicherpunkt.';
  case 'load':return `Lädt „${w.punkt?.name}“. Vorher wird der jetzige Stand gesichert.`;
  case 'stop':return 'Alle Chat-Bots sind sofort still.';
  case 'start':return 'Die Chat-Bots dürfen wieder schreiben.';
  case 'online':return 'Zeigt, wer gerade da ist.';
  case 'help':return w.befehl?`Erklärt /${w.befehl.id}.`:'Zeigt alle Befehle.';
 }
 return '';
}

/* Macht aus der Antwort von GET /api/operator (siehe operator_api.py) den Stand, mit dem diese Datei arbeitet. */
const liste=x=>Array.isArray(x)?x:[];
function ordnen(roh={}){
 const personen=liste(roh.personen).map(p=>{
  const s=p.status||{},zu=p.aktiv===false,klicks=liste(p.klicks).map(ereignisOrdnen);
  return {id:String(p.id),name:p.name||p.username||'Ohne Namen',benutzer:p.username||falten(p.name),online:!!p.online&&!zu,
   seite:p.seite||'',titel:p.titel||'',seit:Number(p.seit)||0,zuletzt:Number(p.zuletzt)||0,geraet:p.geraet||'',geraete:Number(p.geraete)||0,sichtbar:p.sichtbar!==false,schreibt:p.schreibt||'',ungespeichert:!!p.ungespeichert,
   klicks,klick:klicks.find(k=>k.art==='klick')||null,rundgang:/ · Rundgang$/.test(p.titel||''),bot:/ · (Jarvis|Ultron)( · Rundgang)?$/.exec(p.titel||'')?.[1].toLowerCase()||'',
   post:liste(p.post).map(x=>({id:x.id,art:x.art||'nachricht',text:x.text||'',zeit:Number(x.zeit)||0,gelesen:Number(x.gelesen)||0})),aenderung:p.letzte_aenderung?aenderungOrdnen(p.letzte_aenderung):null,
   art:zu?'gesperrt':s.art||'frei',bis:Number(s.bis)||0,grund:s.grund||'',zustimmung:!!s.zustimmung,zugeschaut:!!p.zugeschaut,offen:Number(p.offen)||0,
   rechte:liste(p.rechte_zeit).map(r=>({id:r.id,name:r.name||'Rechte',bis:Number(r.bis)||0}))};
 }).sort((a,b)=>b.online-a.online||b.zuletzt-a.zuletzt||a.name.localeCompare(b.name,'de'));
 const {notaus={},nur_ich={}}=roh.schalter||{};
 // Wer etwas im Live-Chat ändert, hat hier kein Konto. Alle zusammen sind eine Gruppe. Ein älterer Server kennt sie nicht.
 const imChat=roh.chat?.id?{id:String(roh.chat.id),name:roh.chat.name||'Im Chat',aenderung:roh.chat.letzte_aenderung?aenderungOrdnen(roh.chat.letzte_aenderung):null}:null;
 return {imChat,zeit:Number(roh.zeit)||0,personen,anfragen:liste(roh.anfragen).map(aenderungOrdnen),schloesser:liste(roh.schloesser).map(schlossOrdnen),
  notaus:!!notaus.an,notausSeit:Number(notaus.seit)||0,nurIch:!!nur_ich.an,nurIchSeit:Number(nur_ich.seit)||0,
  punkte:liste(roh.speicherpunkte).map(p=>({id:p.id,name:p.name||'Speicherpunkt',zeit:Number(p.zeit)||0,art:p.art||'hand',anzahl:p.anzahl||{}})).sort((a,b)=>b.zeit-a.zeit)};
}
/* Drei Regeln heißen auf der Seite „Schutz“ anders als beim Server. Gemeint ist, was man dort liest (FILTER in social.js). */
const SCHUTZNAME={gross:'Alles in Großbuchstaben',wiederholung:'Immer dieselbe Nachricht',laenge:'Sehr lange Nachrichten'};
const SCHLOSSWORT={seite:n=>`Seite „${n}“`,befehl:n=>`Befehl ${n}`,link:n=>`Link „${n}“`,automatisch:n=>`Automatische Nachricht „${n}“`,schutz:n=>`Schutz „${n}“`};
function schlossOrdnen(s){const n=s.was==='schutz'&&SCHUTZNAME[s.ziel]||s.name||String(s.ziel??'');return {id:s.id,was:s.was||'seite',ziel:String(s.ziel??''),name:n,text:(SCHLOSSWORT[s.was]||(x=>x))(n),grund:s.grund||'',zeit:Number(s.zeit)||0,art:s.was||'seite',wert:`${s.was}:${falten(n)}`};}
/* Eine Änderung oder eine Anfrage. text geht hinter dem Namen weiter: „hat die Antwort von !discord geändert“. */
const alsText=x=>x===null||x===undefined||x===''?'':typeof x==='boolean'?(x?'an':'aus'):Array.isArray(x)?x.map(alsText).join(', '):typeof x==='object'?Object.values(x).map(alsText).filter(Boolean).join(', '):String(x);
/* „den Schutz „Links“ geändert: Links“ sagt zweimal dasselbe. */
const einmal=t=>String(t||'').replace(/(„([^“]+)“[^„]*): \2$/,'$1');
function aenderungOrdnen(a){
 const r=a.rueckgaengig||{};
 return {id:a.id,person:String(a.person?.id??''),name:a.person?.name||'',betrifft:a.betrifft?.name||'',zeit:Number(a.zeit)||0,art:a.art||'',text:einmal(a.text)||'hat etwas geändert',stelle:a.schloss?.ziel?{was:a.schloss.was,ziel:String(a.schloss.ziel)}:null,
  // Bei etwas Gelöschtem ist nachher alles leer, bei etwas Neuem vorher. Das muss niemand lesen.
  vorgang:a.vorgang||'',felder:liste(a.felder).map(f=>({name:f.name||'',vorher:a.vorgang==='neu'?'':alsText(f.vorher),nachher:a.vorgang==='geloescht'?'':alsText(f.nachher),dazu:liste(f.dazu).map(alsText),weg:liste(f.weg).map(alsText)})),
  geht:!!r.moeglich,grund:r.grund||'',hinweis:r.hinweis||'',zurueck:Number(r.zeit)||0,status:a.status||'fertig',zugestimmt:!!a.zugestimmt};
}
function ereignisOrdnen(e){return {nr:Number(e.id)||0,art:e.art||'klick',text:e.text||'',ziel:e.ziel||'',seite:e.seite||'',zeit:Number(e.zeit)||0};}

/* Wer auf „Befehle“ drückt, landet auf „Befehle“. Eine Zeile davon reicht. */
function ohneDoppelte(l){
 let zuletzt='';
 return [...l].sort((a,b)=>a.zeit-b.zeit||a.nr-b.nr).filter(e=>{
  if(e.art==='seite'){const neu=e.seite!==zuletzt;zuletzt=e.seite;return neu;}
  return !l.some(s=>s.art==='seite'&&Math.abs(s.zeit-e.zeit)<4&&s.ort&&falten(e.text)&&falten(s.ort).includes(falten(e.text)));
 });
}
/* Dasselbe, wenn ein Speicherpunkt geladen wurde. */
const geladenBrief=name=>`Geladen: ${String(name||'Speicherpunkt').slice(0,80)}`;
/* Was die Person liest, wenn etwas zurückgenommen wurde: „Du hast den Befehl !würfel gelöscht.“ operator-live.js erkennt den Anfang. */
function zurueckBrief(eintraege){
 const erster=eintraege[0],n=eintraege.length-1;if(!erster)return '';
 return `Zurückgenommen: ${/^hat /.test(erster.text)?`Du ${erster.text.replace(/^hat /,'hast ')}`:erster.text}.${n?` Und noch ${n===1?'eine Sache':`${n} Sachen`}.`:''}`;
}
/* Manches lässt sich nicht zurücknehmen (Feld „uebrig“ vom Server). Dann steht da, wie viele, welche und warum.
   zeilen ist für die Frage vorher, satz für die Meldung danach. */
const gross=t=>t?t[0].toUpperCase()+t.slice(1):'';
const punktDran=t=>/[.!?…]$/.test(t)?t:t+'.';
function bleibt(uebrig,name='',{mehrZeilen=5}={}){
 const l=[...new Map(liste(uebrig).map(x=>[x.id,x])).values()].map(x=>{const t=String(x.text||'hat etwas geändert');return {text:einmal(name&&t.startsWith(name+' ')?t.slice(name.length+1):t),grund:x.grund||'Das lässt sich nicht zurücknehmen.'};}),n=l.length;
 if(!n)return {anzahl:0,zeilen:'',satz:''};
 const gleich=l.every(x=>x.grund===l[0].grund),kopf=n===1?'Eine Änderung geht nicht zurück':`${n} Änderungen gehen nicht zurück`,zeigt=(x,mitGrund)=>punktDran(gross(x.text))+(mitGrund?' '+punktDran(x.grund):''),grund=gleich?`Der Grund: ${punktDran(l[0].grund)}`:'';
 return {anzahl:n,zeilen:[kopf+':',...l.slice(0,mehrZeilen).map(x=>'• '+(gleich?gross(x.text):zeigt(x,true))),n>mehrZeilen?`und ${n-mehrZeilen} mehr`:'',grund].filter(Boolean).join('\n'),
  satz:[kopf+':',...l.slice(0,2).map(x=>zeigt(x,!gleich)),n>2?`Und noch ${n===3?'eine':n-2}.`:'',grund].filter(Boolean).join(' ')};
}
/* Wer hat zwei oder mehr Änderungen, die auf ein Ja warten? */
function stapel(anfragen){const m=new Map();for(const a of anfragen){if(!m.has(a.person))m.set(a.person,{person:a.person,name:a.name||'dieser Person',liste:[]});m.get(a.person).liste.push(a);}return [...m.values()].filter(s=>s.liste.length>1);}
const kern={falten,abstand,gleicht,dauer,dauerText,restUhr,vorText,deuten,satzVor,BEFEHLE,PAKETE,ordnen,aenderungOrdnen,ereignisOrdnen,ohneDoppelte,zurueckBrief,geladenBrief,bleibt,stapel};
if(typeof module!=='undefined'&&module.exports){module.exports=kern;return;}

/* ================= 2. Stand vom Server ================= */
const ICON={
 krone:'<path d="m3 8 4.500 4L12 5l4.500 7L21 8l-2 11H5z"/><path d="M5 19h14"/>',
 auge:'<path d="M2.500 12S6 5.500 12 5.500 21.500 12 21.500 12 18 18.500 12 18.500 2.500 12 2.500 12z"/><circle cx="12" cy="12" r="3"/>',
 uhr:'<circle cx="12" cy="13" r="8"/><path d="M12 9v4l2.500 2M9 2.500h6"/>',
 eis:'<path d="M12 2.500v19M3.800 7.200l16.400 9.600M20.200 7.200 3.800 16.800M9.500 4 12 6.500 14.500 4M9.500 20l2.500-2.500 2.500 2.500M4 10.800l3.400-.900-.900-3.400M20 13.200l-3.400.900.900 3.400M20 10.800l-3.400-.900.900-3.400M4 13.200l3.400.900-.900 3.400"/>',
 nachricht:'<path d="M4 4h16v12H9l-5 4z"/><path d="M8 8.500h8M8 12h5"/>',
 holen:'<path d="M12 3v11m-4.500-4.500L12 14l4.500-4.500"/><path d="M4 14v6h16v-6"/>',
 zurueck:'<path d="M9 14 4 9l5-5"/><path d="M4 9h10a6 6 0 0 1 0 12h-3"/>',
 hand:'<path d="M8 12V5.500a1.500 1.500 0 0 1 3 0V11m0-1V4a1.500 1.500 0 0 1 3 0v7m0-5.500a1.500 1.500 0 0 1 3 0V13m0-3.500a1.500 1.500 0 0 1 3 0V15c0 4-2.500 6.500-6.500 6.500-3.500 0-5-1.500-7-5L4.500 13a1.500 1.500 0 0 1 2.500-1.500L8 13"/>',
 schluessel:'<circle cx="8" cy="15.500" r="4.500"/><path d="m11.500 12.500 8-8.500M16 7.500l3 3M13.500 10l2 2"/>',
 maske:'<circle cx="12" cy="8" r="4"/><path d="M4.500 21a7.500 7.500 0 0 1 15 0M2.500 7V2.500H7M17 2.500h4.500V7"/>',
 tuer:'<path d="M14 4H5v16h9M10 12h11m-4-4 4 4-4 4"/>',
 bann:'<circle cx="12" cy="12" r="9"/><path d="m5.700 5.700 12.600 12.600"/>',
 schloss:'<rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V7.500a4 4 0 0 1 8 0V11M12 15v2"/>',
 offen:'<rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 7.700-1.500M12 15v2"/>',
 disk:'<path d="M4 4h13l3 3v13H4z"/><path d="M8 4v5h7V4M8 20v-6h8v6"/>',
 konsole:'<rect x="2.500" y="4" width="19" height="16" rx="2"/><path d="m6.500 9 3 3-3 3M12.500 15h4.500"/>',
 zeiger:'<path d="m5 3 14 8-6 1.800L10 19z"/><path d="m13 13 5 6"/>',
 seite:'<path d="M5 12h13m-5-5 5 5-5 5"/>',
 stift:'<path d="M12 20h9M16.500 3.500a2.100 2.100 0 0 1 3 3L7 19l-4 1 1-4z"/>',
 finger:'<circle cx="12" cy="12" r="2.500"/><circle cx="12" cy="12" r="7"/><path d="M12 1.500V5M12 19v3.500M1.500 12H5M19 12h3.500"/>',
 zu:'<path d="m6 6 12 12M18 6 6 18"/>',haken:'<path d="m5 12.500 4.500 4.500L19 7.500"/>',hoch:'<path d="m6 15 6-6 6 6"/>',pfeil:'<path d="M4 12h15m-6-6 6 6-6 6"/>'
};
const bild=k=>svgIcon(ICON[k]);
const ruhig=()=>matchMedia('(prefers-reduced-motion:reduce)').matches||document.documentElement.dataset.reducedMotion==='true';
const klein=matchMedia('(max-width:800px),(max-height:520px) and (pointer:coarse)');
const merke={hole(k){try{return JSON.parse(localStorage.getItem('or-'+k));}catch(e){return null;}},setze(k,v){try{localStorage.setItem('or-'+k,JSON.stringify(v));}catch(e){/* Privater Modus */}}};

/* Zeichnen ohne Flackern: Es wird nur angefasst, was sich wirklich geändert hat. Felder, Auswahl und Aufgeklapptes bleiben. */
function setze(el,html){
 if(!el||el.opStand===html)return;el.opStand=html;
 const t=document.createElement('template');t.innerHTML=html;kinder(el,t.content);
}
const schluessel=n=>n.nodeType===1&&n.dataset?.k||'';
function kinder(alt,neu){
 const bekannt=new Map([...alt.children].filter(schluessel).map(c=>[c.dataset.k,c])),bleibt=new Set([...neu.children].map(schluessel).filter(Boolean));
 let a=alt.firstChild;
 for(const n of [...neu.childNodes]){
  while(a&&schluessel(a)&&!bleibt.has(a.dataset.k)){const weg=a;a=a.nextSibling;weg.remove();}
  const k=schluessel(n);let ziel=k?bekannt.get(k):a&&!schluessel(a)&&a.nodeName===n.nodeName?a:null;
  if(ziel&&ziel.nodeName!==n.nodeName)ziel=null;
  if(!ziel){alt.insertBefore(n,a);continue;}
  if(ziel===a)a=a.nextSibling;else alt.insertBefore(ziel,a);
  angleichen(ziel,n);
 }
 while(a){const weg=a;a=a.nextSibling;weg.remove();}
}
function angleichen(alt,neu){
 if(alt.nodeType!==1){if(alt.data!==neu.data)alt.data=neu.data;return;}
 if('fest' in alt.dataset)return;
 for(const x of [...alt.attributes])if(!neu.hasAttribute(x.name)&&x.name!=='open'&&x.name!=='style')alt.removeAttribute(x.name);
 for(const x of [...neu.attributes])if(x.name!=='open'&&alt.getAttribute(x.name)!==x.value)alt.setAttribute(x.name,x.value);
 if(/^(INPUT|TEXTAREA|SELECT)$/.test(alt.nodeName))return;
 kinder(alt,neu);
}

let stand=null,versatz=0,stoerung='',laedt=null,geladen=0,eigenes=null; // eigenes = das Konto des Besitzers, auch während „Ansehen als“
const jetzt=()=>Date.now()/1000+versatz;
const bin=()=>!!(eigenes||currentUser?.is_owner)&&!$('#app').hidden;
const personVon=id=>stand?.personen.find(p=>p.id===String(id))||null;
/* Welche Seite gemeint ist, sagt der Browser der anderen Person. Es zählen nur Seiten, die es hier wirklich gibt. „toString“ ist keine. */
const seiteVon=k=>typeof k==='string'&&Object.hasOwn(pages,k)?pages[k]:null;
const seitenListe=()=>Object.entries(pages).filter(([k,p])=>!p.versteckt&&k!=='operator').map(([key,p])=>({key,label:p.label,bereich:BEREICHE[p.bereich]?.label||'',bereichId:p.bereich}));
/* „Befehle“ gibt es bei Discord und bei Social Media. Darum steht der Bereich dabei. */
const seitenName=p=>{const s=seiteVon(p.seite);return p.seite==='start'?'Startseite':s?s.label+(s.bereich==='allgemein'?'':` (${BEREICHE[s.bereich].label}${p.bot==='ultron'?', Ultron':''})`):p.titel||'einer anderen Seite';};
const beiSeite=p=>p.seite==='start'?'auf der Startseite':`bei ${seitenName(p)}`;
const ganzerName=key=>{const s=seiteVon(key);return s?`„${s.label}“${s.bereich==='allgemein'?'':` (${BEREICHE[s.bereich].label})`}`:'dieser Seite';};

async function laden(frisch=false){
 if(laedt){await laedt;if(!frisch)return;}
 laedt=(async()=>{
  try{
   const roh=await api('/api/operator'),neu=ordnen(roh);if(!bin())return;
   if(neu.zeit)versatz=neu.zeit-Date.now()/1000;
   const vorher=stand;stand=neu;stoerung='';neues(vorher,neu);
  }catch(e){if(e.status!==401)stoerung=e.message;}
 })();
 await laedt;laedt=null;geladen=Date.now();zeichnen();
}
/* Kommt eine Anfrage dazu, sagt eine kurze Meldung Bescheid. */
function neues(alt,neu){
 if(!alt)return;const kannte=new Set(alt.anfragen.map(a=>a.id)),dazu=neu.anfragen.find(a=>!kannte.has(a.id));
 // Wer gerade dieser Person zuschaut, hat die Frage schon neben sich.
 if(dazu&&!(modus?.art==='zuschauen'&&modus.id===dazu.person))toast(`${dazu.name||'Jemand'} ${dazu.text}.${page==='operator'||modus?'':` Drück ${klein.matches?'oben auf die Krone':'links auf den Namen'}, um Ja oder Nein zu sagen.`}`);
}
function zeichnen(){knopfZeichnen();if(schnell&&!schnell.hidden)schnellZeichnen();if(page==='operator'&&$('#or-seite'))seiteZeichnen();if(modus)leisteZeichnen();ticken();}
/* Jede Sekunde: Uhren weiterstellen. Der Text wird nur getauscht, wenn er sich ändert, dann merkt sonst niemand etwas davon. */
function ticken(){
 const n=jetzt();let um=false;
 for(const el of $$('[data-or-bis]')){const rest=Number(el.dataset.orBis)-n;text(el,restUhr(rest));if(rest<=0)um=true;}
 for(const el of $$('[data-or-vor]'))text(el,vorText(n-Number(el.dataset.orVor)));
 for(const el of $$('[data-or-seit]'))text(el,seitText(n-Number(el.dataset.orSeit)));
 for(const el of $$('[data-or-balken]')){const [von,bis]=el.dataset.orBalken.split(' ').map(Number);el.style.setProperty('--voll',Math.max(0,Math.min(1,(bis-n)/Math.max(1,bis-von))).toFixed(3));}
 return um;
}
function text(el,neu){const t=el.firstChild;if(t?.nodeType===3){if(t.data!==neu)t.data=neu;}else el.textContent=neu;}
const uhrBis=ts=>`<span class="or-uhr" data-or-bis="${ts}">${restUhr(ts-jetzt())}</span>`;
const uhrVor=ts=>ts?`<span data-or-vor="${ts}">${vorText(jetzt()-ts)}</span>`:'';
const seitText=s=>{const t=vorText(s);return t==='gerade eben'?'gerade gekommen':'seit '+t.replace(/^vor /,'');};
const uhrSeit=ts=>`<span data-or-seit="${ts}">${seitText(jetzt()-ts)}</span>`;
const wannGenau=ts=>{const d=new Date(ts*1000),h=new Date(),g=new Date(h);g.setDate(h.getDate()-1);const uhr=d.toLocaleTimeString('de-AT',{hour:'2-digit',minute:'2-digit'});return d.toDateString()===h.toDateString()?`heute, ${uhr}`:d.toDateString()===g.toDateString()?`gestern, ${uhr}`:`${d.toLocaleDateString('de-AT',{day:'2-digit',month:'2-digit'})}, ${uhr}`;};
setInterval(()=>{
 if(!bin()){if(stand||modus)aufraeumen();return;}
 if(document.hidden)return;
 const nah=page==='operator'||schnell&&!schnell.hidden||konsoleOffen()||modus,um=ticken();
 if(um&&Date.now()-geladen>1500||Date.now()-geladen>(nah?2800:stand?.personen.some(p=>p.online)?5000:12000))laden();
},1000);
document.addEventListener('visibilitychange',()=>{if(!document.hidden&&bin())laden();});
function aufraeumen(){if(modus)modusAus();stand=null;schnellZu(false);konsoleZu();feeds.clear();aenderungen.clear();verlauf=neuerVerlauf();$$('.or-blatt').forEach(d=>d.close());knopfZeichnen();}

/* Ein kleiner Pixelkopf aus dem Namen. Gleicher Name, gleicher Kopf. */
function kopf(name,klasse=''){
 let h=2166136261;for(const c of falten(name)||'x')h=Math.imul(h^c.charCodeAt(0),16777619)>>>0;
 const zahl=n=>{h=Math.imul(h^(h>>>13),1540483477)>>>0;return h%n;};
 const haut=['#f0c8a0','#e0ac7e','#c68a5e','#8d5a3a'][zahl(4)],haar=['#3b2a1f','#6b4326','#b9752f','#d9b25a','#22252c','#8a3b2c','#5f6b78'][zahl(7)],auge=['#3f6fb5','#3b7d55','#6a4a2c','#6a5aa8'][zahl(4)],mund=['#9a5a48','#7d4436'][zahl(2)];
 const pony=['hhhhhhhh','hhhsshhh','hhsssshh','hssssssh'][zahl(4)],seitlich=zahl(3)?'s':'h',bart=zahl(4)===0?'h':'s';
 const reihen=['hhhhhhhh','hhhhhhhh',pony,seitlich+'ssssss'+seitlich,'swassaws',`sssnnsss`,`s${bart}mmmm${bart}s`,`${bart}${bart}ssss${bart}${bart}`],farbe={h:haar,s:haut,w:'#fff',a:auge,m:mund,n:`color-mix(in srgb,${haut} 82%,#000)`};
 return `<svg class="or-kopf ${klasse}" viewBox="0 0 8 8" shape-rendering="crispEdges" aria-hidden="true">${reihen.map((z,y)=>[...z].map((c,x)=>`<rect x="${x}" y="${y}" width="1.02" height="1.02" style="fill:${farbe[c]}"/>`).join('')).join('')}</svg>`;
}

/* ================= 3. Mächte und kleine Fenster ================= */
/* Schickt eine Aktion ab. Hat sich etwas inzwischen wieder geändert, fragt der Server nach. Dann entscheidet der Besitzer. */
async function sende(art,felder={}){
 const r=art==='rueckgaengig'?await nimmZurueck(felder):await post('/api/operator/aktion',{art,...felder});
 // Wie viel sich geändert hat, steht in der Antwort. War schon alles so, gibt es nichts zu sagen.
 if(art==='laden'&&r.anzahl!==0)geladenBescheid(felder.id);
 if(modus?.art==='zuschauen')modus.neu=true;
 laden(true);return r;
}
/* Erst nachsehen, was es ist, dann genau das zurücknehmen und der Person Bescheid sagen. Was nicht geht, steht in der Frage und danach in der Meldung.
   wer = {name}: Dann wird immer gefragt, und die Änderungen stehen in der Frage (für „Alles zurück“). */
async function nimmZurueck({wer=null,...felder}){
 const art='rueckgaengig',v=await post('/api/operator/aktion',{art,...felder,vorschau:true}),k=liste(v.konflikte),fest=k.filter(x=>x.trotzdem===false),eintraege=liste(v.eintraege),alle=eintraege.map(aenderungOrdnen),n=Number(v.anzahl)||alle.length;
 const name=wer?.name||personVon(felder.person)?.name||alle[0]?.name||'',vonWem=wer?.gruppe?'aus dem Chat':`von ${name}`;
 // Davon geht gar nichts zurück. Dann bringt auch Nachfragen nichts.
 if(fest.length)throw Error(bleibt([...fest,...liste(v.uebrig)],name).satz);
 const rest=bleibt(v.uebrig,name),danach=!k.length?'':k.length===1&&!wer&&k[0].grund?k[0].grund:`${k.length===1?'Eine Sache wurde':`${k.length} Sachen wurden`} danach noch einmal geändert. Auch das ist dann weg.`,anzahl=n===1?'Eine Änderung':`${n} Änderungen`;
 if(wer||rest.anzahl||danach){
  const zeigen=wer||rest.anzahl?[...alle.slice(0,5).map(x=>`• ${gross(wer?.gruppe?`${x.name} ${x.text}`:x.text)}`),n>5?`und ${n-5} mehr`:''].filter(Boolean).join('\n'):'';
  if(!await ask(zeigen?`${anzahl} ${vonWem} zurücknehmen?`:'Kurz nachgefragt',[zeigen,danach,rest.zeilen].filter(Boolean).join('\n\n'),danach?'Trotzdem machen':'Zurücknehmen',danach?'Lieber nicht':'Abbrechen',!!danach))return {abgebrochen:true};
 }
 const r=await post('/api/operator/aktion',{art,...(n>alle.length||alle.length>200?felder:{ids:alle.map(x=>x.id)}),trotzdem:!!k.length}),offen=bleibt([...liste(v.uebrig),...liste(r.uebrig)],name);bescheid(alle);
 const fertig=n===1&&alle[0]?`Zurückgenommen: ${alle[0].name} ${kurz(alle[0].text,70)}.`:`${Number(r.anzahl)||n} Änderungen ${vonWem} zurückgenommen.`;
 return {...r,offen:offen.anzahl,text:[fertig,offen.satz].filter(Boolean).join(' ')};
}
/* Ein langer Satz braucht länger als die üblichen sechs Sekunden. */
function langeMeldung(t){toast(t);clearTimeout(toastTimer);toastTimer=setTimeout(()=>{$('#toast').hidden=true;},Math.max(6000,Math.min(20000,t.length*85)));}
/* Nach dem Laden sieht für alle anderen vieles anders aus. Ihre Seite holt sich dann den neuen Stand (operator-live.js). */
function geladenBescheid(id){
 const text=geladenBrief(stand?.punkte.find(x=>String(x.id)===String(id))?.name);
 for(const p of stand?.personen||[])if(p.art!=='gesperrt')post('/api/operator/aktion',{art:'nachricht',person:p.id,text,von:'besitzer'}).catch(()=>{});
}
/* Wer sucht, warum seine Änderung weg ist, soll es wissen. Was der Besitzer selbst gemacht hat, geht niemanden etwas an. */
function bescheid(eintraege){
 for(const p of stand?.personen||[]){const text=zurueckBrief(eintraege.filter(x=>x.person===p.id));if(text)post('/api/operator/aktion',{art:'nachricht',person:p.id,text,von:'besitzer'}).catch(()=>{});}
}
async function mach(knopf,art,felder,satz){
 if(knopf?.dataset.laeuft)return null;if(knopf){knopf.dataset.laeuft='1';knopf.classList.add('or-laeuft');}
 try{const r=await sende(art,felder);if(r.abgebrochen)return null;const t=/^schloss/.test(art)&&satz||r.text||satz;if(t)(t.length>90?langeMeldung:toast)(t);return r;}
 catch(e){toast(e.message,true);return null;}
 finally{if(knopf){delete knopf.dataset.laeuft;knopf.classList.remove('or-laeuft');}}
}
const zeitraum=(sek,heute)=>heute?'bis heute um Mitternacht':'für '+dauerText(sek);
/* Was jede Macht macht, wenn man sie drückt. p = Person, knopf = der gedrückte Knopf. */
const TATEN={
 zuschauen:p=>zuschauen(p),
 zuschauen_ende:()=>modusAus(),
 timeout:p=>blattTimeout(p),
 timeout_ende:(p,k)=>mach(k,'timeout_ende',{person:p.id},`${p.name} darf wieder.`),
 einfrieren:(p,k)=>mach(k,'einfrieren',{person:p.id},`${p.name} ist eingefroren und darf nur noch schauen.`),
 auftauen:(p,k)=>mach(k,'auftauen',{person:p.id},`${p.name} ist aufgetaut.`),
 nachricht:p=>blattNachricht(p),
 holen:p=>blattHolen(p),
 herholen:(p,k)=>holen(p,page,k),
 zurueck:(p,k)=>mach(k,'rueckgaengig',{person:p.id,anzahl:1},'Die letzte Änderung ist zurückgenommen.').then(r=>{if(r)verlaufLaden();}),
 zustimmung_an:(p,k)=>mach(k,'zustimmung_an',{person:p.id},`Änderungen von ${p.name} warten jetzt auf dein Ja.`),
 zustimmung_aus:(p,k)=>mach(k,'zustimmung_aus',{person:p.id},`Änderungen von ${p.name} gelten wieder sofort.`),
 rechte_zeit:p=>blattRechte(p),
 rechte_zeit_ende:(p,k)=>mach(k,'rechte_zeit_ende',{person:p.id},'Die Rechte auf Zeit sind weg.'),
 ansehen:p=>ansehenAls(p),
 abmelden:async(p,k)=>{if(await ask(`${p.name} abmelden?`,`${p.name} fliegt auf allen Geräten raus und muss sich neu anmelden.${p.ungespeichert?'\nGerade steht dort noch etwas Ungespeichertes. Das ist dann weg.':''}`,'Abmelden'))mach(k,'abmelden',{person:p.id},`${p.name} ist abgemeldet.`);},
 sperren:async(p,k)=>{if(await ask(`${p.name} sperren?`,`${p.name} fliegt raus und kommt nicht mehr rein, bis du entsperrst.`,'Sperren'))mach(k,'sperren',{person:p.id},`${p.name} ist gesperrt.`);},
 entsperren:(p,k)=>mach(k,'entsperren',{person:p.id},`${p.name} darf sich wieder anmelden.`),
 zeigen:p=>zeigen(p),
 schloss:()=>blattSchloss(),
 konsole:()=>konsoleAuf('/'),
 schnell_zu:()=>schnellZu()
};
document.addEventListener('click',e=>{
 const k=e.target.closest('[data-tat]');if(!k||k.disabled||!bin()&&!eigenes)return;e.preventDefault();
 const p=k.dataset.person?personVon(k.dataset.person):null;if(k.dataset.person&&!p){toast('Dieser Zugang ist nicht mehr da.',true);return;}
 // Der Schnellzugriff macht Platz, wenn gleich ein Fenster oder eine andere Ansicht kommt.
 if(schnell?.contains(k)&&/^(zuschauen|ansehen|zeigen|konsole)$/.test(k.dataset.tat))schnellZu(false);
 TATEN[k.dataset.tat]?.(p,k);
});

/* Alle Mächte an einer Stelle: Name, ein kurzer Satz und das Bild. Manche drehen sich um, wenn sie gerade wirken. */
function macht(id,p){
 const da=p.online,m={
 zuschauen:()=>['zuschauen','Zuschauen',da?'Du siehst live, was gedrückt wird.':'Geht, sobald die Person da ist.','auge','blau',!da],
 timeout:()=>p.art==='timeout'?['timeout_ende','Timeout beenden','Darf sofort wieder alles.','uhr','an']:['timeout','Timeout','Kurz raus. Endet von selbst.','uhr','gelb',p.art==='gesperrt'],
 einfrieren:()=>p.art==='eingefroren'?['auftauen','Auftauen','Darf wieder ändern.','eis','an']:['einfrieren','Einfrieren','Darf schauen, aber nichts ändern.','eis','eis',p.art!=='frei'],
 nachricht:()=>['nachricht','Nachricht',da?p.art==='timeout'?'Steht auf dem Pausen-Bild.':'Steht sofort auf dem Bildschirm.':'Steht da, sobald die Person kommt.','nachricht','gruen'],
 holen:()=>['holen','Hierher holen','Bringt die Person auf eine Seite.','holen','lila',!da],
 herholen:()=>['herholen','Hierher holen','Bringt die Person auf diese Seite.','holen','lila',!da],
 zurueck:()=>['zurueck','Letztes rückgängig',p.aenderung?.geht?`${gross(kurz(p.aenderung.text,52))}.`.replace(/…\.$/,'…'):p.aenderung?'Nimmt die Änderung davor zurück.':'Noch nichts geändert.','zurueck','rot',!p.aenderung],
 fragen:()=>p.zustimmung?['zustimmung_aus','Nicht mehr fragen','Änderungen gelten wieder sofort.','hand','an']:['zustimmung_an','Erst fragen','Änderungen warten auf dein Ja.','hand',''],
 rechte:()=>['rechte_zeit','Rechte auf Zeit','Fallen danach von selbst weg.','schluessel',''],
 ansehen:()=>['ansehen','Ansehen als','Du siehst die Website mit diesen Rechten.','maske',''],
 abmelden:()=>['abmelden','Abmelden','Auf allen Geräten raus.','tuer','',p.art==='gesperrt'],
 sperren:()=>p.art==='gesperrt'?['entsperren','Entsperren','Darf sich wieder anmelden.','offen','an']:['sperren','Sperren','Kommt gar nicht mehr rein.','bann','rot'],
 zeigen:()=>['zeigen','Etwas zeigen','Tipp an, was die Person sehen soll.','finger','',!da]
 }[id]();
 const [tat,name,satz,icon,farbe='',aus=false]=m;
 return `<button type="button" class="or-macht ${farbe?'or-'+farbe:''}" data-k="${id}" data-tat="${tat}" data-person="${esc(p.id)}" ${aus?'disabled':''}><span class="or-bild">${bild(icon)}</span><span class="or-macht-text"><strong>${esc(name)}</strong><small>${esc(satz)}</small></span></button>`;
}
const kurz=(t,n)=>{t=String(t||'');return t.length>n?t.slice(0,n-1).trimEnd()+'…':t;};

/* Kleines Fenster. Am Handy kommt es von unten. */
function blatt(titel,satz,inhalt,{klasse='',wer=null}={}){
 $$('.or-blatt').forEach(d=>d.close());
 const d=document.createElement('dialog');d.className='or-blatt '+klasse;d.setAttribute('aria-labelledby','or-blatt-titel');
 d.innerHTML=`<div class="or-blatt-innen"><div class="or-blatt-oben">${wer?kopf(wer.name):''}<h2 id="or-blatt-titel">${esc(titel)}</h2><button type="button" class="icon-button" data-zu aria-label="Schließen" title="Schließen">${bild('zu')}</button></div>${satz?`<p class="or-blatt-satz">${esc(satz)}</p>`:''}${inhalt}</div>`;
 d.addEventListener('click',e=>{if(e.target===d||e.target.closest('[data-zu]'))d.close();});
 d.addEventListener('close',()=>{const t=$('#toast',d);if(t)document.body.append(t);d.remove();});
 for(const art of ['touchstart','touchmove'])d.addEventListener(art,e=>e.stopPropagation(),{passive:true});
 document.body.append(d);d.showModal();if(!klein.matches)$('[data-erst]',d)?.focus();return d;
}
const zeitKnoepfe=zeiten=>`<div class="or-zeiten">${zeiten.map(([s,l])=>`<button type="button" class="or-zeit" data-zeit="${s}"><strong>${l}</strong></button>`).join('')}</div>`;
const eigeneZeit=(knopf)=>`<details class="aufklapp or-eigen"><summary><span class="aufklapp-titel">Andere Zeit</span></summary><form class="aufklapp-inhalt or-reihe" data-eigene-zeit><label class="helfer-weglesen" for="or-zahl">Wie lange?</label><input id="or-zahl" name="zahl" type="number" min="1" max="999" value="30" inputmode="numeric" required><label class="helfer-weglesen" for="or-einheit">Minuten, Stunden oder Tage</label><select id="or-einheit" name="einheit"><option value="60">Minuten</option><option value="3600">Stunden</option><option value="86400">Tage</option></select><button class="primary">${esc(knopf)}</button></form></details>`;
function zeitBinden(d,los){
 d.addEventListener('click',e=>{const k=e.target.closest('[data-zeit]');if(!k)return;const heute=k.dataset.zeit==='heute';los(heute?dauer(['heute']).sekunden:Number(k.dataset.zeit),k,heute);});
 $('[data-eigene-zeit]',d)?.addEventListener('submit',e=>{e.preventDefault();const f=e.target.elements,n=Number(f.zahl.value);if(n>0)los(Math.round(n*Number(f.einheit.value)),e.submitter,false);});
}
/* Vorschläge zum Antippen füllen das Feld. Noch einmal antippen leert es wieder. */
function vorschlaegeBinden(d,feld){d.addEventListener('click',e=>{const k=e.target.closest('[data-satz]');if(!k)return;feld.value=feld.value===k.dataset.satz?'':k.dataset.satz;feld.dispatchEvent(new Event('input'));if(!klein.matches)feld.focus();});
 const an=()=>$$('[data-satz]',d).forEach(k=>k.setAttribute('aria-pressed',String(k.dataset.satz===feld.value)));feld.addEventListener('input',an);an();}

function blattTimeout(p){
 const d=blatt(`Timeout für ${p.name}`,'Drück auf eine Zeit. Dann geht es sofort los.',`${zeitKnoepfe([[300,'5 Minuten'],[600,'10 Minuten'],[3600,'1 Stunde'],[86400,'1 Tag']])}
 <div class="feld or-grund"><label for="or-grund">Grund, wenn du magst</label><input id="or-grund" maxlength="120" placeholder="Steht dann auf dem Bildschirm" autocomplete="off"><div class="or-woerter">${['Kurze Pause','Frag mich bitte erst','Ich räume gerade auf'].map(x=>`<button type="button" data-satz="${x}">${x}</button>`).join('')}</div></div>${eigeneZeit('Timeout geben')}`,{wer:p});
 vorschlaegeBinden(d,$('#or-grund',d));
 zeitBinden(d,async(sekunden,k)=>{const grund=$('#or-grund',d).value.trim();if(await mach(k,'timeout',{person:p.id,sekunden,grund},`${p.name} hat jetzt ${dauerText(sekunden)} Timeout.`))d.close();});
}
function blattNachricht(p){
 const von=merke.hole('von')||'jarvis',ich=(eigenes?.user||currentUser)?.display_name||'Du';
 const d=blatt(`Nachricht an ${p.name}`,p.online?'Sie erscheint sofort auf dem Bildschirm.':'Sie erscheint, sobald die Person wieder da ist.',`<form data-nachricht><div class="feld"><label for="or-text">Deine Nachricht</label><textarea id="or-text" maxlength="300" rows="3" required data-erst></textarea><div class="or-woerter">${['Komm mal bitte in den Discord','Bitte kurz warten','Super gemacht!'].map(x=>`<button type="button" data-satz="${x}">${x}</button>`).join('')}</div></div>
 <fieldset class="or-von"><legend>Wer sagt es?</legend>${[['jarvis','Jarvis'],['ultron','Ultron'],['besitzer',ich]].map(([v,l])=>`<label><input type="radio" name="von" value="${v}" ${v===von?'checked':''}><span>${v==='besitzer'?kopf(ich):`<img src="/static/figuren/${v}-kopf.webp" alt="" width="40" height="40">`}${esc(l)}</span></label>`).join('')}</fieldset><button class="primary or-breit">Schicken</button></form>`,{wer:p});
 const f=$('form',d),t=$('#or-text',d);vorschlaegeBinden(d,t);
 t.onkeydown=e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();f.requestSubmit();}};
 f.onsubmit=async e=>{e.preventDefault();const wert=t.value.replace(/\s+/g,' ').trim();if(!wert)return;const wer=f.elements.von.value;merke.setze('von',wer);if(await mach(e.submitter||$('.primary',f),'nachricht',{person:p.id,text:wert,von:wer},'Die Nachricht ist unterwegs.'))d.close();};
}
function holen(p,seite,k){return mach(k,'holen',{person:p.id,seite},p.ungespeichert?`${p.name} hat gerade etwas Ungespeichertes und wird erst gefragt.`:`${p.name} kommt auf ${ganzerName(seite)}.`);}
function blattHolen(p){
 const s=seitenListe(),d=blatt(`Wohin mit ${p.name}?`,'Drück auf eine Seite. Die Person landet dann dort.',`<div class="or-seitenwahl">${Object.keys(BEREICHE).map(b=>[b,s.filter(x=>x.bereichId===b)]).filter(([,x])=>x.length).map(([b,x])=>`<section><h3>${esc(BEREICHE[b].label)}</h3><div class="or-kacheln">${x.map(z=>`<button type="button" data-seite-key="${esc(z.key)}" ${z.key===p.seite?'disabled':''}>${studioIcon(z.key)}<span>${esc(z.label)}</span></button>`).join('')}</div></section>`).join('')}</div>`,{wer:p,klasse:'or-breitblatt'});
 d.addEventListener('click',async e=>{const k=e.target.closest('[data-seite-key]');if(k&&await holen(p,k.dataset.seiteKey,k))d.close();});
}
/* Die Rechte kommen aus dem Katalog vom Server. Ein Paket ist nur eine Auswahl daraus. */
const katalog=()=>(eigenes?.katalog||permissionCatalog||[]).filter(r=>!/^users\./.test(r.id));
function blattRechte(p){
 const k=katalog(),gruppen=[...new Set(k.map(r=>r.group))];
 const d=blatt(`Rechte auf Zeit für ${p.name}`,'Erst antippen, was erlaubt sein soll. Dann die Zeit.',`<fieldset class="or-pakete"><legend class="helfer-weglesen">Was soll erlaubt sein?</legend>${PAKETE.map((x,i)=>`<label><input type="radio" name="paket" value="${x.id}" ${i?'':'checked'}><span><strong>${esc(x.name)}</strong><small>${esc(x.satz)}</small></span></label>`).join('')}</fieldset>
 ${aufklapp('Nur ein einzelnes Recht',`<div class="feld"><label for="or-recht">Welches?</label><select id="or-recht"><option value="">Bitte wählen</option>${gruppen.map(g=>`<optgroup label="${esc(g)}">${k.filter(r=>r.group===g).map(r=>`<option value="${esc(r.id)}">${esc(r.label)}</option>`).join('')}</optgroup>`).join('')}</select></div>`,{klasse:'or-eigen'})}
 ${zeitKnoepfe([[600,'10 Minuten'],[3600,'1 Stunde'],['heute','Heute']])}${eigeneZeit('Rechte geben')}`,{wer:p});
 $('#or-recht',d).onchange=e=>{if(e.target.value)$$('[name=paket]',d).forEach(r=>r.checked=false);else $('[name=paket]',d).checked=true;};
 for(const r of $$('[name=paket]',d))r.onchange=()=>{$('#or-recht',d).value='';};
 zeitBinden(d,async(sekunden,knopf,heute)=>{
  const einzeln=$('#or-recht',d).value,paket=PAKETE.find(x=>x.id===$('[name=paket]:checked',d)?.value);
  if(await rechteGeben(p,einzeln?null:paket,sekunden,knopf,heute,einzeln))d.close();
 });
}
function rechteGeben(p,paket,sekunden,knopf,heute,einzeln=''){
 const rechte=einzeln?[einzeln]:katalog().map(r=>r.id).filter(paket.nimmt),name=einzeln?katalog().find(r=>r.id===einzeln)?.label:paket.name;
 return mach(knopf,'rechte_zeit',{person:p.id,rechte,paket:einzeln?'':paket.id,name,sekunden},`${p.name} hat jetzt „${name}“, ${zeitraum(sekunden,heute)}.`);
}

/* --- Schlösser --- */
/* Seiten, auf denen man etwas ändern kann. Dieselbe Liste steht in operator_api.py (PAGES). */
const SPERRSEITEN='freigaben access channels sources commands embeds settings moderation xp logs social social-verbinden social-befehle social-links social-timer social-schutz social-stimme social-chat social-gewinnspiel'.split(' ');
const ZIELART={seite:'Ganze Seiten',befehl:'Befehle im Live-Chat',link:'Links',automatisch:'Automatische Nachrichten',schutz:'Schutz im Live-Chat'};
let zieleStand={zeit:0,liste:[]};
async function zieleLaden(){
 if(Date.now()-zieleStand.zeit<20000)return zieleStand.liste;
 const ziel=(art,id,name,text,ort)=>({art,id:String(id),name,text,ort,wert:`${art}:${falten(name)}`});
 const l=seitenListe().filter(s=>SPERRSEITEN.includes(s.key)).map(s=>({...ziel('seite',s.key,s.label,`Seite ${ganzerName(s.key)}`,s.key),wert:'seite:'+s.key}));
 try{
  const s=await api('/api/social/state'),z=s.settings?.befehlszeichen||'!';
  for(const x of s.commands||[])l.push(ziel('befehl',x.id,x.name,`Befehl ${z}${x.name}`,'social-befehle'));
  for(const x of s.links||[])l.push(ziel('link',x.id,x.name,`Link „${x.name}“`,'social-links'));
  for(const x of s.timers||[])l.push(ziel('automatisch',x.id,x.name,`Automatische Nachricht „${x.name}“`,'social-timer'));
  for(const [id,f] of Object.entries(s.catalog?.filters||{})){const n=SCHUTZNAME[id]||f.label;l.push({...ziel('schutz',id,n,`Schutz „${n}“`,'social-schutz'),auch:f.label});}
 }catch(e){/* Dann eben nur die Seiten. */}
 return (zieleStand={zeit:Date.now(),liste:l}).liste;
}
const istZu=z=>stand?.schloesser.find(s=>s.was===z.art&&(s.ziel===z.id||falten(s.name)===falten(z.name)&&z.art!=='seite'))||null;
const abschliessen=(z,k)=>mach(k,'schloss',{was:z.art,ziel:z.id},`Abgeschlossen: ${z.text}.`);
const aufschliessen=(s,k)=>mach(k,'schloss_weg',{id:s.id},`Wieder offen: ${s.text}.`);
async function blattSchloss(ort=''){
 const d=blatt(ort?'Diese Stelle sperren':'Etwas abschließen','Was abgeschlossen ist, kannst nur noch du ändern. Noch einmal drücken schließt wieder auf.','<div class="or-ziele"><p class="muted">Einen Moment …</p></div>',{klasse:'or-breitblatt'});
 const alle=await zieleLaden(),platz=$('.or-ziele',d);
 const knopf=z=>{const zu=!!istZu(z);return `<button type="button" class="or-ziel ${zu?'zu':''}" data-k="${esc(z.wert)}" data-wert="${esc(z.wert)}" aria-pressed="${zu}">${bild(zu?'schloss':'offen')}<span>${esc(z.text)}</span><small>${zu?'Zu':'Offen'}</small></button>`;};
 const malen=()=>{
  const hier=ort?alle.filter(z=>z.ort===ort):[];
  setze(platz,(hier.length?`<section data-k="hier"><h3>Auf dieser Seite</h3><div class="or-zielliste">${hier.map(knopf).join('')}</div></section>`:'')+Object.keys(ZIELART).map(a=>[a,alle.filter(z=>z.art===a&&z.ort!==(ort||null))]).filter(([,x])=>x.length).map(([a,x],i)=>`<details class="aufklapp" data-k="${a}" ${!ort&&a==='befehl'||ort&&!hier.length&&!i?'open':''}><summary><span class="aufklapp-titel">${ZIELART[a]}</span><span class="aufklapp-rechts">${x.some(istZu)?`${x.filter(istZu).length} zu`:''}</span></summary><div class="aufklapp-inhalt or-zielliste">${x.map(knopf).join('')}</div></details>`).join(''));
 };
 malen();
 platz.addEventListener('click',async e=>{const k=e.target.closest('[data-wert]');if(!k)return;const z=alle.find(x=>x.wert===k.dataset.wert),s=istZu(z);await(s?aufschliessen(s,k):abschliessen(z,k));if(laedt)await laedt;if(d.isConnected)malen();});
}

/* ================= 4. Seite „Operator“ ================= */
registerPage('operator',{bereich:'allgemein',label:'Operator',text:'Hier hast du das Sagen. Ein Druck genügt, und es passiert.',icon:ICON.krone,recht:['operator'],render:operatorSeite});
/* In der Leiste gleich unter „Start“. */
{const rest=Object.entries(pages).filter(([k])=>!['start','home','operator'].includes(k));for(const [k,v] of rest){delete pages[k];pages[k]=v;}}

if(window.hilfeEinfach)window.hilfeEinfach.seiten.operator={kurz:'Hier siehst du, was andere gerade auf der Website machen. Und du kannst sofort eingreifen.',schritte:['Oben steht jede Person mit ihren Knöpfen. Ein Druck genügt.','Bei „Verlauf“ nimmst du Änderungen zurück.','Mit T oder / tippst du Befehle. Zum Beispiel: /timeout und den Namen.'],beispiel:'Jemand stellt gerade Unsinn ein? Drück auf „Einfrieren“. Dann schau in Ruhe nach und nimm es zurück.'};

const mehrOffen=new Set();
document.addEventListener('toggle',e=>{const d=e.target;if(d.matches?.('.or-mehr')&&d.isConnected)mehrOffen[d.open?'add':'delete'](d.closest('.or-karte').dataset.k);},true);
let mitlesen='',verlauf=neuerVerlauf(),klappen={};
const feeds=new Map(); // Person -> {nr, liste}: die letzten Klicks und Seitenwechsel
function neuerVerlauf(){return {liste:null,mehr:false,person:'',art:'',stand:'',laedt:false,zeige:klein.matches?4:8};}

function operatorSeite(){
 if(!$('#or-seite')){
  $('#content').innerHTML=`<div id="or-seite" class="or">
  <div id="or-alarm"></div>
  <section id="or-leute" class="or-leute" aria-label="Personen"></section>
  <div class="or-zwei"><div class="or-spalte"><section class="panel or-anfragen" id="or-anfragen" hidden></section><section class="panel or-not" id="or-not"></section></div>
  <section class="panel or-live" id="or-live"></section></div>
  <section class="panel or-verlauf" id="or-verlauf"></section>
  <div class="or-zwei or-gleich"><section class="panel" id="or-schloesser"></section><section class="panel" id="or-punkte"></section></div>
  <section class="or-konsolenzeile"><div><h2>Befehlszeile</h2><p>${klein.matches?'Drück auf den Knopf und tipp los. Auch mit Tippfehlern.':'Drück irgendwo auf der Website <kbd>T</kbd> oder <kbd>/</kbd> und tipp los. Auch mit Tippfehlern.'}</p></div><button type="button" class="or-konsolenknopf" data-tat="konsole">${bild('konsole')}<span>/timeout …</span></button></section></div>`;
  verlaufKopf();
 }
 seiteZeichnen();laden();verlaufLaden();
}
function lageText(p){
 if(p.art==='gesperrt')return 'Gesperrt. Kommt nicht rein.';
 if(!p.online)return p.zuletzt?`Zuletzt da: ${wannGenau(p.zuletzt)}`:'War noch nie da.';
 return `Ist da${p.geraet==='handy'?', am Handy':p.geraet==='pc'?', am PC':''}${p.sichtbar?'':', schaut aber gerade woanders hin'}`;
}
const grosseZeiten=[300,600,900,1800,3600,7200,14400,43200,86400,172800,604800,2592000,31536000],gemerkt=new Map();
/* Wann hat die Zeit angefangen? Der Server nennt nur das Ende. Für den Balken reicht die nächste übliche Länge. */
function anfang(id,bis){const k=id+bis;if(!gemerkt.has(k)){const rest=bis-jetzt();gemerkt.set(k,bis-(grosseZeiten.find(z=>z>=rest-2)||rest));}return gemerkt.get(k);}
function grenzen(p){
 const z=[],mitZeit=(klasse,icon,titel,bis,grund,tat,knopf)=>`<li class="or-grenze ${klasse}" data-k="${tat}"><span class="or-bild">${bild(icon)}</span><div><strong>${titel}</strong>${bis?` ${uhrBis(bis)}`:''}${grund?`<small>${esc(grund)}</small>`:''}${bis?`<span class="or-balken" data-or-balken="${anfang(p.id+tat,bis)} ${bis}" aria-hidden="true"></span>`:''}</div><button type="button" class="knopf quiet" data-tat="${tat}" data-person="${esc(p.id)}">${knopf}</button></li>`;
 if(p.art==='timeout')z.push(mitZeit('gelb','uhr','Timeout, noch',p.bis,p.grund,'timeout_ende','Beenden'));
 if(p.art==='eingefroren')z.push(mitZeit('eis','eis','Eingefroren',p.bis,p.grund||'Darf schauen, aber nichts ändern.','auftauen','Auftauen'));
 if(p.art==='gesperrt')z.push(mitZeit('rot','bann','Gesperrt',0,'Kommt nicht mehr rein.','entsperren','Entsperren'));
 if(p.zustimmung)z.push(mitZeit('','hand','Erst fragen ist an',0,'Änderungen warten auf dein Ja.','zustimmung_aus','Ausschalten'));
 if(p.rechte.length)z.push(mitZeit('gruen','schluessel',`${esc(p.rechte.map(r=>r.name).join(', '))}, noch`,Math.min(...p.rechte.map(r=>r.bis)),'','rechte_zeit_ende','Wegnehmen'));
 return z.length?`<ul class="or-grenzen" data-k="grenzen">${z.join('')}</ul>`:'';
}
function lage(p){
 const zeile=(icon,name,wert)=>`<div data-k="${name}"><dt>${bild(icon)}${name}</dt><dd>${wert}</dd></div>`;
 return `<dl class="or-lage" data-k="lage">${p.online?zeile('seite','Ist gerade bei',`<strong>${esc(seitenName(p))}</strong>${p.rundgang?'<small>macht den Rundgang mit Jarvis</small>':p.schreibt?`<small>schreibt in „${esc(p.schreibt)}“</small>`:p.seit?`<small>${uhrSeit(p.seit)}</small>`:''}`):''}
 ${p.klick?zeile('zeiger','Zuletzt gedrückt',`<strong>${esc(kurz(p.klick.text,60))}</strong><small>${uhrVor(p.klick.zeit)}</small>`):''}
 ${p.aenderung?zeile('stift','Zuletzt geändert',`<strong>${esc(gross(kurz(p.aenderung.text,90)))}</strong><small>${uhrVor(p.aenderung.zeit)}${p.aenderung.zurueck?', zurückgenommen':''}</small>`):''}
 ${geschickt(p,zeile)}</dl>`;
}
/* Was der Besitzer zuletzt geschickt hat, und ob es angekommen ist. Nach einer Viertelstunde ist das nicht mehr spannend. */
const BRIEF=/^(Zurückgenommen|Geladen): /;
function geschickt(p,zeile){
 const x=p.post.find(b=>!BRIEF.test(b.text)&&jetzt()-b.zeit<900);if(!x)return '';
 const alt=!x.gelesen&&x.art!=='nachricht'&&jetzt()-x.zeit>180,[was,ja,nein,vorbei]={holen:['Hierher holen','ist mitgekommen','kommt noch','ist nicht mitgekommen'],zeigen:['Etwas gezeigt','gesehen','noch nicht gesehen','nicht gesehen']}[x.art]||[`„${kurz(x.text,60)}“`,'gelesen','noch nicht gelesen',''];
 return zeile('nachricht','Von dir geschickt',`<strong>${esc(was)}</strong><small>${x.gelesen?`${ja} ${uhrVor(x.gelesen)}`:alt?vorbei:nein}</small>`);
}
/* Bei mehreren Personen bleibt die Karte von jemandem, der nicht da ist, kurz. */
function karte(p){
 return `<article class="or-karte ${p.online?'da':''} ${p.art!=='frei'?'zu':''}" data-k="p-${esc(p.id)}" aria-label="${esc(p.name)}">
 <div class="or-wer"><div class="or-wer-oben"><span class="or-kopfrahmen">${kopf(p.name)}</span><div><h2>${esc(p.name)}</h2><p class="or-da"><span class="or-punkt ${p.online?'an':''}" aria-hidden="true"></span>${esc(lageText(p))}</p></div></div>${lage(p)}</div>
 <div class="or-tun">${grenzen(p)}<div class="or-maechte" data-k="maechte">${(p.online||stand.personen.length<2?['zuschauen','timeout','einfrieren','nachricht','holen','zurueck']:['timeout','einfrieren','nachricht']).map(m=>macht(m,p)).join('')}</div>
 <details class="or-mehr" data-k="mehr" ${mehrOffen.has('p-'+p.id)?'open':''}><summary><span>Mehr Möglichkeiten</span></summary><div class="or-maechte or-kleiner">${['fragen','rechte','ansehen','abmelden','sperren'].map(m=>macht(m,p)).join('')}<a class="or-macht" href="#access" data-k="genau" data-rechte-fuer="${esc(p.id)}"><span class="or-bild">${bild('schluessel')}</span><span class="or-macht-text"><strong>Genau einstellen</strong><small>Jedes Recht einzeln an oder aus.</small></span></a></div></details></div></article>`;
}
function niemand(){
 return `<div class="panel or-niemand" data-k="niemand">${figur('jarvis','zeigen')}<div><h2>Hier ist noch niemand außer dir</h2><p>Gib jemandem einen eigenen Zugang. Dann siehst du hier, was die Person macht, und kannst eingreifen.</p><ol class="hilfe-schritte"><li>Drück unten auf „Person hinzufügen“.</li><li>Such dir einen Namen und ein Passwort für die Person aus.</li><li>Schick ihr beides privat. Sobald sie sich anmeldet, taucht sie hier auf.</li></ol><button type="button" class="primary" id="or-dazu">Person hinzufügen</button></div></div>`;
}
document.addEventListener('click',e=>{
 if(!e.target.closest('#or-dazu')||!stand)return;geheZu('access');
 // Die Seite lädt erst noch. Ist der Knopf da, geht das Fenster gleich auf.
 let n=0;const t=setInterval(()=>{const k=$('#zugang-neu');if(k||++n>30){clearInterval(t);if(k&&page==='access')k.click();}},100);
});
function seiteZeichnen(){
 if(!stand){setze($('#or-leute'),stoerung?`<div class="panel" data-k="stoerung">${leer('Der Operator-Bereich antwortet gerade nicht.',stoerung,{pose:'denken'})}</div>`:'<div class="panel laden" data-k="warten">Einen Moment …</div>');$$('.or-zwei,.or-verlauf,.or-konsolenzeile').forEach(e=>e.hidden=true);return;}
 $$('.or-zwei,.or-verlauf,.or-konsolenzeile').forEach(e=>e.hidden=false);
 const s=stand;
 setze($('#or-alarm'),(stoerung?`<div class="or-band" data-k="weg"><strong>Gerade keine Verbindung.</strong> <span>Ich versuche es weiter.</span></div>`:'')+(s.notaus?`<div class="or-band rot" data-k="notaus"><div><strong>Not-Aus ist an.</strong> <span>Alle Chat-Bots sind still${s.notausSeit?`, seit ${wannGenau(s.notausSeit)}`:''}.</span></div><button type="button" class="knopf" data-not-ende="notaus">Wieder einschalten</button></div>`:'')+(s.nurIch?`<div class="or-band rot" data-k="nurich"><div><strong>Die Website ist nur für dich offen.</strong> <span>Alle anderen warten vor der Tür.</span></div><button type="button" class="knopf" data-not-ende="nur_ich">Für alle öffnen</button></div>`:''));
 setze($('#or-leute'),s.personen.length?s.personen.map(karte).join(''):niemand());
 $('#or-leute').classList.toggle('mehrere',s.personen.length>1);
 const a=$('#or-anfragen');a.hidden=!s.anfragen.length;
 setze(a,s.anfragen.length?`<div class="or-kopfzeile"><h2>${s.anfragen.length===1?'Eine Änderung wartet':`${s.anfragen.length} Änderungen warten`} auf dich</h2>${neinKnoepfe(s.anfragen)}</div><ul class="or-frageliste">${s.anfragen.map(anfrageZeile).join('')}</ul>`:'');
 setze($('#or-not'),notHtml());
 feedZeichnen();
 setze($('#or-schloesser'),`<div class="or-kopfzeile"><h2>Schlösser</h2><button type="button" class="knopf quiet" data-tat="schloss">${bild('schloss')}Etwas abschließen</button></div><p>Was abgeschlossen ist, kannst nur noch du ändern.</p>${s.schloesser.length?`<ul class="or-zeilen">${s.schloesser.map(x=>`<li data-k="${esc(x.id)}">${bild('schloss')}<div><strong>${esc(x.text)}</strong><small>seit ${wannGenau(x.zeit)}</small></div><button type="button" class="knopf quiet" data-auf="${esc(x.id)}">Aufschließen</button></li>`).join('')}</ul>`:'<p class="or-leise">Gerade ist alles offen.</p>'}`);
 const punkt=x=>`<li data-k="${esc(x.id)}">${bild('disk')}<div><strong>${esc(x.name)}</strong><small>${wannGenau(x.zeit)}${x.art==='taeglich'?', von selbst gemacht':x.art==='vorher'?', vor dem Laden gemacht':''}</small></div><button type="button" class="knopf quiet" data-laden="${esc(x.id)}">Laden</button></li>`;
 setze($('#or-punkte'),`<div class="or-kopfzeile"><h2>Speicherpunkte</h2><button type="button" class="knopf quiet" data-speichern>${bild('disk')}Jetzt speichern</button></div><p>Merkt sich den ganzen Live-Chat: Befehle, Links, automatische Nachrichten und Schutz. Einer pro Tag kommt von selbst.</p>${s.punkte.length?`<ul class="or-zeilen">${s.punkte.slice(0,4).map(punkt).join('')}</ul>${s.punkte.length>4?`<details class="aufklapp" data-k="alt"><summary><span class="aufklapp-titel">${s.punkte.length-4} ältere</span></summary><ul class="aufklapp-inhalt or-zeilen">${s.punkte.slice(4).map(punkt).join('')}</ul></details>`:''}`:'<p class="or-leise">Noch keiner da.</p>'}`);
 // Hat jemand etwas geändert, kommt der Verlauf von selbst nach.
 const neu=JSON.stringify([s.personen.map(p=>p.aenderung?.id+'-'+p.aenderung?.zurueck),s.anfragen.length,s.schloesser.length,s.punkte[0]?.id,s.notaus,s.nurIch,s.personen.map(p=>[p.art,p.bis,p.zustimmung,p.rechte.length])]);
 if(verlauf.liste&&verlauf.stand!==neu){verlauf.stand=neu;verlaufLaden();}else verlauf.stand=neu;
}

/* --- Anfragen: Ja oder Nein --- */
const HAUPTSACHE=/^(antwort|adresse|link|text|nachricht)/i;
/* Etwas ganz Neues oder Gelöschtes hat viele Felder. Zuerst zählt der Text, der Rest wartet hinter „Alles dazu“. */
function unterschiedVon(a){
 if(!/^(neu|geloescht)$/.test(a.vorgang)||a.felder.length<3)return unterschied(a.felder);
 const oben=a.felder.filter(f=>HAUPTSACHE.test(f.name)).slice(0,1),erste=oben.length?oben:a.felder.slice(0,1),rest=a.felder.filter(f=>!erste.includes(f));
 return `${unterschied(erste)}<details class="or-rest" data-k="rest"><summary>Alles dazu</summary>${unterschied(rest)}</details>`;
}
function unterschied(felder){
 if(!felder.length)return '';
 const wert=(t,k,w)=>`<div class="${k}"><b>${w}</b><span class="${t.length>240?'or-lang':''}" ${t.length>240?'tabindex="0" title="Drücken zeigt alles"':''}>${esc(t)}</span></div>`;
 return `<dl class="or-diff">${felder.map((f,i)=>{
  // Kurzes passt in eine Zeile: 20 → 5
  if(!f.dazu.length&&!f.weg.length&&f.vorher&&f.nachher&&f.vorher.length<26&&f.nachher.length<26&&!/\n/.test(f.vorher+f.nachher))return `<div data-k="${i}" class="or-kurz">${f.name?`<dt>${esc(f.name)}</dt>`:''}<dd><del>${esc(f.vorher)}</del>${bild('seite')}<span class="helfer-weglesen"> wird zu </span><ins>${esc(f.nachher)}</ins></dd></div>`;
  const teile=f.dazu.length||f.weg.length?[f.weg.length&&['vorher','Weg',f.weg.join(', ')],f.dazu.length&&['nachher','Dazu',f.dazu.join(', ')]]:[f.vorher&&['vorher',f.nachher?'Vorher':'Weg',f.vorher],f.nachher&&['nachher',f.vorher?'Nachher':'Neu',f.nachher]];
  return `<div data-k="${i}">${f.name?`<dt>${esc(f.name)}</dt>`:''}<dd>${teile.filter(Boolean).map(([k,w,x])=>wert(x,k,w)).join('')||'leer'}</dd></div>`;
 }).join('')}</dl>`;
}
function anfrageZeile(a){
 return `<li data-k="${esc(a.id)}"><div class="or-frage-kopf">${kopf(a.name)}<p><strong>${esc(a.name)}</strong> ${esc(a.text)}<small>${uhrVor(a.zeit)}</small></p></div>${unterschied(a.felder)}<div class="or-janein"><button type="button" class="or-ja" data-antwort="1" data-frage="${esc(a.id)}">${bild('haken')}Ja, machen</button><button type="button" class="or-nein" data-antwort="" data-frage="${esc(a.id)}">${bild('zu')}Nein</button></div></li>`;
}
/* Ab zwei Anfragen von einer Person: alle auf einmal ablehnen. */
function neinKnoepfe(anfragen){
 const s=stapel(anfragen),nurEine=s.length===1&&s[0].liste.length===anfragen.length;
 return s.length?`<div class="or-alle-nein" data-k="alle-nein">${s.map(x=>`<button type="button" class="knopf quiet" data-k="n${esc(x.person)}" data-alle-nein="${esc(x.person)}">${bild('zu')}${nurEine?'Alle ablehnen':`Alle ${x.liste.length} von ${esc(x.name)} ablehnen`}</button>`).join('')}</div>`:'';
}
async function alleAblehnen(person,knopf){
 const s=stapel(stand.anfragen).find(x=>x.person===person);if(!s||knopf.dataset.laeuft)return;const n=s.liste.length;
 if(!await ask(`Alle ${n} Änderungen von ${s.name} ablehnen?`,`${[...s.liste.slice(0,5).map(a=>`• ${gross(a.text)}`),n>5?`und ${n-5} mehr`:''].filter(Boolean).join('\n')}\n\nEs bleibt dann alles, wie es ist. ${s.name} bekommt Bescheid.`,'Alle ablehnen'))return;
 knopf.dataset.laeuft='1';
 try{
  let r;try{r=await post('/api/operator/aktion',{art:'alle_ablehnen',person});}
  catch(e){
   if(e.status!==400)throw e;
   // Ein älterer Server kann das noch nicht. Dann eine nach der anderen. Was inzwischen schon beantwortet ist, zählt nicht.
   let k=0;for(const a of s.liste)try{await post('/api/operator/anfragen/'+encodeURIComponent(a.id),{ja:false});k++;}catch(f){if(f.status!==404&&f.status!==409)throw f;}
   r={text:k?`${k===1?'Eine Änderung':`${k} Änderungen`} von ${s.name} abgelehnt.`:'Da war nichts mehr offen.'};
  }
  toast(r.text||'Alle abgelehnt.');await laden(true);verlaufLaden();
 }catch(e){toast(e.message,true);laden(true);}finally{delete knopf.dataset.laeuft;}
}
async function antworten(id,ja,knopf){
 if(knopf?.dataset.laeuft)return;if(knopf)knopf.dataset.laeuft='1';const pfad='/api/operator/anfragen/'+encodeURIComponent(id);
 try{
  let r;try{r=await post(pfad,{ja});}catch(e){if(e.status!==409)throw e;if(!await ask('Kurz nachgefragt',e.message,'Trotzdem machen','Lieber nicht',true))return;r=await post(pfad,{ja,trotzdem:true});}
  toast(r.text||(ja?'Erlaubt und erledigt.':'Abgelehnt.'));await laden(true);verlaufLaden();
 }catch(e){toast(e.message,true);laden(true);}finally{if(knopf)delete knopf.dataset.laeuft;}
}

/* --- Notschalter: erst die Klappe hoch, dann drücken. So passiert nichts aus Versehen. --- */
const NOT={
 notaus:{name:'Not-Aus',knopf:'Alles still',satz:'Jarvis und Ultron schreiben im Live-Chat sofort nichts mehr.',an:'Alle Chat-Bots sind still.',aus:'Wieder einschalten',fertig:'Not-Aus. Alle Chat-Bots sind still.',ende:'Die Chat-Bots dürfen wieder schreiben.'},
 nur_ich:{name:'Website nur für mich',knopf:'Alle raus',satz:'Alle anderen müssen warten, bis du wieder aufmachst.',an:'Nur du kommst rein.',aus:'Für alle öffnen',fertig:'Die Website ist jetzt nur für dich offen.',ende:'Die Website ist wieder für alle offen.'}
};
function notHtml(){
 return `<h2>Für den Notfall</h2><div class="or-notreihe">${Object.entries(NOT).map(([id,n])=>{
  const an=id==='notaus'?stand.notaus:stand.nurIch,auf=!!klappen[id];
  return `<div class="or-notfeld ${an?'an':''}" data-k="${id}"><h3>${n.name}</h3><p>${an?n.an:n.satz}</p>${an?`<button type="button" class="primary or-breit" data-k="ende" data-not-ende="${id}">${n.aus}</button>`:notKasten(id,auf)}</div>`;
 }).join('')}</div>`;
}
const notKasten=(id,auf,wort='Klappe öffnen')=>`<div class="or-kasten ${auf?'auf':''}" data-k="kasten"><button type="button" class="or-notknopf" data-not="${id}" ${auf?'':'disabled tabindex="-1" aria-hidden="true"'}>${NOT[id].knopf}</button><button type="button" class="or-klappe" data-klappe="${id}" aria-expanded="${auf}" ${auf?'tabindex="-1" aria-hidden="true"':''}><span>${wort}</span></button></div>`;
function klappenZeichnen(){if(!stand)return;setze($('#or-not'),notHtml());if(schnell&&!schnell.hidden)schnellZeichnen();}
function klappeAuf(id,von){
 clearTimeout(klappen[id]);klappen[id]=setTimeout(()=>klappeZu(id),6000);klappenZeichnen();$(`[data-not="${id}"]`,von.closest('.or-kasten'))?.focus();
}
function klappeZu(id){clearTimeout(klappen[id]);delete klappen[id];klappenZeichnen();}

/* --- Live: was gerade gedrückt wird --- */
function feedMerken(p,neue){
 const f=feeds.get(p.id)||{nr:0,liste:[]},kennt=new Set(f.liste.map(e=>e.nr));
 for(const e of neue)if(!kennt.has(e.nr))f.liste.push(e);
 f.liste.sort((a,b)=>a.nr-b.nr);f.liste=f.liste.slice(-60);f.nr=f.liste.at(-1)?.nr||f.nr;feeds.set(p.id,f);return f;
}
async function feedLaden(id){
 const p=personVon(id);if(!p)return [];const f=feeds.get(id)||{nr:0},vorher=f.nr;
 const r=await api(`/api/operator/live?person=${encodeURIComponent(id)}${f.voll?`&nach=${vorher}`:''}`),neue=liste(r.klicks).map(ereignisOrdnen);
 if(r.person){const i=stand.personen.findIndex(x=>x.id===id),frisch=ordnen({personen:[r.person]}).personen[0];if(i>=0&&frisch){stand.personen[i]=frisch;aenderungMerken([frisch.aenderung]);}}
 feedMerken(p,neue).voll=true;return neue.filter(e=>e.nr>vorher);
}
/* Die letzten Änderungen je Person, damit keine verloren geht, auch wenn drei hintereinander kommen. */
const aenderungen=new Map();
function aenderungMerken(neue){for(const a of neue){if(!a?.person)continue;const m=aenderungen.get(a.person)||new Map();m.set(a.id,a);if(m.size>80)m.delete(Math.min(...m.keys()));aenderungen.set(a.person,m);}}
const wohin=e=>{const s=seiteVon(e.seite);return e.seite==='start'?'geht auf die Startseite':s?`geht zu „${esc(s.label)}“${s.bereich==='allgemein'?'':` bei ${esc(BEREICHE[s.bereich].label)}`}`:`geht zu „${esc(e.text||e.seite)}“`;};
const wasPassiert=e=>e.art==='seite'?wohin(e):e.art==='aenderung'?e.zurueck?`<s>${esc(e.text)}</s> Zurückgenommen.`:esc(e.text):e.art==='gelesen'?`hat gelesen: „${esc(kurz(e.text,60))}“`:/ > (auf|zu)$/.test(e.ziel)?`macht „${esc(kurz(e.text,60))}“ ${e.ziel.endsWith('zu')?'zu':'auf'}`:`drückt „${esc(kurz(e.text,70))}“`;
const EREIGNISBILD={aenderung:'stift',seite:'seite',gelesen:'nachricht'};
/* mehr: beim Zuschauen steht dabei, was genau geändert wurde, und der Knopf zum Zurücknehmen. */
const ereignisZeile=(e,name='',mehr=false)=>`<li class="or-e-${EREIGNISBILD[e.art]?e.art:'klick'}" data-k="${e.art[0]}${esc(e.nr)}">${bild(EREIGNISBILD[e.art]||'zeiger')}<span>${name?`<b>${esc(name)}</b> `:''}${wasPassiert(e)}</span><small>${uhrVor(e.zeit)}</small>${mehr&&e.eintrag&&!e.zurueck?`<div class="or-e-mehr">${unterschiedVon(e.eintrag)}${e.eintrag.geht?`<button type="button" class="knopf quiet" data-undo="${esc(e.nr)}">${bild('zurueck')}Rückgängig</button>`:''}</div>`:''}</li>`;
/* Alles, was eine Person zuletzt gemacht hat, das Neueste zuerst. */
function passiert(p){
 const klicks=(feeds.get(p.id)?.liste||[]).map(e=>e.art==='seite'?{...e,ort:seiteVon(e.seite)?`${BEREICHE[seiteVon(e.seite).bereich].label} ${seiteVon(e.seite).label}`:e.text}:e);
 return [...ohneDoppelte(klicks),...[...(aenderungen.get(p.id)?.values()||[])].map(a=>({nr:a.id,art:'aenderung',text:a.text,zeit:a.zeit,zurueck:a.zurueck,eintrag:a})),
  ...p.post.filter(x=>x.gelesen&&x.art==='nachricht'&&!BRIEF.test(x.text)).map(x=>({nr:x.id,art:'gelesen',text:x.text,zeit:x.gelesen}))]
  // Die Änderung ist wichtiger als der Druck auf „Speichern“ im selben Moment und steht darum darüber.
  .sort((a,b)=>b.zeit+(b.art==='aenderung'?3:0)-a.zeit-(a.art==='aenderung'?3:0));
}
function feedZeichnen(){
 for(const p of stand.personen){feedMerken(p,p.klicks);aenderungMerken([p.aenderung]);}
 const alle=stand.personen.flatMap(p=>passiert(p).map(e=>({...e,wer:p.name}))),mehrere=stand.personen.length>1;
 if(mehrere)alle.sort((a,b)=>b.zeit-a.zeit);const da=stand.personen.filter(p=>p.online);if(mitlesen&&!da.some(p=>p.id===mitlesen))mitlesen='';
 setze($('#or-live'),`<div class="or-kopfzeile"><h2>Was gerade passiert</h2>${da.map(p=>`<button type="button" class="knopf quiet or-mitlesen" data-k="m${esc(p.id)}" data-mitlesen="${esc(p.id)}" aria-pressed="${mitlesen===p.id}"><span class="or-punkt ${mitlesen===p.id?'an':''}" aria-hidden="true"></span>${mehrere?`${esc(p.name)} live`:'Live mitlesen'}</button>`).join('')}</div>
 <p>${mitlesen?'Du liest live mit. Die Person sieht dabei ein kleines Auge.':'Neues kommt alle paar Sekunden. Mit „Live mitlesen“ siehst du es sofort.'}</p>
 ${alle.length?`<ol class="or-feed" tabindex="0" aria-label="Was gerade passiert">${alle.slice(0,klein.matches?8:60).map(e=>ereignisZeile(e,mehrere?e.wer:'')).join('')}</ol>`:'<p class="or-leise">Noch nichts. Sobald jemand etwas drückt, steht es hier.</p>'}`);
}
setInterval(async()=>{
 if(!mitlesen||page!=='operator'||document.hidden||modus||!bin()||!stand)return;
 try{await feedLaden(mitlesen);if(page==='operator'&&stand){feedZeichnen();setze($('#or-leute'),stand.personen.map(karte).join(''));ticken();}}catch(e){/* Der nächste Versuch kommt von selbst. */}
},1500);

/* --- Verlauf --- */
const ARTEN=[['','Alles'],['befehl','Befehle'],['link','Links'],['automatisch','Automatische Nachrichten'],['schutz','Schutz'],['einstellung','Einstellungen'],['ansage','Texte der Bots'],['discord','Discord'],['chat','Im Chat gemacht'],['zugang','Zugänge'],['operator','Von dir als Operator']];
function verlaufKopf(){
 $('#or-verlauf').innerHTML=`<h2>Verlauf</h2><p>Jede Änderung mit Vorher und Nachher. Du kannst sie einzeln zurücknehmen oder alles auf einmal.</p>
 <div class="or-filter"><div class="feld"><label for="or-v-wer">Von wem?</label><select id="or-v-wer"></select></div><div class="feld"><label for="or-v-art">Was?</label><select id="or-v-art">${auswahl(ARTEN,'')}</select></div>
 <form class="or-alles" id="or-alles"><div class="feld"><label for="or-seit">Alles zurücknehmen seit</label><select id="or-seit" name="seit"><option value="600">10 Minuten</option><option value="3600">1 Stunde</option><option value="heute">heute früh</option><option value="86400">gestern um diese Zeit</option><option value="eigen">einem anderen Zeitpunkt</option></select></div><div class="feld" id="or-eigen-feld" hidden><label for="or-eigen">Seit wann genau?</label><input type="datetime-local" id="or-eigen" name="eigen"></div><button class="knopf quiet">${bild('zurueck')}Alles zurück</button></form></div>
 <div id="or-v-liste"></div>`;
 $('#or-v-wer').onchange=e=>{verlauf={...neuerVerlauf(),person:e.target.value,art:verlauf.art};verlaufLaden();};
 $('#or-v-art').onchange=e=>{verlauf={...neuerVerlauf(),person:verlauf.person,art:e.target.value};verlaufLaden();};
 $('#or-seit').onchange=e=>{const eigen=e.target.value==='eigen';$('#or-eigen-feld').hidden=!eigen;if(eigen&&!$('#or-eigen').value){const d=new Date(Date.now()-7200000);d.setMinutes(d.getMinutes()-d.getTimezoneOffset());$('#or-eigen').value=d.toISOString().slice(0,16);}};
 $('#or-alles').onsubmit=e=>{e.preventDefault();allesZurueck(e.target,e.submitter);};
}
async function verlaufLaden(mehr=false){
 if(page!=='operator'||!$('#or-v-liste')||!bin()||verlauf.laedt&&mehr)return;
 const v=verlauf;v.laedt=true;
 try{
  const q=new URLSearchParams();if(v.person&&v.person!=='*')q.set('person',v.person);if(v.art)q.set('art',v.art);if(mehr&&v.liste?.length)q.set('vor',v.liste.at(-1).id);
  const r=await api('/api/operator/verlauf?'+q);if(v!==verlauf)return;const neu=liste(r.eintraege).map(aenderungOrdnen);
  // Beim Auffrischen bleiben die schon geholten älteren Zeilen stehen.
  const alt=v.liste||[],erste=new Set(neu.map(x=>x.id)),letzte=neu.at(-1);
  v.liste=mehr?[...alt,...neu.filter(x=>!alt.some(y=>y.id===x.id))]:[...neu,...(letzte?alt.filter(x=>!erste.has(x.id)&&(x.zeit<letzte.zeit||x.zeit===letzte.zeit&&x.id<letzte.id)):[])];
  if(mehr||alt.length<=neu.length)v.mehr=!!r.mehr;v.fehler='';aenderungMerken(neu);
 }catch(e){v.fehler=e.message;}finally{v.laedt=false;}
 // Zu wenig von den anderen dabei? Dann noch ein Stück weiter zurück.
 if(!v.fehler&&v.mehr&&gemeint(v).length<v.zeige&&v.liste.length<400){await verlaufLaden(true);return;}
 verlaufZeichnen();if(stand&&$('#or-live'))feedZeichnen();ticken();
}
const ichBin=()=>(eigenes?.user||currentUser)?.id||'owner';
/* Ohne Auswahl steht hier, was die anderen geändert haben. Sonst verschwindet es hinter den eigenen Handgriffen. */
const gemeint=v=>v.person||v.art==='operator'?v.liste||[]:(v.liste||[]).filter(a=>a.person!==ichBin());
function verlaufZeichnen(){
 const wahl=$('#or-v-wer');if(!wahl||!stand)return;
 setze(wahl,`<option value="">Von den anderen</option>${stand.personen.length>1?stand.personen.map(p=>`<option value="${esc(p.id)}">${esc(p.name)}</option>`).join(''):''}${stand.imChat?`<option value="${esc(stand.imChat.id)}">${esc(stand.imChat.name)}</option>`:''}<option value="${esc(ichBin())}">Von dir</option><option value="*">Von allen</option>`);
 if(wahl.childElementCount!==(stand.personen.length>1?stand.personen.length:0)+(stand.imChat?4:3)){wahl.innerHTML=wahl.opStand;}wahl.value=verlauf.person;
 $('#or-alles').hidden=!stand.personen.length&&!stand.imChat?.aenderung;
 const v=verlauf,zeigbar=gemeint(v);
 setze($('#or-v-liste'),v.fehler&&!v.liste?`<p class="or-leise">${esc(v.fehler)}</p>`:!v.liste?'<p class="or-leise">Einen Moment …</p>':!zeigbar.length?`<p class="or-leise">${v.person||v.art?'Dazu gibt es noch nichts.':'Noch keine Änderungen. Sobald jemand etwas ändert, steht es hier.'}</p>`
  :`<ul class="or-aenderungen">${zeigbar.slice(0,v.zeige).map(eintragZeile).join('')}</ul>${v.mehr||zeigbar.length>v.zeige?'<button type="button" class="knopf quiet" data-aelter>Ältere zeigen</button>':''}`);
}
function eintragZeile(a){
 const stempel=a.zurueck?`<span class="or-stempel">Zurückgenommen</span>`:a.status==='wartet'?'<span class="or-stempel">Wartet auf den Bot</span>':a.status==='nicht_uebernommen'?'<span class="or-stempel">Nicht übernommen</span>':'';
 return `<li class="${a.zurueck?'or-zurueck':''}" data-k="${esc(a.id)}">${kopf(a.name)}<div class="or-e-mitte"><p><strong>${esc(a.name)}</strong> ${esc(a.text)}<small>${wannGenau(a.zeit)}${a.zugestimmt?', von dir erlaubt':''}</small></p>${a.hinweis?`<p class="or-e-hinweis">${esc(a.hinweis)}</p>`:''}${unterschiedVon(a)}</div>${stempel||(a.geht?`<button type="button" class="knopf quiet" data-undo="${esc(a.id)}">${bild('zurueck')}Rückgängig</button>`:'')}</li>`;
}
async function allesZurueck(f,knopf){
 const chat=stand.imChat&&(verlauf.person===stand.imChat.id||!stand.personen.length)?{id:stand.imChat.id,name:stand.imChat.name,gruppe:true}:null;
 const wahl=f.elements.seit.value,p=chat||personVon(verlauf.person)||(stand.personen.length===1?stand.personen[0]:null);
 if(!p){toast('Wähl zuerst links aus, von wem.',true);$('#or-v-wer').focus();return;}
 const eigen=Date.parse(f.elements.eigen.value)/1000;if(wahl==='eigen'&&!eigen){$('#or-eigen').focus();return;}
 const heute=new Date();heute.setHours(0,0,0,0);const seit=wahl==='heute'?heute/1000:wahl==='eigen'?eigen:jetzt()-Number(wahl);
 if(knopf)knopf.disabled=true;
 try{
  const r=await nimmZurueck({wer:p,person:p.id,seit});if(r.abgebrochen)return;
  langeMeldung(`${r.text}${chat?'':` ${p.name} bekommt Bescheid.`}`);await laden(true);verlaufLaden();
  // 400 heißt: Seitdem gab es nichts. Das ist kein Fehler.
 }catch(e){toast(e.message,e.status!==400);}finally{if(knopf)knopf.disabled=false;}
}
async function punktLaden(p,knopf){
 let text='Alles im Live-Chat wird wieder so wie damals: Befehle, Links, automatische Nachrichten und Schutz.';
 try{
  const r=await post('/api/operator/aktion',{art:'laden',id:p.id,vorschau:true}),e=liste(r.eintraege);if(r.anzahl===0){toast(r.text);return null;}
  if(r.text)text=[r.text,...e.slice(0,5).map(x=>`• ${gross(x.text)}`),e.length>5?`und ${e.length-5} mehr`:''].filter(Boolean).join('\n');
 }catch(e){toast(e.message,true);return null;}
 if(!await ask(`„${p.name}“ laden?`,`${text}\n\nDer Stand von jetzt wird vorher gespeichert. Du kannst also zurück.`,'Laden'))return null;
 return mach(knopf,'laden',{id:p.id},`„${p.name}“ ist geladen.`).then(r=>{if(r)verlaufLaden();return r;});
}
/* Ein Zuhörer für alle Knöpfe der Seite. */
document.addEventListener('click',e=>{
 const s=e.target.closest('#or-seite,.or-schnell,.or-mitlauf');if(!s||!stand)return;const k=e.target.closest('button,.or-lang');if(!k)return;const d=k.dataset;
 if(k.matches('.or-lang')){k.classList.toggle('ganz');return;}
 if(d.frage)antworten(d.frage,!!d.antwort,k);
 else if(d.alleNein)alleAblehnen(d.alleNein,k);
 else if(d.klappe)klappeAuf(d.klappe,k);
 else if(d.not){klappeZu(d.not);mach(null,d.not,{},NOT[d.not].fertig);}
 else if(d.notEnde)mach(k,d.notEnde+'_ende',{},NOT[d.notEnde].ende);
 else if(d.mitlesen){mitlesen=mitlesen===d.mitlesen?'':d.mitlesen;feedZeichnen();}
 else if(d.auf){const x=stand.schloesser.find(y=>String(y.id)===d.auf);if(x)aufschliessen(x,k);}
 else if('speichern' in d)mach(k,'speichern',{},'Gemerkt. Du kannst jederzeit hierher zurück.');
 else if(d.laden){const p=stand.punkte.find(y=>String(y.id)===d.laden);if(p)punktLaden(p,k);}
 else if(d.undo){const a=[...(verlauf.liste||[]),...[...aenderungen.values()].flatMap(m=>[...m.values()])].find(y=>String(y.id)===d.undo);if(a)mach(k,'rueckgaengig',{ids:[a.id]},'Zurückgenommen.').then(r=>{if(r)verlaufLaden();});}
 else if('aelter' in d){verlauf.zeige+=klein.matches?8:15;if(gemeint(verlauf).length<verlauf.zeige&&verlauf.mehr)verlaufLaden(true);else verlaufZeichnen();}
});
document.addEventListener('keydown',e=>{if(e.key==='Enter'&&e.target.matches?.('.or-lang'))e.target.classList.toggle('ganz');});

/* ================= 5. Schnellzugriff auf jeder Seite ================= */
let schnell=null,schnellWer='',vorher=null;
/* Am PC steht der Knopf in der linken Leiste, am Handy oben neben „Neu laden“, bei der Auswahl am Anfang unter den Karten.
   Überall im normalen Fluss: Er kann also nichts verdecken. */
const knoepfe=[];
function knopfBauen(klasse){const k=document.createElement('button');k.type='button';k.className='or-knopf '+klasse;k.dataset.orSchnell='';k.setAttribute('aria-expanded','false');k.setAttribute('aria-controls','or-schnell');knoepfe.push(k);return k;}
const knopfLeiste=knopfBauen('or-knopf-leiste'),knopfOben=knopfBauen('or-knopf-oben icon-button'),knopfStart=knopfBauen('or-knopf-start');
/* Bei allen anderen Konten kommt davon gar nichts erst auf die Seite. */
function knoepfeSetzen(){$('.sidebar-bottom').before(knopfLeiste);$('#refresh').before(knopfOben);}
function knopfPerson(){const s=stand;if(!s)return null;return s.personen.find(p=>p.id===schnellWer&&(p.online||s.personen.every(x=>!x.online)))||s.personen[0]||null;}
function knopfZeichnen(){
 const an=bin()&&!eigenes&&!!stand;document.body.classList.toggle('or-besitzer',an);
 for(const k of knoepfe)k.hidden=!an;if(!an){if(!eigenes)knoepfe.forEach(k=>k.remove());return;}if(!knopfOben.isConnected)knoepfeSetzen();
 const p=knopfPerson(),n=stand.anfragen.length,zahl=n?`<b class="or-zahl">${n>9?'9+':n}</b>`:'',punkt=p?`<span class="or-punkt ${p.online?'an':''}"></span>`:'';
 const sagt=`Operator${p?`: ${p.name} ${p.online?`ist ${beiSeite(p)}`:'ist nicht da'}`:''}${stand.notaus?'. Not-Aus ist an':''}${n?`. ${n===1?'Eine Änderung wartet':`${n} Änderungen warten`} auf dich`:''}`;
 const unten=stand.notaus?'Not-Aus ist an':!p?'Noch niemand dabei':p.art==='timeout'?`Timeout, noch ${uhrBis(p.bis)}`:p.art==='eingefroren'?'Eingefroren':p.online?esc(beiSeite(p)):'nicht da',voll=`<span class="or-knopf-bild">${p?kopf(p.name):bild('krone')}${punkt}</span><span class="or-knopf-text"><strong>${p?esc(p.name):'Operator'}</strong><small>${unten}</small></span>${zahl||`<span class="or-krone">${bild('krone')}</span>`}`;
 setze(knopfLeiste,voll);setze(knopfStart,voll);setze(knopfOben,`${bild('krone')}${punkt}${zahl}`);
 for(const k of knoepfe){if(k.getAttribute('aria-label')!==sagt)k.setAttribute('aria-label',sagt);k.title='Operator';k.classList.toggle('rot',stand.notaus);}
}
document.addEventListener('seite',e=>{
 // Hat sich im selben Fenster gerade jemand anderes angemeldet, ist der Knopf sofort weg.
 if(!bin()){if(knopfOben.isConnected||knopfLeiste.isConnected)knopfZeichnen();return;}if(!stand)laden();else knopfZeichnen();
 if(e.detail==='start')setTimeout(()=>{const f=$('.start-fuss');if(f&&page==='start')f.before(knopfStart);},0);
 if(schnell&&!schnell.hidden){if(e.detail==='operator')schnellZu(false);else setTimeout(schnellZeichnen,0);}
});
document.addEventListener('click',e=>{
 if(e.target.closest('[data-or-schnell]')){schnell&&!schnell.hidden?schnellZu():schnellAuf();return;}
 if(schnell&&!schnell.hidden&&!e.target.closest('#or-schnell,dialog,#toast')&&e.target.isConnected)schnellZu(false);
});
function schnellAuf(){
 if(!stand)return;
 if(document.body.classList.contains('mobile-nav-open'))$('.mobile-close')?.click();
 if(!schnell){
  schnell=document.createElement('aside');schnell.id='or-schnell';schnell.className='or-schnell';schnell.setAttribute('role','dialog');schnell.setAttribute('aria-label','Operator');schnell.tabIndex=-1;schnell.hidden=true;
  for(const art of ['touchstart','touchmove'])schnell.addEventListener(art,e=>e.stopPropagation(),{passive:true});
  $('#app').append(schnell);
  schnell.addEventListener('click',e=>{
   const w=e.target.closest('[data-wer]'),s=e.target.closest('[data-hier-sperren]'),z=e.target.closest('[data-zum-operator]');
   if(w){schnellWer=w.dataset.wer;schnellZeichnen();knopfZeichnen();}
   else if(s)blattSchloss(page);
   else if(z){const ziel=z.dataset.zumOperator;darfWeg().then(ok=>{if(!ok)return;$$('form.geaendert').forEach(f=>f.classList.remove('geaendert'));schnellZu(false);geheZu('operator');if(ziel)setTimeout(()=>$('#or-'+ziel)?.scrollIntoView({block:'center',behavior:ruhig()?'auto':'smooth'}),350);});}
  });
 }
 vorher=document.activeElement;schnell.hidden=false;document.body.classList.add('or-schnell-offen');knoepfe.forEach(k=>k.setAttribute('aria-expanded','true'));
 schnellZeichnen();schnell.scrollTop=0;schnell.focus({preventScroll:true});laden();
}
function schnellZu(zurueck=true){
 if(!schnell||schnell.hidden)return;const drin=schnell.contains(document.activeElement);schnell.hidden=true;document.body.classList.remove('or-schnell-offen');knoepfe.forEach(k=>k.setAttribute('aria-expanded','false'));
 if(zurueck&&drin){const k=knoepfe.find(x=>x.offsetWidth);(vorher?.isConnected&&vorher.offsetWidth?vorher:k)?.focus({preventScroll:true});}
}
function schnellZeichnen(){
 if(!stand)return;const p=knopfPerson(),mehrere=stand.personen.length>1,n=stand.anfragen.length,hier=page!=='start'&&page!=='operator',zu=SPERRSEITEN.includes(page);
 setze(schnell,`<div class="or-schnell-oben" data-k="oben"><h2>${bild('krone')}Operator</h2><button type="button" class="icon-button" data-tat="schnell_zu" aria-label="Schließen" title="Schließen">${bild('zu')}</button></div>
 ${mehrere?`<div class="or-werwahl" data-k="wer" role="group" aria-label="Um wen geht es?">${stand.personen.map(x=>`<button type="button" data-k="w${esc(x.id)}" data-wer="${esc(x.id)}" aria-pressed="${x===p}">${kopf(x.name)}<span>${esc(x.name)}</span><span class="or-punkt ${x.online?'an':''}"></span></button>`).join('')}</div>`:''}
 ${stand.notaus?`<div class="or-band rot" data-k="notaus"><div><strong>Not-Aus ist an.</strong></div><button type="button" class="knopf" data-not-ende="notaus">Wieder einschalten</button></div>`:''}
 ${n?`<ul class="or-frageliste" data-k="fragen">${stand.anfragen.slice(0,1).map(anfrageZeile).join('')}</ul>${n>1?`<div class="or-wartereihe" data-k="wartet"><button type="button" class="or-wartet" data-zum-operator="anfragen">${bild('hand')}<span><strong>Noch ${n===2?'eine':n-1} ansehen</strong></span></button>${neinKnoepfe(stand.anfragen)}</div>`:''}`:''}
 ${p?`<div class="or-schnell-wer" data-k="p${esc(p.id)}">${mehrere?'':`<div class="or-wer-oben"><span class="or-kopfrahmen">${kopf(p.name)}</span><div><h3>${esc(p.name)}</h3><p class="or-da"><span class="or-punkt ${p.online?'an':''}" aria-hidden="true"></span>${esc(lageText(p))}</p></div></div>`}${lage(p)}${grenzen(p)}
 <div class="or-maechte or-kleiner" data-k="maechte">${['zuschauen','timeout','einfrieren','nachricht',hier?'herholen':'holen','zurueck',...(hier?['zeigen']:[])].map(m=>macht(m,p)).join('')}${zu?schlossKnopf():''}</div></div>`:`<p data-k="leer">Noch hat niemand außer dir einen Zugang.</p>${zu?`<div class="or-maechte or-kleiner" data-k="nurschloss">${schlossKnopf()}</div>`:''}`}
 ${stand.notaus?'':`<div class="or-schnell-not" data-k="not"><p><strong>Not-Aus</strong><small>Macht Jarvis und Ultron im Live-Chat sofort still.</small></p>${notKasten('notaus',!!klappen.notaus)}</div>`}
 <div class="or-schnell-unten" data-k="unten"><button type="button" class="knopf quiet" data-tat="konsole">${bild('konsole')}Befehl tippen</button>${page==='operator'?'':'<button type="button" class="knopf primary" data-zum-operator="">Alles öffnen</button>'}</div>`);
 ticken();
}
function schlossKnopf(){const zu=stand.schloesser.some(s=>s.was==='seite'&&s.ziel===page);return `<button type="button" class="or-macht" data-k="schloss" data-hier-sperren><span class="or-bild">${bild('schloss')}</span><span class="or-macht-text"><strong>Diese Stelle sperren</strong><small>${zu?'Diese Seite ist gerade zu.':'Dann änderst nur noch du sie.'}</small></span></button>`;}
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&schnell&&!schnell.hidden&&!$('dialog[open]')){e.stopPropagation();schnellZu();}});

/* --- „Etwas zeigen“: Der Besitzer tippt eine Stelle an, die Person bekommt genau dort einen Rahmen. --- */
let waehlt=null;
const WAEHLBAR='button,a[href],input,select,textarea,summary,.s-zeile,.panel,.weg,.metric,section[id],h2';
function stelleWaehlen(satz){
 waehlt?.(null);
 return new Promise(fertig=>{
  const hilfe=document.createElement('div');hilfe.className='or-waehlen';hilfe.innerHTML=`<p>${bild('finger')}<span>${esc(satz)}</span></p><button type="button" class="knopf">Abbrechen</button>`;
  const rahmen=document.createElement('div');rahmen.className='or-waehlrahmen';rahmen.hidden=true;document.body.append(hilfe,rahmen);document.body.classList.add('or-waehlt');
  const innen=$('.main-wrap'),starr=innen.inert;innen.inert=false;
  const was=e=>{const el=e.target instanceof Element&&!hilfe.contains(e.target)?e.target.closest(WAEHLBAR):null;return el&&innen.contains(el)?el:null;};
  const zeigen=e=>{const el=was(e),r=el?.getBoundingClientRect();rahmen.hidden=!el;if(el)rahmen.style.cssText=`left:${r.left-5}px;top:${r.top-5}px;width:${r.width+10}px;height:${r.height+10}px`;};
  const halt=e=>{if(hilfe.contains(e.target))return;e.preventDefault();e.stopImmediatePropagation();};
  const klick=e=>{if(hilfe.contains(e.target)){ende(null);return;}halt(e);const el=was(e);if(el)ende(el);};
  const taste=e=>{if(e.key==='Escape'){e.preventDefault();e.stopImmediatePropagation();ende(null);}};
  const weg=()=>ende(null);
  const ende=waehlt=el=>{waehlt=null;for(const [a,f] of [['pointermove',zeigen],['pointerdown',halt],['mousedown',halt],['click',klick],['keydown',taste]])document.removeEventListener(a,f,true);document.removeEventListener('seite',weg);hilfe.remove();rahmen.remove();innen.inert=starr;document.body.classList.remove('or-waehlt');fertig(el);};
  for(const [a,f] of [['pointermove',zeigen],['pointerdown',halt],['mousedown',halt],['click',klick],['keydown',taste]])document.addEventListener(a,f,true);document.addEventListener('seite',weg);
 });
}
async function zeigen(p){
 if(window.rundgang?.laeuft?.())window.rundgang.beenden();
 const el=await stelleWaehlen(`Tipp an, was ${p.name} sehen soll.`);if(!el)return;
 const ziel=window.operatorLive?.zielVon?.(el)||(el.id?'#'+el.id:'');if(!ziel){toast('Diese Stelle kann ich nicht zeigen. Nimm eine daneben.',true);return;}
 mach(null,'zeigen',{person:p.id,seite:page,ziel},p.online?`${p.name} sieht die Stelle gleich mit einem Rahmen.`:`${p.name} sieht das beim nächsten Mal.`);
}

/* ================= 6. Zuschauen und Ansehen als ================= */
let modus=null; // {art:'zuschauen'|'ansicht', id, name, zurueck, …}
/* In beiden Ansichten kann nichts aus Versehen geändert werden: Alles, was schreibt, bleibt schon hier im Browser stehen.
   Bei „Ansehen als“ kommen auch die Daten nur aus dem, was die Person selbst sehen würde. */
const holeEcht=window.fetch.bind(window);
const antwort=(status,wert)=>new Response(JSON.stringify(wert),{status,headers:{'Content-Type':'application/json'}});
window.fetch=(adresse,opt={})=>{
 if(!modus)return holeEcht(adresse,opt);
 const u=new URL(adresse?.url||adresse,location.href),methode=String(opt?.method||adresse?.method||'GET').toUpperCase(),pfad=u.pathname;
 if(u.origin!==location.origin||!pfad.startsWith('/api/')||/^\/api\/(operator|blick|logout|stimme)(\/|$)/.test(pfad))return holeEcht(adresse,opt);
 if(!/^(GET|HEAD)$/.test(methode))return Promise.resolve(antwort(423,{error:modus.art==='ansicht'?'Du siehst die Website gerade nur an. Hier wird nichts gespeichert.':'Du schaust gerade nur zu. Hier wird nichts gespeichert.'}));
 if(modus.art!=='ansicht')return holeEcht(adresse,opt);
 const a=modus.daten,s=a.social;
 if(pfad==='/api/auth')return Promise.resolve(antwort(200,a.auth));
 if(pfad==='/api/state')return Promise.resolve(antwort(200,a.state||{bots:[],time:Date.now()/1000}));
 if(pfad==='/api/social/state')return Promise.resolve(s?antwort(200,s):antwort(403,{error:'Das darf dieser Zugang nicht sehen.'}));
 if(pfad==='/api/social/live')return Promise.resolve(s?antwort(200,{worker:s.worker,connections:s.connections,chat:[],giveaway:s.giveaway,entries:s.entries,pauses:s.pauses,time:Date.now()/1000}):antwort(403,{error:'Das darf dieser Zugang nicht sehen.'}));
 if(pfad==='/api/helper')return Promise.resolve(antwort(200,{ki:false}));
 return Promise.resolve(antwort(403,{error:'In dieser Ansicht ist das nicht dabei.'}));
};
const merkeOrt=()=>({hash:page,hoehe:scrollY,ansicht,bot});
/* Zurück an die alte Stelle. Die Seite lädt vielleicht noch, darum ein paar Versuche. */
function anDieStelle(z){
 setzeAnsicht(z.ansicht);if(z.bot)bot=z.bot;history.replaceState(null,'','#'+z.hash);render();let n=0;
 const fertig=()=>{clearInterval(t);for(const a of ['wheel','touchstart','keydown'])removeEventListener(a,fertig,true);},t=setInterval(()=>{if(page!==z.hash||++n>18){fertig();return;}if(Math.abs(scrollY-z.hoehe)>2)scrollTo({top:z.hoehe,behavior:'instant'});},80);
 for(const a of ['wheel','touchstart','keydown'])addEventListener(a,fertig,{capture:true,passive:true});
}
async function vorbereiten(){
 if(!await darfWeg())return false;$$('form.geaendert').forEach(f=>f.classList.remove('geaendert'));
 if(modus)await modusAus(true);schnellZu(false);konsoleZu();window.helfer?.schliessen?.(false);if(window.rundgang?.laeuft?.())window.rundgang.beenden();
 if(document.body.classList.contains('mobile-nav-open'))$('.mobile-close')?.click();
 return true;
}
let leiste=null,seitenfeed=null;
/* Der Rundgang fängt sonst von selbst an, wenn der Besitzer der Person auf eine neue Seite folgt. */
const ohneRundgang=u=>({...u,preferences:{...u.preferences,tours:[...new Set([...(u.preferences?.tours||[]),'social'])]}});
function rahmenAn(){
 document.body.classList.add('or-modus','or-'+modus.art);
 leiste=document.createElement('div');leiste.className='or-leiste';leiste.setAttribute('role','region');leiste.setAttribute('aria-label',modus.art==='ansicht'?'Ansehen als':'Zuschauen');
 const rahmen=document.createElement('div');rahmen.className='or-rahmen';rahmen.setAttribute('aria-hidden','true');document.body.append(leiste,rahmen);leisteZeichnen();
}
/* zuschauen: Seite der Person folgen, gedrückte Stellen markieren, daneben läuft mit, was passiert. */
async function zuschauen(p){
 if(!p||!await vorbereiten())return;
 const zurueck=merkeOrt();
 try{await post('/api/operator/aktion',{art:'zuschauen',person:p.id});}catch(e){toast(e.message,true);return;}
 modus={art:'zuschauen',id:p.id,name:p.name,zurueck,seite:'',liste:[],fehler:0,offen:false,ab:jetzt(),ich:currentUser};currentUser=ohneRundgang(currentUser);feeds.delete(p.id);
 try{sessionStorage.setItem('or-schaut',p.id);}catch(e){/* Privater Modus */}
 rahmenAn();seitenfeed=document.createElement('aside');seitenfeed.className='or-mitlauf';seitenfeed.setAttribute('aria-label','Was gerade passiert');
 for(const art of ['touchstart','touchmove'])for(const el of [seitenfeed,leiste])el.addEventListener(art,e=>e.stopPropagation(),{passive:true});
 seitenfeed.addEventListener('click',e=>{if(e.target.closest('[data-mitlauf]')){modus.offen=!modus.offen;mitlaufZeichnen();}});
 document.body.append(seitenfeed);starr(true);mitlaufZeichnen();folgen(true);leiste.querySelector('[data-tat]')?.focus({preventScroll:true});
}
/* Die Seite dahinter ist nur zum Schauen: nicht anklickbar, nicht mit der Tastatur erreichbar. */
function starr(an){for(const el of [$('.main-wrap'),$('.sidebar'),$('.mobile-bottom-bar')])if(el)el.inert=an||el===$('.sidebar')&&klein.matches;}
let folgtUhr=0;
async function folgen(erstes=false){
 clearTimeout(folgtUhr);const m=modus;if(m?.art!=='zuschauen')return;
 if(!document.hidden)try{
  const neu=await feedLaden(m.id);if(modus!==m)return;m.fehler=0;
  const p=personVon(m.id);if(p){m.name=p.name;if(p.online&&p.bot&&p.bot!==bot&&seiteVon(p.seite)?.botwahl){bot=p.bot;if(p.seite===page)render();}if(p.online&&p.seite&&p.seite!==page)await folgeSeite(p.seite);}
  if(modus!==m)return;mitlaufZeichnen();leisteZeichnen();
  // Wurde etwas geändert, zählt zuerst das. Danach kommt nur noch, was seitdem gedrückt wurde.
  const geaendert=await nachziehen(m,p),ab=geaendert?p.aenderung.zeit+.3:0;
  if(!erstes)for(const e of neu.filter(x=>x.art==='klick'&&x.zeit>ab).slice(-3)){if(modus!==m)return;await markiere(e);}
 }catch(e){m.fehler++;if(e.status===401)return;leisteZeichnen();}
 if(modus===m)folgtUhr=setTimeout(folgen,m.fehler?3000:800);
}
/* Hat die Person etwas gespeichert (oder du etwas zurückgenommen), zeigt die Seite dahinter gleich den neuen Stand.
   Die geänderte Zeile bekommt den Rahmen. */
const STELLE={befehl:x=>`[data-id="${x}"]`,link:x=>`[data-id="${x}"]`,automatisch:x=>`[data-id="${x}"]`,schutz:x=>`[data-filter="${x}"]`};
async function nachziehen(m,p){
 const a=p?.aenderung,kenn=a?`${a.id} ${a.zurueck} ${a.status}`:'',erstes=m.kenn===undefined,anders=m.kenn!==kenn;if(!anders&&!m.neu)return false;
 const bisher=m.letzte||0;m.kenn=kenn;m.neu=false;let l;
 try{l=liste((await api(`/api/operator/verlauf?person=${encodeURIComponent(m.id)}&anzahl=15`)).eintraege).map(aenderungOrdnen).filter(x=>x.person===m.id);}catch(e){return false;}
 if(modus!==m)return false;aenderungMerken(l);m.letzte=Math.max(bisher,...l.map(x=>x.id));mitlaufZeichnen();if(erstes)return false;
 const neue=l.filter(x=>x.id>bisher).reverse().slice(-3);await auffrischen();
 for(const x of neue){if(modus!==m)return false;await markiere({art:'aenderung',ziel:x.stelle&&STELLE[x.stelle.was]?.(x.stelle.ziel)||'',text:x.text,seite:page});}
 return !!a;
}
async function auffrischen(){
 const hoehe=scrollY,fertig=new Promise(r=>{const w=new MutationObserver(()=>{w.disconnect();r();});w.observe($('#content'),{childList:true});setTimeout(()=>{w.disconnect();r();},1500);});
 try{await refresh(true);}catch(e){return;}await fertig;if(modus)scrollTo({top:hoehe,behavior:'instant'});
}
async function folgeSeite(seite){
 const s=seiteVon(seite);if(!s||!pageAllowed(seite)){modus.fremd=true;return;}
 modus.fremd=false;modus.seite=seite;setzeAnsicht(ansicht!=='allgemein'?s.bereich:ansicht);history.replaceState(null,'','#'+seite);render();scrollTo(0,0);
 for(let i=0;i<20&&page===seite&&(!$('#content').childElementCount||$('#content > .laden'));i++)await new Promise(r=>setTimeout(r,80));
}
/* Wer selbst woandershin geht (Zurück-Taste), ist fertig mit Zuschauen und bleibt dort. */
document.addEventListener('seite',e=>{if(modus?.art==='zuschauen'&&modus.seite&&e.detail!==modus.seite){modus.zurueck={hash:e.detail,hoehe:0,ansicht};setTimeout(()=>modusAus(),0);}});
let marke=null;
/* Diese Knöpfe klappen nur etwas auf. Beim Zuschauen gehen sie hier mit auf und zu, damit beide dasselbe sehen. */
const KLAPPT='#content .s-zeile-knopf,#content .abschnitt-knopf,#content .s-einf-mehr,#content [role=tab],#s-neu';
const finde=ziel=>{const el=ziel&&window.operatorLive?.findeZiel?.(ziel)||null;return el&&$('#app').contains(el)?el:null;};
async function markiere(e){
 markeWeg();const klick=e.art==='klick',hier=!e.seite||e.seite===page;
 // Gerade erst auf die Seite gekommen: Der gedrückte Knopf war vielleicht noch auf der alten.
 let el=finde(e.ziel);
 // Der Knopf steckt in einer Zeile, die hier noch zu ist: erst aufklappen.
 const griff=klick&&hier&&/ > (?!auf$|zu$)/.test(e.ziel)&&el?.closest('#content .s-zeile')?.querySelector('.s-zeile-knopf[aria-expanded=false]');
 if(griff&&griff!==el&&!griff.contains(el)){griff.click();await new Promise(r=>setTimeout(r,60));el=finde(e.ziel)||el;}
 for(let d=el?.closest('details:not([open])');d;d=d.parentElement?.closest('details:not([open])'))if(!el.matches('summary')||d!==el.parentElement)d.open=true;
 if(klick&&hier&&el){
  const soll=/ > (auf|zu)$/.exec(e.ziel)?.[1],ist=el.matches('summary')?el.parentElement.open:el.getAttribute('aria-expanded')==='true';
  if(el.matches('summary'))el.parentElement.open=soll?soll==='auf':!ist;
  else if(el.matches(KLAPPT)&&(!soll||(soll==='auf')!==ist))el.click();
 }
 if(!modus)return;
 const m=document.createElement('div');m.className='or-marke'+(el?'':' ohne');m.innerHTML=`<span class="or-marke-text">${bild(klick?'zeiger':'stift')}<span>${esc(modus.name)}${klick?':':''} ${esc(kurz(e.text,klick?44:80))}</span></span>`;document.body.append(m);marke={el:m,bild:0};
 if(el&&!el.closest('.sidebar,.topbar,.mobile-bottom-bar')){const r=el.getBoundingClientRect(),unten=innerHeight-(klein.matches?120:20);if(r.top<110||r.bottom>unten)scrollTo({top:Math.max(0,scrollY+r.top-innerHeight*.35),behavior:ruhig()?'instant':'smooth'});}
 const folge=()=>{
  if(marke?.el!==m)return;if(el&&!el.isConnected)el=window.operatorLive?.findeZiel?.(e.ziel)||null;
  const r=el?.getBoundingClientRect(),da=!!r?.width&&r.right>0&&r.left<innerWidth;m.classList.toggle('ohne',!da);
  if(da){m.style.cssText=`left:${r.left-6}px;top:${r.top-6}px;width:${r.width+12}px;height:${r.height+12}px`;m.classList.toggle('drunter',r.top<130);const w=m.firstChild.offsetWidth,rand=innerWidth-(klein.matches?0:seitenfeed?.offsetWidth||0);m.classList.toggle('links',r.left+w>rand-14&&r.right>w+8);}else m.style.cssText='';
  marke.bild=requestAnimationFrame(folge);
 };
 folge();marke.uhr=setTimeout(markeWeg,3200);await new Promise(r=>setTimeout(r,650));
}
function markeWeg(){if(!marke)return;cancelAnimationFrame(marke.bild);clearTimeout(marke.uhr);marke.el.remove();marke=null;}
function leisteZeichnen(){
 if(!leiste||!modus)return;const p=personVon(modus.id);
 if(modus.art==='ansicht'){setze(leiste,`<span class="or-leiste-kopf">${kopf(modus.name)}</span><p><strong><i>So sieht es </i>${esc(modus.name)}</strong><span><i>Du kannst dich umsehen. </i>Ändern geht hier nicht.</span></p><button type="button" class="knopf" data-tat="zuschauen_ende">Zurück<i> zu mir</i></button>`);return;}
 const zusatz=p&&(p.art==='timeout'?', hat gerade Pause':p.art==='eingefroren'?', ist eingefroren':p.rundgang?', macht den Rundgang mit Jarvis':p.schreibt?`, schreibt in „${esc(p.schreibt)}“`:p.zuletzt<modus.ab?'<i>. Gleich läuft es live mit …</i>':'');
 const wo=!p||!p.online?'ist gerade nicht da':modus.fehler>1?'Gerade keine Verbindung, ich versuche es weiter':modus.fremd?`ist bei ${esc(p.titel||p.seite)}, das kann ich hier nicht zeigen`:`ist ${p.seite==='start'?'auf der <b>Startseite</b>':`bei <b>${esc(seitenName(p))}</b>`}${zusatz}`;
 setze(leiste,`<span class="or-leiste-kopf">${kopf(modus.name)}</span><p><strong><i>Du schaust </i>${esc(modus.name)}<i> zu</i></strong><span>${wo}</span></p><button type="button" class="knopf" data-tat="zuschauen_ende">Beenden</button>`);
}
function mitlaufZeichnen(){
 if(!seitenfeed||modus?.art!=='zuschauen')return;const p=personVon(modus.id),f=p?passiert(p):[],fragen=stand.anfragen.filter(a=>a.person===modus.id);
 seitenfeed.classList.toggle('offen',!!modus.offen);const letztes=f[0];
 setze(seitenfeed,`<button type="button" class="or-mitlauf-griff ${fragen.length?'fragt':''}" data-k="griff" data-mitlauf aria-expanded="${!!modus.offen}">${bild(fragen.length?'hand':EREIGNISBILD[letztes?.art]||'zeiger')}<span>${fragen.length?`${fragen.length===1?'Eine Änderung wartet':`${fragen.length} Änderungen warten`} auf dich`:letztes?wasPassiert(letztes):'Noch nichts gedrückt'}</span><span class="or-pfeil">${bild('hoch')}</span></button>
 <div class="or-mitlauf-innen" data-k="innen">${fragen.length?`${neinKnoepfe(fragen)}<ul class="or-frageliste" data-k="fragen">${fragen.map(anfrageZeile).join('')}</ul>`:''}${p?`${grenzen(p)}<div class="or-maechte or-kleiner" data-k="maechte">${['timeout','einfrieren','nachricht','zeigen','holen','zurueck'].map(x=>macht(x,p)).join('')}</div>`:''}
 <h2 data-k="titel">Das passiert gerade</h2>${f.length?`<ol class="or-feed" data-k="feed">${f.slice(0,40).map((e,i)=>ereignisZeile(e,'',i<12)).join('')}</ol>`:'<p class="or-leise" data-k="leer">Noch nichts gedrückt.</p>'}</div>`);
 ticken();
}
document.addEventListener('click',e=>{
 // Ein Klick auf die Seite dahinter: kurz sagen, warum nichts passiert.
 if(modus?.art!=='zuschauen'||waehlt||e.target.closest('.or-leiste,.or-mitlauf,dialog,#toast,.or-konsole,.or-waehlen'))return;
 leiste?.classList.remove('stups');void leiste?.offsetWidth;leiste?.classList.add('stups');
});
/* ansehen als: Die ganze Website mit den Rechten der Person, aber nur zum Anschauen. */
async function ansehenAls(p){
 if(!p||!await vorbereiten())return;let daten;const zurueck=merkeOrt();
 try{daten=await api('/api/operator/ansicht?person='+encodeURIComponent(p.id));}catch(e){toast(e.message,true);return;}
 if(!daten?.auth?.user){toast('Das kann ich gerade nicht zeigen.',true);return;}
 eigenes={user:currentUser,katalog:permissionCatalog,data,bot,guildId};modus={art:'ansicht',id:p.id,name:p.name,zurueck,daten};
 currentUser=ohneRundgang({...daten.auth.user,preferences:{...daten.auth.user.preferences,theme:eigenes.user.preferences?.theme,reduced_motion:eigenes.user.preferences?.reduced_motion}});permissionCatalog=daten.auth.permission_catalog||permissionCatalog;
 rahmenAn();knopfZeichnen();applyPreferences();
 try{await refresh(false);}catch(e){data={bots:[]};}
 history.replaceState(null,'','#'+(pageAllowed(zurueck.hash)&&zurueck.hash!=='start'?zurueck.hash:'home'));setzeAnsicht('allgemein');render();scrollTo(0,0);leiste.querySelector('[data-tat]')?.focus({preventScroll:true});
}
/* Ein Druck, und man ist wieder da, wo man vorher war. */
async function modusAus(still=false){
 const m=modus;if(!m)return;modus=null;clearTimeout(folgtUhr);markeWeg();waehlt?.(null);
 document.body.classList.remove('or-modus','or-zuschauen','or-ansicht');leiste?.remove();$('.or-rahmen')?.remove();seitenfeed?.remove();leiste=seitenfeed=null;
 try{sessionStorage.removeItem('or-schaut');}catch(e){/* Privater Modus */}
 if(m.art==='zuschauen'){if(currentUser?.id===m.ich.id)currentUser=m.ich;starr(false);post('/api/operator/aktion',{art:'zuschauen_ende',person:m.id}).catch(()=>{});}
 if(eigenes){currentUser=eigenes.user;permissionCatalog=eigenes.katalog;data=eigenes.data;bot=eigenes.bot;guildId=eigenes.guildId;eigenes=null;applyPreferences();}
 knopfZeichnen();if($('#app').hidden)return;if(!still){anDieStelle(m.zurueck);$('#page-title').focus({preventScroll:true});}
}
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&modus&&!waehlt&&!konsoleOffen()&&!$('dialog[open]'))modusAus();});
addEventListener('pagehide',()=>{if(modus?.art==='zuschauen')holeEcht('/api/operator/aktion',{method:'POST',credentials:'same-origin',keepalive:true,headers:{'Content-Type':'application/json','X-CSRF-Token':csrf},body:JSON.stringify({art:'zuschauen_ende',person:modus.id})}).catch(()=>{});});

/* ================= 7. Befehlszeile ================= */
let konsole=null,kZeilen=[],kAlt=merke.hole('befehle')||[],kStelle=-1,kEntwurf='',kDeutung=null,kWahl=-1,kBasis=null,kVorher=null,kBestaetigt='',kGefragt=0,kZiele=[];
const konsoleOffen=()=>!!konsole&&!konsole.hidden;
function konsoleBauen(){
 konsole=document.createElement('section');konsole.id='or-konsole';konsole.className='or-konsole';konsole.setAttribute('role','dialog');konsole.setAttribute('aria-label','Befehlszeile');konsole.hidden=true;
 konsole.innerHTML=`<div class="or-k-innen"><div class="or-k-zeilen" role="log" aria-live="polite" tabindex="-1"></div>
 <ul class="or-k-vorschlaege" id="or-k-liste" role="listbox" aria-label="Vorschläge"></ul>
 <p class="or-k-vorschau" id="or-k-vorschau"></p>
 <form class="or-k-zeile"><div class="or-k-feld"><span class="or-k-geist" aria-hidden="true"></span><input id="or-k-eingabe" type="text" autocomplete="off" autocapitalize="none" autocorrect="off" spellcheck="false" maxlength="400" enterkeyhint="send" role="combobox" aria-expanded="false" aria-autocomplete="list" aria-controls="or-k-liste" aria-describedby="or-k-vorschau" aria-label="Befehl"></div><button class="or-k-los" aria-label="Ausführen" title="Ausführen">${bild('pfeil')}</button><button type="button" class="or-k-zu" aria-label="Befehlszeile schließen" title="Schließen">${bild('zu')}</button></form></div>`;
 for(const art of ['touchstart','touchmove'])konsole.addEventListener(art,e=>e.stopPropagation(),{passive:true});
 document.body.append(konsole);const ein=$('#or-k-eingabe');
 ein.addEventListener('input',()=>{kStelle=-1;kBasis=null;kLesen();});
 ein.addEventListener('keydown',kTaste);ein.addEventListener('scroll',kGeist);
 $('form',konsole).onsubmit=e=>{e.preventDefault();kLos();};
 $('.or-k-zu',konsole).onclick=()=>konsoleZu();
 $('.or-k-vorschlaege',konsole).addEventListener('pointerdown',e=>{const li=e.target.closest('[data-i]');if(!li)return;e.preventDefault();kEinsetzen(kDeutung.vorschlaege[Number(li.dataset.i)].zeile);ein.focus();});
 konsole.addEventListener('pointerdown',e=>{if(e.target===konsole)konsoleZu();});
 const platz=()=>{const v=window.visualViewport;if(v)konsole.style.setProperty('--unten',Math.max(0,innerHeight-v.height-v.offsetTop)+'px');konsole.style.setProperty('--hoch',(v?.height||innerHeight)+'px');};
 window.visualViewport?.addEventListener('resize',platz);window.visualViewport?.addEventListener('scroll',platz);addEventListener('resize',platz);platz();
}
function konsoleAuf(anfangs=''){
 if(!bin()||eigenes)return;if(!konsole)konsoleBauen();schnellZu(false);$$('.or-blatt').forEach(d=>d.close());
 if(!konsoleOffen()){kVorher=document.activeElement;konsole.hidden=false;document.body.classList.add('or-tippt');if(!kZeilen.length)kSagt('/help zeigt alle Befehle.','leise');}
 const ein=$('#or-k-eingabe');ein.value=anfangs;kStelle=-1;kBasis=null;kBestaetigt='';kLesen();ein.focus();
 if(!stand)laden().then(kLesen);zieleLaden().then(z=>{kZiele=z;if(konsoleOffen())kLesen();});
}
function konsoleZu(){if(!konsoleOffen())return;const drin=konsole.contains(document.activeElement);konsole.hidden=true;document.body.classList.remove('or-tippt');if(drin)(kVorher?.isConnected?kVorher:document.body).focus?.({preventScroll:true});}
const kUmgebung=()=>({personen:stand?.personen||[],seiten:seitenListe(),ziele:kZiele,schloesser:stand?.schloesser||[],punkte:(stand?.punkte||[]).map(p=>({...p,wann:wannGenau(p.zeit),kurz:wannGenau(p.zeit)})),hier:pages[page]?.bereich});
function kLesen(){
 const ein=$('#or-k-eingabe'),z=ein.value,r=kDeutung=deuten(z,kUmgebung());kWahl=-1;kListe();
 const v=$('#or-k-vorschau'),t=!z.trim()||z.trim()==='/'?'':r.fehler||r.vorschau;v.className='or-k-vorschau'+(r.fehler?' fehler':r.gefahr&&r.bereit?' gefahr':'');
 text(v,t?`${r.fehler?'':r.bereit?'Enter: ':''}${t}`:klein.matches?'Tipp einen Befehl oder wähl oben einen aus.':'Tab ergänzt. Pfeil nach oben: letzter Befehl. Esc schließt.');kGeist();
}
function kListe(){
 const ul=$('.or-k-vorschlaege',konsole),v=kBasis||kDeutung.vorschlaege,ein=$('#or-k-eingabe');
 setze(ul,v.slice(0,40).map((x,i)=>`<li role="option" id="or-k-${i}" data-i="${i}" aria-selected="${i===kWahl}"><b>${esc(x.zeigt)}</b><span>${esc(x.satz)}</span></li>`).join(''));ul.hidden=!v.length;ein.setAttribute('aria-expanded',String(!!v.length));
 if(kWahl>=0){ein.setAttribute('aria-activedescendant','or-k-'+kWahl);$('#or-k-'+kWahl)?.scrollIntoView({block:'nearest'});}else ein.removeAttribute('aria-activedescendant');
}
/* Blass hinter dem Getippten steht, was Tab ergänzen würde. */
function kGeist(){
 const ein=$('#or-k-eingabe'),g=$('.or-k-geist',konsole),v=kDeutung?.vorschlaege[0]?.zeile.trimEnd(),z=ein.value;
 const passt=v&&z.trim().length>1&&v.toLowerCase().startsWith(z.toLowerCase())&&v.length>z.length;
 g.innerHTML=passt?`<i>${esc(z)}</i>${esc(v.slice(z.length))}`:'';g.style.transform=`translateX(${-ein.scrollLeft}px)`;
}
function kEinsetzen(z){const ein=$('#or-k-eingabe');ein.value=z;ein.setSelectionRange(z.length,z.length);kBasis=null;kBestaetigt='';kLesen();}
function kTaste(e){
 const ein=e.target;e.stopPropagation();
 if(e.key==='Escape'){e.preventDefault();konsoleZu();return;}
 if(e.key==='Tab'){
  e.preventDefault();const v=kBasis||kDeutung.vorschlaege;if(!v.length)return;
  // Nur ein Vorschlag: gleich ganz ergänzen. Mehrere: jedes Tab geht einen weiter.
  if(v.length===1&&!kBasis){kEinsetzen(v[0].zeile);return;}
  kBasis=v;kWahl=(kWahl+(e.shiftKey?-1:1)+v.length)%v.length;if(e.shiftKey&&kWahl<0)kWahl=v.length-1;
  ein.value=v[kWahl].zeile;const w=kWahl,b=kBasis;kDeutung=deuten(ein.value,kUmgebung());kBasis=b;kWahl=w;kListe();const r=kDeutung;const t=$('#or-k-vorschau');t.className='or-k-vorschau'+(r.gefahr&&r.bereit?' gefahr':'');text(t,r.fehler||r.vorschau&&(r.bereit?'Enter: ':'')+r.vorschau||v[w].satz);$('.or-k-geist',konsole).innerHTML='';return;
 }
 if(e.key==='ArrowUp'||e.key==='ArrowDown'){
  if(!kAlt.length)return;e.preventDefault();if(kStelle<0)kEntwurf=ein.value;
  kStelle=e.key==='ArrowUp'?Math.min(kAlt.length-1,kStelle+1):kStelle-1;if(kStelle<-1)kStelle=-1;const s=kStelle;kEinsetzen(s<0?kEntwurf:kAlt[kAlt.length-1-s]);kStelle=s;return;
 }
}
function kSagt(t,art=''){
 kZeilen.push({t,art,n:Date.now()});kZeilen=kZeilen.slice(-80);if(!konsole)return;const box=$('.or-k-zeilen',konsole);
 const p=document.createElement('p');p.className=art;p.textContent=t;box.append(p);while(box.childElementCount>80)box.firstChild.remove();box.scrollTop=box.scrollHeight;
}
async function kLos(){
 const ein=$('#or-k-eingabe'),z=ein.value.trim();if(!z)return;kBasis=null;kLesen();const r=kDeutung;
 if(z==='/'){return;}
 if(!r.bereit){
  // Fehlt nur noch etwas, wird der Anfang schon richtig hingeschrieben. Dann geht es gleich weiter.
  if(!r.fehler&&r.vorschlaege.length===1){kEinsetzen(r.vorschlaege[0].zeile);return;}
  if(r.fehlt&&!/\s$/.test(ein.value)&&!r.fehler){ein.value+=' ';kLesen();}
  kSagt(r.fehler||r.vorschau||`So geht es: /${r.befehl||'help'} ${r.muster}`,'fehler');return;
 }
 // Vertippt oder erraten, und es hat Folgen: Dann erst zeigen, wie ich es verstanden habe.
 if(r.gefahr&&r.geraten&&!(kBestaetigt===z&&Date.now()-kGefragt<30000)){kBestaetigt=z;kGefragt=Date.now();kSagt(`${r.vorschau} Drück noch einmal Enter, wenn das stimmt.`,'frage');return;}
 kBestaetigt='';kSagt('> '+z,'ich');if(kAlt.at(-1)!==z)kAlt.push(z);kAlt=kAlt.slice(-50);merke.setze('befehle',kAlt);kStelle=-1;ein.value='';kLesen();
 try{const t=await kTun(r);for(const x of [].concat(t||[]))kSagt(...[].concat(x));}catch(e){kSagt(e.message,'fehler');}
}
/* Führt aus und gibt die Antwortzeilen zurück. */
async function kTun(r){
 const w=r.werte,p=w.person,los=async(art,felder,satz)=>{const x=await sende(art,{...(p?{person:p.id}:{}),...felder});return x.abgebrochen?['Nichts gemacht.','leise']:[x.text||satz,'gut'];};
 const danach=async x=>{const y=await x;verlaufLaden();return [y];};
 switch(r.befehl){
  case 'timeout':return [await los('timeout',{sekunden:w.sekunden,grund:w.text||''},`${p.name} hat jetzt ${dauerText(w.sekunden)} Timeout.`)];
  case 'untimeout':return [await los('timeout_ende',{},`${p.name} darf wieder.`)];
  case 'freeze':return [await los('einfrieren',{},`${p.name} ist eingefroren.`)];
  case 'unfreeze':return [await los('auftauen',{},`${p.name} ist aufgetaut.`)];
  case 'kick':return [await los('abmelden',{},`${p.name} ist überall abgemeldet.`)];
  case 'ban':return [await los('sperren',{},`${p.name} ist gesperrt.`)];
  case 'unban':return [await los('entsperren',{},`${p.name} darf sich wieder anmelden.`)];
  case 'watch':if(!p.online)throw Error(`${p.name} ist gerade nicht da.`);konsoleZu();await zuschauen(p);return null;
  case 'als':konsoleZu();await ansehenAls(p);return null;
  case 'tp':return [await los('holen',{seite:w.seite.key},`${p.name} kommt auf ${ganzerName(w.seite.key)}.`)];
  case 'say':return [await los('nachricht',{text:w.text,von:merke.hole('von')||'jarvis'},`An ${p.name}: ${w.text}`)];
  case 'ask':return [await los(w.an?'zustimmung_an':'zustimmung_aus',{},w.an?`Änderungen von ${p.name} warten jetzt auf dein Ja.`:`Änderungen von ${p.name} gelten wieder sofort.`)];
  case 'undo':return danach(los('rueckgaengig',{anzahl:w.anzahl},w.anzahl>1?`${w.anzahl} Änderungen zurückgenommen.`:'Die letzte Änderung ist zurückgenommen.'));
  case 'op':{const rechte=katalog().map(x=>x.id).filter(w.paket.nimmt);return [await los('rechte_zeit',{rechte,paket:w.paket.id,name:w.paket.name,sekunden:w.sekunden},`${p.name} hat jetzt „${w.paket.name}“, ${zeitraum(w.sekunden,w.heute)}.`)];}
  case 'deop':return [await los('rechte_zeit_ende',{},`${p.name} hat wieder nur die normalen Rechte.`)];
  case 'lock':if(istZu(w.ziel))return [[`${w.ziel.text} ist schon abgeschlossen.`,'leise']];return [await los('schloss',{was:w.ziel.art,ziel:w.ziel.id},`Abgeschlossen: ${w.ziel.text}.`)];
  case 'unlock':return [await los('schloss_weg',{id:w.schloss.id},`Wieder offen: ${w.schloss.text}.`)];
  case 'save':return [await los('speichern',{name:w.text||''},'Speicherpunkt gemacht.')];
  case 'load':return danach(los('laden',{id:w.punkt.id},`„${w.punkt.name}“ ist geladen.`));
  case 'stop':return [await los('notaus',{},NOT.notaus.fertig),['Mit /start geht es wieder los.','leise']];
  case 'start':return [await los('notaus_ende',{},NOT.notaus.ende)];
  case 'online':{await laden(true);const da=stand?.personen||[];return da.length?da.map(x=>[`${x.name} (${x.benutzer}): ${x.online?`ist bei ${seitenName(x)}${x.geraet==='handy'?', am Handy':''}`:lageText(x)}`,x.online?'gut':'leise']):[['Hier ist noch niemand außer dir.','leise']];}
  case 'help':{const b=w.befehl;return b?[[`/${b.id}${b.muster?' '+b.muster:''}`,'gut'],b.satz,[`Geht auch mit: ${b.namen.slice(1).join(', ')}`,'leise']]:BEFEHLE.map(x=>`/${x.id}${x.muster?' '+x.muster:''}: ${x.satz}`);}
 }
 return null;
}
/* „/“ oder T öffnet die Befehlszeile, aber nur, wenn gerade nirgends geschrieben wird. */
document.addEventListener('keydown',e=>{
 if(e.defaultPrevented||e.ctrlKey||e.metaKey||e.altKey||e.isComposing||e.repeat||!(e.key==='/'||e.key==='t'||e.key==='T'))return;
 if(!bin()||eigenes||konsoleOffen()||waehlt||$('dialog[open]')||document.activeElement?.closest?.('input,textarea,select,[contenteditable]:not([contenteditable=false])')||$('.or-konsole:not([hidden])'))return;
 e.preventDefault();konsoleAuf(e.key==='/'?'/':'');
});

/* Nach einem Neuladen mitten im Zuschauen: dem Server sagen, dass niemand mehr schaut. */
document.addEventListener('seite',function einmal(){
 if(!bin())return;document.removeEventListener('seite',einmal);let alt=null;try{alt=sessionStorage.getItem('or-schaut');sessionStorage.removeItem('or-schaut');}catch(e){/* Privater Modus */}
 if(alt&&!modus)post('/api/operator/aktion',{art:'zuschauen_ende',person:alt}).catch(()=>{});
});
window.operatorRaum={zuschauen:id=>zuschauen(personVon(id)),ansehenAls:id=>ansehenAls(personVon(id)),beenden:()=>modusAus(),konsole:konsoleAuf,laeuft:()=>modus?.art||''};
if(typeof currentUser!=='undefined'&&bin())laden();
})();
