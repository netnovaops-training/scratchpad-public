// pieces.js - Abyss uploads in pieces, each request under Cloudflare Free's 100 MB cap (T1084, autopilot 2026-11-29).
// One copy for every Abyss page that uploads: /new (send.js: one-time links AND shareable links), /album (album.js)
// and /shares (shares.js: managed versions). Before this file, send.js had its own sendPieces (build step 3, one-time
// links only, tested by test_pieces_pw.py); it was moved here unchanged except for the target/aid/progress options,
// so a shareable link, an album item or a managed version over 90 MB no longer fails on the .com.
// Server side: pieces.py (POST /api/up/start {total, target, aid} -> PUT ?offset= pieces with X-Piece-Sha256 ->
// POST finish). 409 = jump to the server's offset; a dropped piece = GET offset and carry on; 3 failed tries in a row
// = cancel (the server drops the .part). Finish twice gives the same answer, so finish retries are safe.
// Use: await AbyssPieces.send(meta, blob, {target: "share", aid: sid, progress: f => ...}) -> {ok, status, j}
//      AbyssPieces.OVER = 90 MB: callers send bodies over this in pieces, smaller ones keep their one-request POST.
(function () {
  "use strict";
  const OVER = 90 * 1048576;
  // X-Abyss-Meta must be ASCII (headers): the same escape send.js uses for one-time links.
  const asciiJson = o => JSON.stringify(o).replace(/[\u007f-￿]/g, c => "\\u" + c.charCodeAt(0).toString(16).padStart(4, "0"));
  function putPiece(url, piece, sha, done, total, progress) {
    return new Promise((resolve, reject) => {
      const x = new XMLHttpRequest(); x.open("PUT", url);
      x.setRequestHeader("Content-Type", "application/octet-stream"); x.setRequestHeader("X-Piece-Sha256", sha);
      x.upload.onprogress = e => { if (e.lengthComputable && progress) progress((done + e.loaded) / total); };
      x.onload = () => { let j = {}; try { j = JSON.parse(x.responseText); } catch (e) {} resolve({status: x.status, j}); };
      x.onerror = () => reject(new Error("net")); x.send(piece);
    });
  }
  async function shaHex(blob) {
    const d = new Uint8Array(await crypto.subtle.digest("SHA-256", await blob.arrayBuffer()));
    return Array.from(d, b => b.toString(16).padStart(2, "0")).join("");
  }
  const wait = ms => new Promise(ok => setTimeout(ok, ms));
  async function send(meta, blob, opt) {
    opt = opt || {};
    const body = {total: blob.size};
    if (opt.target && opt.target !== "item") { body.target = opt.target; body.aid = opt.aid; }
    const r0 = await fetch("/api/up/start", {method: "POST", headers: {"Content-Type": "application/json", "X-Abyss-Meta": asciiJson(meta)},
                                             body: JSON.stringify(body)}).catch(() => null);
    const j0 = r0 ? await r0.json().catch(() => ({})) : {};
    if (!r0 || r0.status !== 200 || !j0.id) return {ok: false, status: r0 ? r0.status : 0, j: j0};
    const base = "/api/up/" + encodeURIComponent(j0.id), piece = j0.piece || 32 * 1048576;
    const giveUp = (st, j) => { fetch(base + "/cancel", {method: "POST"}).catch(() => {}); return {ok: false, status: st, j: j || {}}; };
    let off = 0, tries = 0, last = {}, lastSt = 0;
    while (off < blob.size) {
      const part = blob.slice(off, off + piece);
      let r = null;
      try { r = await putPiece(base + "?offset=" + off, part, await shaHex(part), off, blob.size, opt.progress); } catch (e) { r = null; }
      if (r && r.status === 200 && typeof r.j.offset === "number") { off = r.j.offset; tries = 0; continue; }
      if (r && [400, 403, 404, 413].includes(r.status) && !/stopped/i.test(r.j.error || "")) return giveUp(r.status, r.j);   // will never work
      last = r ? r.j : {}; lastSt = r ? r.status : 0;
      if (++tries > 3) return giveUp(lastSt, last);
      await wait(1000 * tries);
      if (r && r.status === 409 && typeof r.j.offset === "number") { off = r.j.offset; continue; }
      const s = await fetch(base, {cache: "no-store"}).then(x => x.ok ? x.json() : null, () => null);
      if (s && typeof s.offset === "number") off = s.offset;
    }
    for (let i = 1; i <= 3; i++) {
      const r = await fetch(base + "/finish", {method: "POST"}).catch(() => null);
      const j = r ? await r.json().catch(() => ({})) : {};
      if (r && r.status === 200) return {ok: true, status: 200, j};
      if (r && r.status !== 409 && r.status < 500) return {ok: false, status: r.status, j};   // refused by the same checks as the one-request door
      await wait(1000 * i);
    }
    return {ok: false, status: 0, j: {}};
  }
  window.AbyssPieces = {OVER, send};
})();
