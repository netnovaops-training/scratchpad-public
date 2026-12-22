// abyss-direct download page (2026-12-21). The link's #k= holds K (32 bytes, base64url). This page derives
//   enc = HKDF-SHA256(K, salt empty, info "abyss-direct-enc")   -> the AES-256-GCM key
//   H   = HKDF-SHA256(K, salt empty, info "abyss-direct-open")  -> the open proof (the server keeps only SHA-256(H))
// takes the ciphertext ONCE (POST /api/d/<id>/take {proof: hex(H)}), and decrypts here:
//   body = prefix(8) | uint32be(mlen) | manifest_ct(mlen) | piece_ct_0 | piece_ct_1 ...
//   manifest: nonce prefix||FFFFFFFF, AAD "abyss-direct/manifest/v1"||id; plaintext uint32be(len)|json|zero pad
//   piece i : nonce prefix||uint32be(i), AAD "abyss-direct/piece/v1"||id||uint32be(i)||last(1 byte); 4 MiB plain
// A cut-off, reordered or swapped piece fails its tag (index and last flag are in the AAD). Same scheme: dsend.js.
"use strict";
(() => {
  const $ = (i) => document.getElementById(i), te = new TextEncoder(), td = new TextDecoder();
  const PIECE_PLAIN = 4 * 1048576;
  const id = location.pathname.split("/")[2] || "";
  const m = /^#k=([A-Za-z0-9_-]{43})$/.exec(location.hash);
  const say = (t, h) => { if (h) $("title").textContent = h; $("line").textContent = t; };
  const unb64u = (s) => { s = s.replace(/-/g, "+").replace(/_/g, "/"); while (s.length % 4) s += "=";
    const b = atob(s), u = new Uint8Array(b.length); for (let i = 0; i < b.length; i++) u[i] = b.charCodeAt(i); return u; };
  const hex = (b) => Array.from(new Uint8Array(b), (x) => x.toString(16).padStart(2, "0")).join("");
  const mb = (n) => n < 1048576 ? Math.max(1, Math.round(n / 1024)) + " KB" : (n / 1048576).toFixed(1) + " MB";
  const cat = (...a) => { const n = a.reduce((s, x) => s + x.length, 0), o = new Uint8Array(n); let p = 0;
    for (const x of a) { o.set(x, p); p += x.length; } return o; };
  const u32 = (n) => { const b = new Uint8Array(4); new DataView(b.buffer).setUint32(0, n); return b; };
  async function hkdf(k, info) {
    const b = await crypto.subtle.importKey("raw", k, "HKDF", false, ["deriveBits"]);
    return new Uint8Array(await crypto.subtle.deriveBits({name: "HKDF", hash: "SHA-256", salt: new Uint8Array(0), info: te.encode(info)}, b, 256));
  }
  if (!/^[A-Za-z0-9_-]{22}$/.test(id) || !m) {
    say("This link is missing its key (the part after #). Ask the sender to copy the whole link again.", "Incomplete link");
    return;
  }
  const K = unb64u(m[1]);
  fetch("/api/d/" + id).then(async (r) => {
    const j = await r.json().catch(() => ({}));
    if (!r.ok) { say(j.error || "This link can't be opened.", r.status === 410 ? "Already gone" : "Can't open"); return; }
    say("It downloads once (" + mb(j.size) + "). After that the link is gone for everybody.", "A file is waiting for you");
    $("get").classList.remove("hidden"); $("get").focus();
  }).catch(() => say("No connection. Check your signal and reload.", "Offline"));

  $("get").onclick = async () => {
    $("get").disabled = true; $("get").classList.add("hidden"); $("progWrap").classList.remove("hidden");
    say("Downloading and unlocking on this device…", "Downloading");
    try {
      const H = await hkdf(K, "abyss-direct-open");
      const ek = await crypto.subtle.importKey("raw", await hkdf(K, "abyss-direct-enc"), "AES-GCM", false, ["decrypt"]);
      const r = await fetch("/api/d/" + id + "/take", {method: "POST", headers: {"Content-Type": "application/json"},
        body: JSON.stringify({proof: hex(H)})});
      if (!r.ok) { const j = await r.json().catch(() => ({})); throw new Error(j.error || "The download was refused."); }
      const total = +r.headers.get("Content-Length") || 0, rd = r.body.getReader();
      const q = []; let qlen = 0, got = 0;      // a queue of received chunks: no re-copy of everything per chunk
      const need = async (n) => {            // read until the queue holds n bytes
        while (qlen < n) {
          const {done, value} = await rd.read();
          if (done) throw new Error("The download was cut off. The link is used up: ask for a new one.");
          q.push(value); qlen += value.length; got += value.length;
          if (total) $("prog").value = Math.round(got * 100 / total);
        }
      };
      const take = (n) => { const o = new Uint8Array(n); let p = 0;
        while (p < n) { const c = q[0], k = Math.min(c.length, n - p); o.set(c.subarray(0, k), p); p += k;
          if (k === c.length) q.shift(); else q[0] = c.subarray(k); }
        qlen -= n; return o; };
      await need(12);
      const prefix = take(8), mlen = new DataView(take(4).buffer).getUint32(0);
      await need(mlen);
      const mpt = new Uint8Array(await crypto.subtle.decrypt({name: "AES-GCM", iv: cat(prefix, u32(0xFFFFFFFF)),
        additionalData: cat(te.encode("abyss-direct/manifest/v1"), te.encode(id))}, ek, take(mlen)));
      const man = JSON.parse(td.decode(mpt.subarray(4, 4 + new DataView(mpt.buffer).getUint32(0))));
      const out = [];
      for (let i = 0; i < man.p; i++) {
        const plain = Math.min(PIECE_PLAIN, man.s - i * PIECE_PLAIN), last = i === man.p - 1 ? 1 : 0;
        await need(plain + 16);
        out.push(new Uint8Array(await crypto.subtle.decrypt({name: "AES-GCM", iv: cat(prefix, u32(i)),
          additionalData: cat(te.encode("abyss-direct/piece/v1"), te.encode(id), u32(i), Uint8Array.of(last))}, ek, take(plain + 16))));
      }
      K.fill(0); history.replaceState(null, "", location.pathname);   // the key leaves the address bar
      const blob = new Blob(out, {type: man.t || "application/octet-stream"}), url = URL.createObjectURL(blob);
      $("progWrap").classList.add("hidden");
      $("name").textContent = man.n + " · " + mb(man.s);
      if (/^image\//.test(man.t)) { const im = document.createElement("img"); im.alt = man.n; im.src = url; $("preview").append(im); }
      else if (/^video\//.test(man.t)) { const v = document.createElement("video"); v.controls = true; v.playsInline = true; v.src = url; $("preview").append(v); }
      $("save").href = url; $("save").download = man.n;
      $("done").classList.remove("hidden"); $("save").focus();
      say("Unlocked. This link is now used up, so save it before you leave this page.", "Here it is");
    } catch (e) {
      $("progWrap").classList.add("hidden");
      say((e && e.message) || "Something went wrong.", "Couldn't finish");
    }
  };
})();
