/* Nachrichten gestalten in drei Schritten: Text, Aussehen, Bilder. Alles bleibt ein Entwurf, bis jemand speichert. */
(function () {
 'use strict';
 const presets={
  classic:{name:'Klassisch',style:{preset:'classic',background:'#101827',accent:'#5dd7b7',radius:32,depth:1,font:'segoe'}},
  terminal:{name:'Konsole',style:{preset:'terminal',background:'#07120f',accent:'#7ce7b3',radius:18,depth:1,font:'consolas'}},
  editorial:{name:'Magazin',style:{preset:'editorial',background:'#eae9e4',accent:'#385dbe',radius:28,depth:1,font:'bahnschrift'}},
  layered:{name:'Ebenen',style:{preset:'layered',background:'#0b1020',accent:'#829bff',radius:36,depth:3,font:'bahnschrift'}}
 };
 let catalogue=null,cataloguePromise=null;
 const shadowDefaults={shadow_x:8,shadow_y:8,shadow_blur:8,shadow_color:'#000000',shadow_opacity:35};
 async function loadCatalogue(){if(catalogue)return catalogue;if(!cataloguePromise)cataloguePromise=fetch('/static/editor_catalog.json',{credentials:'same-origin'}).then(r=>{if(!r.ok)throw Error('Die Designs konnten nicht geladen werden. Bitte lade die Seite neu.');return r.json();}).then(c=>{if(!Array.isArray(c.designs)||!c.categories)throw Error('Die Designs sind beschädigt. Bitte sag Basti Bescheid.');catalogue=c;for(const d of c.designs){if(!presets[d.style.preset])presets[d.style.preset]={name:d.label,style:d.style};}return c;}).catch(e=>{cataloguePromise=null;throw e;});return cataloguePromise;}
 /* Erklärungen für die i-Knöpfe. Nur dort, wo es wirklich etwas zu erklären gibt. */
 const hints={
  author:'Das ist die kleine Zeile ganz oben in der Nachricht. Der Name vom Bot bleibt trotzdem darüber stehen.',
  footer:'Das ist die kleine Zeile ganz unten in der Nachricht. Oft steht dort der Name vom Server.',
  fields:'Kleine Kästchen mit Überschrift und Text. Gut für kurze Infos, zum Beispiel „Nächster Stream: Freitag, 19 Uhr“.',
  color:'Links an der Nachricht ist ein dünner Streifen. Hier suchst du seine Farbe aus.',
  card:'Der Bot malt ein Bild mit dem Namen der Person und hängt es unter die Nachricht. Den Text oben kann man trotzdem lesen.',
  depth:'Mehr Stufen machen den Schatten größer. Bei 0 gibt es keinen Schatten.',
  thumbnail:'Ein kleines Bild rechts oben in der Nachricht. Wenn du nichts einträgst, nimmt der Bot dort oft das Profilbild der Person.',
  image:'Ein großes Bild unter dem Text. Auch bewegte Bilder (GIF) gehen. Dein Bild kommt dann statt der gemalten Bildkarte.'
 };
 const cardTexts={welcome:{heading:'WILLKOMMEN IM UNIVERSUM',subtitle:'Schön, dass du jetzt Teil unserer Community bist.'},farewell:{heading:'EIN KAPITEL GEHT ZU ENDE',subtitle:'Die Verbindung endet. Die Geschichten bleiben.'},birthday:{heading:'HEUTE IST DEIN TAG',subtitle:'Alles Gute zum Geburtstag von deiner Community.'}};
 const drafts=new Map();
 const fallbackLabels={default:'Allgemeine Antwort',welcome:'Willkommen',farewell:'Abschied',birthday:'Geburtstagsgruß',message_edit:'Nachricht bearbeitet',message_delete:'Nachricht gelöscht',moderation:'Moderation',logs:'Serverprotokoll',notify_youtube:'YouTube-Video',notify_youtube_live:'YouTube-Livestream',notify_twitch:'Twitch-Livestream',notify_tiktok:'TikTok-Video',rank:'Rangkarte',help:'Hilfe',settings:'Einstellungen',youtube:'Profillink: YouTube',twitch:'Profillink: Twitch',tiktok:'Profillink: TikTok',instagram:'Profillink: Instagram',twitter:'Profillink: Twitter',facebook:'Profillink: Facebook',discord:'Profillink: Discord',playstation:'Profillink: PlayStation',xbox:'Profillink: Xbox',nintendo:'Profillink: Nintendo',linktree:'Profillink: Link-Sammlung'};
 const gewaehlt={jarvis:'welcome',ultron:'farewell'};
 let selected='welcome',schritt='text',textZiel='description',active=null,previewTimer=null,previewRequest=null,previewObjectUrl=null,renderGeneration=0,draftRevision=0;
 function currentKey(){return String(typeof currentUser!=='undefined'?currentUser?.id||'guest':'guest')+':'+bot+':'+String(guild()?.id||'')+':'+selected;}
 function safeUrl(value){try{const u=new URL(value);return u.protocol==='https:'&&!u.username&&!u.password&&!/\s/.test(value);}catch{return false;}}
 function color(value,fallback='#9d8aff'){return /^#[a-f\d]{6}$/i.test(value||'')?value:fallback;}
 function integer(value,min,max){return Math.min(max,Math.max(min,Math.round(Number(value)||0)));}
 function imageStyle(value={}){const p=presets[value.preset]||presets.layered;return {...p.style,...shadowDefaults,...value,heading:typeof value.heading==='string'?value.heading:(cardTexts[selected]?.heading||''),subtitle:typeof value.subtitle==='string'?value.subtitle:(cardTexts[selected]?.subtitle||''),design_id:typeof value.design_id==='string'&&/^[a-z][a-z0-9_-]{0,39}$/.test(value.design_id)?value.design_id:(value.preset||p.style.preset),preset:presets[value.preset]?value.preset:p.style.preset,background:color(value.background,p.style.background),accent:color(value.accent,p.style.accent),radius:integer(value.radius??p.style.radius,0,80),depth:integer(value.depth??p.style.depth,0,6),shadow_x:integer(value.shadow_x??8,-40,40),shadow_y:integer(value.shadow_y??8,-40,40),shadow_blur:integer(value.shadow_blur??8,0,50),shadow_color:color(value.shadow_color,'#000000'),shadow_opacity:integer(value.shadow_opacity??35,0,100),font:['bahnschrift','segoe','consolas','arial'].includes(value.font)?value.font:p.style.font};}
 function baseTemplate(key,c={}){const t=catalogue?.categories[key]?.template||catalogue?.categories.default?.template||{title:'{title}',description:'{description}',color:c.color||'#9d8aff',author:'{bot}',footer:'{bot} • {server}',image_url:'',thumbnail_url:'',fields:[]};return {...structuredClone(t),image_style:structuredClone(catalogue?.designs.find(d=>d.id==='layered')?.style||presets.layered.style)};}
 function allowed(permission){return typeof can==='function'?can(permission):false;}
 function sampleValues(){const sample=catalogue?.categories[selected]?.sample||catalogue?.categories.default?.sample||{title:'✦ Anfrage abgeschlossen',description:'Deine Anfrage wurde bearbeitet.'};const values={name:'Mira',server:guild()?.name||'MittelKings Universe',bot:currentBot()?.name||'Jarvis',user_id:'123456789012345678',member_count:'128',date:'25.10.2026',...structuredClone(sample)};for(const key of ['title','description'])values[key]=String(values[key]||'').replace(/\{(\w+)\}/g,(all,p)=>values[p]??all);return values;}
 function replace(value){const samples=sampleValues();return String(value||'').replace(/\{(\w+)\}/g,(all,key)=>samples[key]??all);}
 function markdown(value){return esc(replace(value)).replace(/\*\*([^*]+)\*\*/g,'<strong>$1</strong>').replace(/\*([^*]+)\*/g,'<em>$1</em>').replace(/`([^`]+)`/g,'<code>$1</code>').replace(/\[([^\]\n]+)\]\((https:\/\/[^\s)]+)\)/g,'<a href="$2" target="_blank" rel="noopener noreferrer">$1</a>');}
 function textLength(t){return ['author','title','description','footer'].reduce((n,k)=>n+replace(t[k]).length,0)+(t.fields||[]).reduce((n,f)=>n+replace(f.name).length+replace(f.value).length,0);}
 function markDraft(dirty=true){if(!active)return;active.dirty=dirty;if(dirty)active.revision=++draftRevision;drafts.set(currentKey(),{template:structuredClone(active.template),dirty,revision:active.revision||0});standZeigen();}
 function standZeigen(){
  const el=$('#editor-draft-status');if(!el||!active)return;
  el.textContent=active.dirty?'Noch nicht gespeichert':'';el.classList.toggle('offen',!!active.dirty);
  $('#editor-speichern').disabled=!active.dirty||!allowed('edit.embeds');sperren();$('#editor-revert').hidden=!active.dirty;
 }
 /* Zu welchem Recht gehört welcher Teil einer Nachricht? Wer Nachrichten abschicken darf, kann hier alles ausprobieren,
    aber nur speichern, wofür er das Recht hat. Alle anderen sehen den Rest grau. */
 const TEIL={title:'texte',description:'texte',author:'texte',footer:'texte',fields:'texte',section_divider:'texte',color:'farbe',image_url:'karten',thumbnail_url:'karten',use_default_banner:'karten',image_style:'karten'},TEILWORT={texte:'Texte',farbe:'Farbe',karten:'Bilder und Karten'};
 const darfTeil=k=>allowed('edit.embeds.'+TEIL[k]),darfAlles=()=>Object.keys(TEILWORT).every(k=>allowed('edit.embeds.'+k));
 function sperren(){
  if(darfAlles()||allowed('send.messages'))return;const f=$('#embed-editor-v3');if(!f)return;
  const nicht=':not(.studio-info,.editor-weiter)';
  for(const [felder,recht] of [[`#teil-text :is(input,textarea,button${nicht})`,'texte'],[`#teil-aussehen .farb-zeile :is(input,button${nicht})`,'farbe'],[`#teil-aussehen :is(input,select,textarea,button${nicht}):not(.farb-zeile *),#teil-bilder input`,'karten']])if(!allowed('edit.embeds.'+recht))for(const el of $$(felder,f)){el.disabled=true;el.closest('.feld,.schalter-zeile')?.classList.add('nur-lesen');}
  if(!$('.read-note',f))f.insertAdjacentHTML('afterbegin',nurLesenSatz('Was grau ist, darfst du nur ansehen. Basti kann es dir freigeben.'));
  for(const id of ['editor-original','editor-json-apply'])$('#'+id).disabled=true;
 }
 function teilGleich(k,neu,alt){
  if(k==='fields'){const l=x=>JSON.stringify((x||[]).map(e=>[e.name,e.value,!!e.inline]));return l(neu)===l(alt);}
  if(k==='image_style'){const l=x=>JSON.stringify(Object.entries(imageStyle(x)).map(([n,v])=>[n,String(v).toLowerCase()]).sort());return l(neu)===l(alt);}
  return k==='section_divider'?neu===(alt!==false):k==='use_default_banner'?neu===!!alt:k==='color'?String(neu).toLowerCase()===String(color(alt)).toLowerCase():(neu||'')===(alt||'').trim();
 }
 function fieldRow(field,index){return `<article class="editor-field" data-editor-field><div class="editor-field-head"><strong>Kästchen ${index+1}</strong><button class="icon-button" type="button" data-field-up aria-label="Nach oben schieben" title="Nach oben" ${index===0?'disabled':''}>${svgIcon('<path d="M12 19V5m-6 6 6-6 6 6"/>')}</button><button class="icon-button" type="button" data-field-remove aria-label="Kästchen entfernen" title="Entfernen">${svgIcon('<path d="M5 7h14M10 7V4h4v3M7 7l1 13h8l1-13"/>')}</button></div>${feld({name:'field_name',label:'Überschrift',wert:field.name||'',platzhalter:'z. B. Nächster Stream',attr:'maxlength="256"'})}${feld({name:'field_value',label:'Text',typ:'textarea',wert:field.value||'',platzhalter:'z. B. Freitag um 19 Uhr',attr:'maxlength="1024" rows="2"'})}${schalter({name:'field_inline',label:'Neben andere Kästchen stellen',an:!!field.inline})}</article>`;}
 function collect(){const f=$('#embed-editor-v3');if(!f)return active?.template;const t={};for(const name of ['author','title','description','color','footer','image_url','thumbnail_url'])t[name]=f.elements[name].value;t.image_url=t.image_url.trim();t.thumbnail_url=t.thumbnail_url.trim();t.use_default_banner=f.elements.use_default_banner.checked;t.section_divider=f.elements.section_divider.checked;t.fields=$$('[data-editor-field]',f).map(el=>({name:$('[name=field_name]',el).value,value:$('[name=field_value]',el).value,inline:$('[name=field_inline]',el).checked}));t.image_style=imageStyle(Object.fromEntries(['preset','design_id','background','accent','radius','depth','font','heading','subtitle','shadow_x','shadow_y','shadow_blur','shadow_color','shadow_opacity'].map(key=>[key,f.elements['card_'+key].value])));return t;}
 /* Fehler mit dem Namen des Feldes, damit die Seite gleich dorthin springt. */
 function fehlerBei(name,text){const e=Error(text);e.feld=name;return e;}
 function validateTemplate(t){
  if(!t||typeof t!=='object'||Array.isArray(t))throw Error('Das ist keine gültige Vorlage.');
  const accepted=['title','description','color','footer','image_url','thumbnail_url','fields','author','use_default_banner','image_style','section_divider'];
  for(const key of Object.keys(t))if(!accepted.includes(key))throw Error('Diese Vorlage enthält etwas Unbekanntes: '+key);
  for(const [key,max,label] of [['title',256,'Die Überschrift'],['description',4000,'Der Text'],['author',256,'Die Zeile ganz oben'],['footer',1000,'Die Zeile ganz unten']])if(t[key]!==undefined&&(typeof t[key]!=='string'||t[key].length>max))throw fehlerBei(key,label+' ist zu lang. Es gehen höchstens '+number(max)+' Zeichen.');
  if(t.color!==undefined&&!/^#[a-f\d]{6}$/i.test(t.color))throw Error('Die Farbe muss so aussehen: #57c99d.');
  for(const key of ['image_url','thumbnail_url'])if(t[key]&&(!safeUrl(t[key])||t[key].length>1000))throw fehlerBei(key,(key==='image_url'?'Großes Bild':'Kleines Bild')+': Die Adresse muss mit https:// anfangen und direkt zum Bild führen.');
  if(t.fields!==undefined&&(!Array.isArray(t.fields)||t.fields.length>20))throw Error('Mehr als 20 Kästchen gehen nicht.');
  for(const f of t.fields||[])if(!f||typeof f.name!=='string'||typeof f.value!=='string'||f.name.length>256||f.value.length>1024)throw Error('Ein Kästchen ist zu lang. Die Überschrift darf 256 Zeichen haben, der Text 1.024.');
  if(t.image_style!==undefined&&(!t.image_style||typeof t.image_style!=='object'||Array.isArray(t.image_style)))throw Error('Das Aussehen der Bildkarte ist ungültig.');
  for(const [key,max] of [['heading',256],['subtitle',500]])if(t.image_style?.[key]!==undefined&&(typeof t.image_style[key]!=='string'||t.image_style[key].length>max))throw fehlerBei('card_'+key,(key==='heading'?'Die Überschrift':'Der Zusatztext')+' auf der Bildkarte ist zu lang. Es gehen höchstens '+max+' Zeichen.');
  return {...baseTemplate(selected,settings()),...structuredClone(t),fields:t.fields||[],image_style:imageStyle(t.image_style)};
 }
 function disposePreview(){clearTimeout(previewTimer);previewRequest?.abort();previewRequest=null;if(previewObjectUrl){URL.revokeObjectURL(previewObjectUrl);previewObjectUrl=null;}}
 function renderFields(){const el=$('#editor-fields');if(!el)return;el.innerHTML=(active.template.fields||[]).map(fieldRow).join('');$$('[data-field-remove]',el).forEach(b=>b.onclick=()=>{active.template=collect();active.template.fields.splice($$('[data-editor-field]',el).indexOf(b.closest('[data-editor-field]')),1);renderFields();markDraft();renderPreview();});$$('[data-field-up]',el).forEach(b=>b.onclick=()=>{active.template=collect();const i=$$('[data-editor-field]',el).indexOf(b.closest('[data-editor-field]'));[active.template.fields[i-1],active.template.fields[i]]=[active.template.fields[i],active.template.fields[i-1]];renderFields();markDraft();renderPreview();});const n=active.template.fields?.length||0,zahl=$('#kaestchen-zahl');if(zahl)zahl.textContent=n?number(n):'';}
 function setForm(template){active.template=validateTemplate(template);const f=$('#embed-editor-v3');for(const k of ['title','description','color','footer','author','image_url','thumbnail_url'])f.elements[k].value=active.template[k]??'';f.elements.use_default_banner.checked=Boolean(active.template.use_default_banner);f.elements.section_divider.checked=active.template.section_divider!==false;const s=active.template.image_style;for(const k of ['preset','design_id','background','accent','radius','depth','font','heading','subtitle','shadow_x','shadow_y','shadow_blur','shadow_color','shadow_opacity'])f.elements['card_'+k].value=s[k]??'';renderFields();markDraft();renderPreview();}
 async function actualCard(t,generation){
  if(!$('#editor-real-card')||generation!==renderGeneration)return;
  previewRequest?.abort();const request=previewRequest=new AbortController();
  const status=$('#editor-card-status');status.textContent='Die Bildkarte wird gemalt …';
  try{
   const response=await fetch('/api/card-preview',{method:'POST',credentials:'same-origin',signal:request.signal,headers:{'Content-Type':'application/json','X-CSRF-Token':csrf},body:JSON.stringify({kind:selected,name:sampleValues().name,server:sampleValues().server,style:t.image_style})});
   if(!response.ok){const body=await response.json().catch(()=>({}));throw Error(body.error||'Die Bildkarte ging gerade nicht.');}
   const blob=await response.blob();if(!blob.type.startsWith('image/'))throw Error('Das Bild kam nicht richtig an.');
   if(request.signal.aborted||generation!==renderGeneration||!$('#editor-real-card'))return;
   const altesBild=previewObjectUrl;previewObjectUrl=URL.createObjectURL(blob);
   const image=$('#editor-real-card');image.src=previewObjectUrl;if(altesBild)URL.revokeObjectURL(altesBild);image.hidden=false;$('#editor-card-fallback').hidden=true;status.textContent='';
  }catch(error){if(error.name==='AbortError')return;if(generation===renderGeneration&&$('#editor-card-status')){$('#editor-card-status').textContent='So ähnlich sieht die Karte aus. Das echte Bild geht gerade nicht: '+error.message;$('#editor-card-fallback').hidden=false;}}
 }
 const reglerText={
  radius:v=>v<6?'Eckig':v<40?'Etwas rund':'Sehr rund',depth:v=>v?`${v} ${v===1?'Stufe':'Stufen'}`:'Kein Schatten',
  shadow_x:v=>v<0?`${-v} nach links`:v>0?`${v} nach rechts`:'In der Mitte',shadow_y:v=>v<0?`${-v} nach oben`:v>0?`${v} nach unten`:'In der Mitte',
  shadow_blur:v=>v?`Weich: ${v}`:'Harte Kante',shadow_opacity:v=>v?`${v} Prozent`:'Unsichtbar'
 };
 function renderPreview(){
  const t=active.template=collect();if(!t)return;
  const sample=sampleValues(),previewFields=[...(sample.fields||[]),...t.fields];
  const length=textLength(t)+previewFields.slice(0,sample.fields?.length||0).reduce((n,f)=>n+replace(f.name).length+replace(f.value).length,0),description=replace(t.description),s=t.image_style;
  const supportsCard=['welcome','farewell','birthday'].includes(selected);const isCard=supportsCard&&t.use_default_banner&&!t.image_url;
  $('#editor-preview').innerHTML=`<div class="discord-preview editor-discord"><div class="discord-author"><div class="discord-avatar"><img src="/static/mark.svg" alt="Bot-Profilbild"></div><div><strong>${esc(currentBot()?.name||bot)}</strong><span class="app-badge">APP</span><span class="discord-time">heute</span></div></div><article class="embed-preview" style="border-color:${color(t.color)}">${safeUrl(t.thumbnail_url)||sample.avatar?`<img class="embed-thumbnail" src="${safeUrl(t.thumbnail_url)?esc(t.thumbnail_url):'/static/samples/avatar.png'}" alt="${safeUrl(t.thumbnail_url)?'Kleines Bild der Nachricht':'Beispielprofilbild von Mira'}" referrerpolicy="no-referrer">`:''}${t.author?`<div class="editor-preview-author">${esc(replace(t.author))}</div>`:''}<div class="embed-title">${esc(replace(t.title))}</div><div class="embed-description">${markdown(t.description)}</div>${previewFields.length?`${t.section_divider?'<div class="editor-section-divider" aria-hidden="true"></div>':''}<div class="embed-fields">${previewFields.map(f=>`<div class="embed-field ${f.inline?'':'full-width'}"><strong>${esc(replace(f.name))}</strong><span>${markdown(f.value)}</span></div>`).join('')}</div>`:''}${safeUrl(t.image_url)?`<img class="embed-image" src="${esc(t.image_url)}" alt="Großes Bild der Nachricht" referrerpolicy="no-referrer">`:isCard?`<div class="editor-card-slot"><div id="editor-card-fallback" ${previewObjectUrl?'hidden':''} class="editor-image-fallback ${s.preset}" style="--card-bg:${s.background};--card-accent:${s.accent};--card-radius:${s.radius/4}px;--card-depth:${s.depth}px"><span class="editor-card-eyebrow">${esc(replace(s.heading))}</span><strong>${esc(sampleValues().name)}</strong><small>${esc(replace(s.subtitle))}</small></div><img id="editor-real-card" class="embed-image" ${previewObjectUrl?`src="${previewObjectUrl}"`:'hidden'} alt="Bildkarte, so wie sie der Bot malt"></div>`:sample.image?`<img class="embed-image" src="/static/samples/${esc(sample.image)}.png" alt="Beispielbild">`:''}<div class="embed-footer">${esc(replace(t.footer))}${t.footer?' • ':''}heute</div></article>${['logs','message_edit','message_delete','moderation'].includes(selected)?'<div class="preview-buttons"><span>Details</span><span>Zur Nachricht</span></div>':''}</div>`;
  // Die Länge ist nur wichtig, wenn es eng wird.
  const zuLang=length>6000,limit=$('#editor-limit');limit.hidden=length<=5000;limit.textContent=zuLang?`Zu lang: ${number(length)} von höchstens 6.000 Zeichen.`:`Schon ${number(length)} von 6.000 Zeichen.`;limit.classList.toggle('warning',zuLang);
  $('#editor-log-warning').hidden=!(['logs','message_edit','message_delete','moderation','ban','timeout','unban'].includes(selected)&&!t.description.includes('{description}'));
  $('#editor-card-status').textContent=isCard?'Die Bildkarte wird gemalt …':supportsCard&&t.image_url?'Dein eigenes Bild kommt statt der Bildkarte.':'';
  $('#editor-card-settings').hidden=!(supportsCard&&t.use_default_banner);$('#editor-bild-statt-karte').hidden=!(supportsCard&&t.use_default_banner&&t.image_url);
  const f=$('#embed-editor-v3');for(const [k,sagen] of Object.entries(reglerText))$('small',f.elements['card_'+k].closest('.feld')).textContent=sagen(s[k]);
  const currentDesign=catalogue?.designs.find(d=>d.id===s.design_id);$('#editor-current-design').textContent=currentDesign?currentDesign.label:presets[s.preset]?.name||'Eigenes Design';
  const bild=$('#editor-design-bild');bild.hidden=!currentDesign;if(currentDesign&&!bild.src.endsWith('/'+currentDesign.id+'.png'))bild.src='/static/presets/'+currentDesign.id+'.png';
  for(const b of $$('[data-farbe]',f)){const an=b.dataset.farbe===t.color.toLowerCase();b.classList.toggle('an',an);b.setAttribute('aria-pressed',String(an));}
  if(document.activeElement!==$('#editor-json'))$('#editor-json').value=JSON.stringify(t,null,2);
  clearTimeout(previewTimer);previewRequest?.abort();if(isCard){const generation=renderGeneration;previewTimer=setTimeout(()=>actualCard(structuredClone(t),generation),600);}
 }
 function withDesign(template,design){return {...template,color:design.style.accent,use_default_banner:true,image_style:{...structuredClone(design.style),heading:template.image_style.heading,subtitle:template.image_style.subtitle}};}
 function applyDesign(design){
  if(!design)return;
  const previous=collect();
  setForm(withDesign(previous,design));
  toast('Das Design ist drin. Deine Texte sind geblieben. Vergiss nicht zu speichern.');
 }

 /* --- Alle Designs in einem Fenster --- */
 function marketplaceCard(design,choice){return `<button type="button" class="marketplace-card" data-market-design="${design.id}" aria-pressed="${design.id===choice}"><img loading="lazy" src="/static/presets/${design.id}.png" alt="" width="400" height="140"><strong>${esc(design.label)}</strong></button>`;}
 function focusDesignSettings(){
  if(!$('#embed-editor-v3'))return;
  schrittZeigen('aussehen');const mehr=$('.editor-fein');if(!mehr)return;mehr.open=true;mehr.scrollIntoView({block:'start'});$('summary',mehr).focus({preventScroll:true});
 }
 function openLibrary(){
  const trigger=document.activeElement,scope=currentKey();let choice=collect().image_style.design_id||'layered',visible=[],customizeAfterClose=false;
  $('#editor-marketplace')?.remove();
  const dialog=document.createElement('dialog');dialog.id='editor-marketplace';dialog.className='design-marketplace';dialog.setAttribute('aria-labelledby','marketplace-title');
  const groups=[...new Set(catalogue.designs.map(d=>d.group))],tones=[...new Set(catalogue.designs.map(d=>d.tone))];
  dialog.innerHTML=`<header class="marketplace-heading"><h2 id="marketplace-title">Such dir ein Design aus</h2><button type="button" class="icon-button marketplace-close" aria-label="Schließen">${svgIcon('<path d="m6 6 12 12M18 6 6 18"/>')}</button></header>
  <div class="marketplace-filters"><input id="marketplace-search" type="search" placeholder="Suchen, zum Beispiel Gold" aria-label="Design suchen" autocomplete="off"><select id="marketplace-group" aria-label="Art"><option value="">Alle Arten</option>${groups.map(x=>`<option>${esc(x)}</option>`).join('')}</select><select id="marketplace-tone" aria-label="Farbe"><option value="">Alle Farben</option>${tones.map(x=>`<option>${esc(x)}</option>`).join('')}</select></div>
  <div class="marketplace-body"><section class="marketplace-results"><p id="marketplace-count" class="small muted" role="status"></p><div id="marketplace-grid" class="marketplace-grid"></div></section>
  <aside class="marketplace-detail"><div id="marketplace-selected"></div><div class="design-wheel"><button type="button" class="icon-button" id="marketplace-prev" aria-label="Voriges Design">${svgIcon('<path d="m15 5-7 7 7 7"/>')}</button><input id="marketplace-wheel" type="range" min="0" max="23" value="0" aria-label="Durch die Designs blättern"><button type="button" class="icon-button" id="marketplace-next" aria-label="Nächstes Design">${svgIcon('<path d="m9 5 7 7-7 7"/>')}</button></div><p id="marketplace-position" class="small muted"></p><div class="marketplace-knoepfe"><button type="button" class="primary" id="marketplace-apply">Dieses Design nehmen</button><button type="button" class="quiet" id="marketplace-customize">Nehmen und anpassen</button></div><p class="small muted">Deine Texte bleiben, wie sie sind.</p></aside></div>`;
  document.body.append(dialog);
  const close=()=>dialog.close();$$('.marketplace-close',dialog).forEach(b=>b.onclick=close);
  dialog.addEventListener('close',()=>{dialog.remove();if(customizeAfterClose&&scope===currentKey()&&$('#embed-editor-v3'))focusDesignSettings();else if(trigger?.isConnected)trigger.focus();},{once:true});
  dialog.addEventListener('click',event=>{if(event.target!==dialog)return;const r=dialog.getBoundingClientRect();if(event.clientX<r.left||event.clientX>r.right||event.clientY<r.top||event.clientY>r.bottom)close();});
  const applyChoice=(customize=false)=>{if(scope!==currentKey()||!$('#embed-editor-v3')){close();return;}const design=catalogue.designs.find(d=>d.id===choice);if(!design)return;applyDesign(design);customizeAfterClose=customize;close();};
  function showChoice(){
   const design=visible.find(d=>d.id===choice)||visible[0];if(design)choice=design.id;
   const index=visible.indexOf(design),wheel=$('#marketplace-wheel',dialog);wheel.max=Math.max(0,visible.length-1);wheel.value=Math.max(0,index);wheel.disabled=!visible.length;
   $('#marketplace-position',dialog).textContent=visible.length?`${index+1} von ${visible.length}`:'';
   for(const id of ['apply','customize'])$('#marketplace-'+id,dialog).disabled=!design;$('#marketplace-prev',dialog).disabled=$('#marketplace-next',dialog).disabled=visible.length<2;
   $('#marketplace-selected',dialog).innerHTML=design?`<img src="/static/presets/${design.id}.png" alt="So sieht ${esc(design.label)} aus" width="800" height="280"><h3>${esc(design.label)}</h3><p>${esc(design.note)}</p>`:'<h3>Nichts gefunden</h3><p>Such nach etwas anderem oder nimm „Alle Farben“.</p>';
   $$('[data-market-design]',dialog).forEach(b=>{const active=b.dataset.marketDesign===choice;b.classList.toggle('selected',active);b.setAttribute('aria-pressed',String(active));});
  }
  function filter(){
   const query=$('#marketplace-search',dialog).value,group=$('#marketplace-group',dialog).value,tone=$('#marketplace-tone',dialog).value;
   visible=catalogue.designs.filter(d=>(!group||d.group===group)&&(!tone||d.tone===tone)&&(!query.trim()||[d.label,d.group,d.tone].some(x=>suchWert(x,query)>0)||d.note.toLocaleLowerCase('de').includes(query.trim().toLocaleLowerCase('de'))));
   $('#marketplace-count',dialog).textContent=visible.length===catalogue.designs.length?`${visible.length} Designs`:`${visible.length} von ${catalogue.designs.length} Designs`;
   $('#marketplace-grid',dialog).innerHTML=visible.map(d=>marketplaceCard(d,choice)).join('');
   $$('[data-market-design]',dialog).forEach(b=>b.onclick=()=>{choice=b.dataset.marketDesign;showChoice();});showChoice();
  }
  for(const id of ['marketplace-search','marketplace-group','marketplace-tone'])$('#'+id,dialog).addEventListener('input',filter);
  const move=delta=>{if(!visible.length)return;const index=visible.findIndex(d=>d.id===choice);choice=visible[(index+delta+visible.length)%visible.length].id;showChoice();$(`[data-market-design="${choice}"]`,dialog)?.scrollIntoView({block:'nearest'});};
  $('#marketplace-prev',dialog).onclick=()=>move(-1);$('#marketplace-next',dialog).onclick=()=>move(1);$('#marketplace-wheel',dialog).oninput=e=>{choice=visible[Number(e.target.value)]?.id||choice;showChoice();};
  $('#marketplace-apply',dialog).onclick=()=>applyChoice();$('#marketplace-customize',dialog).onclick=()=>applyChoice(true);
  filter();dialog.showModal();$('.marketplace-close',dialog).focus();
 }

 /* --- Welche Nachricht? Nur die, die dieser Bot wirklich schreibt. --- */
 const LINKS=['youtube','twitch','tiktok','instagram','twitter','facebook','discord','playstation','xbox','nintendo','linktree'];
 const NUR={jarvis:['welcome','birthday','congratulate','rank','message_edit','message_delete','notify_youtube','notify_youtube_live','notify_twitch','notify_tiktok','link','quelle','rollen','unban','untimeout','reinvite',...LINKS],ultron:['farewell','ban','timeout','kick']};
 const SORTEN=[['Für deine Leute',['welcome','farewell','birthday','congratulate','rank']],['Neue Videos und Streams',['notify_youtube','notify_youtube_live','notify_twitch','notify_tiktok']],['Protokoll',['logs','message_edit','message_delete','moderation']],['Deine Links',LINKS]];
 const NAMEN={congratulate:'Persönlicher Glückwunsch',birthday:'Geburtstag',default:'Alle anderen Antworten',moderation:'Pausen und Sperren',logs:'Änderungen am Server',...Object.fromEntries(LINKS.map(k=>[k,plattformName(k)]))};
 /* Zu welcher Plattform gehört die Nachricht? Leer, wenn zu keiner. */
 const marke=k=>LINKS.includes(k)?k:/^notify_(youtube|twitch|tiktok)/.exec(k)?.[1]||'';
 function nachrichtenListe(c){
  const labels={...fallbackLabels,...Object.fromEntries(Object.entries(catalogue.categories).map(([key,e])=>[key,e.label])),...(currentBot()?.template_labels||{})},befehle=Object.fromEntries(supportedCommands());
  for(const key of Object.keys(befehle))if(!labels[key])labels[key]='/'+befehle[key][0];
  const fremd=NUR[bot==='jarvis'?'ultron':'jarvis'],keys=Object.keys(labels).filter(k=>!fremd.includes(k)||c.embed_templates?.[k]),sorten=SORTEN.map(([titel,liste])=>[titel,liste.filter(k=>keys.includes(k))]);
  sorten.push(['Antworten auf Befehle',keys.filter(k=>!SORTEN.some(([,liste])=>liste.includes(k)))]);
  const text=k=>NAMEN[k]||(befehle[k]?'/'+(c.command_settings?.[k]?.name||befehle[k][0]):ohneBildzeichen(labels[k]));
  return {keys,text,html:sorten.filter(([,liste])=>liste.length).map(([titel,liste])=>`<optgroup label="${esc(titel)}">${liste.map(k=>`<option value="${esc(k)}" ${selected===k?'selected':''}>${esc(text(k))}</option>`).join('')}</optgroup>`).join('')};
 }

 /* --- Seite --- */
 const FARBEN=['#57c99d','#5aa9e6','#829bff','#b79aee','#e47d8c','#f08a5d','#e8b84a','#d9dee3'];
 const PLATZHALTER={name:'Name der Person',server:'Name vom Server',member_count:'Anzahl der Leute',bot:'Name vom Bot',date:'Datum',title:'Überschrift vom Bot',description:'Text vom Bot',user_id:'Discord-Nummer'};
 const SCHRITTE=[['text','Text'],['aussehen','Aussehen'],['bilder','Bilder']];
 function schrittZeigen(key,hin=false){
  schritt=key;
  for(const b of $$('[data-schritt]')){const an=b.dataset.schritt===key;b.classList.toggle('an',an);b.setAttribute('aria-selected',String(an));b.tabIndex=an?0:-1;}
  for(const teil of $$('[data-teil]'))teil.hidden=teil.dataset.teil!==key;
  if(hin)$('.editor-schritte').scrollIntoView({block:'nearest'});
 }
 function vorschauZeigen(an){$('#editor-layout').classList.toggle('vorschau-offen',an);const b=$('#editor-vorschau-knopf');b.setAttribute('aria-expanded',String(an));$('span',b).textContent=an?'Schließen':'Vorschau';}
 function zumFeld(name){
  const f=$('#embed-editor-v3'),el=f?.elements[name];if(!el)return;
  schrittZeigen(el.closest('[data-teil]').dataset.teil);for(let d=el.closest('details');d;d=d.parentElement.closest('details'))d.open=true;vorschauZeigen(false);el.focus();
 }
 /* Setzt Text dort ein, wo zuletzt geschrieben wurde. */
 function einsetzen(vor,nach=''){
  const f=$('#embed-editor-v3'),el=textZiel instanceof Element&&textZiel.isConnected?textZiel:f.elements.description,start=el.selectionStart??el.value.length,ende=el.selectionEnd??start,mitte=el.value.slice(start,ende)||(nach?'dein Text':''),platz=el.maxLength>0?el.maxLength:Infinity;
  if(el.value.length+vor.length+nach.length+(ende===start?mitte.length:0)>platz){toast('Dafür ist in diesem Feld kein Platz mehr.',true);return;}
  el.setRangeText(vor+mitte+nach,start,ende,'end');el.focus();if(nach)el.setSelectionRange(start+vor.length,start+vor.length+mitte.length);
  el.dispatchEvent(new Event('input',{bubbles:true}));
 }
 window.renderEmbedsV3=async function renderEmbedsV3(c=settings()){
  disposePreview();const generation=++renderGeneration,scope=()=>String(currentUser?.id||'')+':'+bot+':'+String(guild()?.id||''),start=scope();
  if(!catalogue){$('#content').innerHTML='<section class="panel laden" role="status">Einen Moment …</section>';await loadCatalogue();}
  if(generation!==renderGeneration||page!=='embeds'||start!==scope())return;
  selected=gewaehlt[bot];const liste=nachrichtenListe(c);if(!liste.keys.includes(selected))selected=gewaehlt[bot]=liste.keys[0]||'default';const listeHtml=nachrichtenListe(c).html;
  const cache=drafts.get(currentKey());active=cache?.dirty?{template:structuredClone(cache.template),dirty:true,revision:cache.revision||0}:{template:{...baseTemplate(selected,c),...(c.embed_templates?.[selected]||{})},dirty:false};active.template.image_style=imageStyle(active.template.image_style);
  const t=active.template,s=t.image_style,supportsCard=['welcome','farewell','birthday'].includes(selected),vomBot=/\{(title|description)\}/.test(JSON.stringify(baseTemplate(selected,c)));
  const wichtig=vomBot?['title','description','name','server']:['name','server','member_count','bot'],rest=Object.keys(PLATZHALTER).filter(p=>!wichtig.includes(p)),platzKnopf=p=>`<button type="button" class="quiet" data-placeholder="${p}" title="${esc(catalogue.placeholders[p]||'')}">${PLATZHALTER[p]}</button>`;
  const regler=(key,label,min,max,hilfe='')=>feld({name:'card_'+key,label,typ:'range',wert:s[key],hinweis:' ',hilfe,attr:`min="${min}" max="${max}" step="1"`}),weiter=(key,label)=>`<button type="button" class="quiet editor-weiter" data-weiter="${key}">Weiter zu ${label}</button>`;
  textZiel=null;
  $('#content').innerHTML=`<div class="editor-wahl panel">${feld({name:'kategorie',label:'Welche Nachricht?',optionenHtml:listeHtml})}<p${marke(selected)?` class="mit-logo">${plattformLogo(marke(selected))}`:'>'}${vomBot?'Den eigentlichen Text schreibt der Bot. Du bestimmst, wie die Nachricht drum herum aussieht.':'Du schreibst den Text. Den Namen der Person setzt der Bot selbst ein.'}</p></div>
  <div class="editor-layout" id="editor-layout"><div class="editor-spalte">
   <div class="editor-schritte" role="tablist" aria-label="Schritte">${SCHRITTE.map(([key,label],i)=>`<button type="button" role="tab" data-schritt="${key}" id="schritt-${key}" aria-controls="teil-${key}"><span>${i+1}</span>${label}</button>`).join('')}</div>
   <form id="embed-editor-v3" class="panel" novalidate>
    <div data-teil="text" id="teil-text" role="tabpanel" aria-labelledby="schritt-text">
     ${feld({name:'title',label:'Überschrift',wert:t.title||'',platzhalter:'z. B. Willkommen, {name}!',attr:'maxlength="256"'})}
     ${feld({name:'description',label:'Text',typ:'textarea',wert:t.description||'',platzhalter:'Schreib hier deine Nachricht',attr:'maxlength="4000" rows="7"',klasse:'mit-werkzeug'})}
     <div class="einfuegen"><button type="button" class="quiet" data-huelle="**"><strong>Fett</strong></button><button type="button" class="quiet" data-huelle="*"><em>Schräg</em></button></div>
     <div class="editor-platzhalter"><p class="small muted">Das hier setzt der Bot später selbst ein:</p><div class="einfuegen">${wichtig.map(platzKnopf).join('')}<span id="editor-mehr-platz" hidden>${rest.map(platzKnopf).join('')}</span><button type="button" class="textknopf" id="editor-mehr">Mehr davon</button></div></div>
     <div id="editor-log-warning" class="hinweis-zeile" hidden><p>Der Text vom Bot fehlt. Ohne ihn steht nicht mehr da, wer was gemacht hat.</p><button type="button" class="quiet" data-placeholder="description">Wieder einsetzen</button></div>
     ${aufklapp('Kleine Zeile oben und unten',`${feld({name:'author',label:'Zeile ganz oben',wert:t.author||'',platzhalter:'Leer lassen = keine Zeile',attr:'maxlength="256"',hilfe:hints.author})}${feld({name:'footer',label:'Zeile ganz unten',wert:t.footer||'',platzhalter:'Leer lassen = keine Zeile',attr:'maxlength="1000"',hilfe:hints.footer})}`)}
     ${aufklapp('Kästchen mit Infos',`<div class="feld-kopf"><p class="small muted">Zum Beispiel für Regeln oder den nächsten Stream.</p>${infoKnopf(hints.fields,'Kästchen mit Infos')}</div><div id="editor-fields"></div><button type="button" id="editor-add-field" class="quiet">Kästchen hinzufügen</button>${schalter({name:'section_divider',label:'Linie über den Kästchen',an:t.section_divider!==false})}`,{rechts:'<span id="kaestchen-zahl"></span>'})}
     ${weiter('aussehen','Aussehen')}
    </div>
    <div data-teil="aussehen" id="teil-aussehen" role="tabpanel" aria-labelledby="schritt-aussehen" hidden>
     <div class="farb-zeile">${feld({name:'color',label:'Farbe vom Streifen',typ:'color',wert:color(t.color),hilfe:hints.color})}<div class="farben" role="group" aria-label="Farbe vorschlagen">${FARBEN.map(f=>`<button type="button" data-farbe="${f}" style="--farbe:${f}" aria-label="Farbe ${f}"></button>`).join('')}</div></div>
     <div ${supportsCard?'':'hidden'}>${schalter({name:'use_default_banner',label:'Bild mit dem Namen der Person',an:!!t.use_default_banner,hinweis:'Die Bildkarte hängt unter der Nachricht.',hilfe:hints.card})}
      <p id="editor-bild-statt-karte" class="hinweis-text" hidden>Bei „Bilder“ steht ein eigenes großes Bild. Das kommt statt der Bildkarte.</p>
      <div id="editor-card-settings"><input type="hidden" name="card_preset" value="${esc(s.preset)}"><input type="hidden" name="card_design_id" value="${esc(s.design_id||s.preset)}">
       <div class="editor-design"><img id="editor-design-bild" alt="" width="400" height="140" hidden><div><small>Design</small><strong id="editor-current-design"></strong><button type="button" id="editor-open-library" class="quiet">Alle ${catalogue.designs.length} Designs ansehen</button></div></div>
       ${feld({name:'card_heading',label:'Kleine Zeile über dem Namen',wert:s.heading,platzhalter:'Leer lassen = keine Zeile',attr:'maxlength="256"'})}${feld({name:'card_subtitle',label:'Satz unter dem Namen',typ:'textarea',wert:s.subtitle,platzhalter:'Leer lassen = kein Satz',attr:'maxlength="500" rows="2"'})}
       ${aufklapp('Farben, Schrift und Schatten',`<div class="form-grid">${feld({name:'card_background',label:'Hintergrund',typ:'color',wert:s.background})}${feld({name:'card_accent',label:'Farbe für Linien und Schrift',typ:'color',wert:s.accent})}${feld({name:'card_font',label:'Schrift',optionen:[['bahnschrift','Kräftig'],['segoe','Klar'],['consolas','Wie am Computer'],['arial','Ganz normal']],wert:s.font})}${regler('radius','Ecken',0,80)}${regler('depth','Schatten',0,6,hints.depth)}</div>${aufklapp('Schatten genauer',`<div class="form-grid">${regler('shadow_x','Links oder rechts',-40,40)}${regler('shadow_y','Oben oder unten',-40,40)}${regler('shadow_blur','Hart oder weich',0,50)}${regler('shadow_opacity','Wie kräftig',0,100)}${feld({name:'card_shadow_color',label:'Farbe vom Schatten',typ:'color',wert:s.shadow_color})}</div>`)}`,{klasse:'editor-fein'})}
      </div></div>
     ${supportsCard?'':'<p class="muted">Eine Bildkarte mit Namen gibt es nur bei Willkommen, Abschied und Geburtstag. Ein eigenes Bild geht immer. Das machst du im nächsten Schritt.</p>'}
     ${weiter('bilder','Bilder')}
    </div>
    <div data-teil="bilder" id="teil-bilder" role="tabpanel" aria-labelledby="schritt-bilder" hidden>
     <p>Hier kannst du eigene Bilder einsetzen. Du brauchst dafür die Internet-Adresse vom Bild. Sie fängt mit https:// an.</p>
     ${feld({name:'image_url',label:'Großes Bild unter dem Text',typ:'url',wert:t.image_url||'',platzhalter:'https://',attr:'inputmode="url" autocapitalize="none" spellcheck="false"',hilfe:hints.image})}${feld({name:'thumbnail_url',label:'Kleines Bild rechts oben',typ:'url',wert:t.thumbnail_url||'',platzhalter:'https://',attr:'inputmode="url" autocapitalize="none" spellcheck="false"',hilfe:hints.thumbnail})}
     <p class="small muted">Du brauchst kein Bild? Dann lass beides leer.</p>
    </div>
   </form>
   ${allowed('send.messages')?aufklapp('Jetzt in einen Kanal schicken',`<p>Der Bot schickt die Nachricht einmal ab, so wie in der Vorschau. Statt „Mira“ steht dort der Name von Basti. Ganz unten steht dabei, dass es nur ein Beispiel ist.</p><div class="editor-senden">${feld({name:'ziel',label:'In welchen Kanal?',optionenHtml:channelOptions(null,'Kanal auswählen')})}<button type="button" id="editor-send" class="quiet">Abschicken</button></div>`):''}
   ${aufklapp('Sichern und zurücksetzen',`<div class="button-row"><button type="button" class="quiet" id="editor-original">Mitgelieferte Fassung laden</button><button type="button" class="quiet" id="editor-json-export">Als Datei sichern</button></div><p class="small muted abstand">Für Profis: Hier steht die Vorlage als Text (JSON). Du kannst eine gesicherte Vorlage einfügen und laden.</p><textarea id="editor-json" class="json-editor" aria-label="Vorlage als Text" spellcheck="false"></textarea><button type="button" class="quiet" id="editor-json-apply">Eingefügte Vorlage laden</button>`)}
  </div>
  <div class="editor-seite"><section class="editor-vorschau panel" id="editor-vorschau" aria-label="Vorschau"><div class="editor-vorschau-kopf"><h2>So sieht es aus</h2><small>Mira ist nur ein Beispiel.</small></div><div id="editor-preview"></div><p id="editor-card-status" class="small muted" aria-live="polite"></p><p id="editor-limit" class="small" role="status" hidden></p></section>
   <div class="editor-leiste"><button type="button" class="quiet" id="editor-vorschau-knopf" aria-expanded="false" aria-controls="editor-vorschau">${svgIcon('<path d="M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>')}<span>Vorschau</span></button><button class="primary" id="editor-speichern" form="embed-editor-v3" disabled>Speichern</button><button type="button" class="quiet" id="editor-revert" title="Änderungen verwerfen" aria-label="Änderungen verwerfen" hidden>${svgIcon('<path d="M9 7H5V3M5 7a8 8 0 1 1-1 7"/>')}<span>Verwerfen</span></button><span id="editor-draft-status" role="status"></span>${darfAlles()?'':`<span class="small muted">${!allowed('edit.embeds')?'Du darfst hier nichts speichern.':`Speichern darfst du nur: ${Object.keys(TEILWORT).filter(k=>allowed('edit.embeds.'+k)).map(k=>TEILWORT[k]).join(', ')}.`} Basti kann dir mehr freigeben.</span>`}</div></div></div>`;
  const f=$('#embed-editor-v3'),geaendert=()=>{active.template=collect();markDraft();renderPreview();};
  renderFields();renderPreview();standZeigen();schrittZeigen(schritt);
  f.addEventListener('input',geaendert);
  f.addEventListener('focusin',e=>{if(['title','description','author','footer','field_name','field_value'].includes(e.target.name))textZiel=e.target;});
  $('[name=kategorie]').onchange=event=>{active.template=collect();drafts.set(currentKey(),{template:structuredClone(active.template),dirty:active.dirty,revision:active.revision||0});selected=gewaehlt[bot]=event.target.value;schritt='text';renderEmbedsV3(settings()).then(()=>$('[name=kategorie]')?.focus({preventScroll:true}));};
  for(const b of $$('[data-schritt]')){b.onclick=()=>schrittZeigen(b.dataset.schritt);b.onkeydown=e=>{const d={ArrowRight:1,ArrowLeft:-1}[e.key];if(!d)return;e.preventDefault();const i=SCHRITTE.findIndex(([k])=>k===schritt),next=SCHRITTE[(i+d+SCHRITTE.length)%SCHRITTE.length][0];schrittZeigen(next);$('#schritt-'+next).focus();};}
  for(const b of $$('[data-weiter]'))b.onclick=()=>{schrittZeigen(b.dataset.weiter,true);$('#schritt-'+b.dataset.weiter).focus({preventScroll:true});};
  for(const b of $$('[data-placeholder]'))b.onclick=()=>einsetzen('{'+b.dataset.placeholder+'}');
  for(const b of $$('[data-huelle]'))b.onclick=()=>{if(!['description','field_value'].includes(textZiel?.name))textZiel=f.elements.description;einsetzen(b.dataset.huelle,b.dataset.huelle);};
  $('#editor-mehr').onclick=e=>{$('#editor-mehr-platz').hidden=false;e.currentTarget.remove();$('button',$('#editor-mehr-platz')).focus();};
  for(const b of $$('[data-farbe]'))b.onclick=()=>{f.elements.color.value=b.dataset.farbe;geaendert();};
  $('#editor-open-library').onclick=openLibrary;
  $('#editor-vorschau-knopf').onclick=()=>vorschauZeigen(!$('#editor-layout').classList.contains('vorschau-offen'));
  $('#editor-add-field').onclick=()=>{active.template=collect();if(active.template.fields.length>=20){toast('Mehr als 20 Kästchen gehen nicht.',true);return;}active.template.fields.push({name:'',value:'',inline:false});renderFields();markDraft();renderPreview();$$('[name=field_name]').at(-1).focus();};
  bindForm(f,async(form,button)=>{
   if(!allowed('edit.embeds'))throw Error('Du darfst hier nichts speichern. Basti kann es dir freigeben.');
   let fertig;try{fertig=validateTemplate(collect());if(fertig.fields.some(x=>!x.name.trim()||!x.value.trim()))throw fehlerBei(fertig.fields.find(x=>!x.name.trim()||!x.value.trim()).name.trim()?'field_value':'field_name','Bei einem Kästchen fehlt noch etwas. Füll Überschrift und Text aus oder entferne es.');}catch(e){if(e.feld)zumFeld(e.feld);throw e;}
   const key=currentKey(),category=selected,revision=active.revision||0,alt={...baseTemplate(selected,settings()),...(settings().embed_templates?.[selected]||{})};
   // Ohne „Abschicken“ sind fremde Teile gesperrt und gehen gar nicht mit. Weichen sie ab, hat nur jemand anders inzwischen gespeichert.
   const fremd=!allowed('send.messages')?[]:[...new Set(Object.keys(TEIL).filter(k=>!darfTeil(k)&&!teilGleich(k,fertig[k],alt[k])).map(k=>TEILWORT[TEIL[k]]))];if(fremd.length)throw Error(`Das darfst du nicht speichern: ${fremd.join(', ')}. Basti kann es dir freigeben.`);
   await action('settings',{patch:{embed_templates:{[category]:darfAlles()?fertig:Object.fromEntries(Object.entries(fertig).filter(([k])=>darfTeil(k)))}}},$('#editor-speichern'));
   const pending=drafts.get(key);if(pending&&(pending.revision||0)!==revision){standZeigen();return;}
   drafts.set(key,{template:structuredClone(fertig),dirty:false,revision});if(currentKey()===key&&$('#embed-editor-v3')){active.template=fertig;markDraft(false);}
  });
  $('#editor-revert').onclick=async()=>{if(active.dirty&&!await ask('Änderungen verwerfen?','Dann ist wieder alles so, wie du es zuletzt gespeichert hast.','Verwerfen','Behalten'))return;setForm({...baseTemplate(selected,settings()),...(settings().embed_templates?.[selected]||{})});markDraft(false);};
  $('#editor-original').onclick=async()=>{if(!await ask('Mitgelieferte Fassung laden?','Dein Text und dein Design für diese Nachricht werden ersetzt. Erst wenn du speicherst, gilt es wirklich.','Laden'))return;setForm(baseTemplate(selected,settings()));toast('Die mitgelieferte Fassung ist geladen. Zum Übernehmen speichern.');};
  $('#editor-json-apply').onclick=()=>{try{let wert;try{wert=JSON.parse($('#editor-json').value);}catch(e){throw Error('Das ist keine gültige Vorlage. Bitte füge den ganzen Text ein.');}setForm(validateTemplate(wert));toast('Die Vorlage ist geladen. Zum Übernehmen speichern.');}catch(error){toast(error.message,true);}};
  $('#editor-json-export').onclick=()=>{try{const value=validateTemplate(collect()),url=URL.createObjectURL(new Blob([JSON.stringify(value,null,2)],{type:'application/json'})),a=document.createElement('a');a.href=url;a.download=bot+'-'+selected+'-vorlage.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}catch(error){toast(error.message,true);}};
  if($('#editor-send'))$('#editor-send').onclick=async event=>{const knopf=event.currentTarget,ziel=$('[name=ziel]');try{if(!ziel.value)throw Error('Bitte wähle zuerst einen Kanal aus.');const fertig=validateTemplate(collect());if(!await ask('Wirklich abschicken?',`${currentBot().name} schreibt in ${ziel.selectedOptions[0].textContent.trim()}.\nÜberschrift: ${replace(fertig.title)}\n\nAlle Leute in diesem Kanal können das lesen.`,'Abschicken'))return;await action('send_embed',{channel_id:ziel.value,template:fertig,template_key:selected,confirm:true},knopf);}catch(error){if(error.feld)zumFeld(error.feld);toast(error.message,true);}};
 };
})();
