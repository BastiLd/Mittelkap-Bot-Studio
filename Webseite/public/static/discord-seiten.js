/* Discord: Kanäle, Videos & Streams, Befehle. Gespeichert wird immer mit action('settings', {patch}). */
(function(){
'use strict';
const {passt,suchfeld,kanalName}=enhanceIdPickers.teile;
const anderer=()=>bot==='jarvis'?'ultron':'jarvis',botName=k=>k==='jarvis'?'Jarvis':'Ultron';
const gespeichert=()=>guild()?.settings||{};
/* Ist eine Aufgabe des Bots eingeschaltet? Ohne Leserecht wissen wir es nicht und sagen dann nichts. */
const aufgabeAus=namen=>Array.isArray(gespeichert().features)&&namen.length>0&&!namen.some(n=>gespeichert().features.includes(n));

/* Zeichen der Plattformen: vereinfachte Formen, keine kopierten Logos. */
const PLATTFORM={
 youtube:['YouTube','#c9252d','<rect x="2.5" y="5.5" width="19" height="13" rx="4"/><path d="m10 9.2 5 2.8-5 2.8z" fill="currentColor"/>'],
 twitch:['Twitch','#7443d6','<path d="M5 3.5h14.5v10.2L15.8 17H12l-3 3v-3H5z"/><path d="M11 8v4M15.2 8v4"/>'],
 tiktok:['TikTok','#1b1d21','<path d="M13 4v11.3a3.8 3.8 0 1 1-3.8-3.8"/><path d="M13 4c.3 2.9 2.3 4.7 5.2 4.9"/>'],
 instagram:['Instagram','#b53077','<rect x="4" y="4" width="16" height="16" rx="4.5"/><circle cx="12" cy="12" r="3.7"/><path d="M16.6 7.4h.01"/>'],
 twitter:['X (Twitter)','#1b1d21','<path d="m5.5 5 13 14M18.5 5l-13 14"/>'],
 facebook:['Facebook','#2563c4','<path d="M16.5 4h-1.8a3.6 3.6 0 0 0-3.6 3.6V20M7.6 12.4h7.8"/>'],
 discord:['Discord','#4f5bd5','<path d="M8 6.3c2.6-.7 5.4-.7 8 0l1.3 1.5c1.6 2.5 2.3 5.3 2.2 8.2-1.3 1-2.6 1.6-4.1 1.9l-1-1.8a11 11 0 0 1-4.8 0l-1 1.8C7.1 17.6 5.8 17 4.5 16c-.1-2.9.6-5.7 2.2-8.2z"/><path d="M9.5 12h.01M14.5 12h.01"/>'],
 playstation:['PlayStation','#1f4fb5','<path d="M12 3.5 15 8.7H9z"/><circle cx="18" cy="13.5" r="2.5"/><path d="m3.7 11.2 4.5 4.5m0-4.5-4.5 4.5"/><rect x="9.8" y="16.3" width="4.5" height="4.5"/>'],
 xbox:['Xbox','#1d7431','<circle cx="12" cy="12" r="8.5"/><path d="M7 7.2c3.6 2.6 7 7 8.8 11M17 7.2c-3.6 2.6-7 7-8.8 11"/>'],
 nintendo:['Nintendo','#c4262e','<path d="M10.5 4H8a4 4 0 0 0-4 4v8a4 4 0 0 0 4 4h2.5zM13.5 4H16a4 4 0 0 1 4 4v8a4 4 0 0 1-4 4h-2.5z"/><path d="M7.3 8.5h.01M16.7 14h.01"/>'],
 linktree:['Linktree','#2b7a48','<path d="M12 20.5V15M12 13V3.5M5 8.5h14M7 4.2l10 8.6M17 4.2 7 12.8"/>']
};
const plattformName=k=>PLATTFORM[k]?.[0]||k[0].toUpperCase()+k.slice(1);
function kachel(farbe,form,klasse=''){return `<span class="ds-kachel ${klasse}" ${farbe?`style="--kachel:${farbe}"`:''}>${svgIcon(form)}</span>`;}
const plattformKachel=k=>kachel(PLATTFORM[k]?.[1]||'',PLATTFORM[k]?.[2]||'<circle cx="12" cy="12" r="8"/>','ds-marke');

/* --- Kanal-Liste mit Namen. „__link“ öffnet das Feld für einen eingefügten Link. --- */
const alleKanaele=()=>guild()?.channels||[];
const kanalZu=id=>alleKanaele().find(c=>String(c.id)===String(id));
const kanalText=id=>{const c=kanalZu(id);return c?kanalName(c):`Kanal …${String(id).slice(-4)}`;};
/* Einträge, zu denen es eine Seite gibt, aber keinen Kanal mehr in der Liste (gelöscht oder ein alter Beitrag). */
const kanalFehlt=id=>/^\d+$/.test(id||'')&&alleKanaele().length>0&&!kanalZu(id);
function kanalOptionen(wert,erste,mitLink=true){
 const wahl=String(wert||''),text=alleKanaele().filter(c=>c.sendable&&!c.type.includes('thread')),beitrag=alleKanaele().filter(c=>c.sendable&&c.type.includes('thread'));
 const zeile=c=>`<option value="${esc(c.id)}" ${wahl===String(c.id)?'selected':''}>${esc(idFirst()?c.id+' · '+kanalName(c):kanalName(c))}</option>`;
 return `<option value="">${esc(erste)}</option>${wahl&&!kanalZu(wahl)?`<option value="${esc(wahl)}" selected>${esc(kanalText(wahl))}</option>`:''}${beitrag.length?`<optgroup label="Kanäle">${text.map(zeile).join('')}</optgroup><optgroup label="Beiträge in einem Forum">${beitrag.map(zeile).join('')}</optgroup>`:text.map(zeile).join('')}${mitLink?'<option value="__link">Nicht dabei? Link einfügen …</option>':''}`;
}
/* Liest einen Discord-Link oder eine ID. Der Link muss zu diesem Server gehören. */
function kanalAusText(roh){
 let id=roh.trim();if(!id)throw Error('Füg hier den Link ein oder wähle oben einen Kanal.');
 if(id.includes('/')){
  const m=id.match(/^https:\/\/discord\.com\/channels\/(\d+)\/(\d+)(?:\/\d+)?$/);
  if(!m)throw Error('Das ist kein Kanal-Link. Er beginnt mit https://discord.com/channels/');
  if(m[1]!==guildId)throw Error('Dieser Link gehört zu einem anderen Server.');
  id=m[2];
 }
 if(!/^\d+$/.test(id))throw Error('Das ist kein Kanal-Link. Kopiere ihn in Discord mit „Link kopieren“.');
 return id;
}
const linkFeld=(name,label)=>`<div class="ds-link" hidden><label class="sr-only" for="${name}-link">${esc(label)}: Link aus Discord</label><input type="text" id="${name}-link" name="manual_${name}" placeholder="Link aus Discord einfügen" autocomplete="off" autocapitalize="none" spellcheck="false"><small class="ds-link-text">Halte den Kanal oder Beitrag in Discord gedrückt (am PC: rechte Maustaste). Wähle dann „Link kopieren“.</small></div>`;
function linkPruefen(kasten){
 const input=$('.ds-link input',kasten),text=$('.ds-link-text',kasten);text.dataset.normal??=text.textContent;
 text.classList.remove('schlecht','gut');text.textContent=text.dataset.normal;if(!input.value.trim())return;
 try{const id=kanalAusText(input.value),c=kanalZu(id);text.classList.add('gut');text.textContent=c?`Erkannt: ${kanalName(c)}`:'Link erkannt. Beim Speichern wird geprüft, ob der Kanal passt.';}
 catch(e){text.classList.add('schlecht');text.textContent=e.message;}
}
/* Zeigt einen Fehler direkt am Feld und springt hin. */
function feldFehler(feldEl,text){
 const kasten=feldEl.closest('.feld,.ds-link')||feldEl.parentElement;$('.ds-fehler',kasten)?.remove();
 const p=document.createElement('p');p.className='ds-fehler';p.textContent=text;if(!$('.schlecht',kasten))kasten.append(p);feldEl.setAttribute('aria-invalid','true');
 for(let d=feldEl.closest('details');d;d=d.parentElement.closest('details'))d.open=true;
 feldEl.focus({preventScroll:true});feldEl.scrollIntoView({block:'center'});
 feldEl.addEventListener('input',()=>{p.remove();feldEl.removeAttribute('aria-invalid');},{once:true});
 return Error(text);
}

/* ================= Kanäle ================= */
const KANAL={
 welcome:['Willkommen','Jarvis begrüßt neue Leute.','<path d="M14 4h5v16h-5M4 12h10m-4-4 4 4-4 4"/>',['join_log']],
 farewell:['Abschied','Ultron sagt, wer gegangen ist.','<path d="M10 4H5v16h5M10 12h10m-4-4 4 4-4 4"/>',['leave_log']],
 birthdays:['Geburtstage','Glückwünsche am Geburtstag.','<path d="M4 20h16v-7a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2zM4 15.5c2 1.5 3.3 1.5 5.3 0s3.3-1.5 5.4 0 3.3 1.5 5.3 0M12 11V7.5M12 4v.5"/>',['birthdays']],
 links:['Antworten auf deine Links','Wenn jemand zum Beispiel /youtube tippt.','<path d="M10 14a4 4 0 0 0 6 .4l3-3a4 4 0 0 0-5.7-5.7L12 7M14 10a4 4 0 0 0-6-.4l-3 3a4 4 0 0 0 5.7 5.7L12 17"/>',['links']],
 videos:['Neue YouTube-Videos','Wenn ein neues Video da ist.',PLATTFORM.youtube[2],['notifications'],'youtube'],
 youtube_streams:['YouTube-Livestreams','Wenn auf YouTube ein Stream startet.','<circle cx="12" cy="12" r="2.5"/><path d="M7.5 7.5a6.4 6.4 0 0 0 0 9M16.5 7.5a6.4 6.4 0 0 1 0 9M4.7 4.7a10.3 10.3 0 0 0 0 14.6M19.3 4.7a10.3 10.3 0 0 1 0 14.6"/>',['notifications'],'youtube'],
 twitch:['Twitch-Livestreams','Wenn auf Twitch ein Stream startet.',PLATTFORM.twitch[2],['notifications'],'twitch'],
 tiktok:['Neue TikTok-Videos','Wenn ein neues TikTok da ist.',PLATTFORM.tiktok[2],['notifications'],'tiktok'],
 logs:['Protokoll','Wer kommt, wer geht, was gelöscht wurde. Am besten ein Kanal nur für dein Team.','<path d="M6 3.5h9l3.5 3.5v13.5H6zM9.5 10h5.5M9.5 13.5h5.5M9.5 17h3"/>',['message_logs','server_logs']],
 moderation:['Moderation','Wer Pause bekam oder gesperrt wurde, und warum.','<path d="m12 3 7.5 3.3v5.2c0 4.3-7.5 9-7.5 9s-7.5-4.7-7.5-9V6.3z"/>',[]]
};
const KANAL_GRUPPEN={
 jarvis:[['Für deine Leute',['welcome','birthdays','links']],['Videos & Streams',['videos','youtube_streams','twitch','tiktok']],['Für dein Team',['logs','moderation']]],
 ultron:[['Für deine Leute',['farewell']],['Für dein Team',['moderation','logs']]]
};
function channels(){
 const labels=currentBot().channel_labels||{},stand=Object.fromEntries(Object.entries(settings().channels).map(([k,v])=>[k,v?String(v):'']));
 const eigene=KANAL_GRUPPEN[bot].map(([titel,keys])=>[titel,keys.filter(k=>k in labels)]).filter(g=>g[1].length);
 const bekannt=new Set(eigene.flatMap(g=>g[1])),fremd=Object.keys(labels).filter(k=>!bekannt.has(k)&&KANAL_GRUPPEN[anderer()].some(g=>g[1].includes(k))),rest=Object.keys(labels).filter(k=>!KANAL[k]);
 if(rest.length)eigene.push(['Weitere',rest]);
 const alle=eigene.flatMap(g=>g[1]),name=k=>KANAL[k]?.[0]||labels[k],ersatz=bot==='ultron';
 const text=k=>k==='logs'&&ersatz?'Der Ersatz-Kanal: Er wird benutzt, wenn darüber keiner gewählt ist.':k==='links'?`Wenn jemand zum Beispiel /${gespeichert().command_settings?.youtube?.name||'youtube'} tippt.`:KANAL[k]?.[1]||'';
 /* Sagt ehrlich, ob an dieser Stelle gerade etwas ankommt. */
 function lage(k,wert){
  const [,,,aufgaben=[],plattform]=KANAL[k]||[],q=gespeichert().sources,an=(Array.isArray(q)?q:[]).filter(s=>s.platform===plattform&&s.enabled!==false&&(k!=='youtube_streams'||s.livestreams));
  if(k==='logs'&&ersatz)return kanalFehlt(wert)?['fraglich','Dieser Kanal steht nicht in der Liste. Hast du ihn gelöscht? Dann wähle einen neuen.']:[wert?'gut':'frei',''];
  if(aufgabeAus(aufgaben))return ['aus','Diese Aufgabe ist ausgeschaltet.',pageAllowed('settings')?['settings','Einschalten']:null];
  // Wer eine Plattform gar nicht nutzt, soll hier keine Warnung sehen.
  if(plattform&&Array.isArray(q)&&!an.length)return ['frei',k==='youtube_streams'?'Noch kein YouTube-Kanal mit Livestreams eingetragen.':`Noch kein ${plattformName(plattform)}-Kanal eingetragen.`,pageAllowed('sources')?['sources','Eintragen']:null];
  if(kanalFehlt(wert))return ['fraglich','Dieser Kanal steht nicht in der Liste. Hast du ihn gelöscht? Dann wähle einen neuen.'];
  if(wert)return ['gut',''];
  if(k==='links')return ['frei','Ohne Kanal kommt die Antwort dort, wo gefragt wird.'];
  if(['welcome','farewell','moderation'].includes(k)&&stand.logs)return ['frei',`Kommt gerade in ${kanalText(stand.logs)} an.`];
  if(plattform&&an.length&&an.every(s=>s.channel_id))return ['gut',''];
  if(['twitch','youtube_streams'].includes(k)&&stand.streams)return ['frei',`Kommt gerade in ${kanalText(stand.streams)} an.`];
  if(k==='moderation')return ['offen',ersatz?'Ohne Kanal kann Ultron niemanden pausieren oder sperren. Wähle einen.':'Ohne Kanal kann Jarvis keine Pause beenden und keine Sperre aufheben. Wähle einen.'];
  return ['offen','Hier kommt noch nichts an. Wähle einen Kanal.'];
 }
 $('#content').innerHTML=`<p class="ds-stand" id="kanal-stand" role="status"></p>
 <form id="channels-form" novalidate>${eigene.map(([titel,keys])=>`<section class="panel ds-block"><h2>${esc(titel)}</h2>${keys.map(k=>`<div class="ds-kanal" data-kanal="${esc(k)}">${kachel('',KANAL[k]?.[2]||'<path d="M8 3 6 21M18 3l-2 18M4 9h17M3 15h17"/>')}<div class="ds-kanal-text"><label for="kanal-${esc(k)}">${esc(name(k))}</label><small>${esc(text(k))}</small><p class="ds-lage"></p></div><div class="ds-kanal-wahl"><select id="kanal-${esc(k)}" name="${esc(k)}">${kanalOptionen(stand[k],'Kein Kanal')}</select>${linkFeld(k,name(k))}</div></div>`).join('')}</section>`).join('')}
 ${speichern()}</form>
 ${fremd.length?aufklapp(`Diese Meldungen schickt ${botName(anderer())}`,fremdListe(),{rechts:String(fremd.length)}):''}
 ${aufklapp('Mein Forum fehlt in der Liste',`<p>Ein Forum ist nur eine Sammlung. Der Bot kann nur in einen <strong>Beitrag</strong> darin schreiben.</p><ol class="hilfe-schritte"><li>Mach in Discord einen Beitrag im Forum auf, zum Beispiel „Protokoll“.</li><li>Halte ihn gedrückt (am PC: rechte Maustaste) und wähle „Link kopieren“.</li><li>Wähle hier in der Liste „Nicht dabei? Link einfügen“ und füg den Link ein.</li></ol>`)}`;
 function fremdListe(){
  const dort=data.bots.find(b=>b.bot===anderer())?.guilds?.find(g=>String(g.id)===guildId);
  return `<ul class="ds-fremd">${fremd.map(k=>`<li>${kachel('',KANAL[k][2])}<span><strong>${esc(name(k))}</strong></span><span class="muted">${dort?.settings?.channels?esc(dort.settings.channels[k]?kanalText(dort.settings.channels[k]):'Kein Kanal'):''}</span></li>`).join('')}</ul><button type="button" class="quiet" id="kanal-wechseln">Bei ${botName(anderer())} einstellen</button>`;
 }
 function zeile(k){
  const el=$(`[data-kanal="${k}"]`),select=$('select',el),link=select.value==='__link';
  $('.ds-link',el).hidden=!link;const [art,satz,ziel]=lage(k,link?'x':select.value);
  el.dataset.lage=art;el.classList.toggle('kanal-fehlt',art==='offen'&&!ziel);$('.ds-lage',el).innerHTML=satz?`${esc(satz)}${ziel?` <a href="#${ziel[0]}">${ziel[1]}</a>`:''}`:'';
  return art;
 }
 function zaehlen(){
  const lagen=alle.map(zeile),offen=lagen.filter(a=>a==='offen').length,fraglich=lagen.filter(a=>a==='fraglich').length;
  $('#kanal-stand').innerHTML=offen?`<span class="status-punkt halb" aria-hidden="true"></span><span>${offen===1?'Bei <strong>einer Meldung</strong> kommt noch nichts an.':`Bei <strong>${offen} Meldungen</strong> kommt noch nichts an.`}</span>`:fraglich?`<span class="status-punkt halb" aria-hidden="true"></span><span>${fraglich===1?'Ein Kanal steht':`${fraglich} Kanäle stehen`} nicht mehr in der Liste. Schau unten nach.</span>`:'<span class="status-punkt an" aria-hidden="true"></span><span>Alles, was eingeschaltet ist, kommt an.</span>';
 }
 for(const k of alle){const el=$(`[data-kanal="${k}"]`);$('select',el).onchange=e=>{zaehlen();if(e.target.value==='__link')$('.ds-link input',el).focus();};$('.ds-link input',el).oninput=()=>linkPruefen(el);}
 zaehlen();if($('#kanal-wechseln'))$('#kanal-wechseln').onclick=()=>pickBot(anderer());
 bindForm('#channels-form',async(f,b)=>{
  const patch={channels:{}};
  for(const k of alle){
   let wert=f.elements[k].value;
   if(wert==='__link'){const input=f.elements['manual_'+k];try{wert=kanalAusText(input.value);}catch(e){throw feldFehler(input,e.message);}}
   if(wert!==(stand[k]||''))patch.channels[k]=wert||null;
  }
  if(!Object.keys(patch.channels).length){$$('.ds-link input',f).forEach(i=>i.value='');for(const k of alle)if(f.elements[k].value==='__link')f.elements[k].value=stand[k]||'';zaehlen();return;}
  await action('settings',{patch},b);if(!f.isConnected)return;
  for(const [k,v] of Object.entries(patch.channels)){stand[k]=v||'';f.elements['manual_'+k].value='';f.elements[k].innerHTML=kanalOptionen(v,'Kein Kanal');}
  zaehlen();
 });
}

/* ================= Videos & Streams ================= */
const QUELLEN=['youtube','twitch','tiktok'];
/* Macht aus dem, was jemand einfügt, genau das, was der Bot versteht. Gibt {plattform, konto} zurück oder wirft. */
function kontoLesen(plattform,roh){
 let t=roh.trim();if(!t)throw Error('Füg hier den Link zum Kanal ein.');
 if(/^(?:https?:\/\/)?(?:www\.|m\.)?(?:youtube\.com|youtu\.be|twitch\.tv|(?:vm\.)?tiktok\.com)(?:\/|$)/i.test(t)){
  let u;try{u=new URL(/^https?:/i.test(t)?t:'https://'+t);}catch(e){throw Error('Der Link ist nicht vollständig. Kopiere ihn noch einmal.');}
  const teile=u.pathname.split('/').filter(Boolean).map(decodeURIComponent),host=u.hostname.toLowerCase();
  plattform=host.includes('twitch')?'twitch':host.includes('tiktok')?'tiktok':'youtube';
  const fehlt=Error('Das ist kein Link zu einem Kanal. Öffne das Profil und kopiere dort den Link.');
  if(!teile.length)throw fehlt;
  if(plattform==='youtube'){if(teile[0]==='channel'&&teile[1])t=teile[1];else if(teile[0].startsWith('@'))t=teile[0];else throw Error('Bitte den Link zum Kanal nehmen, nicht zu einem Video. Er sieht so aus: youtube.com/@name');}
  else if(plattform==='tiktok'){if(!teile[0].startsWith('@'))throw fehlt;t=teile[0].slice(1);}
  else{if(teile[0]==='videos')throw fehlt;t=teile[0];}
 }else if(/[/:]/.test(t))throw Error('Dieser Link passt nicht. Es geht mit YouTube, Twitch und TikTok.');
 if(plattform==='youtube'){
  if(/^UC[A-Za-z0-9_-]{22}$/.test(t))return {plattform,konto:t};
  t='@'+t.replace(/^@/,'').replace(/\s+/g,'');if(!/^@[\p{L}\p{N}_.-]{3,30}$/u.test(t))throw Error('So heißt kein YouTube-Kanal. Füg am besten den Link zum Kanal ein.');
  return {plattform,konto:t};
 }
 t=t.replace(/^@/,'').replace(/\s+/g,'');
 if(!(plattform==='tiktok'?/^[A-Za-z0-9_.]{1,24}$/:/^[A-Za-z0-9_]{1,25}$/).test(t))throw Error(`So heißt kein ${plattformName(plattform)}-Kanal. Füg am besten den Link zum Kanal ein.`);
 return {plattform,konto:t.toLowerCase()};
}
const kontoLink=(p,k)=>p==='youtube'?'https://www.youtube.com/'+(k.startsWith('UC')?'channel/':'')+encodeURIComponent(k).replace('%40','@'):p==='twitch'?'https://www.twitch.tv/'+encodeURIComponent(k):'https://www.tiktok.com/@'+encodeURIComponent(k);
const kontoName=(p,k)=>p==='youtube'&&/^UC[\w-]{22}$/.test(k)?'YouTube-Kanal':p==='tiktok'?'@'+k:k;
const minuten=s=>String(Math.round(s/60*100)/100);

function sources(){
 if(bot!=='jarvis'){
  $('#content').innerHTML=`<div class="panel">${leer('Das macht Jarvis','Videos und Streams meldet nur Jarvis. Wechsle zu ihm, dann kannst du hier alles einstellen.',{knopf:'<button type="button" class="primary" id="zu-jarvis">Zu Jarvis wechseln</button>'})}</div>`;
  $('#zu-jarvis').onclick=()=>pickBot('jarvis');return;
 }
 const c=settings(),links={...c.links},keys=Object.keys(links),stand={warten:Number(c.stream_delay_seconds)||0};
 const befehl=k=>c.command_settings?.[k]?.name||currentBot().command_defaults?.[k]?.[0]||k;
 const linkZeile=k=>{const id=feldId('link');return `<div class="ds-profil feld" data-link="${esc(k)}">${plattformKachel(k)}<div><label for="${id}">${esc(plattformName(k))}</label><input id="${id}" type="text" inputmode="url" name="${esc(k)}" value="${esc(links[k])}" placeholder="Link einfügen" autocomplete="off" autocapitalize="none" spellcheck="false" aria-describedby="${id}-b"><small id="${id}-b">Kommt bei /${esc(befehl(k))}</small></div></div>`;};
 const volle=keys.filter(k=>links[k]),leere=keys.filter(k=>!links[k]);
 $('#content').innerHTML=`<section class="panel" id="quellen"><h2>Diese Kanäle behält Jarvis im Blick</h2><p>Gibt es ein neues Video oder einen Stream, schreibt Jarvis es in deinen Discord.</p>
 <form id="sources-form" novalidate><div id="source-list" class="ds-quellen"><button type="button" id="add-source" class="quiet ds-dazu">${svgIcon('<path d="M12 5v14M5 12h14"/>')}Kanal hinzufügen</button></div>${speichern()}</form>
 ${aufklapp('Es kommt keine Meldung an?',`<ol class="hilfe-schritte"><li>Ist der Schalter beim Kanal an?</li><li>Ist ein Discord-Kanal gewählt, in den Jarvis schreiben soll?</li><li>Läuft Jarvis? Wenn er aus ist, sieht er nichts Neues.</li><li>Für Twitch, TikTok und YouTube-Livestreams braucht Jarvis einen eigenen Zugang. Den trägt Basti einmal auf dem Server ein. YouTube-Videos gehen ohne.</li></ol>`)}</section>
 <div class="ds-zwei"><section class="panel"><h2>Deine Links</h2><p>Tippt jemand <strong>/${esc(befehl('youtube'))}</strong>, schickt Jarvis den passenden Link.</p>
 <form id="links-form" novalidate>${volle.length?`<div class="ds-profile">${volle.map(linkZeile).join('')}</div>`:''}${leere.length?aufklapp(volle.length?'Weiteren Link eintragen':'Link eintragen',`<div class="ds-profile">${leere.map(linkZeile).join('')}</div>`,{offen:!volle.length,rechts:String(leere.length)}):''}${speichern()}</form></section>
 <section class="panel"><h2>Bei Livestreams kurz warten</h2><p>So hast du Zeit für Titel und Vorschaubild, bevor alle Bescheid bekommen.</p>
 <form id="delay-form" novalidate>${feld({name:'delay',label:'Wartezeit',typ:'number',wert:minuten(stand.warten),einheit:'Minuten',hilfe:'delay',attr:'min="0" max="1440" step="any" inputmode="decimal"'})}<p class="ds-beispiel" id="warte-beispiel" aria-live="polite"></p>${speichern()}</form></section></div>`;

 /* Karten der Kanäle */
 const liste=$('#source-list'),dazu=$('#add-source'),herkunft=new WeakMap();
 const normalZiel=(p,live)=>c.channels[live?'youtube_streams':p==='youtube'?'videos':p]||(p==='twitch'||live?c.channels.streams:'')||'',kanaeleBekannt=!!gespeichert().channels;
 function karte(s,neu=false){
  const el=document.createElement('article');el.className='ds-quelle'+(neu?' neu':'');herkunft.set(el,s);
  const p=QUELLEN.includes(s.platform)?s.platform:'youtube',id=feldId('quelle'),konto=s.account||'';
  el.innerHTML=`<div class="ds-quelle-kopf"><span class="ds-quelle-zeichen">${plattformKachel(p)}</span><div class="ds-quelle-name"><strong>${esc(neu?'Neuer Kanal':kontoName(p,konto))}</strong>${neu?'':`<a href="${esc(kontoLink(p,konto))}" target="_blank" rel="noopener noreferrer">${esc(plattformName(p))} öffnen</a>`}</div><input type="checkbox" role="switch" class="schalter" name="enabled" aria-label="Diesen Kanal beobachten" ${s.enabled!==false?'checked':''}></div>
  ${neu?`<div class="ds-stuecke" role="radiogroup" aria-label="Plattform">${QUELLEN.map(k=>`<label class="ds-stueck"><input type="radio" name="platform-${id}" value="${k}" ${k===p?'checked':''}><span>${esc(plattformName(k))}</span></label>`).join('')}</div>
  <div class="feld"><div class="feld-kopf"><label for="${id}-k">Link zum Kanal</label></div><input id="${id}-k" type="text" name="account" value="${esc(konto)}" placeholder="Link hier einfügen" autocomplete="off" autocapitalize="none" spellcheck="false"><small>Öffne das Profil und kopiere den Link. Der Name geht auch.</small></div>`:''}
  <div class="feld"><div class="feld-kopf"><label for="${id}-z">Wohin soll Jarvis schreiben?</label></div><select id="${id}-z" name="channel"></select><small class="ds-lage"></small></div>
  <div class="ds-nur-youtube">${schalter({name:'live',label:'Auch Livestreams melden',an:!!s.livestreams})}</div>
  ${aufklapp('Mehr',`${feld({name:'delay',label:'Eigene Wartezeit bei Streams',typ:'number',wert:s.delay_seconds===undefined||s.delay_seconds===null?'':minuten(s.delay_seconds),einheit:'Minuten',platzhalter:'wie unten',hinweis:'Leer lassen: Dann gilt die Wartezeit für alle.',attr:'min="0" max="1440" step="any" inputmode="decimal"'})}${neu?'':`<div class="feld"><div class="feld-kopf"><label for="${id}-k">Link oder Name des Kanals</label></div><input id="${id}-k" type="text" name="account" value="${esc(konto)}" autocomplete="off" autocapitalize="none" spellcheck="false"></div><button type="button" class="textknopf ds-weg">Kanal wegnehmen</button>`}`)}${neu?'<button type="button" class="textknopf ds-weg">Doch nicht</button>':''}`;
  el.dataset.plattform=p;
  const ziel=()=>{
   const pf=el.dataset.plattform,sel=$('[name=channel]',el),alt=sel.options.length?sel.value:String(s.channel_id||''),n=normalZiel(pf,false);
   sel.innerHTML=kanalOptionen(alt,n?`${kanalText(n)} (Standard)`:kanaeleBekannt?'Bitte einen Kanal wählen':'Der normale Kanal',false);
   // Ohne das Recht „Kanäle“ wissen wir nicht, ob es einen normalen Kanal gibt, und behaupten dann nichts.
   const ohne=kanaeleBekannt&&!sel.value,fehlt=ohne&&!n,ohneLive=ohne&&!fehlt&&pf==='youtube'&&$('[name=live]',el).checked&&!normalZiel(pf,true),weg=kanalFehlt(sel.value||n);
   $('.ds-lage',el).textContent=fehlt?'Ohne Kanal kommt nichts an.':ohneLive?'Livestreams kommen so noch nicht an. Wähle hier einen Kanal.':weg?'Dieser Kanal steht nicht in der Liste. Hast du ihn gelöscht? Dann wähle einen neuen.':'';el.classList.toggle('ohne-ziel',fehlt||ohneLive);
  };
  const plattform=k=>{el.dataset.plattform=k;$('.ds-quelle-zeichen',el).innerHTML=plattformKachel(k);$('.ds-nur-youtube',el).hidden=k!=='youtube';const r=$(`[type=radio][value=${k}]`,el);if(r)r.checked=true;ziel();};
  plattform(p);$('[name=channel]',el).onchange=$('[name=live]',el).onchange=ziel;
  $$('[type=radio]',el).forEach(r=>r.onchange=()=>plattform(r.value));
  $('[name=enabled]',el).onchange=e=>el.classList.toggle('aus',!e.target.checked);el.classList.toggle('aus',s.enabled===false);
  // Schon beim Einfügen erkennen. Erst beim Verlassen des Feldes würde die Karte unter dem Klick auf „Speichern“ wegrutschen.
  $('[name=account]',el).oninput=e=>{try{const k=kontoLesen(el.dataset.plattform,e.target.value);if(k.plattform!==el.dataset.plattform)plattform(k.plattform);if(neu)$('.ds-quelle-name strong',el).textContent=kontoName(k.plattform,k.konto);}catch(err){/* Gemeldet wird erst beim Speichern. */}};
  $('.ds-weg',el).onclick=async()=>{if(!neu&&!await ask('Diesen Kanal wegnehmen?',`${kontoName(p,konto)}: Jarvis meldet dann nichts mehr von dort. Danach musst du noch speichern.`,'Wegnehmen'))return;el.remove();leerZeigen();$('#sources-form').formularGeaendert?.();dazu.focus({preventScroll:true});};
  return el;
 }
 function leerZeigen(){const da=$('.ds-quelle',liste);$('.leer',liste)?.remove();if(!da)liste.insertAdjacentHTML('afterbegin',leer('Noch kein Kanal eingetragen','Trag deinen YouTube-, Twitch- oder TikTok-Kanal ein. Dann sagt Jarvis allen Bescheid.',{pose:'zeigen'}));}
 const zeichnen=quellen=>{liste.replaceChildren(...quellen.map(s=>karte(s)),dazu);leerZeigen();};
 zeichnen(Array.isArray(c.sources)?c.sources:[]);
 dazu.onclick=()=>{$('.leer',liste)?.remove();const el=karte({platform:'youtube',account:'',livestreams:false,enabled:true},true);dazu.before(el);$('#sources-form').formularGeaendert?.();el.scrollIntoView({block:'nearest'});$('[name=account]',el).focus({preventScroll:true});};
 bindForm('#sources-form',async(f,b)=>{
  const quellen=[];
  for(const el of $$('.ds-quelle',liste)){
   const input=$('[name=account]',el),alt=herkunft.get(el);let k={plattform:el.dataset.plattform,konto:alt.account};
   if(input.value.trim()!==alt.account||!alt.account)try{k=kontoLesen(el.dataset.plattform,input.value);}catch(e){throw feldFehler(input,e.message);}
   const {channel_id,delay_seconds,livestreams,...o}={...alt,platform:k.plattform,account:k.konto,enabled:$('[name=enabled]',el).checked};
   if(o.platform==='youtube')o.livestreams=$('[name=live]',el).checked;
   const kanal=$('[name=channel]',el).value,w=$('[name=delay]',el);
   if(kanal)o.channel_id=kanal;
   if(w.value!==''||w.validity.badInput){const n=Number(w.value);if(w.validity.badInput||!(n>=0&&n<=1440))throw feldFehler(w,'Bitte eine Zahl von 0 bis 1440 eintragen.');o.delay_seconds=Math.round(n*60);}
   if(quellen.some(q=>q.platform===o.platform&&q.account===o.account))throw feldFehler(input,'Diesen Kanal gibt es hier schon.');
   quellen.push(o);
  }
  const r=await action('settings',{patch:{sources:quellen}},b),neu=guild()?.settings?.sources;
  zeichnen(!r?.waiting&&Array.isArray(neu)&&neu.length===quellen.length?neu:quellen);
 });

 /* Links */
 const linkLesen=input=>{
  let v=input.value.trim();if(!v)return '';
  v=v.replace(/^http:\/\//i,'https://');if(!/^[a-z][a-z0-9+.-]*:\/\//i.test(v))v='https://'+v;
  let u;try{u=new URL(v);}catch(e){u=null;}
  if(!u||u.protocol!=='https:'||!/\.[a-z]{2,}$/i.test(u.hostname)||u.username||u.password||/[\s<>]/.test(v)||v.length>1000)throw feldFehler(input,'Das ist kein richtiger Link. Kopiere ihn am besten aus dem Browser.');
  return v;
 };
 bindForm('#links-form',async(f,b)=>{
  const patch={};for(const k of keys){const input=f.elements[k],v=linkLesen(input);input.value=v;if(v!==(links[k]||''))patch[k]=v;}
  if(!Object.keys(patch).length)return;
  await action('settings',{patch:{links:patch}},b);Object.assign(links,patch);
 });

 /* Wartezeit mit Beispiel */
 const warten=$('#delay-form').elements.delay;
 const beispiel=()=>{const n=Number(warten.value);$('#warte-beispiel').textContent=warten.value===''||!(n>=0&&n<=1440)?'':n<1&&n>0?`Beispiel: Jarvis sieht deinen Stream und wartet noch ${Math.round(n*60)} Sekunden.`:n===0?'Beispiel: Jarvis sieht deinen Stream und schreibt sofort.':`Beispiel: Jarvis sieht deinen Stream um 18:00. Um ${new Date(2026,0,1,18,Math.round(n)).toLocaleTimeString('de-AT',{hour:'2-digit',minute:'2-digit'})} schreibt er es in deinen Discord.`;};
 warten.oninput=beispiel;beispiel();
 bindForm('#delay-form',async(f,b)=>{const n=Number(warten.value);if(warten.value===''||!(n>=0&&n<=1440))throw feldFehler(warten,'Bitte eine Zahl von 0 bis 1440 eintragen.');await action('settings',{patch:{stream_delay_seconds:Math.round(n*60)}},b);});
}

/* ================= Befehle ================= */
function supportedCommands(){return Object.entries(currentBot()?.command_defaults||{}).filter(([key])=>bot==='ultron'?['help','ping','setup','ban','timeout','kick'].includes(key):!['ban','timeout','kick'].includes(key));}
const PRIVAT=['birthday','setup','link','quelle','rollen','ban','unban','timeout','kick','untimeout','reinvite','congratulate'];
/* Diese Antworten sind im Bot immer privat, egal was eingestellt ist. */
const IMMER_PRIVAT=['birthday','setup'];
const BEFEHL_GRUPPEN=[['Für alle',['help','ping','rank']],['Geburtstage',['birthday','congratulate']],['Deine Links',Object.keys(PLATTFORM)],['Moderation',['timeout','untimeout','kick','ban','unban','reinvite']],['Verwaltung',['setup','link','quelle','rollen']]];
/* Andere Wörter, nach denen jemand suchen könnte. */
const SUCHWORTE={help:'hilfe befehle liste',ping:'status läuft online erreichbar',rank:'rang level punkte xp karte',birthday:'geburtstag eintragen',congratulate:'gratulieren glückwunsch',setup:'einstellungen verwaltung',link:'link speichern profil',quelle:'video stream kanal beobachten',rollen:'belohnung level rolle stufe',timeout:'pause timeout stumm mute',untimeout:'pause beenden timeout aufheben',kick:'rauswerfen entfernen kicken',ban:'sperren bannen',unban:'entsperren entbannen',reinvite:'wieder einladen'};
const AUFGABE={rank:'rank',birthday:'birthdays',congratulate:'birthdays',link:'links',quelle:'notifications',rollen:'activity',timeout:'timeout',ban:'ban',unban:'unban',kick:'kick',untimeout:'untimeout',reinvite:'reinvite'};
/* Der Ort wird beim Zeichnen festgehalten: Wer während des Speicherns wechselt, darf nicht den anderen Bot treffen. */
function gemerkt(ort,wert){try{if(wert===undefined)return localStorage.getItem(ort)==='1';if(wert)localStorage.setItem(ort,'1');else localStorage.removeItem(ort);}catch(e){/* Privater Modus: Dann gilt es nur, solange die Seite offen ist. */}return !!wert;}
/* /Mein Befehl -> mein-befehl: Discord erlaubt nur kleine Buchstaben, Zahlen, _ und -. */
const befehlsName=t=>t.toLocaleLowerCase('de').replace(/^[\s/]+/,'').replace(/\s+/g,'-').replace(/[^a-zäöüß0-9_-]/g,'').slice(0,32);

function sichtWahl(key,privat,name){
 const bild=(ich)=>`<span class="ds-chat" aria-hidden="true"><span><b>Lena</b> /${esc(name)}</span><span class="${ich?'nur-ich':''}"><b>${esc(currentBot().name)}</b> Hier ist deine Antwort.${ich?'<i>Das sieht nur Lena.</i>':''}</span>${ich?'':'<span><b>Max</b> Cool, danke!</span>'}</span>`;
 const eine=(wert,titel,text,ich)=>`<label class="ds-sicht"><input type="radio" name="sicht_${esc(key)}" value="${wert}" ${privat===ich?'checked':''}><span class="ds-sicht-text"><strong>${titel}</strong><small>${text}</small></span>${bild(ich)}</label>`;
 return `<div class="feld"><div class="feld-kopf"><span class="feld-name" id="sicht-${esc(key)}">Wer sieht die Antwort?</span></div><div class="ds-sichten" role="radiogroup" aria-labelledby="sicht-${esc(key)}">${eine('false','Alle im Kanal','Jeder kann mitlesen.',false)}${eine('true','Nur die Person selbst','Sonst sieht es niemand.',true)}</div></div>`;
}
function commands(){
 const darf=can('edit.commands'),sieht=darf||can('view.settings'),syncDarf=can('run.sync'),ich=currentBot(),ort=`befehle-neu:${bot}:${guildId}`;
 let offen=gemerkt(ort),form=null;
 const syncZeile=`<section class="ds-sync"><p>Ein Befehl fehlt in Discord oder hat noch den alten Namen?</p><button type="button" id="sync" class="quiet">In Discord aktualisieren</button></section>`;
 if(!sieht){$('#content').innerHTML=`<div class="panel">${syncZeile}</div>`;$('#sync').onclick=e=>abgleichen(e.currentTarget);return;}
 const gesetzt=settings().command_settings||{},vorgaben=ich.command_defaults||{},links=gespeichert().links;
 const wert=k=>{const o=gesetzt[k]||{},d=vorgaben[k];return {name:o.name||d[0],description:o.description||d[1],ephemeral:o.ephemeral??PRIVAT.includes(k),allowed_channel_ids:(o.allowed_channel_ids||[]).map(String),enabled:o.enabled!==false};};
 const alle=supportedCommands().map(([k])=>k),stand=Object.fromEntries(alle.map(k=>[k,wert(k)]));
 const gruppen=BEFEHL_GRUPPEN.map(([t,ks])=>[t,ks.filter(k=>alle.includes(k))]).filter(g=>g[1].length),rest=alle.filter(k=>!BEFEHL_GRUPPEN.some(g=>g[1].includes(k)));if(rest.length)gruppen.push(['Weitere',rest]);
 const istLink=k=>k in PLATTFORM,ohneLink=k=>istLink(k)&&links&&!links[k];
 function zeile(k){
  const w=stand[k],id=feldId('befehl'),fest=k==='setup',aus=aufgabeAus(istLink(k)?['links']:AUFGABE[k]?[AUFGABE[k]]:[]);
  return `<div class="befehl ${w.enabled?'':'aus'}" data-command="${esc(k)}"><details><summary><span class="befehl-name">/${esc(w.name)}</span><span class="befehl-text">${esc(w.description)}</span><span class="befehl-merkmal" hidden></span></summary><div class="befehl-inhalt">
  ${aus?`<p class="ds-hinweis">Diese Aufgabe ist gerade ausgeschaltet. Deshalb gibt es den Befehl im Moment nicht.${pageAllowed('settings')?' <a href="#settings">Zu den Einstellungen</a>':''}</p>`:''}${ohneLink(k)?`<p class="ds-hinweis">Hier fehlt noch dein Link. ${pageAllowed('sources')?'<a href="#sources">Link eintragen</a>':''}</p>`:''}
  <div class="befehl-felder"><div class="feld"><div class="feld-kopf"><label for="${id}-n">Name</label></div><div class="ds-schraeg"><span aria-hidden="true">/</span><input id="${id}-n" type="text" name="name" maxlength="40" value="${esc(w.name)}" autocomplete="off" autocapitalize="none" spellcheck="false"></div><small>Das tippen die Leute ein.</small></div>
  ${feld({name:'description',label:'Kurzer Satz dazu',wert:w.description,hinweis:'Der steht in Discord neben dem Befehl.',attr:'maxlength="100"'})}</div>
  ${IMMER_PRIVAT.includes(k)?'<p class="ds-hinweis">Diese Antwort sieht immer nur die Person selbst.</p>':sichtWahl(k,w.ephemeral,w.name)}
  ${feld({name:'allowed',label:'Wo darf man den Befehl benutzen?',wert:w.allowed_channel_ids.join(', '),hilfe:'allowed'})}
  <button type="button" class="textknopf befehl-zurueck" hidden>Name und Satz wie am Anfang</button></div></details>
  <input type="checkbox" role="switch" class="schalter" name="enabled" aria-label="/${esc(w.name)} einschalten" ${w.enabled?'checked':''} ${fest?'disabled title="Dieser Befehl ist immer an."':''}></div>`;
 }
 const block=([titel,ks])=>{const voll=ks.filter(k=>!ohneLink(k)),leere=ks.filter(ohneLink);return `<section class="panel ds-block befehl-gruppe"><h2>${esc(titel)}</h2>${voll.map(zeile).join('')}${leere.length?aufklapp(voll.length?'Noch ohne Link':'Hier fehlen noch deine Links',leere.map(zeile).join(''),{klasse:'befehl-ohne',rechts:String(leere.length)}):''}</section>`;};
 $('#content').innerHTML=`<div class="ds-kopf">${suchfeld({id:'befehl-suche',label:'Befehl suchen'})}<p class="small muted">${darf?'Tipp auf einen Befehl, um ihn zu ändern.':'Tipp auf einen Befehl, um mehr zu sehen.'}</p></div>
 <section id="sync-ruf" class="ds-ruf" hidden>${figur('jarvis','zeigen')}<div><strong>Discord kennt deine Änderung noch nicht.</strong><p></p></div><button type="button" class="primary" id="sync-jetzt">Jetzt in Discord aktualisieren</button></section>
 <form id="commands-form" novalidate>${gruppen.map(block).join('')}<div class="panel" id="befehl-nichts" hidden>${leer('Diesen Befehl gibt es nicht','Schreib das Wort anders oder schau dir alle an.',{pose:'denken',knopf:'<button type="button" class="quiet" id="befehl-alle">Alle zeigen</button>'})}</div>${speichern()}</form>${syncZeile}`;
 form=$('#commands-form');const karten=$$('.befehl',form),von=el=>el.dataset.command;
 const lesen=el=>{const k=von(el),r=$('input[type=radio]:checked',el);return {name:befehlsName($('[name=name]',el).value).replace(/^-+|-+$/g,''),description:$('[name=description]',el).value.trim(),ephemeral:r?r.value==='true':stand[k].ephemeral,allowed_channel_ids:$('[name=allowed]',el).value.split(/[\s,;]+/).filter(Boolean),enabled:$('[name=enabled]',el).checked};};
 /* Kopfzeile sofort mitändern, damit man sieht, was man tut. */
 function kopf(el){
  const w=lesen(el),d=vorgaben[von(el)],m=$('.befehl-merkmal',el),n=w.allowed_channel_ids.length;
  $('.befehl-name',el).textContent='/'+(w.name||'…');$('.befehl-text',el).textContent=w.description;el.classList.toggle('aus',!w.enabled);
  $('.schalter',el).setAttribute('aria-label',`/${w.name} einschalten`);
  m.hidden=!n;m.textContent=n===1?`Nur in ${kanalText(w.allowed_channel_ids[0])}`:`Nur in ${n} Kanälen`;
  $$('.ds-chat>span:first-child',el).forEach(s=>s.lastChild.textContent=' /'+(w.name||'…'));
  $('.befehl-zurueck',el).hidden=w.name===d[0]&&w.description===d[1];
 }
 karten.forEach(kopf);
 form.addEventListener('input',e=>{const el=e.target.closest('.befehl');if(!el)return;if(e.target.name==='name'){const i=e.target,neu=befehlsName(i.value);if(neu!==i.value){const p=befehlsName(i.value.slice(0,i.selectionStart)).length;i.value=neu;i.setSelectionRange(p,p);}}kopf(el);});
 form.addEventListener('change',e=>{const el=e.target.closest('.befehl');if(el)kopf(el);});
 form.addEventListener('keydown',e=>{if(e.key==='Enter'&&e.target.matches('.befehl [name=name],.befehl [name=description]')&&!form.classList.contains('geaendert'))e.preventDefault();});
 $$('.befehl-zurueck',form).forEach(b=>b.onclick=()=>{const el=b.closest('.befehl'),d=vorgaben[von(el)];$('[name=name]',el).value=d[0];$('[name=description]',el).value=d[1];$('[name=name]',el).dispatchEvent(new Event('input',{bubbles:true}));$('[name=name]',el).focus({preventScroll:true});});

 /* Suche */
 const suche=$('#befehl-suche');
 function suchen(){
  const s=suche.value.trim(),stark=new Map(karten.map(el=>{const k=von(el),w=lesen(el);return [el,s?Math.max(passt(s,`${w.name} ${vorgaben[k][0]} ${SUCHWORTE[k]||''} ${istLink(k)?plattformName(k)+' link':''}`)*2,passt(s,w.description)):9];}));
  const bestes=Math.max(...stark.values()),grenze=!s?1:bestes>=4?4:bestes>=2?2:1;let da=0;
  karten.forEach(el=>{const an=stark.get(el)>=grenze;el.hidden=!an;if(an)da++;});
  $$('.befehl-ohne',form).forEach(d=>{const an=$$('.befehl',d).some(el=>!el.hidden);d.hidden=!an;if(s)d.open=an;});
  $$('.befehl-gruppe',form).forEach(g=>g.hidden=!$$('.befehl',g).some(el=>!el.hidden));$('#befehl-nichts').hidden=!!da;
 }
 suche.oninput=suchen;suche.onkeydown=e=>{if(e.key!=='Enter')return;e.preventDefault();const erste=karten.find(el=>!el.hidden);if(erste&&suche.value.trim()){$('details',erste).open=true;$('summary',erste).focus();}};
 $('#befehl-alle').onclick=()=>{suche.value='';suchen();suche.focus();};

 /* Abgleich mit Discord */
 function ruf(){
  if(!form?.isConnected)return;$('#sync-ruf').hidden=!offen;if(!offen)return;const an=currentBot().online;
  $('#sync-ruf p').textContent=!syncDarf?'Bitte Basti, die Befehle in Discord zu aktualisieren.':an?'Ein Klick, dann stehen die neuen Namen auch dort. Das dauert ein paar Sekunden.':`${ich.name} ist gerade aus. Sobald er läuft, kannst du hier aktualisieren.`;
  $('#sync-jetzt').hidden=!syncDarf;$('#sync-jetzt').disabled=!an;
 }
 async function abgleichen(knopf){try{await action('sync',{},knopf);offen=gemerkt(ort,false);ruf();}catch(e){toast(e.message,true);}}
 ruf();$('#sync').onclick=e=>abgleichen(e.currentTarget);$('#sync-jetzt').onclick=e=>abgleichen(e.currentTarget);

 bindForm(form,async(f,b)=>{
  const patch={},namen={};
  for(const k of Object.keys(vorgaben)){const el=karten.find(x=>von(x)===k),n=el?lesen(el).name:wert(k).name;(namen[n]??=[]).push(k);}
  for(const el of karten){
   const k=von(el),w=lesen(el);
   if(JSON.stringify(w)===JSON.stringify(stand[k]))continue;
   el.hidden=false;
   if(!w.name)throw feldFehler($('[name=name]',el),'Der Befehl braucht einen Namen.');
   if(namen[w.name].length>1)throw feldFehler($('[name=name]',el),`Den Namen /${w.name} gibt es schon. Nimm einen anderen.`);
   if(!w.description)throw feldFehler($('[name=description]',el),'Schreib einen kurzen Satz dazu.');
   if(w.allowed_channel_ids.some(x=>!/^\d+$/.test(x)))throw Error('Bitte die Kanäle noch einmal auswählen.');
   patch[k]=w;
  }
  if(!Object.keys(patch).length)return;
  const neu=Object.entries(patch).some(([k,w])=>w.name!==stand[k].name||w.description!==stand[k].description);
  const r=await action('settings',{patch:{command_settings:patch}},b);Object.assign(stand,patch);
  for(const k of Object.keys(patch)){const el=karten.find(x=>von(x)===k);$('[name=name]',el).value=patch[k].name;kopf(el);}
  if(!neu)return;
  offen=gemerkt(ort,true);if(!f.isConnected)return;ruf();
  if(syncDarf&&!r?.waiting&&currentBot()?.online)setTimeout(async()=>{if(await ask('Gespeichert. Jetzt in Discord aktualisieren?','Die neuen Namen stehen erst nach dem Aktualisieren in Discord. Das dauert ein paar Sekunden.','Jetzt aktualisieren','Später')&&f.isConnected)abgleichen($('#sync-jetzt'));},0);
 });
}
Object.assign(window,{channels,sources,commands,supportedCommands});
})();
