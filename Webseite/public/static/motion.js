(function(){
'use strict';
// Micro-interactions that sit on top of the existing pages without changing their logic.
const root=document.documentElement;
const systemReduce=matchMedia('(prefers-reduced-motion:reduce)');
const calm=()=>systemReduce.matches||root.dataset.reducedMotion==='true';

/* Theme colour of the browser/status bar follows the chosen look. */
const themeColors={retro:'#e3e4de',dark:'#0c0d13',midnight:'#0d1424',graphite:'#1c1d20',paper:'#f6f3ea'};
const themeMeta=document.querySelector('meta[name=theme-color]');
function syncThemeColor(){const bg=getComputedStyle(document.body).backgroundColor;if(themeMeta)themeMeta.content=(bg&&bg!=='rgba(0, 0, 0, 0)')?bg:(themeColors[root.dataset.theme]||'#263c3d');}
new MutationObserver(syncThemeColor).observe(root,{attributes:true,attributeFilter:['data-theme']});
addEventListener('load',syncThemeColor);

/* Page entrance: animate only when page, bot or server changes, not on background refreshes. */
const content=document.querySelector('#content');let lastView='';
function viewKey(){return [location.hash,document.querySelector('#bot-switch .selected')?.dataset.bot,document.querySelector('#guild-select')?.value].join('|');}
function animatePage(){
 const key=viewKey();if(key===lastView||calm()){lastView=key;return;}lastView=key;
 const blocks=[...content.children].flatMap(el=>el.matches('.grid-2,.grid-3,.metrics,.workbench,.bot-pair')?[...el.children]:[el]).slice(0,24);
 blocks.forEach((el,i)=>{el.style.setProperty('--mk-i',i);el.classList.remove('mk-enter');void el.offsetWidth;el.classList.add('mk-enter');el.addEventListener('animationend',()=>el.classList.remove('mk-enter'),{once:true});});
 content.querySelectorAll('.bar>span').forEach((el,i)=>el.style.setProperty('--mk-i',i));
 const title=document.querySelector('#page-title');title.classList.remove('mk-title-in');void title.offsetWidth;title.classList.add('mk-title-in');
 countUp();
}
new MutationObserver(()=>requestAnimationFrame(animatePage)).observe(content,{childList:true});

/* Metric numbers count up from zero. */
function countUp(){
 content.querySelectorAll('.metric strong').forEach(el=>{
  const text=el.textContent,target=Number(text.replace(/\D/g,''));if(!target||!/^[\d\s.  ]+$/.test(text))return;
  const start=performance.now(),duration=Math.min(1200,400+target/40);
  const step=now=>{const t=Math.min(1,(now-start)/duration),eased=1-Math.pow(1-t,3);el.textContent=Math.round(target*eased).toLocaleString('de-AT');if(t<1&&el.isConnected)requestAnimationFrame(step);else el.textContent=text;};
  requestAnimationFrame(step);
 });
}

/* Ripple on tap/click. */
document.addEventListener('pointerdown',e=>{
 const target=e.target.closest('button,.nav-link,.feature-card,.mobile-tab');if(!target||calm()||target.disabled)return;
 const rect=target.getBoundingClientRect(),size=Math.max(rect.width,rect.height);
 if(getComputedStyle(target).position==='static')target.style.position='relative';
 target.style.overflow='hidden';
 const dot=document.createElement('span');dot.className='mk-ripple';dot.style.cssText=`width:${size}px;height:${size}px;left:${e.clientX-rect.left-size/2}px;top:${e.clientY-rect.top-size/2}px`;
 target.append(dot);dot.addEventListener('animationend',()=>dot.remove(),{once:true});setTimeout(()=>dot.remove(),800);
},{passive:true});

/* Busy buttons get a spinner (app.js toggles disabled while a job runs). */
new MutationObserver(list=>{for(const m of list){const b=m.target;if(b.tagName!=='BUTTON')continue;if(b.disabled&&Date.now()-Number(b.dataset.mkClicked||0)<400)b.classList.add('is-busy');else if(!b.disabled)b.classList.remove('is-busy');}})
 .observe(document.body,{subtree:true,attributes:true,attributeFilter:['disabled']});
document.addEventListener('click',e=>{const b=e.target.closest('button');if(b)b.dataset.mkClicked=String(Date.now());},true);

/* Refresh button spins while loading. */
const refresh=document.querySelector('#refresh');
if(refresh){refresh.innerHTML='<span class="mk-refresh-icon" aria-hidden="true">↻</span> Aktualisieren';refresh.addEventListener('click',()=>{refresh.classList.add('spinning');setTimeout(()=>refresh.classList.remove('spinning'),900);});}

/* Toast: slide out instead of vanishing; tap or swipe to dismiss. */
const toast=document.querySelector('#toast');let hiding=false;
new MutationObserver(()=>{
 if(toast.hidden&&!hiding&&!calm()&&toast.dataset.mkShown){hiding=true;toast.hidden=false;toast.classList.add('mk-out');setTimeout(()=>{toast.classList.remove('mk-out');toast.hidden=true;hiding=false;delete toast.dataset.mkShown;},240);return;}
 if(!toast.hidden&&!hiding){toast.dataset.mkShown='1';toast.classList.remove('mk-out');toast.style.animation='none';void toast.offsetWidth;toast.style.animation='';}
}).observe(toast,{attributes:true,attributeFilter:['hidden'],childList:true,characterData:true,subtree:true});
toast.addEventListener('click',()=>{toast.hidden=true;});
let tx=null;
toast.addEventListener('touchstart',e=>{tx=e.touches[0].clientX;toast.style.transition='none';},{passive:true});
toast.addEventListener('touchmove',e=>{if(tx===null)return;const dx=e.touches[0].clientX-tx;toast.style.transform=`translateX(${dx}px)`;toast.style.opacity=String(Math.max(.2,1-Math.abs(dx)/260));},{passive:true});
toast.addEventListener('touchend',e=>{const dx=(e.changedTouches[0]?.clientX||tx)-tx;tx=null;toast.style.transition='transform .25s, opacity .25s';if(Math.abs(dx)>80){toast.style.transform=`translateX(${dx>0?'120%':'-120%'})`;toast.style.opacity='0';setTimeout(()=>{toast.hidden=true;toast.style.transform='';toast.style.opacity='';toast.style.transition='';},250);}else{toast.style.transform='';toast.style.opacity='';}});

/* Login error shakes the message. */
const loginError=document.querySelector('#login-error');
if(loginError)new MutationObserver(()=>{if(!loginError.textContent)return;loginError.classList.remove('mk-shake');void loginError.offsetWidth;loginError.classList.add('mk-shake');}).observe(loginError,{childList:true,characterData:true,subtree:true});

/* Copy feedback on IDs. */
document.addEventListener('click',e=>{const el=e.target.closest('[data-copy],.identity-id,.copy-id');if(!el||calm())return;el.classList.remove('mk-copied');void el.offsetWidth;el.classList.add('mk-copied');setTimeout(()=>el.classList.remove('mk-copied'),900);});

/* Stagger index for navigation links (used by the mobile drawer animation). */
const nav=document.querySelector('#navigation');
if(nav)new MutationObserver(()=>nav.querySelectorAll('.nav-link').forEach((a,i)=>a.style.setProperty('--mk-i',i))).observe(nav,{childList:true});
})();
