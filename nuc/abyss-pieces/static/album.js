// Abyss albums, Jason's page (/album/, admin only). 2026-11-24. Formats: album.py's docstring (CRYPTO).
// Everything that touches a plaintext byte or a key happens HERE: photos are re-drawn (EXIF dropped) and encrypted
// with a fresh item key, the item key is wrapped by the album key K_album, and only ciphertext and wraps go up.
// K_album lives only in this page's memory (never storage). It comes from:
//   * this browser's own key store or the optional owner PIN (static/ownerpin.js, 2026-11-24; the Novashare
//     keyring popup that was here had no window.opener on Android, so Jason could not make or unlock albums);
//   * or the album's recovery code (shown once at create; Jason keeps it in Proton Pass).
// A link: K1 (32 random bytes, the URL's #k=) [+ K2 for a PIN link] -> HKDF -> KEK -> gwrap = AES-GCM(KEK, K_album).
// Sources of files: the picker, the library Find, the Share sheet (albumsw.js hands them over) and /new ("Add to an
// album", postMessage from the same origin).
"use strict";
const $ = id => document.getElementById(id);
const enc = new TextEncoder(), dec = new TextDecoder();
const KEYRING = ((document.querySelector('meta[name="abyss-keyring"]') || {}).content || "").replace(/\/+$/, "");
const KINDS = [["once", "One view"], ["open", "Until I revoke it"], ["until", "Until a date"]];
const SECS = [[3, "3 s"], [5, "5 s"], [10, "10 s"], [30, "30 s"], [60, "1 min"], [120, "2 min"], [300, "5 min"], [0, "Until lifted"]];
const NOUN = {image: "photo", video: "video", audio: "sound", document: "PDF"};
const PIN_ITER = 600000, MAX_ITEM = 200 * 1048576;
const S = {albums: [], keys: new Map(), cur: null, gkind: "once", tray: [], thumbs: []};

// ---------- bytes
function b64u(u) { let s = ""; u = new Uint8Array(u); for (let i = 0; i < u.length; i++) s += String.fromCharCode(u[i]);
  return btoa(s).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, ""); }
function unb64u(s) { s = s.replace(/-/g, "+").replace(/_/g, "/"); while (s.length % 4) s += "=";
  const b = atob(s), u = new Uint8Array(b.length); for (let i = 0; i < b.length; i++) u[i] = b.charCodeAt(i); return u; }
const hex = b => Array.from(new Uint8Array(b), x => x.toString(16).padStart(2, "0")).join("");
const rand = n => crypto.getRandomValues(new Uint8Array(n));
const newId = () => b64u(rand(16));                       // 22 characters, like the server's ids
function cat(...p) { let n = 0; for (const x of p) n += x.length; const o = new Uint8Array(n); let i = 0; for (const x of p) { o.set(x, i); i += x.length; } return o; }

// ---------- AES-GCM with a fresh 96-bit iv per message: out = iv | ciphertext+tag
async function seal(keyRaw, plain, aad) {
  const k = await crypto.subtle.importKey("raw", keyRaw, "AES-GCM", false, ["encrypt"]);
  const iv = rand(12);
  return cat(iv, new Uint8Array(await crypto.subtle.encrypt({name: "AES-GCM", iv, additionalData: enc.encode(aad)}, k, plain)));
}
async function open_(keyRaw, blob, aad) {
  const k = await crypto.subtle.importKey("raw", keyRaw, "AES-GCM", false, ["decrypt"]);
  return new Uint8Array(await crypto.subtle.decrypt({name: "AES-GCM", iv: blob.slice(0, 12), additionalData: enc.encode(aad)}, k, blob.slice(12)));
}
async function hkdf(ikm, info) {
  const b = await crypto.subtle.importKey("raw", ikm, "HKDF", false, ["deriveBits"]);
  return new Uint8Array(await crypto.subtle.deriveBits({name: "HKDF", hash: "SHA-256", salt: new Uint8Array(0), info: enc.encode(info)}, b, 256));
}
async function proofHash(k1) { return hex(await crypto.subtle.digest("SHA-256", await hkdf(k1, "abyss-open"))); }
async function pinVerifier(pin, salt) {
  const b = await crypto.subtle.importKey("raw", enc.encode(pin), "PBKDF2", false, ["deriveBits"]);
  return hex(await crypto.subtle.deriveBits({name: "PBKDF2", hash: "SHA-256", salt, iterations: PIN_ITER}, b, 256));
}
const AAD = {
  name: aid => "abyss-album/name/v1|" + aid,
  item: (aid, iid) => "abyss-album/item/v1|" + aid + "|" + iid,
  ikey: (aid, iid) => "abyss-album/item-key/v1|" + aid + "|" + iid,
  grant: (aid, gid) => "abyss-album/grant/v1|" + aid + "|" + gid,
  rec: aid => "abyss-album/recovery/v1|" + aid,
};
// Recovery code: 20 random bytes as base32 (RFC 4648), 8 groups of 4.
const B32 = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567";
function b32(u) { let bits = 0, v = 0, out = ""; for (const x of u) { v = (v << 8) | x; bits += 8;
  while (bits >= 5) { out += B32[(v >>> (bits - 5)) & 31]; bits -= 5; } } if (bits) out += B32[(v << (5 - bits)) & 31]; return out; }
function unb32(s) { s = s.toUpperCase().replace(/[^A-Z2-7]/g, ""); if (s.length !== 32) return null;
  let bits = 0, v = 0; const out = []; for (const c of s) { v = (v << 5) | B32.indexOf(c); bits += 5;
    if (bits >= 8) { out.push((v >>> (bits - 8)) & 255); bits -= 8; } } return new Uint8Array(out); }
const recKek = code => hkdf(code, "abyss-album/recovery/v1");

// ---------- server
async function api(path, opt = {}) {
  const o = {method: opt.method || "GET", cache: "no-store", headers: {}};
  if (opt.json) { o.headers["Content-Type"] = "application/json"; o.body = JSON.stringify(opt.json); }
  const r = await fetch(path, o);
  let j = {}; try { j = await r.json(); } catch (e) {}
  if (!r.ok) { const e = new Error(j.error || ("The server answered " + r.status + ".")); e.status = r.status; throw e; }
  return j;
}
function say(id, t, err) { const el = $(id); el.textContent = t || ""; el.classList.toggle("err", !!err); }
const when = t => t ? new Date(t * 1000).toLocaleString() : "";

// ---------- keys without the keyring (owner PIN, 2026-11-24; static/ownerpin.js). A key opens from this browser's own
// store, from the owner PIN (when set and typed on this page), or from the recovery code. No popup anywhere.
const OP = globalThis.OwnerPin;
async function keep(id, key) {          // a key this page made or opened by recovery code: this browser keeps it
  S.keys.set(id, key); await OP.local.save(id, key);
  const r = S.albums.find(x => x.id === id) || (S.cur && S.cur.id === id ? S.cur : null);
  if (OP.unlocked() && r && !r.pwrap) {
    try { const w = await OP.wrap(id, key); await api("/api/owner-pin/wrap/" + id, {method: "POST", json: {pwrap: w}}); r.pwrap = w; } catch (e) {}
  }
}
async function openKnown(list) {        // every record this browser or the open PIN can open (PIN keys: memory only)
  for (const r of list) {
    if (S.keys.has(r.id)) continue;
    const k = (await OP.local.load(r.id)) || (await OP.open(r.id, r.pwrap));
    if (k) S.keys.set(r.id, k);
  }
}
const pinCard = OP.card("album", () => S.keys, async () => { await loadList(); if (S.cur) await drawAlbum(); });
const pinRow = OP.unlockRow("pinUnlock", async () => { await loadList(); await OP.migrate(S.keys); await loadList(); });
const pinRow2 = OP.unlockRow("pinUnlock2", async () => { await openKnown([S.cur]); await OP.migrate(S.keys); await drawAlbum(); });
// T1027: the #pinCard row's summary is the one PIN button (the extra "Owner PIN" button #pinOpen is gone), and
// the row sits at the END of #home, after the create box and the list (was right under the lockbar).
$("unlock").classList.add("hidden"); $("unlock").after(pinRow);
$("home").append(pinCard);
$("unlockOne").classList.add("hidden"); $("unlockOne").after(pinRow2);
$("relock").classList.add("hidden");
$("lockedBox").querySelector("p.dim").textContent = "Open it with your owner PIN, or type its recovery code.";
$("recover").querySelector("p.dim").textContent = "It opens this album on a device that has no PIN for it. "
  + "It is shown once: keep it somewhere safe.";
S.pinSet = false;
async function pinRows(locked) {
  try { S.pinSet = (await OP.state()).set; } catch (e) { S.pinSet = false; }
  pinRow.classList.toggle("hidden", !(locked && S.pinSet && !OP.unlocked()));
  pinRow2.classList.toggle("hidden", !(S.pinSet && !OP.unlocked()));
}
function keysLine(r) {
  return (r.pwrap ? "Opens with your owner PIN on any of your devices" : "Opens on the browser that holds it")
    + " and with its recovery code.";
}

// ---------- list
function nameOf(a) { return a._name || "Locked album " + a.id.slice(0, 6); }
async function decName(a) {
  const k = S.keys.get(a.id);
  if (!k) return;
  try { a._name = dec.decode(await open_(k, unb64u(a.name_ct), AAD.name(a.id))); } catch (e) { a._name = "(name unreadable)"; }
}
async function loadList() {
  try {
    const j = await api("/api/album/list");
    S.albums = j.albums;
    await openKnown(S.albums);
    for (const a of S.albums) await decName(a);
    drawList();
  } catch (e) { say("homeMsg", e.message, true); }
}
function drawList() {
  const ul = $("albums"); ul.textContent = "";
  for (const a of S.albums) {
    const li = document.createElement("li"), b = document.createElement("button"); b.type = "button";
    if (!S.keys.has(a.id)) b.className = "locked";
    const n = document.createElement("b"); n.textContent = nameOf(a);
    const s = document.createElement("small");
    s.textContent = a.items + (a.items === 1 ? " item" : " items") + ", " + a.live_links + (a.live_links === 1 ? " live link" : " live links");
    b.append(n, s); b.onclick = () => openAlbum(a.id); li.append(b); ul.append(li);
  }
  const locked = S.albums.filter(a => !S.keys.has(a.id)).length;
  say("homeMsg", S.albums.length ? "" : "No albums yet.");
  if (!S.albums.length) $("newBox").open = true;   // T1027: empty list -> the create box is the page
  $("lockbar").classList.toggle("open", !locked);
  $("lockText").textContent = !S.albums.length ? "Each album opens on this browser, with your owner PIN if you set one, and with its recovery code."
    : locked ? locked + (locked === 1 ? " album is" : " albums are") + " locked here. " + (S.pinSet ? "Type your owner PIN, or open one and use its recovery code."
      : "Open one and use its recovery code, or set an owner PIN on the browser that holds them.")
    : "Open on this page.";
  pinRows(locked).then(() => { if (locked && S.pinSet) $("lockText").textContent = locked + (locked === 1 ? " album is" : " albums are")
    + " locked here. Type your owner PIN, or open one and use its recovery code."; });
}


// ---------- create
$("create").onclick = async () => {
  const name = $("newName").value.trim();
  if (!name) return say("newMsg", "Give it a name.", true);
  $("create").disabled = true;
  const aid = newId(), key = rand(32), code = rand(20);
  try {
    const wraps = [], pwrap = await OP.wrap(aid, key);     // a PIN wrap only when the PIN is open on this page
    const body = {id: aid, name_ct: b64u(await seal(key, enc.encode(name), AAD.name(aid))), wraps, pwrap,
                  rwrap: b64u(await seal(await recKek(code), key, AAD.rec(aid))), stream: $("newStream").checked};
    await api("/api/album/new", {method: "POST", json: body});
    S.keys.set(aid, key); await OP.local.save(aid, key);
    $("newName").value = ""; $("newBox").open = false; say("newMsg", "");
    showRecovery(code, aid);
  } catch (e) { say("newMsg", e.message, true); }
  $("create").disabled = false;
};
function showRecovery(code, aid) {
  const s = b32(code).match(/.{4}/g).join("-"); code.fill(0);
  $("recCode").textContent = s;
  $("home").classList.add("hidden"); $("recover").classList.remove("hidden");
  $("recCopy").onclick = async () => { try { await navigator.clipboard.writeText(s); $("recCopy").textContent = "Copied"; } catch (e) {} };
  $("recDone").onclick = () => { $("recCode").textContent = ""; $("recover").classList.add("hidden"); openAlbum(aid); pinCard.show(false); };
}

// ---------- one album
async function openAlbum(aid) {
  $("home").classList.add("hidden"); $("one").classList.remove("hidden");
  history.replaceState(null, "", "/album/#" + aid);
  try { S.cur = await api("/api/album/" + aid); } catch (e) { say("lockedMsg", e.message, true); return; }
  await drawAlbum();
}
$("back").onclick = () => { clearThumbs(); S.cur = null; history.replaceState(null, "", "/album/");
  $("one").classList.add("hidden"); $("home").classList.remove("hidden"); $("pageTitle").textContent = "Albums"; loadList(); };
async function drawAlbum() {
  if (S.cur && !S.keys.has(S.cur.id)) await openKnown([S.cur]);
  await pinRows(false);
  const a = S.cur, key = S.keys.get(a.id);
  $("lockedBox").classList.toggle("hidden", !!key); $("openBox").classList.toggle("hidden", !key);
  if (!key) { $("pageTitle").textContent = "Locked album"; return; }
  await decName(a);
  $("pageTitle").textContent = a._name; $("name").value = a._name;
  const bytes = a.items.reduce((n, i) => n + i.size, 0);
  $("facts").textContent = a.items.length + (a.items.length === 1 ? " item, " : " items, ") + (bytes / 1048576).toFixed(1)
    + " MB. Made " + when(a.created_at) + "." + (a.settings.stream ? " Stream only." : "");
  $("keysText").textContent = keysLine(a);
  $("sHold").checked = a.settings.hold; $("sStream").checked = a.settings.stream;
  seg($("sSecs"), SECS, a.settings.part_seconds, v => saveSettings({part_seconds: v}));
  drawSheet(); drawGrants(); drawTray();
}
function seg(box, items, cur, pick) {
  box.textContent = "";
  for (const [v, label] of items) {
    const b = document.createElement("button"); b.type = "button"; b.textContent = label;
    b.setAttribute("aria-pressed", String(v === cur)); b.onclick = () => pick(v); box.append(b);
  }
}

$("recUse").onclick = async () => {
  const code = unb32($("recIn").value);
  if (!code) return say("lockedMsg", "A recovery code is 32 letters and digits.", true);
  try {
    const k = await open_(await recKek(code), unb64u(S.cur.rwrap), AAD.rec(S.cur.id)); code.fill(0);
    await keep(S.cur.id, k); $("recIn").value = ""; say("lockedMsg", ""); drawAlbum();
  } catch (e) { say("lockedMsg", "That code doesn't open this album.", true); }
};
$("rename").onclick = async () => {
  const n = $("name").value.trim(), a = S.cur; if (!n) return;
  try { await api("/api/album/" + a.id + "/rename", {method: "POST", json: {name_ct: b64u(await seal(S.keys.get(a.id), enc.encode(n), AAD.name(a.id)))}});
    a._name = n; $("pageTitle").textContent = n; } catch (e) { say("addMsg", e.message, true); }
};
async function saveSettings(ch) {
  try { await api("/api/album/" + S.cur.id + "/settings", {method: "POST", json: ch}); Object.assign(S.cur.settings, ch); say("sMsg", "Saved."); }
  catch (e) { say("sMsg", e.message, true); }
  drawAlbum();
}
$("sHold").onchange = () => saveSettings({hold: $("sHold").checked});
$("sStream").onchange = () => saveSettings({stream: $("sStream").checked});

$("del").onclick = async () => {
  if (!confirm("Delete this album and every link to it? This can't be undone.")) return;
  try { await api("/api/album/" + S.cur.id, {method: "DELETE"}); S.keys.delete(S.cur.id); OP.local.drop(S.cur.id); $("back").onclick(); }
  catch (e) { say("keysMsg", e.message, true); }
};

// ---------- the contact sheet (thumbnails decrypted here, small, blob URLs revoked on leave)
function clearThumbs() { for (const u of S.thumbs) URL.revokeObjectURL(u); S.thumbs = []; }
async function itemPlain(a, it) {
  const r = await fetch("/api/album/" + a.id + "/items/" + it.id, {cache: "no-store"});
  if (!r.ok) throw new Error("fetch");
  const ik = await open_(S.keys.get(a.id), unb64u(it.wrap), AAD.ikey(a.id, it.id));
  const p = await open_(ik, new Uint8Array(await r.arrayBuffer()), AAD.item(a.id, it.id)); ik.fill(0);
  const n = new DataView(p.buffer).getUint16(0);
  return {mime: dec.decode(p.subarray(2, 2 + n)), body: p.subarray(2 + n), all: p};
}
async function thumb(a, it, box) {
  try {
    const p = await itemPlain(a, it);
    const bmp = await createImageBitmap(new Blob([p.body], {type: p.mime})); p.all.fill(0);
    const s = Math.min(1, 320 / Math.max(bmp.width, bmp.height)), c = document.createElement("canvas");
    c.width = Math.round(bmp.width * s); c.height = Math.round(bmp.height * s);
    c.getContext("2d").drawImage(bmp, 0, 0, c.width, c.height); bmp.close();
    const blob = await new Promise(r => c.toBlob(r, "image/jpeg", 0.8)); c.width = c.height = 0;
    const u = URL.createObjectURL(blob); S.thumbs.push(u);
    const im = document.createElement("img"); im.alt = ""; im.src = u; box.textContent = ""; box.append(im);
  } catch (e) { box.textContent = "photo"; }
}
function drawSheet() {
  clearThumbs();
  const a = S.cur, ol = $("sheet"); ol.textContent = "";
  $("sheetEmpty").classList.toggle("hidden", a.items.length > 0);
  a.items.forEach((it, i) => {
    const li = document.createElement("li"); li.className = "shot";
    const pic = document.createElement("div"); pic.className = "pic"; pic.textContent = NOUN[it.type] || it.type;
    const ctl = document.createElement("div"); ctl.className = "ctl";
    const mk = (t, lbl, fn, dis, cls) => { const b = document.createElement("button"); b.type = "button"; b.textContent = t;
      b.setAttribute("aria-label", lbl + " " + (i + 1)); b.disabled = !!dis; if (cls) b.className = cls; b.onclick = fn; ctl.append(b); };
    mk("←", "Move earlier", () => move(i, -1), i === 0);
    mk("×", "Remove", () => removeItem(it), false, "x");
    mk("→", "Move later", () => move(i, 1), i === a.items.length - 1);
    li.append(pic, ctl); ol.append(li);
    if (it.type === "image") thumb(a, it, pic);
  });
}
async function move(i, d) {
  const ids = S.cur.items.map(x => x.id); [ids[i], ids[i + d]] = [ids[i + d], ids[i]];
  try { await api("/api/album/" + S.cur.id + "/order", {method: "POST", json: {order: ids}}); S.cur = await api("/api/album/" + S.cur.id); drawAlbum(); }
  catch (e) { say("addMsg", e.message, true); }
}
async function removeItem(it) {
  if (!confirm("Remove this " + (NOUN[it.type] || "item") + " from the album? Links stop showing it at once.")) return;
  try { await api("/api/album/" + S.cur.id + "/items/" + it.id, {method: "DELETE"}); S.cur = await api("/api/album/" + S.cur.id); drawAlbum(); }
  catch (e) { say("addMsg", e.message, true); }
}

// ---------- adding files (picked, found, shared, handed over from /new)
function kindOf(f) {
  const t = (f.type || "").split("/")[0];
  if (["image", "video", "audio"].includes(t)) return t;
  return f.type === "application/pdf" ? "document" : "";
}
// Re-draw a photo (drops EXIF: GPS, camera, time; keeps the visible orientation). PNG stays PNG, the rest JPEG 0.92.
async function cleanPhoto(file) {
  const bmp = await createImageBitmap(file, {imageOrientation: "from-image"});
  const c = document.createElement("canvas"); c.width = bmp.width; c.height = bmp.height;
  c.getContext("2d").drawImage(bmp, 0, 0); bmp.close();
  const out = await new Promise(r => c.toBlob(r, file.type === "image/png" ? "image/png" : "image/jpeg", 0.92));
  c.width = c.height = 0;
  if (!out) throw new Error("photo");
  return out;
}
// T1084 (autopilot 2026-11-29): bodies over 90 MB go in pieces (pieces.js), each request under Cloudflare's 100 MB
// cap on the .com; smaller ones keep the one-request POST below (upload1), unchanged.
async function upload(aid, meta, body) {
  const b = body instanceof Blob ? body : new Blob([body]);
  if (b.size <= AbyssPieces.OVER) return upload1(aid, meta, body);
  const r = await AbyssPieces.send(meta, b, {target: "album", aid: aid, progress: f => { $("fill").style.width = (f * 100) + "%"; }});
  if (!r.ok) throw new Error(r.status === 0 ? "The connection dropped. Try again." : (r.j.error || "Not added."));
  return r.j;
}
function upload1(aid, meta, body) {
  return new Promise((resolve, reject) => {
    const x = new XMLHttpRequest(); x.open("POST", "/api/album/" + aid + "/items");
    x.setRequestHeader("Content-Type", "application/octet-stream"); x.setRequestHeader("X-Abyss-Meta", JSON.stringify(meta));
    x.upload.onprogress = e => { if (e.lengthComputable) $("fill").style.width = (e.loaded / e.total * 100) + "%"; };
    x.onload = () => { let j = {}; try { j = JSON.parse(x.responseText); } catch (e) {} x.status === 201 ? resolve(j) : reject(new Error(j.error || "Not added.")); };
    x.onerror = () => reject(new Error("The connection dropped. Try again."));
    x.send(body);
  });
}
async function addFiles(list) {
  const a = S.cur, key = a && S.keys.get(a.id);
  if (!key) return 0;
  // Trimmer (trim.js, 2026-11-24, T0999): every source lands here (pick, Find, the Share sheet tray, /new), so each
  // video and sound can be cut BEFORE it is encrypted. "Keep whole" adds the original; the box turns it off.
  if (window.AbyssTrim && $("trimFirst").checked && list.some(AbyssTrim.canTrim)) list = await AbyssTrim.offer(list);
  let n = 0, skipped = 0;
  $("bar").classList.remove("hidden");
  for (let i = 0; i < list.length; i++) {
    let f = list[i]; const type = kindOf(f);
    if (!type || f.size > MAX_ITEM || (a.settings.stream && type !== "image" && type !== "video")) { skipped++; continue; }
    say("addMsg", "Locking " + (i + 1) + " of " + list.length + " on this device...");
    try {
      if (type === "image") f = await cleanPhoto(f);
      const iid = newId(), ik = rand(32);
      const mime = enc.encode(f.type || "application/octet-stream"), head = new Uint8Array(2);
      new DataView(head.buffer).setUint16(0, mime.length);
      const plain = new Uint8Array(await new Blob([head, mime, f]).arrayBuffer());
      const blob = await seal(ik, plain, AAD.item(a.id, iid)); plain.fill(0);
      const wrap = b64u(await seal(key, ik, AAD.ikey(a.id, iid))); ik.fill(0);
      $("fill").style.width = "0";
      await upload(a.id, {id: iid, type, size: blob.length, wrap}, blob);
      n++;
    } catch (e) { say("addMsg", e.message === "photo" ? "One photo couldn't be read." : e.message, true); skipped++; }
  }
  $("bar").classList.add("hidden");
  S.cur = await api("/api/album/" + a.id); drawAlbum();
  say("addMsg", "Added " + n + "." + (skipped ? " " + skipped + " left out (not a photo, video, sound or PDF, over 200 MB, or not streamable)." : ""), !!skipped && !n);
  return n;
}
$("file").onchange = () => { const l = Array.from($("file").files || []); $("file").value = ""; addFiles(l); };
$("drop").addEventListener("dragover", e => e.preventDefault());

// ---------- library Find (admin, read-only sources; the bytes come here and are encrypted like any pick)
const F = {picked: new Map(), seq: 0, timer: 0};
fetch("/api/library/find?offset=0", {cache: "no-store"}).then(r => { if (r.ok) $("findOpen").classList.remove("hidden"); }, () => {});
$("findOpen").onclick = () => { $("findBox").classList.remove("hidden"); F.picked.clear(); findLoad(); $("findQ").focus(); };
$("findClose").onclick = () => { $("findBox").classList.add("hidden"); F.picked.clear(); };
$("findQ").oninput = () => { clearTimeout(F.timer); F.timer = setTimeout(findLoad, 250); };
async function findLoad() {
  const my = ++F.seq; say("findMsg", "Searching...");
  try {
    const r = await fetch("/api/library/find?q=" + encodeURIComponent($("findQ").value.trim()), {cache: "no-store"});
    if (my !== F.seq) return;
    if (!r.ok) return say("findMsg", "Find isn't available.", true);
    const j = await r.json(), ul = $("findList"); ul.textContent = "";
    for (const it of j.items || []) {
      const li = document.createElement("li"), b = document.createElement("button"); b.type = "button"; b.className = "frow";
      const k = it.src + "/" + it.path; b.setAttribute("aria-pressed", String(F.picked.has(k)));
      const t = document.createElement("span"); t.className = "ftxt";
      const nm = document.createElement("b"); nm.textContent = it.name;
      const why = it.offline ? " (offline)" : !it.sendable ? " (can't be added)" : it.too_big ? " (too big)" : "";
      const m = document.createElement("small"); m.textContent = it.src + ", " + new Date(it.mtime * 1000).toLocaleDateString() + why
        + (it.older && it.older.length ? " · newest of " + (it.older.length + 1) + " copies" : "");   // Find duplicates, 11-24
      t.append(nm, m); b.append(t); b.disabled = !!why;
      b.onclick = () => { if (F.picked.has(k)) F.picked.delete(k); else F.picked.set(k, it); b.setAttribute("aria-pressed", String(F.picked.has(k)));
        $("findAdd").disabled = !F.picked.size; $("findAdd").textContent = F.picked.size ? "Add " + F.picked.size : "Add"; };
      li.append(b); ul.append(li);
    }
    say("findMsg", j.total ? (j.items || []).length + " of " + j.total + ", newest first." : "Nothing matches.");
  } catch (e) { if (my === F.seq) say("findMsg", "Find isn't available.", true); }
}
$("findAdd").onclick = async () => {
  const want = Array.from(F.picked.values()), got = [];
  $("findAdd").disabled = true;
  for (const it of want) {
    say("findMsg", "Fetching " + it.name + "...");
    const r = await fetch("/api/library/find/file?src=" + encodeURIComponent(it.src) + "&path=" + encodeURIComponent(it.path), {cache: "no-store"});
    if (!r.ok) continue;
    const b = await r.blob();
    got.push(new File([b], it.name, {type: (r.headers.get("content-type") || "").split(";")[0] || b.type}));
  }
  F.picked.clear(); $("findBox").classList.add("hidden"); say("findMsg", "");
  if (got.length) addFiles(got);
};

// ---------- files waiting (Share sheet, or /new): held in memory until an album is open
function drawTray() {
  const n = S.tray.length;
  $("tray").classList.toggle("hidden", !n);
  $("trayText").textContent = n ? n + (n === 1 ? " file is" : " files are") + " waiting. Open an album, then add them." : "";
  $("trayAdd").classList.toggle("hidden", !n || !S.cur);
  $("trayAdd").textContent = "Add the " + n + " waiting " + (n === 1 ? "file" : "files");
}
$("trayAdd").onclick = async () => { const l = S.tray; S.tray = []; drawTray(); await addFiles(l); };
$("trayDrop").onclick = () => { S.tray = []; drawTray(); };
function take(files, from) {
  const ok = files.filter(f => f instanceof File && kindOf(f)).slice(0, 50);
  S.tray.push(...ok); drawTray();
  if (ok.length) say(S.cur ? "addMsg" : "homeMsg", ok.length + (ok.length === 1 ? " file" : " files") + " came from " + from + ".");
}
// Share sheet: the service worker answered the share POST and keeps the files in memory until this page asks.
async function sharedFiles() {
  if (!navigator.serviceWorker) return;
  const reg = await navigator.serviceWorker.ready;
  const sw = navigator.serviceWorker.controller || reg.active;
  if (!sw) return;
  const ch = new MessageChannel();
  ch.port1.onmessage = e => { const f = (e.data && e.data.files) || []; if (f.length) take(f, "the Share sheet"); };
  sw.postMessage({type: "take-shared"}, [ch.port2]);
}
// /new: "Add to an album" opens this page as /album/?from=new&h=<nonce> and hands the chosen File objects over on a
// BroadcastChannel named after the nonce (same origin only; a channel crosses the COOP browsing-context split that
// would cut window.opener between /new and this page).
{
  const q = new URLSearchParams(location.search), h = (q.get("h") || "").replace(/[^A-Za-z0-9_-]/g, "");
  if (q.get("from") === "new" && h.length >= 16 && window.BroadcastChannel) {
    const bc = new BroadcastChannel("abyss-handoff-" + h);
    let got = false;
    bc.onmessage = e => {
      if (got || !e.data || e.data.type !== "album-files") return;
      got = true; take(Array.from(e.data.files || []), "the send page");
      bc.postMessage({type: "album-received", count: S.tray.length}); setTimeout(() => bc.close(), 1000);
    };
    const ping = () => { if (!got) bc.postMessage({type: "album-ready"}); };
    ping(); const t = setInterval(() => { if (got) clearInterval(t); else ping(); }, 700); setTimeout(() => clearInterval(t), 30000);
    history.replaceState(null, "", "/album/");
  }
}

// ---------- links
seg($("gkind"), KINDS, S.gkind, pickKind);
function pickKind(v) { S.gkind = v; seg($("gkind"), KINDS, v, pickKind); $("guntilL").classList.toggle("hidden", v !== "until"); gready(); }
function gready() { $("gmake").disabled = false; }          // 2026-11-24: a click says what is missing instead
$("glabel").oninput = gready; $("guntil").oninput = gready;
$("gmake").onclick = async () => {
  const a = S.cur, key = S.keys.get(a.id), pin = $("gpin").value.trim();
  if (!$("glabel").value.trim()) $("glabel").value = "Anyone with the link";
  if (S.gkind === "until" && !$("guntil").value) return say("gmsg", "Pick the end date, or choose Until I revoke it.", true);
  if (pin && !/^[0-9]{6,8}$/.test(pin)) return say("gmsg", "The PIN is optional. If you set one, it is 6 to 8 digits.", true);   // audit #9
  $("gmake").disabled = true; say("gmsg", pin ? "Making the PIN check (a second)..." : "Making the link...");
  try {
    const gid = newId(), k1 = rand(32);
    const body = {id: gid, label: $("glabel").value.trim(), kind: S.gkind, proof: await proofHash(k1)};
    if (S.gkind === "until") body.until = Math.floor(new Date($("guntil").value).getTime() / 1000);
    let ikm = k1;
    if (pin) {
      const k2 = rand(32), salt = rand(16);
      body.pin = {salt: hex(salt), iter: PIN_ITER, k2: b64u(k2), verifier: await pinVerifier(pin, salt)};
      ikm = cat(k1, k2); k2.fill(0);
    }
    const kek = await hkdf(ikm, "abyss-album/grant-kek/v1"); if (ikm !== k1) ikm.fill(0);
    body.gwrap = b64u(await seal(kek, key, AAD.grant(a.id, gid))); kek.fill(0);
    const j = await api("/api/album/" + a.id + "/grants", {method: "POST", json: body});
    $("gurl").value = location.origin + j.path + "#k=" + b64u(k1); k1.fill(0);
    $("gout").classList.remove("hidden");
    $("gnote").textContent = "Shown once. Copy it now." + (pin ? " Send the PIN separately." : "");
    $("glabel").value = ""; $("gpin").value = ""; say("gmsg", "");
    S.cur = await api("/api/album/" + a.id); drawGrants();
  } catch (e) { say("gmsg", e.message, true); }
  gready();
};
$("gcopy").onclick = async () => { try { await navigator.clipboard.writeText($("gurl").value); $("gnote").textContent = "Copied."; }
  catch (e) { $("gurl").select(); $("gnote").textContent = "Select and copy it by hand."; } };
const KIND_WORD = {once: "One view", open: "Until revoked", until: "Until "};
const STATE_WORD = {live: "", viewing: "Being viewed now.", burned: "Burned", revoked: "Revoked", expired: "Expired."};
const REASON = {viewed: "viewed to the end", timeout: "view timed out", "pin-tries": "5 wrong PINs", blur: "window lost focus",
  hidden: "tab hidden", pagehide: "page closed", lifted: "finger lifted", pointercancel: "touch cancelled",
  printscreen: "PrintScreen", "shot-keys": "screenshot keys", keys: "devtools/save keys", devtools: "devtools open",
  "second-screen": "second screen", resize: "window resized", "fullscreen-exit": "left full screen"};
function drawGrants() {
  const ul = $("grants"); ul.textContent = "";
  for (const g of S.cur.grants) {
    const li = document.createElement("li"), ended = ["burned", "revoked", "expired"].includes(g.state);
    if (ended) li.className = "ended";
    const ring = document.createElement("span"); ring.className = "ring" + (ended ? " dead" : g.state === "viewing" ? " viewing" : "");
    ring.setAttribute("aria-hidden", "true");
    const t = document.createElement("div"), b = document.createElement("b");
    b.textContent = g.label + (g.pin ? " (PIN)" : "");
    const s = document.createElement("small");
    let line = (g.kind === "until" ? KIND_WORD.until + new Date(g.until * 1000).toLocaleString() : KIND_WORD[g.kind]) + ". "
      + g.views + (g.views === 1 ? " view" : " views") + (g.last_viewed ? ", last " + when(g.last_viewed) : "") + ". ";
    if (g.state === "burned") line += "Burned " + when(g.burned_at) + ": " + (g.reasons || []).map(r => REASON[r] || r).join(", ") + ".";
    else if (g.state === "revoked") line += "Revoked " + when(g.revoked_at) + ".";
    else line += STATE_WORD[g.state] || "";
    if (!ended && g.kind !== "once" && g.reasons && g.reasons.length) line += " Views ended early: " + g.reasons.map(r => REASON[r] || r).join(", ") + ".";
    if (g.pin_tries) line += " Wrong PINs: " + g.pin_tries + " of 5.";
    s.textContent = line; t.append(b, s);
    li.append(ring, t);
    if (!ended) {
      const r = document.createElement("button"); r.type = "button"; r.className = "ghost danger"; r.textContent = "Revoke";
      r.setAttribute("aria-label", "Revoke the link for " + g.label);
      r.onclick = async () => { if (!confirm("Revoke the link for " + g.label + "? Only this link stops working.")) return;
        try { await api("/api/album/" + S.cur.id + "/grants/" + g.id + "/revoke", {method: "POST", json: {}}); S.cur = await api("/api/album/" + S.cur.id); drawGrants(); }
        catch (e) { say("gmsg", e.message, true); } };
      li.append(r);
    } else li.append(document.createElement("span"));
    ul.append(li);
  }
}

// ---------- start: the app (service worker for the Share sheet), the list, then any shared files
if (navigator.serviceWorker) navigator.serviceWorker.register("/album/sw.js", {scope: "/album/"}).catch(() => {});
(async () => {
  await loadList();
  pinCard.draw().catch(() => {});                  // T1027: page load only draws the row; it stays closed
  const q = new URLSearchParams(location.search);
  if (q.get("share") === "1") sharedFiles().catch(() => {});
  if (q.get("share") === "lost") say("homeMsg", "That share didn't arrive (the app wasn't ready). Share it again.", true);
  const h = location.hash.slice(1);
  if (/^[A-Za-z0-9_-]{22}$/.test(h)) openAlbum(h);
})();
