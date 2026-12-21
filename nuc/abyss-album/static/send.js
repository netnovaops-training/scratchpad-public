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
const PART_SECS = [[3, "3 s"], [5, "5 s"], [10, "10 s"]];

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
function ready() { $("go").disabled = !(files.length && $("to").value.trim()); $("toAlbum").classList.toggle("hidden", !files.length); }
function say(t, err) { $("msg").textContent = t; $("msg").classList.toggle("err", !!err); }
const total = () => files.reduce((n, f) => n + f.file.size, 0);

function drawFiles() {
  const t = $("dropText"); t.textContent = "";
  const b = document.createElement("b");
  b.textContent = !files.length ? "Choose a photo, video, sound or PDF"
    : files.length === 1 ? LABEL[files[0].type] + " ready" : "Album: " + files.length + " files";
  t.append(b);
  if (files.length) t.append(document.createElement("br"), (total() / 1048576).toFixed(1) + " MB" + (files.length < MAX_FILES ? " · tap to add more" : ""));
  $("drop").classList.toggle("has", files.length > 0);
  const box = $("thumbs"); box.textContent = "";
  files.forEach((f, i) => {
    const d = document.createElement("div"); d.className = "thumb";
    if (f.thumb) { const im = document.createElement("img"); im.src = f.thumb; im.alt = ""; d.append(im); }
    else d.textContent = LABEL[f.type];
    const x = document.createElement("button"); x.type = "button"; x.textContent = "×";
    x.setAttribute("aria-label", "Remove " + (i + 1));
    x.onclick = () => { if (f.thumb) URL.revokeObjectURL(f.thumb); files.splice(i, 1); drawFiles(); };
    d.append(x); box.append(d);
  });
  $("videoNote").classList.toggle("hidden", !files.some(f => f.type === "video"));
  drawView(); ready();
}

// Adds File objects (picked, from the library, or handed over by Novashare) to the album. Returns how many went in.
function addFiles(picked) {
  let bad = 0, over = false, added = 0;
  for (const f of picked) {
    const type = kindOf(f);
    if (!type) { bad++; continue; }
    if (files.length >= MAX_FILES) { over = true; break; }
    if (total() + f.size > MAX) { say("That's over 200 MB in all.", true); break; }
    files.push({file: f, type, thumb: type === "image" ? URL.createObjectURL(f) : ""});
    added++;
  }
  if (over) say("20 files at most in one album.", true);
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
  if (!files.length) return;
  const pin = $("pin").value.trim();
  if (pin && !/^[0-9]{4,8}$/.test(pin)) return say("A PIN is 4 to 8 digits (6 is best).", true);
  const stream = $("stream").checked;
  if (stream && files.some(f => f.type !== "image" && f.type !== "video")) return say("Stream only works for photos and videos.", true);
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
                  part_seconds: partSecs};
    if (pinMeta) meta.pin = pinMeta;
    const upload = new Blob(head ? [head, ...body] : body);
    if (head) head.fill(0);
    const r = await new Promise((resolve, reject) => {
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
const when = t => t ? new Date(t * 1000).toLocaleString() : "";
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
const fnd = {q: "", kind: "", src: "", offset: 0, total: 0, timer: 0, seq: 0};
const KINDS = [["", "All"], ["photo", "Photos"], ["video", "Videos"], ["pdf", "PDFs"], ["document", "Documents"], ["other", "Other"]];
const KIND_WORD = {photo: "Photo", video: "Video", pdf: "PDF", document: "Doc", other: "File"};
function libSay(t, e) { $("libMsg").textContent = t; $("libMsg").classList.toggle("err", !!e); }
function findSay(t, e) { $("findMsg").textContent = t; $("findMsg").classList.toggle("err", !!e); }
const pickSay = (t, e) => ($("libFind").classList.contains("hidden") ? libSay : findSay)(t, e);
function libCount() {
  const n = lib.picked.size;
  $("libAdd").disabled = !n;
  $("libAdd").textContent = n ? "Add " + n : "Add";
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
  b.title = it.name + " · " + (it.size / 1048576).toFixed(1) + " MB · " + new Date(it.mtime * 1000).toLocaleDateString();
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
  libSay("Loading...");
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
  const nm = document.createElement("b"); nm.textContent = it.name;
  const why = it.offline ? " · offline" : !it.sendable ? " · can't be sent" : it.too_big ? " · too big" : "";
  const meta = document.createElement("small");
  meta.textContent = sizeText(it.size) + " · " + new Date(it.mtime * 1000).toLocaleDateString() + " · " + it.src + why;
  const where = document.createElement("small"); where.className = "fpath"; where.textContent = it.path;
  txt.append(nm, meta, where);
  b.append(pic, txt);
  b.setAttribute("aria-label", (KIND_WORD[it.kind] || "File") + " " + it.name + ", " + meta.textContent);
  if (why) b.disabled = true;
  b.onclick = () => b.setAttribute("aria-pressed", String(togglePick(key, {name: it.name, url: findUrl("file", it)})));
  li.append(b);
  return li;
}
function findSources(list) {
  seg($("findSrc"), [["", "Everywhere"]].concat(list.map(s => [s.name, s.name + (s.state === "online" ? "" : " · offline")])),
      fnd.src, v => { fnd.src = v; findSources(list); findLoad(false); });
}
function drawKinds() { seg($("findKind"), KINDS, fnd.kind, v => { fnd.kind = v; drawKinds(); findLoad(false); }); }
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
    if (!more) findSources(j.sources || []);
    for (const it of j.items || []) $("findList").append(findRow(it));
    fnd.offset += (j.items || []).length; fnd.total = j.total || 0;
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
  $("libGrid").textContent = ""; $("findList").textContent = "";
  $("tabRecent").classList.toggle("hidden", !lib.on); $("tabFind").classList.toggle("hidden", !lib.findOn);
  showTab(lib.on ? "recent" : "find");
};
$("libClose").onclick = () => { $("lib").classList.add("hidden"); lib.picked.clear(); libCount(); };
$("libMore").onclick = () => libLoad(true);
$("findMore").onclick = () => findLoad(true);
$("libQ").oninput = () => { clearTimeout(lib.timer); lib.timer = setTimeout(() => { lib.q = $("libQ").value.trim(); libLoad(false); }, 250); };
$("findQ").oninput = () => { clearTimeout(fnd.timer); fnd.timer = setTimeout(() => { fnd.q = $("findQ").value.trim(); findLoad(false); }, 250); };
$("findFrom").onchange = $("findTo").onchange = () => findLoad(false);
drawKinds();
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
      got.push(new File([blob], want[i].name, {type: (r.headers.get("content-type") || "").split(";")[0] || blob.type}));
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
drawFiles(); drawHold(); drawPartSecs(); loadNotes();
