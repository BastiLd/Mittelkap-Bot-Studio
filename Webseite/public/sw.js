/* Mittelkap Bot-Studio service worker: makes the home-screen app start fast and
   show a clear page when the server is unreachable. API data is never cached. */
const VERSION='mk-e1015c92fa';
const SHELL=['/','/static/style.css?v=e1015c92fa','/static/studio.css?v=e1015c92fa','/static/editor.css?v=e1015c92fa','/static/help.css?v=e1015c92fa','/static/mobile.css?v=e1015c92fa','/static/motion.css?v=e1015c92fa','/static/studio5.css?v=e1015c92fa','/static/social.css?v=e1015c92fa','/static/freigaben.css?v=e1015c92fa','/static/helfer.css?v=e1015c92fa','/static/rundgang.css?v=e1015c92fa','/static/operator-live.css?v=e1015c92fa','/static/operator.css?v=e1015c92fa','/static/stil.css?v=e1015c92fa',
 '/static/logos.js?v=e1015c92fa','/static/bausteine.js?v=e1015c92fa','/static/app.js?v=e1015c92fa','/static/studio.js?v=e1015c92fa','/static/bereiche.js?v=e1015c92fa','/static/extras.js?v=e1015c92fa','/static/controls.js?v=e1015c92fa','/static/discord-seiten.js?v=e1015c92fa','/static/verwaltung.js?v=e1015c92fa','/static/xp.js?v=e1015c92fa','/static/accounts.js?v=e1015c92fa','/static/editor.js?v=e1015c92fa','/static/social.js?v=e1015c92fa','/static/freigaben.js?v=e1015c92fa','/static/hilfe-einfach.js?v=e1015c92fa','/static/help.js?v=e1015c92fa','/static/helfer.js?v=e1015c92fa','/static/rundgang.js?v=e1015c92fa','/static/operator-live.js?v=e1015c92fa','/static/operator.js?v=e1015c92fa','/static/mobile.js?v=e1015c92fa','/static/motion.js?v=e1015c92fa',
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
