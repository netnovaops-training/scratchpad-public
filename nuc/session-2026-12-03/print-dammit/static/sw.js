// Print Dammit service worker.
// 1. Installable app; caches only the icons (page + queue always fresh: stale printer status is worse than none).
// 2. Android Share sheet (stage 2, 2026-12-03): the share POSTs to /share; we catch it here, park the files/text
//    in a cache, and send the page to /?share=1, which uploads them through the normal API (so sign-in, CSRF and
//    type checks all still apply). Nothing shared ever goes anywhere but this site.
// 3. Printer alerts (push.py, 2026-12-03): show the push; tapping it opens the shop link (toner) or the app.
const C = 'pd-v4', SHARE = 'pd-share';
self.addEventListener('install', e => { self.skipWaiting(); e.waitUntil(caches.open(C).then(c => c.addAll(['/icon-192.png', '/icon-512.png']))); });
self.addEventListener('activate', e => e.waitUntil(self.clients.claim()));
self.addEventListener('fetch', e => {
  const u = new URL(e.request.url);
  if (e.request.method === 'POST' && u.pathname === '/share') {
    e.respondWith((async () => {
      const f = await e.request.formData(), c = await caches.open(SHARE);
      let i = 0;
      for (const file of f.getAll('files')) {
        if (!(file instanceof File) || !file.size) continue;
        await c.put('/shared/' + (i++), new Response(file, {headers: {'X-Name': encodeURIComponent(file.name || 'shared')}}));
      }
      const t = {title: f.get('title') || '', text: f.get('text') || '', url: f.get('url') || ''};
      if (t.text || t.url) await c.put('/shared/text', new Response(JSON.stringify(t)));
      return Response.redirect('/?share=1', 303);
    })());
    return;
  }
  if (u.pathname.startsWith('/icon-')) e.respondWith(caches.match(e.request).then(r => r || fetch(e.request)));
});
self.addEventListener('push', e => {
  let d = {title: 'Print Dammit', body: 'Your printer needs a look.', url: '/'};
  try { d = {...d, ...e.data.json()}; } catch (_) {}
  e.waitUntil(self.registration.showNotification(d.title, {body: d.body, icon: '/icon-192.png', badge: '/icon-192.png',
    data: {url: d.url}, requireInteraction: true}));
});
self.addEventListener('notificationclick', e => {
  e.notification.close();
  const url = (e.notification.data && e.notification.data.url) || '/';
  e.waitUntil(clients.openWindow(url));
});
