// Abyss send page. The file is encrypted HERE (AES-256-GCM, new random key) before it leaves; the key goes only
// into the link after "#". Plaintext layout (inside the encryption): u16 mime length | mime (utf-8) | file bytes.
// Upload body: one part per file, back to back, each iv (12) | ciphertext+tag. Album (step 3b, up to 20 files):
// the SAME item key for every part, a new random 96-bit iv per part, and "abyss:<i>/<n>" as AES-GCM additional data
// (so the server cannot reorder or drop parts unnoticed). The part types and sizes go in X-Abyss-Meta `parts`.
// PIN (2026-11-24, replaces the 12-character passphrase: a short secret wrapping the key IN the link can be guessed
// offline by anyone with the link). Split key: the link's #k= is K1 (32 random bytes); K2 (32 random bytes) is made
// here and the content key is HKDF-SHA256(K1 || K2, salt empty, info "abyss-content-v2"). K2 and the PIN verifier
// PBKDF2-SHA256(PIN, 16-byte salt, 600 000) are the first 64 bytes of the upload body (never a header: Caddy logs
// those); the salt goes in X-Abyss-Meta `pin`. The PIN itself never leaves this page. The server gives K2 back only
// after a right PIN, 5 wrong tries burn the item. Without a PIN the content key is K1 itself, as before.
// Thumbnails of the chosen files are made here from the local files (blob: URLs) and are never uploaded.
// Step 5 (2026-11-24): files can also come from the NAS library ("From library": /api/library/file, admin only) or
// be handed over by Novashare ("Send as Abyss": postMessage, below). Both become File objects in THIS page and go
// through the very same encrypt-then-upload path as a picked file; the server only ever receives ciphertext.
// The "Secure viewer only" choice is gone (native apps cancelled, Jason: web page only).
// 2026-11-24 batch: every photo is RE-DRAWN through a canvas before it is encrypted (that drops EXIF: GPS position,
// camera, time), with the recipient label and the date stamped small but visible into its pixels; videos are sent as
// they are (no light browser-side way to strip their tags; the page says so). The item carries its open proof:
// meta.proof = SHA-256 of HKDF-SHA256(key, salt empty, info "abyss-open"), so the server can check a viewer holds
// the key without ever seeing it (it is made from K1). New options: Stream only, each photo's time.
"use strict";
const $ = id => document.getElementById(id);
const b64u = buf => { let s = ""; const b = new Uint8Array(buf); for (let i = 0; i < b.length; i++) s += String.fromCharCode(b[i]);
  return btoa(s).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, ""); };
const MAX = 200 * 1048576, MAX_FILES = 20;
const HOLDS = [[1, "1 hour"], [12, "12 hours"], [24, "24 hours"], [168, "7 days"]];
const VIEWS = {image: [["full", "Its time"], [10, "10 s"], [30, "30 s"], [60, "1 min"]],
               video: [["full", "Whole video"], [10, "10 s"], [30, "30 s"], [60, "1 min"]],
               audio: [["full", "Whole sound"], [10, "10 s"], [30, "30 s"], [60, "1 min"]],
               document: [["full", "Its time"], [30, "30 s"], [60, "1 min"]],
               album: [["full", "To the end"], [30, "30 s"], [60, "1 min"]]};
const LABEL = {image: "Photo", video: "Video", audio: "Sound", document: "Document"};
let files = [], view = "full", hold = 24, partSecs = 5;   // files: [{file, type, thumb}]
// Jason 2026-11-24: longer page times for PDFs, and 0 = "Until lifted" (no timer: a second finger or the mouse
// wheel turns the page; lifting still ends the view). "Until lifted" needs Hold to view on (the server says so too).
const PART_SECS = [[3, "3 s"], [5, "5 s"], [10, "10 s"], [30, "30 s"], [60, "1 min"], [120, "2 min"], [300, "5 min"], [0, "Until lifted"]];

function kindOf(f) {
  const t = (f.type || "").split("/")[0];
  if (["image", "video", "audio"].includes(t)) return t;
  return f.type === "application/pdf" ? "document" : "";
}
const viewKind = () => files.length > 1 ? "album" : (files[0] ? files[0].type : "image");
function seg(box, items, cur, pick) {
  box.textContent = "";
  for (const [v, label] of items) {
    const b = document.createElement("button"); b.type = "button"; b.textContent = label;
    b.setAttribute("aria-pressed", String(v === cur));
    b.onclick = () => pick(v);
    box.append(b);
  }
}
function drawHold() { seg($("hold"), HOLDS, hold, v => { hold = v; drawHold(); }); }
function drawPartSecs() { seg($("partSecs"), PART_SECS, partSecs, v => { partSecs = v; drawPartSecs(); }); }
function drawView() {
  const opts = VIEWS[viewKind()];
  if (!opts.some(o => o[0] === view)) view = opts[0][0];
  seg($("view"), opts, view, v => { view = v; drawView(); });
}
// T1016 (2026-11-24): several files + Shareable = offer "Zip them into one file" (zipAll) instead of an error.
// The .zip is one ordinary single-file share, locked HERE like any file. Where it is made (Jason 11-24: "if a simple
// container can zip it, super fast and cheap, let's do that"): all picks from Find = the NUC zips them
// (/api/library/find/zip, Python zipfile, it reads those files anyway); anything from this device = zip.js here
// (STORED, a plain copy). Plain .zip, never .7z: it opens on every phone.
const ZIP_NAME = "Novashare-files.zip";
let zipAll = false;
function ready() {
  const share = linkType === "share", many = share && files.length > 1;
  // 2026-11-24: never disabled for a missing field (a silent grey button blocked Jason's phone); goBlock() says why.
  $("toAlbum").classList.toggle("hidden", !files.length);
  $("zipBox").classList.toggle("hidden", !many);
  if (many) {
    $("zipBtn").setAttribute("aria-pressed", String(zipAll));
    $("zipBtn").textContent = zipAll ? "Zipped: tap to undo" : "Zip them into one file";
    $("zipNote").textContent = zipAll
      ? "The " + files.length + " files go as one file, " + ZIP_NAME + " (about " + sizeText(total()) + "), locked on this device like any file."
      : "A shareable link is for one file. Zip these " + files.length + " into one, remove the others, or use an album.";
  }
  drawMore();
}
function say(t, err) { $("msg").textContent = t; $("msg").classList.toggle("err", !!err);
  if (err && t) try { $("msg").scrollIntoView({block: "nearest", behavior: "smooth"}); } catch (e) {} }
// T1030 (2026-11-27): an error about a field that may sit in the closed "More options" (end date, Stream only)
// must not name a field the user cannot see: open the details, say it in #msg AND next to the field (inlineId),
// then focus the field (web guideline: errors inline next to fields; focus the first error on submit).
function sayAt(id, t, inlineId) {
  const f = $(id), more = $("moreOpts");
  if (more && more.contains(f)) more.open = true;
  say(t, true);
  if (inlineId) $(inlineId).textContent = t;
  // T1030 finish (2026-11-27 autopilot): the finish audit found the error was shown next to the field but not
  // tied to it (no aria-invalid / aria-describedby, WCAG 3.3.1 + 1.3.1), and the scroll stayed smooth under
  // prefers-reduced-motion. endAt has no inlineId: its error already sits in #endMsg (endCheck writes it).
  f.setAttribute("aria-invalid", "true");
  const tip = inlineId || (id === "endAt" ? "endMsg" : "");
  if (tip) f.setAttribute("aria-describedby", tip);
  const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
  try { f.focus(); f.scrollIntoView({block: "center", behavior: calm ? "auto" : "smooth"}); } catch (e) {}
}
const NOBODY = "Anyone with the link";
// What stops a link, in plain words ("" = nothing). An empty name is filled, never a blocker.
// T1030: blockAt = the field a goBlock() reason is about ("" = none), so Make can open More options and focus it.
let blockAt = "";
function goBlock() {
  blockAt = "";
  if (!files.length) return "Pick a file first: Choose files, From library, or share one to Abyss.";
  if (!$("to").value.trim()) $("to").value = NOBODY;
  if (linkType === "share") {
    if (files.length > 1 && !zipAll) return "A shareable link is for one file. Tap Zip them into one file, remove the others, or use an album.";
    if (!endOk()) { blockAt = "endAt"; return "The end share date must be a few minutes to a year ahead. Or pick No end date."; }
  }
  const pin = $("pin").value.trim();
  if (pin && !/^[0-9]{6,8}$/.test(pin)) blockAt = "pin";
  if (pin && !/^[0-9]{6,8}$/.test(pin)) return "The PIN is optional. If you set one, it is 6 to 8 digits. Clear it for no PIN.";
  return "";
}
const total = () => files.reduce((n, f) => n + f.file.size, 0);

function drawFiles() {
  const t = $("dropText"); t.textContent = "";
  const b = document.createElement("b");
  b.textContent = !files.length ? "Choose a photo, video, sound or PDF"
    : files.length === 1 ? LABEL[files[0].type] + " ready" : "Album: " + files.length + " files";
  t.append(b);
  if (files.length) t.append(document.createElement("br"), sizeText(total()) + (files.length < MAX_FILES ? " · tap to add more" : ""));
  $("drop").classList.toggle("has", files.length > 0);
  const box = $("thumbs"); box.textContent = "";
  files.forEach((f, i) => {
    const d = document.createElement("div"); d.className = "thumb"; d.title = f.file.name;   // full name (audit UI)
    if (f.thumb) { const im = document.createElement("img"); im.src = f.thumb; im.alt = ""; d.append(im); }
    else d.textContent = LABEL[f.type];
    const x = document.createElement("button"); x.type = "button"; x.className = "thumbx"; x.textContent = "×";   // T1036 F9: 44x44 tap area (abyss.css .thumbx)
    x.setAttribute("aria-label", "Remove " + f.file.name);
    x.onclick = () => { if (f.thumb) URL.revokeObjectURL(f.thumb); files.splice(i, 1); drawFiles(); };
    d.append(x);
    // Trimmer (trim.js, 2026-11-24, T0999): cut a video or sound HERE, before it is encrypted. The cut File replaces
    // this one and goes through the same encrypt-then-upload path; "Save to library" in the dialog is separate.
    if (window.AbyssTrim && AbyssTrim.canTrim(f.file)) {
      if (f.trimmed) d.append(document.createElement("br"), "trimmed");
      const tb = document.createElement("button"); tb.type = "button"; tb.className = "trimb"; tb.textContent = "Trim";
      tb.setAttribute("aria-label", "Trim " + f.file.name);
      tb.onclick = async () => {
        const r = await AbyssTrim.edit(f.file);
        if (r instanceof File) {
          f.file = r; f.trimmed = true; drawFiles();
          say("Trimmed to " + AbyssTrim.fmt(r.trimInfo.length) + ". It is locked on this device when you make the link.");
        }
      };
      d.append(tb);
    }
    box.append(d);
  });
  $("videoNote").classList.toggle("hidden", !files.some(f => f.type === "video"));
  $("trimNote").classList.toggle("hidden", !window.AbyssTrim || !files.some(f => AbyssTrim.canTrim(f.file)));
  drawView(); ready();
}

// Adds File objects (picked, from the library, or handed over by Novashare) to the album. Returns how many went in.
function addFiles(picked) {
  let bad = 0, over = false, big = false, added = 0;
  for (const f of picked) {
    const type = kindOf(f);
    if (!type) { bad++; continue; }
    if (files.length >= MAX_FILES) { over = true; break; }
    if (total() + f.size > MAX) { big = true; break; }   // T1084: said after the loop (else say("") wiped it)
    files.push({file: f, type, thumb: type === "image" ? URL.createObjectURL(f) : ""});
    added++;
  }
  if (over) say("20 files at most in one album.", true);
  else if (big) say("That's over 200 MB in all.", true);
  else if (bad) say(bad === 1 ? "One file isn't a photo, video, sound or PDF; it was left out." : bad + " files aren't photos, videos, sounds or PDFs; they were left out.", true);
  else say("");
  if (files.length === 1 && (files[0].type === "video" || files[0].type === "audio")) view = "full";
  drawFiles();
  return added;
}
$("file").onchange = () => {
  const picked = Array.from($("file").files || []);
  $("file").value = "";                         // so picking the same file again still fires
  addFiles(picked);
};
$("to").oninput = ready;
$("zipBtn").onclick = () => { zipAll = !zipAll; ready(); };

const PIN_ITER = 600000;
// The PIN verifier the server compares: PBKDF2-SHA256(PIN, salt, 600 000), 32 bytes.
async function pinVerifier(pin, salt) {
  const base = await crypto.subtle.importKey("raw", new TextEncoder().encode(pin), "PBKDF2", false, ["deriveBits"]);
  return new Uint8Array(await crypto.subtle.deriveBits({name: "PBKDF2", hash: "SHA-256", salt, iterations: PIN_ITER}, base, 256));
}
// The content key of a PIN item: HKDF-SHA256(K1 || K2, salt empty, info "abyss-content-v2"), 32 bytes.
async function splitKey(k1, k2) {
  const ikm = new Uint8Array(64); ikm.set(k1); ikm.set(k2, 32);
  const base = await crypto.subtle.importKey("raw", ikm, "HKDF", false, ["deriveBits"]); ikm.fill(0);
  return new Uint8Array(await crypto.subtle.deriveBits({name: "HKDF", hash: "SHA-256", salt: new Uint8Array(0),
    info: new TextEncoder().encode("abyss-content-v2")}, base, 256));
}
// HTTP headers are ASCII: escape anything else in the JSON.
const asciiJson = o => JSON.stringify(o).replace(/[\u007f-￿]/g, c => "\\u" + c.charCodeAt(0).toString(16).padStart(4, "0"));
// T1084 (autopilot 2026-11-29): Cloudflare Free refuses any request body over 100 MB, and every .com name goes
// through the Tunnel since 11-28, so a body over PIECE_OVER goes to /api/up (pieces.py) in pieces of j.piece bytes
// (32 MB). Smaller bodies keep the proven one-request POST. Each piece carries its SHA-256 (422 = resend it); a 409
// names the server's real offset, so the loop jumps there; a dropped signal asks GET /api/up/<id> where to carry on.
// 3 failed tries in a row = cancel (the server drops the .part) and say so. Verified: see test_pieces_pw.py (sandbox).
// T1084 step 3 browser half (autopilot 2026-11-29): the piece sender itself moved to pieces.js unchanged (one copy
// for /new, /album and /shares); this wrapper keeps the /new bar and message. Returns {ok, status, j}.
const PIECE_OVER = AbyssPieces.OVER;
function sendPieces(meta, blob, target, aid) {
  say("Sending, locked, in pieces...");
  return AbyssPieces.send(meta, blob, {target, aid, progress: f => { $("bar").classList.remove("hidden"); $("fill").style.width = (f * 100) + "%"; }});
}
const hex = b => Array.from(new Uint8Array(b), x => x.toString(16).padStart(2, "0")).join("");
// The open proof the server stores: SHA-256(HKDF-SHA256(key, salt empty, info "abyss-open")).
async function proofHash(raw) {
  const base = await crypto.subtle.importKey("raw", raw, "HKDF", false, ["deriveBits"]);
  const bits = await crypto.subtle.deriveBits({name: "HKDF", hash: "SHA-256", salt: new Uint8Array(0),
    info: new TextEncoder().encode("abyss-open")}, base, 256);
  return hex(await crypto.subtle.digest("SHA-256", bits));
}
// Re-draw a photo through a canvas (drops EXIF/GPS and every other tag; keeps the visible orientation) and stamp the
// recipient label + date small but readable in the bottom-left corner. PNG stays PNG (transparency), the rest become
// JPEG 0.92. An animated GIF becomes its first frame. Returns a Blob.
async function cleanPhoto(file, label) {
  const bmp = await createImageBitmap(file, {imageOrientation: "from-image"});
  const c = document.createElement("canvas"); c.width = bmp.width; c.height = bmp.height;
  const x = c.getContext("2d"); x.drawImage(bmp, 0, 0); bmp.close();
  const px = Math.max(11, Math.round(Math.min(c.width, c.height) / 45));
  const text = label + "  ·  " + new Date().toLocaleDateString();
  x.font = "600 " + px + "px system-ui, sans-serif"; x.textBaseline = "bottom";
  x.lineWidth = Math.max(2, px / 5); x.strokeStyle = "rgba(0,0,0,0.6)"; x.fillStyle = "rgba(255,255,255,0.75)";
  x.strokeText(text, px, c.height - px * 0.6); x.fillText(text, px, c.height - px * 0.6);
  const type = file.type === "image/png" ? "image/png" : "image/jpeg";
  const out = await new Promise(r => c.toBlob(r, type, 0.92));
  c.width = c.height = 0;
  if (!out) throw new Error("photo");
  return out;
}

$("go").onclick = async () => {
  const why = goBlock();
  if (why) return blockAt ? sayAt(blockAt, why) : say(why, true);
  if (linkType === "share") return makeShare();
  const pin = $("pin").value.trim();
  if (pin && !/^[0-9]{6,8}$/.test(pin)) return say("A PIN is 6 to 8 digits.", true);   // audit #9: no 4-digit PINs
  const stream = $("stream").checked;
  if (stream && files.some(f => f.type !== "image" && f.type !== "video")) return sayAt("stream", "Stream only works for photos and videos.", "streamMsg");
  $("go").disabled = true; say("Locking it on this device...");
  try {
    const k1 = crypto.getRandomValues(new Uint8Array(32));
    let key = k1, head = null, pinMeta = null;
    if (pin) {
      const k2 = crypto.getRandomValues(new Uint8Array(32)), salt = crypto.getRandomValues(new Uint8Array(16));
      key = await splitKey(k1, k2);
      head = new Uint8Array(64); head.set(k2); head.set(await pinVerifier(pin, salt), 32); k2.fill(0);
      pinMeta = {salt: hex(salt), iter: PIN_ITER};
    }
    const ck = await crypto.subtle.importKey("raw", key, "AES-GCM", false, ["encrypt"]);
    const body = [], parts = [], n = files.length;
    for (let i = 0; i < n; i++) {
      let f = files[i].file;
      if (files[i].type === "image") f = await cleanPhoto(f, $("to").value.trim());
      const iv = crypto.getRandomValues(new Uint8Array(12));
      const mime = new TextEncoder().encode(f.type || "application/octet-stream");
      const head = new Uint8Array(2); new DataView(head.buffer).setUint16(0, mime.length);
      const plain = await new Blob([head, mime, f]).arrayBuffer();
      const ct = await crypto.subtle.encrypt({name: "AES-GCM", iv, additionalData: new TextEncoder().encode("abyss:" + i + "/" + n)}, ck, plain);
      body.push(iv, ct); parts.push({type: files[i].type, size: 12 + ct.byteLength});
    }
    const frag = b64u(k1);                       // only K1 goes in the link
    const proof = await proofHash(k1);
    key.fill(0); k1.fill(0);
    const meta = {type: files[0].type, expiry_hours: hold, view_seconds: view, recipient: $("to").value.trim(),
                  pin_wrapped: false, secure_only: false, hold: $("holdView").checked, parts, proof, stream,
                  part_seconds: partSecs === 0 && !$("holdView").checked ? 10 : partSecs};
    if (pinMeta) meta.pin = pinMeta;
    const upload = new Blob(head ? [head, ...body] : body);
    if (head) head.fill(0);
    const r = upload.size > PIECE_OVER ? await sendPieces(meta, upload) : await new Promise((resolve, reject) => {
      const x = new XMLHttpRequest();
      x.open("POST", "/api/items");
      x.setRequestHeader("Content-Type", "application/octet-stream");
      x.setRequestHeader("X-Abyss-Meta", asciiJson(meta));
      x.upload.onprogress = e => { if (e.lengthComputable) { $("bar").classList.remove("hidden"); $("fill").style.width = (e.loaded / e.total * 100) + "%"; } };
      x.onload = () => { let j = {}; try { j = JSON.parse(x.responseText); } catch (e) {} resolve({ok: x.status === 200, j}); };
      x.onerror = () => reject(new Error("net"));
      say("Sending, locked..."); x.send(upload);
    });
    if (!r.ok) { $("go").disabled = false; $("bar").classList.add("hidden"); return say(r.j.error || "That didn't send. Try again.", true); }
    $("out").value = r.j.link + "#k=" + frag;
    $("toName").textContent = meta.recipient;
    $("note").textContent = (r.j.short ? "Short link: it works for one visit." : "Full link" + (r.j.note ? " (" + r.j.note + ")" : "") + ".")
      + (pin ? " Send the PIN separately (not in the same message as the link)." : "") + (stream ? " Stream only: they get a video stream, never the file." : "");
    $("make").classList.add("hidden"); $("done").classList.remove("hidden");
    for (const f of files) if (f.thumb) URL.revokeObjectURL(f.thumb);
    files = []; $("thumbs").textContent = ""; $("pin").value = "";
    loadNotes();
  } catch (e) {
    $("go").disabled = false; say("That didn't work on this browser. Try again, or another browser.", true);
  }
};
$("copy").onclick = async () => {
  try { await navigator.clipboard.writeText($("out").value); $("note").textContent = "Copied."; }
  catch (e) { $("out").select(); $("note").textContent = "Select and copy it by hand."; }
};
$("again").onclick = () => location.reload();

// Jason's "opened" notes (step 3b): each recent link, when it was opened, and every burn reason the viewer sent.
const NOUNS = {image: "photo", video: "video", audio: "sound", document: "document"};
const REASONS = {blur: "window lost focus", hidden: "tab hidden", pagehide: "page closed", freeze: "page frozen",
  printscreen: "PrintScreen", keys: "devtools/save/print keys", "shot-keys": "screenshot shortcut",
  "volume-key": "volume/power key", devtools: "devtools open", nofocus: "focus lost (poll)",
  "left-window": "pointer left the window", "fullscreen-exit": "left full screen", resize: "window resized",
  fingers: "3+ finger hold", "hold-key": "hold right after a key", drag: "drag on the media",
  button: "right/middle click", select: "selection", lifted: "finger lifted before the end",
  pointercancel: "touch cancelled (an assistant or overlay?)", "second-screen": "second screen connected",
  "pin-tries": "too many wrong PINs"};
// T1026: dates and times without seconds (F3: "12:18:17 PM" was noise in the lists)
const when = t => t ? new Date(t * 1000).toLocaleString([], {dateStyle: "medium", timeStyle: "short"}) : "";
async function loadNotes() {
  const list = $("notesList"), msg = $("notesMsg");
  try {
    const r = await fetch("/api/items", {cache: "no-store"});
    if (!r.ok) { msg.textContent = "Notes aren't available."; return; }
    const rows = (await r.json()).items || [];
    list.textContent = "";
    msg.textContent = rows.length ? "" : "No links yet.";
    for (const it of rows) {
      const li = document.createElement("li");
      const b = document.createElement("b");
      b.textContent = it.recipient + " · " + (it.parts > 1 ? "album of " + it.parts : (NOUNS[it.type] || it.type)) + (it.hold ? " · hold" : "") + (it.stream ? " · stream" : "") + (it.pin ? " · PIN" : "");
      let line = "Sent " + when(it.created_at) + ". ";
      if (it.opened_at) line += "Opened " + when(it.opened_at) + " (code " + it.view_code + "). ";
      if (it.burned_at) line += "Burned " + when(it.burned_at) + (it.burned_during_view ? " during the view" : " before opening")
        + ": " + it.burn_reasons.map(x => REASONS[x] || x).join(", ") + ".";
      else if (it.state === "waiting") line += "Not opened yet." + (it.pin_tries ? " Wrong PINs so far: " + it.pin_tries + " of 5." : "");
      else if (it.state === "expired") line += "Expired unopened.";
      else if (it.state === "done") line += "Played to the end, no hint seen.";
      else if (it.state === "opened") line += "Seen " + (it.parts_passed || 0) + " of " + it.parts + " so far; no hint seen.";
      const s = document.createElement("small"); s.textContent = line;
      li.append(b, s); list.append(li);
    }
  } catch (e) { msg.textContent = "Notes aren't available."; }
}
// ---- step 5: "From library" (admin only; /new is behind Caddy forward_auth + admin_only, and so is /api/library)
// Step 3 "Find" (2026-11-24) adds a second tab that searches every read-only source (NAS, NUC, PC, Pi) by name,
// type and date (/api/library/find, same gates). Both tabs share one pick list; picks are fetched to this device
// and go through the same encrypt-then-upload path as a picked file.
const lib = {root: "", q: "", offset: 0, total: 0, picked: new Map(), timer: 0, on: false, findOn: false};
const libKey = it => it.root + "/" + it.path;
const libUrl = (what, it) => "/api/library/" + what + "?root=" + encodeURIComponent(it.root) + "&path=" + encodeURIComponent(it.path);
const findUrl = (what, it) => "/api/library/find/" + what + "?src=" + encodeURIComponent(it.src) + "&path=" + encodeURIComponent(it.path);
const fnd = {q: "", kind: "", src: "", offset: 0, total: 0, timer: 0, seq: 0, kinds: null, srcs: null, srcTap: false};
const KINDS = [["", "All"], ["photo", "Photos"], ["video", "Videos"], ["pdf", "PDFs"], ["document", "Documents"], ["other", "Other"]];
const KIND_WORD = {photo: "Photo", video: "Video", pdf: "PDF", document: "Doc", other: "File"};
function libSay(t, e) { $("libMsg").textContent = t; $("libMsg").classList.toggle("err", !!e); }
function findSay(t, e) { $("findMsg").textContent = t; $("findMsg").classList.toggle("err", !!e); }
const pickSay = (t, e) => ($("libFind").classList.contains("hidden") ? libSay : findSay)(t, e);
function libCount() {
  const n = lib.picked.size;
  $("libAdd").disabled = !n;
  $("libAdd").textContent = n ? "Add (" + n + ")" : "Add";
  $("libAdd").setAttribute("aria-label", n ? "Add " + n + (n === 1 ? " file" : " files") : "Add");
  $("libActions").classList.toggle("picking", n > 0);
}
// One toggle for both tabs: returns the new pressed state (false when the album is full).
function togglePick(key, entry) {
  if (lib.picked.has(key)) lib.picked.delete(key);
  else if (files.length + lib.picked.size >= MAX_FILES) { pickSay("20 files at most in one album.", true); return false; }
  else lib.picked.set(key, entry);
  libCount();
  return lib.picked.has(key);
}
function libTile(it) {
  const b = document.createElement("button"); b.type = "button"; b.className = "pick";
  b.setAttribute("aria-pressed", String(lib.picked.has(libKey(it))));
  b.setAttribute("aria-label", (it.type === "video" ? "Video " : "Photo ") + it.name);
  b.title = it.name + " · " + sizeText(it.size) + " · " + new Date(it.mtime * 1000).toLocaleDateString();
  if (it.type === "image") { const im = document.createElement("img"); im.alt = ""; im.loading = "lazy"; im.src = libUrl("thumb", it);
    im.onerror = () => im.remove(); b.append(im); }
  else { const k = document.createElement("span"); k.className = "kind"; k.textContent = "Video"; b.append(k); }
  const cap = document.createElement("span"); cap.textContent = it.name; b.append(cap);
  if (it.too_big) { b.disabled = true; b.title += " · too big"; }
  b.onclick = () => b.setAttribute("aria-pressed", String(togglePick(libKey(it), {name: it.name, url: libUrl("file", it)})));
  return b;
}
function libRoots(roots) {
  seg($("libRoots"), [["", "All"]].concat(roots.map(r => [r, r[0].toUpperCase() + r.slice(1)])), lib.root,
      v => { lib.root = v; libRoots(roots); libLoad(false); });
}
async function libLoad(more) {
  if (!more) { lib.offset = 0; $("libGrid").textContent = ""; }
  libSay("Loading…");
  try {
    const r = await fetch("/api/library?q=" + encodeURIComponent(lib.q) + "&root=" + encodeURIComponent(lib.root)
                          + "&offset=" + lib.offset, {cache: "no-store"});
    if (!r.ok) { libSay(r.status === 404 ? "No library is set up." : "The library isn't available.", true); return null; }
    const j = await r.json();
    if (!more) libRoots(j.roots || []);
    for (const it of j.items || []) $("libGrid").append(libTile(it));
    lib.offset += (j.items || []).length; lib.total = j.total || 0;
    $("libMore").classList.toggle("hidden", lib.offset >= lib.total);
    libSay(lib.total ? lib.offset + " of " + lib.total + ", newest first." : "Nothing matches.");
    return j;
  } catch (e) { libSay("The library isn't available.", true); return null; }
}

// ---- step 3: Find
function sizeText(n) { return n >= 1048576 ? (n / 1048576).toFixed(1) + " MB" : Math.max(1, Math.round(n / 1024)) + " KB"; }
function findRow(it) {
  const key = "find:" + it.src + "/" + it.path;
  const li = document.createElement("li");
  const b = document.createElement("button"); b.type = "button"; b.className = "frow";
  b.setAttribute("aria-pressed", String(lib.picked.has(key)));
  const pic = document.createElement("span"); pic.className = "fpic"; pic.textContent = KIND_WORD[it.kind] || "File";
  if (it.thumb && !it.offline) { const im = document.createElement("img"); im.alt = ""; im.loading = "lazy"; im.src = findUrl("thumb", it);
    im.onerror = () => im.remove(); pic.append(im); }
  const txt = document.createElement("span"); txt.className = "ftxt";
  const nm = document.createElement("b"); nm.textContent = it.name; b.title = it.name + " · " + it.path;
  const why = it.offline ? " · offline" : !it.sendable ? " · can't be sent" : it.too_big ? " · too big" : "";
  const meta = document.createElement("small");
  meta.textContent = sizeText(it.size) + " · " + new Date(it.mtime * 1000).toLocaleDateString() + " · " + it.src + why;
  const where = document.createElement("small"); where.className = "fpath"; where.textContent = it.path;
  txt.append(nm, meta, where);
  b.append(pic, txt);
  b.setAttribute("aria-label", (KIND_WORD[it.kind] || "File") + " " + it.name + ", " + meta.textContent);
  if (why) b.disabled = true;
  b.onclick = () => b.setAttribute("aria-pressed", String(togglePick(key, {name: it.name, url: findUrl("file", it),
                                                                           ref: {src: it.src, path: it.path}})));
  li.append(b);
  // Find duplicates (2026-11-24): older copies of the same file name hide behind a small toggle (newest is the row).
  if (it.older && it.older.length) {
    const t = document.createElement("button"); t.type = "button"; t.className = "ghost older";
    t.textContent = "older copies (" + it.older.length + ")" + (it.also && it.also.length ? " · also in " + it.also.join(", ") : "");
    t.setAttribute("aria-expanded", "false");
    const ul = document.createElement("ul"); ul.className = "olist hidden";
    t.onclick = () => { const open = ul.classList.toggle("hidden") === false; t.setAttribute("aria-expanded", String(open));
      if (open && !ul.children.length) for (const o of it.older) ul.append(findRow(o)); };
    li.append(t, ul);
  }
  return li;
}
// T1016: chips show how many match (the server's per-chip counts, j.kinds / j.srcs). Tapping a source drops a type
// chip that would hide everything there (Jason 11-24: a stale type chip + a new source = "Nothing matches").
const num = n => n == null ? "" : " · " + Number(n).toLocaleString();
const sumOf = o => Object.values(o || {}).reduce((a, b) => a + b, 0);
function findSources(list) {
  const c = fnd.srcs;
  seg($("findSrc"), [["", "Everywhere" + (c ? num(sumOf(c)) : "")]].concat(list.map(s => [s.name,
      s.name + (s.state === "online" ? "" : " · offline") + (c ? num(c[s.name] || 0) : "")])),
      fnd.src, v => { fnd.src = v; fnd.srcTap = true; findSources(list); findLoad(false); });
}
function drawKinds() {
  const c = fnd.kinds;
  seg($("findKind"), KINDS.map(([v, l]) => [v, l + (c ? num(v ? (c[v] || 0) : sumOf(c)) : "")]), fnd.kind,
      v => { fnd.kind = v; drawKinds(); findLoad(false); });
}
// From after To matches nothing: swap them (the page says so; the server swaps too). Each date bounds the other.
function findDates() {
  const f = $("findFrom"), t = $("findTo");
  let swapped = false;
  if (f.value && t.value && f.value > t.value) { const x = f.value; f.value = t.value; t.value = x; swapped = true; }
  t.min = f.value || ""; f.max = t.value || "";
  $("findFromX").classList.toggle("hidden", !f.value); $("findToX").classList.toggle("hidden", !t.value);
  return swapped;
}
function findReset() {
  fnd.q = ""; fnd.kind = ""; fnd.src = ""; fnd.srcTap = false;
  $("findQ").value = ""; $("findFrom").value = ""; $("findTo").value = "";
  findDates(); drawKinds();
}
async function findLoad(more) {
  const my = ++fnd.seq;                                     // a newer search wins over a slower older one
  if (!more) { fnd.offset = 0; $("findList").textContent = ""; }
  findSay("Searching...");
  const qs = "q=" + encodeURIComponent(fnd.q) + "&kind=" + encodeURIComponent(fnd.kind) + "&src=" + encodeURIComponent(fnd.src)
           + "&from=" + encodeURIComponent($("findFrom").value) + "&to=" + encodeURIComponent($("findTo").value) + "&offset=" + fnd.offset;
  try {
    const r = await fetch("/api/library/find?" + qs, {cache: "no-store"});
    if (my !== fnd.seq) return null;
    if (!r.ok) { findSay(r.status === 404 ? "Find is not set up." : "Find isn't available.", true); return null; }
    const j = await r.json();
    if (my !== fnd.seq) return null;
    if (!more) {
      const tapped = fnd.srcTap; fnd.srcTap = false;
      fnd.kinds = j.kinds || null; fnd.srcs = j.srcs || null;
      if (tapped && fnd.kind && !(j.total || 0) && sumOf(j.kinds) > 0) {   // the type chip hid everything there
        const was = (KINDS.find(x => x[0] === fnd.kind) || ["", "files"])[1];
        fnd.kind = ""; drawKinds();
        const r2 = await findLoad(false);
        if (r2) findSay("No " + was + " there, so every type is shown. " + $("findMsg").textContent);
        return r2;
      }
      drawKinds(); findSources(j.sources || []);
    }
    for (const it of j.items || []) $("findList").append(findRow(it));
    fnd.offset = j.next_offset != null ? j.next_offset : fnd.offset + (j.items || []).length; fnd.total = j.total || 0;
    $("findMore").classList.toggle("hidden", fnd.offset >= fnd.total);
    const off = (j.sources || []).filter(s => s.state !== "online").map(s => s.name);
    findSay((j.note ? j.note : (fnd.total ? fnd.offset + " of " + fnd.total + ", newest first." : "Nothing matches."))
            + (off.length ? " Offline: " + off.join(", ") + "." : ""));
    return j;
  } catch (e) { if (my === fnd.seq) findSay("Find isn't available.", true); return null; }
}
function showTab(which) {
  const find = which === "find";
  $("tabRecent").setAttribute("aria-selected", String(!find)); $("tabFind").setAttribute("aria-selected", String(find));
  $("libRecent").classList.toggle("hidden", find); $("libFind").classList.toggle("hidden", !find);
  if (find) { if (!$("findList").children.length) findLoad(false); $("findQ").focus(); }
  else { if (!$("libGrid").children.length) libLoad(false); $("libQ").focus(); }
}
$("tabRecent").onclick = () => showTab("recent");
$("tabFind").onclick = () => showTab("find");
$("libOpen").onclick = () => {
  $("lib").classList.remove("hidden"); lib.picked.clear(); libCount();
  $("libGrid").textContent = ""; $("findList").textContent = ""; findReset();
  $("tabRecent").classList.toggle("hidden", !lib.on); $("tabFind").classList.toggle("hidden", !lib.findOn);
  showTab(lib.on ? "recent" : "find");
};
$("libClose").onclick = () => { $("lib").classList.add("hidden"); lib.picked.clear(); libCount(); };
$("libMore").onclick = () => libLoad(true);
$("findMore").onclick = () => findLoad(true);
$("libQ").oninput = () => { clearTimeout(lib.timer); lib.timer = setTimeout(() => { lib.q = $("libQ").value.trim(); libLoad(false); }, 250); };
$("findQ").oninput = () => { clearTimeout(fnd.timer); fnd.timer = setTimeout(() => { fnd.q = $("findQ").value.trim(); findLoad(false); }, 250); };
$("findFrom").onchange = $("findTo").onchange = async () => {
  const swapped = findDates();
  const j = await findLoad(false);
  if (j && swapped) findSay("From was after To, so they were swapped. " + $("findMsg").textContent);
};
$("findFromX").onclick = () => { $("findFrom").value = ""; findDates(); findLoad(false); $("findFrom").focus(); };
$("findToX").onclick = () => { $("findTo").value = ""; findDates(); findLoad(false); $("findTo").focus(); };
$("findReset").onclick = () => { findReset(); findLoad(false); $("findQ").focus(); };
findReset();          // dates start EMPTY, even when the browser restored old values into the form
$("libAdd").onclick = async () => {
  const want = Array.from(lib.picked.values());
  if (!want.length) return;
  $("libAdd").disabled = true;
  const got = [];
  try {
    for (let i = 0; i < want.length; i++) {
      pickSay("Fetching " + (i + 1) + " of " + want.length + " to this device...");
      const r = await fetch(want[i].url, {cache: "no-store"});
      if (!r.ok) { let j = {}; try { j = await r.json(); } catch (e) {} pickSay(want[i].name + ": " + (j.error || "not available"), true); continue; }
      const blob = await r.blob();
      const nf = new File([blob], want[i].name, {type: (r.headers.get("content-type") || "").split(";")[0] || blob.type});
      if (want[i].ref) nf.findRef = want[i].ref;          // T1016: where Find found it, so the NUC can zip it
      got.push(nf);
    }
  } catch (e) { pickSay("The library stopped answering. Try again.", true); }
  const n = got.length ? addFiles(got) : 0;
  lib.picked.clear(); libCount();
  if (n) { $("lib").classList.add("hidden"); say(n === 1 ? "Added 1 from the library." : "Added " + n + " from the library."); }
};
// Show "From library" only when the library or Find answers (each is off when its env is unset).
Promise.all([
  fetch("/api/library?offset=0", {cache: "no-store"}).then(r => r.ok, () => false),
  fetch("/api/library/find?offset=0", {cache: "no-store"}).then(r => r.ok, () => false),
]).then(([a, b]) => { lib.on = a; lib.findOn = b; if (a || b) $("libOpen").classList.remove("hidden"); });

// ---- step 5: Novashare "Send as Abyss" handoff. Novashare opens /new?from=novashare with window.open; this page
// says it is ready ({type:"abyss-ready"}, sent ONLY to Novashare's origin), Novashare answers with
// {type:"abyss-files", files:[{name, type, buffer}]} (ArrayBuffers transferred, not copied), and this page
// confirms with {type:"abyss-received", count}. Checks: the message must come from Novashare's exact origin AND
// from the window that opened this one; only photos and videos; at most 20 files and 200 MB, like a pick.
const HANDOFF = (document.querySelector('meta[name="abyss-handoff"]') || {}).content || "";
if (new URLSearchParams(location.search).get("from") === "novashare" && window.opener && /^https?:\/\//.test(HANDOFF)) {
  let got = false;
  addEventListener("message", e => {
    if (got || e.origin !== HANDOFF || e.source !== window.opener) return;
    const d = e.data;
    if (!d || typeof d !== "object" || d.type !== "abyss-files" || !Array.isArray(d.files)) return;
    got = true;
    const list = [];
    for (const f of d.files.slice(0, MAX_FILES)) {
      if (!f || !(f.buffer instanceof ArrayBuffer) || typeof f.name !== "string" || typeof f.type !== "string") continue;
      if (!/^(image|video)\/[a-z0-9.+-]+$/i.test(f.type)) continue;
      list.push(new File([f.buffer], f.name.slice(0, 200) || "file", {type: f.type}));
    }
    const n = list.length ? addFiles(list) : 0;
    window.opener.postMessage({type: "abyss-received", count: n}, HANDOFF);
    if (n) say((n === 1 ? "1 file" : n + " files") + " handed over from Novashare. They are locked here before anything leaves.");
    else say("Nothing usable came from Novashare (photos and videos only).", true);
  });
  const ping = () => { if (!got && window.opener) window.opener.postMessage({type: "abyss-ready"}, HANDOFF); };
  ping();
  const t = setInterval(() => { if (got) clearInterval(t); else ping(); }, 1000);
  setTimeout(() => clearInterval(t), 60000);
}
// Albums (2026-11-24): "Add to an album instead" opens /album/ and hands the chosen files over on a one-time
// BroadcastChannel (same origin; the nonce names the channel). The album page encrypts them there, like here.
$("toAlbum").onclick = () => {
  if (!files.length || !window.BroadcastChannel) return;
  const h = b64u(crypto.getRandomValues(new Uint8Array(16))), bc = new BroadcastChannel("abyss-handoff-" + h);
  const list = files.map(f => f.file);
  let done = false;
  bc.onmessage = e => {
    if (!e.data) return;
    if (e.data.type === "album-ready" && !done) { done = true; bc.postMessage({type: "album-files", files: list}); }
    else if (e.data.type === "album-received") { say("Handed " + e.data.count + " to the album page. Pick an album there."); bc.close(); }
  };
  setTimeout(() => bc.close(), 60000);
  window.open("/album/?from=new&h=" + h, "_blank");
};
// ---- Shareable links (2026-11-24, share.py). "Link type: Shareable" makes a link that opens many times until its
// END SHARE DATE (required; 1 / 7 / 30 days or a date and time; default 7 days), with Download (not for Stream
// only), an optional PIN (split key; 5 wrong in a row lock that link), Revoke any time, and the views listed below.
// It reuses the album formats (album.py): K_share is the album key of a one-item album; the link is an album grant
// of kind "until". The file is NOT re-drawn: Download must give the original byte for byte (so a photo keeps its
// place and camera data; the page says so). The server gets only ciphertext; K1 is only in the link after the #.
// More links later for the same item: K_share is kept on the server only as owrap, sealed with this browser's
// non-extractable owner key (IndexedDB "abyss-owner"); so "New link" works from the browser that made the share.
let linkType = "once";
const END_PICKS = [[1, "1 day"], [7, "7 days"], [30, "30 days"], [-1, "No end date"]];   // -1 = until revoked (kind "open")
const MAX_END_DAYS = 366;
const te = new TextEncoder(), td = new TextDecoder();
const unb64u = s => { s = s.replace(/-/g, "+").replace(/_/g, "/"); while (s.length % 4) s += "=";
  const b = atob(s), u = new Uint8Array(b.length); for (let i = 0; i < b.length; i++) u[i] = b.charCodeAt(i); return u; };
const rid = () => b64u(crypto.getRandomValues(new Uint8Array(16)));
const localInput = t => { const d = new Date(t); d.setSeconds(0, 0);
  return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16); };
function setEndDays(days) { $("endAt").value = days < 0 ? "" : localInput(Date.now() + days * 86400000); endCheck(); drawEnd(days); }
function drawEnd(cur) { seg($("endPick"), END_PICKS, cur, setEndDays); }
const endTime = inp => { const t = new Date((inp || $("endAt")).value).getTime(); return Number.isFinite(t) ? Math.floor(t / 1000) : 0; };
// An EMPTY date = No end date (Jason 11-24: it must never block making the link).
function endOk(inp) { const t = endTime(inp), now = Date.now() / 1000; return !t || (t >= now + 120 && t <= now + MAX_END_DAYS * 86400 - 60); }
const honestShare = () => "Anyone with the link (and the PIN, if you set one) can download the original until "
  + (endTime() ? "the end date" : "you revoke it") + ", unless you choose Stream only.";
function endCheck() {
  const t = endTime();
  if (linkType === "share") $("honest").textContent = honestShare();
  $("endMsg").textContent = !t ? "No end date: it works until you revoke it." : endOk() ? "Ends " + new Date(t * 1000).toLocaleString() + "."
    : t < Date.now() / 1000 + 120 ? "Pick a time at least a few minutes ahead." : "A year at most.";
  $("endMsg").classList.toggle("err", !endOk());
  if (endOk()) $("endAt").removeAttribute("aria-invalid");  // T1030 finish: a valid date clears sayAt's mark
  ready();
}
// T1030 (2026-11-27): the "More options" summary shows the current choices, so a closed disclosure still says
// what the link will do. Redrawn from ready() (file, type and end date changes) and after any click or change
// inside the disclosure (the seg buttons redraw in their own onclick, which runs before this bubbling listener).
const labelOf = (list, v) => (list.find(o => o[0] === v) || [0, ""])[1];
function drawMore() {
  const bits = [];
  if (linkType === "share") { const t = endTime(); bits.push(t ? "Ends " + new Date(t * 1000).toLocaleDateString() : "No end date"); }
  else {
    bits.push("Waits " + labelOf(HOLDS, hold));
    bits.push(partSecs === 0 ? "Parts until lifted" : labelOf(PART_SECS, partSecs) + " a part");
    bits.push("Longest: " + labelOf(VIEWS[viewKind()], view));
    bits.push($("holdView").checked ? "Hold to play" : "No hold");
  }
  bits.push("Stream only: " + ($("stream").checked ? "on" : "off"));
  $("moreSum").textContent = bits.join(" \u00b7 ");
}
$("moreOpts").addEventListener("click", () => drawMore());
// T1030 finish: changing Stream only clears its error AND its aria-invalid (set by sayAt).
$("moreOpts").addEventListener("change", e => {
  if (e.target.id === "stream") { $("streamMsg").textContent = ""; $("stream").removeAttribute("aria-invalid"); }
  drawMore();
});
// T1030: no sticky Make while the library panel (with its own sticky Add bar) is open. Watching the class catches
// every way it opens or closes (From library, Close, Add) without touching those handlers.
new MutationObserver(() => $("make").classList.toggle("lib-on", !$("lib").classList.contains("hidden")))
  .observe($("lib"), {attributes: true, attributeFilter: ["class"]});
$("endAt").oninput = () => { drawEnd($("endAt").value ? 0 : -1); endCheck(); };
function drawType() {
  seg($("linkType"), [["once", "One-time"], ["share", "Shareable"]], linkType, v => { linkType = v; say(""); drawType(); });
  const share = linkType === "share";
  for (const e of document.querySelectorAll(".only-once")) e.classList.toggle("hidden", share);
  for (const e of document.querySelectorAll(".only-share")) e.classList.toggle("hidden", !share);
  $("typeNote").textContent = share
    ? "Opens as often as they like until its end share date (or until you revoke it), with a Download button. One file. It is sent as it is: photos keep their place and camera data."
    : "Opens one time, then it's gone.";
  $("lede").textContent = share ? "One file, shared until a date you pick. You see every view and can stop it any time."
    : "A photo, video, sound or document that opens one time, then it's gone.";
  $("go").textContent = share ? "Make the shareable link" : "Make the one-time link";
  $("honest").textContent = share ? honestShare()
    : "Anyone with the link can save the original unless you choose Stream only. On Android, a private tab blocks screenshots.";
  $("endAt").min = localInput(Date.now() + 180000); $("endAt").max = localInput(Date.now() + (MAX_END_DAYS - 1) * 86400000);
  if (share && !$("endAt").value) setEndDays(7);
  ready();
}
// AES-GCM seal: iv12 | ciphertext+tag. key = raw bytes or a CryptoKey.
async function seal(key, plain, aad) {
  const k = key instanceof CryptoKey ? key : await crypto.subtle.importKey("raw", key, "AES-GCM", false, ["encrypt"]);
  const iv = crypto.getRandomValues(new Uint8Array(12));
  const ct = new Uint8Array(await crypto.subtle.encrypt({name: "AES-GCM", iv, additionalData: te.encode(aad)}, k, plain));
  const out = new Uint8Array(12 + ct.length); out.set(iv); out.set(ct, 12); return out;
}
async function unseal(key, blob, aad) {
  const k = key instanceof CryptoKey ? key : await crypto.subtle.importKey("raw", key, "AES-GCM", false, ["decrypt"]);
  return new Uint8Array(await crypto.subtle.decrypt({name: "AES-GCM", iv: blob.subarray(0, 12), additionalData: te.encode(aad)}, k, blob.subarray(12)));
}
async function hkdfBits(ikm, info) {
  const b = await crypto.subtle.importKey("raw", ikm, "HKDF", false, ["deriveBits"]);
  return new Uint8Array(await crypto.subtle.deriveBits({name: "HKDF", hash: "SHA-256", salt: new Uint8Array(0), info: te.encode(info)}, b, 256));
}
// This browser's owner key: AES-GCM 256, NON-extractable, in IndexedDB on this origin. {id, key} or null.
function ownerDb() {
  return new Promise((res, rej) => { const r = indexedDB.open("abyss-owner", 1);
    r.onupgradeneeded = () => r.result.createObjectStore("k"); r.onsuccess = () => res(r.result); r.onerror = () => rej(r.error); });
}
async function ownerKey(make) {
  const db = await ownerDb();
  try {
    const got = await new Promise((res, rej) => { const q = db.transaction("k").objectStore("k").get("owner");
      q.onsuccess = () => res(q.result || null); q.onerror = () => rej(q.error); });
    if (got || !make) return got;
    const v = {id: rid(), key: await crypto.subtle.generateKey({name: "AES-GCM", length: 256}, false, ["encrypt", "decrypt"])};
    await new Promise((res, rej) => { const tx = db.transaction("k", "readwrite"); tx.objectStore("k").put(v, "owner");
      tx.oncomplete = res; tx.onerror = tx.onabort = () => rej(tx.error); });
    return v;
  } finally { db.close(); }
}
// One link for a share: K1 (the #k=), proof, gwrap, optional PIN (split key). Answers the full URL.
async function makeLink(sid, kShare, label, until, pin) {
  const gid = rid(), k1 = crypto.getRandomValues(new Uint8Array(32));
  const body = {id: gid, label, kind: until ? "until" : "open", proof: await proofHash(k1)};   // no until = until revoked
  if (until) body.until = until;
  let ikm = k1;
  if (pin) {
    const k2 = crypto.getRandomValues(new Uint8Array(32)), salt = crypto.getRandomValues(new Uint8Array(16));
    body.pin = {salt: hex(salt), iter: PIN_ITER, k2: b64u(k2), verifier: hex(await pinVerifier(pin, salt))};
    ikm = new Uint8Array(64); ikm.set(k1); ikm.set(k2, 32); k2.fill(0);
  }
  const kek = await hkdfBits(ikm, "abyss-album/grant-kek/v1"); if (ikm !== k1) ikm.fill(0);
  body.gwrap = b64u(await seal(kek, kShare, "abyss-album/grant/v1|" + sid + "|" + gid)); kek.fill(0);
  const r = await fetch("/api/share/" + sid + "/grants", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)});
  const j = await r.json().catch(() => ({}));
  if (r.status !== 201) { k1.fill(0); throw new Error(j.error || "The link wasn't made. Try again."); }
  const url = location.origin + j.path + "#k=" + b64u(k1); k1.fill(0);
  return url;
}
function upload(url, meta, blob) {
  return new Promise((resolve, reject) => {
    const x = new XMLHttpRequest(); x.open("POST", url);
    x.setRequestHeader("Content-Type", "application/octet-stream"); x.setRequestHeader("X-Abyss-Meta", asciiJson(meta));
    x.upload.onprogress = e => { if (e.lengthComputable) { $("bar").classList.remove("hidden"); $("fill").style.width = (e.loaded / e.total * 100) + "%"; } };
    x.onload = () => { let j = {}; try { j = JSON.parse(x.responseText); } catch (e) {} resolve({status: x.status, j}); };
    x.onerror = () => reject(new Error("net")); x.send(blob);
  });
}
// T1016: every file came untouched from Find = the NUC zips them (it reads those files anyway); else zip.js here.
// Either way the bytes come to THIS page and are locked here, so the link stays end-to-end encrypted.
async function zipFiles(list) {
  if (list.every(x => x.findRef)) {
    const qs = list.map(x => "src=" + encodeURIComponent(x.findRef.src) + "&path=" + encodeURIComponent(x.findRef.path)).join("&");
    const r = await fetch("/api/library/find/zip?" + qs, {cache: "no-store"});
    if (!r.ok) { const j = await r.json().catch(() => ({})); throw new Error(j.error ? "Zip: " + j.error : "The NUC couldn't zip them."); }
    return await r.blob();
  }
  return AbyssZip.make(list);
}
async function makeShare() {
  const pin = $("pin").value.trim(), label = $("to").value.trim(), stream = $("stream").checked;
  let f = files[0];
  if (files.length > 1 && !zipAll) return say("A shareable link is for one file. Zip them into one, or use an album.", true);
  if (pin && !/^[0-9]{6,8}$/.test(pin)) return say("A PIN is 6 to 8 digits.", true);   // audit #9
  if (stream && f.type !== "image" && f.type !== "video") return sayAt("stream", "Stream only works for photos and videos.", "streamMsg");
  if (!endOk()) return sayAt("endAt", "Pick an end share date from a few minutes to a year ahead, or No end date.");
  if (files.length > 1) {                      // T1016: one .zip, then the usual single-file share
    if (stream) return sayAt("stream", "Stream only works for one photo or video, not a zip.", "streamMsg");
    say("Zipping " + files.length + " files...");
    let z;
    try { z = await zipFiles(files.map(x => x.file)); } catch (e) { return say(e.message || "They couldn't be zipped.", true); }
    if (z.size > MAX) return say("Zipped, that's over 200 MB.", true);
    f = {file: new File([z], ZIP_NAME, {type: "application/zip"}), type: "document"};
  }
  const until = endTime() || null;                // empty = No end date
  $("go").disabled = true; say("Locking it on this device...");
  let sid = "";
  try {
    const owner = await ownerKey(true);
    sid = rid();
    const kShare = crypto.getRandomValues(new Uint8Array(32));
    const name = (f.file.name || "file").slice(0, 200);
    const r1 = await fetch("/api/share/new", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({
      id: sid, stream, okid: owner.id,
      name_ct: b64u(await seal(kShare, te.encode(name), "abyss-album/name/v1|" + sid)),
      owrap: b64u(await seal(owner.key, kShare, "abyss-share/owner/v1|" + sid))})});
    if (r1.status !== 201) { const j = await r1.json().catch(() => ({})); throw new Error(j.error || "The share wasn't made."); }
    const iid = rid(), ik = crypto.getRandomValues(new Uint8Array(32));
    const mime = te.encode(f.file.type || "application/octet-stream");
    const head = new Uint8Array(2); new DataView(head.buffer).setUint16(0, mime.length);
    const plain = new Uint8Array(await new Blob([head, mime, f.file]).arrayBuffer());     // the ORIGINAL bytes
    const blob = await seal(ik, plain, "abyss-album/item/v1|" + sid + "|" + iid); plain.fill(0);
    const wrap = b64u(await seal(kShare, ik, "abyss-album/item-key/v1|" + sid + "|" + iid)); ik.fill(0);
    say("Sending, locked...");
    const im = {id: iid, type: f.type, size: blob.length, wrap};
    const r2 = blob.length > PIECE_OVER ? await sendPieces(im, new Blob([blob]), "share", sid)     // T1084: over 90 MB in pieces
                                        : await upload("/api/share/" + sid + "/item", im, new Blob([blob]));
    if (!(r2.ok || r2.status === 201)) throw new Error(r2.j.error || "That didn't send. Try again.");
    const url = await makeLink(sid, kShare, label, until, pin); kShare.fill(0);
    $("out").value = url; $("toName").textContent = label; $("doneKind").textContent = "Shareable link";
    $("note").textContent = (until ? "Works until " + new Date(until * 1000).toLocaleString() + "." : "Works until you revoke it.") + (pin ? " Send the PIN separately (not in the same message as the link)." : "")
      + (stream ? " Stream only: they get a video stream, never the file, and no Download." : "");
    $("make").classList.add("hidden"); $("done").classList.remove("hidden");
    for (const x of files) if (x.thumb) URL.revokeObjectURL(x.thumb);
    files = []; zipAll = false; $("thumbs").textContent = ""; $("pin").value = "";
    loadShares();
  } catch (e) {
    if (sid) fetch("/api/share/" + sid, {method: "DELETE"}).catch(() => {});   // nothing half-made stays
    $("go").disabled = false; $("bar").classList.add("hidden");
    say(e && e.message && !/^(net|Failed)/.test(e.message) ? e.message : "That didn't work on this browser. Try again, or another browser.", true);
  }
}
// Jason's shareable links: each share, each link's state, views, last view, PIN tries; Revoke; New link; Delete.
const STATE = {live: "live", revoked: "revoked", burned: "locked", expired: "ended"};
async function loadShares() {
  const list = $("sharesList"), msg = $("sharesMsg");
  let rows = [], owner = null;
  try {
    const r = await fetch("/api/share/list", {cache: "no-store"});
    if (!r.ok) { msg.textContent = "Shareable links aren't available."; return; }
    rows = (await r.json()).shares || [];
    owner = await ownerKey(false).catch(() => null);
  } catch (e) { msg.textContent = "Shareable links aren't available."; return; }
  list.textContent = ""; msg.textContent = rows.length ? "" : "No shareable links yet.";
  for (const s of rows) list.append(await shareRow(s, owner));
}
async function shareKeyOf(s, owner) {
  if (!owner || owner.id !== s.okid || !s.owrap) return null;
  try { return await unseal(owner.key, unb64u(s.owrap), "abyss-share/owner/v1|" + s.id); } catch (e) { return null; }
}
const OPEN_SHARES = new Set();   // share ids whose link list is unfolded (kept across reloads)
async function shareRow(s, owner) {
  const li = document.createElement("li");
  const key = await shareKeyOf(s, owner);
  let name = "";
  if (key) { try { name = td.decode(await unseal(key, unb64u(s.name_ct), "abyss-album/name/v1|" + s.id)); } catch (e) {} }
  const b = document.createElement("b");
  b.textContent = (name || (NOUNS[s.type] || "file")) + (s.stream ? " · stream" : " · download") ;
  const sm = document.createElement("small");
  sm.textContent = "Shared " + when(s.created_at) + ". " + (s.ended_at ? "Ended " + when(s.ended_at) + "; the file is deleted."
    : s.no_end ? "No end date: it stays until you delete it." : s.ends_at ? "The file is deleted " + when(s.ends_at) + "." : "No link yet.");
  li.append(b, sm);
  const ul = document.createElement("ul"); ul.className = "slinks";
  for (const g of s.links) {
    const row = document.createElement("li"), t = document.createElement("small");
    t.textContent = g.label + " · " + (STATE[g.state] || g.state) + (g.state === "live" ? (g.until ? " until " + when(g.until) : " until revoked") : "")
      + " · " + g.views + (g.views === 1 ? " view" : " views") + (g.last_viewed ? ", last " + when(g.last_viewed) : "")
      + (g.pin ? " · PIN" + (g.pin_tries ? " (" + g.pin_tries + " wrong)" : "") : "");
    row.append(t);
    if (g.state === "live") {
      const rv = document.createElement("button"); rv.type = "button"; rv.className = "ghost danger"; rv.textContent = "Revoke";
      rv.setAttribute("aria-label", "Revoke the link for " + g.label);
      rv.onclick = async () => {
        if (!confirm("Revoke the link for " + g.label + "? It stops working at once.")) return;   // audit UI High 4
        rv.disabled = true;
        const r = await fetch("/api/share/" + s.id + "/grants/" + g.id + "/revoke", {method: "POST", headers: {"Content-Type": "application/json"}, body: "{}"}).catch(() => null);
        if (r && r.ok) loadShares(); else { rv.disabled = false; $("sharesMsg").textContent = "That didn't revoke. Try again."; } };
      row.append(rv);
    }
    ul.append(row);
  }
  if (s.links.length) {   // 11-26: the link list folds up; a badge says how many when there is more than one
    const det = document.createElement("details"); det.className = "sgroup";
    const sum = document.createElement("summary"), live = s.links.filter(g => g.state === "live").length;
    const lab = document.createElement("span"); lab.textContent = s.links.length === 1 ? "1 link" : s.links.length + " links";
    sum.append(lab);
    if (s.links.length > 1) {
      const bd = document.createElement("span"); bd.className = "badge"; bd.textContent = live + " live";
      sum.append(bd);
    }
    det.open = OPEN_SHARES.has(s.id);
    det.ontoggle = () => { if (det.open) OPEN_SHARES.add(s.id); else OPEN_SHARES.delete(s.id); };
    det.append(sum, ul); li.append(det);
  }
  const act = document.createElement("div"); act.className = "sactions";
  if (!s.ended_at) {
    const nl = document.createElement("button"); nl.type = "button"; nl.className = "ghost"; nl.textContent = "New link for someone else";
    if (!key) { nl.disabled = true; nl.title = "Only the browser that made this share can make more links for it."; }
    nl.onclick = () => { nl.disabled = true; li.append(linkForm(s, key)); };
    act.append(nl);
  }
  const del = document.createElement("button"); del.type = "button"; del.className = "ghost danger"; del.textContent = "Delete now";
  del.onclick = async () => { if (!confirm("Delete this share now? Every link for it stops and the file is deleted.")) return;
    await fetch("/api/share/" + s.id, {method: "DELETE"}).catch(() => null); loadShares(); };
  act.append(del); li.append(act);
  return li;
}
function linkForm(s, key) {
  const box = document.createElement("div"); box.className = "sform";
  const mk = (tag, attrs) => Object.assign(document.createElement(tag), attrs);
  // T1026 (2026-11-26): visible labels instead of placeholder-only fields, and a heading. Ids are per share, so two
  // open forms never share a label target.
  const id = "nl-" + s.id;
  const head = mk("h3", {textContent: "New link for the same file"});
  const labFor = (forId, text) => mk("label", {htmlFor: forId, textContent: text});
  const lab = mk("input", {type: "text", maxLength: 60, autocomplete: "off", id: id + "-who"});
  const endLab = labFor(id + "-end", "Ends"); endLab.id = id + "-endl";
  const picks = mk("div", {className: "seg"}); picks.setAttribute("role", "group"); picks.setAttribute("aria-labelledby", id + "-endl");
  const end = mk("input", {type: "datetime-local", id: id + "-end"});
  end.value = localInput(Date.now() + 7 * 86400000); end.min = $("endAt").min; end.max = $("endAt").max;
  const drawP = cur => seg(picks, END_PICKS, cur, d => { end.value = d < 0 ? "" : localInput(Date.now() + d * 86400000); drawP(d); });
  drawP(7); end.oninput = () => drawP(end.value ? 0 : -1);
  // T1026: the hint said 4-8 digits, but 6-8 is what the check below (audit #9) and the server enforce.
  const pin = mk("input", {type: "password", inputMode: "numeric", maxLength: 8, autocomplete: "off", id: id + "-pin"});
  const go = mk("button", {type: "button", className: "go small", textContent: "Make the link"});
  const out = mk("input", {type: "text", readOnly: true, className: "hidden"}); out.setAttribute("aria-label", "the new link");
  const m = mk("p", {className: "msg"}); m.setAttribute("aria-live", "polite");
  go.onclick = async () => {
    const l = lab.value.trim(), p = pin.value.trim();
    if (!l) { m.textContent = "Say who it's for."; return; }
    if (p && !/^[0-9]{6,8}$/.test(p)) { m.textContent = "A PIN is 6 to 8 digits."; return; }   // audit #9
    if (!endOk(end)) { m.textContent = "Pick an end share date from a few minutes to a year ahead, or No end date."; return; }
    go.disabled = true; m.textContent = "Making it...";
    try {
      out.value = await makeLink(s.id, key, l, endTime(end) || null, p); pin.value = "";
      out.classList.remove("hidden"); out.select();
      m.textContent = "Copy it now: it isn't shown again." + (p ? " Send the PIN separately." : "");
      try { await navigator.clipboard.writeText(out.value); m.textContent = "Copied. It isn't shown again." + (p ? " Send the PIN separately." : ""); } catch (e) {}
    } catch (e) { go.disabled = false; m.textContent = e.message || "The link wasn't made."; }
  };
  box.append(head, labFor(id + "-who", "Who it's for"), lab, endLab, picks, end,
    labFor(id + "-pin", "PIN (optional, 6 to 8 digits)"), pin, go, out, m);
  return box;
}
drawFiles(); drawHold(); drawPartSecs(); drawType(); loadNotes(); loadShares();
