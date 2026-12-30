'use strict';
/* Kern: Anmeldung, Daten vom Server, Aufträge an die Bots, Seitenwechsel. Seiten stehen in eigenen Dateien. */
const $ = (q, node=document) => node.querySelector(q);
const $$ = (q, node=document) => [...node.querySelectorAll(q)];
const esc = value => String(value ?? '').replace(/[&<>"']/g, c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const number = n => Number(n || 0).toLocaleString('de-AT');
let csrf='', configured=false, currentUser=null, permissionCatalog=[], data={bots:[]}, bot='jarvis', guildId='', page='start', toastTimer;

async function api(path, options={}) {
 const {zweiterVersuch,...init}=options,schluessel=csrf,stopp=new AbortController(),uhr=setTimeout(()=>stopp.abort(),40000);let res,raw;
 try{res=await fetch(path,{credentials:'same-origin',signal:stopp.signal,...init,headers:{'Content-Type':'application/json','X-CSRF-Token':csrf,...init.headers}});raw=await res.text();}
 catch(e){throw Error(stopp.signal.aborted?'Die Antwort dauert gerade zu lange. Bitte versuch es gleich noch einmal.':navigator.onLine===false?'Du hast gerade kein Internet. Bitte prüfe deine Verbindung.':'Die Bot-Zentrale ist nicht erreichbar. Bitte prüfe dein Internet und versuch es noch einmal.');}
 finally{clearTimeout(uhr);}
 let value={};
 if(raw){try{value=JSON.parse(raw);}catch(e){value={error:null};}}
 // Kein Fehler, sondern ein Zustand: Pause, nur schauen oder gesperrt (423) und „erst fragen“ (202). operator-live.js sagt es der Person.
 if(res.status===423||(res.status===202&&value.wartet===true)){
  const e=Error(value.error||(res.status===202?'Das wartet jetzt auf die Zustimmung.':'Das geht gerade nicht.'));e.status=res.status;e.wartet=res.status===202;window.operatorLive?.sonderAntwort(e,value,path,init.method||'GET');throw e;
 }
 if(!res.ok){
  // Eine alte Antwort, die erst nach dem neuen Anmelden eintrifft, darf niemanden wieder hinauswerfen.
  if(res.status===401&&path!=='/api/login'&&schluessel===csrf)anmeldungAbgelaufen(value);
  // In einem anderen Tab neu angemeldet: den neuen Schlüssel holen und dasselbe noch einmal senden.
  if(res.status===403&&init.method&&currentUser&&!zweiterVersuch&&/Anmeldung gilt nicht mehr/.test(value.error||'')){
   const auth=await api('/api/auth');if(auth.authenticated&&auth.user?.id===currentUser.id){csrf=auth.csrf;return api(path,{...init,zweiterVersuch:true});}
  }
  const down={502:1,503:1,504:1}[res.status]&&!value.error;
  const error=Error(value.error || (down?`Die Bot-Zentrale antwortet gerade nicht (Fehler ${res.status}). Sie startet vielleicht noch. Bitte in einer Minute noch einmal versuchen.`:`Das hat nicht geklappt (Fehler ${res.status}).`));
  error.status=res.status;throw error;
 }
 if(!raw||value.error===null)throw Error('Die Bot-Zentrale hat keine richtige Antwort geschickt. Bitte lade die Seite neu.');
 return value;
}
function requestKey(){if(window.crypto?.randomUUID)return crypto.randomUUID();const bytes=new Uint8Array(16);(window.crypto||{getRandomValues:a=>a.map(()=>Math.random()*256|0)}).getRandomValues(bytes);return [...bytes].map(b=>b.toString(16).padStart(2,'0')).join('');}
const post=(path,value)=>api(path,{method:'POST',body:JSON.stringify(value)});
function toast(text,error=false){if(window.operatorLive?.schonGesagt(text,error))return;clearTimeout(toastTimer);const el=$('#toast');el.setAttribute('role',error?'alert':'status');el.classList.toggle('error',error);el.hidden=false;el.textContent=text;
 // Offene Fenster liegen über allem. Der Hinweis zieht dann mit hinein, sonst sieht ihn niemand.
 const oben=$$('dialog[open]').pop()||document.body;if(el.parentElement!==oben)oben.append(el);
 toastTimer=setTimeout(()=>el.hidden=true,error?14000:6000);}
function currentBot(){return data.bots.find(x=>x.bot===bot);}
function guild(){return currentBot()?.guilds?.find(g=>String(g.id)===guildId);}
function settings(){return {features:[],channels:{},links:{},messages:{},...(guild()?.settings || {})};}
async function pickBot(next){if(next===bot)return;if(!await darfWeg())return;bot=next;render();}
function buttonBusy(button,value){if(button)button.disabled=value;}
function badge(online){return `<span class="badge ${online?'':'offline'}">${online?'Läuft':'Aus'}</span>`;}
function empty(title,text){return `<div class="panel">${leer(title,text)}</div>`;}
function channelOptions(value,first='Kein Kanal'){
 const channels=guild()?.channels || [];
 let out=`<option value="">${esc(first)}</option>`;
 for(const ch of channels.filter(c=>c.sendable)){out+=`<option value="${esc(ch.id)}" ${String(value||'')===String(ch.id)?'selected':''}>${ch.type.includes('thread')?'↳':'#'} ${esc(idLabel(ch.name,ch.id))}</option>`;}
 if(value&&!channels.some(c=>String(c.id)===String(value)))out+=`<option value="${esc(value)}" selected>Kanal ${esc(value)}</option>`;
 return out;
}
/* Nach dem Laden wird neu gezeichnet, außer jemand hat gerade etwas eingetippt und noch nicht gespeichert. */
async function refresh(renderPage=true){
 const account=currentUser?.id,next=await api('/api/state');if(currentUser?.id!==account)return;
 data=next;const known=data.bots.flatMap(b=>b.guilds||[]).map(g=>String(g.id));if(!known.includes(guildId))guildId=known[0]||'';
 if(renderPage)render();
}
/* Schickt einen Auftrag an Jarvis oder Ultron und wartet auf das Ergebnis.
   Ist der Bot aus, bleiben Einstellungen liegen und gelten beim nächsten Start: {waiting:true}. */
async function action(kind,payload,button){
 if(!guild())throw Error('Bitte wähle zuerst links deinen Server aus.');
 buttonBusy(button,true);
 try{
  const queued=await post('/api/actions',{bot,guild:guild().id,kind,payload,request_key:requestKey()});
  if(queued.waiting){toast(`Gemerkt. ${currentBot().name} übernimmt es, sobald er wieder läuft.`);await refresh(false);return {waiting:true,title:'Gemerkt'};}
  toast(kind==='scan'?'Der Verlauf wird gelesen. Das kann etwas dauern.':'Einen Moment …');
  for(let i=0;i<120;i++){
   await new Promise(r=>setTimeout(r,i<5?600:1000));
   const done=await api('/api/actions/'+queued.id);
   if(['pending','running'].includes(done.status))continue;
   if(done.status!=='done')throw Error(done.result?.text || 'Das hat nicht geklappt.');
   // Moderation zeigt ihr Ergebnis selbst auf der Seite.
   if(kind==='settings')toast('Gespeichert.');else if(kind==='sync')toast('In Discord aktualisiert.');else if(kind!=='moderation')toast([done.result?.title,done.result?.text].filter(Boolean).join(' · '));
   await refresh(false);return done.result;
  }
  toast('Das dauert länger als sonst. Es läuft im Hintergrund weiter.');
 }finally{buttonBusy(button,false);}
}
/* Nach erfolgreichem Speichern gilt der Stand als sauber. */
function bindForm(selector,fn){
 const form=typeof selector==='string'?$(selector):selector;if(!form)return;formularBeobachten(form);
 form.onsubmit=async e=>{
  e.preventDefault();if(form.dataset.laeuft)return; // Ein Doppelklick darf nichts zweimal abschicken.
  form.dataset.laeuft='1';
  try{await fn(form,e.submitter);delete form.dataset.laeuft;form.formularGespeichert?.();}
  catch(err){
   delete form.dataset.laeuft;if(err.wartet){form.formularGespeichert?.();const s=$('.speichern-status',form);if(s)s.textContent='Wartet auf Zustimmung';return;}
   toast(err.message,true);form.formularGeaendert?.();
  }
 };
}
/* gefahr: Dann ist „Abbrechen“ der auffällige Knopf. Wer schnell tippt, soll nichts verlieren. */
function ask(title,text,label='Bestätigen',cancel='Abbrechen',gefahr=false){
 const dialog=$('#confirm-dialog');dialog.antwort?.(false);
 return new Promise(resolve=>{
  const antwort=dialog.antwort=ja=>{dialog.antwort=null;if(dialog.open)dialog.close();resolve(ja);};
  $('#confirm-title').textContent=title;$('#confirm-text').textContent=text;$('#confirm-yes').textContent=label;$('#confirm-cancel').textContent=cancel;
  $('#confirm-yes').className=gefahr?'quiet':'primary';$('#confirm-cancel').className=gefahr?'primary':'quiet';
  $('#confirm-yes').onclick=()=>antwort(true);$('#confirm-cancel').onclick=()=>antwort(false);
  // Auch Esc oder ein Schließen von außen ist eine Antwort. Sonst wartet der Aufrufer für immer.
  dialog.onclose=()=>{if(!dialog.open)dialog.antwort?.(false);};
  dialog.showModal();
 });
}
async function darfWeg(){return !ungespeichert()||ask('Noch nicht gespeichert','Du hast auf dieser Seite etwas geändert. Wenn du jetzt gehst, ist die Änderung weg.','Trotzdem gehen','Hier bleiben',true);}

/* Läuft die Anmeldung mitten in der Arbeit ab, bleibt die Seite dahinter stehen. Nach dem Anmelden geht es dort weiter. */
let unterbrochen=null,rausgeworfen=false;
function angefangen(){return ungespeichert()||$$('input,textarea',$('#content')).some(e=>!['checkbox','radio','hidden','search'].includes(e.type)&&e.value!==e.defaultValue);}
/* „antwort“ kommt vom Server und sagt, ob der Besitzer die Person abgemeldet hat. Kennt der Aufrufer sie nicht, fragt die Seite selbst nach. */
function anmeldungAbgelaufen(antwort){
 const neu=$('#login').hidden;if(currentUser)unterbrochen=currentUser.id;if(antwort)rausgeworfen=!!antwort.signed_out;showLogin(true);
 if(antwort||!neu)return;
 // Bis der Grund da ist, bleibt der Satz leer. Sonst steht kurz etwas Falsches da.
 const satz=$('#login-description'),zeigen=()=>{satz.style.visibility='';};satz.style.visibility='hidden';setTimeout(zeigen,1500);
 fetch('/api/auth',{credentials:'same-origin'}).then(r=>r.json()).then(a=>{if(a.signed_out&&!$('#login').hidden){rausgeworfen=true;anmeldeSatz(true);}}).catch(()=>{/* Dann bleibt es beim üblichen Satz. */}).finally(zeigen);
}
function anmeldeSatz(hasPassword){
 $('#login-title').textContent=!hasPassword?'Erste Einrichtung':unterbrochen||rausgeworfen?'Bitte noch einmal anmelden':'Willkommen zurück';
 const grund=rausgeworfen?'Du wurdest abgemeldet. Melde dich einfach wieder an.':unterbrochen?'Deine Anmeldung ist abgelaufen.':'';
 $('#login-description').textContent=!hasPassword?'Lege ein Passwort für das Hauptkonto „basti“ fest. Weitere Zugänge kannst du später anlegen.':grund?grund+(unterbrochen&&angefangen()?' Was du gerade geschrieben hast, ist noch da.':''):'Melde dich mit deinem Namen und deinem Passwort an.';
}
function showLogin(hasPassword){
 const neu=$('#login').hidden;configured=hasPassword;$$('dialog[open]').forEach(d=>d.close());document.body.classList.remove('is-start');document.documentElement.classList.add('anmeldung');
 $('#warten').hidden=true;$('#app').hidden=true;$('#login').hidden=false;
 anmeldeSatz(hasPassword);
 $('#username').readOnly=!hasPassword;$('#username-help').textContent=hasPassword?'Den Namen hast du von Basti bekommen.':'Dieses erste Konto darf alles.';
 if(!hasPassword)$('#username').value='basti';else if(unterbrochen)$('#username').value=currentUser.username;else if(!$('#username').value)try{$('#username').value=localStorage.getItem('letzter-name')||'';}catch(e){/* Privater Modus */}
 $('#password').minLength=hasPassword?0:12;
 $('#repeat-label').hidden=hasPassword;$('#password-repeat').required=!hasPassword;$('#password').autocomplete=hasPassword?'current-password':'new-password';
 $('#login-submit').textContent=hasPassword?'Anmelden':'Passwort festlegen';
 // Am Computer gleich lostippen. Am Handy würde sonst die Tastatur das halbe Bild verdecken.
 if(neu&&matchMedia('(pointer:fine)').matches)$($('#username').value?'#password':'#username').focus();
}
function appZeigen(){$('#warten').hidden=true;$('#login').hidden=true;document.documentElement.classList.remove('anmeldung');$('#app').hidden=false;}
async function signedIn(auth){
 csrf=auth.csrf||csrf;const weiter=unterbrochen&&unterbrochen===auth.user.id;rausgeworfen=false;currentUser=auth.user;permissionCatalog=auth.permission_catalog||[];applyPreferences();
 if(weiter&&angefangen()){
  unterbrochen=null;history.replaceState(null,'','#'+page);appZeigen();seitenRahmen(page);refresh(false).catch(()=>{});toast('Du bist wieder angemeldet. Drück jetzt noch einmal auf den Knopf.');return;
 }
 $('#content').innerHTML='';await refresh(false);unterbrochen=null;
 // Nach dem Anmelden kommt immer zuerst die Auswahl der Bereiche. Nur wer mittendrin war, bleibt auf seiner Seite.
 if(!$('#login').hidden&&!weiter)history.replaceState(null,'','#start');
 appZeigen();render();
}
$('#login-form').onsubmit=async e=>{
 e.preventDefault();$('#login-error').textContent='';
 if(!configured&&$('#password').value!==$('#password-repeat').value){$('#login-error').textContent='Die beiden Passwörter sind nicht gleich.';return;}
 const knopf=$('#login-submit'),beschriftung=knopf.textContent;buttonBusy(knopf,true);knopf.textContent='Einen Moment …';
 try{
  const result=await post(configured?'/api/login':'/api/setup',{username:$('#username').value.trim(),password:$('#password').value,setup_key:$('#setup-key')?.value});csrf=result.csrf;
  const auth=await api('/api/auth');$('#password').value='';$('#password-repeat').value='';
  try{localStorage.setItem('letzter-name',auth.user.username);}catch(e){/* Privater Modus */}
  await signedIn(auth);
 }catch(err){$('#login-error').textContent=err.message;}finally{knopf.textContent=beschriftung;buttonBusy(knopf,false);}
};
$('#password-show').onclick=e=>{const show=$('#password').type==='password';$('#password').type=show?'text':'password';e.currentTarget.textContent=show?'Verbergen':'Anzeigen';e.currentTarget.setAttribute('aria-pressed',String(show));};
async function logout(){if(!await darfWeg())return;try{await post('/api/logout',{});}catch(e){/* Die Sitzung ist dann ohnehin vorbei. */}csrf='';currentUser=null;unterbrochen=null;rausgeworfen=false;data={bots:[]};guildId='';$('#content').innerHTML='';showLogin(true);}
$('#logout').onclick=logout;
$('#refresh').onclick=async()=>{if(await darfWeg())refresh().then(()=>toast('Alles ist auf dem neuesten Stand.')).catch(e=>toast(e.message,true));};
$('#guild-select').onchange=async e=>{const next=e.target.value;if(!await darfWeg()){e.target.value=guildId;return;}guildId=next;render();};
$$('[data-bot]').forEach(b=>b.onclick=()=>pickBot(b.dataset.bot));
window.addEventListener('hashchange',async()=>{
 if(!currentUser||$('#app').hidden||location.hash.slice(1)===page)return;
 if(ungespeichert()&&!await darfWeg()){location.hash=page;return;}
 if(location.hash.slice(1)===page)return;
 const vorher=document.activeElement,imInhalt=$('#content').contains(vorher);render();scrollTo(0,0);
 // Der angeklickte Link verschwindet mit der alten Seite: Tastatur und Vorleser machen bei der Überschrift weiter.
 if(document.activeElement===document.body||(imInhalt&&document.activeElement===vorher))$('#page-title').focus({preventScroll:true});
});
$('#zum-inhalt').onclick=()=>$('#page-title').focus();
// Neuladen oder Schließen mit ungespeicherten Änderungen: Der Browser fragt nach.
window.addEventListener('beforeunload',e=>{if(!$('#app').hidden&&ungespeichert())e.preventDefault();});

/* Eine Seite braucht einen Server (Discord) oder kommt ohne aus. Registriert wird in bereiche.js. */
function render(){
 let key=location.hash.slice(1);if(!pages[key]||!pageAllowed(key))key='start';
 page=key;const p=pages[key];seitenRahmen(key);
 // Seiten ohne Bot-Auswahl nehmen den Bot, der auf diesem Server Daten hat.
 if(p.server&&!p.botwahl&&!guild()){const other=data.bots.find(b=>b.bot!==bot&&b.guilds?.some(g=>String(g.id)===guildId));if(other)bot=other.bot;}
 if(p.server&&!guild()){$('#content').innerHTML=empty(`${bot==='jarvis'?'Jarvis':'Ultron'} ist auf diesem Server nicht dabei.`,'Wähle oben den anderen Bot oder links einen anderen Server.');decoratePage();return;}
 try{Promise.resolve(p.render()).then(()=>{if(page===key)decoratePage();}).catch(e=>toast(e.message,true));}
 catch(e){console.error(e);$('#content').innerHTML=empty('Diese Seite konnte nicht angezeigt werden.','Bitte lade die Seite neu. Wenn es wieder passiert, sag Basti Bescheid.');}
}
window.addEventListener('DOMContentLoaded',async()=>{
 try{
  const auth=await api('/api/auth');configured=auth.configured;
  $('#setup-key-label').hidden=auth.configured||!auth.setup_key_required;$('#setup-key').required=!auth.configured&&auth.setup_key_required;
  if(!auth.authenticated){rausgeworfen=!!auth.signed_out;applyPreferences();showLogin(auth.configured);}else await signedIn(auth);
 }catch(e){bootFailed(e);}
});
function bootFailed(e){
 if(e.status===423&&window.operatorLive){$('#warten').hidden=true;return;} // Pause gleich beim Öffnen: operator-live.js zeigt sie an.
 let box=$('#boot-error');if(!box){box=document.createElement('section');box.id='boot-error';box.className='boot-error';box.setAttribute('role','alert');document.body.append(box);}
 $('#warten').hidden=true;
 box.innerHTML=`<div class="boot-error-card">${typeof figur==='function'?figur('jarvis','denken'):''}<h1>Gerade nicht erreichbar</h1><p>${esc(e.message)}</p><button class="primary" type="button" id="boot-retry">Noch einmal versuchen</button><p class="small">Du kannst die Seite offen lassen. Sie geht von selbst weiter.</p></div>`;
 $('#boot-retry').onclick=()=>location.reload();
 // Nachsehen, ob der Server wieder da ist. Dann lädt die Seite von selbst.
 const uhr=setInterval(async()=>{if(document.hidden)return;try{const r=await fetch('/api/auth',{credentials:'same-origin'});if(r.ok){clearInterval(uhr);location.reload();}}catch(err){/* noch nicht */}},5000);
}
