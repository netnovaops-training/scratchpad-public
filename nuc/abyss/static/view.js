// Abyss viewer. The key arrives after "#" (never sent to the server) and leaves the address bar at once.
// The ciphertext is fetched once (the server deletes it as it hands it over), decrypted here with WebCrypto and
// shown with a watermark: recipient label + date/time + the server's 6-character view code, tiled and slowly
// drifting (so it cannot be cropped out of a screenshot or a camera recording), redrawn every frame over the media,
// and also drawn into the media pixels.
// Step 3b (2026-11-24):
//  * Album: an item holds 1-20 parts, stored back to back in one ciphertext (one open claim covers them all). Each
//    part has its own random 96-bit IV under the same item key, and "abyss:<i>/<n>" as AES-GCM additional data so a
//    part cannot be moved, dropped or swapped without failing to decrypt. One part at a time: prev/next buttons,
//    arrow keys or a quick horizontal swipe; counter "3 / 7". Every rule below applies to every part; a burn burns
//    the whole album. Items made before 3b have no parts list and no additional data: shown as one part.
//  * Hold-to-view (item option `hold`, default on): the media shows only while a finger or mouse button is held on
//    it. Release = black. A hold with 3+ fingers (Android/iOS screenshot gestures) or one that starts within 300 ms
//    of a key event (power/volume screenshot combos) burns it.
//  * Temporal split ("flicker"): even frames draw image+noise, odd frames image-noise (amplitude 40, per-view random,
//    new every 2 s). The eye averages them back to the image; one screenshot is one noisy frame.
//  * Whenever the media is hidden (released, burned, any capture hint) the screen is black WITH the watermark drawn
//    large into the black canvas pixels ("Abyss · captured"), and the moving overlay keeps running, so a screenshot
//    taken at that moment shows who it was for, not the media.
//  * More capture hints: Cmd+Shift+3/4/5 and Win+Shift+S (any Meta+Shift / Meta+Alt combo), volume/power keys,
//    pointer leaving the window, leaving full screen, a resize, document.hasFocus() false (250 ms poll), page
//    `freeze`, a drag on the media, right/middle click. Every reason is sent to /burn?reason= (Jason's notes).
// LIMIT: a browser cannot block screenshots or cameras; this deters and identifies, it does not prevent.
"use strict";
const $ = id => document.getElementById(id);
const id = (location.pathname.split("/")[2] || "").replace(/[^A-Za-z0-9_-]/g, "");
let k = new URLSearchParams(location.hash.slice(1)).get("k") || "";
try { if (k) sessionStorage.setItem("abyss:" + id, k); else k = sessionStorage.getItem("abyss:" + id) || ""; } catch (e) {}
history.replaceState(null, "", location.pathname);
const NOUN = {image: "a photo", video: "a video", audio: "a sound", document: "a document"};
const NOISE_AMP = 40, NOISE_EVERY = 2000, MIN_FPS = 50, DRAG_PX = 32, KEY_HOLD_MS = 300, MAX_FINGERS = 2;
const SWIPE_MS = 450, NAV_KEYS = ["ArrowLeft", "ArrowRight"];
let info = null, rawKey = null, viewing = false, ended = false, burned = false, raf = 0, watchTimer = 0;
let stamp = "", media = null, mctx = null, src = null, el = null, url = "", shown = false, flicker = true;
let noiseP = null, noiseM = null, noiseAt = -1e9, frameNo = 0, items = [], cur = 0, loadSeq = 0;
let lastKeyAt = -1e9, sizeBase = null, graceUntil = 0, wasFull = false;
const pointers = new Map(), sent = new Set();

function unb64u(s) { s = s.replace(/-/g, "+").replace(/_/g, "/"); while (s.length % 4) s += "=";
  const b = atob(s); const u = new Uint8Array(b.length); for (let i = 0; i < b.length; i++) u[i] = b.charCodeAt(i); return u; }
function show(t, l) { $("title").textContent = t; $("line").textContent = l || ""; }
function forget() { try { sessionStorage.removeItem("abyss:" + id); } catch (e) {} }
const dprOf = () => Math.min(window.devicePixelRatio || 1, 2);
// After, and for anything gone: black, nothing to say what it was.
function nothing(word) {
  forget();
  document.body.textContent = "";
  const v = document.createElement("div"); v.id = "void"; v.textContent = word || "Nothing here.";
  document.body.append(v);
  document.title = "Abyss";
}

async function start() {
  if (!id) return nothing();
  try {
    const r = await fetch("/api/items/" + encodeURIComponent(id), {cache: "no-store"});
    if (r.status === 410 || r.status === 404) return nothing();
    if (!r.ok) return show("Couldn't reach Abyss", "Check your connection and open the link again.");
    info = await r.json();
  } catch (e) { return show("Couldn't reach Abyss", "Check your connection and open the link again."); }
  if (info.secure_only) return show("Open in the Abyss app", "This one opens only in the Abyss app, not in a browser.");
  if (!k) return show("The link is missing its key", "Ask the sender for the whole link again.");
  info.hold = info.hold !== false;
  const parts = Array.isArray(info.parts) && info.parts.length ? info.parts : [{type: info.type, size: info.size}];
  if (parts.every(p => p.type === "document"))
    return show("A document", "document: open in step 3 (not available yet). It has not been opened.");
  const secs = info.view_seconds ? (info.view_seconds < 60 ? info.view_seconds + " seconds" : "1 minute") : "as long as it plays";
  const what = parts.length > 1 ? parts.length + " things (an album)" : (NOUN[parts[0].type] || "something");
  show("Someone sent you " + what, "It opens once, for " + secs + (parts.length > 1 ? " in all" : "") + ", then it's gone for good.");
  if (info.hold) $("holdNote").classList.remove("hidden");
  if (info.pin_wrapped) { $("pinBox").classList.remove("hidden"); $("unlock").onclick = unlock; $("pin").focus(); }
  else { rawKey = unb64u(k); ready(); }
}
function ready() { $("open").classList.remove("hidden"); $("warn").classList.remove("hidden"); $("open").onclick = openIt; }

// PIN: salt(16) | iv(12) | wrapped(48) in the link; PBKDF2-SHA256 600 000 -> AES-GCM unwraps the content key.
// Checked here before anything is opened: a wrong PIN does not use up the view.
async function unlock() {
  $("unlock").disabled = true; $("pinMsg").textContent = "Checking...";
  try {
    const w = unb64u(k);
    const base = await crypto.subtle.importKey("raw", new TextEncoder().encode($("pin").value), "PBKDF2", false, ["deriveKey"]);
    const kek = await crypto.subtle.deriveKey({name: "PBKDF2", hash: "SHA-256", salt: w.slice(0, 16), iterations: 600000},
                                              base, {name: "AES-GCM", length: 256}, false, ["decrypt"]);
    rawKey = new Uint8Array(await crypto.subtle.decrypt({name: "AES-GCM", iv: w.slice(16, 28)}, kek, w.slice(28)));
    $("pinBox").classList.add("hidden"); $("pin").value = ""; ready();
  } catch (e) { $("pinMsg").textContent = "That PIN doesn't match."; $("unlock").disabled = false; }
}

async function openIt() {
  $("open").disabled = true; $("open").textContent = "Opening...";
  // Full screen where the browser allows it (not iPhone): leaving it later is a capture hint. Needs this click.
  const de = document.documentElement;
  try { if (de.requestFullscreen) de.requestFullscreen({navigationUI: "hide"}).catch(() => {}); } catch (e) {}
  let buf, code = "";
  try {
    const r = await fetch("/api/items/" + encodeURIComponent(id) + "/open", {method: "POST", cache: "no-store"});
    if (r.status === 403) return show("Open in the Abyss app", "This one opens only in the Abyss app.");
    if (r.status === 410 || r.status === 404) return nothing();
    if (!r.ok) return show("It wouldn't open", "Ask the sender to send it again.");
    code = r.headers.get("X-View-Code") || "";
    buf = new Uint8Array(await r.arrayBuffer());
  } catch (e) { return show("It wouldn't open", "The connection dropped. It is gone now; ask the sender again."); }
  forget();
  // Parts back to back: each is iv(12) | ciphertext+tag, sizes from the item info. No parts list = one part, no AAD.
  const listed = Array.isArray(info.parts) && info.parts.length;
  const parts = listed ? info.parts : [{type: info.type, size: buf.length}];
  try {
    const ck = await crypto.subtle.importKey("raw", rawKey, "AES-GCM", false, ["decrypt"]);
    let off = 0;
    for (let i = 0; i < parts.length; i++) {
      const p = buf.subarray(off, off + parts[i].size); off += parts[i].size;
      const alg = {name: "AES-GCM", iv: p.slice(0, 12)};
      if (listed && info.aad) alg.additionalData = new TextEncoder().encode("abyss:" + i + "/" + parts.length);
      const plain = new Uint8Array(await crypto.subtle.decrypt(alg, ck, p.subarray(12)));
      const n = new DataView(plain.buffer).getUint16(0);
      const mime = new TextDecoder().decode(plain.subarray(2, 2 + n));
      items.push({type: parts[i].type, blob: new Blob([plain.subarray(2 + n)], {type: mime})});
    }
    if (off !== buf.length) throw new Error("size");
  } catch (e) { items = []; return show("The key doesn't match", "The link was changed or cut short."); }
  rawKey.fill(0); buf = null;
  stamp = info.recipient + "  ·  " + new Date().toLocaleString() + "  ·  " + code;
  present();
}

// One tile pattern of the watermark text, drawn rotated across the whole box, offset by (dx, dy).
function tile(ctx, w, h, text, dx, dy, px, alpha) {
  ctx.save();
  ctx.font = "700 " + px + "px system-ui, sans-serif";
  ctx.textBaseline = "middle";
  const tw = ctx.measureText(text).width + px * 3, th = px * 4;
  ctx.translate(w / 2, h / 2); ctx.rotate(-24 * Math.PI / 180);
  const R = Math.hypot(w, h), a = alpha || 0.30;
  ctx.lineWidth = Math.max(1, px / 9);
  ctx.strokeStyle = "rgba(0,0,0," + a + ")"; ctx.fillStyle = "rgba(255,255,255," + a + ")";
  for (let y = -R + (dy % th), row = 0; y < R; y += th, row++) {
    const shift = (row % 2) * tw / 2;
    for (let x = -R + (dx % tw) - shift; x < R; x += tw) { ctx.strokeText(text, x, y); ctx.fillText(text, x, y); }
  }
  ctx.restore();
}

// The black screen shown whenever the media is hidden: black pixels with the watermark drawn large and clear INTO
// them (recipient, date/time, view code, "Abyss · captured"), over a tiled copy. The moving overlay stays above it.
function paintVeil(note) {
  const v = $("veil"), dpr = dprOf();
  const w = Math.round(innerWidth * dpr), h = Math.round(innerHeight * dpr);
  v.width = w; v.height = h;
  const ctx = v.getContext("2d");
  ctx.fillStyle = "#000"; ctx.fillRect(0, 0, w, h);
  tile(ctx, w, h, stamp + "  ·  Abyss · captured", 0, 0, Math.round(14 * dpr), 0.22);
  const parts = stamp.split("  ·  ");
  const lines = ["Abyss · captured", parts[0] || "", parts[1] || "", "view code " + (parts[2] || "")];
  const px = Math.max(16 * dpr, Math.min(w / 13, h / 9));
  ctx.save();
  ctx.translate(w / 2, h / 2); ctx.rotate(-8 * Math.PI / 180);
  ctx.textAlign = "center"; ctx.textBaseline = "middle"; ctx.lineJoin = "round";
  lines.forEach((t, i) => {
    const size = i === 0 ? px * 1.1 : px * 0.8;
    ctx.font = "800 " + Math.round(size) + "px system-ui, sans-serif";
    const y = (i - (lines.length - 1) / 2) * px * 1.25;
    ctx.lineWidth = Math.max(2, size / 7); ctx.strokeStyle = "rgba(0,0,0,0.9)"; ctx.strokeText(t, 0, y);
    ctx.fillStyle = i === 0 ? "rgba(255,138,61,0.95)" : "rgba(255,255,255,0.92)"; ctx.fillText(t, 0, y);
  });
  if (note) {
    ctx.font = "600 " + Math.round(px * 0.5) + "px system-ui, sans-serif";
    ctx.fillStyle = "rgba(179,136,255,0.95)"; ctx.fillText(note, 0, (lines.length / 2 + 0.6) * px * 1.25);
  }
  ctx.restore();
  v.classList.remove("hidden");
}

// Per-view random noise, half resolution (2x2 blocks), split into its positive part P and negative part M so the
// two frames can be drawn with canvas compositing only (no per-frame pixel loop): even = img + P - M, odd = img - P + M.
function makeNoise(w, h) {
  const nw = Math.max(1, Math.ceil(w / 2)), nh = Math.max(1, Math.ceil(h / 2));
  const P = document.createElement("canvas"), M = document.createElement("canvas");
  P.width = M.width = nw; P.height = M.height = nh;
  const pd = new ImageData(nw, nh), md = new ImageData(nw, nh), rnd = new Uint8Array(nw * nh * 3);
  for (let o = 0; o < rnd.length; o += 65536) crypto.getRandomValues(rnd.subarray(o, Math.min(rnd.length, o + 65536)));
  for (let i = 0, j = 0; i < pd.data.length; i += 4, j += 3) {
    for (let c = 0; c < 3; c++) {
      const n = Math.round((rnd[j + c] / 255 * 2 - 1) * NOISE_AMP);
      pd.data[i + c] = n > 0 ? n : 0; md.data[i + c] = n < 0 ? -n : 0;
    }
    pd.data[i + 3] = 255; md.data[i + 3] = 255;
  }
  P.getContext("2d").putImageData(pd, 0, 0); M.getContext("2d").putImageData(md, 0, 0);
  noiseP = P; noiseM = M;
}
// a - b with compositing: invert (difference with white), add b (lighter), invert again = max(0, a - b).
function subtract(ctx, n, w, h) {
  ctx.globalCompositeOperation = "difference"; ctx.fillStyle = "#fff"; ctx.fillRect(0, 0, w, h);
  ctx.globalCompositeOperation = "lighter"; ctx.drawImage(n, 0, 0, w, h);
  ctx.globalCompositeOperation = "difference"; ctx.fillRect(0, 0, w, h);
}
function drawMedia(now) {
  if (!media || !src) return;
  const w = media.width, h = media.height;
  if (!w || !h) return;
  mctx.globalCompositeOperation = "source-over";
  mctx.drawImage(src, 0, 0, w, h);
  if (src === el) tile(mctx, w, h, stamp, 0, 0, Math.max(14, Math.round(w / 28)));
  if (!flicker) return;
  if (now - noiseAt > NOISE_EVERY || !noiseP || noiseP.width !== Math.ceil(w / 2) || noiseP.height !== Math.ceil(h / 2)) {
    makeNoise(w, h); noiseAt = now;
  }
  const [a, b] = (frameNo & 1) ? [noiseM, noiseP] : [noiseP, noiseM];
  mctx.imageSmoothingEnabled = false;
  mctx.globalCompositeOperation = "lighter"; mctx.drawImage(a, 0, 0, w, h);
  subtract(mctx, b, w, h);
  mctx.globalCompositeOperation = "source-over"; mctx.imageSmoothingEnabled = true;
}
function blackMedia() { if (mctx && media.width) { mctx.globalCompositeOperation = "source-over"; mctx.fillStyle = "#000"; mctx.fillRect(0, 0, media.width, media.height); } }

// Show or hide the media. Hidden = black media pixels + the watermark veil; video/sound paused.
function showMedia(on) {
  if (burned || ended) return;
  shown = on;
  if (on) {
    $("veil").classList.add("hidden");
    if (el) el.play().catch(() => {});
  } else {
    if (el) { try { el.pause(); } catch (e) {} }
    blackMedia();
    paintVeil(info.hold ? "Hold to view" : "");
  }
}

function fitCanvas(c, iw, ih) {
  const dpr = dprOf(), s = Math.min(innerWidth * dpr / iw, innerHeight * dpr / ih, 1);   // fit, never enlarge
  c.width = Math.max(1, Math.round(iw * s)); c.height = Math.max(1, Math.round(ih * s));
  c.style.width = (c.width / dpr) + "px"; c.style.height = (c.height / dpr) + "px";
}

// Drop the part on screen (video stopped, canvases zeroed, blob URL revoked). The veil and overlay stay.
function dropPart() {
  loadSeq++;
  if (el) { try { el.pause(); } catch (e) {} el.removeAttribute("src"); try { el.load(); } catch (e) {} }
  if (media) { media.width = 0; media.height = 0; }
  if (src && src.tagName === "CANVAS") { src.width = 0; src.height = 0; }
  media = mctx = src = el = null; noiseP = noiseM = null;
  if (url) { URL.revokeObjectURL(url); url = ""; }
  $("stage").textContent = "";
}

// Put part i on the stage. Images: decoded to a bitmap and painted (no <img>), watermark painted INTO the pixels.
// Video: the element only decodes (2 px, invisible) and is drawn frame by frame into the canvas. Sound: the
// element plays (hidden). Document: a placeholder (PDF viewing is not built yet).
async function loadPart(i) {
  dropPart();
  const seq = loadSeq, it = items[i], stage = $("stage");
  cur = i;
  $("count").textContent = (i + 1) + " / " + items.length;
  $("prev").disabled = i === 0; $("next").disabled = i === items.length - 1;
  media = document.createElement("canvas"); media.className = "media"; mctx = media.getContext("2d");
  if (it.type === "image") {
    const bmp = await createImageBitmap(it.blob);
    if (seq !== loadSeq || burned || ended) { bmp.close(); return; }
    fitCanvas(media, bmp.width, bmp.height);
    const s = document.createElement("canvas"); s.width = media.width; s.height = media.height;
    const sctx = s.getContext("2d"); sctx.drawImage(bmp, 0, 0, s.width, s.height); bmp.close();
    tile(sctx, s.width, s.height, stamp, 0, 0, Math.max(14, Math.round(s.width / 28)));
    src = s;
    stage.append(media);
  } else if (it.type === "video" || it.type === "audio") {
    url = URL.createObjectURL(it.blob);
    const e = document.createElement(it.type);
    e.className = "src"; e.src = url; e.playsInline = true; e.preload = "auto"; e.setAttribute("playsinline", "");
    e.disablePictureInPicture = true; e.disableRemotePlayback = true;
    e.setAttribute("disablePictureInPicture", ""); e.setAttribute("disableRemotePlayback", "");
    e.onended = () => { if (!info.view_seconds && items.length === 1) finish(); };
    el = e;
    if (it.type === "video") {
      media.width = 0;
      e.onloadedmetadata = () => { if (seq !== loadSeq) return; fitCanvas(media, e.videoWidth || 1, e.videoHeight || 1); src = e; if (!shown) blackMedia(); };
      stage.append(media);
    } else { const s = document.createElement("div"); s.className = "sound"; stage.append(s); media = mctx = null; }
    stage.append(e);
  } else {
    fitCanvas(media, 900, 500);
    const s = document.createElement("canvas"); s.width = media.width; s.height = media.height;
    const sctx = s.getContext("2d"); sctx.fillStyle = "#151024"; sctx.fillRect(0, 0, s.width, s.height);
    sctx.fillStyle = "#efe9ff"; sctx.textAlign = "center"; sctx.font = "700 " + Math.round(s.width / 22) + "px system-ui, sans-serif";
    sctx.fillText("A document: viewing is not built yet", s.width / 2, s.height / 2);
    src = s; stage.append(media);
  }
  showMedia(!info.hold || pointers.size > 0);
}
function go(d) {
  if (!viewing || burned || ended) return;
  const i = cur + d;
  if (i >= 0 && i < items.length) loadPart(i);
}

async function present() {
  for (const x of ["stage", "mark", "close"]) $(x).classList.remove("hidden");
  if (items.length > 1) for (const x of ["prev", "next", "count"]) $(x).classList.remove("hidden");
  $("card").classList.add("hidden");
  viewing = true;
  graceUntil = performance.now() + 1500; sizeBase = null;
  watchTimer = setInterval(watch, 250);
  paintVeil(info.hold ? "Hold to view" : "");
  await loadPart(0);
  // The moving watermark: an overlay canvas above everything, redrawn each frame, drifting ~14 px/s.
  const mark = $("mark"), octx = mark.getContext("2d"), t0 = performance.now();
  const total = info.view_seconds * 1000;
  if (total && !burned) { $("beam").classList.remove("hidden"); $("secs").classList.remove("hidden"); }
  // Frame-rate check for the flicker: if requestAnimationFrame runs below 50 fps for two 1-second windows in a row,
  // flicker is switched off for the rest of the view and the media is drawn plain. At low rates the +/- frames are
  // seen as a visible flicker (uncomfortable, and photosensitivity risk) instead of fusing into the image.
  let winStart = t0, winFrames = 0, slow = 0, warm = true;
  const frame = now => {
    if (ended) return;
    const dpr = dprOf();
    const w = Math.round(innerWidth * dpr), h = Math.round(innerHeight * dpr);
    if (mark.width !== w || mark.height !== h) { mark.width = w; mark.height = h; }
    octx.clearRect(0, 0, w, h);
    const t = (now - t0) / 1000;
    tile(octx, w, h, stamp, t * 14 * dpr, t * 9 * dpr, Math.round(16 * dpr));
    frameNo++; winFrames++;
    if (now - winStart >= 1000) {
      const fps = winFrames * 1000 / (now - winStart);
      if (!warm) { slow = fps < MIN_FPS ? slow + 1 : 0; if (slow >= 2) flicker = false; }
      warm = false; winStart = now; winFrames = 0;
    }
    if (shown && !burned) drawMedia(now);
    if (total && !burned) {
      const left = Math.max(0, 1 - (now - t0) / total);
      $("beam").style.width = (left * 100) + "vw";
      $("secs").textContent = Math.ceil(left * total / 1000) + " s";
      if (left <= 0) return finish();
    }
    raf = requestAnimationFrame(frame);
  };
  raf = requestAnimationFrame(frame);
}

function dropAll() { dropPart(); shown = false; items = []; }
function finish() {
  if (ended || burned) return;
  ended = true; viewing = false;
  cancelAnimationFrame(raf); clearInterval(watchTimer);
  dropAll(); nothing("Ended.");
}
// Tell the server (keepalive survives the page closing). Each distinct reason once, at most 8.
function report(reason) {
  if (sent.has(reason) || sent.size >= 8) return;
  sent.add(reason);
  try { fetch("/api/items/" + encodeURIComponent(id) + "/burn?reason=" + encodeURIComponent(reason), {method: "POST", keepalive: true}); } catch (e) {}
}
// A capture hint: black + large watermark at once, every part dropped, item burned. Later hints are reported too.
function burn(reason) {
  if (burned) return report(reason);
  if (ended || !viewing) return;
  burned = true; viewing = false;
  dropAll();
  for (const x of ["beam", "secs", "prev", "next", "count"]) $(x).classList.add("hidden");
  paintVeil("Gone. The sender sees why.");
  report(reason);
}

// Polled every 250 ms during the view: focus, docked devtools, window size.
function watch() {
  if (!document.hasFocus()) return burn("nofocus");
  if (!document.fullscreenElement && (outerWidth - innerWidth > 160 || outerHeight - innerHeight > 200)) return burn("devtools");
  checkSize();
}
// A resize during the view (snapping a window to a capture tool, undocking devtools). Grace after start and after
// entering full screen; small height changes (mobile toolbars) are let through.
function checkSize() {
  if (!viewing) return;
  if (performance.now() < graceUntil || !sizeBase) { sizeBase = [innerWidth, innerHeight]; return; }
  if (Math.abs(innerWidth - sizeBase[0]) > 40 || Math.abs(innerHeight - sizeBase[1]) > 140) burn("resize");
}

// Hold-to-view: pointers on the stage. More than 2 fingers, a drag, a non-primary button, or a hold that starts
// right after a key event burns. A quick horizontal flick (under 450 ms) is a swipe to the next/previous part, not a
// drag; any other move over 32 px, or a flick still held at 450 ms, is a drag.
const stageEl = $("stage");
stageEl.addEventListener("pointerdown", e => {
  if (!viewing) return;
  e.preventDefault();
  if (e.pointerType === "mouse" && e.button !== 0) return burn("button");
  if (performance.now() - lastKeyAt < KEY_HOLD_MS) return burn("hold-key");
  pointers.set(e.pointerId, {x: e.clientX, y: e.clientY, t: performance.now(), swipe: false});
  if (pointers.size > MAX_FINGERS) return burn("fingers");
  if (info.hold) showMedia(true);
});
stageEl.addEventListener("pointermove", e => {
  const p = pointers.get(e.pointerId);
  if (!p || !viewing) return;
  const dx = e.clientX - p.x, dy = e.clientY - p.y, age = performance.now() - p.t;
  if (Math.hypot(dx, dy) <= DRAG_PX) return;
  if (items.length > 1 && pointers.size === 1 && age < SWIPE_MS && Math.abs(dx) > 2 * Math.abs(dy)) p.swipe = true;
  else burn("drag");
});
function release(e) {
  const p = pointers.get(e.pointerId);
  if (!p) return;
  pointers.delete(e.pointerId);
  if (p.swipe && viewing) {
    if (performance.now() - p.t > SWIPE_MS) return burn("drag");
    if (e.type === "pointerup") go(e.clientX < p.x ? 1 : -1);
  }
  if (!pointers.size && info && info.hold && viewing) showMedia(false);
}
for (const t of ["pointerup", "pointercancel", "pointerleave"]) stageEl.addEventListener(t, release);

$("close").onclick = finish;
$("prev").onclick = () => go(-1);
$("next").onclick = () => go(1);
document.addEventListener("visibilitychange", () => { if (document.hidden) burn("hidden"); });
window.addEventListener("blur", () => burn("blur"));
window.addEventListener("pagehide", () => burn("pagehide"));
document.addEventListener("freeze", () => burn("freeze"));          // Chrome page lifecycle: tab frozen in background
window.addEventListener("resize", checkSize);
document.addEventListener("fullscreenchange", () => {
  if (document.fullscreenElement) { wasFull = true; graceUntil = performance.now() + 1500; sizeBase = null; }
  else if (wasFull) { wasFull = false; graceUntil = performance.now() + 1500; sizeBase = null; burn("fullscreen-exit"); }
});
// The mouse leaving the window (to a capture tool, another screen). Touch pointers "leave" on every lift: ignored.
document.addEventListener("pointerout", e => { if (e.pointerType === "mouse" && !e.relatedTarget) burn("left-window"); });
// Screen recording: NOT detected. No browser API reports screen capture without a permission prompt, and
// navigator.mediaDevices (enumerateDevices / devicechange) gives no labels without one and is blocked anyway by our
// Permissions-Policy camera=() microphone=(). So nothing is wired for it; recordings are left to the watermark.
document.addEventListener("keyup", e => {
  if (!NAV_KEYS.includes(e.key)) lastKeyAt = performance.now();
  if (e.key === "PrintScreen") burn("printscreen");
});
document.addEventListener("keydown", e => {
  // Arrow keys page through an album; every other key counts for the 300 ms hold rule.
  if (NAV_KEYS.includes(e.key) && !e.metaKey && !e.ctrlKey && !e.altKey) { e.preventDefault(); return go(e.key === "ArrowRight" ? 1 : -1); }
  lastKeyAt = performance.now();
  const k2 = (e.key || "").toLowerCase();
  let why = "";
  if (e.key === "PrintScreen") why = "printscreen";
  // Mac Cmd+Shift+3/4/5/6 and Windows Win+Shift+S: the OS usually swallows the final key, but the page sees the
  // Meta+Shift (or Meta+Alt, e.g. Win+Alt+R / Win+Alt+PrtScn) modifiers first. No viewer use for either combo.
  else if (e.metaKey && (e.shiftKey || e.altKey)) why = "shot-keys";
  else if (["AudioVolumeDown", "AudioVolumeUp", "VolumeDown", "VolumeUp", "Power"].includes(e.key)) why = "volume-key";
  else if (e.key === "F12" || ((e.ctrlKey || e.metaKey) && e.shiftKey && ["i", "j", "c", "s"].includes(k2)) ||
           ((e.ctrlKey || e.metaKey) && ["s", "p"].includes(k2))) why = "keys";
  if (why) { e.preventDefault(); burn(why); }
});
// Right-click / context menu with no finger down (a touch long-press also opens one: that is just blocked).
document.addEventListener("contextmenu", e => {
  e.preventDefault();
  if (viewing && !pointers.size) burn("button");
});
document.addEventListener("dragstart", e => { e.preventDefault(); burn("drag"); });
document.addEventListener("selectstart", e => { e.preventDefault(); if (viewing) burn("select"); });
start();
