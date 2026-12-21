// Abyss album viewer (/a/<token>#k=<K1>), 2026-11-24. The same rules as the item viewer (view.js), for an album
// seen through ONE link:
//  * The URL is the access: the token (path) finds the link on the server; K1 (fragment, never sent) opens the album
//    key: KEK = HKDF-SHA256(K1 [|| K2], info "abyss-album/grant-kek/v1"), K_album = AES-GCM-open(KEK, gwrap). Each
//    item is fetched once per view, its key unwrapped with K_album, decrypted here, shown, then wiped.
//  * Open proof (X-Abyss-Proof = HKDF(K1, "abyss-open")) on every call; the server keeps only its SHA-256.
//  * PIN links (split key): the PIN makes the PBKDF2 verifier; the open answer carries K2. 5 wrong tries burn the link.
//  * HOLD TO PLAY (album setting, default on), forward only: each photo for part_seconds, each video to its end.
//  * Watermark: the link's label + date/time + the view code, tiled and drifting over everything, and drawn into
//    each photo's pixels.
//  * Capture hints (blur, hidden, lifted finger, PrintScreen, devtools, resize, second screen...): a ONE-VIEW link burns
//    for good; an "until revoked" / "until a date" link only ends this view (the sender sees the reason). The album
//    itself is never touched by a viewer.
//  * Android: only a Chromium private tab may show anything (androidGate, the same checks as view.js).
//  * Stream only albums: this page never gets ciphertext. It sends K1 to /stream and shows the noVNC picture of a
//    throwaway Chromium on the NUC, which runs this same script in member mode (/v/<alias>?rb=<token>#k=K1).
//  * PDF (2026-11-24): drawn page by page by PDF.js (static/pdfdoc.js) into the protected canvas, watermark in the
//    pixels, each page for part_seconds, forward only, then the next item (the same "next" as photos; why not a
//    scroll: see view.js). Printing burns/ends the view (beforeprint) and prints nothing (CSS).
// LIMIT: a browser cannot block screenshots or cameras; this deters and identifies, it does not prevent.
"use strict";
const $ = id => document.getElementById(id);
const seg0 = location.pathname.split("/")[1], ref = (location.pathname.split("/")[2] || "").replace(/[^A-Za-z0-9_-]/g, "");
let k = new URLSearchParams(location.hash.slice(1)).get("k") || "";
const rb = (new URLSearchParams(location.search).get("rb") || "").replace(/[^A-Za-z0-9_-]/g, "");
const MEMBER = !!rb && seg0 === "v";
// Audit 2026-11-24 UI High 2: prefers-reduced-motion keeps the watermark still (photosensitivity).
const STILL = (() => { try { return matchMedia("(prefers-reduced-motion: reduce)").matches; } catch (e) { return false; } })();
const enc = new TextEncoder(), dec = new TextDecoder();
function dropKeyFromUrl() { try { if (location.hash) history.replaceState(null, "", location.pathname + location.search); } catch (e) {} }
if (MEMBER) dropKeyFromUrl();
const DRAG_PX = 32, KEY_HOLD_MS = 300, MAX_FINGERS = 2;
const TWO_SCREENS = "Disconnect the second screen or projector, then open the link again.";
let info = null, k1 = null, proof = "", sess = null, albumKey = null, viewing = false, ended = false, burned = false;
let raf = 0, watchTimer = 0, screenTimer = 0, stamp = "", media = null, src = null, el = null, url = "", shown = false;
let cur = 0, loadSeq = 0, playing = false, plainNow = null, partT0 = 0, partTimer = 0, rfb = null;
let lastKeyAt = -1e9, sizeBase = null, graceUntil = 0, wasFull = false;
let pdf = null, pdfPage = 0;                       // the open PDF item (pdfdoc.js) and the page on screen (1-based)
const pointers = new Map(), sent = new Set();

function unb64u(s) { s = s.replace(/-/g, "+").replace(/_/g, "/"); while (s.length % 4) s += "=";
  const b = atob(s), u = new Uint8Array(b.length); for (let i = 0; i < b.length; i++) u[i] = b.charCodeAt(i); return u; }
function b64u(u) { let s = ""; for (let i = 0; i < u.length; i++) s += String.fromCharCode(u[i]);
  return btoa(s).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, ""); }
const hex = b => Array.from(new Uint8Array(b), x => x.toString(16).padStart(2, "0")).join("");
const unhex = h => new Uint8Array((h.match(/../g) || []).map(x => parseInt(x, 16)));
function show(t, l) { $("title").textContent = t; $("line").textContent = l || ""; }
const dprOf = () => Math.min(window.devicePixelRatio || 1, 2);
const api = p => "/api/a/" + encodeURIComponent(ref) + p + (MEMBER ? (p.includes("?") ? "&" : "?") + "rb=" + encodeURIComponent(rb) : "");
// T1028 (2026-11-26): was a bare "Nothing here." (review F4). A dead link (no word) now gets the header +
// "This link has ended" + why + what to do; no "Nobody can open it again." here: an album link may be shareable,
// and the server's 404/410 does not say which. Words ("Done.", PIN-burned, endQuiet) keep their one line.
function nothing(word) {
  k = ""; dropKeyFromUrl(); document.body.textContent = "";
  const v = document.createElement("div"); v.id = "void";
  if (word) v.textContent = word; else v.append(endedPage("It was already opened, it expired, or the sender stopped it. Ask the person who sent it for a new one."));
  document.body.append(v);
  document.title = "Abyss";
}
// T1028: same block as view.js endedPage() (hole, eyebrow, h1, one line), createElement only (strict CSP).
function endedPage(text) {
  const m = document.createElement("main"); m.className = "ended";
  const hole = document.createElement("div"); hole.className = "hole"; hole.setAttribute("aria-hidden", "true");
  const eb = document.createElement("p"); eb.className = "eyebrow"; eb.textContent = "Abyss";
  const h = document.createElement("h1"); h.textContent = "This link has ended";
  const p = document.createElement("p"); p.className = "dim"; p.textContent = text;
  m.append(hole, eb, h, p);
  return m;
}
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
const hdr = extra => Object.assign({"X-Abyss-Proof": proof}, sess ? {"X-Abyss-Session": sess.sid} : {}, extra || {});

// ---- Android gate: identical to view.js (see the long note there): Chromium private tabs only.
const TEN_GIB = 10737418240, BRAVE_QUOTA = 2147483648;
async function androidGate() {
  const ua = navigator.userAgent || "";
  if (!/Android/i.test(ua)) return "";
  if (!/Chrome\/\d+/.test(ua) || /(Firefox|FxiOS|; wv\)|Version\/\d)/.test(ua)) return "browser";
  return (await privateTab()) ? "" : "not-private";
}
async function privateTab() {
  const [idb, quota] = await Promise.all([idbInMemory().catch(() => null), quotaSaysPrivate().catch(() => null)]);
  if (idb === false || quota === false) return false;
  return idb === true || quota === true;
}
async function quotaSaysPrivate() {
  if (!navigator.storage || !navigator.storage.estimate) return null;
  const e = await navigator.storage.estimate(), q = e.quota || 0, u = e.usage || 0;
  if (!q || navigator.brave || q === BRAVE_QUOTA || q - u === TEN_GIB) return null;
  const lim = (performance.memory && performance.memory.jsHeapSizeLimit) || 1073741824;
  return q < 2 * lim;
}
async function idbInMemory() {
  if (!window.indexedDB) return null;
  const name = "abyss-probe-" + b64u(crypto.getRandomValues(new Uint8Array(6)));
  const db = await new Promise((res, rej) => { const r = indexedDB.open(name, 1);
    r.onupgradeneeded = () => r.result.createObjectStore("s"); r.onsuccess = () => res(r.result);
    r.onerror = () => rej(r.error); r.onblocked = () => rej(new Error("blocked")); });
  try {
    const probe = db.transaction("s", "readwrite", {durability: "strict"});
    if (probe.durability !== "strict") return null;
    const payload = crypto.getRandomValues(new Uint8Array(16384));
    const put = (dur, i) => new Promise((res, rej) => { const tx = db.transaction("s", "readwrite", {durability: dur});
      tx.objectStore("s").put(payload, i); tx.oncomplete = res; tx.onerror = tx.onabort = () => rej(tx.error); });
    const block = async dur => { const t = performance.now(); for (let i = 0; i < 15; i++) await put(dur, i); return performance.now() - t; };
    await block("relaxed"); await block("strict");
    const ratios = [], t0 = performance.now();
    for (let r = 0; r < 15; r++) { const a = await block("relaxed"), b = await block("strict"); ratios.push(b / Math.max(a, 0.01));
      if (r + 1 >= 7 && performance.now() - t0 > 1000) break; }
    ratios.sort((x, y) => x - y);
    return ratios[ratios.length >> 1] < 1.30;
  } finally { db.close(); try { indexedDB.deleteDatabase(name); } catch (e) {} }
}
function gate() {
  $("card").classList.add("hidden"); $("gate").classList.remove("hidden");
  $("copyLink").onclick = async () => {
    try { await navigator.clipboard.writeText(location.origin + location.pathname + "#k=" + k); $("gateMsg").textContent = "Copied. Paste it in a new private tab."; }
    catch (e) { $("gateMsg").textContent = "Copying didn't work here. Ask the sender for the link again."; }
  };
}
const extended = () => !!(window.screen && screen.isExtended === true);
function fullScreen() { try { const de = document.documentElement; if (de.requestFullscreen) de.requestFullscreen({navigationUI: "hide"}).catch(() => {}); } catch (e) {}
  primeMedia(); }
// iPhone/iPad Safari (2026-11-24), the same two fixes as view.js (see there): media elements unlocked by load() inside
// the open tap and reused by loadPart (a touch hold is not a tap for WebKit: play() was refused), and no devtools
// size check on Apple touch devices (outer/inner sizes differ there by Safari's bars and any zoom).
const primed = {};
function primeMedia() {
  for (const t of ["video", "audio"]) {
    if (primed[t]) continue;
    const e = document.createElement(t); e.playsInline = true; e.setAttribute("playsinline", "");
    try { e.load(); } catch (x) {}
    primed[t] = e;
  }
}
const APPLE_TOUCH = /iPhone|iPad|iPod/.test(navigator.userAgent) ||
  (/Macintosh/.test(navigator.userAgent) && navigator.maxTouchPoints > 1);

async function start() {
  if (!ref) return nothing();
  try {
    const r = await fetch(api(""), {cache: "no-store"});
    if (r.status === 410 || r.status === 404) return nothing();
    if (!r.ok) return show("Couldn't reach Abyss", "Check your connection and open the link again.");
    info = await r.json();
  } catch (e) { return show("Couldn't reach Abyss", "Check your connection and open the link again."); }
  if (!k) return show("The link is missing its key", "Ask the sender for the whole link again.");
  try { k1 = unb64u(k); } catch (e) { return show("The link was cut short", "Ask the sender for the whole link again."); }
  if (k1.length !== 32) return show("The link was cut short", "Ask the sender for the whole link again.");
  proof = hex(await hkdf(k1, "abyss-open"));
  info.part_seconds = [3, 5, 10, 30, 60, 120, 300, 0].includes(info.part_seconds) ? info.part_seconds : 5;
  if (MEMBER) { stamp = info.label + "  ·  " + new Date().toLocaleString() + "  ·  " + (info.view_code || ""); return openIt(); }
  if (!info.count) return show("This album is empty", "The sender hasn't put anything in it yet. Try the link again later.");
  if (extended()) return show("Two screens", TWO_SCREENS);
  if (await androidGate()) return gate();
  // Managed links (managed.py, 2026-11-24): "Guest pass", a loan's "returns on <date>", views left. Same viewer rules.
  if (info.managed) show((info.guest ? "Guest pass" : "Shared with you") + (info.label ? (info.guest ? " for " : ": ") + info.label : ""),
    (info.loan ? "On loan: it returns on " + new Date(info.until * 1000).toLocaleString() + ". Open it as often as you like until then."
      : info.kind === "until" ? "You can open it again until " + new Date(info.until * 1000).toLocaleString() + "."
      : "You can open it again until the sender stops the link.")
    + (info.views_left != null ? " " + info.views_left + (info.views_left === 1 ? " view" : " views") + " left." : "")
    + " View only: it can't be downloaded.");
  else show("Someone shared an album with you", info.count + (info.count === 1 ? " thing" : " things") + ". "
    + (info.kind === "once" ? "It plays once, by itself, then this link is gone."
      : info.kind === "until" ? "You can open it again until " + new Date(info.until * 1000).toLocaleString() + "."
      : "You can open it again until the sender stops the link."));
  if (info.stream) $("streamNote").classList.remove("hidden");
  if (info.hold) $("holdNote").classList.remove("hidden");
  $("warn").classList.remove("hidden");
  if (info.pin) {
    if (info.kind !== "once") $("pinHelp").textContent = "The sender gave it to you separately. 5 wrong tries in a row and the link stops.";
    $("pinBox").classList.remove("hidden"); $("unlock").onclick = pinOpen; $("pin").focus();
  } else { $("open").classList.remove("hidden"); $("open").onclick = () => info.stream ? openStream("") : openIt(""); }
}
async function pinOpen() {
  const pin = $("pin").value.trim();
  if (!/^[0-9]{4,8}$/.test(pin)) { $("pinMsg").textContent = "The PIN is 4 to 8 digits."; return; }
  fullScreen(); $("unlock").disabled = true; $("pinMsg").textContent = "Checking...";
  let ver = "";
  try { ver = await pinVerifierHex(pin); } catch (e) { $("pinMsg").textContent = "That didn't work on this browser."; $("unlock").disabled = false; return; }
  $("pin").value = "";
  return info.stream ? openStream(ver) : openIt(ver);
}
function pinRefused(status, j) {
  if (status === 410 && j.state === "pin-burned") { nothing("Too many wrong PINs. The link is gone."); return true; }
  if ((status === 403 && (j.state === "bad-pin" || j.state === "pin-needed")) || (status === 429 && j.state === "pin-slow")) {
    $("pinMsg").textContent = j.state === "bad-pin" ? "That PIN doesn't match. " + j.tries_left + (j.tries_left === 1 ? " try" : " tries") + " left."
      : (j.error || "Try again later.");
    $("unlock").disabled = false; $("pin").focus(); return true;
  }
  return false;
}

async function openIt(pinVer) {
  if (!MEMBER) { if (extended()) return show("Two screens", TWO_SCREENS); $("open").disabled = true; $("open").textContent = "Opening..."; fullScreen(); }
  let j = {};
  try {
    const opt = {method: "POST", cache: "no-store", headers: {"X-Abyss-Proof": proof}};
    if (pinVer) { opt.headers["Content-Type"] = "application/json"; opt.body = JSON.stringify({pin: pinVer}); }
    const r = await fetch(api("/open"), opt);
    j = await r.json().catch(() => ({}));
    if (info.pin && !MEMBER && pinRefused(r.status, j)) return;
    if (r.status === 403) return show(j.state === "bad-key" ? "The key doesn't match" : "It can't open here",
      j.state === "bad-key" ? "The link was changed or cut short. Nothing was opened." : (j.error || ""));
    if (r.status === 410 || r.status === 404) return nothing();
    if (!r.ok) return show("It wouldn't open", "Try the link again in a minute.");
  } catch (e) { return show("It wouldn't open", "The connection dropped. Try the link again."); }
  k = "";
  try {
    let ikm = k1;
    if (j.k2) { const k2 = unb64u(j.k2); ikm = new Uint8Array(64); ikm.set(k1); ikm.set(k2, 32); k2.fill(0); }
    const kek = await hkdf(ikm, "abyss-album/grant-kek/v1"); if (ikm !== k1) ikm.fill(0);
    albumKey = await aesOpen(kek, unb64u(j.gwrap), "abyss-album/grant/v1|" + j.aid + "|" + j.gid); kek.fill(0);
  } catch (e) { return show("The key doesn't match", "The link was changed or cut short."); }
  sess = j;
  if (!MEMBER) stamp = j.label + "  ·  " + new Date().toLocaleString() + "  ·  " + j.view_code;
  $("pinBox").classList.add("hidden");
  if (!sess.items.length) return endQuiet("This album is empty now.");
  present();
}

async function fetchPart(i) {
  const it = sess.items[i];
  const r = await fetch(api("/item/" + encodeURIComponent(it.id)), {cache: "no-store", headers: hdr()});
  if (!r.ok) throw new Error(r.status === 410 ? "gone" : "net");
  const blob = new Uint8Array(await r.arrayBuffer());
  const ik = await aesOpen(albumKey, unb64u(it.wrap), "abyss-album/item-key/v1|" + sess.aid + "|" + it.id);
  const plain = await aesOpen(ik, blob, "abyss-album/item/v1|" + sess.aid + "|" + it.id); ik.fill(0); blob.fill(0);
  const n = new DataView(plain.buffer).getUint16(0);
  return {type: it.type, mime: dec.decode(plain.subarray(2, 2 + n)), plain, body: plain.subarray(2 + n)};
}
function tile(ctx, w, h, text, dx, dy, px, alpha) {
  ctx.save(); ctx.font = "700 " + px + "px system-ui, sans-serif"; ctx.textBaseline = "middle";
  const tw = ctx.measureText(text).width + px * 3, th = px * 4;
  ctx.translate(w / 2, h / 2); ctx.rotate(-24 * Math.PI / 180);
  const R = Math.hypot(w, h), a = alpha || 0.30;
  ctx.lineWidth = Math.max(1, px / 9); ctx.strokeStyle = "rgba(0,0,0," + a + ")"; ctx.fillStyle = "rgba(255,255,255," + a + ")";
  for (let y = -R + (dy % th), row = 0; y < R; y += th, row++) {
    const shift = (row % 2) * tw / 2;
    for (let x = -R + (dx % tw) - shift; x < R; x += tw) { ctx.strokeText(text, x, y); ctx.fillText(text, x, y); }
  }
  ctx.restore();
}
function paintVeil(note, big) {
  const v = $("veil"), dpr = dprOf(), w = Math.round(innerWidth * dpr), h = Math.round(innerHeight * dpr);
  v.width = w; v.height = h;
  const ctx = v.getContext("2d"); ctx.fillStyle = "#000"; ctx.fillRect(0, 0, w, h);
  tile(ctx, w, h, stamp + (big ? "  ·  Abyss · captured" : ""), 0, 0, Math.round(14 * dpr), big ? 0.22 : 0.14);
  const px = Math.max(16 * dpr, Math.min(w / 13, h / 9));
  ctx.save(); ctx.translate(w / 2, h / 2); ctx.textAlign = "center"; ctx.textBaseline = "middle";
  let lines = [];
  if (big) {
    const sp = stamp.split("  ·  ");
    lines = ["Abyss · captured", sp[0] || "", sp[1] || "", "view code " + (sp[2] || "")];
    lines.forEach((t, i) => { const size = i === 0 ? px * 1.1 : px * 0.8;
      ctx.font = "800 " + Math.round(size) + "px system-ui, sans-serif"; const y = (i - (lines.length - 1) / 2) * px * 1.25;
      ctx.lineWidth = Math.max(2, size / 7); ctx.strokeStyle = "rgba(0,0,0,0.9)"; ctx.strokeText(t, 0, y);
      ctx.fillStyle = i === 0 ? "rgba(255,138,61,0.95)" : "rgba(255,255,255,0.92)"; ctx.fillText(t, 0, y); });
  }
  if (note) { ctx.font = "600 " + Math.round(px * 0.5) + "px system-ui, sans-serif"; ctx.fillStyle = "rgba(179,136,255,0.95)";
    ctx.fillText(note, 0, big ? (lines.length / 2 + 0.6) * px * 1.25 : 0); }
  ctx.restore(); v.classList.remove("hidden");
}
function fitCanvas(c, iw, ih) {
  const dpr = dprOf(), s = Math.min(innerWidth * dpr / iw, innerHeight * dpr / ih, 1);
  c.width = Math.max(1, Math.round(iw * s)); c.height = Math.max(1, Math.round(ih * s));
  c.style.width = (c.width / dpr) + "px"; c.style.height = (c.height / dpr) + "px";
}
function drawMedia() {
  if (!media || !src || !media.width || !media.height) return;
  const ctx = media.getContext("2d"); ctx.drawImage(src, 0, 0, media.width, media.height);
  if (src === el) tile(ctx, media.width, media.height, stamp, 0, 0, Math.max(14, Math.round(media.width / 28)));
}
function wipePart() {
  loadSeq++; clearTimeout(partTimer);
  if (el) { try { el.pause(); } catch (e) {} el.removeAttribute("src"); try { el.load(); } catch (e) {} }
  if (media) { media.width = 0; media.height = 0; }
  if (src && src.tagName === "CANVAS") { src.width = 0; src.height = 0; }
  media = src = el = null;
  if (pdf) { const d = pdf; pdf = null; d.destroy(); }   // ends the PDF.js worker and its copy of the bytes
  pdfPage = 0;
  if (url) { URL.revokeObjectURL(url); url = ""; }
  if (plainNow) { plainNow.fill(0); plainNow = null; }
  $("stage").textContent = "";
  window.__abyssWiped = (window.__abyssWiped || 0) + 1;               // for the browser test only
}
async function loadPart(i) {
  const seq = ++loadSeq, stage = $("stage"); cur = i;
  let it;
  try { it = await fetchPart(i); }
  catch (e) { if (e.message === "gone") { if (i + 1 < sess.items.length) return loadPart(i + 1); return finish(); }   // removed meanwhile
    return endQuiet("The connection dropped. Open the link again."); }
  if (seq !== loadSeq || burned || ended) { it.plain.fill(0); return; }
  plainNow = it.plain; window.__abyssPart = i;                          // for the browser test only
  media = document.createElement("canvas"); media.className = "media"; partT0 = performance.now();
  if (it.type === "image") {
    const bmp = await createImageBitmap(new Blob([it.body], {type: it.mime}));
    if (seq !== loadSeq || burned || ended) { bmp.close(); return; }
    fitCanvas(media, bmp.width, bmp.height);
    const s = document.createElement("canvas"); s.width = media.width; s.height = media.height;
    const sctx = s.getContext("2d"); sctx.drawImage(bmp, 0, 0, s.width, s.height); bmp.close();
    tile(sctx, s.width, s.height, stamp, 0, 0, Math.max(14, Math.round(s.width / 28)));
    src = s; stage.append(media); partT0 = performance.now();
    arm(() => { if (seq === loadSeq) next(); });
    dropKeyFromUrl();
  } else if (it.type === "video" || it.type === "audio") {
    url = URL.createObjectURL(new Blob([it.body], {type: it.mime}));
    const e = primed[it.type] || document.createElement(it.type);     // the tap-unlocked element (iPhone)
    e.className = "src"; e.src = url; e.playsInline = true; e.preload = "auto"; e.setAttribute("playsinline", "");
    e.disablePictureInPicture = true; e.disableRemotePlayback = true; e.setAttribute("controlsList", "nodownload noremoteplayback");
    e.onended = () => { if (seq === loadSeq) next(); }; e.onerror = () => { if (seq === loadSeq) next(); };
    e.addEventListener("playing", dropKeyFromUrl, {once: true});
    el = e;
    if (it.type === "video") { media.width = 0;
      e.onloadedmetadata = () => { if (seq !== loadSeq) return; fitCanvas(media, e.videoWidth || 1, e.videoHeight || 1); src = e; };
      stage.append(media);
    } else { const s = document.createElement("div"); s.className = "sound"; stage.append(s); media = null; }
    stage.append(e); e.play().catch(() => {});
  } else {
    // PDF: PDF.js gets a copy of the bytes (pdfdoc.js); ours are zeroed at once. Pages are drawn one at a time.
    let doc = null;
    try { doc = await (await import("/static/pdfdoc.js")).openPdf(it.body); } catch (e) { doc = null; }
    it.plain.fill(0);
    if (seq !== loadSeq || burned || ended) { if (doc) doc.destroy(); return; }
    stage.append(media); dropKeyFromUrl();
    if (!doc) {                                     // broken or password-protected: say so, then move on
      fitCanvas(media, 900, 500);
      const s = document.createElement("canvas"); s.width = media.width; s.height = media.height;
      const sctx = s.getContext("2d"); sctx.fillStyle = "#151024"; sctx.fillRect(0, 0, s.width, s.height);
      sctx.fillStyle = "#efe9ff"; sctx.textAlign = "center"; sctx.font = "700 " + Math.round(s.width / 24) + "px system-ui, sans-serif";
      sctx.fillText("This PDF can't be shown here", s.width / 2, s.height / 2);
      src = s; partT0 = performance.now();
      arm(() => { if (seq === loadSeq) next(); });
    } else {
      pdf = doc; window.__abyssPages = doc.pages;                   // for the browser test only
      await showPage(seq, 1);
      if (seq !== loadSeq || burned || ended) return;
    }
  }
  shown = true; $("veil").classList.add("hidden");
}
// PDF page n: drawn to fit, watermark in its pixels, part_seconds, then the next page; after the last, next item.
async function showPage(seq, n) {
  const dpr = dprOf(), doc = pdf;
  let c = null;
  try { c = await doc.draw(n, innerWidth * dpr, innerHeight * dpr); } catch (e) { c = null; }
  if (seq !== loadSeq || burned || ended || doc !== pdf) { if (c) { c.width = 0; c.height = 0; } return; }
  if (!c) return next();                            // a page PDF.js can't draw: on to the next item
  tile(c.getContext("2d"), c.width, c.height, stamp, 0, 0, Math.max(14, Math.round(c.width / 28)));
  if (src && src.tagName === "CANVAS") { src.width = 0; src.height = 0; }
  media.width = c.width; media.height = c.height;
  media.style.width = (c.width / dpr) + "px"; media.style.height = (c.height / dpr) + "px";
  src = c; pdfPage = n; window.__abyssPage = n;     // for the browser test only
  partT0 = performance.now();
  arm(() => { if (seq !== loadSeq || !viewing) return;
    if (pdf && pdfPage < pdf.pages) showPage(seq, pdfPage + 1); else next(); });
}
function report(path) { try { fetch(api(path), {method: "POST", keepalive: true, headers: hdr()}); } catch (e) {} }
// Each photo / PDF page shows for part_seconds, then the next. Jason 2026-11-24: part_seconds 0 = "until I lift my
// finger": no timer; the step waits until a second finger touches (or the wheel turns) while the first still holds;
// lifting the last finger still ends the view (hold to view).
let nextFn = null;
function arm(fn) {
  clearTimeout(partTimer); nextFn = null;
  if (info.part_seconds) partTimer = setTimeout(fn, info.part_seconds * 1000); else nextFn = fn;
}
function advance() { const f = nextFn; nextFn = null; if (f && viewing) f(); }
function next() {
  if (!viewing || burned || ended) return;
  const last = cur >= sess.items.length - 1;
  wipePart();
  if (last) { report("/passed?done=1"); return finish(); }
  loadPart(cur + 1);
}
function begin() { if (playing || !viewing) return; playing = true; loadPart(0); }
function present() {
  for (const x of ["stage", "mark", "beam"]) $(x).classList.remove("hidden");
  $("card").classList.add("hidden");
  viewing = true; graceUntil = performance.now() + 1500; sizeBase = null;
  if (!MEMBER) watchTimer = setInterval(watch, 250);
  paintVeil(info.hold ? "Hold to play" : "", false);
  if (!info.hold) begin();
  const mark = $("mark"), octx = mark.getContext("2d"), t0 = performance.now();
  let lastMark = -1e9;
  const frame = now => {
    if (ended || burned) return;
    const dpr = dprOf(), w = Math.round(innerWidth * dpr), h = Math.round(innerHeight * dpr);
    if (!MEMBER || now - lastMark > 500) {
      if (mark.width !== w || mark.height !== h) { mark.width = w; mark.height = h; }
      octx.clearRect(0, 0, w, h); const t = STILL ? 0 : (now - t0) / 1000;
      tile(octx, w, h, stamp, t * 14 * dpr, t * 9 * dpr, Math.round(16 * dpr)); lastMark = now;
    }
    if (shown && playing) drawMedia();
    if (playing) {
      let f = 0;
      if (el && el.duration) f = el.currentTime / el.duration; else if (!el) f = info.part_seconds ? (now - partT0) / (info.part_seconds * 1000) : 0;
      $("beam").style.width = (Math.min(1, f) * 100) + "vw";
    }
    raf = requestAnimationFrame(frame);
  };
  raf = requestAnimationFrame(frame);
}
function stopAll() {
  dropKeyFromUrl(); cancelAnimationFrame(raf); clearInterval(watchTimer); clearInterval(screenTimer);
  wipePart(); if (albumKey) albumKey.fill(0); if (k1) k1.fill(0); shown = false; playing = false;
  if (rfb) { const r = rfb; rfb = null; try { r.disconnect(); } catch (e) {} }
}
function finish() { if (ended || burned) return; ended = true; viewing = false; stopAll(); nothing("Done."); }
function endQuiet(msg) { if (ended || burned) return; ended = true; viewing = false; stopAll(); nothing(msg); }
function burn(reason) {
  if (burned) { if (!sent.has(reason) && sent.size < 8) { sent.add(reason); report("/burn?reason=" + encodeURIComponent(reason)); } return; }
  if (ended || !viewing) return;
  burned = true; viewing = false; sent.add(reason);
  report("/burn?reason=" + encodeURIComponent(reason));
  stopAll(); $("beam").classList.add("hidden"); $("rb").classList.add("hidden");
  paintVeil(info.kind === "once" ? "Gone. The sender sees why." : "Ended. The sender sees why.", true);
}
function watch() {
  if (!document.hasFocus()) return burn("nofocus");
  if (!APPLE_TOUCH && !document.fullscreenElement && (outerWidth - innerWidth > 160 || outerHeight - innerHeight > 200)) return burn("devtools");
  checkSize();
}
function checkSize() {
  if (!viewing || MEMBER) return;
  if (performance.now() < graceUntil || !sizeBase) { sizeBase = [innerWidth, innerHeight]; return; }
  if (Math.abs(innerWidth - sizeBase[0]) > 40 || Math.abs(innerHeight - sizeBase[1]) > 140) burn("resize");
}
if (!MEMBER && window.screen && "isExtended" in screen) {
  screenTimer = setInterval(() => { if (viewing && extended()) burn("second-screen"); }, 500);
  try { screen.addEventListener("change", () => { if (viewing && extended()) burn("second-screen"); }); } catch (e) {}
}
function pdown(e, isStream) {
  if (!viewing) return;
  if (!isStream) e.preventDefault();
  if (e.pointerType === "mouse" && e.button !== 0 && !MEMBER) return burn("button");
  if (!MEMBER && performance.now() - lastKeyAt < KEY_HOLD_MS) return burn("hold-key");
  pointers.set(e.pointerId, {x: e.clientX, y: e.clientY});
  if (pointers.size > MAX_FINGERS) return burn("fingers");
  if (pointers.size === 2 && !info.part_seconds && !isStream) return advance();   // "until lifted": 2nd finger = next
  if (isStream) playing = true; else begin();
}
function pmove(e) { const p = pointers.get(e.pointerId); if (!p || !viewing) return;
  if (Math.hypot(e.clientX - p.x, e.clientY - p.y) > DRAG_PX) burn("drag"); }
function pup(e) {
  if (!pointers.has(e.pointerId)) return;
  pointers.delete(e.pointerId);
  if (e.type === "pointercancel") return burn("pointercancel");
  if (!pointers.size && info && info.hold && viewing && playing) burn("lifted");
}
const stageEl = $("stage");
stageEl.addEventListener("pointerdown", e => pdown(e, false));
// "Until lifted" (part_seconds 0): the mouse wheel while the button is held also turns to the next page / photo.
stageEl.addEventListener("wheel", e => { e.preventDefault(); if (!info.part_seconds && pointers.size && e.deltaY > 0) advance(); },
                         {passive: false});
stageEl.addEventListener("pointermove", pmove);
for (const t of ["pointerup", "pointercancel"]) stageEl.addEventListener(t, pup);
stageEl.addEventListener("pointerleave", e => { if (e.pointerType !== "mouse") pup(e); });

// ---- Stream only albums: K1 goes to /stream (HTTPS body); the picture comes back over /rb/ws.
async function openStream(pinVer) {
  if (extended()) return show("Two screens", TWO_SCREENS);
  $("open").disabled = true; $("open").textContent = "Starting the stream..."; fullScreen();
  let j = {};
  try {
    const req = {k: b64u(k1), w: Math.round(innerWidth), h: Math.round(innerHeight)};
    if (pinVer) req.pin = pinVer;
    const r = await fetch(api("/stream"), {method: "POST", cache: "no-store",
      headers: {"Content-Type": "application/json", "X-Abyss-Proof": proof}, body: JSON.stringify(req)});
    j = await r.json().catch(() => ({}));
    if (info.pin && pinRefused(r.status, j)) return;
    if (r.status === 410 || r.status === 404) return nothing();
    if (r.status === 503) { $("open").disabled = false; $("open").textContent = "View"; $("unlock").disabled = false;
      return show("Busy", j.error || "Try again in a minute. Nothing was opened."); }
    if (!r.ok) return show("It wouldn't start", j.error || "");
  } catch (e) { return show("It wouldn't start", "Check your connection and open the link again."); }
  k = ""; k1.fill(0); $("pinBox").classList.add("hidden");
  stamp = info.label + "  ·  " + new Date().toLocaleString() + "  ·  " + (j.view_code || "");
  $("card").classList.add("hidden");
  const box = $("rb"); box.classList.remove("hidden"); $("mark").classList.remove("hidden");
  viewing = true; graceUntil = performance.now() + 1500; sizeBase = null;
  watchTimer = setInterval(watch, 250);
  const o = {capture: true, passive: true};
  box.addEventListener("pointerdown", e => pdown(e, true), o);
  window.addEventListener("pointermove", pmove, o);
  for (const t of ["pointerup", "pointercancel"]) window.addEventListener(t, pup, o);
  const mark = $("mark"), octx = mark.getContext("2d"), t0 = performance.now();
  const frame = now => { if (ended || burned) return;
    const dpr = dprOf(), w = Math.round(innerWidth * dpr), h = Math.round(innerHeight * dpr);
    if (mark.width !== w || mark.height !== h) { mark.width = w; mark.height = h; }
    octx.clearRect(0, 0, w, h); const t = STILL ? 0 : (now - t0) / 1000;
    tile(octx, w, h, stamp, t * 14 * dpr, t * 9 * dpr, Math.round(16 * dpr), 0.18); raf = requestAnimationFrame(frame); };
  raf = requestAnimationFrame(frame);
  setTimeout(() => finish(), (j.cap || 600) * 1000);
  try {
    const {default: RFB} = await import("/static/novnc/core/rfb.js");
    if (!viewing) return;
    rfb = new RFB(box, (location.protocol === "https:" ? "wss://" : "ws://") + location.host + j.ws, {wsProtocols: ["binary"]});
    rfb.scaleViewport = true; rfb.resizeSession = false; rfb.focusOnClick = false; rfb.showDotCursor = false;
    rfb.addEventListener("connect", () => dropKeyFromUrl());
    rfb.addEventListener("disconnect", () => { rfb = null; if (!burned) finish(); });
  } catch (e) { endQuiet("The stream didn't start. Open the link again."); }
}

if (!MEMBER) {
  document.addEventListener("visibilitychange", () => { if (document.hidden) burn("hidden"); });
  window.addEventListener("blur", () => burn("blur"));
  window.addEventListener("pagehide", () => burn("pagehide"));
  document.addEventListener("freeze", () => burn("freeze"));
  window.addEventListener("beforeprint", () => burn("print"));        // PDF batch: printing ends the view (CSS prints nothing)
  window.addEventListener("resize", checkSize);
  document.addEventListener("fullscreenchange", () => {
    if (document.fullscreenElement) { wasFull = true; graceUntil = performance.now() + 1500; sizeBase = null; }
    else if (wasFull) { wasFull = false; graceUntil = performance.now() + 1500; sizeBase = null; burn("fullscreen-exit"); }
  });
  document.addEventListener("pointerout", e => { if (e.pointerType === "mouse" && !e.relatedTarget) burn("left-window"); });
  document.addEventListener("keyup", e => { lastKeyAt = performance.now(); if (e.key === "PrintScreen") burn("printscreen"); });
  document.addEventListener("keydown", e => {
    lastKeyAt = performance.now(); const k2 = (e.key || "").toLowerCase(); let why = "";
    if (e.key === "PrintScreen") why = "printscreen";
    else if (e.metaKey && (e.shiftKey || e.altKey)) why = "shot-keys";
    else if (["AudioVolumeDown", "AudioVolumeUp", "VolumeDown", "VolumeUp", "Power"].includes(e.key)) why = "volume-key";
    else if (e.key === "F12" || ((e.ctrlKey || e.metaKey) && e.shiftKey && ["i", "j", "c", "s"].includes(k2)) ||
             ((e.ctrlKey || e.metaKey) && ["s", "p"].includes(k2))) why = "keys";
    else if (e.key === "Escape" && viewing) why = "closed";     // audit UI Medium: a keyboard way out of the viewer
    if (why) { e.preventDefault(); burn(why); }
  });
  document.addEventListener("dragstart", e => { e.preventDefault(); burn("drag"); });
  document.addEventListener("selectstart", e => { e.preventDefault(); if (viewing) burn("select"); });
}
document.addEventListener("contextmenu", e => { e.preventDefault(); if (viewing && !pointers.size && !MEMBER) burn("button"); });
start();
