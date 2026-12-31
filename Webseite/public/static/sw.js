/* Mittelkap Bot-Studio service worker: makes the home-screen app start fast and
   show a clear page when the server is unreachable. API data is never cached. */
const VERSION='mk-765844d0a3';
const SHELL=['/','/static/style.css?v=765844d0a3','/static/studio.css?v=765844d0a3','/static/editor.css?v=765844d0a3','/static/help.css?v=765844d0a3','/static/mobile.css?v=765844d0a3','/static/motion.css?v=765844d0a3','/static/studio5.css?v=765844d0a3','/static/social.css?v=765844d0a3','/static/freigaben.css?v=765844d0a3','/static/helfer.css?v=765844d0a3','/static/rundgang.css?v=765844d0a3','/static/operator-live.css?v=765844d0a3','/static/operator.css?v=765844d0a3','/static/stil.css?v=765844d0a3',
 '/static/logos.js?v=765844d0a3','/static/bausteine.js?v=765844d0a3','/static/stimme.js?v=765844d0a3','/static/app.js?v=765844d0a3','/static/studio.js?v=765844d0a3','/static/bereiche.js?v=765844d0a3','/static/extras.js?v=765844d0a3','/static/controls.js?v=765844d0a3','/static/discord-seiten.js?v=765844d0a3','/static/verwaltung.js?v=765844d0a3','/static/xp.js?v=765844d0a3','/static/accounts.js?v=765844d0a3','/static/editor.js?v=765844d0a3','/static/social.js?v=765844d0a3','/static/freigaben.js?v=765844d0a3','/static/hilfe-einfach.js?v=765844d0a3','/static/help.js?v=765844d0a3','/static/helfer.js?v=765844d0a3','/static/rundgang.js?v=765844d0a3','/static/operator-live.js?v=765844d0a3','/static/operator.js?v=765844d0a3','/static/mobile.js?v=765844d0a3','/static/motion.js?v=765844d0a3',
 '/static/helfer-wissen.json','/static/mark.svg','/static/manifest.json','/static/icon-180.png','/static/icon-192.png','/static/icon-512.png','/static/offline.html','/static/figuren/jarvis-hallo.webp','/static/figuren/jarvis-denken.webp','/static/figuren/ultron-hallo.webp'];
self.addEventListener('install',e=>{e.waitUntil(caches.open(VERSION).then(c=>Promise.all(SHELL.map(f=>c.add(new Request(f,{cache:'reload'})).catch(()=>{})))).then(()=>self.skipWaiting()));});
self.addEventListener('activate',e=>{e.waitUntil(caches.keys().then(keys=>Promise.all(keys.filter(k=>k!==VERSION).map(k=>caches.delete(k)))).then(()=>self.clients.claim()));});
self.addEventListener('fetch',e=>{
 const req=e.request,url=new URL(req.url);
 if(req.method!=='GET'||url.origin!==location.origin||url.pathname.startsWith('/api/'))return;
 if(req.mode==='navigate'){
  // Always prefer the live page so updates arrive immediately.
  e.respondWith(fetch(req).then(res=>{if(res.status>=500)return caches.match('/static/offline.html').then(r=>r||res);const copy=res.clone();if(res.ok&&url.pathname==='/')caches.open(VERSION).then(c=>c.put('/',copy));return res;})
   .catch(()=>caches.match('/static/offline.html').then(r=>r||Response.error())));
  return;
 }
 if(url.pathname.startsWith('/static/')){
  // A file with ?v=… never changes, so the stored copy is enough. Everything else: show the stored copy, fetch a fresh one for next time.
  e.respondWith(caches.open(VERSION).then(async cache=>{
   const cached=await cache.match(req);if(cached&&url.searchParams.has('v'))return cached;
   const network=fetch(req).then(res=>{if(res.ok)cache.put(req,res.clone());return res;}).catch(async()=>cached||await cache.match(req,{ignoreSearch:true})||Response.error());
   return cached||network;
  }));
 }
});
