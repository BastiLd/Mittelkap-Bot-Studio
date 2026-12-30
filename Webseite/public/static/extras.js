/* Kleine Helfer für die Verwaltungsseiten: tolerante Suche, Auswahlknöpfe, gesperrte Formulare, Discord-Text. */

/* --- Suche, die Tippfehler verzeiht --- */
function suchFalte(text){
 // NFKC macht aus Zierschrift (𝕱𝖆𝖓𝖈𝖞) normale Buchstaben. Viele Leute auf Discord heißen so.
 return String(text??'').normalize('NFKC').toLocaleLowerCase('de').normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/ß/g,'ss')
  .replace(/([aou])e/g,'$1').replace(/[^a-z0-9]/g,'').replace(/(.)\1+/g,'$1');
}
/* Kleinster Abstand zwischen der Eingabe und irgendeinem Stück des Namens. */
function suchAbstand(name,frage){
 let vorher=new Array(name.length+1).fill(0);
 for(let i=1;i<=frage.length;i++){
  const zeile=[i];
  for(let j=1;j<=name.length;j++)zeile[j]=Math.min(vorher[j]+1,zeile[j-1]+1,vorher[j-1]+(frage[i-1]===name[j-1]?0:1));
  vorher=zeile;
 }
 return Math.min(...vorher);
}
/* 0 = passt nicht, je höher desto besser. */
function suchWert(name,frage){
 const roh=String(frage??'').trim().toLocaleLowerCase('de'),q=suchFalte(roh);
 if(!roh)return 1;
 const klein=String(name??'').toLocaleLowerCase('de');if(klein===roh)return 120;
 if(klein.includes(roh))return klein.startsWith(roh)?100:80;
 const n=suchFalte(name);if(!q||!n)return 0;
 if(n.startsWith(q))return 90;if(n.includes(q))return 70;
 const erlaubt=q.length<3?0:q.length<6?1:2,abstand=suchAbstand(n,q);
 return abstand<=erlaubt?60-10*abstand:0;
}

/* --- Bausteine --- */
/* Wenige feste Möglichkeiten als Knöpfe statt als Liste. optionen: [[wert,text], …] */
function wahlKnoepfe({name,label,wert='',optionen,klasse='',attr=''}){
 return `<div class="knopfwahl ${klasse}" role="radiogroup" aria-label="${esc(label)}">${optionen.map(([v,l])=>`<label class="wahl-knopf"><input type="radio" name="${esc(name)}" value="${esc(v)}" ${String(v)===String(wert)?'checked':''} ${attr}><span>${esc(l)}</span></label>`).join('')}</div>`;
}
/* Manche Namen bestehen nur aus unsichtbaren Zeichen. Dann ist das Ergebnis leer und der Nutzername springt ein. */
function sichtbar(name){return /[^\s\p{C}\u115f\u1160\u3164\uffa0\u2800]/u.test(String(name??''))?String(name):'';}
/* Erstes Zeichen für das kleine Bild. [...text] zerschneidet keine Emojis. */
function ersterBuchstabe(name){return ([...sichtbar(name).trim()][0]||'?').toUpperCase();}
/* Eine Zeile, warum hier etwas grau ist. */
function nurLesenSatz(text){return `<p class="read-note">${svgIcon('<rect x="5" y="11" width="14" height="9.500" rx="2"/><path d="M8 11V7.500a4 4 0 0 1 8 0V11"/>')}<span>${esc(text)}</span></p>`;}
/* Formular nur zum Ansehen. Die i-Knöpfe bleiben benutzbar. */
function formSperren(form,grund='Das darfst du nur ansehen. Basti kann es dir freigeben.'){
 if(!form)return;form.dataset.gesperrt='1';
 for(const el of $$('input,select,textarea,button',form))if(!el.classList.contains('studio-info'))el.disabled=true;
 form.insertAdjacentHTML('afterbegin',nurLesenSatz(grund));
}
/* Nach Änderungen per Knopf (Zeile weg, Rolle dazu) dem Formular Bescheid geben. */
function formGeaendert(form){form?.formularGeaendert?.();}
function vwRollen(){return (guild()?.roles||[]).slice().sort((a,b)=>(b.position||0)-(a.position||0));}
function vwRollenName(id){return vwRollen().find(r=>String(r.id)===String(id))?.name||'';}
/* Rollen mit Verwaltungsrechten nimmt der Bot nicht als Belohnung an. Dieselbe Liste prüft er selbst noch einmal. */
const ROLLEN_MACHT=[1,2,3,4,5,7,13,17,22,23,24,27,28,29,30,33,34,40].reduce((sum,bit)=>sum|(1n<<BigInt(bit)),0n);
function rolleZuMaechtig(role){try{return !!role.administrator||(BigInt(role.permissions||0)&ROLLEN_MACHT)!==0n;}catch(e){return !!role.administrator;}}

/* Knopf mit data-kopie="Text": kopiert ihn, ohne den Inhalt noch einmal anzuzeigen. */
document.addEventListener('click',async e=>{
 const knopf=e.target.closest('[data-kopie]');if(!knopf)return;const text=knopf.dataset.kopie;
 try{if(!navigator.clipboard?.writeText)throw Error();await navigator.clipboard.writeText(text);toast('Kopiert. Du kannst es jetzt einfügen.');}
 catch{await ask('Bitte selbst kopieren',text+'\n\nMarkiere den Text und kopiere ihn. Dein Browser macht das hier nicht von allein.','Fertig','Schließen');}
});

/* --- Texte aus Discord --- */
function scanCategory(category){
 return currentBot().channel_labels?.[category]||(category==='streams'?'Livestreams (bisheriges Ziel)':null)
  ||(currentBot().command_defaults?.[category]?'Befehl /'+(settings().command_settings?.[category]?.name||currentBot().command_defaults[category][0]):null)
  ||({dashboard:'Nachrichten von dieser Seite',history:'Älterer Verlauf',command:'Antworten auf Befehle'}[category])||category;
}
function formatDiscordText(value){
 const raw=String(value??''),pattern=/\[([^\]\n]+)\]\((https:\/\/[^\s)]+)\)|<#(\d+)>|<@!?(\d+)>|<@&(\d+)>|`(\d{15,22})`|(?<![\w/])(\d{15,22})(?!\d)/g;
 const prose=text=>esc(text).replace(/\*\*([^*]+)\*\*/g,'<strong>$1</strong>');
 let out='',offset=0;for(const match of raw.matchAll(pattern)){
  out+=prose(raw.slice(offset,match.index));offset=match.index+match[0].length;
  if(match[2]){try{const u=new URL(match[2]);out+=u.protocol==='https:'&&!u.username&&!u.password?`<a href="${esc(u.href)}" target="_blank" rel="noopener noreferrer">${esc(match[1])}</a>`:prose(match[0]);}catch{out+=prose(match[0]);}}
  else out+=entity(match[3]||match[4]||match[5]||match[6]||match[7],match[3]?'channel':match[5]?'role':'member');
 }return out+prose(raw.slice(offset));
}
/* Zeichen am Anfang wie 👋 weglassen: In Listen reicht der Name. */
function ohneBildzeichen(text){return String(text??'').replace(/^[\p{Extended_Pictographic}\u200d\ufe0f\s✦]+/u,'')||String(text??'');}
