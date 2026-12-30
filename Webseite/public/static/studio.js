/* Local studio shell. All authorization is also enforced by the server. */
const settingPermissions={birthday_time:'edit.birthdays',timezone:'edit.birthdays',leap_day:'edit.birthdays',text_xp:'edit.activity.text',minimum_message_length:'edit.activity.text',text_cooldown_seconds:'edit.activity.text',voice_enabled:'edit.activity.sprache',voice_xp_per_minute:'edit.activity.sprache',voice_message_xp_per_minute:'edit.activity.sprache',voice_minimum_members:'edit.activity.sprache',poll_seconds:'edit.sources.tempo',live_poll_seconds:'edit.sources.tempo',stream_delay_seconds:'edit.sources.tempo',color:'edit.embeds.farbe',creator_name:'edit.general.name',features:'edit.general.funktionen',log_message_content:'edit.general.protokoll'};
/* Vergeben werden nur kleine Rechte wie „social.befehle.neu“. Die alten großen („social.edit“) heißen: Mindestens eins der kleinen darunter ist da.
   Wozu ein Recht gehört, sagt der Rechtekatalog vom Server. Die Liste hier hilft bei einem älteren Server, der nur die großen kennt. */
const RECHT_UEBER=[[/^social\.(view\.|probe$)/,'social.view'],[/^social\.(befehle|links|timer|schutz|bots)\.|^social\.(texte|sagen|zuruf|stammgaeste|einstellungen|anaus)$/,'social.edit'],[/^social\.pause\.|^social\.(bann|entbannen)$/,'social.moderate'],[/^social\.gewinnspiel\./,'social.giveaway'],[/^social\.verbinden\.|^social\.(trennen|zugang)$/,'social.connect']];
let rechtMerker=new Map(),rechtKatalog=null;
function rechtUeber(id){
 if(rechtKatalog!==permissionCatalog){rechtKatalog=permissionCatalog;rechtMerker=new Map(permissionCatalog.filter(p=>p.parent).map(p=>[p.id,p.parent]));}
 if(!rechtMerker.has(id))rechtMerker.set(id,RECHT_UEBER.find(([muster])=>muster.test(id))?.[1]||(id.split('.').length>2?id.slice(0,id.lastIndexOf('.')):''));
 return rechtMerker.get(id);
}
function hatRecht(rechte,id){return rechte.includes(id)||rechte.some(r=>rechtUeber(r)===id)||rechte.includes(rechtUeber(id));}
function can(permission){return !!currentUser&&(!!currentUser.is_owner||hatRecht(currentUser.permissions||[],permission));}
/* Normalerweise steht nur der Name da. Die lange Nummer gibt es per Knopf „ID“. Wer die ID zuerst sehen will, stellt das unter „Konto & Aussehen“ um. */
function idFirst(){return currentUser?.preferences?.identity_order==='id';}
function idLabel(name,id){return idFirst()?`${id} · ${name||'ohne Namen'}`:(name||`ohne Namen (${String(id).slice(-4)})`);}
function identity(name,id){
 const sid=String(id??'');if(!sid)return esc(name||'Unbekannt');
 const known=name&&String(name)!==sid?name:'';
 return `<span class="identity ${idFirst()?'id-first':''}"><span class="identity-name">${esc(known||'Unbekannt')}</span><button type="button" class="identity-id" data-copy-id="${esc(sid)}" title="Discord-ID kopieren: ${esc(sid)}" aria-label="Discord-ID von ${esc(known||'Unbekannt')} kopieren">${idFirst()?esc(sid):'ID'}</button></span>`;
}
function entity(id,kind='member'){
 const g=guild(),list=kind==='channel'?g?.channels:kind==='role'?g?.roles:g?.members;
 const name=(list||[]).find(x=>String(x.id)===String(id))?.name;
 const found=name||(g?.channels||[]).find(x=>String(x.id)===String(id))?.name||(g?.roles||[]).find(x=>String(x.id)===String(id))?.name||(g?.members||[]).find(x=>String(x.id)===String(id))?.name||(g?.moderation_history||[]).find(x=>String(x.user)===String(id))?.name;
 return identity(found,id);
}
function botArtwork(name){
 if(name==='jarvis')return `<svg class="bot-art jarvis-art" viewBox="0 0 240 180" role="img" aria-label="Jarvis: goldener Rechenkern"><defs><radialGradient id="core"><stop stop-color="#f6dba5"/><stop offset="1" stop-color="#8b672f" stop-opacity="0"/></radialGradient></defs><circle cx="120" cy="90" r="71" fill="url(#core)" opacity=".3"/><g class="orbit"><ellipse cx="120" cy="90" rx="69" ry="69"/><ellipse cx="120" cy="90" rx="48" ry="69" transform="rotate(38 120 90)"/><ellipse cx="120" cy="90" rx="69" ry="32" transform="rotate(-30 120 90)"/><circle cx="120" cy="90" r="58" stroke-dasharray="3 10"/></g><path d="M45 90h46m57 0h50M120 20v42m0 56v42" stroke-dasharray="4 5"/><circle class="core-pulse" cx="120" cy="90" r="18"/><circle cx="120" cy="90" r="9" fill="currentColor"/><g fill="currentColor"><circle cx="60" cy="57" r="4"/><circle cx="183" cy="116" r="4"/><circle cx="109" cy="22" r="3"/></g><path d="M22 40V25h23m150 130h23v-15" stroke-opacity=".4"/></svg>`;
 return `<svg class="bot-art ultron-art" viewBox="0 0 240 180" role="img" aria-label="Ultron: metallischer Wächter"><path d="m86 28 34-10 34 10 17 29-8 70-22 26h-42l-22-26-8-70z" fill="#3e4547"/><path d="m86 28 18 30-7 53 23 28 23-28-7-53 18-30M120 18v71m-43 38 20-16m66 16-20-16m-44 42 9-27h24l9 27"/><path d="m81 65 21 7-3 10-16-6m76-11-21 7 3 10 16-6" class="eye-glow" fill="currentColor"/><path d="m108 97 12-8 12 8-12 12z" fill="#202727"/><path d="m104 118 16 4 16-4m-62-54-12 10v33l14 12m90-55 12 10v33l-14 12"/><path d="M42 25H25v20m173 110h17v-20" stroke-opacity=".4"/></svg>`;
}
function applyPreferences(){
 const p=currentUser?.preferences||{},root=document.documentElement.dataset;
 if(currentUser){root.theme=p.theme||'retro';root.reducedMotion=String(!!p.reduced_motion);try{localStorage.setItem('aussehen',JSON.stringify({theme:root.theme,ruhig:!!p.reduced_motion}));}catch(e){/* Privater Modus */}}
 else{root.theme||='retro';root.reducedMotion||='false';}
 const name=currentUser?.display_name||currentUser?.username||'Gast';
 $('#account-name').textContent=name;$('#account-initial').textContent=name[0].toUpperCase();$('#account-role').textContent=currentUser?.is_owner?'Darf alles':'Eigener Zugang';
}
async function savePreference(patch){const r=await api('/api/preferences',{method:'PATCH',body:JSON.stringify(patch)});currentUser=r.user||{...currentUser,preferences:{...currentUser.preferences,...patch}};applyPreferences();render();}
window.addEventListener('dashboard-user-updated',e=>{currentUser=e.detail;applyPreferences();render();});
document.addEventListener('click',async e=>{const b=e.target.closest('[data-copy-id], [data-copy-name]');if(!b)return;e.preventDefault();const value=b.dataset.copyId||b.dataset.copyName;if(!value)return;const label=b.dataset.copyId?'ID':'Name';try{if(!navigator.clipboard?.writeText)throw Error();await navigator.clipboard.writeText(value);toast(label+' kopiert: '+value);}catch{await ask(label+' kopieren',value+'\nMarkiere und kopiere den Text. Dein Browser erlaubt hier keinen direkten Zugriff auf die Zwischenablage.','Schließen');}});

/* Hinweis über Discord-Seiten, wenn der Bot aus ist oder es nur ein Beispiel ist. */
function botHinweis(){
 if(!pages[page]?.server||page==='moderation')return '';
 const b=currentBot(),g=guild();if(!b)return '';
 if(g?.example)return `<div class="hinweis" id="bot-hinweis">${figur('jarvis','zeigen')}<div><strong>Das ist ein Beispiel-Server zum Anschauen.</strong><p>${esc(b.name)} war noch nicht an. Sobald er einmal läuft, siehst du hier deinen echten Server.</p></div></div>`;
 if(!b.online&&pages[page].botwahl)return `<div class="hinweis" id="bot-hinweis">${figur(b.bot,'denken')}<div><strong>${esc(b.name)} ist gerade aus.</strong><p>Du siehst seinen letzten Stand (${esc(vorZeit(b.updated))}). Einstellungen kannst du trotzdem ändern. Er übernimmt sie, sobald er wieder läuft.${b.waiting?` Gerade warten ${number(b.waiting)} Änderungen auf ihn.`:''}</p></div></div>`;
 return '';
}
function discordUebersicht(){
 const g=guild(),s=g?.stats||{},bots=['jarvis','ultron'].map(k=>data.bots.find(b=>b.bot===k));
 const zahlen=[['Mitglieder',s.members],['Nachrichten',s.messages],['Stunden im Sprachchat',s.voice_seconds===undefined?undefined:Math.round(s.voice_seconds/3600)],['Geburtstage',s.birthdays]].filter(([,n])=>n!==undefined);
 const kann={jarvis:'Begrüßt neue Leute, gratuliert zum Geburtstag, meldet Videos und zählt XP.',ultron:'Passt auf: Er gibt Leuten eine Pause, wirft sie raus oder sperrt sie, wenn du es willst.'};
 const wege=['channels','commands','sources','embeds','members','moderation','xp','settings'].filter(pageAllowed);
 $('#content').innerHTML=`${zahlen.length?`<div class="metrics">${zahlen.map(([l,n])=>`<div class="metric"><strong>${number(n)}</strong><span>${esc(l)}</span></div>`).join('')}</div>`:''}
 <div class="grid-2 bot-pair">${bots.map(b=>`<section class="bot-card ${b.bot}"><div class="bot-card-text"><div class="bot-card-kopf"><h2>${esc(b.name)}</h2>${badge(b.online)}</div><p>${kann[b.bot]}</p>${pageAllowed('settings')?`<a class="knopf quiet" href="#settings" data-open-bot="${b.bot}">Einstellen</a>`:''}</div>${figur(b.bot,b.online?'hallo':'denken',b.name)}</section>`).join('')}</div>
 ${wege.length?`<h2>Was möchtest du machen?</h2><div class="wege wege-breit">${wege.map(discordKachel).join('')}</div>`:''}
 ${g?.leaders?.length?`<section class="panel"><h2>Die Aktivsten</h2><ol class="rangliste">${g.leaders.slice(0,8).map((m,i)=>`<li><span class="rang-platz">${i+1}</span><div>${identity(m.name,m.user||m.id)}<div class="bar"><span style="width:${Math.max(2,Math.min(100,Number(m.xp)/(Number(g.leaders[0].xp)||1)*100))}%"></span></div></div><strong>${number(m.xp)} XP</strong></li>`).join('')}</ol></section>`:''}`;
 $$('[data-open-bot]').forEach(el=>el.addEventListener('click',()=>{bot=el.dataset.openBot;}));
}
function lockForm(selector,permission){const f=$(selector);if(f&&!f.dataset.gesperrt&&!can(permission))formSperren(f);}
/* Sperrt genau die Felder, für die ein Recht fehlt. teile: [[Auswahl der Felder, Recht], …]; was es im Formular nicht gibt, zählt nicht.
   Fehlt alles, ist das ganze Formular nur zum Ansehen. Gibt zurück, ob noch etwas geändert werden darf. */
function teileSperren(form,teile,satz='Was grau ist, darfst du nur ansehen. Basti kann es dir freigeben.'){
 if(!form)return false;teile=teile.filter(([felder])=>$(felder,form));const zu=teile.filter(([,recht])=>!can(recht));if(!zu.length)return true;
 if(zu.length===teile.length){if(!form.dataset.gesperrt)formSperren(form);return false;}
 for(const [felder] of zu)for(const el of $$(felder,form)){if(el.classList.contains('studio-info'))continue;el.disabled=true;if(el.type!=='radio')el.closest('.feld,.schalter-zeile')?.classList.add('nur-lesen');}
 if(!$('.read-note',form))form.insertAdjacentHTML('afterbegin',nurLesenSatz(satz));
 return true;
}
/* Neu setzen nur, wenn sich der Hinweis geändert hat. Sonst springt die Seite bei jedem Nachsehen im Hintergrund. */
function hinweisZeigen(){
 const neu=botHinweis(),alt=$('#bot-hinweis');if(alt&&alt.hinweis===neu)return;alt?.remove();if(!neu)return;
 $('#content').insertAdjacentHTML('afterbegin',neu);$('#bot-hinweis').hinweis=neu;
}
function decoratePage(){
 hinweisZeigen();
 if(!can('view.settings')){
  if(!can('edit.links'))$('#links-form')?.closest('section')?.remove();
  if(!can('edit.sources.liste'))$('#sources-form')?.closest('.panel')?.remove();
  if(!can('edit.sources.tempo'))$('#delay-form')?.closest('.panel')?.remove();
 }
 // Keep forms understandable even for restricted accounts. This supplements API checks.
 for(const [selector,p] of Object.entries({'#channels-form':'edit.channels.'+bot,'#links-form':'edit.links','#sources-form':'edit.sources.liste','#delay-form':'edit.sources.tempo'}))lockForm(selector,p);
 if($('#sync'))$('#sync').disabled=!can('run.sync');
 $$('form',$('#content')).forEach(formularBeobachten);
 enhanceIdPickers();
}
