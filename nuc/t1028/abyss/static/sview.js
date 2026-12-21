// Abyss SHAREABLE link viewer (/a/<token>#k=<K1>), 2026-11-24 (share.py). One item, opened as often as the
// recipient likes until the link's end share date, with a Download button that saves the ORIGINAL file.
//  * The URL is the access: the token (path) finds the link; K1 (fragment, never sent) opens the share key through
//    the link's gwrap: KEK = HKDF-SHA256(K1 [|| K2], info "abyss-album/grant-kek/v1"). Same formats as aview.js.
//  * Open proof (X-Abyss-Proof = HKDF(K1, "abyss-open")) on every call; the server keeps only its SHA-256.
//  * PIN links (split key): the PIN makes the PBKDF2 verifier; the open answer carries K2. 5 wrong tries in a row
//    lock the link for good.
//  * Each open = one view (the sender sees the count and the last view, and gets an email line). The file is fetched
//    once per view, decrypted HERE, shown, and offered for Download; then the view is reported done.
//  * The key leaves the address bar once read (audit 2026-11-24 #14); the recipient reopens it from the sent link.
//  * No capture deterrents here: the sender chose a link with a Download button. Stream only shares use aview.js.
//  * PDF (2026-11-24): shown page by page by PDF.js (static/pdfdoc.js: canvas only, no text layer, PDF JavaScript
//    never runs), each page drawn only when it scrolls near the view (lazy, so a big PDF costs a few pages at a time).
//    Download (when the sender allowed it) still saves the ORIGINAL file, byte for byte, as before.
//  * MANAGED links (managed.py, 2026-11-24): a named item's Download link. Opening counts a view but fetches NOTHING;
//    each Download is a counted POST /download (the server checks and counts it in one locked step) that returns the
//    version's ciphertext, decrypted HERE and saved (packed in a .zip by zipStore() when the sender chose zip), then
//    shown. Guest links say "Guest pass", loans say "returns on <date>"; a link with no end says so.
"use strict";
const $ = id => document.getElementById(id);
const ref = (location.pathname.split("/")[2] || "").replace(/[^A-Za-z0-9_-]/g, "");
const k = new URLSearchParams(location.hash.slice(1)).get("k") || "";
// Audit 2026-11-24 #14: drop #k= from the address bar and history once it is read (as view.js and aview.js do).
// Reopening means tapping the link that was sent again.
try { if (location.hash) history.replaceState(null, "", location.pathname + location.search); } catch (e) {}
const enc = new TextEncoder(), dec = new TextDecoder();
const NOUN = {image: "a photo", video: "a video", audio: "a sound", document: "a document"};
let info = null, k1 = null, proof = "", objUrl = "", pdfDoc = null, mkey = null, msess = "";
let zipDl = false, zipUrls = [], zipPrev = null;            // T1016: the zip contents list (showZip)

function unb64u(s) { s = s.replace(/-/g, "+").replace(/_/g, "/"); while (s.length % 4) s += "=";
  const b = atob(s), u = new Uint8Array(b.length); for (let i = 0; i < b.length; i++) u[i] = b.charCodeAt(i); return u; }
const hex = b => Array.from(new Uint8Array(b), x => x.toString(16).padStart(2, "0")).join("");
const unhex = h => new Uint8Array((h.match(/../g) || []).map(x => parseInt(x, 16)));
const api = p => "/api/a/" + encodeURIComponent(ref) + p;
function show(t, l) { $("title").textContent = t; $("line").textContent = l || ""; }
// T1028 (2026-11-26): was "Nothing here." / "...or never existed."; now the same words as view.js and aview.js.
function nothing() { show("This link has ended", "It was already opened, it expired, or the sender stopped it. Ask the person who sent it for a new one.");
  for (const x of ["pinBox", "open", "shared", "dl", "after"]) $(x).classList.add("hidden"); }
async function hkdf(ikm, info_) {
  const b = await crypto.subtle.importKey("raw", ikm, "HKDF", false, ["deriveBits"]);
  return new Uint8Array(await crypto.subtle.deriveBits({name: "HKDF", hash: "SHA-256", salt: new Uint8Array(0), info: enc.encode(info_)}, b, 256));
}
async function aesOpen(keyRaw, blob, aad) {
  const key = await crypto.subtle.importKey("raw", keyRaw, "AES-GCM", false, ["decrypt"]);
  return new Uint8Array(await crypto.subtle.decrypt({name: "AES-GCM", iv: blob.subarray(0, 12), additionalData: enc.encode(aad)}, key, blob.subarray(12)));
}
async function pinVerifierHex(pin) {
  const base = await crypto.subtle.importKey("raw", enc.encode(pin), "PBKDF2", false, ["deriveBits"]);
  return hex(await crypto.subtle.deriveBits({name: "PBKDF2", hash: "SHA-256", salt: unhex(info.pin_salt), iterations: info.pin_iter}, base, 256));
}
const untilText = t => new Date(t * 1000).toLocaleString([], {dateStyle: "medium", timeStyle: "short"});

async function start() {
  if (!ref) return nothing();
  try {
    const r = await fetch(api(""), {cache: "no-store"});
    if (r.status === 410 || r.status === 404) return nothing();
    if (!r.ok) return show("Couldn't reach Abyss", "Check your connection and open the link again.");
    info = await r.json();
  } catch (e) { return show("Couldn't reach Abyss", "Check your connection and open the link again."); }
  if (!k) return show("Open the link you were sent", "For safety the key leaves the address bar once it is read, "
    + "so a reload can't open it. Tap the link in your message again, or ask the sender for it.");
  try { k1 = unb64u(k); } catch (e) { k1 = null; }
  if (!k1 || k1.length !== 32) return show("The link was cut short", "Ask the sender for the whole link again.");
  proof = hex(await hkdf(k1, "abyss-open"));
  const what = NOUN[(info.types || [])[0]] || "a file";
  if (info.managed) show(mTitle(info), mLine(info));
  else show(info.label ? "Shared with " + info.label : "Someone shared " + what,
       "It's " + what + ". You can open it again " + (info.until ? "until " + untilText(info.until) : "until the sender stops the link") + "."
       + (info.download ? " You can download it." : ""));
  if (info.pin) { $("pinBox").classList.remove("hidden"); $("unlock").onclick = pinOpen; $("pin").focus(); }
  else { $("open").classList.remove("hidden"); $("open").onclick = () => openIt(""); }
}
async function pinOpen() {
  const pin = $("pin").value.trim();
  if (!/^[0-9]{4,8}$/.test(pin)) { $("pinMsg").textContent = "The PIN is 4 to 8 digits."; return; }
  $("unlock").disabled = true; $("pinMsg").textContent = "Checking...";
  let ver = "";
  try { ver = await pinVerifierHex(pin); } catch (e) { $("pinMsg").textContent = "That didn't work on this browser."; $("unlock").disabled = false; return; }
  $("pin").value = "";
  return openIt(ver);
}
async function openIt(pinVer) {
  $("open").disabled = true; $("open").textContent = "Opening...";
  let j = {};
  try {
    const opt = {method: "POST", cache: "no-store", headers: {"X-Abyss-Proof": proof}};
    if (pinVer) { opt.headers["Content-Type"] = "application/json"; opt.body = JSON.stringify({pin: pinVer}); }
    const r = await fetch(api("/open"), opt);
    j = await r.json().catch(() => ({}));
    if (r.status === 410 && j.state === "pin-burned") { nothing(); return show("Too many wrong PINs", "This link is locked now. Ask the sender for a new one."); }
    if ((r.status === 403 && (j.state === "bad-pin" || j.state === "pin-needed")) || (r.status === 429 && j.state === "pin-slow")) {
      $("pinMsg").textContent = j.state === "bad-pin" ? "That PIN doesn't match. " + j.tries_left + (j.tries_left === 1 ? " try" : " tries") + " left."
        : (j.error || "Try again later.");
      $("unlock").disabled = false; $("pin").focus(); return;
    }
    if (r.status === 403) return show("The key doesn't match", "The link was changed or cut short. Nothing was opened.");
    if (r.status === 410 || r.status === 404) return nothing();
    if (!r.ok) return show("It wouldn't open", "Try the link again in a minute.");
  } catch (e) { return show("It wouldn't open", "The connection dropped. Try the link again."); }
  $("pinBox").classList.add("hidden"); $("open").classList.add("hidden");
  const it = (j.items || [])[0];
  if (!it) return nothing();
  let shareKey = null, plain = null, name = "";
  try {
    let ikm = k1;
    if (j.k2) { const k2 = unb64u(j.k2); ikm = new Uint8Array(64); ikm.set(k1); ikm.set(k2, 32); k2.fill(0); }
    const kek = await hkdf(ikm, "abyss-album/grant-kek/v1"); if (ikm !== k1) ikm.fill(0);
    shareKey = await aesOpen(kek, unb64u(j.gwrap), "abyss-album/grant/v1|" + j.aid + "|" + j.gid); kek.fill(0);
    try { name = dec.decode(await aesOpen(shareKey, unb64u(j.name_ct), j.name_aad || ("abyss-album/name/v1|" + j.aid))); } catch (e) { name = ""; }
  } catch (e) { return show("The key doesn't match", "The link was changed or cut short."); }
  if (j.managed) { mkey = shareKey; return managedReady(j, name); }
  show("Opening...", "");
  try {
    const r = await fetch(api("/item/" + encodeURIComponent(it.id)), {cache: "no-store", headers: {"X-Abyss-Proof": proof, "X-Abyss-Session": j.sid}});
    if (r.status === 410) return nothing();
    if (!r.ok) throw new Error("net");
    const blob = new Uint8Array(await r.arrayBuffer());
    const ik = await aesOpen(shareKey, unb64u(it.wrap), "abyss-album/item-key/v1|" + j.aid + "|" + it.id);
    plain = await aesOpen(ik, blob, "abyss-album/item/v1|" + j.aid + "|" + it.id); ik.fill(0); blob.fill(0);
  } catch (e) { return show("It wouldn't open", "The connection dropped. Try the link again."); }
  finally { if (shareKey) shareKey.fill(0); }
  // The view is done on the server (the count already went up at /open); the file stays on this page.
  try { fetch(api("/passed?done=1"), {method: "POST", keepalive: true, headers: {"X-Abyss-Proof": proof, "X-Abyss-Session": j.sid}}); } catch (e) {}
  const n = new DataView(plain.buffer, plain.byteOffset).getUint16(0);
  const mime = dec.decode(plain.subarray(2, 2 + n));
  const file = new Blob([plain.subarray(2 + n)], {type: mime || "application/octet-stream"});
  plain.fill(0);
  zipDl = !!j.download;                                     // T1016: per-file Downloads only where Download is allowed
  display(it, name, file, mime);
  show(j.label ? "Shared with " + j.label : "Shared with you", "Open the link again any time " + (j.until ? "until " + untilText(j.until) : "until the sender stops the link") + ".");
  if (j.download) {
    const a = $("dl"); a.href = objUrl; a.download = safeName(name);
    a.classList.remove("hidden");
  } else { $("after").textContent = "The sender didn't allow downloads."; $("after").classList.remove("hidden"); }
}
// Show the decrypted file on the page (photo, video, sound, or a PDF's pages).
function display(it, name, file, mime) {
  objUrl = URL.createObjectURL(file);
  const stage = $("shared"); stage.textContent = "";
  if (it.type === "image") { const im = document.createElement("img"); im.alt = name || "The shared photo"; im.src = objUrl; stage.append(im); }
  else if (it.type === "video" || it.type === "audio") {
    const e = document.createElement(it.type); e.controls = true; e.playsInline = true; e.src = objUrl; stage.append(e);
  } else {
    const p = document.createElement("p"); p.className = "dim"; p.textContent = (name || "A document") + " (" + (file.size / 1048576).toFixed(1) + " MB)"; stage.append(p);
    if (mime === "application/pdf") showPdf(stage, file);
    else if (mime === "application/zip" && window.AbyssZip) showZip(stage, file);
  }
  stage.classList.remove("hidden");
}
// ---------- T1016 (2026-11-24): a shared .zip (several files zipped by the sender). Jason: "expand the link to show
// the contents". The list comes from the DECRYPTED zip itself (zip.js reads its central directory; the server never
// has the names). Each file is a slice of the decrypted zip (byte-identical, no copy): per-file Download when the
// link allows downloads, and an inline preview (one open at a time) for photos, videos, sounds and PDFs.
const ZKIND = {jpg: "photo", jpeg: "photo", png: "photo", gif: "photo", webp: "photo", mp4: "video", m4v: "video",
  webm: "video", mov: "video", mp3: "sound", m4a: "sound", aac: "sound", ogg: "sound", opus: "sound", wav: "sound",
  flac: "sound", pdf: "pdf"};
const ZMIME = {jpg: "image/jpeg", jpeg: "image/jpeg", png: "image/png", gif: "image/gif", webp: "image/webp",
  mp4: "video/mp4", m4v: "video/mp4", webm: "video/webm", mov: "video/quicktime", mp3: "audio/mpeg", m4a: "audio/mp4",
  aac: "audio/aac", ogg: "audio/ogg", opus: "audio/ogg", wav: "audio/wav", flac: "audio/flac", pdf: "application/pdf"};
const ZWORD = {photo: "Photo", video: "Video", sound: "Sound", pdf: "PDF"};
const zsize = n => n >= 1048576 ? (n / 1048576).toFixed(1) + " MB" : Math.max(1, Math.round(n / 1024)) + " KB";
async function showZip(stage, file) {
  let list = null;
  try { list = AbyssZip.list(new Uint8Array(await file.arrayBuffer())); } catch (e) { list = null; }
  if (!list || !list.length) return;               // not a zip this page can read: the whole .zip stays the Download
  $("dl").textContent = "Download all (.zip)";
  const det = document.createElement("details"); det.className = "zipls"; det.open = true;
  const sum = document.createElement("summary");
  sum.textContent = list.length + (list.length === 1 ? " file" : " files") + " inside (" + zsize(list.reduce((n, x) => n + x.size, 0)) + ")";
  const ul = document.createElement("ul");
  window.__abyssZip = list.map(x => x.name);       // for the browser test only
  list.forEach((x, i) => {
    const ext = (x.name.split(".").pop() || "").toLowerCase(), kind = x.name.includes(".") ? ZKIND[ext] || "" : "";
    const blob = file.slice(x.start, x.start + x.size, ZMIME[ext] || "application/octet-stream");
    const li = document.createElement("li"); li.className = "zrow";
    const ic = document.createElement("span"); ic.className = "zic"; ic.setAttribute("aria-hidden", "true");
    ic.textContent = ZWORD[kind] || "File";
    const tx = document.createElement("span"); tx.className = "ztx";
    const nm = document.createElement("b"); nm.textContent = x.name;
    const meta = document.createElement("small"); meta.textContent = (ZWORD[kind] || "File") + " · " + zsize(x.size);
    tx.append(nm, meta);
    const acts = document.createElement("span"); acts.className = "zacts";
    const box = document.createElement("div"); box.className = "zprev hidden"; box.id = "zprev" + i;
    if (kind) {
      const pv = document.createElement("button"); pv.type = "button"; pv.className = "ghost"; pv.textContent = "Preview";
      pv.setAttribute("aria-expanded", "false"); pv.setAttribute("aria-controls", box.id);
      pv.setAttribute("aria-label", "Preview " + x.name);
      pv.onclick = () => zipPreview(pv, box, blob, kind, x.name);
      acts.append(pv);
    }
    if (zipDl) {
      const u = URL.createObjectURL(blob); zipUrls.push(u);
      const a = document.createElement("a"); a.className = "ghost zdl"; a.href = u; a.download = safeName(x.name);
      a.textContent = "Download"; a.setAttribute("aria-label", "Download " + x.name);
      acts.append(a);
    }
    li.append(ic, tx, acts, box);
    ul.append(li);
  });
  det.append(sum, ul);
  stage.append(det);
}
function zipPreview(btn, box, blob, kind, name) {
  const wasOpen = btn.getAttribute("aria-expanded") === "true";
  if (zipPrev) {                                   // one preview at a time: close the open one
    const p = zipPrev; zipPrev = null;
    p.box.textContent = ""; p.box.classList.add("hidden"); p.btn.setAttribute("aria-expanded", "false"); p.btn.textContent = "Preview";
    if (p.url) URL.revokeObjectURL(p.url);
    if (p.pdf && pdfDoc) { pdfDoc.destroy(); pdfDoc = null; }
  }
  if (wasOpen) return;
  const cur = {btn, box, url: "", pdf: kind === "pdf"};
  if (kind === "pdf") showPdf(box, blob);
  else {
    cur.url = URL.createObjectURL(blob);
    const e = document.createElement(kind === "photo" ? "img" : kind === "video" ? "video" : "audio");
    if (kind === "photo") e.alt = name; else { e.controls = true; e.playsInline = true; }
    e.src = cur.url; box.append(e);
  }
  box.classList.remove("hidden"); btn.setAttribute("aria-expanded", "true"); btn.textContent = "Close preview";
  zipPrev = cur;
}
// ---------- managed links
function mTitle(x) { return (x.guest ? "Guest pass" : "Shared with you") + (x.label ? (x.guest ? " for " : ": ") + x.label : ""); }
function mLine(x) {
  const left = [];
  if (x.views_left != null) left.push(x.views_left + (x.views_left === 1 ? " view" : " views") + " left");
  if (x.downloads_left != null) left.push(x.downloads_left + (x.downloads_left === 1 ? " download" : " downloads") + " left");
  return (x.loan ? "On loan: it returns on " + untilText(x.until) + ". Open it as often as you like until then."
    : x.kind === "open" ? "You can open it again until the sender stops the link."
    : "You can open it again until " + untilText(x.until) + ".") + (left.length ? " " + left.join(", ") + "." : "")
    + (x.version ? " Version " + x.version + "." : "");
}
const safeName = n => (n || "abyss-file").replace(/[\\/:*?"<>|\x00-\x1f]/g, "_").slice(0, 200);
function managedReady(j, name) {
  msess = j.sid;
  show(mTitle(j), mLine(j));
  const a = $("dl"); a.href = "#"; a.removeAttribute("download");
  a.textContent = j.zip ? "Download (zip)" : "Download"; a.classList.remove("hidden");
  let shown = false;
  a.onclick = async ev => {
    ev.preventDefault();
    if (a.dataset.busy) return;
    a.dataset.busy = "1"; a.textContent = "Downloading...";
    try {
      const r = await fetch(api("/download"), {method: "POST", cache: "no-store", headers: {"X-Abyss-Proof": proof, "X-Abyss-Session": msess}});
      if (r.status === 410 || r.status === 403 || r.status === 429) {
        const e = await r.json().catch(() => ({}));
        a.classList.add("hidden");
        $("after").textContent = e.state === "limit" ? "No downloads left on this link." : e.state === "no-view" ? "Open the link again to download."
          : e.state === "slow" ? "Too many tries. Wait a few minutes." : "This link has ended.";
        $("after").classList.remove("hidden"); delete a.dataset.busy; return;
      }
      if (!r.ok) throw new Error("net");
      const iid = r.headers.get("X-Abyss-Item") || "", it = (j.items || []).find(x => x.id === iid) || (j.items || [])[0];
      const blob = new Uint8Array(await r.arrayBuffer());
      const ik = await aesOpen(mkey, unb64u(it.wrap), "abyss-album/item-key/v1|" + j.aid + "|" + it.id);
      const plain = await aesOpen(ik, blob, "abyss-album/item/v1|" + j.aid + "|" + it.id); ik.fill(0); blob.fill(0);
      const n = new DataView(plain.buffer, plain.byteOffset).getUint16(0), mime = dec.decode(plain.subarray(2, 2 + n));
      const body = plain.slice(2 + n); plain.fill(0);
      const file = new Blob([body], {type: mime || "application/octet-stream"});
      let out = file, fname = safeName(name);
      if (j.zip) { out = zipStore(fname, body); fname = fname.replace(/\.[^.]{1,8}$/, "") + ".zip"; }
      const u = URL.createObjectURL(out), t = document.createElement("a");
      t.href = u; t.download = fname; t.className = "hidden"; document.body.append(t); t.click(); t.remove();
      setTimeout(() => URL.revokeObjectURL(u), 60000);
      if (j.downloads_left != null) j.downloads_left = Math.max(0, j.downloads_left - 1);
      show(mTitle(j), mLine(j));
      if (!shown) { shown = true; display(it, name, file, mime); }
    } catch (e) { $("after").textContent = "The download didn't finish. Try again."; $("after").classList.remove("hidden"); }
    delete a.dataset.busy; a.textContent = j.zip ? "Download (zip)" : "Download";
  };
}
// A .zip with one STORED (not compressed) file: local header, the bytes, central directory, end record. UTF-8 name.
const CRC = (() => { const t = new Uint32Array(256); for (let i = 0; i < 256; i++) { let c = i;
  for (let k = 0; k < 8; k++) c = c & 1 ? 0xEDB88320 ^ (c >>> 1) : c >>> 1; t[i] = c >>> 0; } return t; })();
function crc32(u) { let c = 0xFFFFFFFF; for (let i = 0; i < u.length; i++) c = CRC[(c ^ u[i]) & 255] ^ (c >>> 8); return (c ^ 0xFFFFFFFF) >>> 0; }
function zipStore(name, data) {
  const nm = enc.encode(name), d = new Date(), crc = crc32(data), size = data.length;
  const time = (d.getHours() << 11) | (d.getMinutes() << 5) | (d.getSeconds() >> 1);
  const date = ((d.getFullYear() - 1980) << 9) | ((d.getMonth() + 1) << 5) | d.getDate();
  const loc = new DataView(new ArrayBuffer(30)), cen = new DataView(new ArrayBuffer(46)), end = new DataView(new ArrayBuffer(22));
  loc.setUint32(0, 0x04034b50, true); loc.setUint16(4, 20, true); loc.setUint16(6, 0x0800, true);
  loc.setUint16(10, time, true); loc.setUint16(12, date, true); loc.setUint32(14, crc, true); loc.setUint32(18, size, true);
  loc.setUint32(22, size, true); loc.setUint16(26, nm.length, true);
  cen.setUint32(0, 0x02014b50, true); cen.setUint16(4, 20, true); cen.setUint16(6, 20, true); cen.setUint16(8, 0x0800, true);
  cen.setUint16(12, time, true); cen.setUint16(14, date, true); cen.setUint32(16, crc, true);
  cen.setUint32(20, size, true); cen.setUint32(24, size, true); cen.setUint16(28, nm.length, true);
  const cdOff = 30 + nm.length + size, cdLen = 46 + nm.length;
  end.setUint32(0, 0x06054b50, true); end.setUint16(8, 1, true); end.setUint16(10, 1, true);
  end.setUint32(12, cdLen, true); end.setUint32(16, cdOff, true);
  return new Blob([loc.buffer, nm, data, cen.buffer, nm, end.buffer], {type: "application/zip"});
}

// The PDF's pages, drawn lazily: a placeholder per page; a page is drawn when it comes within about two screens of
// the view (IntersectionObserver). Canvases only (no text to select); the file itself stays the Download.
async function showPdf(stage, file) {
  const box = document.createElement("div"); box.className = "pdf-pages"; box.tabIndex = 0;
  box.setAttribute("role", "region"); box.setAttribute("aria-label", "PDF pages"); stage.append(box);
  try {
    const b = new Uint8Array(await file.arrayBuffer());
    try { pdfDoc = await (await import("/static/pdfdoc.js")).openPdf(b); } finally { b.fill(0); }
  } catch (e) { box.remove(); const p = document.createElement("p"); p.className = "dim";
    p.textContent = "This PDF can't be shown here." + ($("dl").classList.contains("hidden") ? "" : " Download it to read it."); stage.append(p); return; }
  window.__abyssPages = pdfDoc.pages; window.__abyssDrawn = 0;      // for the browser test only
  const dpr = Math.min(window.devicePixelRatio || 1, 2), wide = () => Math.max(200, box.clientWidth || 600);
  const io = new IntersectionObserver(es => {
    for (const e of es) {
      if (!e.isIntersecting || e.target.dataset.done) continue;
      const slot = e.target; slot.dataset.done = "1"; io.unobserve(slot);
      const n = +slot.dataset.n;
      pdfDoc.draw(n, wide() * dpr, wide() * dpr * 4).then(c => {
        c.setAttribute("role", "img"); c.setAttribute("aria-label", "Page " + n + " of " + pdfDoc.pages);
        slot.style.minHeight = ""; slot.textContent = ""; slot.append(c); window.__abyssDrawn++;
      }).catch(() => { slot.textContent = "Page " + n + " can't be shown."; });
    }
  }, {root: box, rootMargin: "200% 0px"});
  for (let n = 1; n <= pdfDoc.pages; n++) {
    const slot = document.createElement("div"); slot.className = "pdf-page"; slot.dataset.n = n;
    slot.style.minHeight = Math.round(wide() * 1.3) + "px"; box.append(slot); io.observe(slot);
  }
}
addEventListener("pagehide", () => { if (objUrl) URL.revokeObjectURL(objUrl); if (pdfDoc) pdfDoc.destroy();
  for (const u of zipUrls) URL.revokeObjectURL(u); zipUrls = []; if (zipPrev && zipPrev.url) URL.revokeObjectURL(zipPrev.url);
  if (mkey) { mkey.fill(0); mkey = null; }
  if (msess) { try { fetch(api("/passed?done=1"), {method: "POST", keepalive: true, headers: {"X-Abyss-Proof": proof, "X-Abyss-Session": msess}}); } catch (e) {} msess = ""; }
});
start();
