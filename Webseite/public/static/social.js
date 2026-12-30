/* Social Media: alle Seiten für den Live-Chat-Bot auf Twitch und YouTube.
   Daten kommen aus /api/social/state. Nur solange eine Live-Seite offen und sichtbar ist,
   wird alle drei Sekunden /api/social/live gefragt. Getauscht wird nur, was sich geändert hat. */
(function(){
'use strict';
const PLATTFORM={twitch:'Twitch',youtube:'YouTube'};
const NAME={jarvis:'Jarvis',ultron:'Ultron'};
const STUFE={
 alle:{lang:'Alle im Chat',kurz:'',marke:'',probe:'Zuschauer'},
 stamm:{lang:'Stammgäste, Abos, VIPs und Moderatoren',kurz:'ab Stammgast',marke:'Stammgast',probe:'Stammgast'},
 abo:{lang:'Abos, VIPs und Moderatoren',kurz:'ab Abo',marke:'Abo',probe:'Abo'},
 vip:{lang:'VIPs und Moderatoren',kurz:'ab VIP',marke:'VIP',probe:'VIP'},
 mod:{lang:'Nur Moderatoren und du',kurz:'nur Moderatoren',marke:'Mod',probe:'Moderator'},
 besitzer:{lang:'Nur du selbst',kurz:'nur du',marke:'Kanal',probe:'Du selbst'}
};
const stufenWahl=(ohne=[])=>Object.keys(STUFE).filter(k=>!ohne.includes(k)).map(k=>[k,STUFE[k].lang]);
const ICON={
 verbinden:'<path d="M9 7V3m6 4V3M6 7h12v4a6 6 0 0 1-12 0zM12 17v4"/>',
 befehle:'<path d="M4 4h16v12H9l-5 4z"/><path d="M12 7.5V11m0 2.5h.01"/>',
 links:'<path d="M10 13.5a4 4 0 0 0 6 .5l3-3a4 4 0 0 0-5.7-5.7L12 6.6"/><path d="M14 10.5a4 4 0 0 0-6-.5l-3 3a4 4 0 0 0 5.7 5.7l1.3-1.3"/>',
 timer:'<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.5 2"/>',
 schutz:'<path d="m12 3 8 3v6c0 5-8 9-8 9s-8-4-8-9V6z"/><path d="M9 12h6"/>',
 stimme:'<path d="M4 10v4h4l7 4V6l-7 4zM18.5 9a4 4 0 0 1 0 6"/>',
 chat:'<path d="M3 4h13v9H8l-5 4z"/><path d="M19 9h2v11l-4-3h-5"/>',
 gewinn:'<path d="M5 11h14v10H5zM3.5 7h17v4h-17zM12 7v14M12 7S10 2.5 7.7 3.6 9 7 12 7zm0 0s2-4.5 4.3-3.4S15 7 12 7z"/>',
 probe:'<path d="M9 3h6m-5 0v6l-5 9a2 2 0 0 0 1.8 3h10.4a2 2 0 0 0 1.8-3l-5-9V3M8 15h8"/>',
 lupe:'<circle cx="11" cy="11" r="6.5"/><path d="m16 16 4.5 4.5"/>',
 plus:'<path d="M12 5v14M5 12h14"/>',
 haken:'<path d="m5 12.5 4.5 4.5L19 7.5"/>',
 mikro:'<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M6 11a6 6 0 0 0 12 0M12 17v4"/>',
 pfeil:'<path d="m7 10 5 5 5-5"/>',
 senden:'<path d="M4 12 20 5l-5 15-3.5-6z"/>'
};
const LOGO={
 twitch:'<path d="M11.571 4.714h1.715v5.143H11.57zm4.715 0H18v5.143h-1.714zM6 0 1.714 4.286v15.428h5.143V24l4.286-4.286h3.428L22.286 12V0zm14.571 11.143-3.428 3.428h-3.429l-3 3v-3H6.857V1.714h13.714z"/>',
 youtube:'<path fill-rule="evenodd" d="M3 4.5C5.5 3.7 18.5 3.7 21 4.5c1.8.6 2.5 3 2.5 7.5s-.7 6.9-2.5 7.5c-2.5.8-15.5.8-18 0C1.2 18.9.5 16.5.5 12S1.2 5.1 3 4.5zM9.7 8.4v7.2L16 12z"/>',
 tiktok:'<path d="M16.6 5.82A4.28 4.28 0 0 1 15.54 3h-3.09v12.4a2.59 2.59 0 1 1-1.83-2.48V9.76a5.69 5.69 0 1 0 4.92 5.64V9.01a7.35 7.35 0 0 0 4.3 1.38V7.3a4.29 4.29 0 0 1-3.24-1.48z"/>'
};
const logo=p=>LOGO[p]?`<svg class="s-logo s-logo-${esc(p)}" viewBox="0 0 24 24" fill="currentColor" role="img" aria-label="${esc(PLATTFORM[p]||'TikTok')}">${LOGO[p]}</svg>`:'';
const warten=ms=>new Promise(r=>setTimeout(r,ms));
const ruhig=()=>matchMedia('(prefers-reduced-motion:reduce)').matches||document.documentElement.dataset.reducedMotion==='true';
const zeigDich=(el,block='nearest')=>el?.scrollIntoView({block,behavior:ruhig()?'auto':'smooth'});

/* --- Daten ---------------------------------------------------------------- */
let S=null,versatz=0,lauf=0;
const jetzt=()=>Date.now()/1000+versatz;
const an=()=>!!S?.worker?.online;
const verbindung=slot=>S.connections.find(c=>c.slot===slot)||{slot,platform:slot.split(':')[0],role:slot.split(':')[1],status:'getrennt',details:{}};
const verbunden=p=>verbindung(p+':kanal').status==='verbunden';
const liveJetzt=()=>Object.entries(S.worker?.live||{}).filter(([,l])=>l?.live);
function merken(neu){S=neu;versatz=neu.time-Date.now()/1000;}
async function frisch(){const nr=lauf,neu=await api('/api/social/state');if(nr===lauf)merken(neu);}
/* Jede Seite lädt zuerst den ganzen Stand. Bis er da ist, bleibt das Alte stehen, damit nichts aufblitzt. */
function seite(zeichnen){
 return async()=>{
  const nr=++lauf,hier=page,gilt=()=>nr===lauf&&page===hier;
  const geduld=setTimeout(()=>{if(gilt())$('#content').innerHTML='<div class="panel laden">Einen Moment …</div>';},S?900:200);
  try{const neu=await api('/api/social/state');clearTimeout(geduld);if(!gilt())return;merken(neu);$('#content').onclick=null;zeichnen();}
  catch(e){
   clearTimeout(geduld);if(!gilt()||e.status===401)return;if(!e.status)console.error(e);
   $('#content').innerHTML=`<div class="panel">${leer('Das ließ sich gerade nicht laden.',e.status||e.message?.startsWith('D')?e.message:'Bitte versuch es gleich noch einmal.',{pose:'denken',knopf:'<button type="button" class="primary" id="s-nochmal">Noch einmal versuchen</button>'})}</div>`;
   $('#s-nochmal').onclick=()=>render();
  }
 };
}
let uhr=0,abruf=0,beiDaten=null,jedeSekunde=null,holt=false,runde=0,kennung='',fehlt=0;
function liveAus(){clearInterval(uhr);clearInterval(abruf);uhr=abruf=0;beiDaten=jedeSekunde=null;}
function liveAn(daten,sekunde){
 liveAus();beiDaten=daten;jedeSekunde=sekunde;runde=0;kennung=stempel();ticken();
 uhr=setInterval(ticken,1000);abruf=setInterval(holen,3000);
}
document.addEventListener('seite',liveAus);
document.addEventListener('visibilitychange',()=>{if(!document.hidden&&abruf)holen();});
/* Ändert sich hiervon etwas, steht auch Neues im Verlauf. Dann wird einmal alles geholt. */
function stempel(){return JSON.stringify([S.worker?.online,S.giveaway?.id,S.pauses.map(p=>p.id+p.status),S.connections.map(c=>c.slot+c.status),S.chat.filter(entfernt).length]);}
async function holen(){
 if(holt||document.hidden||!currentUser||$('#app').hidden||!S)return;
 holt=true;const hier=page,nr=lauf,gilt=()=>page===hier&&nr===lauf;
 try{
  // Ein paar alte Zeilen noch einmal mit, weil Nachrichten auch später gelöscht werden.
  const letzte=S.chat.at(-1)?.id||0,neu=await api('/api/social/live?after='+Math.max(0,letzte-40));
  if(!gilt())return;
  const zeilen=new Map(S.chat.map(c=>[c.id,c]));for(const c of neu.chat)zeilen.set(c.id,c);
  const chatzeilen=[...zeilen.values()].sort((a,b)=>a.id-b.id).slice(-200);
  merken({...S,...neu,chat:chatzeilen});
  if(kennung!==stempel()||++runde%10===0){kennung=stempel();const alles=await api('/api/social/state');if(!gilt())return;merken({...alles,chat:chatzeilen});}
  beiDaten?.();if(fehlt>2)toast('Die Verbindung ist wieder da.');fehlt=0;
 }catch(e){/* Der nächste Versuch kommt von selbst. */if(e.status!==401&&++fehlt===3&&gilt())toast('Gerade ist die Verbindung weg. Hier kommt erst wieder etwas Neues, wenn sie zurück ist.',true);}finally{holt=false;}
}
function ticken(){
 if(!S)return;
 for(const el of $$('[data-bis]')){const text=restText(Number(el.dataset.bis)-jetzt());if(el.textContent!==text)el.textContent=text;}
 jedeSekunde?.();
}
/* Tauscht einen Bereich nur aus, wenn er anders aussieht und dort gerade niemand etwas eintippt. */
function setze(ziel,html,sofort=false){
 const el=typeof ziel==='string'?$(ziel):ziel;if(!el||el.sInhalt===html)return false;
 const aktiv=document.activeElement,drin=el.contains(aktiv);
 if(!sofort&&($('form.geaendert',el)||(drin&&aktiv.matches('input:not([type=checkbox]):not([type=radio]),textarea,select'))))return false;
 el.sInhalt=html;el.innerHTML=html;
 for(const t of $$('[data-bis]',el))t.textContent=restText(Number(t.dataset.bis)-jetzt());
 if(drin&&aktiv.id)document.getElementById(aktiv.id)?.focus({preventScroll:true});
 return true;
}

/* --- Zeit und Text --------------------------------------------------------- */
function restText(s){
 s=Math.max(0,Math.round(s));
 if(s>=86400)return `${Math.floor(s/86400)} T. ${Math.floor(s%86400/3600)} Std.`;
 if(s>=3600)return `${Math.floor(s/3600)} Std. ${Math.floor(s%3600/60)} Min.`;
 return s>=60?`${Math.floor(s/60)}:${String(s%60).padStart(2,'0')} Min.`:`${s} Sek.`;
}
function dauerText(s){
 for(const [groesse,eins,viele] of [[86400,'Tag','Tage'],[3600,'Stunde','Stunden'],[60,'Minute','Minuten']])if(s>=groesse&&s%groesse===0)return `${s/groesse} ${s===groesse?eins:viele}`;
 return s>=60?`${Math.floor(s/60)} Min. ${s%60} Sek.`:`${s} Sekunde${s===1?'':'n'}`;
}
function seitText(start){const s=Math.max(0,jetzt()-start),h=Math.floor(s/3600),m=Math.floor(s%3600/60);return h?`${h} Std. ${m} Min.`:`${m} Min.`;}
const uhrzeit=s=>new Date(s*1000).toLocaleTimeString('de-AT',{hour:'2-digit',minute:'2-digit'});
const falten=t=>String(t||'').toLowerCase().replace(/ä/g,'ae').replace(/ö/g,'oe').replace(/ü/g,'ue').replace(/ß/g,'ss').normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/(.)\1+/g,'$1');
function abstand(a,b){
 let alt=[...Array(b.length+1).keys()];
 for(let i=1;i<=a.length;i++){const reihe=[i];for(let j=1;j<=b.length;j++)reihe[j]=Math.min(alt[j]+1,reihe[j-1]+1,alt[j-1]+(a[i-1]===b[j-1]?0:1));alt=reihe;}
 return alt[b.length];
}
/* Suche, die Tippfehler verzeiht. */
function passt(suche,...texte){
 const ganz=falten(texte.join(' ')),worte=ganz.split(/[^a-z0-9]+/).filter(Boolean);
 return falten(suche).split(/[^a-z0-9]+/).filter(Boolean).every(w=>ganz.includes(w)||w.length>3&&worte.some(x=>abstand(w,x)<=(w.length>6?2:1)||x.length>w.length&&abstand(w,x.slice(0,w.length))<=1));
}

/* --- Platzhalter ------------------------------------------------------------ */
const PLATZ={user:'Name',ziel:'Name dahinter',text:'Text dahinter',kanal:'Kanalname',titel:'Streamtitel',spiel:'Spiel',laufzeit:'Laufzeit',zuschauer:'Zuschauerzahl',anzahl:'Zähler',dauer:'Dauer',grund:'Grund',preis:'Preis',stichwort:'Stichwort',gewinner:'Gewinner',url:'Adresse'};
function platzName(roh){return roh.startsWith('link:')?`Link ${roh.slice(5)}`:roh.startsWith('zufall:')?'Zufallszahl':Object.hasOwn(PLATZ,roh)?PLATZ[roh]:roh;}
const KLAMMER=/\{([^{}]{1,40})\}/g;
const lesbar=text=>esc(text).replace(KLAMMER,(_,n)=>`<span class="s-platz">${platzName(n)}</span>`);
function beispielWerte(){
 const live=liveJetzt()[0]?.[1];
 return {user:'Lena',ziel:'Max',text:'Max',kanal:S.settings.kanalname||verbindung('twitch:kanal').account_name||'Dein Kanal',titel:live?.title||'Wir bauen eine Burg',spiel:live?.game||'Minecraft',laufzeit:'1 Std. 20 Min.',zuschauer:String(live?.viewers||42),anzahl:'7',
  dauer:'10 Minuten',grund:'Fremde Links',preis:'Ein Steam-Schlüssel',stichwort:'!mitmachen',gewinner:'@Lena',url:'https://twitch.tv/sora'};
}
/* Kopieren geht auch dort, wo der Browser die neue Zwischenablage sperrt, zum Beispiel ohne https. */
async function kopieren(text){
 try{if(window.isSecureContext&&navigator.clipboard){await navigator.clipboard.writeText(text);return true;}}catch(e){/* Dann der alte Weg. */}
 const t=document.createElement('textarea');t.value=text;t.readOnly=true;t.style.cssText='position:fixed;top:0;left:0;opacity:0;font-size:16px';document.body.append(t);t.select();t.setSelectionRange(0,text.length);
 let ok=false;try{ok=document.execCommand('copy');}catch(e){/* Dann eben nicht. */}t.remove();return ok;
}
/* Setzt Beispielwerte ein. Was der Bot nicht kennt, kommt in `fremd` zurück. */
function einsetzen(text,werte,erlaubt=null){
 const fremd=[];
 const html=esc(text).replace(KLAMMER,(ganz,n)=>{
  let wert=null;const zufall=n.match(/^zufall:\s*(\d+)\s*-\s*(\d+)\s*$/);
  if(n.startsWith('link:'))wert=S.links.find(l=>[l.name,...l.words].includes(n.slice(5).trim().toLowerCase()))?.url;
  else if(zufall)wert=String(Number(zufall[1])+Math.floor((Number(zufall[2])-Number(zufall[1]))*.6));
  else if((!erlaubt||erlaubt.includes(n))&&Object.hasOwn(werte,n))wert=werte[n];
  if(wert==null){fremd.push(ganz);return `<mark>${ganz}</mark>`;}
  return `<b>${esc(wert)}</b>`;
 });
 return {html,fremd};
}
function fremdText(fremd){return fremd.length?`<p class="s-warnung"><b>${fremd.join(', ')}</b> kennt der Bot nicht. Nimm am besten die Knöpfe unter dem Textfeld.</p>`:'';}
function einfuegen(feldEl,text){
 const a=feldEl.selectionStart??feldEl.value.length,b=feldEl.selectionEnd??a,vor=feldEl.value.slice(0,a),nach=feldEl.value.slice(b);
 const teil=(vor&&!/[\s@(„"/]$/.test(vor)?' ':'')+text+(nach&&!/^[\s.,!?:;)]/.test(nach)?' ':'');
 feldEl.value=vor+teil+nach;const ende=vor.length+teil.length;feldEl.focus();feldEl.setSelectionRange(ende,ende);feldEl.dispatchEvent(new Event('input',{bubbles:true}));
}
/* Knöpfe unter einem Textfeld. Ein Klick setzt die Stelle ein, an der der Cursor steht. */
function einfuegeKnoepfe(liste,mehr=[]){
 const knopf=([wert,name])=>`<button type="button" class="s-einf" data-einf="${esc(wert)}">${esc(name)}</button>`;
 return `<div class="s-einfuegen" role="group" aria-label="In den Text einfügen"><span>Einfügen:</span>${liste.map(knopf).join('')}${mehr.length?`<button type="button" class="s-einf s-einf-mehr" data-einf-mehr aria-expanded="false">Mehr</button><span class="s-einf-rest" hidden>${mehr.map(knopf).join('')}</span>`:''}</div>`;
}
document.addEventListener('click',e=>{
 const mehr=e.target.closest('[data-einf-mehr]');
 if(mehr){const rest=mehr.nextElementSibling;rest.hidden=!rest.hidden;mehr.setAttribute('aria-expanded',String(!rest.hidden));mehr.textContent=rest.hidden?'Mehr':'Weniger';return;}
 const knopf=e.target.closest('[data-einf]');if(!knopf)return;
 const ziel=$('textarea',knopf.closest('.s-text'));if(ziel&&!ziel.disabled)einfuegen(ziel,knopf.dataset.einf);
});

/* --- Kleine Bausteine -------------------------------------------------------- */
const kopfFehlt=new Set();
function kopf(persona){
 const p=persona==='ultron'?'ultron':'jarvis';
 return kopfFehlt.has(p)?`<span class="s-kopf s-kopf-${p} s-kopf-ersatz" aria-hidden="true">${NAME[p][0]}</span>`
  :`<img class="s-kopf s-kopf-${p}" src="/static/figuren/${p}-kopf.webp" width="96" height="96" alt="" aria-hidden="true" decoding="async" draggable="false">`;
}
document.addEventListener('error',e=>{
 const img=e.target;if(!(img instanceof HTMLImageElement)||!img.classList.contains('s-kopf'))return;
 const p=img.classList.contains('s-kopf-ultron')?'ultron':'jarvis';kopfFehlt.add(p);
 const ersatz=document.createElement('span');ersatz.className=img.className+' s-kopf-ersatz';ersatz.textContent=NAME[p][0];ersatz.setAttribute('aria-hidden','true');img.replaceWith(ersatz);
},true);
function initiale(name){let h=0;for(const c of String(name))h=(h*31+c.codePointAt(0))%360;return `<span class="s-kopf s-initiale" style="--h:${h}" aria-hidden="true">${esc([...String(name).replace(/^[@_]+/,'')][0]?.toUpperCase()||'?')}</span>`;}
function blase({persona='',von='',html}){
 return `<div class="s-blase ${persona?'s-bot':''}">${persona?kopf(persona):initiale(von)}<div><strong>${esc(persona?NAME[persona]:von)}</strong><p>${html}</p></div></div>`;
}
const knebel=(label,ist,attr='')=>`<input type="checkbox" role="switch" class="schalter" aria-label="${esc(label)}" ${ist?'checked':''} ${attr}>`;
function nurSchauen(darf){return darf?'':'<div class="help-box">Du kannst hier alles anschauen. Zum Ändern fehlt dir die Erlaubnis.</div>';}
function sperren(wurzel){for(const el of $$('input:not([type=search]),select,textarea,.s-einf,.s-chips button,.s-sprechen',wurzel))el.disabled=true;}
function botAus(text){return an()?'':`<div class="s-aus"><div class="hinweis">${figur('jarvis','denken')}<div><strong>Der Chat-Bot ist gerade aus.</strong><p>${esc(text)}</p></div></div></div>`;}
function werAntwortet(wert,frage='Wer antwortet?'){
 return `<fieldset class="s-gruppe s-wer"><legend>${esc(frage)}</legend><div>${Object.keys(NAME).map(p=>`<label class="s-wer-karte"><input type="radio" name="persona" value="${p}" ${(wert||'jarvis')===p?'checked':''}>${kopf(p)}<span>${NAME[p]}</span></label>`).join('')}</div></fieldset>`;
}
/* Auswahl als Knöpfe. Mit `eigen` gibt es zusätzlich ein Zahlenfeld für andere Werte. */
function wahl({name,label,optionen,wert,eigen=null,klasse=''}){
 const drin=optionen.some(([v])=>String(v)===String(wert));
 return `<fieldset class="s-gruppe s-wahl ${klasse}"><legend>${esc(label)}</legend><div>${optionen.map(([v,l])=>`<label><input type="radio" name="${name}" value="${esc(v)}" ${String(v)===String(wert)?'checked':''}><span>${esc(l)}</span></label>`).join('')}${eigen?`<label><input type="radio" name="${name}" value="eigen" ${drin?'':'checked'}><span>Andere</span></label><span class="s-wahl-eigen" ${drin?'hidden':''}><input type="number" name="${name}_eigen" min="${eigen.min}" max="${eigen.max}" value="${drin?'':esc(wert)}" inputmode="numeric" aria-label="${esc(label)} Eigener Wert"><span>${esc(eigen.einheit)}</span></span>`:''}</div></fieldset>`;
}
function wahlWert(form,name){const w=form.elements[name].value;return w==='eigen'?Number(form.elements[name+'_eigen'].value):Number(w);}
document.addEventListener('change',e=>{
 if(e.target.type!=='radio')return;const box=e.target.closest('.s-wahl'),eigen=box&&$('.s-wahl-eigen',box);if(!eigen)return;
 eigen.hidden=e.target.value!=='eigen';if(!eigen.hidden)$('input',eigen).focus();
});
function wo(liste){
 const beide=!liste?.length;
 return `<fieldset class="s-gruppe s-wahl"><legend>Wo soll das gelten?</legend><div>${Object.keys(PLATTFORM).map(p=>`<label><input type="checkbox" name="wo_${p}" ${beide||liste.includes(p)?'checked':''}><span>${logo(p)}${PLATTFORM[p]}</span></label>`).join('')}</div></fieldset>`;
}
function woWert(form){const liste=Object.keys(PLATTFORM).filter(p=>form.elements['wo_'+p].checked);if(!liste.length)throw Error('Bitte wähle mindestens Twitch oder YouTube aus.');return liste.length===2?[]:liste;}

/* Wörter als kleine Kärtchen zum Dazugeben und Wegnehmen. */
const PUTZEN={
 wort:t=>t.trim().toLowerCase(),
 name:t=>t.trim().replace(/^@+/,'').toLowerCase(),
 befehl:t=>befehlsName(t),
 seite:t=>t.trim().toLowerCase().replace(/^https?:\/\//,'').replace(/^www\./,'').split(/[/?#]/)[0]
};
const chip=w=>`<li><span>${esc(w)}</span><button type="button" data-chip-weg="${esc(w)}" aria-label="${esc(w)} wegnehmen">×</button></li>`;
function chips({name,label,werte,art='wort',platzhalter='',hinweis='',leerText='Noch nichts eingetragen.'}){
 const id=feldId(name);
 return `<div class="feld s-chips" data-art="${art}"><div class="feld-kopf"><label for="${id}">${esc(label)}</label></div><ul class="s-chips-liste" data-leer="${esc(leerText)}">${werte.map(chip).join('')}</ul><input type="hidden" name="${name}" value="${esc(JSON.stringify(werte))}"><div class="s-chips-neu"><input type="text" id="${id}" name="${name}_neu" placeholder="${esc(platzhalter)}" autocapitalize="none" autocomplete="off" enterkeyhint="done"><button type="button" class="quiet" data-chip-dazu>Dazu</button></div>${hinweis?`<small>${esc(hinweis)}</small>`:''}</div>`;
}
const chipsLesen=box=>JSON.parse($('input[type=hidden]',box).value);
function chipsStand(box,werte){$('input[type=hidden]',box).value=JSON.stringify(werte);$('.s-chips-liste',box).innerHTML=werte.map(chip).join('');box.dispatchEvent(new Event('change',{bubbles:true}));}
function chipsDazu(box){
 const eingabe=$('.s-chips-neu input',box),art=box.dataset.art,teile=eingabe.value.split(art==='wort'?/[,;\n]+/:/[\s,;]+/).map(PUTZEN[art]).filter(Boolean);
 eingabe.value='';if(teile.length)chipsStand(box,[...new Set([...chipsLesen(box),...teile])]);
}
/* Auch was noch im Eingabefeld steht, zählt mit. „Dazu“ vergisst man leicht. Das passiert, bevor sich die Speichern-Zeile den Stand merkt. */
document.addEventListener('submit',e=>{for(const neu of $$('.s-chips-neu',e.target))chipsDazu(neu.closest('.s-chips'));},true);
const chipsWert=(form,name)=>chipsLesen(form.elements[name].closest('.s-chips'));
/* Ist die Seite auf Handy und PC offen, kann die Liste inzwischen anders sein. Nur das eigene Dazugeben und Wegnehmen wird übertragen. */
let andersAlsHier=false;
function chipsMischen(form,name,vorher,frisch){
 const jetzt=chipsWert(form,name),liste=[...frisch.filter(w=>!vorher.includes(w)||jetzt.includes(w)),...jetzt.filter(w=>!vorher.includes(w)&&!frisch.includes(w))];
 if([...liste].sort().join('\n')!==[...jetzt].sort().join('\n'))andersAlsHier=true;
 return liste;
}
/* Kam von woanders etwas dazu, wird die Seite nach dem Speichern neu gezeichnet. */
function gemischtZeigen(){if(!andersAlsHier)return;andersAlsHier=false;setTimeout(()=>{if(!ungespeichert())render();},0);}
document.addEventListener('click',e=>{
 const weg=e.target.closest('[data-chip-weg]'),dazu=e.target.closest('[data-chip-dazu]'),box=(weg||dazu)?.closest('.s-chips');if(!box)return;
 if(dazu){chipsDazu(box);$('.s-chips-neu input',box).focus();}else chipsStand(box,chipsLesen(box).filter(w=>w!==weg.dataset.chipWeg));
});
document.addEventListener('keydown',e=>{if(e.key==='Enter'&&e.target.closest?.('.s-chips-neu')&&e.target.matches('input')){e.preventDefault();chipsDazu(e.target.closest('.s-chips'));}});

/* Sprechen statt tippen. Geht nur über https und wenn der Browser es kann. */
const Erkennung=window.isSecureContext&&(window.SpeechRecognition||window.webkitSpeechRecognition);
const NICHTS_GEHOERT='Ich habe nichts gehört. Versuch es noch einmal. Oder nimm das Mikrofon auf deiner Tastatur.';
let hoertZu=null;
function sprechknopf(){return Erkennung?`<button type="button" class="s-sprechen" data-sprechen aria-pressed="false" title="Sprechen statt tippen">${svgIcon(ICON.mikro)}<span>Sprechen</span></button>`:'';}
document.addEventListener('click',async e=>{
 const knopf=e.target.closest('[data-sprechen]');if(!knopf)return;
 if(hoertZu){hoertZu.stop();return;}
 // Derselbe Merker wie bei „Frag Jarvis“: Der Hinweis kommt nur ein einziges Mal.
 let bekannt=true;try{bekannt=localStorage.getItem('helfer-sprach-hinweis')==='1';}catch(err){/* Privater Modus */}
 if(!bekannt){
  if(!await ask('Sprechen statt tippen','Deine Stimme wird von Apple oder Google in Text verwandelt. Diese Webseite speichert keine Aufnahme.','Alles klar, los'))return;
  try{localStorage.setItem('helfer-sprach-hinweis','1');}catch(err){/* Privater Modus */}
 }
 if(knopf.isConnected)diktieren(knopf);
});
function diktieren(knopf){
 const ziel=$('textarea,input[type=text]',knopf.closest('.feld,.s-schreiben'));if(!ziel||ziel.disabled)return;
 const r=new Erkennung(),vorher=ziel.value.trim();let gehoert=false,gesagt=false,wache=0;hoertZu=r;
 r.lang='de-DE';r.interimResults=true;r.continuous=false;
 const zeigen=laeuft=>{knopf.classList.toggle('an',laeuft);knopf.setAttribute('aria-pressed',String(laeuft));$('span',knopf).textContent=laeuft?'Ich höre zu …':'Sprechen';};
 r.onresult=x=>{gehoert=true;const text=[...x.results].map(y=>y[0].transcript).join('').trim();ziel.value=(vorher?vorher+' ':'')+text;ziel.dispatchEvent(new Event('input',{bubbles:true}));};
 r.onerror=x=>{gesagt=true;if(/not-allowed/.test(x.error))toast('Das Mikrofon ist für diese Seite gesperrt. Erlaube es im Browser. Oder nimm das Mikrofon auf deiner Tastatur.',true);else if(x.error!=='aborted')toast(NICHTS_GEHOERT,true);};
 r.onend=()=>{clearTimeout(wache);hoertZu=null;zeigen(false);if(gehoert)ziel.focus();else if(!gesagt)toast(NICHTS_GEHOERT,true);};
 try{r.start();zeigen(true);wache=setTimeout(()=>{if(!gehoert)r.stop();},9000);}catch(err){hoertZu=null;zeigen(false);toast('Das Mikrofon geht gerade nicht.',true);}
}

/* Großes Textfeld mit Einfüge-Knöpfen, Mikrofon und Rechtschreib-Hilfe. */
function textfeld({name,label,wert,platzhalter='',maxlaenge=450,knoepfe=[],mehr=[]}){
 const id=feldId(name);
 return `<div class="feld s-text"><div class="feld-kopf"><label for="${id}">${esc(label)}</label>${sprechknopf()}</div><textarea id="${id}" name="${name}" rows="3" maxlength="${maxlaenge}" placeholder="${esc(platzhalter)}">${esc(wert)}</textarea><div data-warnung aria-live="polite"></div>${knoepfe.length||mehr.length?einfuegeKnoepfe(knoepfe,mehr):''}<div class="s-vorschlag" aria-live="polite"></div></div>`;
}
let kiDa=null;
async function kiPruefen(){kiDa??=api('/api/helper').then(r=>!!r.ki).catch(()=>false);const da=await kiDa;if(!da)setTimeout(()=>{kiDa=null;},60000);return da;}
/* Der Knopf erscheint nur, wenn die KI-Hilfe wirklich da ist. */
function rechtschreibung(form){
 if(!$('.speichern',form))return;
 kiPruefen().then(da=>{
  if(!da||!form.isConnected||$('[data-pruefen]',form))return;
  $('.s-text textarea',form).insertAdjacentHTML('afterend','<button type="button" class="quiet s-pruefen" data-pruefen>Rechtschreibung prüfen</button>');
  $('[data-pruefen]',form).onclick=async e=>{
   const knopf=e.currentTarget,feldEl=$('.s-text textarea',form),box=$('.s-vorschlag',form),text=feldEl.value.trim();
   if(!text){feldEl.focus();return;}
   buttonBusy(knopf,true);box.innerHTML='<p class="muted">Ich schaue drüber …</p>';
   try{
    const klammern=t=>(t.match(KLAMMER)||[]).sort().join(),r=await post('/api/helper/verbessern',{text});
    if(!r.text||r.text===text||klammern(r.text)!==klammern(text)){box.innerHTML='<p class="muted">Passt so. Ich habe nichts gefunden.</p>';return;}
    box.innerHTML=`<div class="s-vorschlag-karte"><p>${lesbar(r.text)}</p><div class="button-row"><button type="button" class="primary" data-ja>So übernehmen</button><button type="button" class="quiet" data-nein>Meinen Text behalten</button></div></div>`;
    $('[data-ja]',box).onclick=()=>{feldEl.value=r.text;box.innerHTML='';feldEl.dispatchEvent(new Event('input',{bubbles:true}));};
    $('[data-nein]',box).onclick=()=>{box.innerHTML='';};
   }catch(err){box.innerHTML='';toast(err.message,true);}finally{buttonBusy(knopf,false);}
  };
 });
}

/* --- Aufträge ----------------------------------------------------------------- */
async function ergebnis(id){
 for(let i=0;i<50;i++){
  await warten(i<8?350:1000);const j=await api('/api/social/actions/'+id);
  if(j.status==='done')return j.result?.text||'Erledigt.';
  if(j.status==='error')throw Error(j.result?.text||'Das hat nicht geklappt.');
 }
 throw Error('Das dauert länger als sonst. Schau bitte gleich noch einmal nach.');
}
/* Gibt true zurück, wenn es geklappt hat. */
async function auftrag(kind,payload,knopf,fehler=text=>toast(text,true)){
 if(knopf)knopf.dataset.mkClicked=String(Date.now());buttonBusy(knopf,true);
 try{const {id}=await post('/api/social/actions',{kind,payload,confirm:true});toast(await ergebnis(id));await holen();return true;}
 catch(e){fehler(e.message);return false;}
 finally{if(knopf?.isConnected)buttonBusy(knopf,false);}
}
async function einstellen(patch){const r=await api('/api/social/settings',{method:'PATCH',body:JSON.stringify(patch)});S.settings=r.settings;return r.settings;}
/* Schalter gelten sofort. Klappt es nicht, springen sie zurück. */
function schalterBinden(el,tun,text){
 el?.addEventListener('change',async()=>{const ist=el.checked;el.disabled=true;try{await tun(ist);toast(text(ist));}catch(e){el.checked=!ist;toast(e.message,true);}finally{el.disabled=false;}});
}

/* --- Liste, deren Zeilen sich aufklappen ---------------------------------------- */
function zeile({id,titel,neben='',text='',bild='',marke='',schalter='',aus=false}){
 return `<li class="s-zeile ${aus?'aus':''} ${bild?'':'ohne-bild'}" data-id="${esc(id)}"><div class="s-zeile-kopf"><button type="button" class="s-zeile-knopf" aria-expanded="false">${bild}<span class="s-zeile-titel"><strong>${titel}</strong>${neben?`<small>${neben}</small>`:''}</span><span class="s-zeile-text">${text}</span>${marke?`<span class="s-marke">${marke}</span>`:''}<span class="s-pfeil">${svgIcon(ICON.pfeil)}</span></button>${schalter}</div><div class="s-zeile-inhalt" hidden></div></li>`;
}
function klappliste(ul,fuellen){
 let offen=null;
 async function zu(){
  if(!offen)return true;
  if($('form.geaendert',offen)&&!await darfWeg())return false;
  const innen=$('.s-zeile-inhalt',offen);innen.innerHTML='';innen.hidden=true;$('.s-zeile-knopf',offen).setAttribute('aria-expanded','false');offen.classList.remove('offen');offen=null;return true;
 }
 async function auf(li){
  if(li===offen){await zu();return;}
  const vorher=li.getBoundingClientRect().top;if(!await zu()||!li.isConnected)return;
  const innen=$('.s-zeile-inhalt',li);innen.hidden=false;fuellen(innen,li.dataset.id);
  $('.s-zeile-knopf',li).setAttribute('aria-expanded','true');li.classList.add('offen');offen=li;
  // Die Zeile bleibt unter dem Finger, auch wenn darüber etwas zugeklappt ist.
  const verschoben=li.getBoundingClientRect().top-vorher;if(Math.abs(verschoben)>1)scrollBy({top:verschoben,behavior:'instant'});
 }
 ul.addEventListener('click',e=>{const knopf=e.target.closest('.s-zeile-knopf');if(knopf)auf(knopf.closest('.s-zeile'));});
 return {zu,auf,vergessen(){offen=null;}};
}
/* Gemeinsame Seite für Befehle, Links und automatische Nachrichten. */
function eintraege(k){
 const darf=can('social.edit'),ul=$('#s-liste'),neuPlatz=$('#s-neu-platz'),suche=$('#s-suche');
 const finde=id=>S[k.art].find(x=>x.id===id);
 const klapp=klappliste(ul,(innen,id)=>formular(innen,finde(id)));
 function zeichnen(blinken=''){
  const wort=suche?.value.trim()||'',liste=S[k.art].filter(x=>!wort||passt(wort,...k.suche(x)));klapp.vergessen();
  ul.innerHTML=liste.map(x=>zeile({...k.zeile(x),id:x.id,aus:x.enabled===false,schalter:'enabled' in x?knebel(`${k.name(x)} ein oder aus`,x.enabled,`data-an ${darf?'':'disabled'}`):''})).join('');ul.hidden=!liste.length;
  $('#s-leer').innerHTML=liste.length?'':wort?`<div class="leer"><div><h3>Nichts gefunden</h3><p>Zu „${esc(wort)}“ gibt es noch nichts.</p>${darf&&k.ausSuche&&k.ausSuche(wort)?`<button type="button" class="primary" id="s-aus-suche">${esc(k.ausSuche(wort))}</button>`:''}</div></div>`:k.leer(darf);
  const neu=$('#s-aus-suche'),erster=$('[data-neu]',$('#s-leer'));if(neu)neu.onclick=()=>neuAuf(k.vorlage(wort));if(erster)erster.onclick=()=>neuAuf();
  if(blinken){const li=$$('.s-zeile',ul).find(x=>x.dataset.id===blinken);li?.classList.add('frisch');zeigDich(li);}
 }
 function formular(platz,x){
  const neu=!x.id;platz.innerHTML=k.formular(x);const form=$('form',platz),zeigen=()=>k.vorschau(form);zeigen();
  if(!darf){sperren(platz);return;}
  // Ein Name ist immer ein Wort ohne Zeichen davor. Das soll man schon vor dem Speichern sehen.
  if(k.wortName)form.elements.name.addEventListener('change',e=>{e.target.value=befehlsName(e.target.value);});
  form.addEventListener('input',zeigen);form.addEventListener('change',zeigen);
  bindForm(form,async(f,knopf)=>{
   const daten=k.lesen(f,x);buttonBusy(knopf,true);
   try{
    const r=await api(`/api/social/${k.art}${neu?'':'/'+x.id}`,{method:neu?'POST':'PATCH',body:JSON.stringify(daten)});
    await frisch();form.classList.remove('geaendert');if(neu)neuPlatz.innerHTML='';if(suche&&suche.value&&!passt(suche.value,...k.suche(r.item)))suche.value='';
    toast(`${k.name(r.item)} ist gespeichert.`);zeichnen(r.item.id);
   }catch(e){if(/^Den Namen gibt es/.test(e.message)){const n=f.elements.name;zeigDich(n,'center');n.focus({preventScroll:true});}throw e;
   }finally{buttonBusy(knopf,false);}
  });
  if(k.sprache)rechtschreibung(form);
  const weg=$('[data-loeschen]',form),ab=$('[data-abbrechen]',form);
  if(weg)weg.onclick=async()=>{
   if(!await ask(`${k.name(x)} löschen?`,k.loeschText,'Löschen'))return;
   try{await api(`/api/social/${k.art}/${x.id}`,{method:'DELETE'});await frisch();form.classList.remove('geaendert');toast(`${k.name(x)} ist gelöscht.`);zeichnen();}catch(e){toast(e.message,true);}
  };
  if(ab)ab.onclick=async()=>{if(await darfWeg()){neuPlatz.innerHTML='';$('#s-neu')?.focus();}};
 }
 async function neuAuf(vorlage={}){
  if($('form',neuPlatz)&&!$('form.geaendert',neuPlatz))neuPlatz.innerHTML='';
  if($('form',neuPlatz)){$('input,textarea',neuPlatz).focus();return;}
  if(!await klapp.zu())return;
  neuPlatz.innerHTML=`<section class="panel s-neu"><h2>${esc(k.neuTitel)}</h2><div></div></section>`;formular($('div',neuPlatz),vorlage);
  zeigDich(neuPlatz);$(vorlage.name?'textarea':'input,textarea',neuPlatz).focus({preventScroll:true});
 }
 ul.addEventListener('change',async e=>{
  const el=e.target.closest('[data-an]');if(!el)return;const li=el.closest('.s-zeile'),x=finde(li.dataset.id),ist=el.checked;el.disabled=true;
  try{const r=await api(`/api/social/${k.art}/${x.id}`,{method:'PATCH',body:JSON.stringify({enabled:ist})});Object.assign(x,r.item);li.classList.toggle('aus',!ist);toast(`${k.name(x)} ist ${ist?'an':'aus'}.`);}
  catch(err){el.checked=!ist;toast(err.message,true);}finally{el.disabled=false;}
 });
 if(suche)suche.oninput=()=>{if(!$('form.geaendert',ul))zeichnen();};
 const neuKnopf=$('#s-neu');if(neuKnopf)neuKnopf.onclick=()=>neuAuf();
 zeichnen();
}
function listenKopf({darf,suche='',neu}){
 return `<div class="s-leiste">${suche?`<div class="s-suche">${svgIcon(ICON.lupe)}<input type="search" id="s-suche" placeholder="${esc(suche)}" aria-label="${esc(suche)}" autocomplete="off"></div>`:''}${darf?`<button type="button" class="primary" id="s-neu">${svgIcon(ICON.plus)}${esc(neu)}</button>`:''}</div><div id="s-neu-platz"></div>`;
}
const listenPanel='<section class="panel s-listenfeld"><ul class="s-liste" id="s-liste"></ul><div id="s-leer"></div></section>';
const VORSCHAU_TITEL='So sieht es im Chat aus';
function listenFuss(x,text){return can('social.edit')?speichern(text,x.id?'<button type="button" class="quiet s-weg" data-loeschen>Löschen</button>':'<button type="button" class="quiet" data-abbrechen>Abbrechen</button>'):'';}

/* --- Übersicht ------------------------------------------------------------------- */
function lage(){
 const live=liveJetzt();
 if(!an())return {titel:'Der Chat-Bot ist gerade aus.',text:'Einstellen kannst du trotzdem alles. Es gilt, sobald er wieder läuft.',posen:['denken','denken']};
 if(!S.settings.aktiv)return {titel:'Jarvis und Ultron sind ausgeschaltet.',text:'Ganz unten kannst du sie wieder einschalten.',posen:['denken','stopp']};
 if(live.length)return {titel:`Du bist live auf ${live.map(([p])=>PLATTFORM[p]).join(' und ')}`,text:'',live,posen:['froh','hallo']};
 if(!Object.keys(PLATTFORM).some(verbunden))return {titel:'Dein Kanal ist nicht verbunden.',text:'Verbinde ihn neu. Dann lesen Jarvis und Ultron wieder mit.',posen:['zeigen','denken']};
 return {titel:'Jarvis und Ultron sind bereit.',text:'Sobald du streamst, passen sie auf deinen Chat auf.',posen:['hallo','hallo']};
}
function lageHtml(){
 const l=lage();
 return `<div class="s-lage-text"><h2>${esc(l.titel)}</h2>${l.text?`<p>${esc(l.text)}</p>`:''}${(l.live||[]).map(([p,i])=>`<div class="s-live"><p class="s-live-titel">${logo(p)}<span>${esc(i.title||'Ohne Titel')}</span></p><ul><li><b>${number(i.viewers)}</b> Zuschauer</li>${i.started?`<li>seit <b data-seit="${i.started}">${seitText(i.started)}</b></li>`:''}${i.game?`<li>${esc(i.game)}</li>`:''}</ul></div>`).join('')}</div><div class="home-figuren">${figur('jarvis',l.posen[0])}${figur('ultron',l.posen[1])}</div>`;
}
function standZeilen(){
 const zeilen=[statusZeile({name:'Live-Chat-Bot',an:an(),text:an()?'Läuft.':S.worker?.updated?`Ist aus. Zuletzt aktiv ${vorZeit(S.worker.updated).replace(/\.$/,'')}.`:'War noch nie an.'})];
 for(const p of Object.keys(PLATTFORM)){
  const c=verbindung(p+':kanal'),live=S.worker?.live?.[p]?.live;
  const hakt=c.status==='verbunden'&&c.message;
  const text=hakt?c.message:c.status==='verbunden'?(live?`Live als ${c.account_name}.`:`Verbunden mit ${c.account_name}.`):c.status==='wartet'?'Wartet noch auf deine Bestätigung.':c.status==='fehler'?c.message||'Da stimmt etwas nicht.':'Noch nicht verbunden.';
  zeilen.push(statusZeile({name:PLATTFORM[p],an:hakt?null:c.status==='verbunden'?true:c.status==='fehler'?false:null,text,ziel:'social-verbinden',knopf:{verbunden:'Ansehen',fehler:'Beheben',wartet:'Weiter'}[c.status]||'Verbinden'}).replace('<a ',`<a data-karte="${p}" `));
 }
 return zeilen.join('');
}
function verlaufHtml(liste){
 return liste.map(l=>`<li class="s-ereignis">${l.persona?kopf(l.persona):'<span class="s-kopf" aria-hidden="true"></span>'}<div><p>${esc(l.text)}</p><small title="${esc(zeitpunkt(l.created))}">${esc(vorZeit(l.created-versatz))}</small></div></li>`).join('');
}
function schritteHtml(){
 let probiert=false;try{probiert=localStorage.getItem('social-probiert')==='1';}catch(e){/* Privater Modus */}
 const hatApp=Object.values(S.apps||{}).some(a=>a.client_id),wartet=S.connections.some(c=>c.status==='wartet');
 const schritte=[
  {t:'Ausprobieren',x:'Schreib mit Jarvis und Ultron. Dafür brauchst du noch nichts.',z:'social-probe',k:'Ausprobieren',f:probiert},
  {t:'Freigeben',x:'Hol dir bei Twitch oder YouTube die Erlaubnis. Wir zeigen dir jeden Klick.',z:'freigaben',k:'Schritte zeigen',f:hatApp},
  {t:'Verbinden',x:'Bestätige einmal einen Code. Das geht schnell.',z:'social-verbinden',k:wartet?'Weitermachen':'Verbinden',f:false},
  {t:'Fertig',x:'Geh live. Jarvis und Ultron sind dann schon im Chat.',f:false}
 ];
 const dran=schritte.findIndex(s=>!s.f);
 return `<div class="s-start-figuren">${figur('jarvis','zeigen','Jarvis zeigt auf die Schritte')}${figur('ultron','hallo','Ultron winkt')}</div><div class="s-start-text"><h2>So geht es los</h2><ol class="s-schritte">${schritte.map((s,i)=>`<li class="${s.f?'fertig':i===dran?'dran':''}"><span class="s-nummer">${s.f?svgIcon(ICON.haken):i+1}</span><div><strong>${esc(s.t)}</strong><p>${esc(s.x)}</p></div>${s.z&&pageAllowed(s.z)?`<a class="knopf ${i===dran?'primary':''}" href="#${s.z}">${esc(s.k)}</a>`:''}</li>`).join('')}</ol></div>`;
}
function uebersicht(){
 const amAnfang=()=>S.connections.every(c=>c.status==='getrennt'||c.status==='wartet'),anfang=amAnfang();
 const wege=[['social-probe','Ausprobieren','Schreib mit den beiden, ohne live zu sein.'],['social-gewinnspiel','Gewinnspiel starten','Preis eintragen und los.'],['social-befehle','Befehl anlegen','Zum Beispiel !discord.'],['social-links','Links eintragen','Jarvis schickt sie, wenn du es sagst.']].filter(([z])=>pageAllowed(z));
 $('#content').innerHTML=`${anfang?'<section class="s-start" id="s-start"></section>':'<section class="home-kopf s-lage" id="s-lage"></section>'}
 <div class="grid-2"><section class="panel"><h2>So steht es gerade</h2><ul class="status-liste" id="s-stand"></ul></section>
 <section class="panel"><h2>Zuletzt passiert</h2><div id="s-zuletzt"></div></section></div>
 <h2>Schnell erledigt</h2><div class="wege wege-breit">${wege.map(([z,t,x])=>`<a class="weg" href="#${z}"><span class="icon">${studioIcon(z)}</span><span><strong>${esc(t)}</strong><small>${esc(x)}</small></span></a>`).join('')}</div>
 <section class="panel s-aktiv">${schalter({name:'aktiv',label:'Jarvis und Ultron sind im Chat aktiv',an:S.settings.aktiv,hinweis:'Schaltest du das aus, antworten sie nicht mehr und löschen auch nichts.',attr:can('social.edit')?'':'disabled'})}</section>`;
 const zeichnen=()=>{
  if(anfang!==amAnfang()){render();return;}
  if(anfang)setze('#s-start',schritteHtml());else setze('#s-lage',lageHtml());setze('#s-stand',standZeilen());
  setze('#s-zuletzt',S.log.length?`<ol class="s-verlauf">${verlaufHtml(S.log.slice(0,4))}</ol><a class="knopf quiet" href="#social-chat">Chat und Verlauf öffnen</a>`:leer('Noch ist nichts passiert.','Hier siehst du später, was Jarvis und Ultron im Chat gemacht haben.',{figurName:'ultron',pose:'denken'}));
 };
 zeichnen();schalterBinden($('#content input[name=aktiv]'),async ist=>{await einstellen({aktiv:ist});zeichnen();},ist=>ist?'Jarvis und Ultron sind wieder dabei.':'Jarvis und Ultron sind jetzt still.');
 liveAn(zeichnen,()=>{for(const el of $$('[data-seit]')){const t=seitText(Number(el.dataset.seit));if(el.textContent!==t)el.textContent=t;}});
}

/* --- Verbinden --------------------------------------------------------------------- */
const HOLT=new Set(),FRISCH=new Set();
/* Knöpfe auf anderen Seiten sagen mit data-karte="youtube", welche Karte gleich zu sehen sein soll. */
let zielKarte='';
document.addEventListener('click',e=>{zielKarte=e.target.closest('a[data-karte]')?.dataset.karte||'';},true);
const anleitung=(text,ziel='')=>pageAllowed('freigaben')?`<a class="knopf quiet" href="#freigaben" ${ziel?`data-freigabe="${ziel}"`:''}>${esc(text)}</a>`:'';
function codeHtml(c){
 const d=c.details||{},p=c.platform,tippen=!d.verification_url_complete,adresse=d.verification_url_complete||d.verification_url||'',ziel=/^https:\/\//.test(adresse)?adresse:'',kurz=(d.verification_url||'').replace(/^https?:\/\/(www\.)?/,'').split('?')[0];
 const ab=`<button type="button" class="textknopf" data-trennen="${c.slot}" data-still>Abbrechen</button>`;
 if(!d.user_code||d.expires&&d.expires<=jetzt())return `<div class="s-code"><p><strong>Der Code ist abgelaufen.</strong> Das macht nichts. Hol dir einfach einen neuen.</p><div class="button-row"><button type="button" class="primary" data-verbinden="${c.slot}">Neuen Code holen</button>${ab}</div></div>`;
 const konto=c.role==='kanal'?`Melde dich dort mit <b>deinem</b> Konto an.`:`Melde dich dort mit dem Konto an, das <b>${NAME[c.role]}</b> gehören soll. Am besten in einem privaten Fenster.`;
 return `<div class="s-code"><p class="s-code-oben">Dein Code für ${PLATTFORM[p]}</p><output class="s-code-gross ${d.user_code.length>10?'lang':''}" aria-label="Code: ${esc([...d.user_code].join(' '))}">${esc(d.user_code)}</output>
 <div class="s-code-knoepfe ${tippen?'s-erst-kopieren':''}"><button type="button" class="quiet" data-kopieren="${esc(d.user_code)}" id="kopie-${c.role}-${p}">Code kopieren</button>${ziel?`<a class="knopf primary" href="${esc(ziel)}" target="_blank" rel="noopener noreferrer">${PLATTFORM[p]} öffnen</a>`:''}</div>
 <ol class="s-kurzschritte"><li>${tippen?`Drück auf „Code kopieren“ und dann auf „${PLATTFORM[p]} öffnen“.`:`Drück auf „${PLATTFORM[p]} öffnen“.`} ${konto}</li><li>${tippen?'Füg den Code dort ein.':'Schau, ob dort derselbe Code steht.'}</li><li>Bestätige, dass Jarvis und Ultron in deinen Chat dürfen.</li></ol>
 <p class="s-code-fuss"><span class="s-warte" aria-hidden="true"></span><span>Diese Seite merkt von selbst, wenn du fertig bist. Der Code gilt noch <b data-bis="${d.expires||0}"></b></span></p>
 <div class="s-code-ende">${kurz?`<span class="small muted">Auf einem anderen Gerät: ${esc(kurz)}</span>`:''}${ab}</div></div>`;
}
/* Der große Teil einer Karte: was mit einem Konto gerade los ist und was als Nächstes zu tun ist. */
function kontoHtml(slot,bereit){
 const c=verbindung(slot),p=c.platform,haupt=c.role==='kanal',darf=can('social.connect'),neu=FRISCH.has(slot);
 if(HOLT.has(slot))return '<div class="s-code"><p class="s-code-fuss"><span class="s-warte" aria-hidden="true"></span><span>Einen Moment. Der Code wird geholt …</span></p></div>';
 if(c.status==='wartet'&&darf)return codeHtml(c);
 if(c.status==='verbunden')return `<div class="s-verbunden ${neu?'neu':''}">${neu?figur('jarvis','froh'):`<span class="s-ok">${svgIcon(ICON.haken)}</span>`}<div><strong>Verbunden als ${esc(c.account_name)}</strong><span>${haupt?'Jarvis und Ultron sind dabei, sobald du live bist.':`${NAME[c.role]} schreibt mit eigenem Namen.`}</span></div>${darf?`<button type="button" class="quiet" data-trennen="${slot}">Trennen</button>`:''}</div>${c.message?`<p class="s-warnung">${esc(c.message)}</p>`:''}`;
 const fehler=c.status==='fehler'?`<div class="s-fehler"><strong>Da hat etwas nicht geklappt.</strong><p>${esc(c.message||'Bitte verbinde das Konto noch einmal.')}</p></div>`:c.message?`<p class="s-warnung">${esc(c.message)}</p>`:'';
 if(!darf)return fehler||'<p class="muted">Das darf nur, wer Konten verbinden darf.</p>';
 const text=c.status==='fehler'?'Noch einmal verbinden':haupt?`Mit ${PLATTFORM[p]} verbinden`:`Konto für ${NAME[c.role]} verbinden`;
 return `${fehler}<button type="button" class="${haupt?'primary s-gross':'quiet'}" data-verbinden="${slot}" id="verb-${c.role}-${p}" ${bereit&&an()?'':'disabled'}>${haupt?logo(p):''}${text}</button>${!haupt?'':!bereit?'<p class="small muted">Das geht, sobald oben alles eingetragen ist.</p>':!an()?'<p class="small muted">Der Chat-Bot ist gerade aus. Sobald er läuft, klappt das hier.</p>':''}`;
}
const appBereit=p=>{const a=S.apps?.[p];return !!a?.client_id&&(p!=='youtube'||a.has_secret);};
function datenForm(p){
 const a=S.apps?.[p]||{client_id:'',has_secret:false},twitch=p==='twitch';
 const kennung=feld({name:'client_id',label:'Client-ID',wert:a.client_id,platzhalter:twitch?'gp7x2nuuoqcxypju8c5 …':'… .apps.googleusercontent.com',attr:'required autocomplete="off" autocapitalize="none" spellcheck="false" maxlength="200"',hinweis:twitch?'Eine lange Reihe aus Buchstaben und Zahlen. Twitch zeigt sie dir bei deiner App unter „Manage“ (Verwalten).':'Google zeigt sie dir, wenn du den Zugang angelegt hast.'});
 const geheim=twitch?'':feld({name:'client_secret',label:'Clientschlüssel',typ:'password',wert:'',platzhalter:a.has_secret?'Ist gespeichert':'GOCSPX …',attr:`${a.has_secret?'':'required'} autocomplete="new-password" maxlength="200"`,hinweis:a.has_secret?'Lass das Feld leer, wenn er gleich bleibt.':'Steht bei Google gleich neben der Client-ID, manchmal als „Client secret“. Hier wird er nie wieder angezeigt.'});
 return `<form data-app="${p}">${kennung}${geheim}${speichern('Eintragen',a.client_id?'':anleitung('Wo finde ich das?',p))}</form>`;
}
function plattformKarte(p){
 const darf=can('social.connect'),twitch=p==='twitch',benutzt=Object.keys(NAME).some(r=>verbindung(`${p}:${r}`).status!=='getrennt');
 const erklaert=twitch?'<p>Das brauchst du nicht unbedingt. Ohne eigene Konten schreibt alles dein Kanal, und davor steht „Jarvis:“ oder „Ultron:“.</p><p>Sollen sie mit eigenem Namen schreiben? Dann leg bei Twitch für jeden ein Konto an und verbinde es hier.</p>':'<p>Bei YouTube empfehlen wir nur deinen eigenen Kanal. Vor den Nachrichten steht dann „Jarvis:“ oder „Ultron:“.</p><p>Eigene Konten gehen auch, machen aber mehr Arbeit.</p>';
 return `<section class="panel s-platt" data-platt="${p}"><div class="s-platt-kopf"><span class="s-kachel s-kachel-${p}">${logo(p)}</span><div><h2>${PLATTFORM[p]}</h2><p data-satz></p></div></div>
 ${darf?'<div data-daten></div>':''}<div data-konto="kanal"></div>${darf?`<div class="s-platt-mehr"><div data-daten-klein></div>${aufklapp('Eigene Namen für Jarvis und Ultron im Chat',`${erklaert}${Object.keys(NAME).map(r=>`<div class="s-bot-konto">${kopf(r)}<div data-konto="${r}"></div></div>`).join('')}${twitch?'<p class="small muted">Mach beide danach zu Moderatoren. Schreib dazu in deinen Chat /mod und dahinter den Namen vom Konto.</p>':''}`,{offen:twitch&&benutzt,rechts:twitch?'freiwillig':'nicht nötig'})}</div>`:''}</section>`;
}
function verbinden(){
 const zuletzt=Object.fromEntries(S.connections.map(c=>[c.slot,c.status])),darf=can('social.connect');FRISCH.clear();
 $('#content').innerHTML=`${botAus('Eintragen kannst du alles schon. Zum Verbinden muss er laufen.')}${darf&&!Object.keys(PLATTFORM).some(verbunden)?`<div class="s-vorher">${figur('jarvis','zeigen')}<div><strong>Zum ersten Mal hier?</strong><p>Twitch und YouTube wollen vorher eine Freigabe von dir. Wir zeigen dir jeden Klick.</p></div>${anleitung('Freigaben Schritt für Schritt')}</div>`:''}
 <div class="grid-2 s-platt-paar">${plattformKarte('twitch')}${plattformKarte('youtube')}</div>
 <section class="panel s-platt s-tiktok"><div class="s-platt-kopf"><span class="s-kachel s-kachel-tiktok">${logo('tiktok')}</span><div><h2>TikTok</h2><p>Geht leider nicht.</p></div></div><p>TikTok lässt keine fremden Bots in den Live-Chat. Dafür hat es einen eigenen Schutz gegen Spam und böse Wörter, den du am Handy einstellst.</p>${anleitung('TikTok-Schutz einstellen','tiktok')}</section>`;
 function daten(p,karte){
  const gross=$('[data-daten]',karte),klein=$('[data-daten-klein]',karte),stand=JSON.stringify(S.apps?.[p]);if(!gross||karte.dataset.stand===stand||$('form[data-app].geaendert',karte))return;
  karte.dataset.stand=stand;const fertig=appBereit(p);gross.innerHTML=fertig?'':datenForm(p);klein.innerHTML=fertig?aufklapp('Zugangsdaten',datenForm(p),{rechts:'eingetragen',offen:verbindung(p+':kanal').status==='fehler'}):'';
  bindForm($('form[data-app]',karte),async(f,knopf)=>{
   buttonBusy(knopf,true);
   try{
    const eingabe={client_id:f.elements.client_id.value.trim()},geheim=f.elements.client_secret?.value.trim();if(geheim)eingabe.client_secret=geheim;
    S.apps={...S.apps,[p]:await api('/api/social/apps/'+p,{method:'PUT',body:JSON.stringify(eingabe)})};f.classList.remove('geaendert');karte.dataset.stand='';toast('Eingetragen. Jetzt kannst du dich verbinden.');
    setTimeout(()=>{zeichnen();document.getElementById(`verb-kanal-${p}`)?.focus();},0);
   }finally{buttonBusy(knopf,false);}
  });
 }
 function zeichnen(){
  if(page!=='social-verbinden')return;
  for(const c of S.connections){if(c.status==='verbunden'&&zuletzt[c.slot]==='wartet'){FRISCH.add(c.slot);toast(`Verbunden als ${c.account_name}.`);const karte=$(`[data-platt=${c.platform}]`);setTimeout(()=>zeigDich(karte),0);}zuletzt[c.slot]=c.status;}
  for(const p of Object.keys(PLATTFORM)){
   const karte=$(`[data-platt=${p}]`),c=verbindung(p+':kanal'),satz={verbunden:'Alles eingerichtet.',wartet:'Fast geschafft.',fehler:'Braucht kurz deine Hilfe.'}[c.status]||(appBereit(p)?'Bereit zum Verbinden.':'Noch nicht verbunden.');
   if($('[data-satz]',karte).textContent!==satz)$('[data-satz]',karte).textContent=satz;
   daten(p,karte);for(const platz of $$('[data-konto]',karte))setze(platz,kontoHtml(`${p}:${platz.dataset.konto}`,appBereit(p)));
  }
 }
 async function holeCode(slot){
  const vorher=verbindung(slot).updated;HOLT.add(slot);FRISCH.delete(slot);zeichnen();
  try{
   const {id}=await post('/api/social/connect',{slot});
   for(let i=0;;i++){
    await warten(700);if(page!=='social-verbinden')return;await holen();const c=verbindung(slot);if(c.updated>vorher&&c.status!=='getrennt')break;
    const j=await api('/api/social/actions/'+id).catch(()=>null);if(j?.status==='error')throw Error(j.result?.text||'Der Code konnte nicht geholt werden. Bitte versuch es noch einmal.');
    if(i>45)throw Error('Das dauert zu lange. Bitte versuch es noch einmal.');
   }
  }catch(err){toast(err.message,true);}finally{HOLT.delete(slot);zeichnen();}
  const [p,rolle]=slot.split(':');zeigDich($(`[data-platt=${p}] [data-konto=${rolle}] .s-code`));
 }
 async function trenne(slot,still,knopf){
  const c=verbindung(slot);
  if(!still&&!await ask(`${c.account_name||PLATTFORM[c.platform]} trennen?`,c.role==='kanal'?'Jarvis und Ultron können dann hier nicht mehr mitlesen. Deine Befehle und Texte bleiben gespeichert.':`${NAME[c.role]} schreibt danach wieder über deinen Kanal.`,'Trennen'))return;
  buttonBusy(knopf,true);
  try{const {id}=await post('/api/social/disconnect',{slot}),text=await ergebnis(id);await frisch();toast(still?'Abgebrochen.':text);}catch(err){toast(err.message,true);}finally{if(knopf.isConnected)buttonBusy(knopf,false);zeichnen();}
 }
 $('#content').onclick=async e=>{
  const los=e.target.closest('[data-verbinden]'),weg=e.target.closest('[data-trennen]'),kopie=e.target.closest('[data-kopieren]');
  if(los)holeCode(los.dataset.verbinden);else if(weg)trenne(weg.dataset.trennen,'still' in weg.dataset,weg);
  else if(kopie){if(await kopieren(kopie.dataset.kopieren)){kopie.textContent='Kopiert';setTimeout(()=>{if(kopie.isConnected)kopie.textContent='Code kopieren';},2500);}else toast('Kopieren geht hier nicht. Bitte tippe den Code ab.',true);}
 };
 zeichnen();liveAn(zeichnen,()=>{if(S.connections.some(c=>c.status==='wartet'))zeichnen();});
 if(zielKarte){const karte=$(`[data-platt=${zielKarte}]`);zielKarte='';if(karte&&karte.getBoundingClientRect().top>innerHeight*.4)karte.scrollIntoView({block:'start'});}
}

/* --- Befehle ------------------------------------------------------------------------- */
const zeichen=()=>S.settings.befehlszeichen||'!';
function befehlsName(t){return String(t).trim().toLowerCase().replace(/^[!?./]+/,'').replace(/\s+/g,'').replace(/[^a-z0-9äöüß_-]/g,'').slice(0,25);}
const linkKnoepfe=(ab=0,bis=99)=>S.links.slice(ab,bis).map(l=>[`{link:${l.name}}`,`Link ${l.name}`]);
function befehlForm(b){
 const id=feldId('name');
 return `<form class="s-editor"><div class="s-editor-felder">
 <div class="feld"><div class="feld-kopf"><label for="${id}">Was tippen die Leute ein?</label></div><div class="s-vorsatz"><span aria-hidden="true">${esc(zeichen())}</span><input id="${id}" name="name" value="${esc(b.name||'')}" placeholder="discord" required maxlength="30" autocapitalize="none" autocomplete="off" spellcheck="false"></div></div>
 ${textfeld({name:'reply',label:'Was kommt als Antwort?',wert:b.reply||'',platzhalter:'Hier geht es zu unserem Discord: …',knoepfe:[['{user}','Name der Person'],...linkKnoepfe(0,3)],mehr:[['{ziel}','Name dahinter'],['{text}','Text dahinter'],['{titel}','Streamtitel'],['{spiel}','Spiel'],['{laufzeit}','Wie lange live'],['{zuschauer}','Zuschauerzahl'],['{anzahl}','Zähler'],['{zufall:1-100}','Zufallszahl'],['{kanal}','Kanalname'],...linkKnoepfe(3)]})}
 <div class="s-nebeneinander">${werAntwortet(b.persona)}${feld({name:'level',label:'Wer darf ihn benutzen?',optionen:stufenWahl(),wert:b.level||'alle'})}</div>
 ${aufklapp('Mehr',`${chips({name:'aliases',label:'Andere Namen für denselben Befehl',werte:b.aliases||[],art:'befehl',platzhalter:'dc',leerText:'Keine.'})}${feld({name:'cooldown',label:'Wartezeit zwischen zwei Antworten',typ:'number',wert:b.cooldown??10,attr:'min="0" max="3600" required inputmode="numeric"',einheit:'Sekunden',hinweis:'So antwortet der Bot nicht zehnmal, wenn zehn Leute gleichzeitig fragen.'})}${wo(b.platforms)}`)}
 </div><aside class="s-vorschau"><h3>${VORSCHAU_TITEL}</h3><div class="s-chatfenster" data-vorschau></div></aside>${listenFuss(b,'Befehl speichern')}</form>`;
}
function eingebautHtml(){
 const z=esc(zeichen()),liste=[['befehle','Zeigt alle Befehle.'],['pause Max 10','Max darf 10 Minuten nicht schreiben. Geht auch mit timeout.'],['untimeout Max','Beendet die Pause von Max.'],['bann Max','Max fliegt ganz raus.'],['entbannen Max','Max darf wieder rein.'],['erlauben Max','Max darf einmal einen Link schicken.'],['gewinnspiel 5 Skin','Startet ein Gewinnspiel für 5 Minuten.'],['ziehen','Lost sofort aus.'],['stammgast Max','Max wird Stammgast.'],['befehl neu hallo Hallo zusammen!','Legt einen neuen Befehl an.']];
 return `<p>Die gehen immer. Bis auf ${z}befehle dürfen sie nur du und deine Moderatoren benutzen.</p><dl class="s-eingebaut">${liste.map(([b,t])=>`<div><dt>${z}${esc(b)}</dt><dd>${esc(t)}</dd></div>`).join('')}</dl>`;
}
function befehle(){
 const darf=can('social.edit');
 $('#content').innerHTML=`${nurSchauen(darf)}${listenKopf({darf,suche:'Befehl suchen',neu:'Neuer Befehl'})}${listenPanel}
 ${aufklapp('Diese Befehle sind schon eingebaut',eingebautHtml())}
 ${aufklapp('Weitere Einstellungen',`<form id="b-mehr">${wahl({name:'befehlszeichen',label:'Zeichen vor jedem Befehl',optionen:[['!','!'],['?','?'],['.','.']],wert:zeichen(),klasse:'s-zeichen'})}${feld({name:'kanalname',label:'So heißt dein Kanal in den Texten',wert:S.settings.kanalname,platzhalter:'Dein Kanal',attr:'maxlength="60"',hinweis:'Erscheint überall, wo du „Kanalname“ einfügst.'})}${darf?speichern():''}</form>`)}`;
 eintraege({
  art:'commands',sprache:true,wortName:true,neuTitel:'Neuer Befehl',name:b=>zeichen()+b.name,suche:b=>[b.name,...b.aliases,b.reply],ausSuche:w=>befehlsName(w)&&`${zeichen()}${befehlsName(w)} anlegen`,vorlage:w=>({name:befehlsName(w)}),
  loeschText:'Danach antwortet niemand mehr darauf. Willst du ihn nur kurz nicht, dann schalte ihn lieber aus.',
  leer:d=>leer('Noch keine Befehle','Ein Befehl ist ein Wort mit Rufzeichen. Schreibt es jemand, kommt deine Antwort.',{knopf:d?'<button type="button" class="primary" data-neu>Ersten Befehl anlegen</button>':''}),
  zeile:b=>({bild:kopf(b.persona),titel:esc(zeichen()+b.name),neben:b.aliases.length?'auch '+b.aliases.map(a=>esc(zeichen()+a)).join(', '):'',text:lesbar(b.reply),marke:esc(STUFE[b.level].kurz)}),
  formular:befehlForm,
  lesen(f){const name=befehlsName(f.elements.name.value);if(!name)throw Error('Bitte schreib ein Wort für den Befehl, zum Beispiel discord.');return {name,reply:f.elements.reply.value,persona:f.elements.persona.value,level:f.elements.level.value,aliases:chipsWert(f,'aliases'),cooldown:Number(f.elements.cooldown.value),platforms:woWert(f)};},
  vorschau(f){
   const name=befehlsName(f.elements.name.value)||'discord',text=f.elements.reply.value.trim(),{html,fremd}=einsetzen(text||'Hier steht deine Antwort.',beispielWerte());
   $('[data-vorschau]',f).innerHTML=blase({von:'Lena',html:esc(zeichen()+name+(/\{(ziel|text)\}/.test(text)?' Max':''))})+blase({persona:f.elements.persona.value,html});
   setze($('[data-warnung]',f),fremdText(fremd)+(text.length>190?'<p class="small muted">Für YouTube ist das lang. Dort passen nur 200 Zeichen in eine Nachricht.</p>':''),true);
  }
 });
 if(!darf)sperren($('#b-mehr'));
 bindForm('#b-mehr',async f=>{const z=f.elements.befehlszeichen.value,anders=z!==zeichen();await einstellen({befehlszeichen:z,kanalname:f.elements.kanalname.value});toast('Gespeichert.');if(anders){f.classList.remove('geaendert');setTimeout(()=>{if(!ungespeichert())render();},0);}});
}

/* --- Links ------------------------------------------------------------------------------ */
const ohneHttps=u=>String(u).replace(/^https?:\/\/(www\.)?/,'');
const gross=t=>t.charAt(0).toUpperCase()+t.slice(1);
const linkAntwort=(name,url,haupt)=>haupt?`Hier ist der Link: ${url}`:`${gross(name)}: ${url}`;
function linkForm(l){
 return `<form class="s-editor"><div class="s-editor-felder">
 ${feld({name:'url',label:'Adresse',wert:l.url||'',platzhalter:'https://discord.gg/…',attr:'required maxlength="300" inputmode="url" autocapitalize="none" autocomplete="off" spellcheck="false"',hinweis:'Am besten aus dem Browser kopieren und hier einfügen.'})}
 ${feld({name:'name',label:'Kurzer Name',wert:l.name||'',platzhalter:'discord',attr:'required maxlength="30" autocapitalize="none" autocomplete="off" spellcheck="false"',hinweis:'Ein einzelnes Wort.'})}
 ${chips({name:'words',label:'Wie sagst du noch dazu?',werte:l.words||[],platzhalter:'dc',leerText:'Noch nichts. Jarvis versteht dann nur den kurzen Namen.'})}
 ${l.main?'<p class="help-box">Das ist dein Hauptlink. Sagst du nur „mein Link“, schickt Jarvis diesen. Willst du einen anderen, dann mach den anderen zum Hauptlink.</p>':schalter({name:'main',label:'Das ist mein Hauptlink',an:!S.links.length,hinweis:'Den schickt Jarvis, wenn du nur „mein Link“ sagst.'})}
 </div><aside class="s-vorschau"><h3>${VORSCHAU_TITEL}</h3><div class="s-chatfenster" data-vorschau></div></aside>${listenFuss(l,'Link speichern')}</form>`;
}
function links(){
 const darf=can('social.edit'),haupt=S.links.find(l=>l.main),kanal=beispielWerte().kanal;
 $('#content').innerHTML=`${nurSchauen(darf)}<section class="s-szene">${figur('jarvis','hallo')}<div class="s-chatfenster">${blase({von:kanal,html:'Jarvis, schick mal meinen Link rein'})}${blase({persona:'jarvis',html:haupt?esc(linkAntwort(haupt.name,haupt.url,true)):'Trag unten deinen ersten Link ein. Dann schicke ich ihn dir.'})}</div></section>
 ${listenKopf({darf,neu:'Neuer Link'})}${listenPanel}`;
 eintraege({
  art:'links',wortName:true,neuTitel:'Neuer Link',name:l=>`Der Link „${l.name}“`,suche:l=>[l.name,l.url,...l.words],loeschText:'Jarvis kann ihn dann nicht mehr schicken. Steht er in einem Befehl, fehlt er dort auch.',
  leer:d=>leer('Noch keine Links','Trag deinen Discord, dein YouTube oder deinen Shop ein.',{knopf:d?'<button type="button" class="primary" data-neu>Ersten Link eintragen</button>':''}),
  zeile:l=>({titel:esc(l.name),neben:l.words.length?'auch '+l.words.map(esc).join(', '):'',text:esc(ohneHttps(l.url)),marke:l.main?'Hauptlink':''}),
  formular:linkForm,
  lesen(f,alt){const name=befehlsName(f.elements.name.value);if(!name)throw Error('Bitte gib dem Link einen kurzen Namen, zum Beispiel discord.');return {name,url:f.elements.url.value.trim(),words:chipsWert(f,'words'),main:!!alt.main||!!f.elements.main?.checked};},
  vorschau(f){
   const name=befehlsName(f.elements.name.value)||'discord',url=f.elements.url.value.trim(),istHaupt=!f.elements.main||f.elements.main.checked;
   $('[data-vorschau]',f).innerHTML=blase({von:kanal,html:istHaupt?'Jarvis, schick mal meinen Link rein':esc(`Jarvis, schick mal den ${gross(name)}-Link rein`)})+blase({persona:'jarvis',html:esc(linkAntwort(name,url?/^https?:\/\//.test(url)?url:'https://'+url:'https://…',istHaupt))});
  }
 });
}

/* --- Automatische Nachrichten --------------------------------------------------------------- */
const wieOft=(m,lang=false)=>m===60?'jede Stunde':m%60===0&&m>60?`alle ${m/60} Stunden`:`alle ${m} ${lang?'Minuten':'Min.'}`;
function timerForm(t){
 return `<form class="s-editor"><div class="s-editor-felder">
 ${textfeld({name:'text',label:'Was soll im Chat stehen?',wert:t.text||'',platzhalter:'Kennt ihr schon unseren Discord?',knoepfe:linkKnoepfe(0,3),mehr:[['{titel}','Streamtitel'],['{spiel}','Spiel'],['{laufzeit}','Wie lange live'],['{zuschauer}','Zuschauerzahl'],['{kanal}','Kanalname'],...linkKnoepfe(3)]})}
 ${wahl({name:'minutes',label:'Wie oft?',optionen:[[10,'alle 10 Min.'],[20,'alle 20 Min.'],[30,'alle 30 Min.'],[60,'jede Stunde']],wert:t.minutes??20,eigen:{min:5,max:1440,einheit:'Minuten'}})}
 <div class="s-nebeneinander">${werAntwortet(t.persona,'Wer schreibt?')}${feld({name:'name',label:'Name für dich',wert:t.name||'',platzhalter:'Discord-Hinweis',attr:'maxlength="60" autocomplete="off"',hinweis:'Den siehst nur du hier in der Liste.'})}</div>
 ${aufklapp('Mehr',`${feld({name:'min_messages',label:'Nur wenn im Chat etwas los ist',typ:'number',wert:t.min_messages??5,attr:'min="0" max="1000" required inputmode="numeric"',einheit:'Nachrichten dazwischen',hinweis:'So viele Nachrichten müssen vorher von anderen kommen. Bei 0 schreibt der Bot auch in einen stillen Chat.'})}${wo(t.platforms)}`)}
 </div><aside class="s-vorschau"><h3>${VORSCHAU_TITEL}</h3><div class="s-chatfenster" data-vorschau></div><p class="s-klar" data-klar></p></aside>${listenFuss(t,'Nachricht speichern')}</form>`;
}
function timer(){
 const darf=can('social.edit');
 $('#content').innerHTML=`${nurSchauen(darf)}${listenKopf({darf,neu:'Neue Nachricht'})}${listenPanel}`;
 eintraege({
  art:'timers',sprache:true,neuTitel:'Neue automatische Nachricht',name:t=>`„${t.name}“`,suche:t=>[t.name,t.text],loeschText:'Die Nachricht kommt dann nicht mehr. Willst du sie nur kurz nicht, dann schalte sie lieber aus.',
  leer:d=>leer('Noch keine automatischen Nachrichten','Jarvis oder Ultron können immer wieder etwas in den Chat schreiben. Zum Beispiel einen Hinweis auf deinen Discord.',{knopf:d?'<button type="button" class="primary" data-neu>Erste Nachricht anlegen</button>':''}),
  zeile:t=>({bild:kopf(t.persona),titel:esc(t.name),text:lesbar(t.text),marke:wieOft(t.minutes)}),
  formular:timerForm,
  lesen(f){
   const m=wahlWert(f,'minutes'),text=f.elements.text.value.trim();if(!text)throw Error('Bitte schreib zuerst, was im Chat stehen soll.');
   if(!Number.isInteger(m)||m<5||m>1440)throw Error('Bitte trag bei „Wie oft?“ eine Zahl zwischen 5 und 1440 ein.');
   return {name:f.elements.name.value.trim()||text.replace(KLAMMER,'').trim().slice(0,40)||'Nachricht',text,persona:f.elements.persona.value,minutes:m,min_messages:Number(f.elements.min_messages.value),platforms:woWert(f)};
  },
  vorschau(f){
   const text=f.elements.text.value.trim(),wer=f.elements.persona.value,{html,fremd}=einsetzen(text||'Hier steht deine Nachricht.',beispielWerte(),['kanal','titel','spiel','laufzeit','zuschauer']),m=wahlWert(f,'minutes')||20,n=Number(f.elements.min_messages.value);
   $('[data-vorschau]',f).innerHTML=blase({persona:wer,html});
   $('[data-klar]',f).textContent=`${NAME[wer]} schreibt das ${wieOft(m,true)}, solange du live bist.${n?` Aber nur, wenn dazwischen mindestens ${n} ${n===1?'Nachricht':'Nachrichten'} kamen.`:''}`;
   setze($('[data-warnung]',f),fremdText(fremd),true);
  }
 });
}

/* --- Schutz ------------------------------------------------------------------------------------- */
const STUFEN=[[0,'nur Nachricht löschen'],[10,'10 Sekunden Pause'],[60,'1 Minute Pause'],[300,'5 Minuten Pause'],[600,'10 Minuten Pause'],[1800,'30 Minuten Pause'],[3600,'1 Stunde Pause'],[86400,'1 Tag Pause'],[604800,'7 Tage Pause']];
const FILTER={
 links:{titel:'Fremde Links',text:'Links darf nur schicken, wem du das erlaubst.',beispiel:'Geht mal auf https://billige-follower.example'},
 woerter:{titel:'Verbotene Wörter',text:'Nachrichten mit Wörtern von deiner Liste verschwinden.',beispiel:'Du bist so ein …!'},
 wiederholung:{titel:'Immer dieselbe Nachricht',text:'Wenn jemand dasselbe immer wieder schreibt.',beispiel:'spiel was anderes · spiel was anderes · spiel was anderes'},
 gross:{titel:'Alles in Großbuchstaben',text:'Lange Nachrichten, die fast nur geschrien sind.',beispiel:'WARUM SPIELST DU HEUTE NICHT MIT UNS'},
 zeichen:{titel:'Zeichen-Spam',text:'Sehr viele Sonderzeichen hintereinander.',beispiel:'!!!!!!!!??????%%%%%%#####'},
 emotes:{titel:'Emote-Flut',text:'Zu viele Emotes in einer Nachricht.',beispiel:'Kappa Kappa Kappa Kappa Kappa Kappa'},
 laenge:{titel:'Sehr lange Nachrichten',text:'Texte, die den halben Chat füllen.',beispiel:'Also ich wollte nur mal sagen, dass ich gestern beim Einkaufen war und dann …'}
};
function inSatz(name,optionen,wert,label){
 const liste=optionen.some(([v])=>String(v)===String(wert))?optionen:[...optionen,[wert,name.startsWith('stufe')?dauerText(wert)+' Pause':String(wert)]].sort((a,b)=>a[0]-b[0]);
 return `<select name="${name}" aria-label="${esc(label)}">${auswahl(liste,wert)}</select>`;
}
const zahlen=(werte,dahinter='')=>werte.map(n=>[n,n+dahinter]);
function filterForm(k,f){
 const wann={
  gross:()=>`Gilt ab ${inSatz('ab_zeichen',zahlen([10,15,20,30,50]),f.ab_zeichen,'Ab wie vielen Buchstaben')} Buchstaben, wenn mindestens ${inSatz('prozent',zahlen([60,70,80,90,100],' %'),f.prozent,'Wie viel davon groß')} davon groß sind.`,
  zeichen:()=>`Gilt ab ${inSatz('ab_zeichen',zahlen([10,15,20,30,50]),f.ab_zeichen,'Ab wie vielen Zeichen')} Zeichen, wenn mindestens ${inSatz('prozent',zahlen([40,50,60,70,80,90],' %'),f.prozent,'Wie viel davon Sonderzeichen')} davon Sonderzeichen sind.`,
  emotes:()=>`Erlaubt sind höchstens ${inSatz('hoechstens',zahlen([3,5,8,12,20,30]),f.hoechstens,'Höchstens so viele Emotes')} Emotes in einer Nachricht.`,
  wiederholung:()=>`Gilt, wenn jemand dasselbe ${inSatz('anzahl',zahlen([2,3,4,5,10],' Mal'),f.anzahl,'Wie oft')} in ${inSatz('sekunden',[[30,'30 Sekunden'],[60,'1 Minute'],[120,'2 Minuten'],[300,'5 Minuten'],[600,'10 Minuten']],f.sekunden,'In welcher Zeit')} schreibt.`,
  laenge:()=>`Erlaubt sind höchstens ${inSatz('hoechstens',zahlen([150,200,300,350,400,500]),f.hoechstens,'Höchstens so viele Zeichen')} Zeichen.`
 }[k];
 const reihe=(vorn,rest)=>`<p class="s-satz s-reihe"><span>${vorn}</span>${rest}</p>`,frei=stufenWahl(f.frei_ab==='alle'?[]:['alle']).map(([v,l])=>[v,l.replace(/^Nur /,'')]);
 const liste=k==='links'?chips({name:'erlaubt',label:'Diese Seiten sind immer erlaubt',werte:f.erlaubt,art:'seite',platzhalter:'youtube.com',leerText:'Keine. Alle fremden Links werden gelöscht.'}):k==='woerter'?chips({name:'liste',label:'Diese Wörter sind verboten',werte:f.liste,platzhalter:'Wort eintippen',hinweis:'Mehrere auf einmal? Schreib ein Komma dazwischen.',leerText:'Noch keine Wörter. Dann passiert auch nichts.'}):'';
 const stufen=`${wann?`<p class="s-satz">${wann()}</p>`:''}<div class="s-stufen">${reihe('Beim ersten Mal',inSatz('stufe1',STUFEN,f.stufen[0],'Was passiert beim ersten Mal'))}${reihe('Beim zweiten Mal',inSatz('stufe2',STUFEN,f.stufen[1],'Was passiert beim zweiten Mal'))}${reihe('Danach jedes Mal',inSatz('stufe3',STUFEN,f.stufen[2],'Was passiert danach'))}${reihe('Gilt nicht für',inSatz('frei_ab',frei,f.frei_ab,'Für wen es nicht gilt'))}</div>`;
 const titel=`Einstellen<small data-kurz>${esc(filterKurz(f))}</small>`,ende=can('social.edit')?speichern():'';
 return liste?`<form data-filter="${k}">${liste}${aufklapp(titel,stufen)}${ende}</form>`:aufklapp(titel,`<form data-filter="${k}">${stufen}${ende}</form>`);
}
function filterKurz(f){const t=s=>s?dauerText(s)+' Pause':'löschen',[a,b,c]=f.stufen;return a===b&&b===c?(a?`Immer ${t(a)}`:'Nur löschen'):`Erst ${t(a)}, dann ${b&&c?dauerText(b):t(b)}, danach ${t(c)}`;}
function filterKarte(k){
 const f=S.settings.schutz[k],d=FILTER[k];
 return `<section class="panel s-filter ${f.aktiv?'':'aus'}"><div class="s-filter-kopf"><div><h3>${esc(d.titel)}</h3><p>${esc(d.text)}</p></div>${knebel(d.titel+' ein oder aus',f.aktiv,`data-filter-an="${k}" ${can('social.edit')?'':'disabled'}`)}</div>
 <p class="s-beispiel"><span>Zum Beispiel</span> <s>${esc(d.beispiel)}</s></p>${filterForm(k,f)}</section>`;
}
function schutz(){
 const darf=can('social.edit'),ab=S.settings.stammgast_ab_nachrichten,stufen=[0,100,300,500,1000].includes(ab)?[100,300,500,1000]:[100,300,500,1000,ab].sort((a,b)=>a-b);
 $('#content').innerHTML=`${nurSchauen(darf)}<div class="grid-2 s-filter-paar">${filterKarte('links')}${filterKarte('woerter')}</div>
 <h2>Gegen Spam</h2><div class="grid-2 s-filter-paar">${['wiederholung','emotes','gross','zeichen','laenge'].map(k=>filterKarte(k)).join('')}</div>
 <h2>Leute, denen du vertraust</h2><div class="grid-2">
 <section class="panel"><form id="p-frei">${chips({name:'nie_bestrafen',label:'Diese Leute bekommen nie eine Strafe',werte:S.settings.nie_bestrafen,art:'name',platzhalter:'Name aus dem Chat',leerText:'Noch niemand. Du selbst bist immer sicher.'})}${darf?speichern():''}</form></section>
 <section class="panel"><form id="p-auto"><div class="feld s-chips"><div class="feld-kopf"><strong>Stammgäste</strong></div><ul class="s-chips-liste" id="p-stamm" data-leer="Noch keine. Im Chat kannst du jemanden dazu machen."></ul></div>
 ${feld({name:'stammgast_ab_nachrichten',label:'Von selbst Stammgast werden',optionen:[[0,'Nein, das mache ich selbst'],...stufen.map(n=>[n,`ab ${n} Nachrichten`])],wert:ab})}${darf?speichern():''}</form></section></div>`;
 if(!darf)sperren($('#content'));
 const stamm=()=>{$('#p-stamm').innerHTML=S.regulars.map((r,i)=>`<li>${logo(r.platform)}<span>${esc(r.name)}</span>${darf?`<button type="button" data-stamm="${i}" aria-label="${esc(r.name)} ist kein Stammgast mehr">×</button>`:''}</li>`).join('');};stamm();
 $('#p-stamm').onclick=async e=>{const b=e.target.closest('[data-stamm]');if(!b)return;const r=S.regulars[b.dataset.stamm];try{S.regulars=(await post('/api/social/regulars',{platform:r.platform,user_id:r.user_id,on:false})).regulars;stamm();toast(`${r.name} ist kein Stammgast mehr.`);}catch(err){toast(err.message,true);}};
 for(const el of $$('[data-filter-an]')){const k=el.dataset.filterAn;schalterBinden(el,async ist=>{await einstellen({schutz:{[k]:{aktiv:ist}}});el.closest('.s-filter').classList.toggle('aus',!ist);},ist=>`„${FILTER[k].titel}“ ist ${ist?'an':'aus'}.`);}
 for(const form of $$('[data-filter]')){
  const k=form.dataset.filter;
  bindForm(form,async(f,knopf)=>{
   const e=f.elements,neu={frei_ab:e.frei_ab.value,stufen:[1,2,3].map(n=>Number(e['stufe'+n].value))};
   for(const n of ['ab_zeichen','prozent','hoechstens','anzahl','sekunden'])if(e[n])neu[n]=Number(e[n].value);
   buttonBusy(knopf,true);
   try{
    const liste=['erlaubt','liste'].find(n=>e[n]);if(liste){const vorher=S.settings.schutz[k][liste];await frisch();neu[liste]=chipsMischen(f,liste,vorher,S.settings.schutz[k][liste]);}
    const s=await einstellen({schutz:{[k]:neu}});$('[data-kurz]',form.closest('.s-filter')).textContent=filterKurz(s.schutz[k]);toast(`„${FILTER[k].titel}“ ist gespeichert.`);gemischtZeigen();
   }finally{buttonBusy(knopf,false);}
  });
 }
 bindForm('#p-frei',async f=>{const vorher=S.settings.nie_bestrafen;await frisch();await einstellen({nie_bestrafen:chipsMischen(f,'nie_bestrafen',vorher,S.settings.nie_bestrafen)});toast('Gespeichert.');gemischtZeigen();});
 bindForm('#p-auto',async f=>{await einstellen({stammgast_ab_nachrichten:Number(f.elements.stammgast_ab_nachrichten.value)});toast('Gespeichert.');});
}

/* --- Was sie sagen ---------------------------------------------------------------------------------- */
const ANSAGE={
 pause_start:['Jemand bekommt eine Pause',['user','dauer','grund']],pause_ende:['Die Pause ist vorbei',['user']],pause_aufgehoben:['Eine Pause wird früher beendet',['user']],
 geloescht:['Eine Nachricht wurde gelöscht',['user','grund']],bann:['Jemand fliegt ganz raus (Bann)',['user','grund']],entbannt:['Jemand darf wieder rein',['user']],
 gewinnspiel_start:['Ein Gewinnspiel fängt an',['preis','stichwort','dauer']],gewinnspiel_ende:['Jemand hat gewonnen',['gewinner','preis']],gewinnspiel_leer:['Niemand hat mitgemacht',['preis']],
 live_start:['Dein Stream fängt an',['kanal','titel','spiel']],shoutout:['Du stellst jemanden vor (Shoutout)',['ziel','url']]
};
const ANSAGE_GRUPPEN=[['Regeln im Chat',['pause_start','pause_ende','pause_aufgehoben','geloescht','bann','entbannt']],['Gewinnspiel',['gewinnspiel_start','gewinnspiel_ende','gewinnspiel_leer']],['Rund um den Stream',['live_start','shoutout']]];
function stimme(){
 const darf=can('social.edit'),s=S.settings,kanal=beispielWerte().kanal;
 const werte={...beispielWerte(),user:'Max',ziel:'Sora'},spricht=k=>S.catalog?.speaker?.[k]||'jarvis',normal=k=>S.catalog?.defaults?.ansagen?.[k]??'';
 const fertig=(k,t)=>einsetzen(t,werte,[...ANSAGE[k][1],'dauer','grund','kanal']),kurz=(k,t)=>t.trim()?fertig(k,t).html:'<span class="muted">Noch kein Text. Darum sagt er nichts.</span>';
 const reihe=k=>zeile({id:k,bild:kopf(spricht(k)),titel:esc(ANSAGE[k][0]),text:kurz(k,s.ansagen[k]),aus:!s.ansagen_aktiv[k],schalter:knebel(ANSAGE[k][0]+' ein oder aus',s.ansagen_aktiv[k],`data-ansage="${k}" ${darf?'':'disabled'}`)});
 $('#content').innerHTML=`${nurSchauen(darf)}<section class="panel"><h2>Auf wen hören sie?</h2><form id="z-form" class="s-hoeren"><div class="s-hoeren-felder">
 ${schalter({name:'zuruf_aktiv',label:'Sie hören zu, wenn man sie anspricht',an:s.zuruf_aktiv,hinweis:`Tippfehler machen nichts. Ohne das gehen nur Befehle mit ${zeichen()}`})}
 ${schalter({name:'plaudern_aktiv',label:'Sie plaudern auch ein bisschen',an:s.plaudern_aktiv,hinweis:'Sie antworten auf „Hallo Jarvis“ oder erzählen einen Witz.'})}
 ${schalter({name:'nur_wenn_live',label:'Nur antworten, wenn du live bist',an:s.nur_wenn_live,hinweis:'Du und deine Moderatoren bekommen immer eine Antwort.'})}
 <div class="form-grid s-luft">${feld({name:'zuruf_stufe',label:'Wer darf ihnen etwas auftragen?',optionen:[['besitzer','Nur du'],['mod','Du und deine Moderatoren'],['vip','Du, Moderatoren und VIPs']],wert:s.zuruf_stufe})}${feld({name:'namen_zeigen',label:'Steht ihr Name davor?',optionen:[['auto','Nur ohne eigenes Konto'],['immer','Immer'],['nie','Nie']],wert:s.namen_zeigen,hilfe:'Ohne eigenes Konto schreiben Jarvis und Ultron über deinen Kanal. Das sieht dann aus, als hättest du es geschrieben. Darum steht „Jarvis:“ oder „Ultron:“ davor.'})}</div>
 ${darf?speichern():''}</div><aside class="s-hoeren-bild"><div class="s-chatfenster">${blase({von:kanal,html:'Ultron, gib Max 5 Minuten Pause'})}${blase({persona:'ultron',html:'@Max hat jetzt 5 Minuten Pause.'})}</div>${figur('ultron','stopp')}</aside></form></section>
 ${ANSAGE_GRUPPEN.map(([titel,liste])=>`<h2>${esc(titel)}</h2><section class="panel s-listenfeld"><ul class="s-liste s-ansagen">${liste.map(reihe).join('')}</ul></section>`).join('')}`;
 if(!darf)sperren($('#z-form'));
 bindForm('#z-form',async(f,knopf)=>{const e=f.elements;buttonBusy(knopf,true);try{await einstellen({zuruf_aktiv:e.zuruf_aktiv.checked,zuruf_stufe:e.zuruf_stufe.value,namen_zeigen:e.namen_zeigen.value,plaudern_aktiv:e.plaudern_aktiv.checked,nur_wenn_live:e.nur_wenn_live.checked});toast('Gespeichert.');}finally{buttonBusy(knopf,false);}});
 function fuellen(innen,k){
  const li=innen.closest('.s-zeile');
  innen.innerHTML=`<form class="s-editor"><div class="s-editor-felder">${textfeld({name:'text',label:`Was sagt ${NAME[spricht(k)]}?`,wert:S.settings.ansagen[k],maxlaenge:400,platzhalter:k==='live_start'?'Hallo zusammen! Heute: …':'',knoepfe:ANSAGE[k][1].map(n=>[`{${n}}`,n==='user'?'Name der Person':n==='url'?'Adresse vom Kanal':PLATZ[n].replace(' dahinter','')])})}</div><aside class="s-vorschau"><h3>${VORSCHAU_TITEL}</h3><div class="s-chatfenster" data-vorschau></div></aside>${darf?speichern('Text speichern'):''}</form>`;
  if(darf)$('.s-text',innen).insertAdjacentHTML('beforeend','<button type="button" class="textknopf s-normal" data-normal>Zurück zum normalen Text</button>');
  const form=$('form',innen),feldEl=form.elements.text,zurueck=$('[data-normal]',form),zeigen=()=>{const {html,fremd}=fertig(k,feldEl.value);$('[data-vorschau]',form).innerHTML=blase({persona:spricht(k),html:feldEl.value.trim()?html:kurz(k,'')});setze($('[data-warnung]',form),fremdText(fremd),true);if(zurueck)zurueck.hidden=!normal(k)||feldEl.value.trim()===normal(k);};
  zeigen();if(!darf){sperren(innen);return;}
  form.addEventListener('input',zeigen);zurueck.onclick=()=>{feldEl.value=normal(k);feldEl.dispatchEvent(new Event('input',{bubbles:true}));};
  bindForm(form,async(f,knopf)=>{buttonBusy(knopf,true);try{await einstellen({ansagen:{[k]:feldEl.value}});$('.s-zeile-text',li).innerHTML=kurz(k,S.settings.ansagen[k]);toast('Der Text ist gespeichert.');}finally{buttonBusy(knopf,false);}});
  rechtschreibung(form);
 }
 for(const ul of $$('.s-ansagen'))klappliste(ul,fuellen);
 for(const el of $$('[data-ansage]')){const k=el.dataset.ansage;schalterBinden(el,async ist=>{await einstellen({ansagen_aktiv:{[k]:ist}});el.closest('.s-zeile').classList.toggle('aus',!ist);},ist=>!ist?'Das sagen sie jetzt nicht mehr.':S.settings.ansagen[k].trim()?'Das sagen sie jetzt wieder.':'Ist an. Jetzt fehlt noch der Text.');}
}

/* --- Chat & Pausen -------------------------------------------------------------------------------------- */
const entfernt=c=>/^(entfernt|gelöscht)/i.test(c.note||'');
let personFenster=null;
function fenster(){
 if(personFenster)return personFenster;const d=personFenster=document.createElement('dialog');d.className='s-dialog';d.setAttribute('aria-labelledby','s-dialog-titel');document.body.append(d);
 d.addEventListener('click',e=>{if(e.target===d||e.target.closest('[data-zu]'))d.close();});document.addEventListener('seite',()=>d.open&&d.close());return d;
}
/* Fenster für eine Person: Pause, Stammgast oder ganz raus. Ohne Person kann man den Namen eintippen. */
function personOeffnen(person,entbannen=false){
 const d=fenster(),p=person||{name:'',platform:verbunden('twitch')||!verbunden('youtube')?'twitch':'youtube'},mod=can('social.moderate')&&!(person&&p.level==='mod');
 const stamm=S.regulars.some(r=>r.platform===p.platform&&r.user_id===p.user_id),namen=[...new Set(S.chat.filter(c=>c.note!=='bot'&&c.level!=='besitzer').map(c=>c.name))];
 const wer=person?`<input type="hidden" name="name" value="${esc(p.name)}"><input type="hidden" name="platform" value="${esc(p.platform)}">`:`${feld({name:'name',label:'Wer?',platzhalter:'Name aus dem Chat',attr:'required maxlength="100" list="s-namen" autocapitalize="none" autocomplete="off" spellcheck="false"'})}<datalist id="s-namen">${namen.map(n=>`<option value="${esc(n)}">`).join('')}</datalist>${wahl({name:'platform',label:'Wo?',optionen:Object.entries(PLATTFORM),wert:p.platform})}`;
 const pause=`${wahl({name:'seconds',label:'Wie lange?',optionen:[[60,'1 Minute'],[600,'10 Minuten'],[3600,'1 Stunde'],[86400,'1 Tag']],wert:600})}${feld({name:'reason',label:'Warum?',platzhalter:'Darf leer bleiben',attr:'maxlength="200" autocomplete="off"',klasse:'s-warum'})}<div class="s-einfuegen">${['Spam','Beleidigung','Werbung','Spoiler'].map(g=>`<button type="button" class="s-einf" data-grund="${g}">${g}</button>`).join('')}</div>`;
 d.innerHTML=`<h2 id="s-dialog-titel">${entbannen?'Wieder reinlassen':person?`${mod?'Pause für ':''}${esc(p.name)}`:'Pause geben'}</h2>
 <form>${wer}${entbannen?'<p>Diese Person darf danach wieder in deinem Chat schreiben.</p>':mod?pause:person&&p.level==='mod'?'<p>Moderatoren bekommen keine Pause.</p>':''}
 <div class="button-row">${mod?`<button class="primary" ${an()?'':'disabled'}>${entbannen?'Wieder reinlassen':'Pause geben'}</button>`:''}<button type="button" class="quiet" data-zu>Schließen</button></div>${an()||!mod?'':'<p class="small muted">Der Chat-Bot ist gerade aus. Sobald er läuft, klappt das hier.</p>'}<div class="s-dialog-meldung" role="alert" hidden></div></form>
 ${person?`<div class="s-dialog-mehr">${can('social.edit')?`<button type="button" class="quiet" data-stammgast>${stamm?'Kein Stammgast mehr':'Zum Stammgast machen'}</button>`:''}${mod?`<button type="button" class="quiet s-weg" data-bann ${an()?'':'disabled'}>Ganz rauswerfen (Bann)</button>`:''}</div>`:''}`;
 const form=$('form',d),bann=$('[data-bann]',d),gast=$('[data-stammgast]',d),meldung=$('.s-dialog-meldung',d);
 // Der normale Hinweis unten liegt hinter dem Fenster. Darum steht ein Fehler hier.
 const sagen=text=>{
  // „Meinst du Lena oder Lina?“ wird zu Knöpfen. So muss niemand den Namen noch einmal genau abtippen.
  const meint=!person&&text.match(/^Meinst du (.+?)\?/)?.[1].split(/, | oder /)||[];
  meldung.innerHTML=meint.length?`<p>Diesen Namen gibt es nicht. Meinst du:</p><div>${meint.map(n=>`<button type="button" class="quiet" data-meint="${esc(n)}">${esc(n)}</button>`).join('')}</div>`:`<p>${esc(text)}</p>`;
  meldung.hidden=!text;if(text)zeigDich(meldung);
 };
 meldung.onclick=e=>{const b=e.target.closest('[data-meint]');if(b){form.elements.name.value=b.dataset.meint;sagen('');$('button.primary',form).click();}};
 form.onsubmit=async e=>{
  e.preventDefault();const f=form.elements,name=f.name.value.trim().replace(/^@+/,''),platform=f.platform.value;if(!name||!mod)return;const knopf=$('button.primary',form);sagen('');
  if(await(entbannen?auftrag('unban',{platform,name},knopf,sagen):auftrag('pause',{platform,name,seconds:Number(f.seconds.value),reason:f.reason.value.trim()},knopf,sagen))&&d.open)d.close();
 };
 for(const g of $$('[data-grund]',d))g.onclick=()=>{form.elements.reason.value=g.dataset.grund;};
 if(bann)bann.onclick=async()=>{if(await ask(`${p.name} ganz rauswerfen?`,`${p.name} kann dann nicht mehr in deinem Chat schreiben, bis du es wieder erlaubst.`,'Rauswerfen')&&await auftrag('ban',{platform:p.platform,name:p.name,reason:form.elements.reason.value.trim()},bann,sagen))d.close();};
 if(gast)gast.onclick=async()=>{try{S.regulars=(await post('/api/social/regulars',{platform:p.platform,user_id:p.user_id,on:!stamm})).regulars;toast(stamm?`${p.name} ist kein Stammgast mehr.`:`${p.name} ist jetzt Stammgast.`);d.close();}catch(err){sagen(err.message);}};
 d.showModal();$(person?'.s-wahl input:checked,[data-zu]':'input:not([type=hidden])',d)?.focus();
}
/* Schreiben die Bots über den Kanal, steht ihr Name vorne im Text. Sonst zählt das verbundene Konto. */
function sprecher(c){
 if(c.note!=='bot')return '';const vorn=c.text.match(/^(Jarvis|Ultron): /);if(vorn)return vorn[1].toLowerCase();
 const gleich=r=>verbindung(`${c.platform}:${r}`).account_name.toLowerCase()===c.name.toLowerCase();return gleich('ultron')||/ultron/i.test(c.name)?'ultron':'jarvis';
}
function chatZeile(c){
 const bot=sprecher(c),marke=bot?'':STUFE[c.level]?.marke,weg=entfernt(c),greifbar=c.note!=='bot'&&c.level!=='besitzer'&&(can('social.moderate')||can('social.edit'));
 const text=bot?c.text.replace(/^(Jarvis|Ultron): /,''):c.text,notiz=bot?'':c.note;
 return `<li class="s-chatzeile ${weg?'s-geloescht':''} ${bot?'s-vonbot':''}" data-id="${c.id}">${bot?kopf(bot):initiale(c.name)}<div class="s-chat-text"><p class="s-chat-wer"><strong>${esc(bot?NAME[bot]:c.name)}</strong>${marke?`<span class="s-rang s-rang-${esc(c.level)}">${marke}</span>`:''}${logo(c.platform)}<time>${uhrzeit(c.created)}</time></p><p class="s-chat-satz">${esc(text)}</p>${notiz?`<small>${esc(notiz.charAt(0).toUpperCase()+notiz.slice(1))}</small>`:''}</div>${greifbar?`<button type="button" class="s-greifen" data-person="${c.id}" aria-label="${esc(c.name)}: Pause geben oder mehr">${can('social.moderate')&&c.level!=='mod'?'Pause':'Mehr'}</button>`:''}</li>`;
}
function pausenHtml(){
 const laufend=S.pauses.filter(p=>p.status==='laeuft').sort((a,b)=>a.ends-b.ends),mod=can('social.moderate');
 if(!laufend.length)return '<p class="muted">Gerade hat niemand Pause.</p>';
 const liste=teil=>`<ul class="s-pausen">${teil.map(p=>`<li>${initiale(p.name)}<div class="s-pause-wer"><strong><b>${esc(p.name)}</b>${logo(p.platform)}</strong><span>${p.reason?esc(p.reason):'Ohne Grund'}, von ${esc(p.actor||'Automatik')}</span></div><div class="s-pause-rechts"><b class="s-rest" data-bis="${p.ends}"></b>${mod&&p.platform!=='youtube'?`<button type="button" class="quiet" data-beenden="${p.id}" ${an()?'':'disabled'}>Beenden</button>`:''}</div>${p.platform==='youtube'?'<small>YouTube beendet sie von selbst.</small>':''}</li>`).join('')}</ul>`;
 // Bei einer Spam-Welle bleiben die nächsten fünf sichtbar, der Rest ist zugeklappt.
 return liste(laufend.slice(0,5))+(laufend.length>5?aufklapp('Weitere Pausen',liste(laufend.slice(5)),{rechts:String(laufend.length-5),offen:!!$('#c-pausen .aufklapp[open]')}):'');
}
function chat(){
 const mod=can('social.moderate'),darf=can('social.edit');
 $('#content').innerHTML=`${botAus('Solange kommt hier nichts Neues dazu.')}<div class="s-zweier"><section class="panel s-chat"><div class="panel-head"><h2>Live-Chat</h2><span id="c-live"></span></div>
 <ol class="s-chatliste scroll" id="c-liste" tabindex="0" aria-label="Nachrichten"></ol><div id="c-leer"></div><button type="button" class="s-nachunten" id="c-unten" hidden>Neue Nachrichten</button>
 ${darf?`<form class="s-schreiben" id="c-form"><div class="s-wer-klein" role="radiogroup" aria-label="Wer schreibt?">${Object.keys(NAME).map((p,i)=>`<label title="${NAME[p]} schreibt"><input type="radio" name="persona" value="${p}" ${i?'':'checked'} aria-label="${NAME[p]} schreibt">${kopf(p)}</label>`).join('')}</div><input type="text" name="text" maxlength="450" placeholder="Jarvis schreiben lassen" aria-label="Nachricht" autocomplete="off" enterkeyhint="send">${sprechknopf()}<button class="primary" aria-label="Senden">${svgIcon(ICON.senden)}<span>Senden</span></button></form>`:''}</section>
 <div><section class="panel"><div class="panel-head"><h2>Wer hat Pause?</h2>${mod?'<button type="button" class="quiet" id="c-pause">Pause geben</button>':''}</div><div id="c-pausen"></div><div id="c-alt"></div>${mod?'<button type="button" class="textknopf" id="c-entbannen">Jemanden wieder reinlassen</button>':''}</section>
 <section class="panel"><h2>Was passiert ist</h2><ol class="s-verlauf" id="c-verlauf"></ol><button type="button" class="quiet" id="c-mehr" hidden>Mehr anzeigen</button></section></div></div>`;
 const ol=$('#c-liste'),unten=$('#c-unten'),form=$('#c-form');let gezeigt=5,erste=true;
 const amEnde=()=>ol.scrollHeight-ol.scrollTop-ol.clientHeight<60,nachUnten=()=>{ol.scrollTop=ol.scrollHeight;unten.hidden=true;};
 function zeichnen(){
  // Nur neue oder geänderte Zeilen anfassen. Die Leseposition bleibt, wo sie ist.
  const warUnten=erste||amEnde(),da=new Map([...ol.children].map(li=>[Number(li.dataset.id),li]));let neu=0;
  for(const c of S.chat){
   const html=chatZeile(c),li=da.get(c.id);if(li&&(li.sStand===html||li.contains(document.activeElement)))continue;
   if(li){li.insertAdjacentHTML('afterend',html);li.nextElementSibling.sStand=html;li.remove();}else{ol.insertAdjacentHTML('beforeend',html);ol.lastElementChild.sStand=html;neu++;}
  }
  while(ol.children.length>200)ol.firstElementChild.remove();
  ol.hidden=!ol.children.length;setze('#c-leer',ol.children.length?'':leer('Hier ist es noch still.','Sobald du live bist und jemand schreibt, siehst du es hier.',{pose:'hallo'}));
  if(warUnten)nachUnten();else if(neu)unten.hidden=false;erste=false;
  const live=liveJetzt();setze('#c-live',live.length?`<span class="badge">Live auf ${live.map(([p])=>PLATTFORM[p]).join(' und ')}</span>`:'<span class="badge offline">Nicht live</span>');
  setze('#c-pausen',pausenHtml());
  if(form){const senden=$('button.primary',form);if(!senden.classList.contains('is-busy')&&!form.dataset.laeuft)senden.disabled=!an();}
  const alt=S.pauses.filter(p=>p.status!=='laeuft'&&p.status!=='ersetzt').slice(0,15);
  if(!$('#c-alt details[open]'))setze('#c-alt',alt.length?aufklapp('Frühere Pausen',`<ul class="s-alt">${alt.map(p=>`<li><div><strong>${esc(p.name)}</strong><span>${dauerText(p.seconds)}${p.reason?', '+esc(p.reason):''}</span></div><small>${esc(vorZeit(p.created-versatz))}</small></li>`).join('')}</ul>`,{rechts:String(alt.length)}):'');
  setze('#c-verlauf',S.log.length?verlaufHtml(S.log.slice(0,gezeigt)):'<li class="muted">Noch nichts.</li>');$('#c-mehr').hidden=S.log.length<=gezeigt;
 }
 ol.addEventListener('scroll',()=>{if(amEnde())unten.hidden=true;},{passive:true});unten.onclick=nachUnten;
 ol.addEventListener('click',e=>{const wo=e.target.closest('[data-person],.s-chat-wer strong,.s-chatzeile>.s-kopf'),b=wo&&$('[data-person]',wo.closest('.s-chatzeile'));if(b)personOeffnen(S.chat.find(c=>c.id===Number(b.dataset.person)));});
 $('#c-mehr').onclick=()=>{gezeigt+=20;zeichnen();};
 if(mod){$('#c-pause').onclick=()=>personOeffnen(null);$('#c-entbannen').onclick=()=>personOeffnen(null,true);}
 $('#c-pausen').onclick=async e=>{const b=e.target.closest('[data-beenden]'),p=b&&S.pauses.find(x=>x.id===Number(b.dataset.beenden));if(p){await auftrag('unpause',{platform:p.platform,name:p.name},b);zeichnen();}};
 if(form){
  form.addEventListener('change',e=>{if(e.target.name==='persona')form.elements.text.placeholder=`${NAME[e.target.value]} schreiben lassen`;});
  form.onsubmit=async e=>{e.preventDefault();const text=form.elements.text.value.trim();if(!text){form.elements.text.focus();return;}form.dataset.laeuft='1';const ok=await auftrag('say',{persona:form.elements.persona.value,text,platforms:[]},$('button.primary',form));delete form.dataset.laeuft;if(ok){form.elements.text.value='';nachUnten();}};
 }
 zeichnen();liveAn(zeichnen);
}

/* --- Gewinnspiel ------------------------------------------------------------------------------------------- */
let weggelegt='',gesehen='';
function gewinnerNamen(g){const n=g.winner_list.map(w=>w.name);return n.length<2?n[0]||'':n.slice(0,-1).join(', ')+' und '+n.at(-1);}
function gewinnspielForm(){
 return `<form id="g-form" class="s-zweier s-gleich"><section class="panel">
 <div class="feld"><div class="feld-kopf"><label for="g-preis">Was gibt es zu gewinnen?</label>${sprechknopf()}</div><input type="text" id="g-preis" name="prize" required maxlength="150" placeholder="Ein Skin nach Wahl" autocomplete="off"></div>
 ${wahl({name:'minutes',label:'Wie lange kann man mitmachen?',optionen:[[2,'2 Min.'],[5,'5 Min.'],[10,'10 Min.'],[30,'30 Min.']],wert:5,eigen:{min:1,max:1440,einheit:'Minuten'}})}
 ${wahl({name:'winners',label:'Wie viele gewinnen?',optionen:[[1,'1'],[2,'2'],[3,'3']],wert:1,eigen:{min:1,max:20,einheit:'Leute'}})}
 ${aufklapp('Mehr',`${feld({name:'keyword',label:'Was muss man schreiben?',wert:'!mitmachen',attr:'required maxlength="25" autocapitalize="none" autocomplete="off" spellcheck="false"',hinweis:'Ein einzelnes Wort.'})}${feld({name:'level',label:'Wer darf mitmachen?',optionen:stufenWahl(['besitzer']),wert:'alle'})}${wo([])}`)}
 </section><section class="s-buehne"><p class="s-oben">Das schreibt Jarvis in deinen Chat:</p><p class="s-ansage" id="g-satz"></p><div class="s-buehne-unten"><div><button class="primary s-gross" ${an()?'':'disabled'}>Gewinnspiel starten</button>${an()?'':'<p class="small">Der Chat-Bot ist gerade aus. Sobald er läuft, kannst du starten.</p>'}</div>${figur('jarvis','zeigen')}</div></section></form>`;
}
function laeuftHtml(g){
 const darf=can('social.giveaway'),namen=(S.entries||[]).slice(-40).reverse(),mehr=g.entries-namen.length;
 return `<section class="s-buehne s-laeuft"><div class="s-laeuft-kopf"><div><p class="s-oben">Das Gewinnspiel läuft</p><h2>${esc(g.prize)}</h2><p>Mitmachen mit <b>${esc(g.keyword)}</b>${g.level==='alle'?'':`. Mitmachen dürfen: ${esc(STUFE[g.level]?.lang||'')}`}</p></div>${figur('jarvis','hallo')}</div>
 <div class="s-zahlen"><div><b>${number(g.entries)}</b><span>${g.entries===1?'macht mit':'machen mit'}</span></div><div><b data-bis="${g.ends}"></b><span>noch Zeit</span></div><div><b>${g.winners}</b><span>${g.winners===1?'gewinnt':'gewinnen'}</span></div></div>
 <div class="s-balken"><span data-balken="${g.started}:${g.ends}"></span></div>
 ${darf?`<div class="button-row"><button type="button" class="primary s-gross" id="g-ende" ${an()&&g.entries?'':'disabled'}>Jetzt auslosen</button><button type="button" class="quiet" id="g-ab">Abbrechen</button></div>`:''}</section>
 <section class="panel"><h2>Wer macht mit?</h2>${namen.length?`<ul class="s-namen">${namen.map(x=>`<li>${esc(x)}</li>`).join('')}${mehr>0?`<li class="mehr">und ${mehr} weitere</li>`:''}</ul>`:'<p class="muted">Noch niemand. Sag deinen Leuten, dass sie mitmachen sollen.</p>'}</section>`;
}
function siegerHtml(g){
 const darf=can('social.giveaway'),wer=gewinnerNamen(g);
 return `<section class="s-buehne s-sieger">${wer?figur('jarvis','froh','Jarvis jubelt'):figur('ultron','denken')}<div><p class="s-oben">${wer?g.winner_list.length>1?'Gewonnen haben':'Gewonnen hat':'Das Gewinnspiel ist vorbei'}</p><h2>${wer?g.winner_list.map(w=>`<span class="s-sieger-name">${esc(w.name)}${logo(w.platform)}</span>`).join(' '):'Niemand hat mitgemacht'}</h2><p>${esc(g.prize)}${wer?`. ${g.entries} ${g.entries===1?'Person hat':'Leute haben'} mitgemacht.`:''}</p>
 ${darf?`<div class="button-row"><button type="button" class="primary" id="g-weiter">Neues Gewinnspiel</button>${wer&&g.entries>g.winner_list.length?`<button type="button" class="quiet" data-nochmal="${g.id}" ${an()?'':'disabled'}>Noch jemanden ziehen</button>`:''}</div>`:''}</div></section>`;
}
function konfetti(){
 const feldEl=$('.s-sieger');if(ruhig()||!feldEl)return;
 const box=document.createElement('div');box.className='s-konfetti';box.setAttribute('aria-hidden','true');
 box.innerHTML=Array.from({length:36},(_,i)=>`<i style="--x:${Math.round(Math.random()*100)}%;--d:${(Math.random()*.9).toFixed(2)}s;--r:${Math.round(Math.random()*720-360)}deg;--f:${['#e8942f','#d2434a','#8ea6ef','#f0cf86','#5aa58a'][i%5]}"></i>`).join('');
 feldEl.append(box);setTimeout(()=>box.remove(),4500);
}
function gewinnspiel(){
 const darf=can('social.giveaway');let modus='';gesehen=S.giveaway?.id||'';
 $('#content').innerHTML=`${darf?'':'<div class="help-box">Du kannst hier zuschauen. Zum Starten fehlt dir die Erlaubnis.</div>'}<div id="g-buehne"></div><div id="g-alt"></div>`;
 function formular(){
  if(modus==='form')return;modus='form';setze('#g-buehne',darf?gewinnspielForm():`<section class="panel">${leer('Gerade läuft kein Gewinnspiel.','Sobald eines startet, siehst du es hier.')}</section>`,true);
  const f=$('#g-form');if(!f)return;
  const lesen=()=>({prize:f.elements.prize.value.trim(),keyword:f.elements.keyword.value.trim().toLowerCase().replace(/\s+/g,'')||'!mitmachen',minutes:wahlWert(f,'minutes'),winners:wahlWert(f,'winners'),level:f.elements.level.value});
  const satz=()=>{const d=lesen();$('#g-satz').innerHTML=einsetzen(S.settings.ansagen.gewinnspiel_start||'Das Gewinnspiel startet.',{preis:d.prize||'…',stichwort:d.keyword,dauer:dauerText((d.minutes||5)*60)}).html;};
  satz();f.addEventListener('input',satz);f.addEventListener('change',satz);
  f.onsubmit=async e=>{
   e.preventDefault();let d;
   try{d={...lesen(),platforms:woWert(f)};if(!(Number.isInteger(d.minutes)&&d.minutes>=1&&d.minutes<=1440))throw Error('Bitte trag eine Dauer zwischen 1 und 1440 Minuten ein.');if(!(Number.isInteger(d.winners)&&d.winners>=1&&d.winners<=20))throw Error('Bitte trag eine Zahl zwischen 1 und 20 ein.');}catch(err){toast(err.message,true);return;}
   if(await ask('Jetzt starten?',`Jarvis schreibt sofort in deinen Chat:\n\n${$('#g-satz').textContent}`,'Ja, los')&&await auftrag('gewinnspiel_start',d,$('button.primary',f)))await neuerStand();
  };
 }
 async function neuerStand(){await frisch().catch(()=>{});$('#g-alt details')?.removeAttribute('open');zeichnen();const b=$('#g-buehne');if(b&&b.getBoundingClientRect().top<70)zeigDich(b,'start');}
 function zeichnen(){
  if(page!=='social-gewinnspiel')return;
  const g=S.giveaway,letztes=S.giveaways[0];
  if(g){const wechsel=modus!=='laeuft';modus='laeuft';gesehen=g.id;setze('#g-buehne',laeuftHtml(g),wechsel);balken();}
  else if(letztes?.status==='beendet'&&letztes.id!==weggelegt&&jetzt()-letztes.ends<900){
   const art='sieger'+letztes.id+letztes.winner_list.length,neu=modus!==art;modus=art;setze('#g-buehne',siegerHtml(letztes),neu);if(neu&&gesehen===letztes.id&&letztes.winner_list.length)konfetti();
  }else formular();
  const alt=S.giveaways.filter(x=>x.status!=='laeuft');
  if(!$('#g-alt details[open]'))setze('#g-alt',alt.length?aufklapp('Frühere Gewinnspiele',`<ul class="s-alt">${alt.map(x=>`<li><div><strong>${esc(x.prize)}</strong><span>${x.status==='abgebrochen'?'Abgebrochen':x.winner_list.length?'Gewonnen: '+esc(gewinnerNamen(x)):'Niemand hat mitgemacht'}</span></div><small>${esc(vorZeit(x.started-versatz))}, ${x.entries} ${x.entries===1?'Person':'Leute'}</small>${darf&&x.status==='beendet'&&x.entries>x.winner_list.length?`<button type="button" class="quiet" data-nochmal="${x.id}" ${an()?'':'disabled'}>Noch jemanden ziehen</button>`:''}</li>`).join('')}</ul>`,{rechts:String(alt.length)}):'');
 }
 function balken(){const b=$('[data-balken]');if(!b)return;const [a,e]=b.dataset.balken.split(':').map(Number);b.style.width=Math.max(0,Math.min(100,(e-jetzt())/(e-a)*100)).toFixed(1)+'%';}
 $('#content').onclick=async e=>{
  const b=e.target.closest('button'),g=S.giveaway;if(!b)return;
  if(b.id==='g-ende'&&g){if(await ask('Jetzt auslosen?',`${g.entries} ${g.entries===1?'Person macht':'Leute machen'} mit. Danach kann niemand mehr dazukommen.`,'Auslosen')&&await auftrag('gewinnspiel_ende',{id:g.id},b))await neuerStand();}
  else if(b.id==='g-ab'&&g){if(await ask('Gewinnspiel abbrechen?','Dann gewinnt niemand.','Ja, abbrechen','Weiterlaufen lassen')&&await auftrag('gewinnspiel_abbruch',{id:g.id},b))await neuerStand();}
  else if(b.id==='g-weiter'){weggelegt=S.giveaways[0]?.id||'';zeichnen();$('#g-preis')?.focus();}
  else if(b.dataset.nochmal&&await ask('Noch jemanden ziehen?','Jarvis sagt den neuen Namen gleich im Chat.','Ziehen')&&await auftrag('gewinnspiel_neu',{id:b.dataset.nochmal},b)){gesehen=b.dataset.nochmal;await neuerStand();}
 };
 zeichnen();liveAn(zeichnen,balken);
}

/* --- Ausprobieren ---------------------------------------------------------------------------------------------- */
const LEUTE={alle:'Max',stamm:'Finn',abo:'Mia',mod:'Lisa'};
const SAETZE=[
 ['Einfach reden',[['besitzer','Javis schik ma bitte mein link rein'],['besitzer','ultron gib max 5 min pause wegen spam'],['besitzer','jarvis max darf wieder schreiben'],['besitzer','Jarvis mach ein gewinspiel für einen Skin 5 minuten'],['alle','hallo jarvis'],['alle','jarvis erzähl mal einen witz']]],
 ['Befehle',[['alle','!discord'],['alle','!befehle'],['alle','!mitmachen']]],
 ['Was Ultron nicht mag',[['alle','geht mal auf https://billige-follower.example']]]
];
let probeVerlauf=[],probeStand=null,probeStufe='besitzer',probeOrt='twitch',probeNeu=true;
function probeZeile(m){
 if(m.ich)return `<li class="s-ich ${m.removed?'s-geloescht':''}">${initiale(m.name)}<div><strong>${esc(m.name)}</strong><p>${esc(m.text)}</p></div></li>`;
 const bot=/^(jarvis|ultron)$/i.test(m.from||'')?m.from.toLowerCase():'';
 return bot?`<li class="s-vonbot">${kopf(bot)}<div><strong>${NAME[bot]}</strong><p>${esc(m.text)}</p></div></li>`:`<li class="s-notiz"><p>${esc(m.text)}</p></li>`;
}
function probe(){
 LEUTE.besitzer=beispielWerte().kanal;
 $('#content').innerHTML=`<div class="s-zweier"><section class="panel s-probe"><div class="s-probe-kopf">${figur('jarvis','hallo')}${figur('ultron','hallo')}<p><strong>Das ist nur zum Üben.</strong> Hier wird nichts wirklich verschickt. Niemand sieht es.</p></div>
 <ol class="s-chatliste scroll" id="u-liste" tabindex="0" aria-label="Übungs-Chat" aria-live="polite"></ol>
 <form id="u-form"><div class="s-probe-stand" id="u-stand"></div><div class="s-probe-wer">${wahl({name:'level',label:'Du schreibst als',optionen:['besitzer','mod','alle','stamm','abo'].map(k=>[k,STUFE[k].probe]),wert:probeStufe,klasse:'s-eng'})}<label class="s-ort"><span>auf</span><select id="u-ort">${auswahl(Object.entries(PLATTFORM),probeOrt)}</select></label></div>
 <div class="s-schreiben"><input type="text" name="text" maxlength="500" placeholder="Schreib etwas …" aria-label="Deine Nachricht" autocomplete="off" enterkeyhint="send">${sprechknopf()}<button class="primary" aria-label="Senden">${svgIcon(ICON.senden)}<span>Senden</span></button></div>
 <div class="button-row s-probe-knoepfe"><button type="button" class="quiet" id="u-warten">5 Minuten vorspulen</button><button type="button" class="quiet" id="u-neu">Neu anfangen</button></div></form></section>
 <section class="panel s-saetze"><h2>Tippe auf einen Satz</h2><p>Tippfehler machen nichts. Die beiden verstehen dich trotzdem.</p>${SAETZE.map(([t,liste])=>`<h3>${esc(t)}</h3><div>${liste.map(([l,s])=>`<button type="button" class="s-satzknopf" data-satz="${esc(s)}" data-stufe="${l}">${esc(s)}</button>`).join('')}</div>`).join('')}</section></div>`;
 const ol=$('#u-liste'),form=$('#u-form'),text=form.elements.text;let beschaeftigt=false;
 function zeichnen(){ol.innerHTML=probeVerlauf.map(probeZeile).join('')||'<li class="s-notiz s-notiz-gross"><p>Schreib etwas oder tippe auf einen fertigen Satz.</p></li>';ol.scrollTop=ol.scrollHeight;}
 function dazu(liste){
  if(!probeVerlauf.length)ol.innerHTML='';
  for(const m of liste){probeVerlauf.push(m);ol.insertAdjacentHTML('beforeend',probeZeile(m));ol.lastElementChild.classList.add('neu');}
  if(probeVerlauf.length>150)probeVerlauf=probeVerlauf.slice(-120);ol.scrollTo({top:ol.scrollHeight,behavior:ruhig()?'auto':'smooth'});
 }
 /* Was im Übungs-Chat gerade läuft: Pausen und ein Gewinnspiel. */
 function stand(r){
  probeStand=r;const p=r?.pauses||[],g=r?.giveaway;
  $('#u-stand').innerHTML=p.map(x=>`<span><b>${esc(x.name)}</b> hat noch ${restText(x.left)} Pause</span>`).join('')+(g?`<span>Gewinnspiel <b>${esc(g.prize)}</b>: ${g.entries} ${g.entries===1?'macht':'machen'} mit, noch ${restText(g.left)}</span>`:'');
 }
 function antwort(r,sonst){
  const liste=(r.messages||[]).filter(m=>m.text&&m.kind!=='nothing'&&m.kind!=='chat');if(r.reloaded)liste.unshift({text:'Deine Einstellungen haben sich geändert. Darum fängt der Übungs-Chat neu an.'});
  dazu(liste.length?liste:[{text:sonst}]);stand(r);
 }
 async function tun(arbeit){if(beschaeftigt)return;beschaeftigt=true;try{await arbeit();}catch(e){dazu([{text:e.message}]);}finally{beschaeftigt=false;}}
 /* Am Handy: Die Antwort und das Eingabefeld sollen beide zu sehen sein. */
 const insBild=()=>{if(matchMedia('(max-width:940px)').matches)zeigDich(form,'end');};
 async function vonVorn(){await post('/api/social/probe/reset',{});probeNeu=false;stand(null);}
 const schicken=satz=>tun(async()=>{
  const inhalt=satz.trim(),level=form.elements.level.value,name=LEUTE[level];if(!inhalt)return;
  const meine={ich:true,name,text:inhalt};dazu([meine]);const zeileIch=ol.lastElementChild;text.value='';let r;
  try{if(probeNeu)await vonVorn();r=await post('/api/social/probe',{text:inhalt,name,level,platform:$('#u-ort').value});}
  catch(e){probeVerlauf=probeVerlauf.filter(m=>m!==meine);zeileIch.remove();if(!text.value)text.value=inhalt;throw e;}
  // Die eigene Nachricht steht schon da. Hat Ultron sie gelöscht, wird sie durchgestrichen.
  if(r.messages?.some(m=>m.kind==='chat'&&m.removed)){meine.removed=true;zeileIch.classList.add('s-geloescht');}
  antwort(r,'Darauf sagt niemand etwas. Das ist normal. Jarvis und Ultron melden sich nur, wenn sie gemeint sind.');
  try{localStorage.setItem('social-probiert','1');}catch(e){/* Privater Modus */}
 });
 form.onsubmit=e=>{e.preventDefault();schicken(text.value);text.focus();};
 form.addEventListener('change',e=>{if(e.target.name==='level')probeStufe=e.target.value;});$('#u-ort').onchange=e=>{probeOrt=e.target.value;};
 for(const b of $$('.s-satzknopf'))b.onclick=()=>{form.elements.level.value=probeStufe=b.dataset.stufe;$('.s-eng input:checked')?.closest('label').scrollIntoView({block:'nearest',inline:'center'});insBild();schicken(b.dataset.satz).then(insBild);};
 $('#u-warten').onclick=()=>tun(async()=>{if(probeNeu)await vonVorn();const r=await post('/api/social/probe/wait',{seconds:300});dazu([{text:'5 Minuten später …'}]);antwort(r,'In der Zeit ist nichts passiert.');});
 $('#u-neu').onclick=()=>tun(async()=>{await vonVorn();probeVerlauf=[];zeichnen();text.focus();});
 zeichnen();stand(probeStand);
}

/* --- Anmelden der Seiten ------------------------------------------------------------------------------------------ */
const neueSeite=(key,gruppe,label,text,icon,zeichnen)=>registerPage(key,{bereich:'social',gruppe,label,text,icon,recht:['social.view'],render:seite(zeichnen)});
neueSeite('social','','Übersicht','Dein Live-Chat auf einen Blick.',BEREICHE.social.icon,uebersicht);
neueSeite('social-verbinden','Einrichten','Verbinden','Hier verbindest du deinen Kanal mit Jarvis und Ultron.',ICON.verbinden,verbinden);
neueSeite('social-befehle','Einrichten','Befehle','Das können Leute in deinen Live-Chat tippen, zum Beispiel !discord.',ICON.befehle,befehle);
neueSeite('social-links','Einrichten','Links','Diese Links schickt Jarvis, wenn du ihn darum bittest.',ICON.links,links);
neueSeite('social-timer','Einrichten','Automatische Nachrichten','Die kommen immer wieder von selbst, solange du live bist.',ICON.timer,timer);
neueSeite('social-schutz','Einrichten','Schutz','Ultron räumt im Chat auf. Du sagst, wie streng er ist.',ICON.schutz,schutz);
neueSeite('social-stimme','Einrichten','Was sie sagen','Die Texte von Jarvis und Ultron, und auf wen sie hören.',ICON.stimme,stimme);
neueSeite('social-chat','Live','Chat & Pausen','Lies mit und gib Leuten eine Pause (Timeout).',ICON.chat,chat);
neueSeite('social-gewinnspiel','Live','Gewinnspiel','Preis eintragen, starten, auslosen.',ICON.gewinn,gewinnspiel);
neueSeite('social-probe','Live','Ausprobieren','Schreib mit Jarvis und Ultron, ohne live zu sein.',ICON.probe,probe);
})();
