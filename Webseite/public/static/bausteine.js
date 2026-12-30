/* Gemeinsame Bausteine für alle Seiten: Felder, Schalter, Aufklapper, Speichern-Zeile.
   Regel: Der i-Knopf steht nie im <label>. Sonst hält der Browser ihn für das zugehörige
   Feld, hebt ihn mit hervor und drückt ihn bei jedem Klick auf die Beschriftung. */
/* Das gewählte Aussehen sofort setzen. Diese Datei lädt als einzige vor dem ersten Bild; sonst blitzt bei jedem
   Neuladen kurz die helle Fassung auf. Gespeichert wird es in applyPreferences(). */
try{const a=JSON.parse(localStorage.getItem('aussehen')||'{}');if(a.theme)document.documentElement.dataset.theme=a.theme;if(a.ruhig)document.documentElement.dataset.reducedMotion='true';}catch(e){/* Privater Modus */}
let feldNummer=0;
function feldId(name){return 'f'+(++feldNummer)+'-'+String(name||'feld').replace(/[^a-z0-9_-]/gi,'');}
function auswahl(options,value){
 return options.map(o=>{const [v,l]=Array.isArray(o)?o:[o,o];return `<option value="${esc(v)}" ${String(v)===String(value??'')?'selected':''}>${esc(l)}</option>`;}).join('');
}
/* typ: text number url time color password search textarea select datetime-local
   hinweis: ein kurzer Satz unter dem Feld. hilfe: Schlüssel oder Text für den i-Knopf. */
function feld({name,label,typ='text',wert='',optionen=null,optionenHtml='',hinweis='',hilfe='',platzhalter='',attr='',klasse='',einheit=''}){
 const id=feldId(name),describe=hinweis?`aria-describedby="${id}-h"`:'';
 const common=`id="${id}" name="${esc(name)}" ${describe} ${attr}`;
 const control=optionen||optionenHtml?`<select ${common}>${optionen?auswahl(optionen,wert):optionenHtml}</select>`
  :typ==='textarea'?`<textarea ${common} placeholder="${esc(platzhalter)}">${esc(wert)}</textarea>`
  :`<input type="${typ}" ${common} value="${esc(wert)}" placeholder="${esc(platzhalter)}">`;
 return `<div class="feld ${klasse}"><div class="feld-kopf"><label for="${id}">${esc(label)}</label>${infoKnopf(hilfe,label)}</div>${einheit?`<div class="feld-einheit">${control}<span>${esc(einheit)}</span></div>`:control}${hinweis?`<small id="${id}-h">${esc(hinweis)}</small>`:''}</div>`;
}
function schalter({name,label,an=false,hinweis='',hilfe='',attr=''}){
 const id=feldId(name);
 return `<div class="schalter-zeile"><div class="schalter-text"><div class="feld-kopf"><label for="${id}">${esc(label)}</label>${infoKnopf(hilfe,label)}</div>${hinweis?`<small id="${id}-h">${esc(hinweis)}</small>`:''}</div><input type="checkbox" role="switch" class="schalter" id="${id}" name="${esc(name)}" ${hinweis?`aria-describedby="${id}-h"`:''} ${an?'checked':''} ${attr}></div>`;
}
function infoKnopf(hilfe,label){return hilfe?`<button type="button" class="studio-info" data-hilfe="${esc(hilfe)}" data-hilfe-titel="${esc(label)}" aria-label="${esc(label)} erklären" title="Erklärung">i</button>`:'';}
function aufklapp(titel,inhalt,{offen=false,rechts='',klasse='',attr=''}={}){
 return `<details class="aufklapp ${klasse}" ${offen?'open':''} ${attr}><summary><span class="aufklapp-titel">${titel}</span>${rechts?`<span class="aufklapp-rechts">${rechts}</span>`:''}</summary><div class="aufklapp-inhalt">${inhalt}</div></details>`;
}
/* Speichern-Zeile: grau, solange nichts geändert ist; danach deutlich sichtbar. */
function speichern(text='Speichern',extra=''){
 return `<div class="speichern"><button class="primary" disabled>${esc(text)}</button>${extra}<span class="speichern-status" role="status"></span></div>`;
}
function formularBeobachten(form){
 if(!form||form.dataset.beobachtet)return;form.dataset.beobachtet='1';
 const row=form.querySelector('.speichern');if(!row)return;
 const button=row.querySelector('button.primary'),status=row.querySelector('.speichern-status');
 const read=()=>JSON.stringify([...form.elements].filter(e=>e.name&&e.type!=='search').map(e=>[e.name,e.type==='checkbox'||e.type==='radio'?e.checked:e.value]));
 let clean=read();
 const update=()=>{const changed=read()!==clean;form.classList.toggle('geaendert',changed);if(!form.dataset.gesperrt&&!form.dataset.laeuft)button.disabled=!changed;status.textContent=changed?'Noch nicht gespeichert':'';};
 // Sauber ist der Stand beim Absenden. Was jemand während des Speicherns noch tippt, bleibt ungespeichert.
 let sent=null;form.addEventListener('submit',()=>{sent=read();},true);
 form.formularGespeichert=()=>{clean=sent??read();sent=null;update();if(read()===clean)status.textContent='Gespeichert';};
 form.formularGeaendert=update;
 form.addEventListener('input',update);form.addEventListener('change',update);
 form.addEventListener('click',()=>setTimeout(update,0));
}
function ungespeichert(){return $$('form.geaendert',$('#content')).length>0;}
/* Leerer Zustand mit Figur: sagt, was hier stehen wird und was man als Nächstes tun kann. */
function leer(titel,text,{figurName='jarvis',pose='zeigen',knopf=''}={}){
 return `<div class="leer">${typeof figur==='function'?figur(figurName,pose):''}<div><h3>${esc(titel)}</h3><p>${esc(text)}</p>${knopf}</div></div>`;
}
function zeitpunkt(seconds){return new Date(seconds*1000).toLocaleString('de-AT',{day:'2-digit',month:'2-digit',hour:'2-digit',minute:'2-digit'});}
function vorZeit(seconds){
 const s=Math.max(0,Date.now()/1000-seconds);
 if(s<60)return 'gerade eben';if(s<3600)return `vor ${Math.floor(s/60)} Min.`;if(s<86400)return `vor ${Math.floor(s/3600)} Std.`;
 const d=Math.floor(s/86400);return d===1?'gestern':`vor ${d} Tagen`;
}
