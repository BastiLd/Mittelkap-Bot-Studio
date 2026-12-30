/* XP & Events: Punkte vergeben und Doppel-XP. Server und Bot prüfen jeden Auftrag noch einmal. */
(function(){
'use strict';
const {auswahlFeld,leute}=enhanceIdPickers.teile;
let reiter='punkte';
const jetzt=()=>Date.now()/1000;
const wann=s=>{const d=new Date(s*1000),tag=x=>new Date(x.getFullYear(),x.getMonth(),x.getDate()).getTime(),weit=Math.round((tag(d)-tag(new Date()))/864e5),uhr=d.toLocaleTimeString('de-AT',{hour:'2-digit',minute:'2-digit'});return `${weit===0?'heute':weit===1?'morgen':weit===-1?'gestern':d.toLocaleDateString('de-AT',{weekday:'short',day:'numeric',month:'numeric',...(Math.abs(weit)>300?{year:'numeric'}:{})})} um ${uhr}`;};
const dauer=s=>{const m=Math.round(s/60);if(m<60)return m===1?'1 Minute':`${m} Minuten`;const h=Math.round(m/60);if(h<48)return h===1?'1 Stunde':`${number(h)} Stunden`;const t=Math.round(h/24);return `${number(t)} Tage`;};
const malText=f=>f===2?'doppelt so viele Punkte':f===3?'dreimal so viele Punkte':`${number(f)}-mal so viele Punkte`;
const aufzaehlen=a=>a.length<2?a[0]||'':a.slice(0,-1).join(', ')+' und '+a.at(-1);
const PFEIL=svgIcon('<path d="m12 3 2.7 5.6 6.1.8-4.5 4.2 1.1 6.1L12 16.8l-5.4 2.9 1.1-6.1-4.5-4.2 6.1-.8z"/>'),BLITZ=svgIcon('<path d="M13 3 5 13.5h6L10 21l8.5-11H12z"/>');
const stuecke=(name,liste,an,titel)=>`<div class="feld"><div class="feld-kopf"><span class="feld-name" id="xp-${name}">${esc(titel)}</span></div><div class="ds-stuecke" role="radiogroup" aria-labelledby="xp-${name}">${liste.map(([v,l])=>`<label class="ds-stueck"><input type="radio" name="${name}" value="${esc(v)}" ${String(v)===String(an)?'checked':''}><span>${esc(l)}</span></label>`).join('')}</div></div>`;

function xpPage(){
 // Punkte zählt nur Jarvis. Diese Seite hat keine Bot-Auswahl, deshalb wird hier still umgeschaltet.
 if(bot!=='jarvis'){
  // Ist Jarvis hier nicht dabei, würde render() sofort zurück zu Ultron springen und dann wieder hierher.
  if(!data.bots.find(b=>b.bot==='jarvis')?.guilds?.some(x=>String(x.id)===guildId)){$('#content').innerHTML=`<div class="panel">${leer('Hier fehlt Jarvis','Punkte zählt nur Jarvis. Er ist auf diesem Server noch nicht dabei oder war noch nie an.',{pose:'denken'})}</div>`;return;}
  bot='jarvis';render();return;
 }
 const g=guild(),state=g.xp_admin||{},menschen=(g.members||[]).filter(m=>!m.bot),/* Solange der Bot die Liste noch einliest, stimmt die Zahl nicht. */vollstaendig=!(g.member_sync?.cached<g.member_sync?.expected),rollen=g.roles||[],an=!!currentBot().online;
 const boosts=state.boosts||[],aktiv=boosts.filter(b=>!b.cancelled&&jetzt()<b.ends).sort((a,b)=>a.starts-b.starts),vorbei=boosts.filter(b=>!aktiv.includes(b)),aenderungen=state.adjustments||[];
 const geben=can('manage.xp.geben'),nehmen=can('manage.xp.nehmen'),events=can('manage.xp.booster');
 const fuerWen=b=>b.scope==='all'?'alle':aufzaehlen(b.targets.slice(0,3).map(id=>(b.scope==='roles'?rollen:g.members||[]).find(x=>String(x.id)===String(id))?.name||'jemand, der nicht mehr da ist'))+(b.targets.length>3?` und ${b.targets.length-3} weitere`:'');
 const wem=art=>`<div class="feld"><div class="feld-kopf"><span class="feld-name" id="wem-${art}">${art==='punkte'?'Wer?':'Für wen?'}</span></div><div class="ds-stuecke" role="radiogroup" aria-labelledby="wem-${art}">${(art==='punkte'?['members','roles','all']:['all','roles','members']).map(v=>[v,{members:'Bestimmte Leute',roles:'Eine Rolle',all:'Alle'}[v]]).map(([v,l])=>`<label class="ds-stueck"><input type="radio" name="scope" value="${v}" ${v===(art==='punkte'?'members':'all')?'checked':''}><span>${l}</span></label>`).join('')}</div><div data-wahl="members"></div><div data-wahl="roles"></div></div>`;
 const abschluss=(id,text)=>`<aside class="ds-ergebnis"><h3>Das passiert</h3><p class="ds-satz" id="${id}" aria-live="polite"></p><button class="primary">${text}</button>${an?'':'<p class="ds-hinweis">Jarvis ist gerade aus. Punkte gehen erst, wenn er wieder läuft.</p>'}</aside>`;
 $('#content').innerHTML=`${aktiv.length?`<section class="panel ds-events"><h2>${aktiv.some(b=>jetzt()>=b.starts)?'Läuft gerade':'Bald geht es los'}</h2><ul>${aktiv.map(b=>{const laeuft=jetzt()>=b.starts;return `<li>${`<span class="ds-kachel ${laeuft?'an':''}">${BLITZ}</span>`}<div><strong>${esc(b.name)}</strong><span>${laeuft?`Läuft noch ${esc(dauer(b.ends-jetzt()))}, bis ${esc(wann(b.ends))}.`:`Startet ${esc(wann(b.starts))} und endet ${esc(wann(b.ends))}.`} ${esc(malText(b.factor)[0].toUpperCase()+malText(b.factor).slice(1))} für ${esc(fuerWen(b))}.</span></div><button type="button" class="quiet" data-cancel-boost="${esc(b.id)}" ${events?'':'disabled'}>Beenden</button></li>`;}).join('')}</ul>${events?'':'<p class="small muted">Beenden darfst du das nicht. Basti kann es dir freigeben.</p>'}</section>`:''}
 <div class="ds-reiter" role="tablist" aria-label="Was möchtest du tun?">${[['punkte','Punkte vergeben','Jemandem Punkte geben oder wegnehmen.',PFEIL],['event','Doppel-XP starten','Eine Zeit lang gibt es mehr Punkte.',BLITZ]].map(([k,t,x,i])=>`<button type="button" role="tab" id="reiter-${k}" data-reiter="${k}" aria-controls="blatt-${k}"><span class="ds-kachel">${i}</span><span><strong>${t}</strong><small>${x}</small></span></button>`).join('')}</div>
 <section class="panel" id="blatt-punkte" role="tabpanel" aria-labelledby="reiter-punkte"><form id="xp-form" class="ds-xp" novalidate><div class="ds-fragen">
  ${stuecke('operation',[['add','Dazugeben'],['remove','Abziehen'],['set','Genau festlegen']],geben||!nehmen?'add':'remove','Was möchtest du tun?')}
  <div class="feld"><div class="feld-kopf"><label for="xp-amount">Wie viele Punkte?</label></div><div class="ds-schnell"><input id="xp-amount" name="amount" type="number" inputmode="numeric" min="0" max="1000000000" step="1" value="100">${[100,500,1000].map(n=>`<button type="button" class="ds-vorschlag" data-setze="amount" data-wert="${n}">${number(n)}</button>`).join('')}</div></div>
  ${wem('punkte')}
  <div class="feld"><div class="feld-kopf"><label for="xp-reason">Warum?</label></div><input id="xp-reason" name="reason" type="text" maxlength="300" placeholder="Zum Beispiel: Event gewonnen" autocomplete="off"><div class="ds-schnell">${['Event gewonnen','Danke fürs Helfen','Community-Tag'].map(t=>`<button type="button" class="ds-vorschlag" data-setze="reason" data-wert="${esc(t)}">${esc(t)}</button>`).join('')}</div></div></div>${abschluss('xp-audience','Weiter')}</form></section>
 <section class="panel" id="blatt-event" role="tabpanel" aria-labelledby="reiter-event"><form id="boost-form" class="ds-xp" novalidate><div class="ds-fragen">
  ${stuecke('staerke',[['1.5','1,5-mal'],['2','Doppelt'],['3','Dreifach'],['x','Andere Zahl']],'2','Wie viele Punkte gibt es?')}
  <div class="feld" data-zeige="staerke" hidden><div class="feld-kopf"><label for="xp-factor">Wie viel mal so viel?</label></div><div class="feld-einheit"><input id="xp-factor" name="factor" type="number" inputmode="decimal" min="1.1" max="10" step="any" value="2"><span>mal</span></div><small>Von 1,1 bis 10.</small></div>
  ${stuecke('beginn',[['jetzt','Jetzt gleich'],['spaeter','Später']],'jetzt','Wann geht es los?')}
  <div class="feld" data-zeige="beginn" hidden><div class="feld-kopf"><label for="xp-starts">Tag und Uhrzeit</label></div><input id="xp-starts" name="starts" type="datetime-local"></div>
  ${stuecke('lang',[['2','2 Stunden'],['4','4 Stunden'],['24','1 Tag'],['48','2 Tage'],['168','1 Woche'],['x','Andere Zeit']],'24','Wie lange?')}
  <div class="feld" data-zeige="lang" hidden><div class="feld-kopf"><label for="xp-hours">Wie viele Stunden?</label></div><div class="feld-einheit"><input id="xp-hours" name="hours" type="number" inputmode="decimal" min="0.1" max="8784" step="any" value="12"><span>Stunden</span></div></div>
  ${wem('event')}
  ${aufklapp('Name und Notiz',`${feld({name:'event_name',label:'Name',wert:'Doppel-XP',hinweis:'So heißt es hier in der Liste.',attr:'maxlength="80"'})}${feld({name:'reason',label:'Notiz für dich',platzhalter:'Zum Beispiel: Community-Tag',attr:'maxlength="300"'})}`)}</div>${abschluss('boost-satz','Weiter')}</form></section>
 ${aufklapp('Was bisher passiert ist',`${aenderungen.length?`<h3>Punkte</h3><ul class="ds-verlauf">${aenderungen.map(a=>`<li><details><summary><strong>${esc({add:`${a.delta>=0?'+':''}${number(a.delta)} Punkte`,remove:`${number(a.delta)} Punkte`,set:'Neu festgelegt'}[a.operation]||'Geändert')}</strong> für ${leute(a.count)}<small>${esc(a.reason)} · ${esc(vorZeit(a.created))} · ${esc(a.actor)}</small></summary><ul>${(a.changes||[]).map(c=>`<li>${identity(c.name,c.id)}<span>${number(c.before)} → ${number(c.after)}</span></li>`).join('')}</ul>${a.count>(a.changes||[]).length?`<p class="small muted">und ${number(a.count-a.changes.length)} weitere</p>`:''}</details></li>`).join('')}</ul>`:''}
  ${vorbei.length?`<h3>Frühere Events</h3><ul class="ds-verlauf">${vorbei.map(b=>`<li><strong>${esc(b.name)}</strong><small>${esc(wann(b.starts))} bis ${esc(wann(b.ends))} · ${esc(malText(b.factor))} für ${esc(fuerWen(b))}${b.cancelled?' · früher beendet':''} · ${esc(b.actor)}</small></li>`).join('')}</ul>`:''}
  ${!aenderungen.length&&!vorbei.length?'<p class="muted">Noch nichts. Hier steht später, wer wann Punkte bekommen hat.</p>':''}`,{rechts:aenderungen.length+vorbei.length?String(aenderungen.length+vorbei.length):''})}
 ${aufklapp('Gut zu wissen',`<ul class="ds-punkte"><li>Punkte (XP) bekommen deine Leute fürs Schreiben und fürs Reden im Sprachchat.</li><li>Wer genug Punkte hat, steigt eine Stufe auf.</li><li>Doppel-XP gilt nur für neue Punkte. Punkte, die du von Hand gibst, werden nicht verdoppelt.</li><li>Laufen zwei Events gleichzeitig, zählt das stärkere.</li><li>Bots bekommen nie Punkte. Unter 0 geht es nicht.</li><li>Rollen, die jemand schon bekommen hat, bleiben auch beim Abziehen.</li></ul>`)}`;

 function zeige(k,fokus){reiter=k;$$('[data-reiter]').forEach(b=>{const on=b.dataset.reiter===k;b.setAttribute('aria-selected',String(on));b.tabIndex=on?0:-1;if(on&&fokus)b.focus();$('#blatt-'+b.dataset.reiter).hidden=!on;});}
 $$('[data-reiter]').forEach(b=>{b.onclick=()=>zeige(b.dataset.reiter);b.onkeydown=e=>{if(['ArrowLeft','ArrowRight'].includes(e.key)){e.preventDefault();zeige(b.dataset.reiter==='punkte'?'event':'punkte',true);}};});zeige(events&&!geben&&!nehmen?'event':reiter);

 /* Wer ist gemeint? Leute und Rollen behalten jeweils ihre eigene Auswahl. */
 function ziele(form,satz){
  const wahl={members:new Set(),roles:new Set()},scope=()=>form.elements.scope.value;
  for(const art of ['members','roles'])auswahlFeld($(`[data-wahl=${art}]`,form),{art:art==='members'?'person':'rolle',liste:art==='members'?menschen:rollen,gewaehlt:wahl[art],offen:true,melden:satz});
  const umschalten=()=>{for(const art of ['members','roles'])$(`[data-wahl=${art}]`,form).hidden=scope()!==art;satz();};
  form.elements.scope.forEach(r=>r.onchange=umschalten);
  return {umschalten,scope,ids:()=>scope()==='all'?[]:[...wahl[scope()]],
   gemeint:()=>menschen.filter(m=>scope()==='all'||scope()==='members'&&wahl.members.has(String(m.id))||scope()==='roles'&&(m.role_ids||[]).some(id=>wahl.roles.has(String(id)))),
   namen(){const l=scope()==='members'?menschen:rollen,n=this.ids().map(id=>l.find(x=>String(x.id)===id)?.name||'jemand');return aufzaehlen(n.length>4?[...n.slice(0,3),`${n.length-3} weitere`]:n);}};
 }
 const fehlt=text=>({fehlt:text});

 /* Punkte vergeben */
 const f=$('#xp-form');
 function punkte(){
  const op=f.elements.operation.value,roh=f.elements.amount.value,n=Number(roh),ids=wer.ids(),scope=wer.scope(),anzahl=wer.gemeint().length,grund=f.elements.reason.value.trim();
  if(roh===''||!Number.isInteger(n)||n<0||n>1e9)return {...fehlt('Trag ein, wie viele Punkte es sind.'),feld:f.elements.amount};
  if(scope!=='all'&&!ids.length)return {...fehlt(scope==='members'?'Wähle noch aus, wer gemeint ist.':'Wähle noch eine Rolle aus.'),feld:$(`[data-wahl=${scope}] input[type=search]`,f)};
  if(!anzahl&&scope!=='all')return {...fehlt('Diese Rolle hat gerade niemand.'),feld:$('[data-wahl=roles] input[type=search]',f)};
  const einer=scope==='members'&&ids.length===1,je=einer?'':'je ',p=`${je}${n===1?'1 Punkt':number(n)+' Punkte'}`;
  const wir=scope==='all'?(anzahl&&vollstaendig?`Alle ${number(anzahl)} Leute auf dem Server`:'Alle Leute auf dem Server'):scope==='roles'?`Alle mit ${ids.length===1?'der Rolle':'einer der Rollen'} ${wer.namen()}`:wer.namen();
  const satz={add:`${wir} ${einer?'bekommt':'bekommen'} ${p} dazu.`,remove:`${wir} ${einer?'verliert':'verlieren'} ${p}. Unter 0 geht es nicht.`,set:`${wir} ${einer?'hat':'haben'} danach genau ${p}. Der alte Stand ist dann weg.`}[op]+(scope==='roles'?` Das ${anzahl===1?'ist gerade 1 Person':`sind gerade ${number(anzahl)} Leute`}.`:'');
  if(grund.length<3)return {satz,fehlt:'Schreib noch kurz dazu, warum.',feld:f.elements.reason};
  return {satz,payload:{operation:op,scope,targets:ids,reason:grund,confirm:true,amount:n}};
 }
 const malen=(el,r)=>{el.innerHTML=`${r.satz?`<span>${esc(r.satz)}</span>`:''}${r.fehlt?`<span class="ds-fehlt">${esc(r.fehlt)}</span>`:''}`;};
 const wer=ziele(f,()=>wer&&malen($('#xp-audience'),punkte()));

 /* Doppel-XP */
 const b=$('#boost-form'),spaeter=new Date(Date.now()+36e5);spaeter.setMinutes(0,0,0);spaeter.setHours(spaeter.getHours()+1);
 b.elements.starts.value=new Date(spaeter-spaeter.getTimezoneOffset()*6e4).toISOString().slice(0,16);
 function event(){
  const eigene=b.elements.staerke.value==='x',faktor=Number(eigene?b.elements.factor.value:b.elements.staerke.value),stunden=Number(b.elements.lang.value==='x'?b.elements.hours.value:b.elements.lang.value),sofort=b.elements.beginn.value==='jetzt',scope=fuer.scope(),ids=fuer.ids();
  if(!(faktor>=1.1&&faktor<=10))return {...fehlt('Trag eine Zahl von 1,1 bis 10 ein.'),feld:b.elements.factor};
  const starts=sofort?jetzt():new Date(b.elements.starts.value).getTime()/1000;
  if(!Number.isFinite(starts))return {...fehlt('Wähle noch Tag und Uhrzeit.'),feld:b.elements.starts};
  if(!sofort&&starts<jetzt()-60)return {...fehlt('Diese Zeit ist schon vorbei.'),feld:b.elements.starts};
  if(starts>jetzt()+366*86400)return {...fehlt('Das ist zu weit weg. Höchstens ein Jahr im Voraus.'),feld:b.elements.starts};
  if(!(stunden>=.1&&stunden<=8784))return {...fehlt('Trag ein, wie viele Stunden es dauert.'),feld:b.elements.hours};
  if(scope!=='all'&&!ids.length)return {...fehlt(scope==='members'?'Wähle noch aus, wer mehr Punkte bekommt.':'Wähle noch eine Rolle aus.'),feld:$(`[data-wahl=${scope}] input[type=search]`,b)};
  const ends=starts+stunden*3600,name=b.elements.event_name.value.trim(),notiz=b.elements.reason.value.trim();
  if(!name)return {...fehlt('Gib dem Event einen Namen.'),feld:b.elements.event_name};
  const einer=scope==='members'&&ids.length===1,wir=scope==='all'?'alle':scope==='roles'?`alle mit ${ids.length===1?'der Rolle':'einer der Rollen'} ${fuer.namen()}`:fuer.namen();
  return {satz:`${sofort?'Ab sofort':'Ab '+wann(starts)} ${einer?'bekommt':'bekommen'} ${wir} ${malText(faktor)}. Das geht bis ${wann(ends)}.`,sofort,stunden,payload:{operation:'boost',scope,targets:ids,reason:notiz.length>=3?notiz:`Event: ${name}`,confirm:true,name,factor:faktor,starts,ends}};
 }
 const fuer=ziele(b,()=>fuer&&malen($('#boost-satz'),event()));
 const zusatz=()=>{for(const [n,w] of [['staerke','x'],['beginn','spaeter'],['lang','x']])$(`[data-zeige=${n}]`,b).hidden=b.elements[n].value!==w;};

 for(const [form,neu] of [[f,()=>malen($('#xp-audience'),punkte())],[b,()=>{zusatz();malen($('#boost-satz'),event());}]]){
  form.addEventListener('input',neu);form.addEventListener('change',neu);
  $$('[data-setze]',form).forEach(k=>k.onclick=()=>{form.elements[k.dataset.setze].value=k.dataset.wert;neu();});
 }
 zusatz();wer.umschalten();fuer.umschalten();

 async function abschicken(lesen,titel,ja,knopf){
  let r=lesen();
  if(r.fehlt){if(r.feld){for(let d=r.feld.closest('details');d;d=d.parentElement.closest('details'))d.open=true;r.feld.focus({preventScroll:true});r.feld.scrollIntoView({block:'center'});}throw Error(r.fehlt);}
  if(!an)throw Error('Jarvis ist gerade aus. Punkte gehen erst, wenn er wieder läuft.');
  if(!await ask(titel,r.satz,ja))return;
  // „Jetzt gleich“ meint den Moment der Zustimmung, nicht den Moment, in dem die Frage aufging.
  if(r.sofort){r.payload.starts=jetzt();r.payload.ends=r.payload.starts+r.stunden*3600;}
  await action('xp',r.payload,knopf);if(page==='xp')render();
 }
 // „Genau festlegen“ kann mehr oder weniger bedeuten. Dafür braucht man beides.
 if(teileSperren(f,[['[name=operation][value=add]','manage.xp.geben'],['[name=operation][value=remove]','manage.xp.nehmen']],'Was grau ist, darfst du nicht. Basti kann es dir freigeben.')&&!(geben&&nehmen))$('[name=operation][value=set]',f).disabled=true;
 if(!events)formSperren(b);
 bindForm(f,(form,knopf)=>abschicken(punkte,'Stimmt das so?',{add:'Punkte geben',remove:'Punkte abziehen',set:'Punkte festlegen'}[form.elements.operation.value],knopf));
 bindForm(b,(form,knopf)=>abschicken(event,'Stimmt das so?','Doppel-XP starten',knopf));
 $$('[data-cancel-boost]').forEach(k=>k.onclick=async()=>{const e=aktiv.find(x=>String(x.id)===k.dataset.cancelBoost);try{if(await ask(`„${e.name}“ beenden?`,'Ab dann gibt es wieder normal viele Punkte. Was deine Leute schon bekommen haben, bleibt.','Beenden')){await action('xp',{operation:'cancel_boost',boost_id:k.dataset.cancelBoost,confirm:true},k);if(page==='xp')render();}}catch(err){toast(err.message,true);}});
}
window.xpPage=xpPage;
})();
