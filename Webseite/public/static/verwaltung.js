/* Discord: Einstellungen, Moderation, Protokoll. Rechte und Werte prüft der Server noch einmal. */

/* ---------- Einstellungen ---------- */
/* Aufgaben je Bot: [Schlüssel, Name, ein Satz]. Die Schlüssel stehen in PERSONA_FEATURES (settings_schema.py). */
const AUFGABEN={
 jarvis:[
  ['Für deine Leute',[
   ['join_log','Neue Leute begrüßen','Schreibt eine Nachricht, wenn jemand auf den Server kommt.'],
   ['birthdays','Zum Geburtstag gratulieren','Wer seinen Geburtstag einträgt, bekommt einen Gruß.'],
   ['notifications','Videos und Streams melden','Schreibt in Discord, wenn du etwas Neues hochlädst oder live gehst.'],
   ['activity','Punkte (XP) zählen','Wer schreibt und redet, sammelt Punkte und steigt auf.'],
   ['rank','Rangkarte zeigen','Mit einem Befehl sieht jeder seine Punkte und seine Stufe.'],
   ['links','Deine Links zeigen','Zum Beispiel deinen YouTube-Kanal, wenn jemand danach fragt.']]],
  ['Mitschreiben',[
   ['message_logs','Nachrichten im Blick behalten','Notiert, wenn jemand eine Nachricht ändert oder löscht.'],
   ['server_logs','Änderungen am Server notieren','Zum Beispiel neue Kanäle und Rollen.']]],
  ['Wieder erlauben',[
   ['untimeout','Pausen beenden','Jemand darf sofort wieder schreiben.'],
   ['unban','Sperren aufheben','Jemand darf wieder auf den Server.'],
   ['reinvite','Wieder einladen','Schickt einen Link zum Zurückkommen.']]]],
 ultron:[
  ['Auf Leute aufpassen',[
   ['timeout','Pausen geben','Jemand kann eine Zeit lang nicht schreiben (Timeout).'],
   ['kick','Leute rauswerfen','Jemand fliegt vom Server, darf aber wiederkommen.'],
   ['ban','Leute sperren','Jemand fliegt raus und kann nicht mehr zurück.']]],
  ['Für deine Leute',[
   ['leave_log','Tschüss sagen','Schreibt eine Nachricht, wenn jemand den Server verlässt.']]]]
};
const ZEIT_ORTE=[['Europe/Vienna','Wien'],['Europe/Berlin','Berlin'],['Europe/Zurich','Zürich']];
const ZEIT_WEITERE=[['Europe/Luxembourg','Luxemburg'],['Europe/Amsterdam','Amsterdam'],['Europe/London','London'],['Europe/Paris','Paris'],['Europe/Rome','Rom'],['Europe/Madrid','Madrid'],['Europe/Warsaw','Warschau'],['Europe/Athens','Athen'],['Europe/Istanbul','Istanbul'],['America/New_York','New York'],['America/Los_Angeles','Los Angeles'],['Asia/Tokyo','Tokio'],['UTC','Weltzeit (UTC)']];
function ortName(zone){return [...ZEIT_ORTE,...ZEIT_WEITERE].find(([z])=>z===zone)?.[1]||String(zone||'').split('/').pop().replaceAll('_',' ');}
function zeitzonen(wert){
 const bekannt=[...ZEIT_ORTE,...ZEIT_WEITERE],namen=new Set(bekannt.map(([z])=>z));
 let alle=[];try{alle=Intl.supportedValuesOf('timeZone').filter(z=>!namen.has(z));}catch(e){/* Ältere Browser kennen die Liste nicht. */}
 if(wert&&!namen.has(wert)&&!alle.includes(wert))alle.unshift(wert);
 return `${auswahl(ZEIT_ORTE,wert)}<optgroup label="Weitere">${auswahl(ZEIT_WEITERE,wert)}</optgroup>${alle.length?`<optgroup label="Alle anderen">${auswahl(alle.map(z=>[z,z.replaceAll('_',' ')]),wert)}</optgroup>`:''}`;
}
/* Abstände als Auswahl. Ein selbst eingetragener Wert bleibt erhalten und steht mit in der Liste. */
function abstandText(sekunden){
 const s=Number(sekunden);if(s<60)return `alle ${number(s)} Sekunden`;if(s===60)return 'jede Minute';
 if(s===3600)return 'jede Stunde';if(s%3600===0)return `alle ${number(s/3600)} Stunden`;
 return s%60===0?`alle ${number(s/60)} Minuten`:`alle ${number(s)} Sekunden`;
}
function abstaende(werte,wert){return [...new Set([...werte,Number(wert)].filter(Number.isFinite))].sort((a,b)=>a-b).map(s=>[s,abstandText(s)]);}
function vwKanal(id){const ch=(guild()?.channels||[]).find(c=>String(c.id)===String(id));return ch?'#'+ch.name:'';}

let einstellungOffen=null;
const breiteSeite=matchMedia('(min-width:801px) and (min-height:521px),(min-width:801px) and (pointer:fine)');
/* Links die Themen, rechts der Inhalt. Am Handy klappt der Inhalt unter dem Thema auf. */
function abschnitteZeichnen(teile){
 return `<div class="abschnitte">${teile.map(t=>`<section class="abschnitt" data-abschnitt="${t.id}"><button type="button" class="abschnitt-knopf" id="abschnitt-${t.id}" aria-expanded="false" aria-controls="inhalt-${t.id}"><span class="icon">${svgIcon(t.icon)}</span><span class="abschnitt-name"><strong>${esc(t.titel)}</strong><small>${esc(t.kurz())}</small><span class="abschnitt-punkt">Noch nicht gespeichert</span></span></button><div class="abschnitt-inhalt panel" id="inhalt-${t.id}" role="region" aria-labelledby="abschnitt-${t.id}" hidden>${t.inhalt}</div></section>`).join('')}</div>`;
}
function abschnittZeigen(id,hin=false){
 einstellungOffen=id||null;
 for(const s of $$('.abschnitt')){
  const an=s.dataset.abschnitt===id,knopf=$('.abschnitt-knopf',s);
  s.classList.toggle('offen',an);knopf.setAttribute('aria-expanded',String(an));$('.abschnitt-inhalt',s).hidden=!an;
  if(an&&hin&&!breiteSeite.matches)knopf.scrollIntoView({block:'start'});
 }
}
breiteSeite.addEventListener('change',()=>{const erster=$('.abschnitt');if(breiteSeite.matches&&erster&&!$('.abschnitt.offen'))abschnittZeigen(erster.dataset.abschnitt);});

function configuration(){
 const c=settings(),wer=bot==='jarvis'?'Jarvis':'Ultron',jarvis=bot==='jarvis',lesen=can('view.settings'),teile=[];
 const darf=name=>can(settingPermissions[name]||'edit.general'),zu=an=>an?'':'disabled';
 const teil=(t,rechte)=>{if(lesen||rechte.some(can))teile.push(t);};
 // Nach dem Speichern stimmt auch der kurze Stand in der Themenliste wieder.
 const sichern=async(patch,knopf)=>{const r=await action('settings',{patch},knopf);if(knopf&&!knopf.isConnected)return r;for(const t of teile){const el=$(`#abschnitt-${t.id} small`);if(el)el.textContent=t.kurz();}return r;};

 const gruppen=AUFGABEN[bot],schluessel=gruppen.flatMap(([,liste])=>liste.map(([k])=>k)),an=k=>(settings().features||[]).includes(k),/* Ohne das Recht dazu schickt der Server die Aufgaben nicht mit. */aufgabenDa=()=>Array.isArray(guild()?.settings?.features),textSchalter=()=>schalter({name:'log_message_content',label:'Auch den Text der Nachricht aufheben',an:!!c.log_message_content,hinweis:'Dann siehst du, was vorher da stand.',hilfe:'log_message_content'});
 teil({id:'aufgaben',titel:`Was ${wer} macht`,icon:'<path d="M4 7h9M4 17h5M17 4v6M13 14v6"/><circle cx="17" cy="7" r="3"/><circle cx="13" cy="17" r="3"/>',kurz:()=>aufgabenDa()?`${schluessel.filter(an).length} von ${schluessel.length} sind an`:'Was im Protokoll steht',
  inhalt:`<h2>Was ${wer} macht</h2><p>Schalte an, was du brauchst. Den Rest lässt du aus.</p><form id="aufgaben-form">${!aufgabenDa()?textSchalter():gruppen.map(([name,liste])=>`<fieldset class="schalter-gruppe"><legend>${esc(name)}</legend>${liste.map(([k,label,satz])=>schalter({name:k,label,an:(c.features||[]).includes(k),hinweis:satz})+(k==='message_logs'?`<div class="unter-schalter">${textSchalter()}</div>`:'')).join('')}</fieldset>`).join('')}${speichern()}</form><div id="aufgaben-danach" class="hinweis-zeile" hidden><p>Damit Discord die Befehle dazu zeigt oder versteckt, musst du sie dort noch aktualisieren.</p><button type="button" class="quiet" id="aufgaben-uebertragen">In Discord aktualisieren</button></div>`,
  binden(){
   teileSperren($('#aufgaben-form'),[[schluessel.map(k=>`[name=${k}]`).join(),'edit.general.funktionen'],['[name=log_message_content]','edit.general.protokoll']]);
   bindForm('#aufgaben-form',async(f,b)=>{
    const patch={};if(aufgabenDa()&&can('edit.general.funktionen'))patch.features=schluessel.filter(k=>f.elements[k].checked);
    if(f.elements.log_message_content&&can('edit.general.protokoll'))patch.log_message_content=f.elements.log_message_content.checked;
    const vorher=schluessel.filter(an).join(),r=await sichern(patch,b);
    if(f.isConnected&&!r?.waiting&&can('run.sync')&&patch.features&&vorher!==patch.features.join())$('#aufgaben-danach').hidden=false;
   });
   $('#aufgaben-uebertragen').onclick=e=>{const zeile=$('#aufgaben-danach');action('sync',{},e.currentTarget).then(()=>{zeile.hidden=true;}).catch(err=>toast(err.message,true));};
  }},jarvis?['edit.general.funktionen','edit.general.protokoll']:['edit.general.funktionen']);

 if(jarvis){
  const ziel=c.channels?vwKanal(c.channels.birthdays):'';
  teil({id:'geburtstage',titel:'Geburtstage',icon:'<path d="M4 20h16v-7H4zM4 13c2 0 2 2 4 2s2-2 4-2 2 2 4 2 2-2 4-2M12 13V8M12 5v.01"/>',kurz:()=>{const s=settings();return s.birthday_time?`${s.birthday_time} Uhr, ${ortName(s.timezone)}`:'Uhrzeit und Ort';},
   inhalt:`<h2>Geburtstage</h2><p>Deine Leute tragen ihren Geburtstag selbst ein. Dafür tippen sie in Discord <strong>/geburtstag</strong>. Jarvis gratuliert dann von allein.</p>
   ${c.features&&!an('birthdays')?`<div class="hinweis-zeile"><p>Das Gratulieren ist gerade ausgeschaltet.</p><button type="button" class="quiet" data-zu-abschnitt="aufgaben">Einschalten</button></div>`:c.channels?`<div class="hinweis-zeile"><p>${ziel?`Der Gruß kommt in den Kanal <strong>${esc(ziel)}</strong>.`:'Es ist noch kein Kanal ausgewählt. Ohne Kanal kann Jarvis nicht gratulieren.'}</p>${pageAllowed('channels')?`<a class="knopf quiet" href="#channels">${ziel?'Kanal ändern':'Kanal auswählen'}</a>`:''}</div>`:''}
   <form id="geburtstag-form" novalidate><div class="form-grid">${feld({name:'birthday_time',label:'Um wie viel Uhr?',typ:'time',wert:c.birthday_time,attr:'required'})}${feld({name:'timezone',label:'Uhrzeit von welchem Ort?',optionenHtml:zeitzonen(c.timezone),hinweis:'Sommer- und Winterzeit passt Jarvis selbst an.'})}</div>${feld({name:'leap_day',label:'Wer am 29. Februar Geburtstag hat',optionen:[['feb28','bekommt den Gruß am 28. Februar'],['mar1','bekommt den Gruß am 1. März'],['only_leap_years','bekommt ihn nur, wenn es den Tag gibt (alle 4 Jahre)']],wert:c.leap_day,hilfe:'leap'})}${speichern()}</form>`,
   binden(){
    if(!can('edit.birthdays'))formSperren($('#geburtstag-form'));
    bindForm('#geburtstag-form',async(f,b)=>{if(!f.elements.birthday_time.value)throw Error('Bitte eine Uhrzeit eintragen, zum Beispiel 09:00.');await sichern({birthday_time:f.elements.birthday_time.value.slice(0,5),timezone:f.elements.timezone.value,leap_day:f.elements.leap_day.value},b);});
   }},['edit.birthdays']);

  const zahl=(name,label,einheit,extra={})=>feld({name,label,typ:'number',wert:c[name]??0,einheit,attr:`min="${currentBot().schema?.[name]?.min??0}" max="1000000" step="1" inputmode="numeric" required`,...extra});
  teil({id:'xp',titel:'Punkte (XP)',icon:'<path d="m12 3 2.7 5.6 6.1.8-4.5 4.2 1.1 6.1L12 16.8l-5.4 2.9 1.1-6.1-4.5-4.2 6.1-.8z"/>',kurz:()=>{const s=settings();return s.text_xp===undefined?'Punkte fürs Schreiben und Reden':`${number(s.text_xp)} XP je Nachricht`;},
   inhalt:`<h2>Punkte (XP)</h2><p>Wer mitmacht, sammelt Punkte. Mit genug Punkten steigt man eine Stufe auf.</p>
   ${c.features&&!an('activity')?`<div class="hinweis-zeile"><p>Das Zählen ist gerade ausgeschaltet.</p><button type="button" class="quiet" data-zu-abschnitt="aufgaben">Einschalten</button></div>`:''}
   <form id="punkte-form" novalidate>${c.text_xp===undefined?'':`<h3>Fürs Schreiben</h3><div class="zahlen-felder">${zahl('text_xp','Punkte je Nachricht','XP')}${zahl('minimum_message_length','Ab dieser Länge','Zeichen')}${zahl('text_cooldown_seconds','Pause dazwischen','Sekunden',{hinweis:'0 heißt: keine Pause.',hilfe:'text_cooldown_seconds'})}</div>`}
   ${c.voice_enabled===undefined?'':`<h3>Fürs Reden im Sprachchat</h3>${schalter({name:'voice_enabled',label:'Im Sprachchat gibt es Punkte',an:!!c.voice_enabled,hinweis:'Jarvis hört nicht zu. Er zählt nur die Zeit.',hilfe:'voice_enabled'})}<div class="zahlen-felder" id="punkte-sprache">${zahl('voice_xp_per_minute','Punkte je Minute','XP')}${zahl('voice_minimum_members','Mindestens so viele Leute','Leute')}</div>
   <h3>Für Sprachnachrichten</h3><div class="zahlen-felder">${zahl('voice_message_xp_per_minute','Punkte je Minute Aufnahme','XP',{hinweis:'0 heißt: keine Punkte dafür.'})}</div>`}
   <div class="beispiel" id="punkte-beispiel" aria-live="polite"></div>${speichern()}</form>`,
   binden(){
    const f=$('#punkte-form'),wert=k=>Math.max(0,Math.floor(Number(f.elements[k]?.value)||0)),schreiben=!!f.elements.text_xp,sprechen=!!f.elements.voice_enabled;
    const zeigen=()=>{
     const sprache=sprechen&&f.elements.voice_enabled.checked;if(sprechen)$('#punkte-sprache').hidden=!sprache;
     // Das Beispiel rechnet beides zusammen. Fehlt eine Hälfte, wäre es falsch.
     $('#punkte-beispiel').hidden=!schreiben||!sprechen;
     const text=10*wert('text_xp'),reden=sprache?30*wert('voice_xp_per_minute'):0,summe=text+reden,stufe=Math.floor(Math.sqrt(summe/100));
     $('#punkte-beispiel').innerHTML=`<strong>So rechnet Jarvis</strong><p>Max schreibt 10 Nachrichten: ${number(text)} XP.${sprache?` Dann redet er 30 Minuten: ${number(reden)} XP.`:''} Zusammen sind das <strong>${number(summe)} XP</strong>. Damit ist er auf Stufe ${number(stufe)}.</p>${wert('text_cooldown_seconds')?`<p>Zwischen zwei Nachrichten müssen ${number(wert('text_cooldown_seconds'))} Sekunden liegen, sonst zählt nur die erste.</p>`:''}`;
    };
    f.addEventListener('input',zeigen);f.addEventListener('change',zeigen);zeigen();
    teileSperren(f,[['[name=text_xp],[name=minimum_message_length],[name=text_cooldown_seconds]','edit.activity.text'],['[name^=voice_]','edit.activity.sprache']]);
    bindForm(f,async(form,b)=>{
     const patch={};if(sprechen&&can('edit.activity.sprache'))patch.voice_enabled=form.elements.voice_enabled.checked;
     for(const k of ['text_xp','minimum_message_length','text_cooldown_seconds','voice_xp_per_minute','voice_minimum_members','voice_message_xp_per_minute']){
      if(!form.elements[k]||form.elements[k].disabled)continue;const v=form.elements[k].value.trim();if(!/^\d+$/.test(v))throw Error('Bitte überall eine ganze Zahl eintragen.');patch[k]=Number(v);
     }
     if(patch.voice_minimum_members<1)throw Error('Im Sprachchat muss mindestens 1 Person sein.');
     await sichern(patch,b);
    });
   }},['edit.activity']);

  const rollen=wert=>{
   const liste=vwRollen();
   return `<option value="">Rolle auswählen</option>${liste.map(r=>{const zuviel=rolleZuMaechtig(r);return `<option value="${esc(r.id)}" ${String(wert)===String(r.id)?'selected':''} ${zuviel&&String(wert)!==String(r.id)?'disabled':''}>${esc(idLabel(r.name,r.id))}${zuviel?' (darf zu viel)':''}</option>`;}).join('')}${wert&&!liste.some(r=>String(r.id)===String(wert))?`<option value="${esc(wert)}" selected>Gelöschte Rolle</option>`:''}`;
  };
  const zeile=(stufe='',rolle='')=>`<div class="stufen-zeile">${feld({name:'level',label:'Ab Stufe',typ:'number',wert:stufe,attr:'min="0" step="1" inputmode="numeric" required',hinweis:' '})}${feld({name:'role',label:'Rolle dafür',optionenHtml:rollen(rolle),attr:'required'})}<button type="button" class="icon-button stufe-weg" aria-label="Diese Belohnung entfernen" title="Entfernen">${svgIcon('<path d="M5 7h14M10 7V4h4v3M7 7l1 13h8l1-13"/>')}</button></div>`;
  teil({id:'belohnungen',titel:'Belohnungen',icon:'<circle cx="12" cy="9" r="6"/><path d="m8.5 14-1.5 7 5-3 5 3-1.5-7"/>',kurz:()=>{const n=Object.keys(settings().level_roles||{}).length;return n?`${n} ${n===1?'Rolle':'Rollen'} zu verdienen`:'Noch keine';},
   inhalt:`<h2>Belohnungen</h2><p>Wer eine Stufe erreicht, bekommt automatisch eine Rolle. Zum Beispiel ab Stufe 5 die Rolle „Stammgast“.</p><form id="belohnung-form" novalidate><div id="belohnung-zeilen">${Object.entries(c.level_roles||{}).map(([l,r])=>zeile(l,r)).join('')}</div><p id="belohnung-leer" class="muted">Es gibt noch keine Belohnung.</p><button type="button" class="quiet" id="belohnung-neu">Belohnung hinzufügen</button><p class="small muted abstand">In Discord muss die Rolle von Jarvis über der Belohnung stehen. Sonst darf er sie nicht vergeben.</p>${speichern()}</form>`,
   binden(){
    const f=$('#belohnung-form'),stand=()=>{$('#belohnung-leer').hidden=!!$('.stufen-zeile',f);for(const z of $$('.stufen-zeile',f)){const n=Number($('[name=level]',z).value);$('small',z).textContent=$('[name=level]',z).value===''?'z. B. 5':`ab ${number(n*n*100)} XP`;}formGeaendert(f);};
    f.addEventListener('input',stand);
    f.addEventListener('click',e=>{const weg=e.target.closest('.stufe-weg');if(weg){weg.closest('.stufen-zeile').remove();stand();}});
    $('#belohnung-neu').onclick=()=>{$('#belohnung-zeilen').insertAdjacentHTML('beforeend',zeile());stand();$$('[name=level]',f).at(-1).focus();};stand();
    if(!can('edit.roles'))formSperren(f);
    bindForm(f,async(form,b)=>{
     const level_roles={};
     for(const z of $$('.stufen-zeile',form)){
      const stufe=$('[name=level]',z).value.trim(),rolle=$('[name=role]',z).value;
      if(!/^\d+$/.test(stufe))throw Error('Bitte bei jeder Belohnung eine Stufe eintragen, zum Beispiel 5.');
      if(!rolle)throw Error(`Bitte für Stufe ${stufe} noch eine Rolle auswählen.`);
      // Der Bot würde sonst die ganze Liste ablehnen, ohne zu sagen, welche Zeile schuld ist.
      const gemeint=vwRollen().find(r=>String(r.id)===rolle);
      if(!gemeint)throw Error(`Die Rolle für Stufe ${stufe} gibt es nicht mehr. Wähle eine andere oder nimm die Zeile weg.`);
      if(rolleZuMaechtig(gemeint))throw Error(`Die Rolle „${gemeint.name}“ darf zu viel. Nimm für Stufe ${stufe} eine andere.`);
      if(String(Number(stufe)) in level_roles)throw Error(`Stufe ${stufe} steht zweimal da. Jede Stufe geht nur einmal.`);
      level_roles[String(Number(stufe))]=rolle;
     }
     await sichern({level_roles},b);
    });
   }},['edit.roles']);
 }

 const namen=jarvis?[['welcome','Wenn jemand neu dazukommt'],['birthday','Wenn jemand Geburtstag hat']]:[['farewell','Wenn jemand den Server verlässt']];
 const platz=[['name','Name der Person','Mira'],['server','Name vom Server',guild().name],['member_count','Anzahl der Leute','128']];
 const texte=namen.filter(([k])=>c.messages?.[k]!==undefined);
 if(texte.length)teil({id:'texte',titel:'Texte',icon:'<path d="M4 5h16v11H9l-5 4zM8 9h8M8 12.5h5"/>',kurz:()=>jarvis?'Begrüßung und Geburtstag':'Abschied',
  inhalt:`<h2>Texte</h2><p>Diese Sätze schreibt ${wer}. Drück auf „Name der Person“, dann setzt er dort später den echten Namen ein.</p><form id="texte-form">${texte.map(([k,label])=>`<div class="text-feld" data-text="${k}">${feld({name:k,label,typ:'textarea',wert:c.messages[k],attr:'maxlength="1500" rows="3"'})}<div class="einfuegen">${platz.map(([p,l])=>`<button type="button" class="quiet" data-einfuegen="${p}">${esc(l)}</button>`).join('')}</div><p class="beispiel klein" aria-live="polite"></p></div>`).join('')}${speichern()}</form>${pageAllowed('embeds')?`<div class="hinweis-zeile"><p>Du willst Farben und Bilder? Wenn du dort einen eigenen Text schreibst, gilt der statt diesem hier.</p><a class="knopf quiet" href="#embeds">Nachrichten gestalten</a></div>`:''}`,
  binden(){
   const f=$('#texte-form'),zeigen=()=>{for(const el of $$('.text-feld',f))$('.beispiel',el).textContent='So sieht es aus: '+platz.reduce((t,[p,,w])=>t.replaceAll('{'+p+'}',w),$('textarea',el).value);};
   f.addEventListener('input',zeigen);zeigen();
   f.addEventListener('click',e=>{const b=e.target.closest('[data-einfuegen]');if(!b)return;const t=$('textarea',b.closest('.text-feld'));t.setRangeText('{'+b.dataset.einfuegen+'}',t.selectionStart,t.selectionEnd,'end');t.focus();t.dispatchEvent(new Event('input',{bubbles:true}));});
   if(!can('edit.embeds.texte'))formSperren(f);
   bindForm(f,async(form,b)=>{
    const messages={};
    for(const [k,label] of texte){
     const text=form.elements[k].value,fremd=[...text.matchAll(/\{([^{}]*)\}/g)].map(m=>m[1]).find(p=>!['name','user_id','server','member_count'].includes(p));
     if(fremd!==undefined)throw Error(`„${label}“: {${fremd}} kennt der Bot nicht. Nimm bitte die Knöpfe unter dem Text.`);
     if(/[{}]/.test(text.replace(/\{[^{}]*\}/g,'')))throw Error(`„${label}“: Eine geschweifte Klammer steht allein da. Bitte lösche sie.`);
     messages[k]=text;
    }
    await sichern({messages},b);
   });
  }},['edit.embeds.texte']);

 if(currentUser?.is_owner){
  // Jeder Bot hat seine eigene Liste. Der Schutz wirkt nur bei Ultron, denn nur er wirft raus und sperrt.
  const arten=[['admin_role_ids',`Dürfen ${wer} einstellen`,'Sie können in Discord /einstellungen benutzen.','admin_role_ids'],jarvis?['moderator_role_ids','Dürfen Leute wieder reinlassen','Sie können in Discord Pausen beenden, Sperren aufheben und einladen.','Wer diese Rolle hat, darf im Discord mit Jarvis Pausen beenden und Sperren aufheben.']:['moderator_role_ids','Dürfen Leute pausieren und sperren','Das gilt für die Befehle in Discord.','moderator_role_ids'],...(jarvis?[]:[['protected_role_ids','Sind geschützt','Ultron kann diese Leute nicht pausieren, rauswerfen oder sperren.','protected_role_ids']])];
  teile.push({id:'rollen',titel:'Wer darf was',icon:'<circle cx="8" cy="15" r="4"/><path d="m11 12 9-9M16 7l3 3M14 9l2 2"/>',kurz:()=>{const s=settings(),n=arten.reduce((t,[k])=>t+(s[k]||[]).length,0);return n?`${n} ${n===1?'Rolle':'Rollen'} festgelegt`:'Noch nichts festgelegt';},
   inhalt:`<h2>Wer darf was</h2><p>Das gilt für die Befehle von ${wer} in Discord. Wer diese Seite benutzen darf, legst du unter <a href="#access">Konto &amp; Aussehen</a> fest.</p>${jarvis?'<p class="small muted">Wen Ultron nicht sperren darf, stellst du oben bei Ultron ein.</p>':''}<form id="verwaltungsrollen-form">${arten.map(([k,label,satz,hilfe])=>`<div class="rollen-wahl" data-rollen="${k}"><div class="feld-kopf"><h3>${esc(label)}</h3>${infoKnopf(hilfe,label)}</div><p class="small muted">${esc(satz)}</p><div class="rollen-chips"></div><select aria-label="Rolle hinzufügen: ${esc(label)}"></select><input type="hidden" name="${k}" value="${esc((c[k]||[]).join(','))}"></div>`).join('')}${speichern()}</form>`,
   binden(){
    const f=$('#verwaltungsrollen-form');
    for(const box of $$('.rollen-wahl',f)){
     const feldIn=$('input[type=hidden]',box),liste=$('select',box),ids=()=>feldIn.value.split(',').filter(Boolean);
     const zeichnen=()=>{
      const jetzt=ids();
      $('.rollen-chips',box).innerHTML=jetzt.map(id=>`<span class="rollen-chip">${esc(vwRollenName(id)||'Gelöschte Rolle')}<button type="button" data-rolle-weg="${esc(id)}" aria-label="${esc(vwRollenName(id)||'Rolle')} entfernen">${svgIcon('<path d="m7 7 10 10M17 7 7 17"/>')}</button></span>`).join('')||'<span class="muted">Noch keine Rolle.</span>';
      liste.innerHTML=`<option value="">Rolle hinzufügen …</option>${vwRollen().filter(r=>!jetzt.includes(String(r.id))).map(r=>`<option value="${esc(r.id)}">${esc(idLabel(r.name,r.id))}</option>`).join('')}`;
     };
     const setzen=neu=>{feldIn.value=neu.join(',');zeichnen();formGeaendert(f);};
     liste.onchange=()=>{if(liste.value)setzen([...ids(),liste.value]);};
     box.addEventListener('click',e=>{const weg=e.target.closest('[data-rolle-weg]');if(weg)setzen(ids().filter(id=>id!==weg.dataset.rolleWeg));});zeichnen();
    }
    bindForm(f,async(form,b)=>{const patch={};for(const [k] of arten)patch[k]=form.elements[k].value.split(',').filter(Boolean);await sichern(patch,b);});
   }});
 }

 const technik=[
  ['color',()=>feld({name:'color',label:'Normale Farbe der Nachrichten',typ:'color',wert:/^#[a-f\d]{6}$/i.test(c.color||'')?c.color:'#38bdf8',hinweis:'Der farbige Streifen links neben der Nachricht.',attr:zu(darf('color'))})],
  ['creator_name',()=>jarvis?feld({name:'creator_name',label:'Dein Name in Meldungen',wert:c.creator_name,hinweis:'So nennt dich Jarvis, wenn er ein Video oder einen Stream meldet.',attr:`maxlength="100" required ${zu(darf('creator_name'))}`}):''],
  ['poll_seconds',()=>jarvis?feld({name:'poll_seconds',label:'Nach neuen Videos schauen',optionen:abstaende([30,60,120,300,600,1800],c.poll_seconds),wert:c.poll_seconds,hilfe:'poll_seconds',attr:zu(darf('poll_seconds'))}):''],
  ['live_poll_seconds',()=>jarvis?feld({name:'live_poll_seconds',label:'Nach YouTube-Streams schauen',optionen:abstaende([300,600,900,1800,3600],c.live_poll_seconds),wert:c.live_poll_seconds,hilfe:'live_poll_seconds',attr:zu(darf('live_poll_seconds'))}):'']
 ].filter(([k])=>c[k]!==undefined).map(([k,html])=>[k,html()]).filter(([,html])=>html);
 if(technik.length||currentUser?.is_owner||(pageAllowed('logs')&&can('run.scan')))teil({id:'technik',titel:'Technik',icon:'<circle cx="12" cy="12" r="3"/><path d="M12 3v3M12 18v3M3 12h3M18 12h3M6 6l2 2M16 16l2 2M18 6l-2 2M8 16l-2 2"/>',kurz:()=>'Brauchst du selten',
  inhalt:`<h2>Technik</h2><p>Das ist schon gut eingestellt. Ändere es nur, wenn du einen Grund hast.</p>${technik.length?`<form id="technik-form" novalidate><div class="form-grid">${technik.map(([,html])=>html).join('')}</div>${speichern()}</form>`:''}
  ${pageAllowed('logs')&&can('run.scan')?`<div class="hinweis-zeile"><p>Ältere Nachrichten vom Server nachladen? Das geht beim Protokoll.</p><button type="button" class="quiet" id="zum-nachladen">Zum Nachladen</button></div>`:''}
  ${currentUser?.is_owner?aufklapp('Für Profis: Einstellungen als Text',`<p>Hier kannst du Einstellungen direkt als JSON eintragen. Geändert wird nur, was du hinschreibst. Beispiel: <code>{"leap_day":"feb28"}</code></p><form id="profi-form"><textarea name="patch" class="json-editor" spellcheck="false" aria-label="Einstellungen als JSON">{}</textarea>${speichern('Prüfen und speichern')}</form>`):''}`,
  binden(){
   const f=$('#technik-form');
   if(f){
    teileSperren(f,technik.map(([k])=>[`[name=${k}]`,settingPermissions[k]]));
    bindForm(f,async(form,b)=>{
     const patch={};
     for(const [k] of technik){const el=form.elements[k];if(!el||el.disabled)continue;const v=/_seconds$/.test(k)?Number(el.value):el.value.trim();if(v!==c[k])patch[k]=v;}
     if(patch.creator_name==='')throw Error('Bitte trag einen Namen ein.');
     if(!Object.keys(patch).length)return;
     await sichern(patch,b);Object.assign(c,patch);
    });
   }
   if($('#zum-nachladen'))$('#zum-nachladen').onclick=()=>{nachladenOffen=nachladenHin=true;geheZu('logs');};
   if($('#profi-form'))bindForm('#profi-form',async(form,b)=>{let patch;try{patch=JSON.parse(form.elements.patch.value);}catch(e){throw Error('Der Text ist kein gültiges JSON. Prüfe Klammern, Kommas und Anführungszeichen.');}await sichern(patch,b);});
  }},['edit.sources.tempo','edit.embeds.farbe','edit.general.name']);

 if(!teile.length){
  $('#content').innerHTML=jarvis?empty('Hier gibt es für dich nichts einzustellen.','Basti kann dir mehr freigeben.'):`<div class="panel">${leer('Das macht Jarvis','Was du einstellen darfst, findest du bei ihm.',{knopf:'<button type="button" class="primary" id="zu-jarvis">Zu Jarvis wechseln</button>'})}</div>`;
  if($('#zu-jarvis'))$('#zu-jarvis').onclick=()=>pickBot('jarvis');return;
 }
 $('#content').innerHTML=abschnitteZeichnen(teile)+(jarvis?'':`<div class="hinweis-zeile unten"><p>Geburtstage, Punkte und Belohnungen macht Jarvis.</p><button type="button" class="quiet" id="zu-jarvis">Jarvis einstellen</button></div>`);
 for(const t of teile)t.binden();
 for(const b of $$('.abschnitt-knopf'))b.onclick=()=>{const id=b.closest('.abschnitt').dataset.abschnitt,offen=b.getAttribute('aria-expanded')==='true';if(offen&&!breiteSeite.matches)abschnittZeigen('');else abschnittZeigen(id,true);};
 for(const b of $$('[data-zu-abschnitt]'))b.onclick=()=>abschnittZeigen(b.dataset.zuAbschnitt,true);
 if($('#zu-jarvis'))$('#zu-jarvis').onclick=()=>pickBot('jarvis');
 abschnittZeigen(teile.some(t=>t.id===einstellungOffen)?einstellungOffen:breiteSeite.matches?teile[0].id:'');
}

/* ---------- Moderation ---------- */
/* Ultron setzt Grenzen, Jarvis hebt sie wieder auf. Die Seite nimmt von selbst den richtigen Bot. */
const MASSNAHMEN={
 timeout:{bot:'ultron',titel:'Pause geben',satz:'Kann eine Zeit lang nicht schreiben und nicht reden.',wer:'Wer soll eine Pause bekommen?',getan:'hat eine Pause bekommen',gruende:['Spam','Beleidigung','Werbung','Streit'],icon:'<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>'},
 kick:{bot:'ultron',titel:'Rauswerfen',satz:'Fliegt vom Server. Darf mit einem Link wiederkommen.',wer:'Wen willst du rauswerfen?',getan:'wurde rausgeworfen',gruende:['Spam','Beleidigung','Werbung','Hält sich nicht an die Regeln'],icon:'<path d="M14 4H5v16h9M10 12h11m-4-4 4 4-4 4"/>'},
 ban:{bot:'ultron',titel:'Sperren',satz:'Fliegt raus und kommt nicht mehr rein.',wer:'Wen willst du sperren?',getan:'wurde gesperrt',gruende:['Spam','Beleidigung','Betrug','Trotz Pause weitergemacht'],icon:'<circle cx="12" cy="12" r="9"/><path d="m6 6 12 12"/>'},
 untimeout:{bot:'jarvis',titel:'Pause beenden',satz:'Darf sofort wieder schreiben und reden.',wer:'Wessen Pause ist vorbei?',getan:'darf wieder schreiben',gruende:['Hat sich entschuldigt','War ein Versehen','Alles geklärt'],icon:'<circle cx="12" cy="12" r="9"/><path d="m8 12 3 3 5-6"/>'},
 unban:{bot:'jarvis',titel:'Sperre aufheben',satz:'Darf wieder auf den Server.',wer:'Wer darf wieder rein?',getan:'darf wieder rein',gruende:['Zweite Chance','War ein Versehen','Alles geklärt'],icon:'<rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 7.5-2"/>'},
 reinvite:{bot:'jarvis',titel:'Wieder einladen',satz:'Bekommt privat einen Link zum Zurückkommen.',wer:'Wen willst du einladen?',getan:'wurde eingeladen',gruende:['Du darfst wiederkommen','Zweite Chance','War ein Versehen'],icon:'<rect x="3" y="5" width="18" height="14" rx="2"/><path d="m4 7 8 6 8-6"/>'}
};
const BOTNAME={jarvis:'Jarvis',ultron:'Ultron'},GRENZEN=['timeout','kick','ban'],PAUSEN=[['5m','5 Min.'],['10m','10 Min.'],['1h','1 Std.'],['1d','1 Tag'],['eigene','Andere Zeit']];
function modServer(name){return data.bots.find(b=>b.bot===name)?.guilds?.find(g=>String(g.id)===guildId);}
/* Alle bekannten Leute aus beiden Bots. Der neuere Stand gewinnt. */
function modLeute(){
 const leute=new Map(),dazu=(id,p)=>{const key=String(id??'');if(!/^\d+$/.test(key)||key==='0')return;const alt=leute.get(key)||{id:key,name:''};leute.set(key,{...alt,...p,name:p.name&&String(p.name)!==key?String(p.name):alt.name});};
 const bots=data.bots.slice().sort((a,b)=>(a.updated||0)-(b.updated||0)),server=bots.map(b=>b.guilds?.find(g=>String(g.id)===guildId)).filter(Boolean),waechter=modServer('ultron');
 for(const m of server.flatMap(g=>g.moderation||[]).sort((a,b)=>String(a.created).localeCompare(String(b.created))))dazu(m.target,{name:m.target_name,zuletzt:m.created});
 for(const m of server.flatMap(g=>g.moderation_history||[]).sort((a,b)=>String(a.updated).localeCompare(String(b.updated))))dazu(m.user,{name:m.name,zuletzt:m.updated,...(m.banned===null||m.banned===undefined?{}:{gesperrt:!!m.banned}),weg:!!m.kicked});
 for(const g of server)for(const m of g.members||[])dazu(m.id,{name:sichtbar(m.name)||m.username,username:m.username,mitglied:true,gesperrt:false,weg:false,istBot:!!m.bot,admin:!!m.admin,/* Nur die Liste von Ultron zählt: Er führt es aus. */...(!waechter||g===waechter?{geschuetzt:!!m.protected}:{}),inhaber:!!m.owner||String(m.id)===String(data.owner_id),pauseBis:Date.parse(m.timed_out_until||'')>Date.now()?m.timed_out_until:null});
 return leute;
}
function modName(p){return p?.name||(p?.id?`Person mit der Nummer ${p.id}`:'');}
/* Warum jemand nicht gewählt werden kann. Leer = geht. */
function modGrundDagegen(p,was){
 const n=modName(p);
 if(GRENZEN.includes(was)){
  if(p.inhaber||p.id===String(data.owner_id))return `${n} ist immer geschützt. Ultron darf hier nichts machen.`;
  if(p.geschuetzt)return `${n} hat eine geschützte Rolle. ${currentUser?.is_owner?'Das stellst du bei Ultron unter Einstellungen bei „Wer darf was“ ein.':'Nur Basti kann das ändern.'}`;
  if(was==='timeout'&&p.istBot)return `${n} ist ein Bot. Bots können keine Pause bekommen.`;
  if(was==='timeout'&&p.admin)return `${n} ist Admin. Discord erlaubt bei Admins keine Pause.`;
 }
 if(was==='reinvite'&&p.gesperrt)return `${n} ist noch gesperrt. Heb zuerst die Sperre auf.`;
 if(was==='reinvite'&&p.mitglied)return `${n} ist schon auf dem Server.`;
 if(was==='unban'&&p.mitglied)return `${n} ist auf dem Server und gar nicht gesperrt.`;
 return '';
}
/* Bis 1 Stunde und länger sind zwei verschiedene Rechte. „eigene“ geht immer, die Zahl wird beim Abschicken geprüft. */
function pauseErlaubt(d){const n=Number.parseInt(d);return !n||can(n*{m:1,h:60,d:1440}[String(d).slice(-1)]>60?'moderate.timeout.lang':'moderate.timeout.kurz');}
function modDauer(e){
 if(e.dauer!=='eigene')return e.dauer;
 const n=String(e.zahl||'').trim();if(!/^\d+$/.test(n)||Number(n)<1)throw Error('Bitte trag ein, wie lange die Pause dauern soll.');
 if(Number(n)*{m:1,h:60,d:1440}[e.einheit]>28*1440)throw Error('Eine Pause darf höchstens 28 Tage dauern.');
 if(!pauseErlaubt(Number(n)+e.einheit))throw Error(pauseErlaubt('1h')?'Du darfst höchstens 1 Stunde Pause geben.':'Du darfst nur Pausen über 1 Stunde geben.');
 return Number(n)+e.einheit;
}
function modDauerText(d){const n=Number.parseInt(d),e=String(d).slice(-1);return {m:n===1?'1 Minute':`${n} Minuten`,h:n===1?'1 Stunde':`${n} Stunden`,d:n===1?'1 Tag':`${n} Tage`}[e]||d;}
function modUhr(wert){const d=new Date(wert);return d.toDateString()===new Date().toDateString()?d.toLocaleTimeString('de-AT',{hour:'2-digit',minute:'2-digit'})+' Uhr':d.toLocaleString('de-AT',{day:'2-digit',month:'2-digit',hour:'2-digit',minute:'2-digit'})+' Uhr';}

const modLeer=()=>({was:'',person:'',suche:'',dauer:'10m',zahl:'',einheit:'m',grund:'',einladen:false,kanal:null,server:guildId});
let modEntwurf=null;
function moderation(){
 const darf=Object.keys(MASSNAHMEN).filter(k=>can('moderate.'+k));
 if(!modEntwurf||modEntwurf.server!==guildId||(modEntwurf.was&&!darf.includes(modEntwurf.was)))modEntwurf=modLeer();
 const gruppe=(name,titel,pose)=>{
  const liste=darf.filter(k=>MASSNAHMEN[k].bot===name);if(!liste.length)return '';
  const b=data.bots.find(x=>x.bot===name),da=modServer(name),stand=!da?`${b?.name||titel} ist auf diesem Server nicht dabei.`:!b.online?`${b.name} ist gerade aus. Dafür muss er laufen.`:'';
  return `<div class="mod-gruppe mod-${name}"><div class="mod-kopf">${figur(name,pose)}<div><h3>${titel}</h3>${stand?`<small>${esc(stand)}</small>`:''}</div></div><div class="mod-karten">${liste.map(k=>`<button type="button" class="mod-karte" data-was="${k}" aria-pressed="false" ${da?'':'disabled'}><span class="icon">${svgIcon(MASSNAHMEN[k].icon)}</span><span><strong>${MASSNAHMEN[k].titel}</strong><small>${MASSNAHMEN[k].satz}</small></span></button>`).join('')}</div></div>`;
 };
 $('#content').innerHTML=`<div class="mod-seite ${darf.length?'':'nur-verlauf'}">${darf.length?`<section class="panel mod-arbeit"><h2>Was möchtest du tun?</h2>${gruppe('ultron','Ultron passt auf','stopp')}${gruppe('jarvis','Jarvis lässt wieder rein','hallo')}<form id="moderation-form" hidden novalidate></form><div id="moderation-result" aria-live="polite"></div></section>`:''}<div class="mod-seitlich"><section class="panel" id="mod-gerade" hidden></section><section class="panel" id="mod-verlauf"></section></div></div>`;
 for(const b of $$('[data-was]'))b.onclick=()=>modWaehlen(b.dataset.was);
 modVerlauf();if(modEntwurf.was)modFormular();
}
function modWaehlen(was,person='',hin=true){
 const e=modEntwurf;
 if(e.was!==was){const art=GRENZEN.includes(was)===GRENZEN.includes(e.was);e.was=was;if(!art||(e.person&&modGrundDagegen(modLeute().get(e.person)||{id:e.person},was)))e.person='';if(MASSNAHMEN[was]&&Object.values(MASSNAHMEN).some(m=>m.gruende.includes(e.grund)))e.grund='';e.einladen=was==='reinvite';}
 if(person)e.person=person;
 $('#moderation-result').innerHTML='';modFormular();
 if(hin)$('#moderation-form').scrollIntoView({block:breiteSeite.matches?'nearest':'start'});
}
function modFormular(){
 const e=modEntwurf,m=MASSNAHMEN[e.was],f=$('#moderation-form'),leute=modLeute(),p=e.person?leute.get(e.person)||{id:e.person,name:''}:null;
 for(const b of $$('[data-was]')){const an=b.dataset.was===e.was;b.classList.toggle('an',an);b.setAttribute('aria-pressed',String(an));}
 const b=data.bots.find(x=>x.bot===m.bot),g=modServer(m.bot),jarvis=modServer('jarvis');
 const kanaele=(jarvis?.channels||[]).filter(ch=>ch.sendable&&!String(ch.type).includes('thread'));
 if(e.kanal===null){const start=[jarvis?.settings?.channels?.welcome,kanaele.find(ch=>/willkommen|welcome|allgemein|general/i.test(ch.name))?.id,kanaele[0]?.id].find(id=>id&&kanaele.some(ch=>String(ch.id)===String(id)));e.kanal=start?String(start):'';}
 const schritt=(n,frage,inhalt)=>`<div class="mod-schritt"><h3><span class="schritt-zahl">${n}</span>${esc(frage)}</h3>${inhalt}</div>`;
 let n=0,html=schritt(++n,m.wer,p?`<div class="person-gewaehlt"><span class="person-bild">${esc(ersterBuchstabe(p.name))}</span><div>${p.name?identity(p.name,p.id):`<strong>${esc(modName(p))}</strong>`}<small>${esc(modStand(p)||(p.username?'@'+p.username:''))}</small></div><button type="button" class="quiet" id="person-aendern">Ändern</button></div>`:`<input type="search" id="person-suche" autocomplete="off" autocapitalize="none" spellcheck="false" placeholder="Name eintippen" aria-label="Name eintippen" value="${esc(e.suche)}"><p id="person-hinweis" class="small" role="status"></p><div id="person-liste" class="person-liste"></div>`);
 if(p){
  if(e.was==='timeout'&&!pauseErlaubt(e.dauer))e.dauer=pauseErlaubt('10m')?'10m':'1d';
  if(e.was==='timeout')html+=schritt(++n,'Wie lange?',`${pauseErlaubt('10m')&&pauseErlaubt('1d')?'':`<p class="small muted">${pauseErlaubt('10m')?'Du darfst bis zu 1 Stunde Pause geben.':'Du darfst nur Pausen über 1 Stunde geben.'} Basti kann dir mehr freigeben.</p>`}${wahlKnoepfe({name:'dauer',label:'Wie lange?',wert:e.dauer,optionen:PAUSEN})}<div class="eigene-dauer" ${e.dauer==='eigene'?'':'hidden'}><input type="number" name="zahl" min="1" step="1" inputmode="numeric" value="${esc(e.zahl)}" aria-label="Wie lange?" placeholder="30"><select name="einheit" aria-label="Minuten, Stunden oder Tage">${auswahl([['m','Minuten'],['h','Stunden'],['d','Tage']],e.einheit)}</select></div>`);
  if(['unban','reinvite'].includes(e.was)){
   const muss=e.was==='reinvite',kanal=`<select name="invite_channel" aria-label="In welchen Kanal führt der Link?"><option value="">Kanal auswählen</option>${kanaele.map(ch=>`<option value="${esc(ch.id)}" ${String(ch.id)===e.kanal?'selected':''}># ${esc(idLabel(ch.name,ch.id))}</option>`).join('')}</select>`;
   html+=schritt(++n,muss?'In welchen Kanal führt der Link?':'Gleich wieder einladen?',`${muss?'':schalter({name:'notify',label:'Ja, schick einen Link',an:e.einladen,hinweis:can('moderate.reinvite')?'Jarvis schickt den Link als private Nachricht.':'Dafür fehlt dir das Recht „Wieder einladen“.',attr:can('moderate.reinvite')?'':'disabled'})}<div class="einlade-kanal" ${muss||e.einladen?'':'hidden'}>${muss?'':'<p>In welchen Kanal führt der Link?</p>'}${kanal}<p class="small muted">Dein Grund steht mit in der Nachricht. Manche Leute haben private Nachrichten ausgeschaltet. Dann bekommst du den Link hier zum Weitergeben.</p></div>`);
  }
  html+=schritt(++n,'Warum?',`<div class="einfuegen">${m.gruende.map(x=>`<button type="button" class="quiet" data-grund="${esc(x)}">${esc(x)}</button>`).join('')}</div><input name="reason" maxlength="300" autocomplete="off" value="${esc(e.grund)}" placeholder="Oder schreib es selbst" aria-label="Warum?">`);
  const sperre=g?.example?`Das ist nur ein Beispiel-Server. Sobald ${b.name} einmal läuft, kannst du das hier wirklich machen.`:!g?`${b?.name||'Der Bot'} ist auf diesem Server nicht dabei.`:!b.online?`${b.name} ist gerade aus. Sobald er läuft, geht es weiter.`:modFehlt(g,e.was)?.[0]||'',weg=g&&!g.example&&b.online?modFehlt(g,e.was)?.[1]:'';
  html+=`<div class="mod-abschluss">${sperre?`<p class="hinweis-text">${esc(sperre)}${weg&&pageAllowed(weg)?` <button type="button" class="textknopf" id="mod-hin">Jetzt einstellen</button>`:''}</p>`:''}<button class="${['kick','ban'].includes(e.was)?'danger':'primary'}" ${sperre?'disabled':''}>${esc(m.titel)}</button><button type="button" class="quiet" id="mod-abbruch">Abbrechen</button></div>`;
 }
 f.hidden=false;f.innerHTML=html;for(const r of $$('[name=dauer]',f))r.disabled=!pauseErlaubt(r.value);
 if(!p)modSuche();
 f.oninput=ev=>{
  const el=ev.target;
  if(el.id==='person-suche'){e.suche=el.value;modSuche();return;}
  if(el.name==='dauer'){e.dauer=el.value;$('.eigene-dauer',f).hidden=el.value!=='eigene';if(el.value==='eigene')f.elements.zahl.focus();}
  if(el.name==='zahl')e.zahl=el.value;if(el.name==='einheit')e.einheit=el.value;if(el.name==='reason')e.grund=el.value;
  if(el.name==='notify'){e.einladen=el.checked;$('.einlade-kanal',f).hidden=!el.checked;}if(el.name==='invite_channel')e.kanal=el.value;
 };
 f.onclick=ev=>{
  const wahl=ev.target.closest('[data-person]'),grund=ev.target.closest('[data-grund]');
  if(wahl){const hin=modLeute().get(wahl.dataset.person)||{id:wahl.dataset.person},nein=modGrundDagegen(hin,e.was);if(nein){$('#person-hinweis').textContent=nein;$('#person-hinweis').className='hinweis-text';return;}e.person=hin.id;e.suche='';modFormular();$('#person-aendern').focus({preventScroll:true});}
  if(grund){const vorschlag=m.gruende.includes(e.grund.trim())||!e.grund.trim();e.grund=(vorschlag?grund.dataset.grund:e.grund.trim()+', '+grund.dataset.grund).slice(0,300);f.elements.reason.value=e.grund;}
 };
 f.onkeydown=ev=>{if(ev.key==='Enter'&&ev.target.id==='person-suche'){ev.preventDefault();$('.person-karte:not(.geht-nicht)',f)?.click();}};
 if($('#person-aendern'))$('#person-aendern').onclick=()=>{e.person='';modFormular();$('#person-suche').focus();};
 if($('#mod-hin'))$('#mod-hin').onclick=()=>{const hin=modFehlt(g,e.was)[1];bot=m.bot;einstellungOffen='aufgaben';geheZu(hin);};
 if($('#mod-abbruch'))$('#mod-abbruch').onclick=()=>{modEntwurf=modLeer();moderation();};
 bindForm(f,(form,knopf)=>modAusfuehren(knopf));
}
/* Was am Bot noch eingestellt werden muss, bevor es klappen kann: [Satz, Seite]. Ohne Leserecht wissen wir es nicht. */
function modFehlt(g,was){
 const s=g?.settings||{},wer=was&&MASSNAHMEN[was].bot==='ultron'?'Ultron':'Jarvis';
 if(Array.isArray(s.features)&&!s.features.includes(was))return [`Diese Aufgabe ist bei ${wer} ausgeschaltet.`,'settings'];
 if(s.channels&&!s.channels.moderation&&!s.channels.logs)return [`${wer} braucht zuerst einen Kanal für „Moderation“. Dort schreibt er auf, was passiert ist.`,'channels'];
 return null;
}
function modStand(p){return !p.name?'Diese Person kennt der Bot noch nicht':p.gesperrt?'Ist gesperrt':p.pauseBis?`Hat Pause bis ${modUhr(p.pauseBis)}`:p.mitglied?'':p.weg?'Wurde rausgeworfen':'Nicht auf dem Server';}
function modSuche(){
 const e=modEntwurf,frage=e.suche.trim(),nummer=frage.match(/^<?@?!?(\d{15,22})>?$/)?.[1],leute=modLeute();let liste;
 const passt={untimeout:p=>p.pauseBis,unban:p=>p.gesperrt,reinvite:p=>!p.mitglied&&!p.gesperrt}[e.was]||(p=>p.mitglied);
 if(nummer)liste=[leute.get(nummer)||{id:nummer,name:''}];
 else{
  const alle=[...leute.values()].filter(p=>p.name);
  // Ohne Eingabe: die Leute, um die es wahrscheinlich geht. Mit Eingabe: alle, die ähnlich heißen.
  liste=frage?alle.map(p=>[Math.max(suchWert(p.name,frage),suchWert(p.username,frage)),p]).filter(([w])=>w>0).sort((a,b)=>b[0]-a[0]||Number(!!passt(b[1]))-Number(!!passt(a[1]))||a[1].name.localeCompare(b[1].name,'de')).map(([,p])=>p)
   :alle.filter(passt).sort((a,b)=>Number(!!modGrundDagegen(a,e.was))-Number(!!modGrundDagegen(b,e.was))||String(b.zuletzt||'').localeCompare(String(a.zuletzt||''))||a.name.localeCompare(b.name,'de'));
 }
 const zeigen=liste.slice(0,frage?8:6),mehr=liste.length-zeigen.length,hinweis=$('#person-hinweis');hinweis.className='small muted';
 hinweis.textContent=zeigen.length?(mehr>0?(frage?`Noch ${number(mehr)} weitere. Tippe mehr vom Namen ein.`:`Und ${number(mehr)} weitere. Tippe einfach den Namen ein.`):''):frage?'Niemand gefunden. Versuch es mit einem Teil vom Namen. Du kannst auch die Discord-Nummer der Person einfügen.':{untimeout:'Gerade hat niemand eine Pause.',unban:'Gerade ist niemand gesperrt.',reinvite:'Gerade gibt es niemanden zum Einladen.'}[e.was]||'Die Liste ist noch leer. Sobald der Bot läuft, stehen hier deine Leute.';
 $('#person-liste').innerHTML=zeigen.map(p=>{const nein=modGrundDagegen(p,e.was),stand=nein?(GRENZEN.includes(e.was)?(p.istBot?'Bot':p.admin&&!p.geschuetzt&&!p.inhaber?'Admin':'Geschützt'):p.mitglied?'Ist schon auf dem Server':'Noch gesperrt'):modStand(p)||(p.username&&suchFalte(p.username)!==suchFalte(p.name)?'@'+p.username:'');return `<button type="button" class="person-karte ${nein?'geht-nicht':''}" data-person="${esc(p.id)}"><span class="person-bild">${nein?svgIcon('<rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/>'):esc(ersterBuchstabe(p.name))}</span><span><strong>${esc(p.name?idLabel(p.name,p.id):modName(p))}</strong>${stand?`<small>${esc(stand)}</small>`:''}</span></button>`;}).join('');
}
async function modAusfuehren(knopf){
 const e={...modEntwurf},m=MASSNAHMEN[e.was],p=modLeute().get(e.person)||{id:e.person,name:''},g=modServer(m.bot),name=modName(p);
 if(!/^\d{15,22}$/.test(e.person))throw Error('Bitte wähle zuerst eine Person aus.');
 const nein=modGrundDagegen(p,e.was);if(nein)throw Error(nein);
 const duration=e.was==='timeout'?modDauer(e):'10m',reason=e.grund.trim();
 if(!reason){$('#moderation-form').elements.reason.focus();throw Error('Bitte schreib kurz dazu, warum. Oder drück auf einen Vorschlag.');}
 const notify=e.was==='reinvite'||(e.was==='unban'&&e.einladen&&can('moderate.reinvite')),invite_channel=notify?e.kanal:'';
 if(notify&&!invite_channel)throw Error('Bitte wähle aus, in welchen Kanal der Link führen soll.');
 const titel={timeout:`${name}: ${modDauerText(duration)} Pause?`,kick:`${name} rauswerfen?`,ban:`${name} sperren?`,untimeout:`Pause von ${name} beenden?`,unban:`Sperre von ${name} aufheben?`,reinvite:`${name} wieder einladen?`}[e.was];
 const folge={kick:'Das lässt sich nicht zurücknehmen. Du kannst die Person aber wieder einladen.',ban:'Die Person kommt erst wieder rein, wenn du die Sperre aufhebst.',unban:notify?'Jarvis schickt danach einen Link zum Zurückkommen.':'Die Person muss selbst wiederkommen.',reinvite:'Jarvis schickt einen Link als private Nachricht. Er gilt 24 Stunden.'}[e.was];
 if(!await ask(titel,[`Grund: ${reason}`,`Server: ${g.name}`,p.username?`Name bei Discord: ${p.username}`:'',folge||''].filter(Boolean).join('\n'),m.titel))return;
 if(guildId!==e.server)throw Error('Du hast inzwischen den Server gewechselt. Bitte fang noch einmal an.');
 // action() nimmt den gerade gewählten Bot. Der Auftrag geht sofort raus, danach gilt wieder die alte Wahl.
 const vorher=bot;let auftrag;bot=m.bot;
 try{auftrag=action('moderation',{command:e.was,target:e.person,reason,duration,notify,invite_channel,confirm:true},knopf);}finally{bot=vorher;}
 const r=await auftrag;if(page!=='moderation'||!$('#moderation-result'))return;
 // Ohne Antwort ist nichts sicher. Dann darf hier auf keinen Fall „Erledigt“ stehen.
 modErgebnis(r||{moderation_status:'pending',text:'Der Bot hat noch nicht geantwortet. Schau in einer Minute unter „Zuletzt passiert“ nach, bevor du es noch einmal machst.'},e,name,duration);
}
function modErgebnis(r,e,name,duration){
 const m=MASSNAHMEN[e.was],gut=!r.moderation_status||r.moderation_status==='succeeded',unklar=['unknown','pending'].includes(r.moderation_status);
 const satz={timeout:`${name} hat jetzt ${modDauerText(duration)} Pause.`,kick:`${name} ist nicht mehr auf dem Server.`,ban:`${name} ist jetzt gesperrt.`,untimeout:`${name} darf wieder schreiben.`,unban:`${name} darf wieder auf den Server.`,reinvite:`Die Einladung für ${name} ist fertig.`}[e.was];
 const warum={'Protokollkanal fehlt':`${BOTNAME[m.bot]} braucht zuerst einen Kanal für „Moderation“. Den stellst du unter „Kanäle“ ein.`,'Rollenhierarchie':`${name} steht in Discord zu weit oben. Zieh dort die Rolle von ${BOTNAME[m.bot]} höher.`,'Keine Berechtigung':`${BOTNAME[m.bot]} darf das in Discord noch nicht. Gib seiner Rolle dort das Recht dazu.`,'Keine Einladungsrechte':'Jarvis darf für diesen Kanal keinen Link machen. Wähle einen anderen Kanal.','Aufgabenverteilung':`Diese Aufgabe ist bei ${BOTNAME[m.bot]} ausgeschaltet. Einschalten kannst du sie unter „Einstellungen“.`,'Ziel nicht gefunden':e.was==='unban'?`${name} ist gar nicht gesperrt.`:`${name} ist nicht mehr auf dem Server.`}[r.title];
 const link=/^https:\/\/(?:discord\.gg|discord\.com\/invite)\/[\w-]+$/.test(r.invite_url||'')?r.invite_url:'';
 const post={sent:'Der Link ist als private Nachricht angekommen.',failed:'Die private Nachricht kam nicht an. Schick den Link bitte selbst weiter.',blocked:'Die Person nimmt keine privaten Nachrichten an. Schick den Link bitte selbst weiter.',unknown:'Ob die private Nachricht angekommen ist, weiß Discord gerade nicht.',pending:'Die private Nachricht ist noch unterwegs.'}[r.notification_status];
 $('#moderation-result').innerHTML=`<div class="mod-ergebnis ${gut?'gut':'schlecht'}">${figur(m.bot,gut?'froh':'denken')}<div><h3>${gut?'Erledigt':unklar?'Das ist noch nicht sicher':'Das hat nicht geklappt'}</h3><p>${esc(gut?satz:warum||r.text||r.title||'Bitte versuche es noch einmal.')}</p>${post?`<p>${esc(post)}</p>`:''}${link?`<p class="einlade-link"><code>${esc(link)}</code><button type="button" class="quiet" data-kopie="${esc(link)}">Link kopieren</button></p>`:''}${gut?'<button type="button" class="quiet" id="mod-weiter">Fertig</button>':''}</div></div>`;
 if(gut){modEntwurf=modLeer();$('#moderation-form').hidden=true;$('#moderation-form').innerHTML='';for(const b of $$('[data-was]')){b.classList.remove('an');b.setAttribute('aria-pressed','false');}$('#mod-weiter').onclick=()=>{$('#moderation-result').innerHTML='';};}
 $('#moderation-result').scrollIntoView({block:'nearest'});modVerlauf();
 // Der Bot meldet seinen neuen Stand erst nach ein paar Sekunden.
 setTimeout(()=>{if(page==='moderation')refresh(false).then(modVerlauf).catch(()=>{});},6000);
}
function modVerlauf(){
 if(!$('#mod-verlauf'))return;
 const leute=modLeute(),server=data.bots.map(b=>b.guilds?.find(g=>String(g.id)===guildId)).filter(Boolean),gerade=[...leute.values()].filter(p=>p.pauseBis||p.gesperrt);
 const box=$('#mod-gerade');box.hidden=!gerade.length;
 box.innerHTML=`<h2>Gerade in Pause oder gesperrt</h2><ul class="mod-liste">${gerade.slice(0,8).map(p=>{const was=p.gesperrt?'unban':'untimeout';return `<li><span class="mod-punkt">${svgIcon(MASSNAHMEN[p.gesperrt?'ban':'timeout'].icon)}</span><div>${identity(p.name,p.id)}<small>${esc(modStand(p))}</small></div>${can('moderate.'+was)&&$('#moderation-form')?`<button type="button" class="quiet" data-schnell="${was}" data-id="${esc(p.id)}">${p.gesperrt?'Aufheben':'Beenden'}</button>`:''}</li>`;}).join('')}</ul>${gerade.length>8?`<p class="small muted">Und ${number(gerade.length-8)} weitere. Du findest sie über die Suche.</p>`:''}`;
 for(const b of $$('[data-schnell]',box))b.onclick=()=>modWaehlen(b.dataset.schnell,b.dataset.id);
 const alle=[...new Map(server.flatMap(g=>g.moderation||[]).map(r=>[[r.created,r.action,r.target,r.reason].join('|'),r])).values()].sort((a,b)=>Date.parse(b.created)-Date.parse(a.created));
 const zeile=r=>{
  const m=MASSNAHMEN[r.action],von=r.web_account?.display_name||r.actor_name||leute.get(String(r.actor))?.name,stand={failed:'Hat nicht geklappt',unknown:'Nicht sicher, ob es geklappt hat',pending:'Läuft noch'}[r.status],dm={failed:'Private Nachricht kam nicht an',blocked:'Private Nachricht kam nicht an',sent:'Link zugeschickt'}[r.notification_status];
  return `<li><span class="mod-punkt mod-${m?.bot||'jarvis'}">${svgIcon(m?.icon||'<circle cx="12" cy="12" r="8"/>')}</span><div><p>${identity(leute.get(String(r.target))?.name||(String(r.target_name)!==String(r.target)?r.target_name:''),r.target)} ${m?m.getan:esc(r.action)}</p><p class="mod-grund">${esc(r.reason||'Ohne Grund')}</p><small>${esc([von?'von '+von:'',vorZeit(Date.parse(r.created)/1000)].filter(Boolean).join(', '))}</small>${stand?`<small class="mod-fehler">${stand}</small>`:''}${dm?`<small>${dm}</small>`:''}</div></li>`;
 };
 $('#mod-verlauf').innerHTML=`<h2>Zuletzt passiert</h2>${alle.length?`<ul class="mod-liste">${alle.slice(0,6).map(zeile).join('')}</ul>${alle.length>6?aufklapp('Ältere anzeigen',`<ul class="mod-liste">${alle.slice(6,60).map(zeile).join('')}</ul>`,{rechts:number(alle.length-6)}):''}`:leer(can('view.logs.moderation')?'Noch nichts passiert':'Den Verlauf siehst du nicht',can('view.logs.moderation')?'Hier steht später, wer wann eine Pause bekommen hat und warum.':'Basti kann ihn dir freigeben.',{figurName:'ultron',pose:'denken'})}`;
}

/* ---------- Protokoll ---------- */
const EREIGNISARTEN={
 beitritt:{label:'Neu dabei',icon:'<circle cx="10" cy="8" r="4"/><path d="M3 21v-1a6 6 0 0 1 6-6h2a6 6 0 0 1 5 2.5M19 8v6M16 11h6"/>'},
 abschied:{label:'Gegangen',icon:'<circle cx="10" cy="8" r="4"/><path d="M3 21v-1a6 6 0 0 1 6-6h2a6 6 0 0 1 5 2.5M16 11h6"/>'},
 nachricht:{label:'Nachrichten',icon:'<path d="M4 5h16v11H9l-5 4z"/>'},
 server:{label:'Server',icon:'<path d="M12 3 4 7v10l8 4 8-4V7zM4 7l8 4 8-4M12 11v10"/>'}
};
let nachladenOffen=false,nachladenHin=false,ereignisFilter='';
function ereignisArt(e){const t=String(e.title||'');return /beigetreten/i.test(t)?'beitritt':/ausgetreten|verlassen/i.test(t)?'abschied':/nachricht/i.test(t)?'nachricht':'server';}
/* Das Wichtigste aus dem Text ziehen: wer, wo, vorher und nachher. Der ganze Text bleibt unter „Genauer“. */
function ereignisKern(e){
 const text=String(e.text||''),finde=re=>text.match(re),zeile=name=>finde(new RegExp(`(?:^|\\n)\\**${name}:\\**\\s*([^\\n]+)`))?.[1]?.trim()||'';
 const wer=finde(/(?:^|\n)\**(?:Mitglied|Nutzer):\**\s*(\d{15,22})(?: · ([^\n]+))?/),autor=finde(/(?:^|\n)\**Autor:\**\s*([^\n·]+?)(?: · \[ID (\d{15,22})\]|\n|$)/),erwaehnt=finde(/<@!?(\d{15,22})>/),ziel=zeile('Ziel');
 const kanal=finde(/<#(\d{15,22})>/)?.[1];
 return {wer:wer?identity(wer[2]||(guild().members||[]).find(m=>String(m.id)===wer[1])?.name,wer[1]):autor?(autor[2]?identity(autor[1].trim(),autor[2]):esc(autor[1].trim())):erwaehnt?entity(erwaehnt[1]):ziel?esc(ziel):'',
  kanal:kanal?vwKanal(kanal):'',vorher:zeile('Vorher'),nachher:zeile('Nachher'),inhalt:zeile('Inhalt')};
}
function ereignisZeile(e){
 const art=ereignisArt(e),k=ereignisKern(e),link=(url,weg,label)=>/^https:\/\/discord\.com\/channels\/\d+\/\d+\/\d+$/.test(url||'')&&!weg?`<a class="knopf quiet" href="${esc(url)}" target="_blank" rel="noopener noreferrer">${label}</a>`:'';
 const quelle=link(e.source_url,e.source_deleted,art==='beitritt'?'Begrüßung öffnen':art==='abschied'?'Abschied öffnen':'Nachricht öffnen'),eintrag=link(e.log_url,e.log_deleted,'Eintrag in Discord öffnen');
 const zitat=t=>formatDiscordText(t.length>220?t.slice(0,220)+' …':t);
 return `<li class="ereignis"><span class="mod-punkt art-${art}">${svgIcon(EREIGNISARTEN[art].icon)}</span><details><summary><span class="ereignis-kopf"><strong>${esc(ohneBildzeichen(e.title))}</strong>${k.wer||k.kanal?`<span>${k.wer}${k.kanal?` in ${esc(k.kanal)}`:''}</span>`:''}</span><time>${esc(new Date(e.created).toLocaleTimeString('de-AT',{hour:'2-digit',minute:'2-digit'}))}</time></summary><div class="ereignis-mehr">${e.text?`<p>${formatDiscordText(e.text)}</p>`:'<p>Mehr ist nicht bekannt.</p>'}${e.source_deleted?'<p class="muted">Die Nachricht dazu wurde gelöscht.</p>':''}${quelle||eintrag?`<div class="button-row">${quelle}${eintrag}</div>`:''}</div></details>${k.vorher||k.nachher||k.inhalt?`<div class="ereignis-zitat">${k.vorher?`<p><span>Vorher</span>${zitat(k.vorher)}</p>`:''}${k.nachher?`<p><span>Nachher</span>${zitat(k.nachher)}</p>`:''}${k.inhalt?`<p><span>Text</span>${zitat(k.inhalt)}</p>`:''}</div>`:''}</li>`;
}
function tagName(wert){
 const d=new Date(wert),heute=new Date(),gestern=new Date();gestern.setDate(heute.getDate()-1);
 return d.toDateString()===heute.toDateString()?'Heute':d.toDateString()===gestern.toDateString()?'Gestern':d.toLocaleDateString('de-AT',{weekday:'long',day:'numeric',month:'long'});
}
function mengeText(wert){return wert==='all'||wert==='alle'?'alle':Number(wert)===0||wert==='keine'?'keine':String(wert??50);}
function logs(){
 const c=settings(),g=guild(),wer=bot==='jarvis'?'Jarvis':'Ultron',ereignisse=(g.events||[]).slice().sort((a,b)=>Date.parse(b.created)-Date.parse(a.created)),anzahl={};
 for(const e of ereignisse)anzahl[ereignisArt(e)]=(anzahl[ereignisArt(e)]||0)+1;
 if(ereignisFilter&&!anzahl[ereignisFilter])ereignisFilter='';
 const andere=data.bots.find(b=>b.bot!==bot),beiAnderen=can('view.logs.mitglieder')&&bot==='jarvis'?`<p class="small muted">Wer den Server verlassen hat, steht bei Ultron. <button type="button" class="textknopf" id="zum-anderen">Zu Ultron</button></p>`:'';
 $('#content').innerHTML=`${can('view.logs')?`<section class="panel protokoll"><div class="protokoll-kopf"><h2>Das hat ${wer} notiert</h2>${ereignisse.length?`<div class="knopfwahl" role="group" aria-label="Was möchtest du sehen?">${[['','Alles',ereignisse.length],...Object.entries(EREIGNISARTEN).filter(([k])=>anzahl[k]).map(([k,a])=>[k,a.label,anzahl[k]])].map(([k,l,n])=>`<button type="button" class="wahl-taste" data-art="${k}">${esc(l)} <small>${number(n)}</small></button>`).join('')}</div>`:''}</div><div id="ereignisse"></div>${['nachrichten','moderation','mitglieder'].every(k=>can('view.logs.'+k))?'':'<p class="small muted">Du siehst hier nur einen Teil. Basti kann dir mehr freigeben.</p>'}${andere?beiAnderen:''}</section>`:''}${can('run.scan')?`<div id="nachladen"></div>`:''}`;
 const zeichnen=()=>{
  for(const b of $$('[data-art]'))b.setAttribute('aria-pressed',String(b.dataset.art===ereignisFilter)),b.classList.toggle('an',b.dataset.art===ereignisFilter);
  const liste=ereignisse.filter(e=>!ereignisFilter||ereignisArt(e)===ereignisFilter),tage=[...new Set(liste.map(e=>tagName(e.created)))];
  $('#ereignisse').innerHTML=liste.length?tage.map(t=>`<h3 class="protokoll-tag">${esc(t)}</h3><ul class="ereignisse">${liste.filter(e=>tagName(e.created)===t).map(ereignisZeile).join('')}</ul>`).join('')+(ereignisse.length>=30?'<p class="small muted">Hier stehen die letzten 30 Einträge. Alles Ältere findest du im Protokoll-Kanal in Discord.</p>':''):leer('Noch nichts notiert',`Sobald auf dem Server etwas passiert, schreibt ${wer} es hier auf.`,{figurName:bot,pose:'denken'});
 };
 if(can('view.logs')){for(const b of $$('[data-art]'))b.onclick=()=>{ereignisFilter=b.dataset.art;zeichnen();};zeichnen();}
 if($('#zum-anderen'))$('#zum-anderen').onclick=()=>pickBot('ultron');
 if(can('run.scan'))nachladen(c,g);
}
function nachladen(c,g){
 // Wer nur nachladen darf, bekommt die Einstellungen dazu nicht vom Server. Dann steht hier nur der Knopf.
 const einstellen=can('run.scan.einstellen')||c.history_scan_limit!==undefined;
 const labels={...currentBot().channel_labels,...Object.fromEntries(supportedCommands().map(([k,v])=>[k,'Befehl /'+(c.command_settings?.[k]?.name||v[0])]))};
 const jetzt=mengeText(c.history_scan_limit??50),fest=[['50','50 Nachrichten (normal)'],['100','100 Nachrichten'],['500','500 Nachrichten'],['alle','Alle (kann lange dauern)'],['keine','Keine']];
 const optionen=wert=>fest.some(([v])=>v===wert)||wert===''?fest:[...fest,[wert,`${number(wert)} Nachrichten`]];
 const abweichend=k=>{const o=c.history_scan_overrides?.[k];return o===undefined||mengeText(o)===jetzt?'':mengeText(o);};
 $('#nachladen').innerHTML=aufklapp('Älteres nachladen',`<p>Nach einem Neustart liest der Bot seine eigenen alten Nachrichten noch einmal. So findet er sie wieder. Punkte (XP) gibt es dafür keine.</p><form id="nachladen-form"><div class="nachladen-zeile">${einstellen?feld({name:'limit',label:'Wie viele von jeder Sorte?',optionen:optionen(jetzt),wert:jetzt,hilfe:'limit'}):''}<button type="button" class="quiet" id="nachladen-jetzt">Jetzt nachladen</button></div>${!einstellen?'':aufklapp('Für einzelne Sorten anders einstellen',`<div class="form-grid">${Object.entries(labels).map(([k,l])=>feld({name:'scan_'+k,label:ohneBildzeichen(l),optionen:[['','So wie oben'],...optionen(abweichend(k))],wert:abweichend(k)})).join('')}</div><button type="button" class="quiet" id="nachladen-gleich">Überall so wie oben</button>`)+speichern()}</form>${g.index_count?`<p class="small muted">${number(g.index_count)} Nachrichten sind gemerkt.</p>`:''}${g.scans?.length?aufklapp('Letztes Nachladen',`<ul class="kurz-liste">${g.scans.map(r=>`<li><span>${esc(ohneBildzeichen(scanCategory(r.category)))}</span><small>${number(r.examined)} gelesen, ${number(r.indexed)} gemerkt, ${esc(r.status)}</small></li>`).join('')}</ul>`,{rechts:number(g.scans.length)}):''}`,{offen:nachladenOffen,attr:'id="nachladen-klappe"'});
 $('#nachladen-klappe').ontoggle=e=>{if(e.target.id==='nachladen-klappe')nachladenOffen=e.target.open;};
 if(nachladenHin){nachladenHin=false;setTimeout(()=>$('#nachladen')?.scrollIntoView({block:'start'}),60);}
 const f=$('#nachladen-form');
 if(einstellen)$('#nachladen-gleich').onclick=()=>{for(const el of $$('select[name^=scan_]',f))el.value='';formGeaendert(f);};
 bindForm(f,async(form,b)=>{
  // Jede Sorte bekommt einen festen Wert. „So wie oben“ heißt: derselbe Wert wie die allgemeine Auswahl.
  const limit=form.elements.limit.value,history_scan_overrides={...c.history_scan_overrides};
  for(const k of Object.keys(labels))history_scan_overrides[k]=form.elements['scan_'+k].value||limit;
  await action('settings',{patch:{history_scan_limit:limit,history_scan_overrides}},b);
 });
 teileSperren(f,[['select,#nachladen-gleich','run.scan.einstellen'],['#nachladen-jetzt','run.scan.starten']]);
 $('#nachladen-jetzt').onclick=async e=>{try{if(f.classList.contains('geaendert'))throw Error('Bitte zuerst speichern. Dann nachladen.');await action('scan',{},e.currentTarget);render();}catch(err){toast(err.message,true);}};
}
