// abyss-direct sender (2026-12-21): window.AbyssDirect.send(file, onProgress) -> {url, ttl}. Used by Abyss /new
// ("Encrypted direct - not saved"). Same format as d.js (read its header): K = 32 random bytes, only in the link's #k=;
// enc key and open proof are HKDF(K) with different infos; 8-byte random nonce prefix per send + piece index, so a
// nonce is never reused under one key (K is new every send). The server gets SHA-256(H), the total size and the
// ciphertext; never K, the name or the type (those are in the encrypted, padded manifest).
// Upload: POST /api/dsend/start, then PUT bodies of whole encrypted pieces (each body <= the server's `piece`),
// each with X-Piece-Sha256; a failed body is resent after asking the server for its offset (all-or-nothing pieces).
"use strict";
window.AbyssDirect = (() => {
  const te = new TextEncoder(), PIECE_PLAIN = 4 * 1048576;
  const b64u = (b) => btoa(String.fromCharCode(...b)).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
  const hex = (b) => Array.from(new Uint8Array(b), (x) => x.toString(16).padStart(2, "0")).join("");
  const cat = (...a) => { const n = a.reduce((s, x) => s + x.length, 0), o = new Uint8Array(n); let p = 0;
    for (const x of a) { o.set(x, p); p += x.length; } return o; };
  const u32 = (n) => { const b = new Uint8Array(4); new DataView(b.buffer).setUint32(0, n); return b; };
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  async function hkdf(k, info) {
    const b = await crypto.subtle.importKey("raw", k, "HKDF", false, ["deriveBits"]);
    return new Uint8Array(await crypto.subtle.deriveBits({name: "HKDF", hash: "SHA-256", salt: new Uint8Array(0), info: te.encode(info)}, b, 256));
  }
  async function api(method, path, body, headers) {
    const r = await fetch(path, {method, body, headers: {"X-Novashare": "1", ...(headers || {})}, credentials: "same-origin"});
    const j = await r.json().catch(() => ({}));
    return {r, j};
  }
  async function send(file, onProgress) {
    const prog = onProgress || (() => {});
    const K = crypto.getRandomValues(new Uint8Array(32)), prefix = crypto.getRandomValues(new Uint8Array(8));
    const H = await hkdf(K, "abyss-direct-open");
    const ek = await crypto.subtle.importKey("raw", await hkdf(K, "abyss-direct-enc"), "AES-GCM", false, ["encrypt"]);
    const size = file.size, P = Math.max(1, Math.ceil(size / PIECE_PLAIN));
    const json = te.encode(JSON.stringify({v: 1, n: (file.name || "file").slice(0, 200), t: file.type || "", s: size, p: P}));
    const mplain = new Uint8Array(Math.ceil((4 + json.length) / 256) * 256);
    mplain.set(u32(json.length)); mplain.set(json, 4);
    const mlen = mplain.length + 16, total = 12 + mlen + size + 16 * P;
    const st = await api("POST", "/api/dsend/start", JSON.stringify({total, proof_sha: hex(await crypto.subtle.digest("SHA-256", H))}),
      {"Content-Type": "application/json"});
    if (!st.r.ok) throw new Error(st.j.error || "The server refused the send (" + st.r.status + ").");
    const id = st.j.id, LIMIT = st.j.piece;
    const pieceCt = async (i) => {
      const plain = new Uint8Array(await file.slice(i * PIECE_PLAIN, Math.min(size, (i + 1) * PIECE_PLAIN)).arrayBuffer());
      return new Uint8Array(await crypto.subtle.encrypt({name: "AES-GCM", iv: cat(prefix, u32(i)),
        additionalData: cat(te.encode("abyss-direct/piece/v1"), te.encode(id), u32(i), Uint8Array.of(i === P - 1 ? 1 : 0))}, ek, plain));
    };
    const mct = new Uint8Array(await crypto.subtle.encrypt({name: "AES-GCM", iv: cat(prefix, u32(0xFFFFFFFF)),
      additionalData: cat(te.encode("abyss-direct/manifest/v1"), te.encode(id))}, ek, mplain));
    let parts = [prefix, u32(mct.length), mct], plen = 12 + mct.length, off = 0, i = 0;
    const put = async (body) => {
      const sha = hex(await crypto.subtle.digest("SHA-256", body));
      for (let tries = 0; ; tries++) {
        let res;
        try { res = await api("PUT", "/api/dsend/" + id + "?offset=" + off, body, {"Content-Type": "application/octet-stream", "X-Piece-Sha256": sha}); }
        catch (e) { res = null; }
        if (res && res.r.ok) { off = res.j.offset; prog(off / total); return; }
        if (res && [403, 404, 413].includes(res.r.status)) throw new Error(res.j.error || "The send was refused.");
        if (tries >= 5) throw new Error("The connection kept dropping. Try again with a better signal.");
        await sleep(1500 * (tries + 1));
        const s = await api("GET", "/api/dsend/" + id).catch(() => null);  // where did the server get to?
        if (s && s.r.ok && s.j.offset === off + body.length) { off = s.j.offset; prog(off / total); return; }
      }
    };
    try {
      for (; i < P; i++) {
        const ct = await pieceCt(i);
        if (plen + ct.length > LIMIT) { await put(cat(...parts)); parts = []; plen = 0; }
        parts.push(ct); plen += ct.length;
      }
      if (plen) await put(cat(...parts));
      const fin = await api("POST", "/api/dsend/" + id + "/finish");
      if (!fin.r.ok) throw new Error(fin.j.error || "Couldn't finish the send.");
      const url = location.origin + fin.j.path + "#k=" + b64u(K);
      K.fill(0);
      return {url, ttl: fin.j.ttl, id};
    } catch (e) {
      K.fill(0);
      api("POST", "/api/dsend/" + id + "/cancel").catch(() => {});      // free the RAM now, not in 10 minutes
      throw e;
    }
  }
  return {send};
})();
