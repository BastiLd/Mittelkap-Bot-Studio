/* Mittelkap Bot-Studio service worker: makes the home-screen app start fast and
   show a clear page when the server is unreachable. API data is never cached. */
const VERSION='mk-studio-v5';
const SHELL=['/','/static/style.css','/static/studio.css','/static/editor.css','/static/help.css','/static/mobile.css','/static/motion.css',
 '/static/app.js','/static/extras.js','/static/studio.js','/static/controls.js','/static/accounts.js','/static/editor.js','/static/xp.js','/static/help.js','/static/mobile.js','/static/motion.js',
 '/static/mark.svg','/static/manifest.json','/static/icon-180.png','/static/icon-192.png','/static/icon-512.png','/static/offline.html'];
self.addEventListener('install',e=>{e.waitUntil(caches.open(VERSION).then(c=>c.addAll(SHELL)).then(()=>self.skipWaiting()));});
self.addEventListener('activate',e=>{e.waitUntil(caches.keys().then(keys=>Promise.all(keys.filter(k=>k!==VERSION).map(k=>caches.delete(k)))).then(()=>self.clients.claim()));});
self.addEventListener('fetch',e=>{
 const req=e.request,url=new URL(req.url);
 if(req.method!=='GET'||url.origin!==location.origin||url.pathname.startsWith('/api/'))return;
 if(req.mode==='navigate'){
  // Always prefer the live page so updates arrive immediately.
  e.respondWith(fetch(req).then(res=>{if(res.status>=500)return caches.match('/static/offline.html').then(r=>r||res);const copy=res.clone();if(res.ok&&url.pathname==='/')caches.open(VERSION).then(c=>c.put('/',copy));return res;})
   .catch(()=>caches.match('/static/offline.html')));
  return;
 }
 if(url.pathname.startsWith('/static/')){
  // Stale-while-revalidate for the interface files.
  e.respondWith(caches.open(VERSION).then(async cache=>{
   const cached=await cache.match(req);
   const network=fetch(req).then(res=>{if(res.ok)cache.put(req,res.clone());return res;}).catch(()=>cached);
   return cached||network;
  }));
 }
});
