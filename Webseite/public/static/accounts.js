/* Konto & Aussehen: eigenes Design, eigenes Passwort, Zugänge fürs Team.
   Wer wem was erlauben darf, entscheidet immer der Server (dashboard_auth.py). */
(function(){
 'use strict';
 let durchlauf=0,fertig=null;
 /* [Schlüssel, Name, Beschreibung, Farben der kleinen Vorschau]. Die Farben stehen auch in studio.css. */
 const DESIGNS=[
  ['retro','Retro','Hell und klar',['#d9dcd6','#f0f0e9','#b5bbb2','#263332','#2e6660']],
  ['paper','Papier','Hell und warm',['#e9e1ce','#fcf6e9','#c5bca9','#3f3b2e','#8b5035']],
  ['dark','Dunkel','Ruhiges Grün',['#202526','#2c3232','#4b5652','#e5e7d9','#a7cab3']],
  ['midnight','Mitternacht','Dunkles Blau',['#111723','#1b2332','#3b4b61','#e0e8ed','#aacbdc']],
  ['graphite','Graphit','Fast schwarz',['#171717','#252525','#494742','#ece7dc','#d2bea0']]
 ];
 /* Die Rechte mit Namen, Erklärung und Gruppe kommen vom Server. Diese Liste gilt nur für einen älteren Server,
    der nur wenige große Rechte ohne Erklärung kennt: [Name, was das heißt]. */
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
 const ALTE_GRUPPEN={Lesen:'Anschauen',Bearbeiten:'Einstellen',Ausführen:'Machen',Moderation:'Aufpassen im Discord','Webkonten verwalten':'Zugänge verwalten'};
 const ALT_VORSICHT=/^(users\.|moderate\.(ban|kick)$|edit\.roles$|social\.connect$)/;
 function katalogLesen(roh){
  const da=new Set(roh.map(p=>p.id));
  return roh.map(p=>({id:p.id,name:p.help?p.label:RECHTE[p.id]?.[0]||p.label,hilfe:p.help||RECHTE[p.id]?.[1]||'',gruppe:ALTE_GRUPPEN[p.group]||p.group,ueber:p.parent||rechtUeber(p.id),vorsicht:p.danger??ALT_VORSICHT.test(p.id),
   braucht:(p.needs||(/^social\.(edit|moderate|giveaway|connect)$/.test(p.id)?['social.view']:[])).filter(id=>da.has(id))}));
 }
 /* Je Gruppe: [ein Satz dazu, „kann …“ wenn alles an ist, „kann …“ wenn nur ein Teil an ist]. Was nur anschauen ist, steht hinten. */
 const GRUPPEN={
  'Live-Chat: Moderation':['Pausen geben, sperren und wieder reinlassen.','im Live-Chat aufpassen','im Live-Chat beim Aufpassen helfen'],
  'Live-Chat: Gewinnspiele':['Starten, auslosen und abbrechen.','Gewinnspiele machen','bei Gewinnspielen helfen'],
  'Live-Chat: Befehle und Links':['Eigene Befehle, Links und automatische Nachrichten.','Befehle und Links ändern','bei Befehlen und Links helfen'],
  'Live-Chat: Schutz und Texte':['Regeln gegen Spam und was die Bots sagen.','Schutz und Texte einstellen','bei Schutz und Texten helfen'],
  'Live-Chat: Jarvis und Ultron':['Wer von den beiden was macht.','Jarvis und Ultron einstellen','ein paar Dinge bei Jarvis und Ultron einstellen'],
  'Konten verbinden':['Twitch und YouTube mit den Bots verbinden.','Konten verbinden','Konten zum Teil verbinden'],
  'Discord: Moderation':['Pausen geben, rauswerfen, sperren und wieder reinlassen.','im Discord aufpassen','im Discord beim Aufpassen helfen'],
  'Discord: ausführen':['Punkte vergeben, Nachrichten schicken, Älteres nachladen.','im Discord Punkte vergeben und Nachrichten schicken','im Discord einzelne Dinge anstoßen'],
  'Discord: einstellen':['Kanäle, Befehle, Punkte und Texte ändern.','den Discord einstellen','ein paar Dinge im Discord einstellen'],
  'Zugänge verwalten':['Andere Leute reinlassen und verwalten.','andere Zugänge verwalten','andere Zugänge zum Teil verwalten'],
  'Live-Chat: ansehen':['Mitlesen, ohne etwas zu ändern.','den Live-Chat ansehen','einen Teil vom Live-Chat ansehen'],
  'Discord: ansehen':['Mitlesen, ohne etwas zu ändern.','den Discord ansehen','einen Teil vom Discord ansehen'],
  // Gruppen eines älteren Servers
  'Social Media':['Der Live-Chat auf Twitch und YouTube.','Social Media betreuen','bei Social Media helfen'],'Aufpassen im Discord':['Pausen geben, sperren und wieder reinlassen.','im Discord aufpassen','im Discord beim Aufpassen helfen'],Machen:['Dinge, die sofort passieren.','im Discord Punkte vergeben und Nachrichten schicken','im Discord einzelne Dinge anstoßen'],Einstellen:['Kanäle, Befehle, Punkte und Texte ändern.','den Discord einstellen','ein paar Dinge im Discord einstellen'],Anschauen:['Mitlesen, ohne etwas zu ändern.','den Discord ansehen','einen Teil vom Discord ansehen']
 };
 const nurSehen=p=>p.ueber.startsWith('view.')||p.id.startsWith('view.')||p.id==='social.view'||p.ueber==='social.view';
 const wurzel=p=>p.ueber||p.id;
 /* Fertige Pakete: [Schlüssel, Name, ein Satz, welche Rechte gehören dazu, Zeichen]. */
 const PAKETE=[
  ['sehen','Nur anschauen','Sieht alles, kann aber nichts ändern.',nurSehen,'<path d="M2.500 12s3.500-6.500 9.500-6.500 9.500 6.500 9.500 6.500-3.500 6.500-9.500 6.500S2.500 12 2.500 12z"/><circle cx="12" cy="12" r="2.800"/>'],
  ['chat','Hilft im Chat','Gibt Pausen im Live-Chat und macht Gewinnspiele. Ganz sperren geht nicht.',p=>['social.view','social.giveaway'].includes(wurzel(p))||wurzel(p)==='social.moderate'&&!p.vorsicht,'<path d="M4 4.500h16v11.500H10l-5 4v-4H4z"/><path d="m9 10.300 2.200 2.200L15.500 8"/>'],
  ['social','Streamer: alles für Social Media','Alles für Twitch und YouTube. Auch Konten verbinden.',p=>p.id.startsWith('social.'),'<circle cx="12" cy="12" r="2.500"/><path d="M7.500 7.500a6.400 6.400 0 0 0 0 9M16.500 7.500a6.400 6.400 0 0 1 0 9M4.700 4.700a10.300 10.300 0 0 0 0 14.600M19.300 4.700a10.300 10.300 0 0 1 0 14.600"/>'],
  ['discord','Discord-Helfer','Gibt Pausen im Discord und lässt Leute wieder rein. Rauswerfen und sperren geht nicht.',p=>(['view.overview','view.analytics','view.logs','view.members'].includes(wurzel(p))||wurzel(p).startsWith('moderate.')||p.id.startsWith('moderate.'))&&!p.vorsicht,'<path d="m12 3 7.500 3.300v5.200c0 4.300-7.500 9-7.500 9s-7.500-4.700-7.500-9V6.300z"/><path d="m9 11.500 2.200 2.200L15.300 9.500"/>'],
  ['fast','Alles außer Zugänge','Darf alles, nur keine anderen Leute verwalten.',p=>!p.id.startsWith('users.'),'<path d="m12 3 2.700 5.600 6.100.8-4.500 4.200 1.100 6.100L12 16.800l-5.400 2.900 1.100-6.100-4.500-4.200 6.100-.8z"/>']
 ];
 const EIGEN='<path d="M4 7h9M17 7h3M4 17h3M11 17h9"/><circle cx="15" cy="7" r="2"/><circle cx="9" cy="17" r="2"/>';
 const VORSICHT='<path d="M12 4.500 3 19.500h18z"/><path d="M12 10.500v4M12 17v.01"/>',SCHLOSS='<rect x="5" y="11" width="14" height="9.500" rx="2"/><path d="M8 11V7.500a4 4 0 0 1 8 0V11"/>';
 const name=user=>user.display_name||user.username;
 const aufzaehlen=a=>a.length<2?a[0]||'':a.slice(0,-1).join(', ')+' und '+a.at(-1);
 const zahlRechte=n=>n===1?'1 Recht':`${number(n)} Rechte`;
 function gleich(a,b){return a.length===b.length&&a.every(x=>b.includes(x));}
 /* Alles, was für diese Rechte sonst noch nötig ist, gleich mit dazu. */
 function mitNoetigem(ids,katalog){
  const alle=new Set(ids),nach=new Map(katalog.map(p=>[p.id,p])),offen=[...ids];
  while(offen.length)for(const n of nach.get(offen.pop())?.braucht||[])if(!alle.has(n)){alle.add(n);offen.push(n);}
  return alle;
 }
 /* Wer selbst nicht alles darf, bekommt nur Pakete angeboten, die er ganz vergeben kann. */
 function paketeFuer(katalog,vergebbar){
  return PAKETE.flatMap(([key,titel,satz,nimmt,zeichen])=>{
   const ganz=mitNoetigem(katalog.filter(nimmt).map(p=>p.id),katalog),geht=[...ganz].filter(id=>vergebbar.has(id));
   if(!geht.length)return [];if(geht.length===ganz.size)return [{key,titel,satz,rechte:geht,zeichen}];
   return {sehen:[{key,titel,satz:'Sieht das Gleiche wie du, kann aber nichts ändern.',rechte:geht,zeichen}],fast:[{key,titel:'So viel wie du',satz:'Darf das Gleiche wie du, nur keine anderen Leute verwalten.',rechte:geht,zeichen}]}[key]||[];
  });
 }
 function paketVon(rechte,pakete){return rechte.length?pakete.find(p=>gleich(p.rechte,rechte)):null;}
 function kurzText(user,katalog){
  if(user.is_owner)return 'Darf alles';
  const rechte=user.permissions||[],ohne=rechte.filter(id=>!id.startsWith('users.')),paket=paketVon(ohne,paketeFuer(katalog,new Set(katalog.map(p=>p.id))));
  const text=!rechte.length?'Darf noch nichts':paket?paket.titel:ohne.length?`Eigene Auswahl, ${number(ohne.length)} von ${number(katalog.length)} Rechten`:'';
  return [text,rechte.length>ohne.length?'verwaltet Zugänge':''].filter(Boolean).join(', ');
 }
 /* Ein Satz: Was kann die Person mit diesen Rechten? Beginnt mit „kann“ oder „darf“, damit davor stehen kann, ab wann. */
 function kannSatz(rechte,katalog){
  const an=katalog.filter(p=>rechte.has(p.id));if(!an.length)return ['darf','noch nichts. Nur die Startseite, die Hilfe und das eigene Konto sind zu sehen'];
  if(an.length===katalog.length)return ['darf','alles'];
  if(an.every(nurSehen))return ['kann',an.length===katalog.filter(nurSehen).length?'alles ansehen, aber nichts ändern':`${aufzaehlen(teile(an).map(([g,ganz])=>GRUPPEN[g]?.[ganz?1:2]||g))}, aber nichts ändern`];
  const t=teile(an),fehlt=[...new Set(katalog.map(p=>p.gruppe))].filter(g=>!t.some(x=>x[0]===g)),text=g=>GRUPPEN[g[0]]?.[g[1]?1:2]||g[0];
  function teile(liste){const da=new Set(liste.map(p=>p.gruppe));return [...new Set([...Object.keys(GRUPPEN),...katalog.map(p=>p.gruppe)])].filter(g=>da.has(g)).map(g=>[g,katalog.every(p=>p.gruppe!==g||rechte.has(p.id))]);}
  if(t.length>5&&fehlt.length<4){const rest=katalog.length-an.length;return ['kann',fehlt.length?`fast alles. Nicht dabei: ${aufzaehlen(fehlt.map(g=>g.replace(/^(.+): (.+)$/,'$2 ($1)')))}`:`fast alles. Es ${rest===1?'fehlt nur ein Recht':`fehlen ${number(rest)} Rechte`}`];}
  return ['kann',aufzaehlen(t.length>4?[...t.slice(0,3).map(text),'noch mehr']:t.map(text))];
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
  const eigene=user.permissions||[],katalog=katalogLesen(auth.permission_catalog||[]),meine=katalog.filter(p=>eigene.includes(p.id)),gruppen=[...new Set(meine.map(p=>p.gruppe))];
  return `<section class="panel"><div class="konto-kopf"><span class="person-bild gross">${esc(ersterBuchstabe(name(user)))}</span><div><h2>${esc(name(user))}</h2><p>Du meldest dich als <strong>${esc(user.username)}</strong> an. ${user.is_owner?'Du darfst alles.':`Dein Zugang: ${esc(kurzText(user,katalog))}.`}</p></div></div>
  ${user.is_owner?'':'<p class="small" id="op-ehrlich">Der Besitzer dieser Website kann sehen, was du hier machst, und Änderungen zurücknehmen. Passwörter sieht er nie. Auch nicht, was du schreibst, bevor du speicherst.</p>'}
  ${user.is_owner?'':aufklapp('Das darfst du',meine.length?`${gruppen.map(g=>`<h3 class="darf-gruppe">${esc(g)}</h3><ul class="darf-liste">${meine.filter(p=>p.gruppe===g).map(p=>`<li>${esc(p.name)}</li>`).join('')}</ul>`).join('')}<p class="small muted">Fehlt dir etwas? Dann frag Basti.</p>`:'<p>Noch nichts. Basti kann dir etwas freigeben.</p>',{rechts:meine.length?zahlRechte(meine.length):''})}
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
   try{const antwort=await post('/api/password',{current_password:form.elements.current_password.value,password:p.value});if(antwort.csrf)csrf=antwort.csrf;if(antwort.user)currentUser=antwort.user;form.reset();form.formularGespeichert?.();/* Sauber sind jetzt die leeren Felder, nicht die abgeschickten. */text(p,'');text(r,'');meldung('Dein Passwort ist geändert. Auf anderen Geräten musst du dich neu anmelden.');}
   finally{buttonBusy(b,false);}
  });
 }

 /* --- Fenster: Wer ist die Person und was darf sie? ---
    Es hängt am <body>, damit der Hinweis unten (#toast) beim Neuzeichnen der Seite nicht mit verschwindet.
    F ist der Stand des offenen Fensters: F.an = Rechte, die gerade an sind, F.vorher = Rechte beim Öffnen. */
 let fenster=null,F=null,gleichAuf='';
 /* Ein Link nach #access mit data-rechte-fuer="<Konto>" öffnet gleich das Fenster dieser Person, zum Beispiel von der Seite „Operator“. */
 document.addEventListener('click',e=>{const l=e.target.closest('[data-rechte-fuer]');if(!l)return;gleichAuf=l.dataset.rechteFuer;if(page==='access')gleichOeffnen();});
 function gleichOeffnen(){const id=gleichAuf;gleichAuf='';if(id&&!F)$(`[data-edit-account="${CSS.escape(id)}"]`)?.click();}
 const {passt,suchfeld}=enhanceIdPickers.teile;
 /* Andere Wörter, nach denen jemand suchen könnte: [passt auf diese Rechte, Wörter]. */
 const SUCHWORTE=[
  [/\.(ban|bann)$/,'sperren bannen bann verbannen blockieren rauswerfen für immer'],[/timeout|\.pause\.|social\.moderate$/,'pause timeout stumm stummschalten mute ruhe'],[/kick/,'rauswerfen kicken entfernen rausschmeißen'],
  [/unban|untimeout|entbannen|beenden|reinvite/,'wieder reinlassen entsperren aufheben verzeihen zurückholen erlauben einladung'],[/loeschen/,'löschen entfernen wegmachen weg'],[/\.neu$|create/,'anlegen erstellen hinzufügen machen neu eintragen'],[/aendern|^edit\.|regeln|einstellen/,'bearbeiten ändern anpassen umschreiben einstellen'],
  [/schalten|anaus|funktionen|aufgaben/,'einschalten ausschalten an aus aktivieren'],[/befehle|commands|run\.sync/,'befehl kommando command slash ausrufezeichen'],[/links/,'link adresse webseite profil instagram'],[/timer/,'automatisch wiederholen regelmäßig werbung von allein'],
  [/schutz|woerter/,'spam werbung filter beleidigung schimpfwort automod'],[/gewinnspiel|giveaway/,'gewinnspiel verlosung giveaway gewinner verlosen preis losen'],[/booster/,'doppel verdoppeln boost event mehr'],[/verbinden|trennen|social\.(zugang|connect)$/,'konto account verknüpfen anmelden kanal'],[/trennen|social\.(zugang|connect)$/,'google twitch youtube'],
  [/^users\./,'account konto benutzer login'],[/xp|activity|rangliste/,'punkte xp level stufe belohnung rang'],[/embeds/,'design aussehen gestalten bild karte schrift nachricht'],[/scan/,'verlauf alte nachrichten einlesen früher'],[/send\.|sagen/,'schreiben posten senden abschicken sprechen nachricht'],
  [/logs|verlauf/,'protokoll log geschichte passiert gelöscht'],[/members|mitglieder/,'personen user namen'],[/sources/,'video stream kanal youtube twitch tiktok melden benachrichtigung'],[/bots|zuruf/,'jarvis ultron bot stimme sprechen'],[/stammga/,'vip treu liebling'],[/birthdays/,'geburtstag feiern glückwunsch'],[/roles/,'rolle belohnung stufe rang'],[/password/,'passwort kennwort vergessen login'],[/probe/,'testen test üben simulieren'],[/texte|messages/,'text antwort satz spruch']
 ];
 const FUELLWORT=/^(ich|du|er|sie|es|der|die|das|den|dem|ein|eine|einen|darf|durfen|kann|konnen|soll|will|mochte|jemand|jemanden|person|leute|recht|rechte|und|oder|mit|auf|im|in|zu|zum|was|wer|wie|bitte|mal|man|nicht|fur|von|alle|alles)$/;

 /* Welche Seiten sieht jemand mit diesen Rechten? Was man mit keinem Recht bekommt (nur für Basti), steht nicht dabei. */
 function seitenFuer(rechte){
  const da=(k,liste)=>!pagePermissions[k].length||pagePermissions[k].some(p=>hatRecht(liste,p)),hat=[...rechte],moeglich=F.katalog.map(p=>p.id);
  return Object.keys(BEREICHE).map(b=>[b,Object.keys(pages).filter(k=>pages[k].bereich===b&&!pages[k].versteckt&&da(k,moeglich)).map(k=>[k,da(k,hat)])]).filter(([,l])=>l.length);
 }
 function fensterHolen(){
  if(fenster)return fenster;
  const d=fenster=document.createElement('dialog');let unten=null;d.id='rechte-fenster';d.setAttribute('aria-labelledby','rf-titel');document.body.append(d);
  d.addEventListener('cancel',e=>{if(e.target!==d)return;e.preventDefault();zuFragen();});
  // Nur ein echter Klick neben das Fenster schließt. Wer im Feld Text markiert und draußen loslässt, meint das nicht.
  d.addEventListener('pointerdown',e=>{unten=e.target;});d.addEventListener('click',e=>{if(e.target===d&&unten===d)zuFragen();});
  // Läuft die Anmeldung ab, schließt sich jedes Fenster. Der Stand bleibt und kommt nach dem Anmelden wieder.
  d.addEventListener('close',()=>{if(!F||d.open||!$('#login').hidden)return;if($('#rechte-merker')?.classList.contains('geaendert')){d.showModal();zuFragen();}else schliessen();});
  document.addEventListener('seite',e=>{if(!F)return;if(e.detail!=='access')schliessen(false);else if(!d.open)d.showModal();});
  return d;
 }
 function schliessen(zurueck=true){
  const alt=F,d=fenster;F=null;for(const x of [...d.children])if(!x.matches('.rf'))document.body.append(x);// Hinweise und Nachrichten, die sich über das Fenster gelegt haben.
  if(d.open)d.close();d.innerHTML='';$('#rechte-merker')?.classList.remove('geaendert');
  if(zurueck)(alt.user?$(`[data-edit-account="${CSS.escape(alt.user.id)}"]`):$('#zugang-neu'))?.focus({preventScroll:true});
 }
 async function zuFragen(){
  if(!F||F.laeuft)return;const Z=F,wer=F.user?name(F.user):'die neue Person';
  if((!F.anzahl||await ask('Noch nicht gespeichert',`Was du für ${wer} geändert hast, ist dann weg.`,'Verwerfen','Hier bleiben',true))&&F===Z)schliessen();
 }

 /* Aufbau. Danach ändert stand() nur noch, was sich wirklich geändert hat; so springt nichts. */
 function zeileHtml(p,grund){
  const id=feldId('recht');
  return `<div class="schalter-zeile rf-recht" data-recht="${esc(p.id)}"><div class="schalter-text"><div class="feld-kopf"><label for="${id}">${esc(p.name)}</label>${p.vorsicht?`<span class="rf-vorsicht" id="${id}-v">${svgIcon(VORSICHT)}Vorsicht</span>`:''}<span class="rf-marke" hidden></span></div>${p.hilfe?`<small id="${id}-h">${esc(p.hilfe)}</small>`:''}${grund?`<small class="rf-grund" id="${id}-g">${svgIcon(SCHLOSS)}${esc(grund)}</small>`:''}<div class="rf-notiz" hidden></div></div><input type="checkbox" role="switch" class="schalter" id="${id}" value="${esc(p.id)}" aria-describedby="${[p.vorsicht&&id+'-v',p.hilfe&&id+'-h',grund&&id+'-g'].filter(Boolean).join(' ')}" ${grund?'disabled':''}></div>`;
 }
 function gruppenHtml(){
  let zuletzt='';
  return F.gruppen.map((g,i)=>{
   const teile=g.name.match(/^(.+?): (.+)$/),bereich=teile?teile[1]:'Konten und Zugänge',kurz=teile?teile[2][0].toUpperCase()+teile[2].slice(1):g.name,titel=bereich!==zuletzt;zuletzt=bereich;
   return `${titel?`<h4 class="rf-bereich">${esc(bereich)}</h4>`:''}<section class="rf-gruppe" data-gruppe="${i}"><div class="rf-gruppe-kopf"><button type="button" class="rf-auf" aria-expanded="false" aria-controls="rf-g${i}"><span class="rf-gruppe-name"><strong>${teile?`<span class="rf-nur-vorlesen">${esc(bereich)}: </span>`:''}${esc(kurz)}</strong><small>${esc(g.zu?'Das kannst du nicht vergeben.':GRUPPEN[g.name]?.[0]||'')}</small></span><span class="rf-zahl"></span></button><input type="checkbox" class="schalter rf-alle" aria-label="${esc(g.name)}: alles erlauben" ${g.zu?'disabled':''}></div><div class="rf-notiz" hidden></div><div class="rf-rechte" id="rf-g${i}" hidden>${g.rechte.map(p=>zeileHtml(p,F.grund(p))).join('')}</div></section>`;
  }).join('');
 }
 function personHtml(user,m){
  const neu=!user;
  return `<div class="rf-person">${feld({name:'display_name',label:'Wie heißt die Person?',wert:user?.display_name||'',platzhalter:'z. B. Lena',hinweis:neu||m.can_edit?'':'Den Namen darfst du nicht ändern.',attr:`maxlength="64" autocomplete="off" ${neu||m.can_edit?'':'disabled'}`})}
  ${neu?feld({name:'username',label:'Name zum Anmelden',platzhalter:'z. B. lena',hinweis:'Nur kleine Buchstaben und Zahlen. Bleibt für immer so.',attr:'maxlength="32" autocomplete="off" autocapitalize="none" spellcheck="false"'}):''}
  ${neu||m.can_password?passwortFeld({feldName:'password',label:neu?'Passwort':'Neues Passwort',auto:'new-password',muss:false,vorschlag:true,hinweis:neu?'Mindestens 12 Zeichen. Die Person kann es später selbst ändern.':'Leer lassen, wenn das alte bleiben soll.'}):''}</div>
  ${m.can_disable?schalter({name:'enabled',label:'Darf sich anmelden',an:user?.enabled!==false,hinweis:'Ausgeschaltet kommt die Person nicht mehr rein.'}):''}`;
 }
 function oeffnen(user,katalog,m){
  const d=fensterHolen(),neu=!user,vergebbar=new Set(m.grantable_permissions||[]),nach=new Map(katalog.map(p=>[p.id,p])),darf=!!m.can_permissions,breit=matchMedia('(min-width:901px)').matches;
  const vorher=new Set((user?.permissions||[]).filter(id=>nach.has(id)));
  F={user,m,katalog,nach,vorher,an:new Set(vorher),eigene:null,anzahl:0,gemerkt:null,auf:new Set(),laeuft:false,pakete:paketeFuer(katalog,vergebbar),
   /* Warum dieses Recht nicht vergeben werden kann. Leer = es geht. */
   grund:p=>!vergebbar.has(p.id)?(p.id.startsWith('users.')?'Das kann nur Basti vergeben.':'Das darfst du selbst nicht. Darum kannst du es nicht vergeben.'):[...mitNoetigem([p.id],katalog)].some(id=>!vergebbar.has(id)&&!vorher.has(id))?'Dafür braucht die Person noch ein Recht, das du nicht vergeben kannst.':''};
  F.gruppen=[...new Set(katalog.map(p=>p.gruppe))].map(g=>({name:g,rechte:katalog.filter(p=>p.gruppe===g)}));for(const g of F.gruppen)g.zu=g.rechte.every(p=>F.grund(p));
  const karte=(key,titel,satz,zeichen,zahl='')=>`<label class="paket"><input type="radio" name="paket" value="${key}"><span><span class="paket-zeichen">${svgIcon(zeichen)}</span><span><strong>${esc(titel)}</strong><small>${esc(satz)}</small>${zahl?`<small class="paket-zahl">${zahl}</small>`:''}</span></span></label>`;
  d.innerHTML=`<form class="rf" novalidate><header class="rf-kopf"><span class="person-bild gross" aria-hidden="true">${esc(neu?'+':ersterBuchstabe(name(user)))}</span><div><h2 id="rf-titel" tabindex="-1">${esc(neu?'Neue Person':name(user))}</h2><p id="rf-satz"></p></div><button type="button" class="icon-button" data-rf-zu aria-label="Fenster schließen" title="Schließen">${svgIcon('<path d="m6 6 12 12M18 6 6 18"/>')}</button></header>
  <div class="rf-inhalt ${darf?'':'rf-schmal'}">
   <div class="rf-oben">${neu?`<section class="rf-teil"><h3>1. Wer ist es?</h3>${personHtml(user,m)}</section>`:''}
   ${darf?`<fieldset class="pakete"><legend>${neu?'2. Was darf die Person?':'Was darf die Person?'}</legend><p class="small muted">Nimm ein fertiges Paket. Unten kannst du es genauer einstellen.${currentUser.is_owner?'':' Du kannst nur weitergeben, was du selbst darfst.'}</p><div class="paket-karten">${F.pakete.map(p=>karte(p.key,p.titel,p.satz,p.zeichen,zahlRechte(p.rechte.length))).join('')}${karte('eigen','Eigene Auswahl','Du entscheidest bei jedem Recht selbst.',EIGEN)}</div><div class="rf-notiz" id="rf-paket-notiz" hidden></div></fieldset>`:`<p class="rf-ohne">Rechte darfst du nicht vergeben.${neu?' Der neue Zugang kann am Anfang nichts. Basti schaltet dann etwas frei.':''}</p>`}</div>
   <aside class="rf-seite">${darf||!neu?aufklapp(`So sieht es für ${esc(neu?'die Person':name(user))} aus`,'<div id="rf-vorschau"></div>',{offen:breit,rechts:'<span id="rf-seiten"></span>',klasse:'rf-vorschau'}):''}${neu?'':aufklapp('Name und Passwort',personHtml(user,m),{offen:!darf,klasse:'rf-konto'})}</aside>
   ${darf?aufklapp('Genau einstellen',`<p class="small muted">Hier kannst du jedes Recht einzeln an- und ausschalten.</p><div class="rf-suche">${suchfeld({id:'rf-suche',label:'Recht suchen',platzhalter:'Suchen, zum Beispiel: sperren'})}<label class="rf-nur"><input type="checkbox" class="schalter" role="switch" id="rf-nur-an"><span>Nur erlaubte zeigen</span></label></div><p class="small muted" id="rf-treffer" role="status"></p><div id="rf-gruppen">${gruppenHtml()}</div><div id="rf-nichts" hidden>${leer('Dazu gibt es kein Recht','Schreib es anders oder schau dir alle an.',{pose:'denken',knopf:'<button type="button" class="quiet" id="rf-alle-zeigen">Alle zeigen</button>'})}</div>`,{rechts:'<span id="rf-summe"></span>',klasse:'rf-genau'}):''}
  </div>
  <footer class="rf-fuss"><p class="rf-fehler" role="alert"></p><button class="primary">${neu?'Zugang anlegen':'Speichern'}</button><button type="button" class="quiet" id="rf-zurueck">${neu?'Abbrechen':'Zurücksetzen'}</button><span class="rf-stand" role="status"></span></footer><p class="rf-nur-vorlesen" id="rf-ansage" role="status"></p></form>`;
  binden();d.showModal();$('.rf-inhalt',d).scrollTop=0;$('#rf-titel').focus({preventScroll:true});
 }

 /* Rechte ändern. Gibt zurück, was dadurch von selbst dazukam oder wegfiel. */
 function umschalten(ids,an){
  const vor=new Set(F.an),gemeint=new Set(ids);
  if(an)for(const id of mitNoetigem(ids,F.katalog))F.an.add(id);
  else{
   for(const id of ids)F.an.delete(id);
   for(let weiter=true;weiter;){weiter=false;for(const id of [...F.an])if(F.nach.get(id).braucht.some(n=>!F.an.has(n))){F.an.delete(id);weiter=true;}}
  }
  return {vor,mit:(an?[...F.an].filter(id=>!vor.has(id)):[...vor].filter(id=>!F.an.has(id))).filter(id=>!gemeint.has(id))};
 }
 function namenListe(ids){const n=ids.map(id=>`„${F.nach.get(id).name}“`);return n.length>4?`${n.slice(0,3).join(', ')} und ${n.length-3} weitere`:aufzaehlen(n);}
 /* Der kleine Satz an der Stelle, an der jemand gerade gedrückt hat. Es gibt immer nur einen. */
 function notiz(ort,text,vor){
  for(const n of $$('.rf-notiz',fenster)){n.hidden=true;n.innerHTML='';}
  $('#rf-ansage').textContent=text||'';if(!text||!ort)return;
  ort.hidden=false;ort.innerHTML=`<span>${esc(text)}</span>${vor?'<button type="button" class="textknopf">Rückgängig</button>':''}`;
  if(vor)$('button',ort).onclick=()=>{const zeile=ort.closest('.rf-recht,.rf-gruppe,.pakete');F.an=vor;notiz();stand();$('#rf-ansage').textContent='Wieder wie davor.';$('input:not(:disabled):is(:checked,:not([type=radio]))',zeile)?.focus({preventScroll:true});};
 }
 function stand(){
  const d=fenster,f=$('form',d),{user,m,an,vorher}=F,darf=!!m.can_permissions,el=f.elements,neu=!user;
  if(darf){
   for(const z of $$('.rf-recht',d)){
    const id=z.dataset.recht,ja=an.has(id),marke=$('.rf-marke',z),anders=!neu&&ja!==vorher.has(id);$('input',z).checked=ja;
    marke.hidden=!anders;marke.textContent=anders?(ja?'Neu':'Fällt weg'):'';marke.classList.toggle('aus',!ja);
   }
   $$('.rf-gruppe',d).forEach((g,i)=>{
    const liste=F.gruppen[i].rechte,n=liste.filter(p=>an.has(p.id)),heikel=n.filter(p=>p.vorsicht).length,alle=$('.rf-alle',g);
    $('.rf-zahl',g).innerHTML=`<b>${n.length} von ${liste.length}</b>${heikel?`<small>${svgIcon(VORSICHT)}${heikel} mit Vorsicht</small>`:''}`;
    alle.checked=n.length===liste.length;alle.indeterminate=n.length>0&&n.length<liste.length;g.classList.toggle('ohne-recht',!n.length);
   });
   $('#rf-summe').textContent=`${an.size} von ${F.katalog.length} Rechten an`;
   const paket=paketVon([...an],F.pakete),wahl=paket?paket.key:an.size?'eigen':'';if(wahl==='eigen')F.eigene=new Set(an);
   for(const r of $$('[name=paket]',f))r.checked=r.value===wahl;
  }
  /* Satz oben */
  const [verb,rest]=kannSatz(an,F.katalog),anders=[...an].filter(x=>!vorher.has(x)).length+[...vorher].filter(x=>!an.has(x)).length;
  const zu=el.enabled&&!el.enabled.checked,wer=neu?(el.display_name.value.trim()||'Die Person'):name(user),satz=neu&&!an.size&&darf?'Trag ein, wer es ist. Such dann aus, was die Person darf.':(anders&&!neu?`Nach dem Speichern ${verb} ${wer} `:`${wer} ${verb} ${neu?'dann':'gerade'} `)+rest+'.'+(zu?' Der Zugang ist aber gesperrt.':'');
  if($('#rf-satz').textContent!==satz)$('#rf-satz').textContent=satz;
  /* Vorschau */
  const vorschau=$('#rf-vorschau');
  if(vorschau){
   const seiten=seitenFuer(an),alle=seiten.flatMap(([,l])=>l),sicht=alle.filter(([,ja])=>ja).length;$('#rf-seiten').textContent=`${sicht} von ${alle.length}`;
   const block=(titel,ja)=>{const teile=seiten.map(([b,l])=>[b,l.filter(x=>x[1]===ja)]).filter(([,l])=>l.length);return teile.length?`<h4>${titel}</h4>${teile.map(([b,l])=>`<h5>${esc(BEREICHE[b].label)}</h5><ul class="rf-chips ${ja?'':'rf-zu'}">${l.map(([k])=>`<li>${studioIcon(k)}<span>${esc(pages[k].label)}</span></li>`).join('')}</ul>`).join('')}`:'';};
   const html=block('Diese Seiten sind da',true)+block('Diese bleiben verborgen',false);if(vorschau.stand!==html){vorschau.innerHTML=html;vorschau.stand=html;}
  }
  /* Fuß */
  const felder=neu?[el.display_name.value,el.username.value,el.password.value].filter(Boolean).length:(!el.display_name.disabled&&el.display_name.value.trim()!==user.display_name?1:0)+(el.password?.value?1:0)+(el.enabled&&el.enabled.checked!==user.enabled?1:0);
  F.anzahl=anders+felder;if(!F.laeuft){$('.rf-fuss .primary',d).disabled=!neu&&!F.anzahl;$('#rf-zurueck').disabled=!neu&&!F.anzahl;}
  $('.rf-stand',d).textContent=neu?(an.size?`${zahlRechte(an.size)} ausgesucht`:''):!F.anzahl?'Nichts geändert':F.anzahl===1?'1 Änderung':`${number(F.anzahl)} Änderungen`;
  $('.rf-fuss',d).classList.toggle('offen',!!F.anzahl);$('#rechte-merker')?.classList.toggle('geaendert',!!F.anzahl);$('.rf-fehler',d).textContent='';
 }

 /* Suche: verzeiht Tippfehler, kennt andere Wörter und überliest „wer darf …“. */
 function treffer(suche){
  const glatt=w=>w.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,''),alle=suche.split(/[\s,.;:!?]+/).filter(Boolean),kern=alle.filter(w=>!FUELLWORT.test(glatt(w))),punkte=new Map(F.katalog.map(p=>[p.id,0]));
  for(const w of kern.length?kern:alle){
   // In den Suchworten zählt nur der Anfang: „sperren“ meint nicht „entsperren“.
   const roh=F.katalog.map(p=>{const worte=SUCHWORTE.filter(([re])=>re.test(p.id)).map(x=>x[1]).join(' '),n=passt(w,worte);return {p,worte,oben:Math.max(passt(w,p.name),n===2?0:n),unten:Math.max(passt(w,p.hilfe),passt(w,p.gruppe))};});
   // Steht das Wort im Namen oder in den Suchworten, zählt eine bloße Erwähnung in der Erklärung oder im Namen der Gruppe nicht.
   let da=roh.filter(r=>r.oben>1);if(!da.length)da=roh.filter(r=>r.unten>1);
   // Nirgends genau so geschrieben? Dann das Ähnlichste.
   if(!da.length){
    const frage=suchFalte(w),nah=roh.filter(r=>r.oben||r.unten).map(r=>[r,Math.min(...(r.oben?`${r.p.name} ${r.worte}`:`${r.p.hilfe} ${r.p.gruppe}`).split(/\s+/).map(suchFalte).filter(Boolean).map(x=>suchAbstand(x,frage)))+(r.oben?0:.5)]),best=Math.min(...nah.map(x=>x[1]));
    da=nah.filter(x=>x[1]===best).map(x=>x[0]);
   }
   for(const r of da)punkte.set(r.p.id,punkte.get(r.p.id)+1);
  }
  const meiste=Math.max(...punkte.values());return new Set(meiste?[...punkte].filter(([,n])=>n===meiste).map(([id])=>id):[]);
 }
 function filtern(){
  const suche=$('#rf-suche').value.trim(),nur=$('#rf-nur-an').checked,funde=suche?treffer(suche):null;let da=0;
  $$('.rf-gruppe',fenster).forEach((g,i)=>{
   let n=0;for(const z of $$('.rf-recht',g)){const id=z.dataset.recht,zeigen=(!funde||funde.has(id))&&(!nur||F.gemerkt.has(id)||F.an.has(id));z.hidden=!zeigen;if(zeigen)n++;}
   da+=n;g.hidden=!n;g.classList.toggle('gefiltert',!!(funde||nur));aufmachen(g,funde||nur?true:F.auf.has(i),false);
  });
  // Eine Überschrift ohne sichtbare Gruppe darunter verschwindet mit.
  for(const h of $$('.rf-bereich',fenster)){let g=h.nextElementSibling,sichtbar=false;while(g&&!g.matches('.rf-bereich')){if(!g.hidden)sichtbar=true;g=g.nextElementSibling;}h.hidden=!sichtbar;}
  $('#rf-nichts').hidden=!!da;$('#rf-nichts h3').textContent=suche?'Dazu gibt es kein Recht':'Noch nichts erlaubt';$('#rf-nichts p').textContent=suche?'Schreib es anders oder schau dir alle an.':'Nimm oben ein fertiges Paket oder schau dir alle Rechte an.';
  $('#rf-treffer').textContent=!da||!(suche||nur)?'':`${zahlRechte(da)} ${suche?'gefunden':'erlaubt'}.`;
 }
 function aufmachen(g,auf,merken=true){const i=Number(g.dataset.gruppe);$('.rf-auf',g).setAttribute('aria-expanded',String(auf));$('.rf-rechte',g).hidden=!auf;if(merken)auf?F.auf.add(i):F.auf.delete(i);}
 function binden(){
  const d=fenster,f=$('form',d),neu=!F.user,darf=!!F.m.can_permissions;
  $('[data-rf-zu]',d).onclick=zuFragen;
  $('#rf-zurueck').onclick=()=>{
   if(neu){zuFragen();return;}
   F.an=new Set(F.vorher);F.eigene=null;for(const e of f.elements)if(['display_name','password','enabled'].includes(e.name))e.type==='checkbox'?e.checked=e.defaultChecked:e.value=e.defaultValue;
   notiz();if(darf)filtern();stand();$('#rf-ansage').textContent='Alles ist wieder wie vorher.';$('#rf-titel').focus({preventScroll:true});
  };
  if(neu){
   // Der Anmeldename wird aus dem Namen vorgeschlagen, bis jemand ihn selbst ändert.
   let selbst=false;const {username,display_name}=f.elements;
   username.addEventListener('input',()=>{selbst=!!username.value;username.value=username.value.toLowerCase().replace(/\s+/g,'-');});
   display_name.addEventListener('input',()=>{if(!selbst)username.value=display_name.value.toLowerCase().replace(/ä/g,'ae').replace(/ö/g,'oe').replace(/ü/g,'ue').replace(/ß/g,'ss').normalize('NFD').replace(/[^a-z0-9._ -]/g,'').trim().replace(/\s+/g,'-').replace(/^[._-]+/,'').slice(0,32);});
  }
  /* Schalter und Karten kommen bei „change“ dran. Hier geht es nur um getippten Text. */
  f.addEventListener('input',e=>{if(!['checkbox','radio','search'].includes(e.target.type))stand();});
  f.addEventListener('change',e=>{
   const x=e.target,g=x.closest('.rf-gruppe');if(x.id==='rf-nur-an'){F.gemerkt=new Set(F.an);filtern();return;}
   if(x.name==='paket'){
    const paket=F.pakete.find(p=>p.key===x.value),vor=new Set(F.an);if(!paket&&!F.eigene){notiz($('#rf-paket-notiz'),'Such dir unter „Genau einstellen“ aus, was die Person darf.');return;}
    F.an=new Set(paket?paket.rechte:F.eigene);const dazu=[...F.an].filter(id=>!vor.has(id)).length,weg=[...vor].filter(id=>!F.an.has(id)).length;
    notiz($('#rf-paket-notiz'),dazu||weg?`${[dazu?`${zahlRechte(dazu)} dazu`:'',weg?`${zahlRechte(weg)} weniger`:''].filter(Boolean).join(', ')}.`:'Das ist schon so eingestellt.',dazu||weg?vor:null);
   }else if(x.classList.contains('rf-alle')){
    // Gesperrte Rechte zählen nicht mit. Sonst ließe sich eine halb gesperrte Gruppe nie wieder ausschalten.
    const liste=F.gruppen[Number(g.dataset.gruppe)].rechte.filter(p=>!F.grund(p)).map(p=>p.id),an=!liste.every(id=>F.an.has(id)),{vor,mit}=umschalten(liste,an);
    notiz($('.rf-notiz',g),`${!an?'Hier ist jetzt alles aus.':liste.length<F.gruppen[Number(g.dataset.gruppe)].rechte.length?'Hier ist jetzt alles an, was du vergeben kannst.':'Hier ist jetzt alles an.'}${mit.length?` ${an?'Dafür ist auch an':'Damit fällt auch weg'}: ${namenListe(mit)}.`:''}`,vor);
   }else if(x.closest('.rf-recht')){
    const {vor,mit}=umschalten([x.value],x.checked);notiz($('.rf-notiz',x.closest('.rf-recht')),mit.length?`${x.checked?'Dafür ist auch an':'Damit fällt auch weg'}: ${namenListe(mit)}.`:'',mit.length?vor:null);
   }else if(x.name!=='enabled')return;
   if($('#rf-nur-an')?.checked)filtern();stand();
  });
  f.addEventListener('click',e=>{const b=e.target.closest('.rf-auf');if(b)aufmachen(b.closest('.rf-gruppe'),b.getAttribute('aria-expanded')!=='true');
   // „Eigene Auswahl“: Der Klick führt gleich zur Liste, in der man aussuchen kann.
   if(e.target.name==='paket'&&e.target.value==='eigen'&&e.detail){$('.rf-genau',d).open=true;$('.rf-genau',d).scrollIntoView({block:'start'});}});
  if(darf){
   const s=$('#rf-suche');s.addEventListener('input',filtern);$('#rf-alle-zeigen').onclick=()=>{s.value='';$('#rf-nur-an').checked=false;filtern();s.focus();};
   s.addEventListener('keydown',e=>{
    if(e.key==='Enter'){e.preventDefault();$('.rf-gruppe:not([hidden]) .rf-recht:not([hidden]) input:not(:disabled)',d)?.focus();}
    if(e.key==='Escape'&&s.value){e.preventDefault();s.value='';filtern();}
   });
   filtern();
  }
  stand();
  f.onsubmit=async e=>{
   e.preventDefault();if(F.laeuft)return;const Z=F;let text='';Z.laeuft=true;
   try{const payload=await pruefen(f);if(F===Z&&payload){for(const b of $$('.rf-fuss button',d))b.disabled=true;await senden(payload);}}
   catch(err){text=err.message;if(err.wartet&&F===Z){Z.laeuft=false;schliessen();return;}// „Erst fragen“: Es liegt bei Basti. Das sagt operator-live.js.
    if(F===Z&&err.feld){for(let k=err.feld.closest('details');k;k=k.parentElement.closest('details'))k.open=true;err.feld.focus({preventScroll:true});err.feld.scrollIntoView({block:'center'});}}
   Z.laeuft=false;if(F===Z){stand();$('.rf-fehler',d).textContent=text;}
  };
 }
 /* Prüft die Eingaben und stellt bei heiklen neuen Rechten genau eine Frage. Gibt nichts zurück, wenn jemand abbricht. */
 async function pruefen(f){
  const {user,m,an,vorher}=F,el=f.elements,anzeige=el.display_name.value.trim(),passwort=el.password?.value||'',rechte=[...an].sort(),aktiv=el.enabled?el.enabled.checked:true,payload={},bei=(feld,text)=>Object.assign(Error(text),{feld});
  if(!anzeige)throw bei(el.display_name,'Bitte trag ein, wie die Person heißt.');
  if(!user){
   payload.username=el.username.value.trim().toLowerCase();
   if(!/^[a-z0-9][a-z0-9._-]{2,31}$/.test(payload.username))throw bei(el.username,'Der Name zum Anmelden braucht mindestens 3 Zeichen. Erlaubt sind kleine Buchstaben und Zahlen.');
   if(!passwort)throw bei(el.password,'Bitte gib ein Passwort ein. Du kannst dir auch eines vorschlagen lassen.');
  }
  if(passwort&&passwort.length<12)throw bei(el.password,'Das Passwort ist zu kurz. Es braucht mindestens 12 Zeichen.');
  if(!user)Object.assign(payload,{display_name:anzeige,enabled:m.can_disable?aktiv:true,permissions:m.can_permissions?rechte:[],password:passwort});
  else{
   if(m.can_edit&&anzeige!==user.display_name)payload.display_name=anzeige;
   if(m.can_password&&passwort)payload.password=passwort;
   if(m.can_disable&&aktiv!==user.enabled)payload.enabled=aktiv;
   if(m.can_permissions&&!gleich(rechte,[...vorher]))payload.permissions=rechte;
   if(!Object.keys(payload).length)return null;
  }
  if(!m.can_permissions)return payload;
  const heikel=F.katalog.filter(p=>p.vorsicht&&an.has(p.id)&&!vorher.has(p.id));
  if(!user&&!rechte.length&&!await ask('Ohne Rechte anlegen?',`${anzeige} kann sich dann anmelden, sieht aber noch nichts.`,'Trotzdem anlegen'))return null;
  if(heikel.length&&!await ask(`Vertraust du ${anzeige}?`,`${heikel.length===1?'Mit diesem neuen Recht':'Mit diesen neuen Rechten'} kann man viel kaputt machen:\n\n${heikel.slice(0,6).map(p=>`• ${p.name}`).join('\n')}${heikel.length>6?`\n• und ${heikel.length-6} weitere`:''}\n\nGib das nur Leuten, denen du ganz vertraust.`,'Ja, erlauben','Noch einmal ansehen',true))return null;
  return payload;
 }
 async function senden(payload){
  const {user}=F,anzeige=payload.display_name||name(user);
  await api(user?'/api/users/'+encodeURIComponent(user.id):'/api/users',{method:user?'PATCH':'POST',body:JSON.stringify(payload)});
  fertig=!user||payload.password?{fuer:currentUser.id,text:`Seite: ${location.origin}\nName: ${user?user.username:payload.username}\nPasswort: ${payload.password}`}:null;
  schliessen(false);meldung(!user?`Der Zugang für ${anzeige} ist fertig.`:payload.permissions||payload.password?`Gespeichert. ${anzeige} muss sich einmal neu anmelden.`:'Gespeichert.');await renderAccessV3();
  if(fertig){$('.zugang-fertig')?.scrollIntoView({block:'center'});$('.zugang-fertig button')?.focus({preventScroll:true});}else $(`[data-edit-account="${CSS.escape(user.id)}"]`)?.focus({preventScroll:true});
 }

 /* --- Zugänge --- */
 function zugaengeZeichnen(list,auth){
  const m=list.management||{can_create:false,can_edit:false,can_password:false,can_permissions:false,can_disable:false,grantable_permissions:[]};
  const katalog=katalogLesen(list.catalog||auth.permission_catalog||[]),bearbeiten=m.can_edit||m.can_password||m.can_permissions;
  // Das Passwort sieht nur, wer es gerade vergeben hat, nicht das nächste Konto auf demselben Gerät.
  if(fertig?.fuer!==currentUser.id)fertig=null;
  $('#zugaenge').innerHTML=`<div class="zugang-kopf"><div><h2>Wer darf rein?</h2><p>Jeder bekommt einen eigenen Namen und ein eigenes Passwort. Unter „Ändern“ legst du fest, was jemand sieht und darf.</p></div>${m.can_create?'<button type="button" class="primary" id="zugang-neu" aria-haspopup="dialog">Person hinzufügen</button>':''}</div>
  ${fertig?`<div class="zugang-fertig">${figur('jarvis','froh')}<div><strong>Schick das der Person privat:</strong><pre>${esc(fertig.text)}</pre><div class="button-row"><button type="button" class="primary" data-kopie="${esc(fertig.text)}">Kopieren</button><button type="button" class="quiet" id="fertig-weg">Erledigt</button></div></div></div>`:''}
  <ul class="zugaenge">${(list.users||[]).map(u=>`<li data-zugang="${esc(u.id)}" class="${u.enabled?'':'gesperrt'}"><div class="zugang-zeile"><span class="person-bild" aria-hidden="true">${esc(ersterBuchstabe(name(u)))}</span><div class="zugang-name"><strong>${esc(name(u))}</strong><small>${esc(u.enabled?kurzText(u,katalog):'Gesperrt, kommt gerade nicht rein')}</small></div>${u.manageable&&!u.is_owner?`<div class="button-row">${bearbeiten?`<button type="button" class="quiet" data-edit-account="${esc(u.id)}" aria-haspopup="dialog" aria-label="${esc(name(u))} ändern">Ändern</button>`:''}${m.can_disable?`<button type="button" class="quiet" data-toggle-account="${esc(u.id)}" aria-label="${esc(name(u))} ${u.enabled?'sperren':'freischalten'}">${u.enabled?'Sperren':'Freischalten'}</button>`:''}</div>`:u.is_owner?'':`<small class="zugang-schutz">${esc(u.id===currentUser.id?'Das bist du':'Nur Basti kann das ändern')}</small>`}</div></li>`).join('')}</ul>`;
  if($('#zugang-neu'))$('#zugang-neu').onclick=()=>oeffnen(null,katalog,m);
  if($('#fertig-weg'))$('#fertig-weg').onclick=()=>{fertig=null;$('.zugang-fertig').remove();};
  for(const b of $$('[data-edit-account]'))b.onclick=()=>oeffnen(list.users.find(u=>u.id===b.dataset.editAccount),katalog,m);
  for(const b of $$('[data-toggle-account]'))b.onclick=async()=>{
   const user=list.users.find(u=>u.id===b.dataset.toggleAccount);
   try{
    if(user.enabled&&!await ask(`${name(user)} sperren?`,`${name(user)} kommt dann nicht mehr auf diese Seite. Du kannst das jederzeit wieder ändern.`,'Sperren'))return;
    buttonBusy(b,true);await api('/api/users/'+encodeURIComponent(user.id),{method:'PATCH',body:JSON.stringify({enabled:!user.enabled})});
    meldung(user.enabled?`${name(user)} ist gesperrt.`:`${name(user)} darf wieder rein.`);await renderAccessV3();
   }catch(e){meldung(e.message,true);}finally{buttonBusy(b,false);}
  };
  gleichOeffnen();
 }

 window.renderAccessV3=async function renderAccessV3(){
  const lauf=++durchlauf,aktuell=()=>lauf===durchlauf&&page==='access';
  if(!$('#accounts-root'))$('#content').innerHTML='<div id="accounts-root" class="panel laden">Einen Moment …</div>';
  try{
   const auth=await api('/api/auth'),user=auth.user;
   if(!aktuell())return;
   if(!user)throw Error('Bitte melde dich neu an.');
   currentUser=user;if(auth.permission_catalog)permissionCatalog=auth.permission_catalog;const verwaltet=user.is_owner||(user.permissions||[]).some(p=>p.startsWith('users.'));
   const list=verwaltet?await api('/api/users'):null;if(!aktuell())return;
   const prefs={identity_order:'name',theme:'retro',reduced_motion:false,...user.preferences},passwortOffen=$('#passwort-klappe')?.open,appKnopf=$('#install-app');
   $('#content').innerHTML=`<div id="accounts-root" class="konto-seite">${designTafel(prefs)}<div class="konto-oben">${kontoTafel(user,auth)}${ansichtTafel(prefs)}</div>${list?'<section class="panel" id="zugaenge"></section>':''}<form id="rechte-merker" hidden></form></div>`;
   if(appKnopf)$('#content').append(appKnopf);// Der Knopf „Als App aufs Handy“ kommt aus mobile.js.
   if(passwortOffen)$('#passwort-klappe').open=true;
   designBinden();passwortBinden();if(list)zugaengeZeichnen(list,auth);
  }catch(e){if(aktuell())$('#content').innerHTML=empty('Das konnte gerade nicht geladen werden.',e.message);meldung(e.message,true);}
 };
})();
