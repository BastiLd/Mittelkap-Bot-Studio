/* Mittelkap Bot-Studio service worker: makes the home-screen app start fast and
   show a clear page when the server is unreachable. API data is never cached. */
const VERSION='mk-ec65d7d44b';
const SHELL=['/','/static/style.css?v=ec65d7d44b','/static/studio.css?v=ec65d7d44b','/static/editor.css?v=ec65d7d44b','/static/help.css?v=ec65d7d44b','/static/mobile.css?v=ec65d7d44b','/static/motion.css?v=ec65d7d44b','/static/studio5.css?v=ec65d7d44b','/static/social.css?v=ec65d7d44b','/static/freigaben.css?v=ec65d7d44b','/static/helfer.css?v=ec65d7d44b','/static/rundgang.css?v=ec65d7d44b','/static/operator-live.css?v=ec65d7d44b','/static/operator.css?v=ec65d7d44b','/static/stil.css?v=ec65d7d44b',
 '/static/logos.js?v=ec65d7d44b','/static/bausteine.js?v=ec65d7d44b','/static/app.js?v=ec65d7d44b','/static/studio.js?v=ec65d7d44b','/static/bereiche.js?v=ec65d7d44b','/static/extras.js?v=ec65d7d44b','/static/controls.js?v=ec65d7d44b','/static/discord-seiten.js?v=ec65d7d44b','/static/verwaltung.js?v=ec65d7d44b','/static/xp.js?v=ec65d7d44b','/static/accounts.js?v=ec65d7d44b','/static/editor.js?v=ec65d7d44b','/static/social.js?v=ec65d7d44b','/static/freigaben.js?v=ec65d7d44b','/static/hilfe-einfach.js?v=ec65d7d44b','/static/help.js?v=ec65d7d44b','/static/helfer.js?v=ec65d7d44b','/static/rundgang.js?v=ec65d7d44b','/static/operator-live.js?v=ec65d7d44b','/static/operator.js?v=ec65d7d44b','/static/mobile.js?v=ec65d7d44b','/static/motion.js?v=ec65d7d44b',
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
