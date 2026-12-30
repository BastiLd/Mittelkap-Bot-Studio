/* Mittelkap Bot-Studio service worker: makes the home-screen app start fast and
   show a clear page when the server is unreachable. API data is never cached. */
const VERSION='mk-e4bb8efdde';
const SHELL=['/','/static/style.css?v=e4bb8efdde','/static/studio.css?v=e4bb8efdde','/static/editor.css?v=e4bb8efdde','/static/help.css?v=e4bb8efdde','/static/mobile.css?v=e4bb8efdde','/static/motion.css?v=e4bb8efdde','/static/studio5.css?v=e4bb8efdde','/static/social.css?v=e4bb8efdde','/static/freigaben.css?v=e4bb8efdde','/static/helfer.css?v=e4bb8efdde','/static/rundgang.css?v=e4bb8efdde','/static/operator-live.css?v=e4bb8efdde','/static/operator.css?v=e4bb8efdde','/static/stil.css?v=e4bb8efdde',
 '/static/logos.js?v=e4bb8efdde','/static/bausteine.js?v=e4bb8efdde','/static/app.js?v=e4bb8efdde','/static/studio.js?v=e4bb8efdde','/static/bereiche.js?v=e4bb8efdde','/static/extras.js?v=e4bb8efdde','/static/controls.js?v=e4bb8efdde','/static/discord-seiten.js?v=e4bb8efdde','/static/verwaltung.js?v=e4bb8efdde','/static/xp.js?v=e4bb8efdde','/static/accounts.js?v=e4bb8efdde','/static/editor.js?v=e4bb8efdde','/static/social.js?v=e4bb8efdde','/static/freigaben.js?v=e4bb8efdde','/static/hilfe-einfach.js?v=e4bb8efdde','/static/help.js?v=e4bb8efdde','/static/helfer.js?v=e4bb8efdde','/static/rundgang.js?v=e4bb8efdde','/static/operator-live.js?v=e4bb8efdde','/static/operator.js?v=e4bb8efdde','/static/mobile.js?v=e4bb8efdde','/static/motion.js?v=e4bb8efdde',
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
