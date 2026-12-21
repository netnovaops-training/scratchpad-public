// Abyss viewer. The key arrives after "#" (never sent to the server) and lives only in this page's memory
// (2026-11-24 audit 10: no sessionStorage). It stays in the address bar until the item starts playing (Jason
// 2026-11-24: so copying the address bar from the gate screen works), then leaves it (dropKeyFromUrl); also on any
// burn or end. Member mode (no gate there) drops it at once, as before.
// The ciphertext is fetched once (the server deletes it as it hands it over) and decrypted here with WebCrypto, one
// part at a time, with a watermark: recipient label + date/time + the server's 6-character view code, tiled and
// slowly drifting, redrawn every frame over the media, and also drawn into the media pixels.
//
// 2026-11-24 batch (Jason's phone test + audit):
//  * HOLD TO PLAY, NO BUTTONS. While a finger (or mouse button) is held, the item plays by itself, forward only:
//    each photo for the sender's part_seconds (3/5/10, default 5), each video once to its end (with sound: the hold
//    is the user gesture), then the next part. A passed part is wiped (its plaintext bytes zeroed, its ciphertext
//    bytes zeroed, canvas emptied, blob URL revoked) and the server is told (/passed). After the last part it ends
//    quietly ("Done."). Items with hold off play the same way without a hold. A thin bar shows each part's progress.
//  * INSTANT BURN on every hint: lifting the finger before the end, pointercancel (Android assistants such as Circle
//    to Search / Gemini / a long press of home or power open an overlay that cancels the touch), blur, tab hidden,
//    pagehide/freeze, pointer leaving the window, resize, focus lost, leaving full screen, capture/devtools keys,
//    docked devtools, a drag, 3+ fingers, a hold right after a key, right/middle click, a second screen appearing.
//    Every burn shows the big "Abyss · captured" watermark screen and tells the sender the reason.
//  * OPEN PROOF (audit 3): /open, /burn, /passed and /stream send X-Abyss-Proof = HKDF-SHA256(key, salt empty,
//    info "abyss-open"); the server keeps only its SHA-256. A cut-off or wrong key is refused before the view is spent.
//  * ANDROID GATE: only a Chromium private tab (Chrome Incognito, Brave Private, Edge InPrivate, Samsung Secret
//    mode, Opera private...) may show anything (see androidGate). Second screen: refused (see start).
//  * STREAM ONLY items: this page never gets the ciphertext. It sends the key to /stream and shows the noVNC picture
//    of a throwaway Chromium on the NUC (abyss-rb). In that member Chromium this same script runs in "member mode"
//    (?rb=<token>): no window hints (they mean nothing in a virtual display; the recipient's page has them all),
//    no flicker, the watermark redrawn twice a second.
//  * PIN (split key, replaces the passphrase for new items): the link holds K1 only. The page asks for the PIN, makes
//    the verifier PBKDF2-SHA256(PIN, salt from GET /api/items/<id>, 600 000) and POSTs it (JSON body) with the open
//    proof (made from K1). Right: the /open answer starts with K2 (32 bytes) and the content key is
//    HKDF-SHA256(K1 || K2, info "abyss-content-v2"). Wrong: the server counts it and says how many tries are left;
//    the view is not spent; the 5th wrong PIN burns it. Stream items send the verifier to /stream; K2 then goes only
//    to the member (member mode reads it from its own /open answer). Old passphrase items (pin_wrapped) still unlock
//    here, as before, until they expire.
//  * PDF (2026-11-24, Jason: "add PDF.js viewing to Abyss now"): a document part is decrypted here as before and drawn
//    page by page by PDF.js (static/pdfdoc.js: canvas only, no text or annotation layer, PDF JavaScript never runs)
//    into the same protected canvas as a photo, the watermark painted into each page's pixels. Each page shows for
//    part_seconds, forward only, then the next page: the album "next" (no buttons). Scrolling inside the held view
//    was NOT chosen: moving a held finger more than 32 px is a capture hint (drag) and burns, and a scroll would need
//    the page to follow the finger. Printing burns (beforeprint; Ctrl/Cmd+P already did) and prints nothing (CSS).
// LIMIT: a browser cannot block screenshots or cameras; this deters and identifies, it does not prevent.
"use strict";
const $ = id => document.getElementById(id);
const id = (location.pathname.split("/")[2] || "").replace(/[^A-Za-z0-9_-]/g, "");
let k = new URLSearchParams(location.hash.slice(1)).get("k") || "";
const rb = (new URLSearchParams(location.search).get("rb") || "").replace(/[^A-Za-z0-9_-]/g, "");
const MEMBER = !!rb;                               // running inside an abyss-rb member's Chromium
// The key leaves the address bar (and history entry). Called when the first frame shows, on a stream's connect, and
// on every burn or end; the key itself stays in `k` / rawKey in memory until it is used and zeroed.
function dropKeyFromUrl() {
  try { if (location.hash) history.replaceState(null, "", location.pathname); } catch (e) {}
}
if (MEMBER) dropKeyFromUrl();
const NOUN = {image: "a photo", video: "a video", audio: "a sound", document: "a document"};
const NOISE_AMP = 40, NOISE_EVERY = 2000, MIN_FPS = 50, DRAG_PX = 32, KEY_HOLD_MS = 300, MAX_FINGERS = 2;
const TWO_SCREENS = "Disconnect the second screen or projector, then open the link again.";
let info = null, rawKey = null, proof = "", viewing = false, ended = false, burned = false, raf = 0, watchTimer = 0;
// Audit 2026-11-24 UI High 2: with prefers-reduced-motion the flicker noise is off and the watermark stands still
// (photosensitivity). The stamp is still drawn over the whole picture.
const STILL = (() => { try { return matchMedia("(prefers-reduced-motion: reduce)").matches; } catch (e) { return false; } })();
let stamp = "", media = null, mctx = null, src = null, el = null, url = "", shown = false, flicker = !MEMBER && !STILL;
let noiseP = null, noiseM = null, noiseAt = -1e9, frameNo = 0, cur = 0, loadSeq = 0, playing = false;
let buf = null, parts = [], offs = [], plainNow = null, partT0 = 0, partTimer = 0, rfb = null, screenTimer = 0;
let lastKeyAt = -1e9, sizeBase = null, graceUntil = 0, wasFull = false, viewT0 = 0;
let pdf = null, pdfPage = 0;                       // the open PDF part (pdfdoc.js) and the page on screen (1-based)
const pointers = new Map(), sent = new Set();

function unb64u(s) { s = s.replace(/-/g, "+").replace(/_/g, "/"); while (s.length % 4) s += "=";
  const b = atob(s); const u = new Uint8Array(b.length); for (let i = 0; i < b.length; i++) u[i] = b.charCodeAt(i); return u; }
function b64u(u) { let s = ""; for (let i = 0; i < u.length; i++) s += String.fromCharCode(u[i]);
  return btoa(s).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, ""); }
const hex = b => Array.from(new Uint8Array(b), x => x.toString(16).padStart(2, "0")).join("");
function show(t, l) { $("title").textContent = t; $("line").textContent = l || ""; }
const dprOf = () => Math.min(window.devicePixelRatio || 1, 2);
const qs = () => MEMBER ? "?rb=" + encodeURIComponent(rb) : "";
// After, and for anything gone: black, and nothing that names what it was.
// T1028 (2026-11-26): was a bare "Nothing here." on black (review F4: no header, no reason, no next step).
// A dead link (no word) now gets the Abyss header + "This link has ended" + why + what to do. The server
// still answers 404/410 the same for opened, expired, stopped and never-existed, so the text names no content.
// Callers that pass a word ("Done.", the PIN-burned words, endQuiet(msg)) keep their own one-line text.
function nothing(word) {
  k = ""; dropKeyFromUrl();
  document.body.textContent = "";
  const v = document.createElement("div"); v.id = "void";
  if (word) v.textContent = word;
  else v.append(endedPage("It was already opened, it expired, or the sender stopped it. Nobody can open it again. Ask the person who sent it for a new one."));
  document.body.append(v);
  document.title = "Abyss";
}
// T1028: the dead-link block (hole, eyebrow, h1, one line), built with createElement because the CSP allows no
// inline HTML tricks and nothing() has just emptied the body. Same block in aview.js; sview.js has its own page.
function endedPage(text) {
  const m = document.createElement("main"); m.className = "ended";
  const hole = document.createElement("div"); hole.className = "hole"; hole.setAttribute("aria-hidden", "true");
  const eb = document.createElement("p"); eb.className = "eyebrow"; eb.textContent = "Abyss";
  const h = document.createElement("h1"); h.textContent = "This link has ended";
  const p = document.createElement("p"); p.className = "dim"; p.textContent = text;
  m.append(hole, eb, h, p);
  return m;
}
// PIN items: the verifier the server compares, and the content key from K1 + K2.
async function pinVerifierHex(pin) {
  const base = await crypto.subtle.importKey("raw", new TextEncoder().encode(pin), "PBKDF2", false, ["deriveBits"]);
  return hex(await crypto.subtle.deriveBits({name: "PBKDF2", hash: "SHA-256", salt: unhex(info.pin_salt),
    iterations: info.pin_iter}, base, 256));
}
async function splitKey(k1, k2) {
  const ikm = new Uint8Array(64); ikm.set(k1); ikm.set(k2, 32);
  const base = await crypto.subtle.importKey("raw", ikm, "HKDF", false, ["deriveBits"]); ikm.fill(0);
  return new Uint8Array(await crypto.subtle.deriveBits({name: "HKDF", hash: "SHA-256", salt: new Uint8Array(0),
    info: new TextEncoder().encode("abyss-content-v2")}, base, 256));
}
const unhex = h => new Uint8Array((h.match(/../g) || []).map(x => parseInt(x, 16)));
async function proofOf(raw) {
  const base = await crypto.subtle.importKey("raw", raw, "HKDF", false, ["deriveBits"]);
  return hex(await crypto.subtle.deriveBits({name: "HKDF", hash: "SHA-256", salt: new Uint8Array(0),
    info: new TextEncoder().encode("abyss-open")}, base, 256));
}

// Android gate (Jason 2026-11-24: "private tab only"; widened the same day: ANY Chromium-based browser's private tab).
// A page cannot read the screenshot setting. Android Chromium private tabs block screenshots by default; Brave, Edge
// and Samsung let the recipient switch that back on in settings (Chrome only behind a hidden flag): not detectable.
// What it relies on (best effort, documented in the README "Android gate"):
//  * Chromium = UA has "Chrome/<n>" and is not Firefox and not an Android WebView ("; wv)" or "Version/x", which
//    also catches UC Browser / in-app browsers). Chrome, Brave (same UA as Chrome, navigator.brave), Edge (EdgA),
//    Samsung Internet (SamsungBrowser), Opera (OPR) all pass this part. A browser that lies in its UA passes it.
//  * Private = two signals; at least one must say "private" and neither may say "normal" (privateTab below):
//    1. IndexedDB durability timing (the method detectIncognito v1.8.1 uses for Chrome, Brave, Edge, Opera): a
//       private tab's IndexedDB is in memory, so a durability "strict" commit (fsync on disk) costs about the same
//       as a "relaxed" one; on disk it costs much more. Median strict/relaxed ratio < 1.30 = private. Measured
//       2026-11-24, Chrome 158 on the PC: private 0.96-1.03, a disk profile 3.0-3.6. Abstains (null) where the
//       browser ignores the durability option or anything throws.
//    2. navigator.storage.estimate() quota (the old check), now used only when it says something: Chrome 133+
//       reports usage + exactly 10 GiB in every mode (blink-dev "Predictable reported storage quota"; measured:
//       10737418240 in both private and disk profiles), and Brave hard-codes 2147483648 in every window
//       (brave-core PR 6622): both mean "unknown". Otherwise quota < 2 x performance.memory.jsHeapSizeLimit
//       (1 GiB if missing) = private (memory-backed), bigger = normal (disk-backed).
//    False "private" (passes, screenshots may NOT be blocked): a normal tab on very fast storage (ratio < 1.30)
//    whose quota says nothing. False "not private" (gated): a private mode that keeps IndexedDB on disk (Samsung
//    Secret mode is not documented either way: gated in that case), a future engine change. Neither spends the view.
// Returns "" (go on) or the reason it is gated.
const TEN_GIB = 10737418240, BRAVE_QUOTA = 2147483648;
async function androidGate() {
  const ua = navigator.userAgent || "";
  if (!/Android/i.test(ua)) return "";
  if (!/Chrome\/\d+/.test(ua) || /(Firefox|FxiOS|; wv\)|Version\/\d)/.test(ua)) return "browser";
  return (await privateTab()) ? "" : "not-private";
}
async function privateTab() {
  const [idb, quota] = await Promise.all([idbInMemory().catch(() => null), quotaSaysPrivate().catch(() => null)]);
  window.__abyssGate = {idb, quota};                              // for the browser test only (no secrets)
  if (idb === false || quota === false) return false;
  return idb === true || quota === true;
}
// Signal 2: true = memory-backed quota, false = disk-backed, null = the browser reports a fixed value (unknown).
async function quotaSaysPrivate() {
  if (!navigator.storage || !navigator.storage.estimate) return null;
  const e = await navigator.storage.estimate(), q = e.quota || 0, u = e.usage || 0;
  if (!q || navigator.brave || q === BRAVE_QUOTA || q - u === TEN_GIB) return null;
  const lim = (performance.memory && performance.memory.jsHeapSizeLimit) || 1073741824;
  return q < 2 * lim;
}
// Signal 1: true = IndexedDB in memory, false = on disk, null = can't tell. A throwaway database, deleted after.
// 15 sequential single-put commits of 16 KiB per block (no group commit), a warm-up pair, then relaxed/strict pairs:
// at least 7, at most 15, stopping after about 1 s once 7 are done.
async function idbInMemory() {
  if (!window.indexedDB) return null;
  const name = "abyss-probe-" + b64u(crypto.getRandomValues(new Uint8Array(6)));
  const db = await new Promise((res, rej) => {
    const r = indexedDB.open(name, 1);
    r.onupgradeneeded = () => r.result.createObjectStore("s");
    r.onsuccess = () => res(r.result); r.onerror = () => rej(r.error); r.onblocked = () => rej(new Error("blocked"));
  });
  try {
    const probe = db.transaction("s", "readwrite", {durability: "strict"});
    if (probe.durability !== "strict") return null;                // the option is ignored here: abstain
    const payload = crypto.getRandomValues(new Uint8Array(16384));
    const put = (dur, i) => new Promise((res, rej) => {
      const tx = db.transaction("s", "readwrite", {durability: dur});
      tx.objectStore("s").put(payload, i); tx.oncomplete = res; tx.onerror = tx.onabort = () => rej(tx.error);
    });
    const block = async dur => { const t = performance.now(); for (let i = 0; i < 15; i++) await put(dur, i);
      return performance.now() - t; };
    await block("relaxed"); await block("strict");
    const ratios = [], t0 = performance.now();
    for (let r = 0; r < 15; r++) {
      const a = await block("relaxed"), b = await block("strict");
      ratios.push(b / Math.max(a, 0.01));
      if (r + 1 >= 7 && performance.now() - t0 > 1000) break;
    }
    ratios.sort((x, y) => x - y);
    window.__abyssIdb = ratios[ratios.length >> 1];               // for the browser test only
    return ratios[ratios.length >> 1] < 1.30;
  } finally { db.close(); try { indexedDB.deleteDatabase(name); } catch (e) {} }
}
function gate() {
  $("card").classList.add("hidden"); $("gate").classList.remove("hidden");
  $("copyLink").onclick = async () => {
    const link = location.origin + location.pathname + "#k=" + k;     // the key is only in this page's memory
    try { await navigator.clipboard.writeText(link); $("gateMsg").textContent = "Copied. Paste it in a new private tab."; }
    catch (e) { $("gateMsg").textContent = "Copying didn't work here. Ask the sender for the link again."; }
  };
}
const extended = () => !!(window.screen && screen.isExtended === true);   // undefined (Firefox, Safari): ignored

async function start() {
  if (!id) return nothing();
  try {
    const r = await fetch("/api/items/" + encodeURIComponent(id) + qs(), {cache: "no-store"});
    if (r.status === 410 || r.status === 404) return nothing();
    if (!r.ok) return show("Couldn't reach Abyss", "Check your connection and open the link again.");
    info = await r.json();
  } catch (e) { return show("Couldn't reach Abyss", "Check your connection and open the link again."); }
  if (info.secure_only) return show("Open in the Abyss app", "This one opens only in the Abyss app, not in a browser.");
  if (!k) return show("The link is missing its key", "Ask the sender for the whole link again.");
  info.hold = info.hold !== false;
  info.part_seconds = [3, 5, 10, 30, 60, 120, 300, 0].includes(info.part_seconds) ? info.part_seconds : 5;
  parts = Array.isArray(info.parts) && info.parts.length ? info.parts : [{type: info.type, size: info.size}];
  if (MEMBER) {
    rawKey = unb64u(k); k = ""; proof = await proofOf(rawKey);
    stamp = info.recipient + "  ·  " + new Date().toLocaleString() + "  ·  " + (info.view_code || "");
    return openIt();
  }
  if (extended()) return show("Two screens", TWO_SCREENS);
  if (await androidGate()) return gate();
  const what = parts.length > 1 ? parts.length + " things (an album)" : (NOUN[parts[0].type] || "something");
  show("Someone sent you " + what, "It plays once, by itself, then it's gone for good.");
  if (info.stream) $("streamNote").classList.remove("hidden");
  if (info.hold) $("holdNote").classList.remove("hidden");
  if (info.pin) {                                    // PIN item: the PIN box opens it (one click)
    rawKey = unb64u(k); proof = await proofOf(rawKey);
    $("pinBox").classList.remove("hidden"); $("warn").classList.remove("hidden");
    $("unlock").onclick = pinOpen; $("pin").focus();
  } else if (info.pin_wrapped) {                     // an old passphrase item (made before the PIN batch)
    $("pinLabel").textContent = "Passphrase"; $("pinHelp").textContent = "The sender gave it to you separately.";
    $("pin").removeAttribute("inputmode"); $("unlock").textContent = "Unlock";
    $("pinBox").classList.remove("hidden"); $("unlock").onclick = unlock; $("pin").focus();
  }
  else { rawKey = unb64u(k); ready(); }
}
// PIN items: check the digits here, make the verifier (about a second), then open (or stream) with it.
async function pinOpen() {
  const pin = $("pin").value.trim();
  if (!/^[0-9]{4,8}$/.test(pin)) { $("pinMsg").textContent = "The PIN is 4 to 8 digits."; return; }
  fullScreen();                                    // inside the click (a user gesture); the PBKDF2 comes after
  $("unlock").disabled = true; $("pinMsg").textContent = "Checking...";
  let ver = "";
  try { ver = await pinVerifierHex(pin); }
  catch (e) { $("pinMsg").textContent = "That didn't work on this browser."; $("unlock").disabled = false; return; }
  $("pin").value = "";
  return info.stream ? openStream(ver) : openIt(ver);
}
// A refused PIN try. Returns true when it handled the answer (wrong, slow, burned).
function pinRefused(status, j) {
  if (status === 410 && j.state === "pin-burned") { nothing("Too many wrong PINs. It's gone."); return true; }
  if ((status === 403 && (j.state === "bad-pin" || j.state === "pin-needed")) || (status === 429 && j.state === "pin-slow")) {
    $("pinMsg").textContent = j.state === "bad-pin"
      ? "That PIN doesn't match. " + j.tries_left + (j.tries_left === 1 ? " try" : " tries") + " left. It has not been opened."
      : (j.error || "Try again later.");
    $("unlock").disabled = false; $("pin").focus();
    return true;
  }
  return false;
}
async function ready() {
  proof = await proofOf(rawKey);
  $("open").classList.remove("hidden"); $("warn").classList.remove("hidden");
  $("open").onclick = info.stream ? openStream : openIt;
}

// Passphrase: salt(16) | iv(12) | wrapped(48) in the link; PBKDF2-SHA256 600 000 -> AES-GCM unwraps the content key.
// Checked here before anything is opened: a wrong passphrase does not use up the view.
async function unlock() {
  $("unlock").disabled = true; $("pinMsg").textContent = "Checking...";
  try {
    const w = unb64u(k);
    const base = await crypto.subtle.importKey("raw", new TextEncoder().encode($("pin").value), "PBKDF2", false, ["deriveKey"]);
    const kek = await crypto.subtle.deriveKey({name: "PBKDF2", hash: "SHA-256", salt: w.slice(0, 16), iterations: 600000},
                                              base, {name: "AES-GCM", length: 256}, false, ["decrypt"]);
    rawKey = new Uint8Array(await crypto.subtle.decrypt({name: "AES-GCM", iv: w.slice(16, 28)}, kek, w.slice(28)));
    $("pinBox").classList.add("hidden"); $("pin").value = ""; ready();
  } catch (e) { $("pinMsg").textContent = "That passphrase doesn't match."; $("unlock").disabled = false; }
}
function fullScreen() {
  // Full screen where the browser allows it (not iPhone): leaving it later is a hint. Needs this click.
  const de = document.documentElement;
  try { if (de.requestFullscreen) de.requestFullscreen({navigationUI: "hide"}).catch(() => {}); } catch (e) {}
  primeMedia();
}
// iPhone/iPad Safari (2026-11-24, Jason: videos never showed on his iPhone). WebKit lets sound/video start only
// from a tap (touchend/click); a touch pointerdown (the hold) is not one, so play() was refused and the video stayed
// black. load() inside the View once / PIN tap (this click) unlocks THESE two elements for any later play()
// (WebKit keeps that per element); loadPart reuses them. Chrome was never affected (it remembers any earlier tap).
// Not provable in Playwright WebKit on Windows (it plays no MP4/MP3 at all); test_ios_pw.py checks that the element
// that plays was load()ed during the tap.
const primed = {};
function primeMedia() {
  for (const t of ["video", "audio"]) {
    if (primed[t]) continue;
    const e = document.createElement(t); e.playsInline = true; e.setAttribute("playsinline", "");
    try { e.load(); } catch (x) {}
    primed[t] = e;
  }
}
// iPhone/iPad: no docked devtools exist there, and WebKit's outerWidth/outerHeight are the whole page view while
// innerWidth/innerHeight are only the part not under Safari's bars (and shrink on any zoom), so the devtools size
// check fired at once on a phone (live burn reasons 11-24: "devtools"). Skipped there; every other hint stays.
const APPLE_TOUCH = /iPhone|iPad|iPod/.test(navigator.userAgent) ||
  (/Macintosh/.test(navigator.userAgent) && navigator.maxTouchPoints > 1);

async function openIt(pinVer) {
  if (!MEMBER) {
    if (extended()) return show("Two screens", TWO_SCREENS);
    $("open").disabled = true; $("open").textContent = "Opening..."; fullScreen();
  }
  let code = "";
  try {
    const opt = {method: "POST", cache: "no-store", headers: {"X-Abyss-Proof": proof}};
    if (typeof pinVer === "string" && pinVer) {     // the verifier goes in the body (never a header)
      opt.headers["Content-Type"] = "application/json"; opt.body = JSON.stringify({pin: pinVer});
    }
    const r = await fetch("/api/items/" + encodeURIComponent(id) + "/open" + qs(), opt);
    if (info.pin && !MEMBER && [403, 410, 429].includes(r.status)) {
      const j = await r.clone().json().catch(() => ({}));
      if (pinRefused(r.status, j)) return;
    }
    if (r.status === 403) {
      const j = await r.json().catch(() => ({}));
      return show(j.state === "bad-key" ? "The key doesn't match" : "It can't open here",
                  j.state === "bad-key" ? "The link was changed or cut short. It has not been opened." : (j.error || ""));
    }
    if (r.status === 410 || r.status === 404) return nothing();
    if (!r.ok) return show("It wouldn't open", "Ask the sender to send it again.");
    code = r.headers.get("X-View-Code") || "";
    buf = new Uint8Array(await r.arrayBuffer());
  } catch (e) { return show("It wouldn't open", "The connection dropped. It is gone now; ask the sender again."); }
  k = "";
  // A PIN item's answer starts with K2 (32 bytes): the content key is HKDF(K1 || K2); K1 and K2 are then zeroed.
  let off = 0;
  if (info.pin) {
    if (buf.length < 33) { buf.fill(0); return show("It wouldn't open", "Ask the sender to send it again."); }
    const k2 = buf.slice(0, 32); buf.fill(0, 0, 32); off = 32;
    const k1 = rawKey; rawKey = await splitKey(k1, k2); k1.fill(0); k2.fill(0);
    $("pinBox").classList.add("hidden");
  }
  // Parts back to back: each is iv(12) | ciphertext+tag, sizes from the item info. No parts list = one part, no AAD.
  if (!(Array.isArray(info.parts) && info.parts.length)) parts = [{type: info.type, size: buf.length - off}];
  offs = parts.map(p => { const o = off; off += p.size; return o; });
  if (off !== buf.length) { buf.fill(0); return show("The key doesn't match", "The link was changed or cut short."); }
  if (!MEMBER) stamp = info.recipient + "  ·  " + new Date().toLocaleString() + "  ·  " + code;
  present();
}

// Decrypt part i only when it is shown. plain = all decrypted bytes (zeroed when passed), body = the file bytes.
async function decryptPart(i) {
  const ck = await crypto.subtle.importKey("raw", rawKey, "AES-GCM", false, ["decrypt"]);
  const p = buf.subarray(offs[i], offs[i] + parts[i].size);
  const alg = {name: "AES-GCM", iv: p.slice(0, 12)};
  if (Array.isArray(info.parts) && info.parts.length && info.aad)
    alg.additionalData = new TextEncoder().encode("abyss:" + i + "/" + parts.length);
  const plain = new Uint8Array(await crypto.subtle.decrypt(alg, ck, p.subarray(12)));
  const n = new DataView(plain.buffer).getUint16(0);
  return {type: parts[i].type, mime: new TextDecoder().decode(plain.subarray(2, 2 + n)), plain, body: plain.subarray(2 + n)};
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

// The black screen: black pixels with the watermark. big = the burn screen ("Abyss · captured", recipient, time,
// view code drawn large); otherwise only the quiet tiled watermark (waiting for the hold).
function paintVeil(note, big) {
  const v = $("veil"), dpr = dprOf();
  const w = Math.round(innerWidth * dpr), h = Math.round(innerHeight * dpr);
  v.width = w; v.height = h;
  const ctx = v.getContext("2d");
  ctx.fillStyle = "#000"; ctx.fillRect(0, 0, w, h);
  tile(ctx, w, h, stamp + (big ? "  ·  Abyss · captured" : ""), 0, 0, Math.round(14 * dpr), big ? 0.22 : 0.14);
  const px = Math.max(16 * dpr, Math.min(w / 13, h / 9));
  ctx.save();
  ctx.translate(w / 2, h / 2); ctx.rotate(big ? -8 * Math.PI / 180 : 0);
  ctx.textAlign = "center"; ctx.textBaseline = "middle"; ctx.lineJoin = "round";
  let lines = [];
  if (big) {
    const sp = stamp.split("  ·  ");
    lines = ["Abyss · captured", sp[0] || "", sp[1] || "", "view code " + (sp[2] || "")];
    lines.forEach((t, i) => {
      const size = i === 0 ? px * 1.1 : px * 0.8;
      ctx.font = "800 " + Math.round(size) + "px system-ui, sans-serif";
      const y = (i - (lines.length - 1) / 2) * px * 1.25;
      ctx.lineWidth = Math.max(2, size / 7); ctx.strokeStyle = "rgba(0,0,0,0.9)"; ctx.strokeText(t, 0, y);
      ctx.fillStyle = i === 0 ? "rgba(255,138,61,0.95)" : "rgba(255,255,255,0.92)"; ctx.fillText(t, 0, y);
    });
  }
  if (note) {
    ctx.font = "600 " + Math.round(px * 0.5) + "px system-ui, sans-serif";
    ctx.fillStyle = "rgba(179,136,255,0.95)"; ctx.fillText(note, 0, big ? (lines.length / 2 + 0.6) * px * 1.25 : 0);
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

function fitCanvas(c, iw, ih) {
  const dpr = dprOf(), s = Math.min(innerWidth * dpr / iw, innerHeight * dpr / ih, 1);   // fit, never enlarge
  c.width = Math.max(1, Math.round(iw * s)); c.height = Math.max(1, Math.round(ih * s));
  c.style.width = (c.width / dpr) + "px"; c.style.height = (c.height / dpr) + "px";
}

// Wipe the part on screen: video stopped and emptied, canvases zeroed, blob URL revoked, the plaintext bytes and the
// part's ciphertext bytes overwritten with zeros. It cannot be decrypted or shown again in this view.
function wipePart(i) {
  loadSeq++; clearTimeout(partTimer);
  if (el) { try { el.pause(); } catch (e) {} el.removeAttribute("src"); try { el.load(); } catch (e) {} }
  if (media) { media.width = 0; media.height = 0; }
  if (src && src.tagName === "CANVAS") { src.width = 0; src.height = 0; }
  media = mctx = src = el = null; noiseP = noiseM = null;
  if (pdf) { const d = pdf; pdf = null; d.destroy(); }   // ends the PDF.js worker and its copy of the bytes
  pdfPage = 0;
  if (url) { URL.revokeObjectURL(url); url = ""; }
  if (plainNow) { plainNow.fill(0); plainNow = null; }
  if (buf && i >= 0 && i < parts.length) buf.fill(0, offs[i], offs[i] + parts[i].size);
  $("stage").textContent = "";
  window.__abyssWiped = (window.__abyssWiped || 0) + 1;          // for the browser test only
}

// Put part i on the stage and play it. Images: decoded to a bitmap and painted (no <img>), watermark painted INTO
// the pixels, shown for part_seconds. Video/sound: plays once to its end with sound. Document (PDF): page by page.
async function loadPart(i) {
  const seq = ++loadSeq, stage = $("stage");
  cur = i;
  let it;
  try { it = await decryptPart(i); } catch (e) { return endQuiet("The key doesn't match this part."); }
  if (seq !== loadSeq || burned || ended) { it.plain.fill(0); return; }
  plainNow = it.plain;
  media = document.createElement("canvas"); media.className = "media"; mctx = media.getContext("2d");
  partT0 = performance.now();
  window.__abyssPart = i;                                        // for the browser test only
  if (it.type === "image") {
    const bmp = await createImageBitmap(new Blob([it.body], {type: it.mime}));
    if (seq !== loadSeq || burned || ended) { bmp.close(); return; }
    fitCanvas(media, bmp.width, bmp.height);
    const s = document.createElement("canvas"); s.width = media.width; s.height = media.height;
    const sctx = s.getContext("2d"); sctx.drawImage(bmp, 0, 0, s.width, s.height); bmp.close();
    tile(sctx, s.width, s.height, stamp, 0, 0, Math.max(14, Math.round(s.width / 28)));
    src = s;
    stage.append(media);
    partT0 = performance.now();
    arm(() => { if (seq === loadSeq) next(); });
  } else if (it.type === "video" || it.type === "audio") {
    url = URL.createObjectURL(new Blob([it.body], {type: it.mime}));
    const e = primed[it.type] || document.createElement(it.type);     // the tap-unlocked element (iPhone)
    e.className = "src"; e.src = url; e.playsInline = true; e.preload = "auto"; e.setAttribute("playsinline", "");
    // No cast, no picture-in-picture, no download (Chrome shows no such buttons).
    e.disablePictureInPicture = true; e.disableRemotePlayback = true;
    e.setAttribute("disablePictureInPicture", ""); e.setAttribute("disableRemotePlayback", "");
    e.setAttribute("controlsList", "nodownload noremoteplayback");
    e.muted = false;
    e.onended = () => { if (seq === loadSeq) next(); };
    e.onerror = () => { if (seq === loadSeq) next(); };
    e.addEventListener("playing", dropKeyFromUrl, {once: true});   // its first frame: the key leaves the URL
    el = e;
    if (it.type === "video") {
      media.width = 0;
      e.onloadedmetadata = () => { if (seq !== loadSeq) return; fitCanvas(media, e.videoWidth || 1, e.videoHeight || 1); src = e; };
      stage.append(media);
    } else { const s = document.createElement("div"); s.className = "sound"; stage.append(s); media = mctx = null; }
    stage.append(e);
    e.play().catch(() => {});
  } else {
    // PDF: PDF.js gets a copy of the bytes (pdfdoc.js); ours are zeroed at once. Pages are drawn one at a time.
    let doc = null;
    try { doc = await (await import("/static/pdfdoc.js")).openPdf(it.body); } catch (e) { doc = null; }
    it.plain.fill(0);
    if (seq !== loadSeq || burned || ended) { if (doc) doc.destroy(); return; }
    stage.append(media);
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
  if (it.type !== "video" && it.type !== "audio") dropKeyFromUrl();   // a photo / placeholder is on screen now
}
// PDF page n of the part on screen: drawn to fit, watermark painted into its pixels, shown for part_seconds, then
// the next page (forward only); after the last page, the next part. The page before is zeroed when the new one is up.
async function showPage(seq, n) {
  const dpr = dprOf(), doc = pdf;
  let c = null;
  try { c = await doc.draw(n, innerWidth * dpr, innerHeight * dpr); } catch (e) { c = null; }
  if (seq !== loadSeq || burned || ended || doc !== pdf) { if (c) { c.width = 0; c.height = 0; } return; }
  if (!c) return next();                            // a page PDF.js can't draw: on to the next part
  tile(c.getContext("2d"), c.width, c.height, stamp, 0, 0, Math.max(14, Math.round(c.width / 28)));
  if (src && src.tagName === "CANVAS") { src.width = 0; src.height = 0; }
  media.width = c.width; media.height = c.height;
  media.style.width = (c.width / dpr) + "px"; media.style.height = (c.height / dpr) + "px";
  src = c; pdfPage = n; window.__abyssPage = n;     // for the browser test only
  partT0 = performance.now();
  arm(() => { if (seq !== loadSeq || !viewing) return;
    if (pdf && pdfPage < pdf.pages) showPage(seq, pdfPage + 1); else next(); });
}
// Tell the server which parts were passed (keepalive survives the page closing).
function passedReport(i, done) {
  try { fetch("/api/items/" + encodeURIComponent(id) + "/passed?part=" + i + (done ? "&done=1" : ""),
              {method: "POST", keepalive: true, headers: {"X-Abyss-Proof": proof}}); } catch (e) {}
}
// The part ended: wipe it, report it, play the next one. After the last part: done, quietly.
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
  const i = cur, last = i >= parts.length - 1;
  wipePart(i);
  passedReport(i, last);
  if (last) return finish();
  loadPart(i + 1);
}
// Start playing (the first hold, or at once when hold is off). Forward only; never restarts.
function begin() {
  if (playing || !viewing) return;
  playing = true; viewT0 = performance.now();
  loadPart(0);
}

function present() {
  for (const x of ["stage", "mark", "beam"]) $(x).classList.remove("hidden");
  $("card").classList.add("hidden");
  viewing = true;
  graceUntil = performance.now() + 1500; sizeBase = null;
  if (!MEMBER) watchTimer = setInterval(watch, 250);
  paintVeil(info.hold ? "Hold to play" : "", false);
  if (!info.hold) begin();
  // The moving watermark: an overlay canvas above everything, drifting ~14 px/s (member mode: redrawn twice a
  // second, so the VNC picture is not a full-screen change every frame).
  const mark = $("mark"), octx = mark.getContext("2d"), t0 = performance.now();
  const cap = info.view_seconds * 1000;
  // Flicker frame-rate check: under 50 fps for two 1-second windows in a row = flicker off for the rest of the view
  // (at low rates the +/- frames are seen as a visible flicker instead of fusing into the image).
  let winStart = t0, winFrames = 0, slow = 0, warm = true, lastMark = -1e9;
  const frame = now => {
    if (ended || burned) return;
    const dpr = dprOf();
    const w = Math.round(innerWidth * dpr), h = Math.round(innerHeight * dpr);
    if (!MEMBER || now - lastMark > 500) {
      if (mark.width !== w || mark.height !== h) { mark.width = w; mark.height = h; }
      octx.clearRect(0, 0, w, h);
      const t = STILL ? 0 : (now - t0) / 1000;
      tile(octx, w, h, stamp, t * 14 * dpr, t * 9 * dpr, Math.round(16 * dpr));
      lastMark = now;
    }
    frameNo++; winFrames++;
    if (now - winStart >= 1000) {
      const fps = winFrames * 1000 / (now - winStart);
      if (!warm) { slow = fps < MIN_FPS ? slow + 1 : 0; if (slow >= 2) flicker = false; }
      warm = false; winStart = now; winFrames = 0;
    }
    if (shown && playing) drawMedia(now);
    if (playing) {
      let f = 0;
      if (el && el.duration) f = el.currentTime / el.duration;
      else if (!el) f = info.part_seconds ? (now - partT0) / (info.part_seconds * 1000) : 0;
      $("beam").style.width = (Math.min(1, f) * 100) + "vw";
      if (cap && now - viewT0 > cap) { passedReport(cur, true); return finish(); }   // the sender's overall cap
    }
    raf = requestAnimationFrame(frame);
  };
  raf = requestAnimationFrame(frame);
}

function stopAll() {
  dropKeyFromUrl();                                 // every burn and every end
  cancelAnimationFrame(raf); clearInterval(watchTimer); clearInterval(screenTimer);
  wipePart(cur); if (buf) buf.fill(0); buf = null; if (rawKey) rawKey.fill(0); shown = false; playing = false;
  if (rfb) { const r = rfb; rfb = null; try { r.disconnect(); } catch (e) {} }
}
// The end (last part passed, the cap, or the stream closed): quiet, no burn.
function finish() {
  if (ended || burned) return;
  ended = true; viewing = false;
  stopAll(); nothing("Done.");
}
function endQuiet(msg) { if (ended || burned) return; ended = true; viewing = false; stopAll(); nothing(msg); }
// Tell the server (keepalive survives the page closing). Each distinct reason once, at most 8.
function report(reason) {
  if (sent.has(reason) || sent.size >= 8) return;
  sent.add(reason);
  try { fetch("/api/items/" + encodeURIComponent(id) + "/burn?reason=" + encodeURIComponent(reason),
              {method: "POST", keepalive: true, headers: {"X-Abyss-Proof": proof}}); } catch (e) {}
}
// Every hint: big watermark screen at once, every part wiped, the key zeroed, item burned. Later hints are reported.
function burn(reason) {
  if (burned) return report(reason);
  if (ended || !viewing) return;
  burned = true; viewing = false;
  report(reason);                                   // first: the reason goes out before the stream is cut
  stopAll();
  $("beam").classList.add("hidden"); $("rb").classList.add("hidden");
  paintVeil("Gone. The sender sees why.", true);
}

// Polled every 250 ms during the view: focus, docked devtools, window size.
function watch() {
  if (!document.hasFocus()) return burn("nofocus");
  if (!APPLE_TOUCH && !document.fullscreenElement && (outerWidth - innerWidth > 160 || outerHeight - innerHeight > 200)) return burn("devtools");
  checkSize();
}
// A resize during the view (snapping a window to a capture tool, undocking devtools). Grace after start and after
// entering full screen; small height changes (mobile toolbars) are let through.
function checkSize() {
  if (!viewing || MEMBER) return;
  if (performance.now() < graceUntil || !sizeBase) { sizeBase = [innerWidth, innerHeight]; return; }
  if (Math.abs(innerWidth - sizeBase[0]) > 40 || Math.abs(innerHeight - sizeBase[1]) > 140) burn("resize");
}
// A second screen or projector appearing during the view (Window Management API, Chrome only): burn. Where
// screen.isExtended does not exist (Firefox, Safari) nothing is done.
if (!MEMBER && window.screen && "isExtended" in screen) {
  screenTimer = setInterval(() => { if (viewing && extended()) burn("second-screen"); }, 500);
  try { screen.addEventListener("change", () => { if (viewing && extended()) burn("second-screen"); }); } catch (e) {}
}

// Hold to play: pointers on the stage (or the stream picture). The first hold starts playback; lifting the last
// finger before the end burns; more than 2 fingers, a drag, a non-primary button, pointercancel, or a hold that
// starts right after a key event burns.
function pdown(e, isStream) {
  if (!viewing) return;
  if (!isStream) e.preventDefault();
  if (e.pointerType === "mouse" && e.button !== 0 && !MEMBER) return burn("button");
  if (!MEMBER && performance.now() - lastKeyAt < KEY_HOLD_MS) return burn("hold-key");
  pointers.set(e.pointerId, {x: e.clientX, y: e.clientY});
  if (pointers.size > MAX_FINGERS) return burn("fingers");
  if (pointers.size === 2 && !info.part_seconds && !isStream) return advance();   // "until lifted": 2nd finger = next
  if (isStream) playing = true;
  else begin();
}
function pmove(e) {
  const p = pointers.get(e.pointerId);
  if (!p || !viewing) return;
  if (Math.hypot(e.clientX - p.x, e.clientY - p.y) > DRAG_PX) burn("drag");
}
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

// ---- Stream only: the recipient side. The key goes to /stream (HTTPS body); the picture comes back over /rb/ws.
async function openStream(pinVer) {
  if (extended()) return show("Two screens", TWO_SCREENS);
  $("open").disabled = true; $("open").textContent = "Starting the stream...";
  fullScreen();
  let j = {};
  try {
    const req = {k: b64u(rawKey), w: Math.round(innerWidth), h: Math.round(innerHeight)};
    if (typeof pinVer === "string" && pinVer) req.pin = pinVer;      // K2 never comes to this page: the member gets it
    const r = await fetch("/api/items/" + encodeURIComponent(id) + "/stream", {method: "POST", cache: "no-store",
      headers: {"Content-Type": "application/json", "X-Abyss-Proof": proof}, body: JSON.stringify(req)});
    j = await r.json().catch(() => ({}));
    if (info.pin && pinRefused(r.status, j)) return;
    if (r.status === 410 || r.status === 404) return nothing();
    if (r.status === 503) {
      $("open").disabled = false; $("open").textContent = "View once"; $("unlock").disabled = false;
      return show("Busy", j.error || "Try again in a minute. It has not been opened.");
    }
    if (!r.ok) return show(j.state === "bad-key" ? "The key doesn't match" : "It wouldn't start",
                           j.state === "bad-key" ? "The link was changed or cut short. It has not been opened." : (j.error || ""));
  } catch (e) { return show("It wouldn't start", "Check your connection and open the link again."); }
  k = ""; rawKey.fill(0); $("pinBox").classList.add("hidden");
  stamp = info.recipient + "  ·  " + new Date().toLocaleString() + "  ·  " + (j.view_code || "");
  $("card").classList.add("hidden");
  const box = $("rb"); box.classList.remove("hidden");
  $("mark").classList.remove("hidden");
  viewing = true;
  graceUntil = performance.now() + 1500; sizeBase = null;
  watchTimer = setInterval(watch, 250);
  // Our own pointer rules on the picture, in the capture phase and passive, so noVNC still gets every event. Move,
  // up and cancel are watched on the window: noVNC captures the pointer, so they are not delivered to the box
  // (2026-11-24: a lift over the stream was missed on this page and only the member saw it).
  const o = {capture: true, passive: true};
  box.addEventListener("pointerdown", e => pdown(e, true), o);
  window.addEventListener("pointermove", pmove, o);
  for (const t of ["pointerup", "pointercancel"]) window.addEventListener(t, pup, o);
  const mark = $("mark"), octx = mark.getContext("2d"), t0 = performance.now();
  const frame = now => {
    if (ended || burned) return;
    const dpr = dprOf(), w = Math.round(innerWidth * dpr), h = Math.round(innerHeight * dpr);
    if (mark.width !== w || mark.height !== h) { mark.width = w; mark.height = h; }
    octx.clearRect(0, 0, w, h);
    const t = (now - t0) / 1000;
    tile(octx, w, h, stamp, t * 14 * dpr, t * 9 * dpr, Math.round(16 * dpr), 0.18);
    raf = requestAnimationFrame(frame);
  };
  raf = requestAnimationFrame(frame);
  setTimeout(() => finish(), (j.cap || 600) * 1000);
  try {
    const {default: RFB} = await import("/static/novnc/core/rfb.js");
    if (!viewing) return;
    rfb = new RFB(box, (location.protocol === "https:" ? "wss://" : "ws://") + location.host + j.ws, {wsProtocols: ["binary"]});
    rfb.scaleViewport = true; rfb.resizeSession = false; rfb.focusOnClick = false; rfb.showDotCursor = false;
    rfb.addEventListener("connect", () => { dropKeyFromUrl(); window.__abyssRfb = "connected"; });   // for the browser test only
    rfb.addEventListener("disconnect", () => { rfb = null; window.__abyssRfb = "disconnected"; if (!burned) finish(); });
  } catch (e) { endQuiet("The stream didn't start. It is gone now; ask the sender again."); }
}

// Window-level hints. In member mode (inside the throwaway Chromium) none of these apply: they mean nothing in a
// virtual display, and the recipient's page watches them all.
if (!MEMBER) {
  document.addEventListener("visibilitychange", () => { if (document.hidden) burn("hidden"); });
  window.addEventListener("blur", () => burn("blur"));
  window.addEventListener("pagehide", () => burn("pagehide"));
  document.addEventListener("freeze", () => burn("freeze"));          // Chrome page lifecycle: tab frozen in background
  window.addEventListener("beforeprint", () => burn("print"));        // PDF batch: printing burns (the CSS prints nothing)
  window.addEventListener("resize", checkSize);
  document.addEventListener("fullscreenchange", () => {
    if (document.fullscreenElement) { wasFull = true; graceUntil = performance.now() + 1500; sizeBase = null; }
    else if (wasFull) { wasFull = false; graceUntil = performance.now() + 1500; sizeBase = null; burn("fullscreen-exit"); }
  });
  // The mouse leaving the window (to a capture tool, another screen). Touch pointers "leave" on every lift: ignored.
  document.addEventListener("pointerout", e => { if (e.pointerType === "mouse" && !e.relatedTarget) burn("left-window"); });
  // Screen recording: NOT detected. No browser API reports screen capture without a permission prompt, and
  // navigator.mediaDevices gives no labels without one and is blocked anyway by our Permissions-Policy.
  document.addEventListener("keyup", e => {
    lastKeyAt = performance.now();
    if (e.key === "PrintScreen") burn("printscreen");
  });
  document.addEventListener("keydown", e => {
    lastKeyAt = performance.now();
    const k2 = (e.key || "").toLowerCase();
    let why = "";
    if (e.key === "PrintScreen") why = "printscreen";
    // Mac Cmd+Shift+3/4/5/6 and Windows Win+Shift+S: the OS usually swallows the final key, but the page sees the
    // Meta+Shift (or Meta+Alt) modifiers first.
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
// Right-click / context menu with no finger down (a touch long-press also opens one: that is just blocked).
// Member mode: noVNC turns a touch long-press into a right button, so it is only blocked there.
document.addEventListener("contextmenu", e => {
  e.preventDefault();
  if (viewing && !pointers.size && !MEMBER) burn("button");
});
start();
