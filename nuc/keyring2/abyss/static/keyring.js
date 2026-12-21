// keyring.js - the Novashare keyring by FULL-PAGE REDIRECT (Abyss /album/ and /shares). 2026-11-24, keyring2.
// WHY: the old handshake opened drop.../keyring as a popup and talked by postMessage. On Android (Brave, the installed
// app) that "popup" opens as a plain tab with NO window.opener, so the keyring said "Open this from an Abyss album
// page." and Jason could not make or unlock albums / managed shares. A redirect works in every browser.
//
// THE ROUND TRIP (one tab; nothing secret in a query string; nothing secret reaches either server)
//   1. This page makes an ephemeral ECDH P-256 key pair A (private half NON-extractable) and a one-time request id,
//      and keeps {A, op, ctx, sealed album key} in IndexedDB "abyss-keyring" (this origin only) under that id.
//   2. It navigates to  <keyring>/keyring?req=<id>&return=<this path>#<b64u(JSON request)>
//      The fragment is never sent to a server; the keyring page reads it and clears it at once (replaceState).
//      unwrap: the album/item wraps (public). wrap: the key, encrypted to the keyring's "inbox" key (kenc, below).
//   3. The keyring (Novashare origin, this device's non-extractable keys) asks Jason "Allow", does the work, then
//      location.replace()s back to the allow-listed Abyss origin + path with the answer ONLY in "#kr=": a reply
//      encrypted to A (ECDH with a fresh keyring key, HKDF, AES-GCM), useless without this origin's IndexedDB.
//   4. take() reads "#kr=", clears it with history.replaceState, loads + DELETES the pending record (single use,
//      10 minutes at most), decrypts, and hands the keys to the page, which keeps them in memory only.
// kenc: the keyring keeps an inbox ECDH key (non-extractable) in ITS IndexedDB and returns the public half in every
// reply; we cache it in localStorage (public). wrap = AES-GCM(HKDF(ECDH(A, inbox)), key). With no cached inbox (first
// time on this browser) the keyring answers "inbox" with its public key and we resend at once (the key was kept
// sealed in the pending record by a non-extractable AES key for that hop and is dropped on return).
// OUTCOME: test_keyring2_pw.py (noopener context + Pixel 7 emulation) - see README-ALBUM.md "keyring2".
"use strict";
(() => {
  const ORIGIN = ((document.querySelector('meta[name="abyss-keyring"]') || {}).content || "").replace(/\/+$/, "");
  const enc = new TextEncoder(), dec = new TextDecoder();
  const TTL = 600 * 1000, P256 = {name: "ECDH", namedCurve: "P-256"};
  const b64u = u => { let s = ""; u = new Uint8Array(u); for (let i = 0; i < u.length; i += 0x8000) s += String.fromCharCode.apply(null, u.subarray(i, i + 0x8000));
    return btoa(s).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, ""); };
  const unb64u = s => { s = String(s).replace(/-/g, "+").replace(/_/g, "/"); while (s.length % 4) s += "=";
    const b = atob(s), u = new Uint8Array(b.length); for (let i = 0; i < b.length; i++) u[i] = b.charCodeAt(i); return u; };
  const rand = n => crypto.getRandomValues(new Uint8Array(n));
  const ls = {get(k) { try { return localStorage.getItem(k) || ""; } catch (e) { return ""; } },
              set(k, v) { try { localStorage.setItem(k, v); } catch (e) {} }};

  function db() {
    return new Promise((res, rej) => { const r = indexedDB.open("abyss-keyring", 1);
      r.onupgradeneeded = () => r.result.createObjectStore("pending"); r.onsuccess = () => res(r.result); r.onerror = () => rej(r.error); });
  }
  async function tx(mode, fn) {
    const d = await db();
    return new Promise((res, rej) => { const t = d.transaction("pending", mode); let out; fn(t.objectStore("pending"), v => { out = v; });
      t.oncomplete = () => { d.close(); res(out); }; t.onerror = () => { d.close(); rej(t.error); }; t.onabort = () => { d.close(); rej(t.error); }; });
  }
  const put = (k, v) => tx("readwrite", s => s.put(v, k));
  const del = k => tx("readwrite", s => s.delete(k));
  const getDel = k => tx("readwrite", (s, out) => { const r = s.get(k); r.onsuccess = () => { out(r.result); s.delete(k); }; });
  async function sweep() {          // drop pending records older than TTL (an abandoned trip)
    try { await tx("readwrite", s => { const r = s.openCursor(); r.onsuccess = () => { const c = r.result; if (!c) return;
      if (!c.value || !(Date.now() - c.value.t < TTL)) c.delete(); c.continue(); }; }); } catch (e) {}
  }
  async function hkdfKey(bits, info, use) {
    const k = await crypto.subtle.importKey("raw", bits, "HKDF", false, ["deriveKey"]);
    return crypto.subtle.deriveKey({name: "HKDF", hash: "SHA-256", salt: new Uint8Array(32), info: enc.encode(info)}, k,
      {name: "AES-GCM", length: 256}, false, use);
  }

  // Wraps of THIS browser's device only (its id cached from a reply) keep the URL small; all of them when unknown.
  function slim(jobs) {
    const me = ls.get("abyss-keyring-device");
    if (!me) return jobs;
    const mine = jobs.map(j => ({id: j.id, wraps: (j.wraps || []).filter(w => w && w.device_id === me)})).filter(j => j.wraps.length);
    return mine.length ? mine : jobs;
  }

  // go(op, {id, key, jobs, ctx, retry}): navigates away (resolves only on an error before leaving).
  async function go(op, o) {
    if (!/^https?:\/\//.test(ORIGIN)) throw new Error("The device keyring isn't set up.");
    const req = b64u(rand(16)), A = await crypto.subtle.generateKey(P256, false, ["deriveBits"]);
    const pub = new Uint8Array(await crypto.subtle.exportKey("raw", A.publicKey));
    const ret = location.pathname;
    const rec = {t: Date.now(), op, A: A.privateKey, ctx: o.ctx || {}, id: o.id || "", retry: o.retry || 0};
    const msg = {v: 1, op, req, pub: b64u(pub)};
    if (op === "unwrap") {
      msg.jobs = slim(o.jobs || []);
    } else if (op === "wrap") {
      msg.id = o.id;
      // The album key rides the hop sealed by a non-extractable key in the same record (dropped on return).
      const sk = await crypto.subtle.generateKey({name: "AES-GCM", length: 256}, false, ["encrypt", "decrypt"]), iv = rand(12);
      rec.sealed = {k: sk, iv, ct: new Uint8Array(await crypto.subtle.encrypt({name: "AES-GCM", iv}, sk, o.key))};
      const inbox = ls.get("abyss-keyring-inbox");
      if (inbox) {
        try {
          const ik = await crypto.subtle.importKey("raw", unb64u(inbox), P256, false, []);
          const ss = new Uint8Array(await crypto.subtle.deriveBits({name: "ECDH", public: ik}, A.privateKey, 256));
          const info = "abyss-keyring/key/v1|" + req + "|" + o.id;
          const kk = await hkdfKey(ss, info, ["encrypt"]); ss.fill(0);
          const kiv = rand(12);
          const ct = new Uint8Array(await crypto.subtle.encrypt({name: "AES-GCM", iv: kiv, additionalData: enc.encode(info)}, kk, o.key));
          msg.kenc = b64u(kiv) + "." + b64u(ct);
        } catch (e) { /* bad cached inbox: the keyring answers "inbox" and we resend */ }
      }
    } else throw new Error("bad keyring op");
    await sweep();
    await put(req, rec);
    location.replace(ORIGIN + "/keyring?req=" + req + "&return=" + encodeURIComponent(ret) + "#" + b64u(enc.encode(JSON.stringify(msg))));
    return new Promise(() => {});
  }

  // take(): null when this load is not a keyring return; else {op, ok, why, keys:Map, wraps, id, key, ctx}
  // or {again:true} while it resends (the inbox hop).
  async function take() {
    const h = location.hash;
    if (!h.startsWith("#kr=")) { sweep(); return null; }
    history.replaceState(null, "", location.pathname);           // the answer leaves the address bar at once
    let env, rec;
    try { env = JSON.parse(dec.decode(unb64u(h.slice(4)))); } catch (e) { return {ok: false, why: "The keyring answer was unreadable.", ctx: {}}; }
    const req = String(env && env.req || "");
    if (!/^[A-Za-z0-9_-]{22}$/.test(req)) return {ok: false, why: "The keyring answer was unreadable.", ctx: {}};
    try { rec = await getDel(req); } catch (e) { rec = null; }      // single use: read and deleted in one transaction
    if (!rec || !(Date.now() - rec.t < TTL)) return {ok: false, why: "That keyring answer is old or was already used. Try again.", ctx: {}};
    let key = null;
    if (rec.sealed) key = new Uint8Array(await crypto.subtle.decrypt({name: "AES-GCM", iv: rec.sealed.iv}, rec.sealed.k, rec.sealed.ct));
    let r;
    try {
      const epub = await crypto.subtle.importKey("raw", unb64u(env.e), P256, false, []);
      const ss = new Uint8Array(await crypto.subtle.deriveBits({name: "ECDH", public: epub}, rec.A, 256));
      const info = "abyss-keyring/reply/v1|" + req;
      const k = await hkdfKey(ss, info, ["decrypt"]); ss.fill(0);
      const box = unb64u(env.ct);
      r = JSON.parse(dec.decode(await crypto.subtle.decrypt({name: "AES-GCM", iv: box.subarray(0, 12), additionalData: enc.encode(info)}, k, box.subarray(12))));
    } catch (e) { return {ok: false, why: "The keyring answer did not open on this page.", key, id: rec.id, op: rec.op, ctx: rec.ctx}; }
    if (r.inbox && /^[A-Za-z0-9_-]{80,90}$/.test(r.inbox)) ls.set("abyss-keyring-inbox", r.inbox);
    if (r.device && /^[A-Za-z0-9_-]{1,64}$/.test(String(r.device.id || ""))) ls.set("abyss-keyring-device", r.device.id);
    if (!r.ok && r.code === "inbox" && rec.op === "wrap" && key && rec.retry < 1) {
      await go("wrap", {id: rec.id, key, ctx: rec.ctx, retry: rec.retry + 1}); key.fill(0);
      return {again: true};
    }
    const keys = new Map();
    for (const x of (r.keys || [])) {
      const id = String(x && x.id || "");
      if (x && x.key) { const kb = unb64u(x.key); if (kb.length === 32) keys.set(id, kb); }
    }
    return {op: rec.op, ok: !!r.ok, why: r.why || "", keys, wraps: Array.isArray(r.wraps) ? r.wraps : [], id: rec.id, key, ctx: rec.ctx || {}};
  }

  globalThis.AbyssKeyring = {go, take, ready: () => /^https?:\/\//.test(ORIGIN), forget: del};
})();
