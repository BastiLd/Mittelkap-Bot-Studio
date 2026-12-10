(function(){
'use strict';
// Phone layout: drawer navigation, bottom tab bar, swipe gestures, pull to refresh and web-app setup.
// Landscape phones (short and touch) use the same layout as portrait phones.
const sidebar=document.querySelector('.sidebar'),small=matchMedia('(max-width:800px),(max-height:520px) and (pointer:coarse)');
const standaloneApp=matchMedia('(display-mode: standalone)').matches||navigator.standalone===true;
const reduce=()=>matchMedia('(prefers-reduced-motion:reduce)').matches||document.documentElement.dataset.reducedMotion==='true';

/* Bottom bar with the most used pages plus the full menu. */
const dock=document.createElement('nav');dock.className='mobile-bottom-bar';dock.setAttribute('aria-label','Schnellnavigation');
const TABS=[['overview','◫','Übersicht'],['embeds','✧','Nachrichten'],['members','♧','Mitglieder'],['moderation','◇','Moderation']];
dock.innerHTML=TABS.map(([key,icon,label])=>`<a class="mobile-tab" data-tab="${key}" href="#${key}"><span class="mobile-tab-icon" aria-hidden="true">${icon}</span><span class="mobile-tab-label">${label}</span></a>`).join('');
document.querySelector('#app').append(dock);
const toggle=document.createElement('button');toggle.type='button';toggle.className='mobile-menu mobile-tab';toggle.innerHTML='<span class="mobile-tab-icon" aria-hidden="true">☰</span><span class="mobile-tab-label">Menü</span>';toggle.setAttribute('aria-label','Navigation öffnen');toggle.setAttribute('aria-expanded','false');sidebar.id='mobile-navigation';toggle.setAttribute('aria-controls',sidebar.id);dock.append(toggle);
function syncTabs(){
 const allowed=new Set([...document.querySelectorAll('#navigation .nav-link')].map(a=>a.getAttribute('href').slice(1)));
 const current=(location.hash.slice(1)||'overview');
 dock.querySelectorAll('[data-tab]').forEach(a=>{a.hidden=allowed.size>0&&!allowed.has(a.dataset.tab);const on=a.dataset.tab===current;a.classList.toggle('active',on);if(on)a.setAttribute('aria-current','page');else a.removeAttribute('aria-current');});
 toggle.classList.toggle('active',!TABS.some(([k])=>k===current));
}
new MutationObserver(syncTabs).observe(document.querySelector('#navigation'),{childList:true});addEventListener('hashchange',syncTabs);

const close=document.createElement('button');close.type='button';close.className='mobile-close quiet';close.textContent='×';close.setAttribute('aria-label','Navigation schließen');sidebar.prepend(close);
const backdrop=document.createElement('button');backdrop.type='button';backdrop.className='mobile-backdrop';backdrop.setAttribute('aria-label','Navigation schließen');backdrop.tabIndex=-1;document.body.append(backdrop);
function setOpen(open,focus=true){
 sidebar.style.transform='';sidebar.style.transition='';backdrop.style.opacity='';
 document.body.classList.toggle('mobile-nav-open',open&&small.matches);toggle.setAttribute('aria-expanded',String(open&&small.matches));sidebar.inert=small.matches&&!open;
 if(!focus)return;if(open&&small.matches)close.focus({preventScroll:true});else if(small.matches)toggle.focus({preventScroll:true});
}
toggle.onclick=()=>setOpen(!document.body.classList.contains('mobile-nav-open'));close.onclick=backdrop.onclick=()=>setOpen(false);
sidebar.addEventListener('click',e=>{if(e.target.closest('nav a')&&small.matches)setOpen(false,false);});
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&document.body.classList.contains('mobile-nav-open'))setOpen(false);});
small.addEventListener('change',()=>{document.body.classList.remove('mobile-nav-open');sidebar.inert=small.matches;toggle.setAttribute('aria-expanded','false');});sidebar.inert=small.matches;

/* Gestures --------------------------------------------------------------- */
const isOpen=()=>document.body.classList.contains('mobile-nav-open');
const appVisible=()=>!document.querySelector('#app').hidden;
const blocked=el=>el.closest('input,textarea,select,[contenteditable],dialog,.table-wrap,.editor-discord,.marketplace-grid,input[type=range],#toast');
let g=null;
function width(){return sidebar.getBoundingClientRect().width||300;}
document.addEventListener('touchstart',e=>{
 if(!small.matches||!appVisible()||e.touches.length!==1){g=null;return;}
 const t=e.touches[0];
 // Safari uses the outermost pixels for "back"; inside the home-screen app the whole left half may open the menu.
 const edge=standaloneApp?t.clientX<innerWidth*.5:(t.clientX>=24&&t.clientX<innerWidth*.5);
 if(document.querySelector('dialog[open]')){g=null;return;}
 g={x:t.clientX,y:t.clientY,t:performance.now(),mode:null,edge,fromSidebar:isOpen()&&!!e.target.closest('.sidebar,.mobile-backdrop'),scrollTop:scrollY<=0,target:e.target,dx:0,dy:0};
},{passive:true});
document.addEventListener('touchmove',e=>{
 if(!g)return;const t=e.touches[0];g.dx=t.clientX-g.x;g.dy=t.clientY-g.y;
 if(!g.mode){
  if(Math.abs(g.dx)<10&&Math.abs(g.dy)<10)return;
  const horizontal=Math.abs(g.dx)>Math.abs(g.dy)*1.3;
  if(horizontal&&g.edge&&!isOpen()&&g.dx>0&&!blocked(g.target)&&!g.target.closest('.page-heading,.bot-switch'))g.mode='open';
  else if(horizontal&&g.fromSidebar&&g.dx<0)g.mode='close';
  else if(horizontal&&!isOpen()&&g.target.closest('.page-heading,.bot-switch')&&!blocked(g.target))g.mode='bot';
  else if(!horizontal&&g.dy>0&&g.scrollTop&&scrollY<=0&&!isOpen()&&!blocked(g.target))g.mode='pull';
  else{g=null;return;}
  if(g.mode==='open'||g.mode==='close'){sidebar.style.transition='none';document.body.classList.add('mobile-nav-dragging');}
 }
 if(g.mode==='open'){const w=width(),p=Math.min(1,Math.max(0,g.dx/w));sidebar.style.transform=`translateX(${(p-1)*105}%)`;backdrop.style.display='block';backdrop.style.opacity=String(p);}
 if(g.mode==='close'){const w=width(),p=Math.min(1,Math.max(0,-g.dx/w));sidebar.style.transform=`translateX(${-p*105}%)`;backdrop.style.opacity=String(1-p);}
 if(g.mode==='pull')pull.move(g.dy);
},{passive:true});
document.addEventListener('touchend',()=>{
 if(!g)return;const m=g.mode,dx=g.dx,v=dx/Math.max(1,performance.now()-g.t);
 document.body.classList.remove('mobile-nav-dragging');backdrop.style.display='';
 if(m==='open')setOpen(dx>width()*.35||v>.5,false);
 if(m==='close')setOpen(!(-dx>width()*.3||v<-.5),false);
 if(m==='bot'&&Math.abs(dx)>60){const next=document.querySelector(`#bot-switch [data-bot=${dx<0?'ultron':'jarvis'}]`);if(next&&!next.classList.contains('selected'))next.click();}
 if(m==='pull')pull.release();
 g=null;
},{passive:true});
document.addEventListener('touchcancel',()=>{if(g?.mode==='pull')pull.reset();if(g?.mode==='open'||g?.mode==='close')setOpen(isOpen(),false);document.body.classList.remove('mobile-nav-dragging');g=null;},{passive:true});

/* Pull to refresh: important in the home-screen app, which has no reload button. */
const ptr=document.createElement('div');ptr.className='mk-ptr';ptr.setAttribute('aria-hidden','true');ptr.innerHTML='<span>↓</span>';document.body.append(ptr);
const THRESHOLD=80;
const pull={
 distance:0,
 move(dy){this.distance=Math.min(140,dy*.55);const p=Math.min(1,this.distance/THRESHOLD);ptr.style.opacity=String(p);ptr.style.transform=`translateY(${this.distance-50}px) rotate(${p*180}deg)`;ptr.classList.toggle('ready',this.distance>=THRESHOLD);},
 async release(){
  if(this.distance<THRESHOLD)return this.reset();
  ptr.classList.add('loading');ptr.classList.remove('ready');ptr.style.transform='translateY(30px)';ptr.firstChild.textContent='↻';
  try{if(typeof refresh==='function'&&appVisible())await refresh(true);else location.reload();}catch(e){if(typeof toast==='function')toast(e.message,true);}
  setTimeout(()=>this.reset(),300);
 },
 reset(){this.distance=0;ptr.classList.remove('loading','ready');ptr.style.opacity='0';ptr.style.transform='';ptr.firstChild.textContent='↓';}
};

/* Fresh data when the app comes back to the foreground (e.g. after switching apps on the iPhone). */
let hiddenAt=0;
document.addEventListener('visibilitychange',()=>{
 if(document.hidden){hiddenAt=Date.now();return;}
 if(Date.now()-hiddenAt>30000&&appVisible()&&typeof refresh==='function'){const overview=['','#overview'].includes(location.hash);refresh(overview).catch(()=>{});}
});

/* Home screen / install ----------------------------------------------------- */
const install=document.createElement('button');install.type='button';install.className='quiet install-button';install.textContent='▣ Auf den Home-Bildschirm';document.querySelector('.page-footer').before(install);let promptEvent;
window.addEventListener('beforeinstallprompt',e=>{e.preventDefault();promptEvent=e;});install.onclick=async()=>{if(promptEvent){await promptEvent.prompt();promptEvent=null;return;}window.studioHelp?.show('Bot-Studio als Handy-Web-App',['iPhone / iPad: Öffne diese Seite in Safari. Tippe auf Teilen (Quadrat mit Pfeil) und anschließend auf „Zum Home-Bildschirm“. Aktiviere „Als Web-App öffnen“, falls diese Auswahl angezeigt wird.','Android: Öffne diese Seite in Chrome. Im Menü mit den drei Punkten findest du „App installieren“ oder „Zum Startbildschirm hinzufügen“.','Nutze dafür die HTTPS-Adresse deines Bot-Studios (zum Beispiel die Tailscale-Adresse). Das Handy braucht Zugriff auf deinen Server, dein normales Website-Konto bleibt erforderlich.','In der Web-App aktualisierst du die Daten, indem du oben auf der Seite nach unten ziehst. Vom linken Rand nach rechts wischen öffnet das Menü, über die Überschrift wischen wechselt zwischen Jarvis und Ultron.']);};
const standalone=matchMedia('(display-mode: standalone)').matches||navigator.standalone;
if(standalone){install.hidden=true;document.documentElement.classList.add('is-standalone');}
if('serviceWorker' in navigator&&window.isSecureContext){addEventListener('load',()=>navigator.serviceWorker.register('/sw.js',{scope:'/'}).catch(()=>{}));}
})();
