// Network first, cached copy when offline. Timestamps in the data show how old it is.
const C="imi-v14";
self.addEventListener("install",e=>{self.skipWaiting();e.waitUntil(caches.open(C).then(c=>c.addAll(["./","app.js","kahani.js","style.css","icon.svg","icon-192.png","manifest.json"])))});
self.addEventListener("fetch",e=>{
  if(e.request.method!=="GET"||new URL(e.request.url).origin!==location.origin||new URL(e.request.url).searchParams.has("t")||e.request.url.endsWith(".mp3"))return;
  e.respondWith(fetch(e.request.url,{cache:"no-cache"}).then(r=>{if(r.ok){const copy=r.clone();caches.open(C).then(c=>c.put(e.request,copy))}return r}).catch(()=>caches.match(e.request)));
});
self.addEventListener("notificationclick",e=>{e.notification.close();if(/^https?:/.test(e.notification.data))e.waitUntil(clients.openWindow(e.notification.data))});
