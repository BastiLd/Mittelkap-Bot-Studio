/* Auswahl nach Namen (Kanäle, Rollen, Leute) und die Seite „Mitglieder“. Discord-IDs bleiben überall Text. */
(function(){
'use strict';

/* --- Suche, die Tippfehler verzeiht --- */
const glatt=text=>text.normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/([a-z])\1+/g,'$1');
/* Zwei Schreibweisen: ü als „u“ und als „ue“. So passt „ankuendigung“ genauso wie „ankundigung“. */
function schreibweisen(text){
 const klein=String(text??'').normalize('NFKC').toLocaleLowerCase('de').replace(/ß/g,'ss');
 return [...new Set([glatt(klein),glatt(klein.replace(/ä/g,'ae').replace(/ö/g,'oe').replace(/ü/g,'ue'))])];
}
/* Wie viele Buchstaben sind anders, fehlen oder sind vertauscht? Bricht ab, sobald es mehr als „hoechstens“ sind. */
function fehler(a,b,hoechstens){
 if(Math.abs(a.length-b.length)>hoechstens)return hoechstens+1;
 let vorvor=[],vor=Array.from({length:b.length+1},(_,i)=>i);
 for(let i=1;i<=a.length;i++){
  const zeile=[i];let klein=i;
  for(let j=1;j<=b.length;j++){
   let n=Math.min(vor[j]+1,zeile[j-1]+1,vor[j-1]+(a[i-1]===b[j-1]?0:1));
   if(i>1&&j>1&&a[i-1]===b[j-2]&&a[i-2]===b[j-1])n=Math.min(n,vorvor[j-2]+1);
   zeile.push(n);klein=Math.min(klein,n);
  }
  if(klein>hoechstens)return hoechstens+1;
  vorvor=vor;vor=zeile;
 }
 return vor[b.length];
}
function wortPasst(wort,text){
 const stelle=text.indexOf(wort);if(stelle>=0)return stelle===0||/[^a-z0-9]/.test(text[stelle-1])?3:2;
 const erlaubt=wort.length<4?0:wort.length<7?1:2;if(!erlaubt)return 0;
 for(const w of text.split(/[^a-z0-9]+/)){
  if(!w)continue;
  for(let l=Math.max(2,wort.length-1);l<=wort.length+1&&l<=w.length+1;l++)if(fehler(wort,w.slice(0,l),erlaubt)<=erlaubt)return 1;
 }
 return 0;
}
/* 0 = passt nicht, 1 = ungefähr, 2 = kommt darin vor, 3 = Wortanfang. Jedes Wort der Suche muss passen. */
function passt(suche,texte){
 const ziel=Array.isArray(texte)?texte:schreibweisen(texte);let bestes=0;
 for(const s of schreibweisen(suche)){
  const woerter=s.split(/[^a-z0-9]+/).filter(Boolean);if(!woerter.length)continue;
  for(const t of ziel)bestes=Math.max(bestes,Math.min(...woerter.map(w=>wortPasst(w,t))));
 }
 return bestes;
}
/* Gute Treffer zuerst. Ungefähre Treffer gibt es nur, wenn nichts genauer passt. */
const merker=new WeakMap();
function finde(liste,suche,text=x=>`${x.name||''} ${x.username||''} ${x.id}`){
 const roh=String(suche||'').trim().toLocaleLowerCase('de');if(!roh)return liste;
 // Andere Schriften und Emojis: einfach nachsehen, ob es im Namen vorkommt.
 if(!schreibweisen(roh).some(s=>/[a-z0-9]/.test(s)))return liste.filter(x=>text(x).toLocaleLowerCase('de').includes(roh));
 const treffer=[];
 for(const x of liste){let t=merker.get(x);if(!t){t=schreibweisen(text(x));merker.set(x,t);}const s=passt(suche,t);if(s)treffer.push([x,s]);}
 const genau=treffer.some(t=>t[1]>1);
 return treffer.filter(t=>!genau||t[1]>1).sort((a,b)=>b[1]-a[1]).map(t=>t[0]);
}

/* --- Zeichen und kleine Texte --- */
const LUPE=svgIcon('<circle cx="11" cy="11" r="6.5"/><path d="m16 16 4.5 4.5"/>'),KREUZ=svgIcon('<path d="m7 7 10 10M17 7 7 17"/>'),PLUS=svgIcon('<path d="M12 5v14M5 12h14"/>');
function suchfeld({id,label,platzhalter='',klasse=''}){return `<div class="ds-suche ${klasse}">${LUPE}<input type="search" id="${esc(id)}" aria-label="${esc(label)}" placeholder="${esc(platzhalter||label)}" autocomplete="off" autocapitalize="none" spellcheck="false" enterkeyhint="search"></div>`;}
function kanalName(ch){
 if(!ch)return '';
 const eltern=String(ch.type||'').includes('thread')&&(guild()?.channels||[]).find(c=>String(c.id)===String(ch.parent));
 return eltern?`${eltern.name} › ${ch.name}`:'#'+ch.name;
}
function wahlName(art,x,id){
 if(!x)return `${{kanal:'Kanal',rolle:'Rolle',person:'Person'}[art]} …${String(id).slice(-4)}`;
 const name=art==='kanal'?kanalName(x):(art==='person'?sichtbar(x.name)||x.username:x.name)||`ohne Namen …${String(id).slice(-4)}`;
 return idFirst()?`${id} · ${name}`:name;
}

/* --- Auswahl nach Namen: gewählte Einträge als kleine Schilder, dazu eine Liste mit Suche ---
   gewaehlt ist ein Set mit IDs als Text und wird direkt geändert; melden() sagt, dass sich etwas geändert hat. */
const ART={
 kanal:{hin:'Kanal auswählen',suche:'Kanal suchen',nix:'Diesen Kanal gibt es nicht.',fehlt:'Kanal nicht dabei?',hilfe:'Link zum Kanal oder die Kanal-ID'},
 rolle:{hin:'Rolle auswählen',suche:'Rolle suchen',nix:'Diese Rolle gibt es nicht.'},
 person:{hin:'Person auswählen',suche:'Name eintippen',nix:'Niemand mit diesem Namen gefunden.'}
};
const HOECHSTENS=60;
function auswahlFeld(ziel,{art,liste,gewaehlt,leerText='',offen=false,gesperrt=false,vonHand=false,melden=()=>{}}){
 const t=ART[art],nr=feldId('wahl');
 ziel.innerHTML=`<div class="wahl ${offen?'wahl-offen':''}"><div class="wahl-chips"></div>${gesperrt?'':`${offen?'':`<button type="button" class="wahl-auf" aria-expanded="false" aria-controls="${nr}">${PLUS}<span>${t.hin}</span></button>`}
 <div class="wahl-feld" id="${nr}" ${offen?'':'hidden'}>${suchfeld({id:nr+'-s',label:t.suche})}<div class="wahl-liste" role="group" aria-label="${t.hin}"></div>
 ${vonHand?`<details class="wahl-hand"><summary>${t.fehlt}</summary><div class="wahl-hand-zeile"><input type="text" class="wahl-id" aria-label="${t.hilfe}" placeholder="${t.hilfe}" autocomplete="off"><button type="button" class="quiet wahl-dazu">Dazu</button></div></details>`:''}
 ${offen?'':'<button type="button" class="wahl-zu">Fertig</button>'}</div>`}</div>`;
 const kasten=ziel.firstElementChild,q=s=>kasten.querySelector(s);
 const eintrag=id=>liste.find(x=>String(x.id)===id);
 function schilder(){
  q('.wahl-chips').innerHTML=[...gewaehlt].map(id=>`<span class="wahl-chip"><span>${esc(wahlName(art,eintrag(id),id))}</span>${gesperrt?'':`<button type="button" data-weg="${esc(id)}" aria-label="${esc(wahlName(art,eintrag(id),id))} wegnehmen">${KREUZ}</button>`}</span>`).join('')||(leerText?`<span class="wahl-leer">${esc(leerText)}</span>`:'');
 }
 function geaendert(){schilder();melden();}
 function malen(){
  const treffer=finde(liste,q('.ds-suche input').value),zeigen=treffer.slice(0,HOECHSTENS);
  q('.wahl-liste').innerHTML=zeigen.map(x=>`<label class="wahl-eintrag"><input type="checkbox" data-id="${esc(x.id)}" ${gewaehlt.has(String(x.id))?'checked':''}><span>${esc(wahlName(art,x,x.id))}</span>${art==='person'&&x.username&&x.username!==String(x.name).toLowerCase()?`<small>${esc(x.username)}</small>`:''}</label>`).join('')||`<p class="wahl-nix">${t.nix}</p>`;
  if(treffer.length>zeigen.length)q('.wahl-liste').insertAdjacentHTML('beforeend',`<p class="wahl-nix">Noch ${number(treffer.length-zeigen.length)} weitere. Tipp den Namen ein, dann findest du sie.</p>`);
 }
 schilder();if(gesperrt)return {malen:schilder};
 if(offen)malen();
 const auf=q('.wahl-auf');
 function klappen(an){q('.wahl-feld').hidden=!an;auf.setAttribute('aria-expanded',String(an));if(an){malen();if(matchMedia('(hover:hover)').matches)q('.ds-suche input').focus({preventScroll:true});}else auf.focus({preventScroll:true});}
 if(auf){auf.onclick=()=>klappen(q('.wahl-feld').hidden);q('.wahl-zu').onclick=()=>klappen(false);}
 q('.ds-suche input').oninput=malen;
 q('.ds-suche input').onkeydown=e=>{
  if(e.key==='Enter'){e.preventDefault();const erste=q('.wahl-eintrag input');if(erste&&e.target.value.trim()){erste.click();e.target.select();}}
  if(e.key==='Escape'&&auf){e.preventDefault();klappen(false);}
 };
 kasten.addEventListener('change',e=>{const id=e.target.dataset?.id;if(!id)return;e.stopPropagation();e.target.checked?gewaehlt.add(id):gewaehlt.delete(id);geaendert();});
 kasten.addEventListener('click',e=>{const b=e.target.closest('[data-weg]');if(!b)return;gewaehlt.delete(b.dataset.weg);const box=kasten.querySelector(`[data-id="${CSS.escape(b.dataset.weg)}"]`);if(box)box.checked=false;geaendert();(q('.wahl-chip button')||auf||q('.ds-suche input')).focus({preventScroll:true});});
 if(vonHand){
  const dazu=()=>{
   const roh=q('.wahl-id').value.trim(),link=roh.match(/^https:\/\/discord\.com\/channels\/(\d+)\/(\d+)(?:\/\d+)?$/);
   if(link&&link[1]!==guildId){toast('Dieser Link gehört zu einem anderen Server.',true);return;}
   const id=link?link[2]:roh;if(!/^\d{15,22}$/.test(id)){toast('Das ist kein Kanal-Link. Er beginnt mit https://discord.com/channels/',true);return;}
   gewaehlt.add(id);q('.wahl-id').value='';malen();geaendert();
  };
  q('.wahl-dazu').onclick=dazu;q('.wahl-id').onkeydown=e=>{if(e.key==='Enter'){e.preventDefault();dazu();}};
 }
 return {malen(){schilder();malen();}};
}

/* Macht aus einem Textfeld mit IDs eine Auswahl nach Namen. Das Feld selbst bleibt (versteckt) im Formular. */
function enhanceIdPickers(){
 for(const input of $$('input[name=allowed]')){
  const huelle=input.closest('.feld');if(input.dataset.enhanced||!huelle)continue;input.dataset.enhanced='true';
  const liste=(guild()?.channels||[]).filter(c=>c.sendable||c.type==='forum');
  // Die Beschriftung zeigt auf ein verstecktes Feld. Als <label> würde ein Klick darauf ins Leere gehen.
  const label=$('label',huelle),titel=document.createElement('span');titel.className='feld-name';titel.id=feldId('titel');titel.textContent=label.textContent;label.replaceWith(titel);
  input.type='hidden';input.removeAttribute('aria-describedby');
  const platz=document.createElement('div');platz.setAttribute('role','group');platz.setAttribute('aria-labelledby',titel.id);input.after(platz);
  const gewaehlt=new Set(input.value.split(/[\s,;]+/).filter(Boolean));
  auswahlFeld(platz,{art:'kanal',liste,gewaehlt,gesperrt:input.disabled,vonHand:true,leerText:'In allen Kanälen',
   melden(){input.value=[...gewaehlt].join(', ');input.dispatchEvent(new Event('change',{bubbles:true}));}});
 }
}

/* --- Mitglieder --- */
function memberMatches(member,roleIds,category,mode){
 if(category==='admins'&&!member.admin)return false;
 if(category==='bots'&&!member.bot)return false;
 if(category==='people'&&member.bot)return false;
 const owned=(member.role_ids||[]).map(String);
 return !roleIds.length||(mode==='all'?roleIds.every(id=>owned.includes(id)):roleIds.some(id=>owned.includes(id)));
}
const leute=n=>n===1?'1 Person':`${number(n)} Leute`;
function communityMembers(){
 const g=guild(),alle=g.members||[],serverId=String(g.id),gewaehlt=new Set(),handy=matchMedia('(max-width:800px),(max-height:520px) and (pointer:coarse)').matches;
 const rollen=(g.roles||[]).filter(r=>String(r.id)!==serverId),rolle=new Map(rollen.map(r=>[String(r.id),r])),anzahl=new Map();
 for(const m of alle)for(const id of m.role_ids||[])anzahl.set(String(id),(anzahl.get(String(id))||0)+1);
 const erste=handy?25:100;let zeigen=erste;
 const gesamt=g.member_count??g.stats?.members??alle.length;
 $('#content').innerHTML=`<div class="ds-mitglieder"><section class="panel ds-leute"><div class="ds-kopf">${suchfeld({id:'member-search',label:'Wen suchst du?',platzhalter:'Name eintippen'})}</div>
 ${aufklapp('Filtern',`<div class="ds-stuecke" role="group" aria-label="Wen zeigen?">${[['all','Alle'],['people','Nur Menschen'],['bots','Nur Bots'],['admins','Nur Admins']].map(([v,l],i)=>`<label class="ds-stueck"><input type="radio" name="member-category" value="${v}" ${i?'':'checked'}><span>${l}</span></label>`).join('')}</div>
  <p class="feld-name" id="rollen-filter">Nur Leute mit diesen Rollen</p><div id="role-filters" role="group" aria-labelledby="rollen-filter"></div>
  <div id="role-match-zeile" class="ds-stuecke" role="group" aria-label="Bei mehreren Rollen" hidden>${[['any','Eine davon reicht'],['all','Alle Rollen zusammen']].map(([v,l],i)=>`<label class="ds-stueck"><input type="radio" name="role-match" value="${v}" ${i?'':'checked'}><span>${l}</span></label>`).join('')}</div>`,{klasse:'ds-filter',rechts:'<span id="filter-stand"></span>'})}
 <p class="ds-treffer" role="status"><span id="member-count"></span> <button type="button" class="textknopf" id="role-filter-reset" hidden>Alle zeigen</button></p>
 <ul id="member-list" class="ds-personen"></ul><button type="button" class="quiet ds-mehr" id="member-more" hidden>Mehr anzeigen</button>
 ${alle.length<gesamt?`<p class="small muted" id="member-loading-note">Geladen sind ${number(alle.length)} von ${number(gesamt)} Leuten. Der Bot liest die Liste noch ein. Lade die Seite später neu.</p>`:''}</section>
 <section class="panel ds-rollen"><h2>Rollen</h2><p class="small muted">Tipp auf eine Rolle. Dann siehst du nur diese Leute.</p><ul id="role-list"></ul></section></div>`;
 const radio=name=>$(`input[name="${name}"]:checked`).value;
 const wahl=auswahlFeld($('#role-filters'),{art:'rolle',liste:rollen,gewaehlt,leerText:'Alle Rollen',melden:neu});
 function rollenListe(){
  $('#role-list').innerHTML=rollen.map(r=>{const id=String(r.id),an=gewaehlt.has(id);return `<li><button type="button" class="ds-rolle ${an?'an':''}" data-rolle="${esc(id)}" aria-pressed="${an}"><span>${esc(r.name)}</span><small>${leute(anzahl.get(id)||0)}</small></button><button type="button" class="identity-id" data-copy-id="${esc(id)}" aria-label="Discord-ID von ${esc(r.name)} kopieren" title="Discord-ID kopieren">ID</button></li>`;}).join('')||'<li class="muted">Noch keine Rollen.</li>';
 }
 function malen(){
  const suche=$('#member-search').value.trim(),art=radio('member-category'),modus=radio('role-match'),ids=[...gewaehlt];
  const liste=finde(alle.filter(m=>memberMatches(m,ids,art,modus)),suche),filter=(art!=='all'?1:0)+ids.length;
  $('#member-list').innerHTML=liste.slice(0,zeigen).map(m=>{
   const eigene=(m.role_ids||[]).map(String).filter(id=>rolle.has(id)),nutzer=m.username&&m.username.toLowerCase()!==String(m.name).toLowerCase()?m.username:'';
   return `<li><span class="ds-bild" aria-hidden="true">${esc(ersterBuchstabe(sichtbar(m.name)||m.username))}</span><div><div class="ds-person">${identity(sichtbar(m.name)||m.username,m.id)}${nutzer&&sichtbar(m.name)?`<small class="muted">${esc(nutzer)}</small>`:''}</div>${m.admin||m.bot||eigene.length?`<div class="ds-tags">${m.bot?'<span class="ds-tag ds-tag-bot">Bot</span>':''}${m.admin?'<span class="ds-tag ds-tag-admin">Admin</span>':''}${eigene.slice(0,4).map(id=>`<span class="ds-tag">${esc(rolle.get(id).name)}</span>`).join('')}${eigene.length>4?`<span class="ds-tag">+${eigene.length-4}</span>`:''}</div>`:''}</div></li>`;}).join('')||'<li class="ds-niemand">Hier ist niemand. Schreib den Namen anders oder nimm den Filter weg.</li>';
  $('#member-count').textContent=liste.length===alle.length?`${leute(alle.length)}`:`${leute(liste.length)} von ${number(alle.length)}`;
  $('#member-more').hidden=liste.length<=zeigen;$('#member-more').textContent=`Mehr anzeigen (noch ${number(liste.length-zeigen)})`;
  $('#role-filter-reset').hidden=!filter&&!suche;$('#filter-stand').textContent=filter?(filter===1?'1 Filter an':`${filter} Filter an`):'';
  $('#role-match-zeile').hidden=ids.length<2;
 }
 function neu(){zeigen=erste;rollenListe();malen();}
 $('#member-search').oninput=()=>{zeigen=erste;malen();};
 $$('input[type=radio]',$('#content')).forEach(r=>r.onchange=neu);
 $('#member-more').onclick=()=>{zeigen+=100;malen();};
 $('#role-list').onclick=e=>{const b=e.target.closest('[data-rolle]');if(!b)return;const id=b.dataset.rolle;gewaehlt.has(id)?gewaehlt.delete(id):gewaehlt.add(id);wahl.malen();neu();$(`[data-rolle="${CSS.escape(id)}"]`)?.focus({preventScroll:true});if(handy&&gewaehlt.has(id))$('.ds-leute').scrollIntoView({block:'start'});};
 $('#role-filter-reset').onclick=()=>{gewaehlt.clear();$('#member-search').value='';$('input[name="member-category"][value=all]').checked=true;wahl.malen();neu();$('#member-search').focus({preventScroll:true});};
 neu();
}

/* Von den anderen Discord-Seiten mitbenutzt (discord-seiten.js, xp.js). */
enhanceIdPickers.teile={passt,suchfeld,auswahlFeld,kanalName,leute};
Object.assign(window,{enhanceIdPickers,communityMembers});
})();
