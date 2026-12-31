/* Eine Stimme für die ganze Website. Der Server spricht die Sätze (stimme_api.py), damit Jarvis und Ultron überall gleich klingen.
   Kann er gerade nicht, liest das Gerät vor, und zwar mit der besten deutschen Stimme, die es hat.
   Stimme.lies([{wer:'jarvis',text:'…'}],{ende,stumm}): ende kommt immer genau einmal, stumm nur, wenn kein Ton zu hören ist. */
(function(){
'use strict';
const redner='speechSynthesis' in window&&'SpeechSynthesisUtterance' in window?window.speechSynthesis:null,STILLE='/static/stille.wav';
let lauf=null,ton=null,frei=false,rednerFrei=false,sperre=0;
if(redner){redner.getVoices();redner.addEventListener?.('voiceschanged',()=>redner.getVoices());}

/* Punkte in Zahlen und Adressen trennen keinen Satz. */
function saetzeVon(text){
 const aus=[];
 for(const roh of String(text||'').replace(/[„“”]/g,'').replace(/\s+/g,' ').replace(/([.!?:…]) /g,'$1\n').split('\n')){
  let s=roh.trim();
  while(s.length>300){const n=Math.max(s.lastIndexOf(', ',300),s.lastIndexOf(' ',300));if(n<40)break;aus.push(s.slice(0,n+1).trim());s=s.slice(n+1).trim();}
  if(/[\p{L}\p{N}]/u.test(s))aus.push(s.slice(0,400));
 }
 return aus;
}

/* --- Stimme vom Gerät: neuere Stimmen klingen viel besser als die alten eingebauten --- */
const TIEF=/stefan|conrad|killian|markus|martin|viktor|yannick|klaus|ralf|florian|bernd|christoph|jonas|\bmale|männlich/i;
const rang=v=>(/natural|neural|siri|premium|enhanced|erweitert|verbessert/i.test(v.name+v.voiceURI)?8:0)+(/google|online/i.test(v.name)?4:0)+(/^de[-_]de/i.test(v.lang)?2:0)-(/hedda|eloquence|espeak|compact|grandma|grandpa|rocko|shelley|sandy|flo\b|eddy|reed/i.test(v.name+v.voiceURI)?6:0);
function geraetestimme(wer){
 const alle=(redner?.getVoices()||[]).filter(v=>/^de([-_]|$)/i.test(v.lang)).sort((a,b)=>rang(b)-rang(a)),eins=alle[0]||null;
 if(wer!=='ultron')return {v:eins,hoehe:1.05,tempo:1};
 const zwei=alle.find(v=>v!==eins&&TIEF.test(v.name)&&rang(v)>=rang(eins)-4);
 return zwei?{v:zwei,hoehe:.85,tempo:.95}:{v:eins,hoehe:.55,tempo:.95};
}
function geraet(l){
 if(lauf!==l)return;const satz=l.saetze[l.i];if(!satz){fertig(l);return;}
 if(!redner){fertig(l,true);return;}
 const u=new SpeechSynthesisUtterance(satz.text),{v,hoehe,tempo}=geraetestimme(satz.wer);u.lang='de-DE';if(v)u.voice=v;u.rate=tempo;u.pitch=hoehe;l.alle.push(u);let los=false,vorbei=false;
 const weiter=()=>{if(vorbei||lauf!==l)return;vorbei=true;clearTimeout(l.uhr);l.i++;geraet(l);};
 u.onstart=()=>{if(vorbei||lauf!==l)return;los=true;clearTimeout(l.uhr);l.uhr=setTimeout(weiter,4000+satz.text.length*140);};
 u.onend=weiter;u.onerror=e=>{if(!vorbei&&lauf===l)fertig(l,!['canceled','interrupted'].includes(e.error));};
 // Am iPhone mit Stumm-Schalter fängt es nie an und meldet auch keinen Fehler.
 clearTimeout(l.uhr);l.uhr=setTimeout(()=>{if(!los&&lauf===l)fertig(l,true);},2600);
 redner.speak(u);
}

/* --- Stimme vom Server --- */
/* Browser spielen Ton nur nach einem Druck. Darum fängt beim Drücken sofort ein stiller Ton an, danach darf derselbe Spieler alles. */
function wecken(){
 // Dasselbe gilt am iPhone für die Stimme vom Gerät. Ohne diesen lautlosen Anfang bliebe sie stumm, wenn der Server zu lange braucht.
 if(redner&&!rednerFrei&&(!navigator.userActivation||navigator.userActivation.isActive)){rednerFrei=true;const u=new SpeechSynthesisUtterance(' ');u.lang='de-DE';u.volume=0;redner.speak(u);}
 if(!ton){ton=new Audio();ton.preload='auto';}
 if(frei||lauf?.spielt)return;ton.src=STILLE;ton.play()?.then(()=>{frei=true;},()=>{/* ohne Druck: später noch einmal */});
}
async function hole(satz,signal){
 if(Date.now()<sperre)return null;
 try{
  const r=await fetch('/api/stimme',{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json','X-CSRF-Token':csrf},body:JSON.stringify(satz),signal});
  if(r.status===422)return '';
  if(!r.ok)throw 0;return (await r.json()).id||null;
 }catch(e){if(!signal.aborted)sperre=Date.now()+60000;return null;}
}
const holen=(l,i)=>l.saetze[i]?l.toene[i]??=hole(l.saetze[i],l.weg.signal):null;
async function server(l){
 if(lauf!==l)return;if(!l.saetze[l.i]){fertig(l);return;}
 // Der erste Satz muss schnell kommen, bei den nächsten ist schon vorgearbeitet.
 const id=await Promise.race([holen(l,l.i),new Promise(r=>{l.uhr=setTimeout(()=>r(null),l.i?12000:5000);})]);clearTimeout(l.uhr);
 if(lauf!==l)return;
 if(id===''){l.i++;server(l);return;}
 if(!id){aufsGeraet(l);return;}
 let vorbei=false;const ende=was=>{if(vorbei||lauf!==l)return;vorbei=true;clearTimeout(l.uhr);l.spielt=false;los();was();};
 const wache=()=>{clearTimeout(l.uhr);l.uhr=setTimeout(()=>ende(()=>aufsGeraet(l)),6000);};
 l.spielt=true;ton.onended=()=>ende(()=>{l.i++;server(l);});ton.onerror=()=>ende(()=>aufsGeraet(l));ton.ontimeupdate=wache;wache();
 ton.src='/api/stimme/'+id;holen(l,l.i+1);
 try{await ton.play();frei=true;
  // Pause von außen: Kopfhörer raus, Medientaste, ein Anruf. Dann soll niemand weiterreden.
  if(lauf===l&&!vorbei)ton.onpause=()=>{if(!ton.ended)ende(()=>fertig(l));};
 }catch(e){if(e.name==='NotAllowedError')ende(()=>fertig(l));else if(e.name!=='AbortError')ende(()=>aufsGeraet(l));}
}
const los=()=>{if(ton)ton.onended=ton.onerror=ton.ontimeupdate=ton.onpause=null;};
function aufsGeraet(l){l.spielt=false;los();ton?.pause();redner?.cancel();clearTimeout(l.uhr);l.uhr=setTimeout(()=>geraet(l),140);}

function fertig(l,still){
 if(lauf!==l)return;lauf=null;clearTimeout(l.uhr);l.weg.abort();los();ton?.pause();redner?.cancel();
 l.ende?.();if(still)l.stumm?.();
}
function stopp(){if(lauf)fertig(lauf);}
function lies(teile,{ende,stumm}={}){
 stopp();const saetze=teile.flatMap(({wer,text})=>saetzeVon(text).map(t=>({wer:wer==='ultron'?'ultron':'jarvis',text:t})));if(!saetze.length){ende?.();return;}
 wecken();const l=lauf={saetze,i:0,toene:[],alle:[],weg:new AbortController(),ende,stumm,uhr:0};server(l);
}
// Wer sich alles vorlesen lässt, bekommt den Ton schon beim ersten Druck freigeschaltet.
document.addEventListener('click',()=>{try{if(!frei&&!lauf&&localStorage.getItem('helfer-immer-vorlesen')==='1')wecken();}catch(e){/* Privater Modus */}},true);
window.Stimme={geht:'Audio' in window||!!redner,lies,stopp,laeuft:()=>!!lauf,saetzeVon};
})();
