/* Konto & Aussehen: eigenes Design, eigenes Passwort, Zugänge fürs Team.
   Wer wem was erlauben darf, entscheidet immer der Server (dashboard_auth.py). */
(function(){
 'use strict';
 let durchlauf=0,offen=null,fertig=null;
 /* [Schlüssel, Name, Beschreibung, Farben der kleinen Vorschau]. Die Farben stehen auch in studio.css. */
 const DESIGNS=[
  ['retro','Retro','Hell und klar',['#d9dcd6','#f0f0e9','#b5bbb2','#263332','#2e6660']],
  ['paper','Papier','Hell und warm',['#e9e1ce','#fcf6e9','#c5bca9','#3f3b2e','#8b5035']],
  ['dark','Dunkel','Ruhiges Grün',['#202526','#2c3232','#4b5652','#e5e7d9','#a7cab3']],
  ['midnight','Mitternacht','Dunkles Blau',['#111723','#1b2332','#3b4b61','#e0e8ed','#aacbdc']],
  ['graphite','Graphit','Fast schwarz',['#171717','#252525','#494742','#ece7dc','#d2bea0']]
 ];
 /* Rechte in einfachen Worten: [Name, was das heißt]. */
 const RECHTE={
  'view.overview':['Übersicht sehen','Sieht, ob die Bots laufen.'],
  'view.analytics':['Zahlen und Rangliste sehen','Sieht, wer wie viel schreibt und wer vorne liegt.'],
  'view.logs':['Protokoll sehen','Sieht, was auf dem Server passiert ist, auch gelöschte Nachrichten.'],
  'view.members':['Mitglieder sehen','Sieht die Namen und Rollen der Leute.'],
  'view.settings':['Einstellungen sehen','Sieht alles, kann aber nichts ändern.'],
  'edit.channels':['Kanäle ändern','Legt fest, wo die Bots hinschreiben.'],
  'edit.links':['Links ändern','Ändert zum Beispiel den Link zu deinem YouTube-Kanal.'],
  'edit.sources':['Videos und Streams einstellen','Legt fest, welche Kanäle gemeldet werden und wann.'],
  'edit.activity':['Punkte einstellen','Legt fest, wie viele XP es gibt. Verschenken geht damit nicht.'],
  'edit.birthdays':['Geburtstage einstellen','Ändert Uhrzeit und Ort für den Gruß.'],
  'edit.commands':['Befehle ändern','Ändert Namen, Texte und wer die Antwort sieht.'],
  'edit.embeds':['Nachrichten gestalten','Ändert Texte, Farben und Bilder. Abschicken geht damit nicht.'],
  'edit.general':['Aufgaben an- und ausschalten','Schaltet ein und aus, was die Bots tun.'],
  'edit.roles':['Belohnungen ändern','Legt fest, welche Rolle es ab welcher Stufe gibt.'],
  'manage.xp':['Punkte vergeben','Verschenkt XP, zieht welche ab und startet Doppel-XP.'],
  'run.scan':['Älteres nachladen','Lässt den Bot alte Nachrichten noch einmal lesen.'],
  'run.sync':['Befehle in Discord aktualisieren','Schickt geänderte Befehle zu Discord.'],
  'send.messages':['Nachrichten abschicken','Schreibt als Bot in einen Kanal. Alle dort können es lesen.'],
  'moderate.timeout':['Pausen geben','Jemand kann eine Zeit lang nicht schreiben.'],
  'moderate.kick':['Rauswerfen','Jemand fliegt vom Server, darf aber wiederkommen.'],
  'moderate.ban':['Sperren','Jemand fliegt raus und kann nicht mehr zurück.'],
  'moderate.untimeout':['Pausen beenden','Jemand darf sofort wieder schreiben.'],
  'moderate.unban':['Sperren aufheben','Jemand darf wieder auf den Server.'],
  'moderate.reinvite':['Wieder einladen','Schickt jemandem privat einen Link zum Zurückkommen.'],
  'social.view':['Social Media sehen','Sieht den Live-Chat, die Befehle und was passiert ist. Ändern geht damit nicht.'],
  'social.edit':['Live-Chat einrichten','Ändert Befehle, Links, Texte und den Schutz. Kann Jarvis und Ultron etwas sagen lassen.'],
  'social.moderate':['Im Live-Chat aufpassen','Gibt Leuten auf Twitch und YouTube eine Pause, sperrt sie oder lässt sie wieder rein.'],
  'social.giveaway':['Gewinnspiele machen','Startet Gewinnspiele im Live-Chat und lost aus.'],
  'social.connect':['Twitch und YouTube verbinden','Verbindet deine Konten mit dem Bot und trennt sie wieder. Gib das nur Leuten, denen du ganz vertraust.'],
  'users.create':['Zugänge anlegen','Legt neue Zugänge mit einem ersten Passwort an.'],
  'users.edit':['Namen ändern','Ändert, wie eine Person hier heißt.'],
  'users.password':['Passwörter neu setzen','Gibt einer Person ein neues Passwort.'],
  'users.permissions':['Rechte vergeben','Gibt eigene Rechte an andere weiter. Mehr als das geht nicht.'],
  'users.disable':['Zugänge sperren','Sperrt einen Zugang und schaltet ihn wieder frei.']
 };
 const GRUPPEN={Lesen:'Anschauen',Bearbeiten:'Einstellen',Ausführen:'Machen',Moderation:'Aufpassen im Discord','Social Media':'Social Media','Webkonten verwalten':'Andere Zugänge verwalten'};
 /* Fertige Pakete. nimmt(id) sagt, welche Rechte dazugehören. */
 const PAKETE=[
  ['sehen','Nur anschauen','Sieht alles, kann aber nichts ändern.',id=>id.startsWith('view.')||id==='social.view'],
  ['moderator','Moderator','Passt auf: Pausen geben, sperren und wieder reinlassen. Im Discord und im Live-Chat.',id=>id.startsWith('moderate.')||['view.overview','view.members','view.logs','social.view','social.moderate'].includes(id)],
  ['social','Social Media','Alles im Live-Chat: Befehle, Gewinnspiele und Pausen. Konten verbinden darf er nicht.',id=>id.startsWith('social.')&&id!=='social.connect'],
  ['fast','Fast alles','Darf alles, außer andere Zugänge verwalten.',id=>!id.startsWith('users.')]
 ];
 const name=user=>user.display_name||user.username;
 const recht=p=>RECHTE[p.id]||[p.label,''];
 function gleich(a,b){return a.length===b.length&&a.every(x=>b.includes(x));}
 /* Wer selbst nicht alles darf, bekommt nur Pakete angeboten, die er ganz vergeben kann. */
 function paketeFuer(moeglich,alle){
  return PAKETE.flatMap(([key,titel,satz,nimmt])=>{
   if(!moeglich.some(nimmt))return [];if(alle.filter(nimmt).every(id=>moeglich.includes(id)))return [[key,titel,satz,nimmt]];
   return {sehen:[[key,titel,'Sieht das Gleiche wie du, kann aber nichts ändern.',nimmt]],fast:[[key,'So viel wie du','Darf das Gleiche wie du, nur keine Zugänge verwalten.',nimmt]]}[key]||[];
  });
 }
 function paketVon(rechte,moeglich,pakete=PAKETE){return rechte.length?pakete.find(([,,,nimmt])=>gleich(moeglich.filter(nimmt),rechte)):null;}
 function kurzText(user,alle){
  if(user.is_owner)return 'Darf alles';
  const rechte=user.permissions||[],ohne=rechte.filter(id=>!id.startsWith('users.')),paket=paketVon(ohne,alle.filter(id=>!id.startsWith('users.')));
  const text=!rechte.length?'Darf noch nichts':paket?paket[1]:ohne.length?`Eigene Auswahl, ${ohne.length===1?'1 Recht':number(ohne.length)+' Rechte'}`:'';
  return [text,rechte.length>ohne.length?'verwaltet Zugänge':''].filter(Boolean).join(', ');
 }
 function meldung(text,fehler=false){toast(text,fehler);}
 function passwortFeld({feldName,label,auto,hinweis='',muss=true,vorschlag=false}){
  const id=feldId(feldName);
  return `<div class="feld"><div class="feld-kopf"><label for="${id}">${esc(label)}</label></div><div class="passwort-zeile"><input type="password" id="${id}" name="${feldName}" autocomplete="${auto}" ${auto==='new-password'?'minlength="12"':''} maxlength="256" ${muss?'required':''} aria-describedby="${id}-h"><button type="button" class="quiet" data-passwort-zeigen aria-pressed="false">Anzeigen</button></div>${vorschlag?'<button type="button" class="textknopf" data-passwort-vorschlag>Passwort vorschlagen</button>':''}<small id="${id}-h">${esc(hinweis)}</small></div>`;
 }
 document.addEventListener('click',e=>{
  const zeigen=e.target.closest('[data-passwort-zeigen]'),vorschlag=e.target.closest('[data-passwort-vorschlag]');
  if(zeigen){const feldIn=zeigen.previousElementSibling,an=feldIn.type==='password';feldIn.type=an?'text':'password';zeigen.textContent=an?'Verbergen':'Anzeigen';zeigen.setAttribute('aria-pressed',String(an));}
  if(vorschlag){
   // Gut lesbar: keine Zeichen, die man verwechselt (0/o, 1/l).
   const zeichen='abcdefghijkmnpqrstuvwxyz23456789',wert=[...crypto.getRandomValues(new Uint8Array(16))].map(b=>zeichen[b%zeichen.length]).join('').replace(/(.{4})(?=.)/g,'$1-'),feldIn=$('input',vorschlag.parentElement),knopf=$('[data-passwort-zeigen]',vorschlag.parentElement);
   feldIn.value=wert;feldIn.type='text';knopf.textContent='Verbergen';knopf.setAttribute('aria-pressed','true');feldIn.dispatchEvent(new Event('input',{bubbles:true}));
  }
 });

 /* --- Mein Design --- */
 function designTafel(prefs){
  return `<section class="panel"><h2>So sieht die Seite für dich aus</h2><p>Drück auf ein Bild. Es gilt sofort und nur für dich.</p><div class="designs" role="radiogroup" aria-label="Design">${DESIGNS.map(([key,titel,satz,[bg,flaeche,linie,text,farbe]])=>`<button type="button" role="radio" class="design-kachel" data-theme-wahl="${key}" aria-checked="${prefs.theme===key}"><span class="design-mini" style="--m-bg:${bg};--m-flaeche:${flaeche};--m-linie:${linie};--m-text:${text};--m-farbe:${farbe}" aria-hidden="true"><i></i><b><u></u><s></s><em></em></b></span><strong>${titel}</strong><small>${satz}</small></button>`).join('')}</div></section>`;
 }
 function ansichtTafel(prefs){
  return `<section class="panel" id="ansicht-schalter"><h2>Anzeige</h2>${schalter({name:'reduced_motion',label:'Weniger Bewegung',an:!!prefs.reduced_motion,hinweis:'Dann wackelt und gleitet nichts mehr.'})}${schalter({name:'identity_order',label:'Lange Discord-Nummern zeigen',an:prefs.identity_order==='id',hinweis:'Normalerweise stehen nur die Namen da. Das reicht fast immer.'})}</section>`;
 }
 function designBinden(){
  const merken=async patch=>{
   const vorher=currentUser;currentUser={...currentUser,preferences:{...currentUser.preferences,...patch}};applyPreferences();stand();
   try{const r=await api('/api/preferences',{method:'PATCH',body:JSON.stringify(patch)});currentUser=r.user||currentUser;applyPreferences();meldung('Gespeichert. Das gilt nur für dich.');}
   catch(e){currentUser=vorher;applyPreferences();stand();meldung(e.message,true);}
  };
  const stand=()=>{for(const b of $$('[data-theme-wahl]')){const an=(currentUser.preferences?.theme||'retro')===b.dataset.themeWahl;b.setAttribute('aria-checked',String(an));b.tabIndex=an?0:-1;}};
  const kacheln=$$('[data-theme-wahl]');
  for(const [i,b] of kacheln.entries()){
   b.onclick=()=>merken({theme:b.dataset.themeWahl});
   b.onkeydown=e=>{const schritt={ArrowRight:1,ArrowDown:1,ArrowLeft:-1,ArrowUp:-1}[e.key];if(!schritt)return;e.preventDefault();const next=kacheln[(i+schritt+kacheln.length)%kacheln.length];next.focus();next.click();};
  }
  $('#ansicht-schalter').onchange=e=>merken(e.target.name==='identity_order'?{identity_order:e.target.checked?'id':'name'}:{reduced_motion:e.target.checked});stand();
 }

 /* --- Mein Konto und Passwort --- */
 function kontoTafel(user,auth){
  const eigene=user.permissions||[],alle=(auth.permission_catalog||[]).map(p=>p.id);
  return `<section class="panel"><div class="konto-kopf"><span class="person-bild gross">${esc(ersterBuchstabe(name(user)))}</span><div><h2>${esc(name(user))}</h2><p>Du meldest dich als <strong>${esc(user.username)}</strong> an. ${user.is_owner?'Du darfst alles.':`Dein Zugang: ${esc(kurzText(user,alle))}.`}</p></div></div>
  ${user.is_owner?'':aufklapp('Das darfst du',eigene.length?`<ul class="kurz-liste einfach">${(auth.permission_catalog||[]).filter(p=>eigene.includes(p.id)).map(p=>`<li>${esc(recht(p)[0])}</li>`).join('')}</ul><p class="small muted">Fehlt dir etwas? Dann frag Basti.</p>`:'<p>Noch nichts. Basti kann dir etwas freigeben.</p>')}
  ${aufklapp('Passwort ändern',`<form id="account-password" novalidate>${passwortFeld({feldName:'current_password',label:'Dein Passwort jetzt',auto:'current-password'})}${passwortFeld({feldName:'password',label:'Neues Passwort',auto:'new-password',hinweis:'Mindestens 12 Zeichen. Ein kurzer Satz geht auch.'})}${passwortFeld({feldName:'repeat',label:'Neues Passwort noch einmal',auto:'new-password'})}${speichern('Passwort ändern')}</form>`,{attr:'id="passwort-klappe"'})}</section>`;
 }
 function passwortBinden(){
  const f=$('#account-password'),p=f.elements.password,r=f.elements.repeat,text=(el,t)=>{document.getElementById(el.getAttribute('aria-describedby')).textContent=t;};
  f.addEventListener('input',()=>{const n=p.value.length;text(p,!n?'Mindestens 12 Zeichen. Ein kurzer Satz geht auch.':n<12?`Noch ${12-n} Zeichen.`:'Lang genug.');text(r,!r.value?'':r.value===p.value?'Beide sind gleich.':'Noch nicht gleich.');});
  bindForm(f,async(form,b)=>{
   if(!form.elements.current_password.value)throw Error('Bitte gib zuerst dein jetziges Passwort ein.');
   if(p.value.length<12)throw Error('Das neue Passwort ist zu kurz. Es braucht mindestens 12 Zeichen.');
   if(p.value!==r.value)throw Error('Die beiden neuen Passwörter sind nicht gleich.');
   buttonBusy(b,true);
   try{const antwort=await post('/api/password',{current_password:form.elements.current_password.value,password:p.value});if(antwort.csrf)csrf=antwort.csrf;if(antwort.user)currentUser=antwort.user;form.reset();text(p,'');text(r,'');meldung('Dein Passwort ist geändert. Auf anderen Geräten musst du dich neu anmelden.');}
   finally{buttonBusy(b,false);}
  });
 }

 /* --- Zugänge --- */
 function zugangForm(user,catalog,m,pakete){
  const neu=!user,rechte=user?.permissions||[],ids=catalog.map(p=>p.id),gruppen=[...new Set(catalog.map(p=>p.group))],paket=neu?null:paketVon(rechte,ids,pakete),teilweise=!currentUser.is_owner;
  return `<form id="account-editor" class="zugang-form" novalidate>
   <div class="form-grid">${feld({name:'display_name',label:'Wie heißt die Person?',wert:user?.display_name||'',platzhalter:'z. B. Lena',hinweis:neu||m.can_edit?'':'Den Namen darfst du nicht ändern.',attr:`maxlength="64" required autocomplete="off" ${neu||m.can_edit?'':'disabled'}`})}
   ${neu?feld({name:'username',label:'Name zum Anmelden',platzhalter:'z. B. lena',hinweis:'Nur kleine Buchstaben und Zahlen. Bleibt für immer so.',attr:'maxlength="32" required autocomplete="off" autocapitalize="none" spellcheck="false"'}):''}
   ${neu||m.can_password?passwortFeld({feldName:'password',label:neu?'Passwort':'Neues Passwort',auto:'new-password',muss:neu,vorschlag:true,hinweis:neu?'Mindestens 12 Zeichen. Die Person kann es später selbst ändern.':'Leer lassen, wenn das alte bleiben soll.'}):''}</div>
   ${m.can_permissions?`<fieldset class="pakete"><legend>Was darf die Person?</legend>${teilweise?'<p class="small muted">Du kannst nur weitergeben, was du selbst darfst.</p>':''}<div class="paket-karten">${pakete.map(([key,titel,satz])=>`<label class="paket"><input type="radio" name="paket" value="${key}" ${paket?.[0]===key?'checked':''}><span><strong>${titel}</strong><small>${satz}</small></span></label>`).join('')}<label class="paket"><input type="radio" name="paket" value="eigen" ${!neu&&!paket?'checked':''}><span><strong>Selbst aussuchen</strong><small>Du legst jedes Recht einzeln fest.</small></span></label></div>
   ${aufklapp('Genau ansehen und ändern',`<div class="rechte">${gruppen.map(g=>`<fieldset class="schalter-gruppe"><legend>${esc(GRUPPEN[g]||g)}</legend>${g==='Webkonten verwalten'?'<p class="small muted">Nur für Leute, denen du ganz vertraust.</p>':''}${catalog.filter(p=>p.group===g).map(p=>schalter({name:'permission',label:recht(p)[0],an:rechte.includes(p.id),hinweis:recht(p)[1],attr:`value="${esc(p.id)}"`})).join('')}</fieldset>`).join('')}</div>`,{rechts:'<span id="rechte-zahl"></span>',attr:'id="rechte-klappe"'})}</fieldset>`:`<p class="small muted">Rechte darfst du nicht vergeben.${neu?' Der neue Zugang kann am Anfang nichts. Basti schaltet dann etwas frei.':''}</p>`}
   ${m.can_disable?schalter({name:'enabled',label:'Darf sich anmelden',an:user?.enabled!==false,hinweis:'Ausgeschaltet kommt die Person nicht mehr rein.'}):''}
   ${speichern(neu?'Zugang anlegen':'Speichern','<button type="button" class="quiet" id="zugang-zu">Schließen</button>')}</form>`;
 }
 function zugangBinden(user,catalog,m,pakete){
  const f=$('#account-editor'),kaesten=$$('input[name=permission]',f),ids=catalog.map(p=>p.id);
  const zaehlen=()=>{const n=kaesten.filter(k=>k.checked).length;if($('#rechte-zahl'))$('#rechte-zahl').textContent=n===1?'1 Recht':`${number(n)} Rechte`;};
  f.addEventListener('change',e=>{
   if(e.target.name==='paket'){const paket=pakete.find(([key])=>key===e.target.value);if(paket)for(const k of kaesten)k.checked=paket[3](k.value);else $('#rechte-klappe').open=true;zaehlen();}
   if(e.target.name==='permission'){const jetzt=kaesten.filter(k=>k.checked).map(k=>k.value),paket=paketVon(jetzt,ids,pakete);const radio=$(`input[name=paket][value=${paket?paket[0]:'eigen'}]`,f);if(radio)radio.checked=true;zaehlen();}
  });
  if(!user){
   // Der Anmeldename wird aus dem Namen vorgeschlagen, bis jemand ihn selbst ändert.
   let selbst=false;f.elements.username.addEventListener('input',()=>{selbst=!!f.elements.username.value;f.elements.username.value=f.elements.username.value.toLowerCase().replace(/\s+/g,'-');});
   f.elements.display_name.addEventListener('input',()=>{if(!selbst)f.elements.username.value=f.elements.display_name.value.toLowerCase().replace(/ä/g,'ae').replace(/ö/g,'oe').replace(/ü/g,'ue').replace(/ß/g,'ss').normalize('NFD').replace(/[^a-z0-9._ -]/g,'').trim().replace(/\s+/g,'-').replace(/^[._-]+/,'').slice(0,32);});
  }
  zaehlen();
  bindForm(f,async(form,b)=>{
   const payload={},anzeige=form.elements.display_name.value.trim(),passwort=form.elements.password?.value||'',rechte=kaesten.filter(k=>k.checked).map(k=>k.value).sort(),an=form.elements.enabled?form.elements.enabled.checked:true;
   if(!anzeige)throw Error('Bitte trag ein, wie die Person heißt.');
   if(passwort&&passwort.length<12)throw Error('Das Passwort ist zu kurz. Es braucht mindestens 12 Zeichen.');
   if(!user){
    const anmelde=form.elements.username.value.trim().toLowerCase();
    if(!/^[a-z0-9][a-z0-9._-]{2,31}$/.test(anmelde))throw Error('Der Name zum Anmelden braucht mindestens 3 Zeichen. Erlaubt sind kleine Buchstaben und Zahlen.');
    if(!passwort)throw Error('Bitte gib ein Passwort ein. Du kannst dir auch eines vorschlagen lassen.');
    if(m.can_permissions&&!rechte.length&&!await ask('Ohne Rechte anlegen?',`${anzeige} kann sich dann anmelden, sieht aber noch nichts.`,'Trotzdem anlegen'))throw Error('Noch nicht angelegt. Such zuerst aus, was die Person darf.');
    Object.assign(payload,{username:anmelde,display_name:anzeige,enabled:m.can_disable?an:true,permissions:m.can_permissions?rechte:[],password:passwort});
   }else{
    if(m.can_edit&&anzeige!==user.display_name)payload.display_name=anzeige;
    if(m.can_password&&passwort)payload.password=passwort;
    if(m.can_disable&&an!==user.enabled)payload.enabled=an;
    if(m.can_permissions&&!gleich(rechte,user.permissions||[]))payload.permissions=rechte;
   }
   if(!Object.keys(payload).length){meldung('Du hast nichts geändert.');return;}
   buttonBusy(b,true);
   try{
    await api(user?'/api/users/'+encodeURIComponent(user.id):'/api/users',{method:user?'PATCH':'POST',body:JSON.stringify(payload)});
    fertig=!user||payload.password?{fuer:currentUser.id,text:`Seite: ${location.origin}\nName: ${user?user.username:payload.username}\nPasswort: ${passwort}`}:null;
    meldung(user?'Gespeichert.':`Der Zugang für ${anzeige} ist fertig.`);offen=null;form.classList.remove('geaendert');await renderAccessV3();
   }finally{buttonBusy(b,false);}
  });
 }
 function zugaengeZeichnen(list,auth){
  const m=list.management||{can_create:false,can_edit:false,can_password:false,can_permissions:false,can_disable:false,grantable_permissions:[]};
  const catalog=(list.catalog||auth.permission_catalog||[]).filter(p=>(m.grantable_permissions||[]).includes(p.id)),alle=(list.catalog||auth.permission_catalog||[]).map(p=>p.id),bearbeiten=m.can_edit||m.can_password||m.can_permissions,pakete=paketeFuer(catalog.map(p=>p.id),alle);
  // Das Passwort sieht nur, wer es gerade vergeben hat, nicht das nächste Konto auf demselben Gerät.
  if(fertig?.fuer!==currentUser.id)fertig=null;
  $('#zugaenge').innerHTML=`<div class="zugang-kopf"><div><h2>Wer darf rein?</h2><p>Jeder bekommt einen eigenen Namen und ein eigenes Passwort.</p></div>${m.can_create?'<button type="button" class="primary" id="zugang-neu">Person hinzufügen</button>':''}</div>
  ${fertig?`<div class="zugang-fertig">${figur('jarvis','froh')}<div><strong>Schick das der Person privat:</strong><pre>${esc(fertig.text)}</pre><div class="button-row"><button type="button" class="primary" data-kopie="${esc(fertig.text)}">Kopieren</button><button type="button" class="quiet" id="fertig-weg">Erledigt</button></div></div></div>`:''}
  <div id="zugang-neu-form"></div><ul class="zugaenge">${(list.users||[]).map(u=>`<li data-zugang="${esc(u.id)}" class="${u.enabled?'':'gesperrt'}"><div class="zugang-zeile"><span class="person-bild">${esc(ersterBuchstabe(name(u)))}</span><div class="zugang-name"><strong>${esc(name(u))}</strong><small>${esc(u.enabled?kurzText(u,alle):'Gesperrt, kommt gerade nicht rein')}</small></div>${u.manageable?`<div class="button-row">${bearbeiten?`<button type="button" class="quiet" data-edit-account="${esc(u.id)}" aria-expanded="false">Ändern</button>`:''}${m.can_disable?`<button type="button" class="quiet" data-toggle-account="${esc(u.id)}">${u.enabled?'Sperren':'Freischalten'}</button>`:''}</div>`:u.is_owner?'':`<small class="zugang-schutz">${esc(u.id===currentUser.id?'Das bist du':'Nur Basti kann das ändern')}</small>`}</div><div class="zugang-platz"></div></li>`).join('')}</ul>`;
  const zeigen=(user,platz)=>{
   offen=user?user.id:'neu';platz.innerHTML=zugangForm(user,catalog,m,pakete);zugangBinden(user,catalog,m,pakete);
   $$('[data-edit-account]').forEach(b=>b.setAttribute('aria-expanded',String(b.dataset.editAccount===offen)));
   $('#zugang-zu').onclick=async()=>{if(await darfWeg())schliessen();};
  };
  const schliessen=()=>{offen=null;$('#account-editor')?.remove();$$('[data-edit-account]').forEach(b=>b.setAttribute('aria-expanded','false'));};
  const wechseln=async(user,platz)=>{if(!await darfWeg())return;const zu=offen===(user?user.id:'neu');schliessen();if(zu)return;zeigen(user,platz);platz.scrollIntoView({block:'nearest'});$('input:not([disabled])',platz)?.focus({preventScroll:true});};
  if($('#zugang-neu'))$('#zugang-neu').onclick=()=>wechseln(null,$('#zugang-neu-form'));
  if($('#fertig-weg'))$('#fertig-weg').onclick=()=>{fertig=null;$('.zugang-fertig').remove();};
  for(const b of $$('[data-edit-account]'))b.onclick=()=>wechseln(list.users.find(u=>u.id===b.dataset.editAccount),$('.zugang-platz',b.closest('li')));
  for(const b of $$('[data-toggle-account]'))b.onclick=async()=>{
   const user=list.users.find(u=>u.id===b.dataset.toggleAccount);
   try{
    if(!await darfWeg())return;
    if(user.enabled&&!await ask(`${name(user)} sperren?`,`${name(user)} kommt dann nicht mehr auf diese Seite. Du kannst das jederzeit wieder ändern.`,'Sperren'))return;
    buttonBusy(b,true);await api('/api/users/'+encodeURIComponent(user.id),{method:'PATCH',body:JSON.stringify({enabled:!user.enabled})});
    meldung(user.enabled?`${name(user)} ist gesperrt.`:`${name(user)} darf wieder rein.`);offen=null;$('#account-editor')?.classList.remove('geaendert');await renderAccessV3();
   }catch(e){meldung(e.message,true);}finally{buttonBusy(b,false);}
  };
 }

 window.renderAccessV3=async function renderAccessV3(){
  const lauf=++durchlauf,aktuell=()=>lauf===durchlauf&&page==='access';
  if(!$('#accounts-root'))$('#content').innerHTML='<div id="accounts-root" class="panel laden">Einen Moment …</div>';
  try{
   const auth=await api('/api/auth'),user=auth.user;
   if(!aktuell())return;
   if(!user)throw Error('Bitte melde dich neu an.');
   currentUser=user;const verwaltet=user.is_owner||(user.permissions||[]).some(p=>p.startsWith('users.'));
   const list=verwaltet?await api('/api/users'):null;if(!aktuell())return;
   const prefs={identity_order:'name',theme:'retro',reduced_motion:false,...user.preferences},passwortOffen=$('#passwort-klappe')?.open,appKnopf=$('#install-app');
   $('#content').innerHTML=`<div id="accounts-root" class="konto-seite">${designTafel(prefs)}<div class="konto-oben">${kontoTafel(user,auth)}${ansichtTafel(prefs)}</div>${list?'<section class="panel" id="zugaenge"></section>':''}</div>`;
   if(appKnopf)$('#content').append(appKnopf);// Der Knopf „Als App aufs Handy“ kommt aus mobile.js.
   if(passwortOffen)$('#passwort-klappe').open=true;
   designBinden();passwortBinden();if(list)zugaengeZeichnen(list,auth);
  }catch(e){if(aktuell())$('#content').innerHTML=empty('Das konnte gerade nicht geladen werden.',e.message);meldung(e.message,true);}
 };
})();
