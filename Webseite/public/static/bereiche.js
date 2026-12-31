/* Bereiche (Allgemein, Discord, Social Media), linke Leiste, Startauswahl und Startseite. */
const BEREICHE={
 allgemein:{label:'Allgemein',start:'home',icon:'<path d="m3 11 9-8 9 8v10h-6v-7H9v7H3z"/>',titel:'Allgemein',text:'Alles auf einen Blick.',punkte:['Sehen, ob alles läuft','Freigaben erledigen','Passwort und Farben']},
 discord:{label:'Discord',start:'overview',icon:'<path d="M4 5h16v11H9l-5 4z"/><path d="M9 10.5h.01M12 10.5h.01M15 10.5h.01"/>',titel:'Discord',text:'Alles für deinen Discord-Server.',punkte:['Geburtstage und Punkte','Neue Videos melden','Leuten eine Pause geben'],wofuer:['settings','sources','moderation']},
 social:{label:'Social Media',start:'social',icon:'<rect x="3" y="4" width="18" height="13" rx="2"/><path d="m10 8 5 2.5-5 2.5zM8 21h8"/>',titel:'Social Media',text:'Dein Live-Chat auf Twitch und YouTube.',punkte:['Eigene Befehle','Gewinnspiele','Schutz vor Spam'],wofuer:['social-befehle','social-gewinnspiel','social-schutz']}
};
/* Seiten: bereich, gruppe, icon (SVG-Inhalt), label = Überschrift, text = ein Satz dazu,
   recht = Liste von Rechten (eins davon genügt), wofuer = Seiten zu den drei Punkten, server = braucht einen Discord-Server, render = zeichnet #content. */
const pages={}, pagePermissions={};
function registerPage(key,def){
 pages[key]={bereich:def.area||def.bereich,gruppe:def.group||def.gruppe||'',icon:def.icon||'',label:def.label,titel:def.title||def.titel||def.label,text:def.description||def.text||'',server:!!def.server,botwahl:!!def.botwahl,versteckt:!!def.versteckt,render:def.render};
 pagePermissions[key]=def.permission||def.recht||[];
}
function pageAllowed(key){return Object.hasOwn(pages,key)&&(!pagePermissions[key].length||pagePermissions[key].some(can));}
function svgIcon(shape){return `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${shape}</svg>`;}
/* Discord zeigt sein echtes Logo. Social Media sind mehrere Plattformen, darum bleibt dort das eigene Zeichen. */
function bereichIcon(k){return k==='discord'?plattformLogo(k):svgIcon(BEREICHE[k].icon);}
function studioIcon(key){return svgIcon(pages[key]?.icon||BEREICHE[key]?.icon||'<circle cx="12" cy="12" r="8"/>');}

const D=(key,gruppe,label,text,icon,recht,render,botwahl=true)=>registerPage(key,{bereich:'discord',gruppe,label,text,icon,recht,render,server:true,botwahl});
registerPage('start',{bereich:'allgemein',label:'Bereich wählen',versteckt:true,render:()=>startSeite()});
registerPage('home',{bereich:'allgemein',label:'Start',text:'Was deine Bots können und wie es ihnen gerade geht.',icon:BEREICHE.allgemein.icon,render:()=>homeSeite()});
D('overview','','Übersicht','Dein Discord-Server auf einen Blick.','<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/>',['view.overview','view.analytics'],()=>discordUebersicht(),false);
D('channels','Einrichten','Kanäle','Lege fest, wo die Bots ihre Nachrichten hinschreiben.','<path d="M9 3 7 21M17 3l-2 18M3 9h18M2 16h18"/>',['edit.channels','view.settings'],()=>channels());
D('sources','Einrichten','Videos & Streams','Jarvis meldet deine neuen Videos und Streams im Discord.','<rect x="3" y="5" width="18" height="14" rx="3"/><path d="m10 9 6 3-6 3z"/>',['edit.links','edit.sources','view.settings'],()=>sources());
D('commands','Einrichten','Befehle','Das können deine Leute im Discord eintippen, zum Beispiel /hilfe.','<rect x="2" y="3" width="20" height="18" rx="2"/><path d="m6 8 4 4-4 4m7 0h5"/>',['edit.commands','run.sync','view.settings'],()=>commands());
D('embeds','Einrichten','Nachrichten gestalten','So sehen die Nachrichten der Bots aus.','<path d="M12 20h9M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z"/>',['edit.embeds','send.messages'],()=>renderEmbedsV3(settings()));
// Bei „Einstellungen“ stehen genau die Rechte, zu denen es dort ein Thema gibt. Mit den großen wie edit.embeds wäre die Seite manchmal leer.
D('settings','Einrichten','Einstellungen','Geburtstage, XP, Rollen und was die Bots tun sollen.','<path d="M3 6h18M3 12h18M3 18h18"/><circle cx="8" cy="6" r="2"/><circle cx="16" cy="12" r="2"/><circle cx="10" cy="18" r="2"/>',['view.settings','edit.activity','edit.birthdays','edit.roles','edit.general.funktionen','edit.general.protokoll','edit.general.name','edit.embeds.texte','edit.embeds.farbe','edit.sources.tempo'],()=>configuration());
D('members','Community','Mitglieder','Finde Leute auf deinem Server.','<circle cx="9" cy="8" r="4"/><path d="M2 21v-2a6 6 0 0 1 6-6h2a6 6 0 0 1 6 6v2M16 4a4 4 0 0 1 0 8m3 9v-2a6 6 0 0 0-3-5"/>',['view.members'],()=>communityMembers(),false);
D('moderation','Community','Moderation','Leuten eine Pause geben, sie rauswerfen oder wieder reinlassen.','<path d="m12 2 9 4v6c0 5-9 10-9 10S3 17 3 12V6z"/><path d="m8 12 3 3 5-6"/>',['moderate.ban','moderate.unban','moderate.timeout','moderate.kick','moderate.untimeout','moderate.reinvite','view.logs'],()=>moderation(),false);
D('xp','Community','XP & Events','Punkte vergeben und Doppel-XP starten.','<path d="m12 3 2.7 5.6 6.1.8-4.5 4.2 1.1 6.1L12 16.8l-5.4 2.9 1.1-6.1-4.5-4.2 6.1-.8z"/>',['manage.xp'],()=>xpPage(),false);
D('logs','Community','Protokoll','Was auf deinem Server passiert ist.','<path d="M7 3h10l3 3v15H4V3zM8 9h8m-8 4h8m-8 4h5"/>',['view.logs','run.scan'],()=>logs());
registerPage('access',{bereich:'allgemein',label:'Konto & Aussehen',text:'Dein Passwort, dein Design und wer sonst noch rein darf.',icon:'<circle cx="12" cy="8" r="4"/><path d="M4 21v-1a7 7 0 0 1 7-7h2a7 7 0 0 1 7 7v1"/>',render:()=>renderAccessV3()});

/* Figuren aus Knete. Fehlt ein Bild, erscheint die gezeichnete Fassung. */
function figur(name,pose='hallo',alt=''){
 return `<img class="figur figur-${esc(name)}" src="/static/figuren/${esc(name)}-${esc(pose)}.webp" width="640" height="640" alt="${esc(alt)}" ${alt?'':'aria-hidden="true"'} decoding="async" draggable="false">`;
}
/* Eine Farbe und eine Figur je Thema, überall dieselbe. Die Farben stehen in stil.css, die für ganze Bereiche in studio5.css. */
const THEMEN={befehle:['jarvis','befehl'],reden:['jarvis','ohr'],gewinnspiel:['jarvis','geschenk'],links:['jarvis','zeigen'],automatisch:['jarvis','hoch'],schutz:['ultron','schild'],pausen:['ultron','stopp'],texte:['jarvis','denken'],discord:['jarvis','hallo'],social:['ultron','hallo'],allgemein:['jarvis','froh']};
/* Kacheln auf der Übersicht von Discord. Was es in beiden Bereichen gibt, hat auch dieselbe Farbe: Befehle, Texte, Pausen. */
const DISCORD_KACHELN={channels:['links','Wohin die Bots schreiben.'],commands:['befehle','Was deine Leute eintippen können.'],sources:['automatisch','Neue Videos und Streams melden.'],embeds:['texte','Texte, Farben und Bilder.'],members:['discord','Leute auf deinem Server finden.'],moderation:['pausen','Jemand nervt? Gib ihm eine Pause.'],xp:['gewinnspiel','Punkte vergeben und Doppel‑XP.',['jarvis','froh']],settings:['allgemein','Geburtstage, Rollen und Aufgaben.',['ultron','denken']]};
function discordKachel(k){const [thema,text,bild]=DISCORD_KACHELN[k];return kachel({ziel:k,thema,titel:pages[k].label,text,bild});}
/* Kachel zum Antippen: Überschrift, ein kurzer Satz, unten auf der Kante steht die Figur. „bild“ nimmt eine andere als die vom Thema. */
function kachel({ziel,thema,titel,text,schilder='',bild=THEMEN[thema],attr=''}){
 return `<a class="weg" data-thema="${thema}" href="#${ziel}" ${attr}><span><strong>${esc(titel)}</strong><small>${esc(text)}</small></span>${schilder?`<span class="s-schilder">${schilder}</span>`:''}${figur(...bild)}</a>`;
}
document.addEventListener('error',e=>{const img=e.target;if(!(img instanceof HTMLImageElement)||!img.classList.contains('figur'))return;const holder=document.createElement('span');holder.className=img.className+' figur-ersatz';holder.innerHTML=botArtwork(img.classList.contains('figur-ultron')?'ultron':'jarvis');img.replaceWith(holder);},true);

/* Bewegte Figuren: figur() zeigt immer zuerst das Standbild. Gibt es dazu ein bewegtes Bild, kommt es kurz danach an dieselbe Stelle.
   Das passiert nur, wenn die Figur zu sehen und groß genug ist und Bewegung erlaubt ist, vom Gerät und unter „Konto & Aussehen“.
   Damit eine Seite ruhig bleibt, bewegt sich auf Kacheln und Karten nur die, auf der gerade die Maus oder die Tastatur ist.
   Am Handy gibt es keine Maus: Dort bewegen sich die großen Karten von selbst, die kleinen Kacheln gar nicht.
   Liegt in figuren/bewegt/ eine neue Datei, gehört ihr Name in diese Liste. test_helfer.mjs vergleicht beides. */
const FIGUREN_BEWEGT=['jarvis-befehl','jarvis-denken','jarvis-froh','jarvis-geschenk','jarvis-hallo','jarvis-hoch','jarvis-ohr','jarvis-runter','jarvis-schluessel','jarvis-stecker','jarvis-zeigen','ultron-denken','ultron-froh','ultron-hallo','ultron-schild','ultron-stopp'];
(()=>{
 const BREITE=80,WARTEN=700,ZUGLEICH=6,KARTEN='.weg,.karte-thema',wenig=matchMedia('(prefers-reduced-motion:reduce)'),maus=matchMedia('(hover:hover)'),wurzel=document.documentElement;
 const figuren=new Map(),dateien=new Map(); // <img> -> Stand; Name -> Datei, jede wird nur einmal geholt
 const dran=k=>!k||k.matches(':hover,:focus-visible,:focus-within')||!maus.matches&&!k.matches('.weg');
 const bereit=(img,f)=>f.da&&dran(f.karte)&&img.isConnected&&!document.hidden&&!wenig.matches&&wurzel.dataset.reducedMotion!=='true'&&img.offsetWidth>=BREITE;
 const hole=name=>{if(!dateien.has(name))dateien.set(name,fetch(`/static/figuren/bewegt/${name}.webp`,{credentials:'same-origin',priority:'low'}).then(r=>r.ok?r.blob():null,()=>{dateien.delete(name);return null;}));return dateien.get(name);};
 const alle=()=>{for(const [img,f] of figuren)pruefe(img,f);};
 function pruefe(img,f){
  if(!bereit(img,f)){anhalten(img,f);return;}
  if(!f.url&&!f.uhr&&!f.laedt)f.uhr=setTimeout(()=>{f.uhr=0;bewegen(img,f);},f.karte&&maus.matches?120:WARTEN);
 }
 async function bewegen(img,f){
  if(!bereit(img,f)||[...figuren.values()].filter(x=>x.url||x.laedt).length>=ZUGLEICH)return;
  f.laedt=true;let url='';
  try{
   const datei=await hole(f.name);if(!datei||!bereit(img,f))return;
   // Jede Figur bekommt ihre eigene Adresse. So fängt die Bewegung immer beim ersten Bild an, und das ist das Standbild.
   url=URL.createObjectURL(datei);const probe=new Image();probe.src=url;await probe.decode();
   if(!bereit(img,f)||img.getAttribute('src')!==f.still)return;
   // Das Standbild bleibt im Speicher und „sync“ lässt keine Lücke. Sonst blitzt es beim Tauschen.
   f.halt=new Image();f.halt.src=f.still;f.url=url;img.decoding='sync';img.src=url;
  }catch(e){dateien.set(f.name,Promise.resolve(null));/* Kaputte Datei: Das Standbild bleibt. */}
  finally{f.laedt=false;if(url&&f.url!==url)URL.revokeObjectURL(url);}
 }
 function anhalten(img,f){
  clearTimeout(f.uhr);f.uhr=0;if(!f.url)return;
  const url=f.url;f.url='';if(img.getAttribute('src')===url)img.src=f.still;f.halt=null;URL.revokeObjectURL(url);setTimeout(alle);
 }
 function vergessen(img){const f=figuren.get(img);if(!f)return;auge.unobserve(img);figuren.delete(img);f.da=false;anhalten(img,f);}
 const auge=new IntersectionObserver(liste=>{for(const x of liste){const f=figuren.get(x.target);if(!f)continue;f.da=x.isIntersecting;if(x.target.isConnected)pruefe(x.target,f);else vergessen(x.target);}},{threshold:.15});
 document.addEventListener('load',e=>{
  const img=e.target;if(!(img instanceof HTMLImageElement)||!img.classList.contains('figur'))return;
  const f=figuren.get(img),still=img.getAttribute('src');if(f&&still===f.url)return;
  // Hat eine Seite selbst wieder das Standbild eingesetzt, geht es danach von vorn los.
  if(f&&still===f.still){if(f.url)anhalten(img,f);return;}
  vergessen(img);for(const alt of [...figuren.keys()])if(!alt.isConnected)vergessen(alt);
  const name=still.match(/^\/static\/figuren\/([a-z]+-[a-z]+)\.webp$/)?.[1];if(!FIGUREN_BEWEGT.includes(name))return;
  figuren.set(img,{name,still,karte:img.closest?.(KARTEN)||null,da:false,uhr:0,url:'',laedt:false,halt:null});auge.observe(img);
 },true);
 for(const art of ['pointerover','pointerout','focusin','focusout'])document.addEventListener(art,e=>{if(e.target.closest?.(KARTEN))setTimeout(alle);});
 document.addEventListener('visibilitychange',alle);wenig.addEventListener('change',alle);
 new MutationObserver(alle).observe(wurzel,{attributes:true,attributeFilter:['data-reduced-motion']});
 let uhr=0;addEventListener('resize',()=>{clearTimeout(uhr);uhr=setTimeout(alle,200);});
})();

/* Ansicht: In „Allgemein“ zeigt die Leiste alles; in Discord oder Social Media nur das Eigene. */
let ansicht='allgemein';
try{ansicht=sessionStorage.getItem('ansicht')||'allgemein';}catch(e){/* Privater Modus */}
function setzeAnsicht(next){ansicht=BEREICHE[next]?next:'allgemein';try{sessionStorage.setItem('ansicht',ansicht);}catch(e){/* Privater Modus */}}
function bereichErlaubt(key){return Object.keys(pages).some(p=>pages[p].bereich===key&&!pages[p].versteckt&&pageAllowed(p));}
function bereichStart(key){return pageAllowed(BEREICHE[key].start)?BEREICHE[key].start:Object.keys(pages).find(p=>pages[p].bereich===key&&!pages[p].versteckt&&pageAllowed(p))||'home';}
function geheZu(key,neueAnsicht){if(neueAnsicht)setzeAnsicht(neueAnsicht);if(location.hash.slice(1)===key)render();else location.hash=key;}
document.addEventListener('click',e=>{
 const link=e.target.closest('a[data-bereich],button[data-bereich]');if(!link)return;e.preventDefault();
 const key=link.dataset.bereich;darfWeg().then(ok=>{if(!ok)return;$$('form.geaendert').forEach(f=>f.classList.remove('geaendert'));geheZu(bereichStart(key),key);});
});

let leisteStand='',offeneGruppen=new Set(),leisteSeite='';
function leisteLink(k){return `<a class="nav-link" href="#${k}" data-seite="${k}"><span class="icon">${studioIcon(k)}</span><span>${esc(pages[k].label)}</span></a>`;}
function leisteBauen(){
 // Nur neu bauen, wenn sich wirklich etwas geändert hat. Sonst flackert die Leiste bei jedem Klick.
 const nav=$('#navigation'),sichtbar=Object.keys(pages).filter(k=>!pages[k].versteckt&&pageAllowed(k)&&(ansicht==='allgemein'||pages[k].bereich===ansicht));
 const stand=ansicht+'|'+sichtbar.join(',');
 if(stand!==leisteStand){
  leisteStand=stand;
  const eigene=b=>sichtbar.filter(k=>pages[k].bereich===b);
  if(ansicht==='allgemein'){
   // Discord und Social Media sind hier zwei Aufklapper, damit die Leiste kurz bleibt.
   nav.innerHTML=eigene('allgemein').map(leisteLink).join('')+['discord','social'].filter(b=>eigene(b).length).map(b=>`<div class="nav-gruppe" data-gruppe="${b}"><button type="button" class="nav-kopf" aria-expanded="false"><span class="icon">${bereichIcon(b)}</span><span>${esc(BEREICHE[b].label)}</span></button><div class="nav-inhalt">${eigene(b).map(leisteLink).join('')}</div></div>`).join('');
  }else{
   nav.innerHTML=[...new Set(sichtbar.map(k=>pages[k].gruppe))].map(g=>(g?`<div class="nav-label">${esc(g)}</div>`:'')+sichtbar.filter(k=>pages[k].gruppe===g).map(leisteLink).join('')).join('');
  }
 }
 // Nur beim Seitenwechsel aufklappen. Wer die Gruppe selbst zuklappt, bei dem bleibt sie zu.
 if(page!==leisteSeite&&pages[page]?.bereich!=='allgemein')offeneGruppen.add(pages[page].bereich);
 leisteSeite=page;
 for(const g of $$('.nav-gruppe',nav)){const offen=offeneGruppen.has(g.dataset.gruppe);g.classList.toggle('offen',offen);$('.nav-kopf',g).setAttribute('aria-expanded',String(offen));}
 for(const a of $$('.nav-link',nav)){const on=a.dataset.seite===page;if(a.classList.contains('active')!==on)a.classList.toggle('active',on);if(on)a.setAttribute('aria-current','page');else a.removeAttribute('aria-current');}
 const aktiv=$('.nav-link.active',nav);
 if(aktiv){const n=nav.getBoundingClientRect(),r=aktiv.getBoundingClientRect();if(r.height&&(r.top<n.top||r.bottom>n.bottom))nav.scrollTop+=r.top-n.top-n.height/3;}
}
$('#navigation').addEventListener('click',e=>{const kopf=e.target.closest('.nav-kopf');if(!kopf)return;const g=kopf.parentElement.dataset.gruppe,offen=!offeneGruppen.has(g);if(offen)offeneGruppen.add(g);else offeneGruppen.delete(g);kopf.parentElement.classList.toggle('offen',offen);kopf.setAttribute('aria-expanded',String(offen));});
let serverStand='';
function seitenRahmen(key){
 const p=pages[key];document.body.classList.toggle('is-start',key==='start');document.body.dataset.seite=key;
 if(key!=='start'&&ansicht!=='allgemein'&&p.bereich!==ansicht)setzeAnsicht(p.bereich);
 document.body.dataset.im=p.bereich;
 $$('.bereich-knopf').forEach(b=>{const k=b.dataset.bereich;b.hidden=!bereichErlaubt(k);const on=k===ansicht;b.classList.toggle('active',on);b.setAttribute('aria-pressed',String(on));});
 $('#page-title').textContent=p.titel;$('#page-description').textContent=p.text;
 // „Befehle“ und „Übersicht“ gibt es zweimal. Im Namen des Fensters steht deshalb der Bereich dabei.
 document.title=key==='start'?'Mittelkap Bot-Zentrale':[p.titel,p.bereich==='allgemein'?'':BEREICHE[p.bereich].label,'Mittelkap'].filter(Boolean).join(' · ');
 const guilds=[...new Map(data.bots.flatMap(b=>b.guilds||[]).map(g=>[String(g.id),g])).values()];
 const stand=guilds.map(g=>g.id+g.name).join('|');
 if(stand!==serverStand){serverStand=stand;$('#guild-select').innerHTML=guilds.map(g=>`<option value="${esc(g.id)}">${esc(g.name)}</option>`).join('')||'<option value="">Noch kein Server</option>';}
 $('#guild-select').value=guildId;$('#guild-select').disabled=guilds.length<2;
 // Hängt nur am Bereich, nicht an der Seite. Sonst rutscht die ganze Leiste beim Klicken hoch und runter.
 $('#server-wahl').hidden=ansicht==='social'||!bereichErlaubt('discord')||(ansicht==='allgemein'&&guilds.length<2);
 leisteBauen();
 $('#bot-switch').hidden=!p.botwahl;$$('#bot-switch [data-bot]').forEach(b=>{const on=b.dataset.bot===bot;b.classList.toggle('selected',on);b.setAttribute('aria-pressed',String(on));});
 $('#page-help').hidden=key==='start';
 document.dispatchEvent(new CustomEvent('seite',{detail:key}));
}

/* Wer macht was, in zwei kurzen Sätzen. Steht bei der Auswahl und auf der Startseite. */
const WER_WAS='<span>Jarvis hilft dir und deinen Leuten.</span> <span>Ultron passt auf.</span>';
/* Zu welchen Plattformen ein Bereich gehört. Der Name steht jeweils daneben im Text, darum nur als Bild. */
const logos=k=>k==='allgemein'?'':`<span class="bereich-logos">${(k==='discord'?['discord']:['twitch','youtube']).map(p=>plattformLogo(p)).join('')}</span>`;

/* --- Auswahl nach dem Anmelden --- */
function startSeite(){
 const name=currentUser?.display_name||currentUser?.username||'';
 $('#content').innerHTML=`<div class="start"><header><img src="/static/mark.svg" alt="" width="44" height="44"><div><h1>Hallo ${esc(name)}, wohin möchtest du?</h1><p class="wer-was">${WER_WAS}</p></div></header>
 <div class="start-karten">${['discord','social','allgemein'].filter(bereichErlaubt).map(k=>`<a class="start-karte start-${k}" data-thema="${k}" href="#${bereichStart(k)}" data-bereich="${k}"><span class="start-bild">${logos(k)}${figur(...THEMEN[k])}</span><div class="start-text"><strong>${esc(BEREICHE[k].titel)}</strong><span>${esc(BEREICHE[k].text)}</span><ul>${BEREICHE[k].punkte.filter((p,i)=>!BEREICHE[k].wofuer||pageAllowed(BEREICHE[k].wofuer[i])).map(p=>`<li>${esc(p)}</li>`).join('')}</ul></div></a>`).join('')}</div>
 <p class="start-fuss"><span>Du kannst jederzeit wechseln.</span>${pageAllowed('operator')?'<a class="textknopf" href="#operator">Operator</a>':''}<button type="button" class="textknopf" id="start-logout">Abmelden</button></p></div>`;
 $('#start-logout').onclick=logout;
}

/* --- Startseite im Bereich Allgemein --- */
let sozialStand=null;
async function sozialLaden(){if(!can('social.view'))return null;try{sozialStand=await api('/api/social/live?after=999999999');}catch(e){sozialStand=null;}return sozialStand;}
function statusZeile({name,an,text,ziel,knopf,bild}){
 return `<li class="status-zeile"><span class="status-punkt ${an===null?'halb':an?'an':''}" aria-hidden="true"></span>${bild||''}<div><strong>${esc(name)}</strong><span>${esc(text)}</span></div>${ziel?`<a class="knopf quiet" href="#${ziel}">${esc(knopf||'Öffnen')}</a>`:''}</li>`;
}
/* Was die beiden können, je Bereich vier kurze Zeilen. Vorne steht, wer es macht. */
const KANN={
 discord:[['settings','<path d="M4 20h16M5 20v-7h14v7M5 16.500c2 1.500 3 1.500 4.700 0 1.600 1.500 3 1.500 4.600 0 1.700 1.500 2.700 1.500 4.700 0M12 13V9.500M12 6.500v-1"/>','jarvis','gratuliert zum Geburtstag und begrüßt neue Leute.'],['sources','','jarvis','meldet deine neuen Videos und Streams.'],['xp','','jarvis','vergibt Punkte fürs Mitmachen.'],['moderation','','ultron','gibt Leuten eine Pause oder wirft sie raus, wenn du es willst.']],
 social:[['social-befehle','','jarvis','antwortet auf Befehle wie !discord. Auch auf deine eigenen.'],['social-gewinnspiel','','jarvis','macht Gewinnspiele und lost aus.'],['social-links','','jarvis','schickt deinen Link, wenn du es sagst.'],['social-schutz','','ultron','löscht Spam und gibt Leuten eine Pause.']]
};
function kannKarte(k){
 return `<section class="panel home-kann-karte karte-thema" data-thema="${k}"><div class="thema-kopf"><div><h3>${esc(BEREICHE[k].titel)}</h3>${logos(k)}</div>${figur(...THEMEN[k])}</div>
 <ul>${KANN[k].map(([s,icon,wer,text])=>`<li><span class="icon">${icon?svgIcon(icon):studioIcon(s)}</span><span><b>${wer==='jarvis'?'Jarvis':'Ultron'}</b> ${esc(text)}</span></li>`).join('')}</ul>
 <div class="button-row"><a class="knopf primary" href="#${bereichStart(k)}" data-bereich="${k}">Zu ${esc(BEREICHE[k].titel)}</a>${k==='social'&&can('social.view')?'<button type="button" class="quiet" data-rundgang="social">Jarvis zeigt dir alles</button>':''}</div></section>`;
}
async function homeSeite(){
 // Beim Auffrischen im Hintergrund bleibt das Alte stehen, bis das Neue da ist.
 if(!$('#content .home-kopf'))$('#content').innerHTML='<div class="panel laden">Einen Moment …</div>';
 const social=await sozialLaden();if(page!=='home')return;
 const bots=['jarvis','ultron'].map(k=>data.bots.find(b=>b.bot===k)).filter(Boolean),beispiel=data.bots.some(b=>b.guilds?.some(g=>g.example));
 const zeilen=bots.map(b=>statusZeile({name:`${b.name} im Discord`,an:b.online,text:b.online?'Läuft und ist verbunden.':b.updated?`Ist gerade aus. Zuletzt aktiv: ${vorZeit(b.updated)}`:'War noch nie an.'}));
 const verbunden=p=>(social?.connections||[]).filter(c=>c.platform===p&&c.status==='verbunden');
 if(social){
  const istLive=Object.values(social.worker?.live||{}).some(x=>x?.live);
  zeilen.push(statusZeile({name:'Live-Chat-Bot',an:!!social.worker?.online,text:social.worker?.online?(istLive?'Läuft und ist in deinem Chat dabei.':'Läuft und wartet auf deinen Stream.'):'Ist gerade aus.'}));
  for(const [p,label] of [['twitch','Twitch'],['youtube','YouTube']]){
   const kanal=verbunden(p).find(c=>c.role==='kanal'),live=social.worker?.live?.[p]?.live;
   zeilen.push(statusZeile({name:label,bild:plattformLogo(p),an:kanal?true:null,text:kanal?(live?`Du bist live${kanal.account_name?` als ${kanal.account_name}`:''}.`:`Verbunden${kanal.account_name?` mit ${kanal.account_name}`:''}.`):'Noch nicht verbunden.',ziel:pageAllowed('social-verbinden')?'social-verbinden':'',knopf:kanal||!can('social.verbinden.'+p)?'Ansehen':'Verbinden'}));
  }
 }
 const offen=[];
 if(beispiel)offen.push(['overview','Discord-Bots einmal starten','Bis dahin siehst du einen Beispiel-Server.']);
 // Freigeben kann nur, wer auch verbinden darf. Läuft schon eine Plattform, ist die andere freiwillig.
 const kanalDa=p=>verbunden(p).some(c=>c.role==='kanal'),einer=['twitch','youtube'].some(kanalDa),darfFrei=p=>can('social.verbinden.'+p)||can('social.zugang');
 if(social)for(const [p,name,text] of [['twitch','Twitch','Dann antworten die beiden im Chat, und Jarvis kann deine Streams im Discord melden.'],['youtube','YouTube','Dann klappt es auch in deinen YouTube-Streams.']])
  if(!kanalDa(p)&&darfFrei(p))offen.push(['freigaben',`${name} freigeben`,einer?`Wenn du willst. Dann klappt es auch in deinen ${name}-Streams.`:text,p,einer]);
 const schnell=[
  {ziel:'social-probe',thema:'reden',titel:'Ausprobieren',text:'Schreib mit den beiden, ohne live zu sein.'},
  ...(can('social.gewinnspiel.starten')?[{ziel:'social-gewinnspiel',thema:'gewinnspiel',titel:'Gewinnspiel starten',text:'Preis eintragen und los.'}]:[]),
  {ziel:'embeds',thema:'texte',titel:'Nachrichten gestalten',text:'Texte, Farben und Bilder für Discord.'},
  pageAllowed('operator')?{ziel:'operator',thema:'allgemein',titel:'Operator',text:'Sehen, was andere gerade machen.',bild:['ultron','froh']}:{ziel:'hilfe',thema:'allgemein',titel:'Hilfe',text:'Alles einfach erklärt.',bild:['ultron','froh']}
 ].filter(x=>pageAllowed(x.ziel));
 const fehlt=offen.filter(([k])=>pageAllowed(k)),muss=fehlt.filter(x=>!x[4]);
 const kann=['discord','social'].filter(bereichErlaubt);
 const allesAn=bots.every(b=>b.online)&&(!social||social.worker?.online),satz=!zeilen.length&&!kann.length?'Für dich ist noch nichts freigegeben. Basti kann das ändern.':muss.length>1?'Ein paar Dinge fehlen noch. Danach läuft alles.':muss.length?'Eine Sache fehlt noch. Danach läuft alles.':social&&!einer&&!fehlt.length?'Dein Kanal ist noch nicht verbunden. Das kann Basti machen.':can('social.view')&&!social?'Der Live-Chat-Bot antwortet gerade nicht. Schau gleich noch einmal.':allesAn?'Alles ist eingerichtet und läuft.':'Alles ist eingerichtet. Gerade sind aber nicht alle Bots an.';
 // Was noch fehlt, bleibt eine ruhige Liste ohne Farbe.
 const wege=liste=>`<div class="wege wege-breit">${liste.map(([k,t,x,tab])=>`<a class="weg" href="#${k}" ${tab?`data-freigabe="${tab}"`:''}><span class="icon">${tab?plattformLogo(tab):studioIcon(k)}</span><span><strong>${esc(t)}</strong><small>${esc(x)}</small></span></a>`).join('')}</div>`;
 $('#content').innerHTML=`<div class="home-kopf"><div><h2>Hallo ${esc(currentUser?.display_name||currentUser?.username||'')}!</h2><p>${satz}</p></div><div class="home-figuren">${figur('jarvis','hallo','Jarvis winkt')}${figur('ultron','hallo','Ultron winkt')}</div></div>
 ${fehlt.length?`<section class="home-fehlt"><h2>${muss.length?'Das fehlt noch':'Das geht auch noch'}</h2>${wege(fehlt)}</section>`:''}
 ${kann.length?`<section class="home-kann" id="h-kann"><h2>Das können Jarvis und Ultron</h2><p class="wer-was">${WER_WAS}</p><div class="grid-2">${kann.map(kannKarte).join('')}</div></section>`:''}
 <div class="grid-2">${zeilen.length?`<section class="panel"><h2>So steht es gerade</h2><ul class="status-liste">${zeilen.join('')}</ul></section>`:''}
 ${schnell.length?`<section class="panel"><h2>Schnell erledigt</h2><div class="wege wege-zwei">${schnell.map(kachel).join('')}</div></section>`:''}</div>`;
}
$$('.bereich-knopf').forEach(b=>{const k=b.dataset.bereich,kurz=b.closest('.bereiche-oben')&&k==='social'?'Social':BEREICHE[k].label;b.innerHTML=`${bereichIcon(k)}<span>${esc(kurz)}</span>`;b.setAttribute('aria-label',BEREICHE[k].label);});
