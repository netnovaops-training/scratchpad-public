// Abyss send page. The file is encrypted HERE (AES-256-GCM, new random key) before it leaves; the key goes only
// into the link after "#". Plaintext layout (inside the encryption): u16 mime length | mime (utf-8) | file bytes.
// Upload body: one part per file, back to back, each iv (12) | ciphertext+tag. Album (step 3b, up to 20 files):
// the SAME item key for every part, a new random 96-bit iv per part, and "abyss:<i>/<n>" as AES-GCM additional data
// (so the server cannot reorder or drop parts unnoticed). The part types and sizes go in X-Abyss-Meta `parts`.
// With a PIN, the link carries salt(16)|iv(12)|wrapped key(48) instead of the key: PBKDF2-SHA256, 600 000
// iterations -> AES-256-GCM key that encrypts the content key.
// Thumbnails of the chosen files are made here from the local files (blob: URLs) and are never uploaded.
// Step 5 (2026-11-24): files can also come from the NAS library ("From library": /api/library/file, admin only) or
// be handed over by Novashare ("Send as Abyss": postMessage, below). Both become File objects in THIS page and go
// through the very same encrypt-then-upload path as a picked file; the server only ever receives ciphertext.
// The "Secure viewer only" choice is gone (native apps cancelled, Jason: web page only).
"use strict";
const $ = id => document.getElementById(id);
const b64u = buf => { let s = ""; const b = new Uint8Array(buf); for (let i = 0; i < b.length; i++) s += String.fromCharCode(b[i]);
  return btoa(s).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, ""); };
const MAX = 200 * 1048576, MAX_FILES = 20;
const HOLDS = [[1, "1 hour"], [12, "12 hours"], [24, "24 hours"], [168, "7 days"]];
const VIEWS = {image: [[10, "10 s"], [30, "30 s"], [60, "1 min"]],
               video: [["full", "Whole video"], [10, "10 s"], [30, "30 s"], [60, "1 min"]],
               audio: [["full", "Whole sound"], [10, "10 s"], [30, "30 s"], [60, "1 min"]],
               document: [[30, "30 s"], [60, "1 min"], ["full", "No limit"]],
               album: [[30, "30 s"], [60, "1 min"], ["full", "Until they close it"]]};
const LABEL = {image: "Photo", video: "Video", audio: "Sound", document: "Document"};
let files = [], view = 30, hold = 24;          // files: [{file, type, thumb}]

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
function drawView() {
  const opts = VIEWS[viewKind()];
  if (!opts.some(o => o[0] === view)) view = opts[0][0];
  seg($("view"), opts, view, v => { view = v; drawView(); });
}
function ready() { $("go").disabled = !(files.length && $("to").value.trim()); }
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

async function wrapKey(raw, pin) {
  const salt = crypto.getRandomValues(new Uint8Array(16)), iv = crypto.getRandomValues(new Uint8Array(12));
  const base = await crypto.subtle.importKey("raw", new TextEncoder().encode(pin), "PBKDF2", false, ["deriveKey"]);
  const kek = await crypto.subtle.deriveKey({name: "PBKDF2", hash: "SHA-256", salt, iterations: 600000},
                                            base, {name: "AES-GCM", length: 256}, false, ["encrypt"]);
  const wrapped = new Uint8Array(await crypto.subtle.encrypt({name: "AES-GCM", iv}, kek, raw));
  const out = new Uint8Array(16 + 12 + wrapped.length); out.set(salt, 0); out.set(iv, 16); out.set(wrapped, 28);
  return out;
}
// HTTP headers are ASCII: escape anything else in the JSON.
const asciiJson = o => JSON.stringify(o).replace(/[\u007f-￿]/g, c => "\\u" + c.charCodeAt(0).toString(16).padStart(4, "0"));

$("go").onclick = async () => {
  if (!files.length) return;
  const pin = $("pin").value;
  if (pin && pin.length < 4) return say("A PIN needs at least 4 characters.", true);
  $("go").disabled = true; say("Locking it on this device...");
  try {
    const key = crypto.getRandomValues(new Uint8Array(32));
    const ck = await crypto.subtle.importKey("raw", key, "AES-GCM", false, ["encrypt"]);
    const body = [], parts = [], n = files.length;
    for (let i = 0; i < n; i++) {
      const f = files[i].file, iv = crypto.getRandomValues(new Uint8Array(12));
      const mime = new TextEncoder().encode(f.type || "application/octet-stream");
      const head = new Uint8Array(2); new DataView(head.buffer).setUint16(0, mime.length);
      const plain = await new Blob([head, mime, f]).arrayBuffer();
      const ct = await crypto.subtle.encrypt({name: "AES-GCM", iv, additionalData: new TextEncoder().encode("abyss:" + i + "/" + n)}, ck, plain);
      body.push(iv, ct); parts.push({type: files[i].type, size: 12 + ct.byteLength});
    }
    const frag = pin ? b64u(await wrapKey(key, pin)) : b64u(key);
    key.fill(0);
    const meta = {type: files[0].type, expiry_hours: hold, view_seconds: view, recipient: $("to").value.trim(),
                  pin_wrapped: !!pin, secure_only: false, hold: $("holdView").checked, parts};
    const r = await new Promise((resolve, reject) => {
      const x = new XMLHttpRequest();
      x.open("POST", "/api/items");
      x.setRequestHeader("Content-Type", "application/octet-stream");
      x.setRequestHeader("X-Abyss-Meta", asciiJson(meta));
      x.upload.onprogress = e => { if (e.lengthComputable) { $("bar").classList.remove("hidden"); $("fill").style.width = (e.loaded / e.total * 100) + "%"; } };
      x.onload = () => { let j = {}; try { j = JSON.parse(x.responseText); } catch (e) {} resolve({ok: x.status === 200, j}); };
      x.onerror = () => reject(new Error("net"));
      say("Sending, locked..."); x.send(new Blob(body));
    });
    if (!r.ok) { $("go").disabled = false; $("bar").classList.add("hidden"); return say(r.j.error || "That didn't send. Try again.", true); }
    $("out").value = r.j.link + "#k=" + frag;
    $("toName").textContent = meta.recipient;
    $("note").textContent = (r.j.short ? "Short link: it works for one visit." : "Full link" + (r.j.note ? " (" + r.j.note + ")" : "") + ".")
      + (pin ? " Send the PIN separately." : "");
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
  button: "right/middle click", select: "selection"};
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
      b.textContent = it.recipient + " · " + (it.parts > 1 ? "album of " + it.parts : (NOUNS[it.type] || it.type)) + (it.hold ? " · hold" : "");
      let line = "Sent " + when(it.created_at) + ". ";
      if (it.opened_at) line += "Opened " + when(it.opened_at) + " (code " + it.view_code + "). ";
      if (it.burned_at) line += "Burned " + when(it.burned_at) + (it.burned_during_view ? " during the view" : " before opening")
        + ": " + it.burn_reasons.map(x => REASONS[x] || x).join(", ") + ".";
      else if (it.state === "waiting") line += "Not opened yet.";
      else if (it.state === "expired") line += "Expired unopened.";
      else if (it.state === "opened") line += "No capture hint seen.";
      const s = document.createElement("small"); s.textContent = line;
      li.append(b, s); list.append(li);
    }
  } catch (e) { msg.textContent = "Notes aren't available."; }
}
// ---- step 5: "From library" (admin only; /new is behind Caddy forward_auth + admin_only, and so is /api/library)
const lib = {root: "", q: "", offset: 0, total: 0, picked: new Map(), timer: 0};
const libKey = it => it.root + "/" + it.path;
const libUrl = (what, it) => "/api/library/" + what + "?root=" + encodeURIComponent(it.root) + "&path=" + encodeURIComponent(it.path);
function libSay(t, e) { $("libMsg").textContent = t; $("libMsg").classList.toggle("err", !!e); }
function libCount() {
  const n = lib.picked.size;
  $("libAdd").disabled = !n;
  $("libAdd").textContent = n ? "Add " + n : "Add";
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
  b.onclick = () => {
    const k = libKey(it);
    if (lib.picked.has(k)) lib.picked.delete(k);
    else if (files.length + lib.picked.size >= MAX_FILES) return libSay("20 files at most in one album.", true);
    else lib.picked.set(k, it);
    b.setAttribute("aria-pressed", String(lib.picked.has(k))); libCount();
  };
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
$("libOpen").onclick = () => { $("lib").classList.remove("hidden"); lib.picked.clear(); libCount(); libLoad(false); $("libQ").focus(); };
$("libClose").onclick = () => { $("lib").classList.add("hidden"); lib.picked.clear(); libCount(); };
$("libMore").onclick = () => libLoad(true);
$("libQ").oninput = () => { clearTimeout(lib.timer); lib.timer = setTimeout(() => { lib.q = $("libQ").value.trim(); libLoad(false); }, 250); };
$("libAdd").onclick = async () => {
  const want = Array.from(lib.picked.values());
  if (!want.length) return;
  $("libAdd").disabled = true;
  const got = [];
  try {
    for (let i = 0; i < want.length; i++) {
      libSay("Fetching " + (i + 1) + " of " + want.length + " to this device...");
      const r = await fetch(libUrl("file", want[i]), {cache: "no-store"});
      if (!r.ok) { let j = {}; try { j = await r.json(); } catch (e) {} libSay(want[i].name + ": " + (j.error || "not available"), true); continue; }
      const blob = await r.blob();
      got.push(new File([blob], want[i].name, {type: (r.headers.get("content-type") || "").split(";")[0] || blob.type}));
    }
  } catch (e) { libSay("The library stopped answering. Try again.", true); }
  const n = got.length ? addFiles(got) : 0;
  lib.picked.clear(); libCount();
  if (n) { $("lib").classList.add("hidden"); say(n === 1 ? "Added 1 from the library." : "Added " + n + " from the library."); }
};
// Show "From library" only when the library answers (it is off when ABYSS_LIBRARY is unset).
fetch("/api/library?offset=0", {cache: "no-store"}).then(r => { if (r.ok) $("libOpen").classList.remove("hidden"); }).catch(() => {});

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
drawFiles(); drawHold(); loadNotes();
