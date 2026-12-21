// Abyss albums service worker (scope /album/), 2026-11-24. ONE job: the Web Share Target.
// Synology Photos / Google Photos -> Share -> Abyss sends a multipart POST to /album/share. This worker answers that
// POST itself, so the plaintext photos NEVER reach the server: it keeps the File objects in memory, redirects the
// app to /album/?share=1, and hands them to the page when it asks ({type:"take-shared"} with a MessagePort), then
// forgets them. Nothing is written to Cache Storage or IndexedDB. Every other request goes to the network untouched
// (no respondWith), so this worker never caches or serves a page.
// Limit: if the browser stops the worker between the share and the page's ask (rare, seconds apart), the files are
// lost and the page says "share it again".
"use strict";
let held = [], heldAt = 0;
const HOLD_MS = 120000;

self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", e => e.waitUntil(self.clients.claim()));

self.addEventListener("fetch", e => {
  const u = new URL(e.request.url);
  if (e.request.method !== "POST" || u.origin !== self.location.origin || u.pathname !== "/album/share") return;
  e.respondWith((async () => {
    try {
      const form = await e.request.formData();
      held = form.getAll("files").filter(f => f instanceof File).slice(0, 50);
      heldAt = Date.now();
    } catch (err) { held = []; }
    return Response.redirect("/album/?share=" + (held.length ? "1" : "lost"), 303);
  })());
});

self.addEventListener("message", e => {
  if (!e.data || e.data.type !== "take-shared" || !e.ports[0]) return;
  if (!e.source || new URL(e.source.url).origin !== self.location.origin) return;
  const files = Date.now() - heldAt < HOLD_MS ? held : [];
  held = []; heldAt = 0;
  e.ports[0].postMessage({files});
});
