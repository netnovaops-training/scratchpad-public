// Abyss MANAGED SHARES, Jason's page (/shares, admin only). 2026-11-24. Formats: managed.py's docstring (CRYPTO).
// Everything that touches a plaintext byte or a key happens HERE. A named item's key K_item lives only in this page's
// memory; it comes from this browser's own key store, the optional owner PIN (static/ownerpin.js, 2026-11-24; the
// Novashare keyring popup that was here had no window.opener on Android) or the item's recovery code.
// A version: K_v random, the ORIGINAL file bytes encrypted with it, K_v wrapped by K_item, the file name encrypted by
// K_item. A link: K1 (the URL's #k=) [+ K2 for a PIN] -> HKDF -> KEK -> gwrap = AES-GCM(KEK, K_item); its limits
// (mode, version, views, downloads, end, zip, Guest, loan) are enforced by the server.
"use strict";
const $ = id => document.getElementById(id);
const enc = new TextEncoder(), dec = new TextDecoder();
const KEYRING = ((document.querySelector('meta[name="abyss-keyring"]') || {}).content || "").replace(/\/+$/, "");
const MODES = [["download", "Download"], ["view", "View only"], ["stream", "In my container"]];
const MODE_NOTE = {download: "They open it, then Download. Every download is counted; the file leaves only that way.",
  view: "Protected viewer: watermark, hold to view, no download. End-to-end encrypted.",
  stream: "Shown inside your server (the file never leaves it); they get a video picture. Not end-to-end. Photos and videos only."};
const DAY = 86400;
const ENDS = [[DAY, "1 day"], [7 * DAY, "1 week"], [14 * DAY, "2 weeks"], [30 * DAY, "1 month"], ["date", "A date"], ["none", "No end"]];
const SECS = [[3, "3 s"], [5, "5 s"], [10, "10 s"], [30, "30 s"], [60, "1 min"], [120, "2 min"], [300, "5 min"], [0, "Until lifted"]];
const NOUN = {image: "photo", video: "video", audio: "sound", document: "PDF"};
const PIN_ITER = 600000, MAX_ITEM = 200 * 1048576;
const S = {items: [], keys: new Map(), cur: null, mode: "download", end: 7 * DAY};

// ---------- bytes and crypto (the same helpers as album.js)
function b64u(u) { let s = ""; u = new Uint8Array(u); for (let i = 0; i < u.length; i++) s += String.fromCharCode(u[i]);
  return btoa(s).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, ""); }
function unb64u(s) { s = s.replace(/-/g, "+").replace(/_/g, "/"); while (s.length % 4) s += "=";
  const b = atob(s), u = new Uint8Array(b.length); for (let i = 0; i < b.length; i++) u[i] = b.charCodeAt(i); return u; }
const hex = b => Array.from(new Uint8Array(b), x => x.toString(16).padStart(2, "0")).join("");
const rand = n => crypto.getRandomValues(new Uint8Array(n));
const newId = () => b64u(rand(16));
function cat(...p) { let n = 0; for (const x of p) n += x.length; const o = new Uint8Array(n); let i = 0; for (const x of p) { o.set(x, i); i += x.length; } return o; }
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
  item: (m, v) => "abyss-album/item/v1|" + m + "|" + v,
  ikey: (m, v) => "abyss-album/item-key/v1|" + m + "|" + v,
  vname: (m, v) => "abyss-managed/vname/v1|" + m + "|" + v,
  grant: (m, g) => "abyss-album/grant/v1|" + m + "|" + g,
  rec: m => "abyss-album/recovery/v1|" + m,
};
const B32 = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567";
function b32(u) { let bits = 0, v = 0, out = ""; for (const x of u) { v = (v << 8) | x; bits += 8;
  while (bits >= 5) { out += B32[(v >>> (bits - 5)) & 31]; bits -= 5; } } if (bits) out += B32[(v << (5 - bits)) & 31]; return out; }
function unb32(s) { s = s.toUpperCase().replace(/[^A-Z2-7]/g, ""); if (s.length !== 32) return null;
  let bits = 0, v = 0; const out = []; for (const c of s) { v = (v << 5) | B32.indexOf(c); bits += 5;
    if (bits >= 8) { out.push((v >>> (bits - 8)) & 255); bits -= 8; } } return new Uint8Array(out); }
const recKek = code => hkdf(code, "abyss-album/recovery/v1");

async function api(path, opt = {}) {
  const o = {method: opt.method || "GET", cache: "no-store", headers: {}};
  if (opt.json) { o.headers["Content-Type"] = "application/json"; o.body = JSON.stringify(opt.json); }
  const r = await fetch(path, o);
  let j = {}; try { j = await r.json(); } catch (e) {}
  if (!r.ok) { const e = new Error(j.error || ("The server answered " + r.status + ".")); e.status = r.status; throw e; }
  return j;
}
function say(id, t, err) { const el = $(id); el.textContent = t || ""; el.classList.toggle("err", !!err); }
const when = t => t ? new Date(t * 1000).toLocaleString([], {dateStyle: "medium", timeStyle: "short"}) : "";
const day = t => new Date(t * 1000).toLocaleDateString([], {dateStyle: "medium"});
function seg(box, items, cur, pick) {
  box.textContent = "";
  for (const [v, label] of items) {
    const b = document.createElement("button"); b.type = "button"; b.textContent = label;
    b.setAttribute("aria-pressed", String(v === cur)); b.onclick = () => pick(v); box.append(b);
  }
}

// ---------- keys without the keyring (owner PIN, 2026-11-24; static/ownerpin.js). A key opens from this browser's own
// store, from the owner PIN (when set and typed on this page), or from the recovery code. No popup anywhere.
const OP = globalThis.OwnerPin;
async function keep(id, key) {          // a key this page made or opened by recovery code: this browser keeps it
  S.keys.set(id, key); await OP.local.save(id, key);
  const r = S.items.find(x => x.id === id) || (S.cur && S.cur.id === id ? S.cur : null);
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
const pinCard = OP.card("item", () => S.keys, async () => { await loadList(); if (S.cur) await drawItem(); });
const pinRow = OP.unlockRow("pinUnlock", async () => { await loadList(); await OP.migrate(S.keys); await loadList(); });
const pinRow2 = OP.unlockRow("pinUnlock2", async () => { await openKnown([S.cur]); await OP.migrate(S.keys); await drawItem(); });
// T1027: the #pinCard row's summary is the one PIN button (the extra "Owner PIN" button #pinOpen is gone), and
// the row sits at the END of #home, after the create box and the list (was right under the lockbar).
$("unlock").classList.add("hidden"); $("unlock").after(pinRow);
$("home").append(pinCard);
$("unlockOne").classList.add("hidden"); $("unlockOne").after(pinRow2);
$("relock").classList.add("hidden");
$("lockedBox").querySelector("p.dim").textContent = "Open it with your owner PIN, or type its recovery code.";
$("recover").querySelector("p.dim").textContent = "It opens this item on a device that has no PIN for it. "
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
const liveLinks = m => m.links.filter(g => ["live", "viewing"].includes(g.state)).length;
async function loadList() {
  try { S.items = (await api("/api/managed/list")).items; await openKnown(S.items); drawList(); } catch (e) { say("homeMsg", e.message, true); }
}
function drawList() {
  const ul = $("items"); ul.textContent = "";
  for (const m of S.items) {
    const li = document.createElement("li"), b = document.createElement("button"); b.type = "button";
    if (!S.keys.has(m.id)) b.className = "locked";
    const n = document.createElement("b"); n.textContent = m.name;
    const s = document.createElement("small"), vs = m.versions.filter(v => !v.swept_at), top = vs[vs.length - 1];
    s.textContent = (top ? "v" + top.n + " of " + day(top.added_at) : "no version yet") + ", " + liveLinks(m)
      + (liveLinks(m) === 1 ? " live link" : " live links");
    b.append(n, s); b.onclick = () => openItem(m.id); li.append(b); ul.append(li);
  }
  const locked = S.items.filter(m => !S.keys.has(m.id)).length;
  say("homeMsg", S.items.length ? "" : "No named items yet.");
  if (!S.items.length) $("newBox").open = true;    // T1027: empty list -> the create box is the page
  $("lockbar").classList.toggle("open", !locked);
  $("lockText").textContent = !S.items.length ? "Each item opens on this browser, with your owner PIN if you set one, and with its recovery code."
    : locked ? locked + (locked === 1 ? " item is" : " items are") + " locked here. Open one and use its recovery code, or set an owner PIN on the browser that holds them."
    : "Open on this page.";
  pinRows(locked).then(() => { if (locked && S.pinSet) $("lockText").textContent = locked + (locked === 1 ? " item is" : " items are")
    + " locked here. Type your owner PIN, or open one and use its recovery code."; });
}


$("create").onclick = async () => {
  const name = $("newName").value.trim().toLowerCase();
  if (!/^[a-z0-9][a-z0-9-]{0,31}$/.test(name)) return say("newMsg", "Use a-z, 0-9 and -, up to 32 characters.", true);
  if (S.items.some(m => m.name === name)) return say("newMsg", "You already have an item called " + name + ".", true);
  $("create").disabled = true;
  const mid = newId(), key = rand(32), code = rand(20);
  try {
    const wraps = [], pwrap = await OP.wrap(mid, key);     // a PIN wrap only when the PIN is open on this page
    await api("/api/managed/new", {method: "POST", json: {id: mid, name, wraps, pwrap, rwrap: b64u(await seal(await recKek(code), key, AAD.rec(mid)))}});
    S.keys.set(mid, key); await OP.local.save(mid, key); $("newName").value = ""; $("newBox").open = false; say("newMsg", "");
    const s = b32(code).match(/.{4}/g).join("-"); code.fill(0);
    $("recCode").textContent = s; $("home").classList.add("hidden"); $("recover").classList.remove("hidden");
    $("recCopy").onclick = async () => { try { await navigator.clipboard.writeText(s); $("recCopy").textContent = "Copied"; } catch (e) {} };
    $("recDone").onclick = () => { $("recCode").textContent = ""; $("recover").classList.add("hidden"); openItem(mid); pinCard.show(false); };
  } catch (e) { say("newMsg", e.message, true); }
  $("create").disabled = false;
};

// ---------- one item
async function refresh() { S.items = (await api("/api/managed/list")).items; S.cur = S.items.find(m => m.id === S.cur.id) || null; }
async function openItem(mid) {
  $("home").classList.add("hidden"); $("one").classList.remove("hidden");
  history.replaceState(null, "", "/shares#" + mid);
  if (!S.items.some(m => m.id === mid)) await loadList();
  S.cur = S.items.find(m => m.id === mid) || null;
  if (!S.cur) return say("lockedMsg", "No such item.", true);
  drawItem();
}
$("back").onclick = () => { S.cur = null; history.replaceState(null, "", "/shares");
  $("one").classList.add("hidden"); $("home").classList.remove("hidden"); $("pageTitle").textContent = "Managed shares"; loadList(); };
async function drawItem() {
  if (S.cur && !S.keys.has(S.cur.id)) await openKnown([S.cur]);
  await pinRows(false);
  const m = S.cur, key = S.keys.get(m.id);
  $("pageTitle").textContent = m.name;
  $("lockedBox").classList.toggle("hidden", !!key); $("openBox").classList.toggle("hidden", !key);
  if (!key) return;
  $("keysText").textContent = keysLine(m);
  drawVersions(); drawForm(); drawGrants(); drawSettings();
}

$("recUse").onclick = async () => {
  const code = unb32($("recIn").value);
  if (!code) return say("lockedMsg", "A recovery code is 32 letters and digits.", true);
  try { const k = await open_(await recKek(code), unb64u(S.cur.rwrap), AAD.rec(S.cur.id)); code.fill(0);
    await keep(S.cur.id, k); $("recIn").value = ""; say("lockedMsg", ""); drawItem(); }
  catch (e) { say("lockedMsg", "That code doesn't open this item.", true); }
};

$("del").onclick = async () => {
  if (!confirm("Delete " + S.cur.name + ", every version and every link to it? This can't be undone.")) return;
  try { await api("/api/managed/" + S.cur.id, {method: "DELETE"}); S.keys.delete(S.cur.id); OP.local.drop(S.cur.id); $("back").onclick(); }
  catch (e) { say("keysMsg", e.message, true); }
};

// ---------- versions
async function vname(m, v) {
  try { return dec.decode(await open_(S.keys.get(m.id), unb64u(v.name_ct), AAD.vname(m.id, v.id))); } catch (e) { return "(name unreadable)"; }
}
async function drawVersions() {
  const m = S.cur, ol = $("versions"); ol.textContent = "";
  for (const v of m.versions) {
    const li = document.createElement("li"); if (v.swept_at) li.className = "ended";
    const t = document.createElement("div"), b = document.createElement("b"), s = document.createElement("small");
    b.textContent = "v" + v.n + "  " + await vname(m, v);
    s.textContent = (NOUN[v.type] || v.type) + ", " + (v.size / 1048576).toFixed(1) + " MB, added " + when(v.added_at)
      + (v.swept_at ? ". Returned " + when(v.swept_at) + " (file deleted)." : ".");
    t.append(b, s); li.append(t); ol.append(li);
  }
  if (!m.versions.length) { const li = document.createElement("li"); li.textContent = "No version yet. Upload the first one."; ol.append(li); }
}
function kindOf(f) {
  const t = (f.type || "").split("/")[0];
  if (["image", "video", "audio"].includes(t)) return t;
  return f.type === "application/pdf" ? "document" : "";
}
// T1084 (autopilot 2026-11-29): bodies over 90 MB go in pieces (pieces.js), each request under Cloudflare's 100 MB
// cap on the .com; smaller ones keep the one-request POST below (upload1), unchanged.
async function upload(mid, meta, body) {
  const b = body instanceof Blob ? body : new Blob([body]);
  if (b.size <= AbyssPieces.OVER) return upload1(mid, meta, body);
  const r = await AbyssPieces.send(meta, b, {target: "managed", aid: mid, progress: f => { $("fill").style.width = (f * 100) + "%"; }});
  if (!r.ok) throw new Error(r.status === 0 ? "The connection dropped. Try again." : (r.j.error || "Not added."));
  return r.j;
}
function upload1(mid, meta, body) {
  return new Promise((resolve, reject) => {
    const x = new XMLHttpRequest(); x.open("POST", "/api/managed/" + mid + "/versions");
    x.setRequestHeader("Content-Type", "application/octet-stream"); x.setRequestHeader("X-Abyss-Meta", JSON.stringify(meta));
    x.upload.onprogress = e => { if (e.lengthComputable) $("fill").style.width = (e.loaded / e.total * 100) + "%"; };
    x.onload = () => { let j = {}; try { j = JSON.parse(x.responseText); } catch (e) {} x.status === 201 ? resolve(j) : reject(new Error(j.error || "Not added.")); };
    x.onerror = () => reject(new Error("The connection dropped. Try again."));
    x.send(body);
  });
}
$("file").onchange = async () => {
  const f = ($("file").files || [])[0]; $("file").value = "";
  const m = S.cur, key = m && S.keys.get(m.id);
  if (!f || !key) return;
  const type = kindOf(f);
  if (!type) return say("addMsg", "A photo, video, sound or PDF.", true);
  if (f.size > MAX_ITEM) return say("addMsg", "200 MB at most.", true);
  say("addMsg", "Locking it on this device..."); $("bar").classList.remove("hidden"); $("fill").style.width = "0";
  try {
    const vid = newId(), kv = rand(32), mime = enc.encode(f.type || "application/octet-stream"), head = new Uint8Array(2);
    new DataView(head.buffer).setUint16(0, mime.length);
    const plain = new Uint8Array(await new Blob([head, mime, f]).arrayBuffer());
    const blob = await seal(kv, plain, AAD.item(m.id, vid)); plain.fill(0);
    const wrap = b64u(await seal(key, kv, AAD.ikey(m.id, vid))); kv.fill(0);
    const name_ct = b64u(await seal(key, enc.encode(f.name.slice(0, 200) || "file"), AAD.vname(m.id, vid)));
    await upload(m.id, {id: vid, type, size: blob.length, wrap, name_ct}, blob);
    await refresh(); drawItem(); say("addMsg", "New version added. Links that follow the newest give it from now on.");
  } catch (e) { say("addMsg", e.message, true); }
  $("bar").classList.add("hidden");
};

// ---------- link form
function drawForm() {
  const guest = $("gguest").checked, loan = $("gloan").checked;
  seg($("gmode"), MODES, S.mode, v => { S.mode = v; drawForm(); });
  $("gmodeNote").textContent = MODE_NOTE[S.mode];
  $("dlOpts").classList.toggle("hidden", S.mode !== "download");
  const ends = ENDS.filter(([v]) => !(v === "none" && (guest || loan)));
  if ((guest || loan) && S.end === "none") S.end = 14 * DAY;
  seg($("gend"), ends, S.end, v => { S.end = v; drawForm(); });
  $("gendLabel").textContent = loan ? "Loan period (it returns at the end)" : "Ends";
  $("guntilL").classList.toggle("hidden", S.end !== "date");
  const sel = $("gver"), keep = sel.value; sel.textContent = "";
  const o = document.createElement("option"); o.value = ""; o.textContent = "Follow the newest version"; sel.append(o);
  for (const v of S.cur.versions.filter(x => !x.swept_at).reverse()) {
    if (S.mode === "stream" && !["image", "video"].includes(v.type)) continue;
    const p = document.createElement("option"); p.value = v.id; p.textContent = "Pinned to v" + v.n + " (" + day(v.added_at) + ")"; sel.append(p);
  }
  sel.value = Array.from(sel.options).some(x => x.value === keep) ? keep : "";
  gready();
}
$("gguest").onchange = () => { if ($("gguest").checked) { $("gloan").checked = true; S.end = 14 * DAY; S.mode = "view"; } drawForm(); };
$("gloan").onchange = () => { if ($("gloan").checked) S.end = 14 * DAY; drawForm(); };
function gready() { $("gmake").disabled = false; }          // 2026-11-24: a click says what is missing instead
$("glabel").oninput = gready; $("guntil").oninput = gready;
const num = id => { const v = $(id).value.trim(); return v ? parseInt(v, 10) : null; };
$("gmake").onclick = async () => {
  const m = S.cur, key = S.keys.get(m.id), pin = $("gpin").value.trim();
  if (!$("glabel").value.trim()) $("glabel").value = "Anyone with the link";
  if (S.end === "date" && !$("guntil").value) return say("gmsg", "Pick the end date, or choose No end.", true);
  if (pin && !/^[0-9]{6,8}$/.test(pin)) return say("gmsg", "The PIN is optional. If you set one, it is 6 to 8 digits.", true);
  $("gmake").disabled = true; say("gmsg", pin ? "Making the PIN check (a second)..." : "Making the link...");
  try {
    const gid = newId(), k1 = rand(32), now = Math.floor(Date.now() / 1000);
    const body = {id: gid, label: $("glabel").value.trim(), mode: S.mode, version: $("gver").value || null,
      max_views: num("gviews"), max_downloads: S.mode === "download" ? num("gdl") : null,
      zip: S.mode === "download" && $("gzip").checked, guest: $("gguest").checked, loan: $("gloan").checked,
      kind: S.end === "none" ? "open" : "until", proof: await proofHash(k1)};
    if (S.end === "date") body.until = Math.floor(new Date($("guntil").value).getTime() / 1000);
    else if (S.end !== "none") body.until = now + S.end;
    let ikm = k1;
    if (pin) {
      const k2 = rand(32), salt = rand(16);
      body.pin = {salt: hex(salt), iter: PIN_ITER, k2: b64u(k2), verifier: await pinVerifier(pin, salt)};
      ikm = cat(k1, k2); k2.fill(0);
    }
    const kek = await hkdf(ikm, "abyss-album/grant-kek/v1"); if (ikm !== k1) ikm.fill(0);
    body.gwrap = b64u(await seal(kek, key, AAD.grant(m.id, gid))); kek.fill(0);
    const j = await api("/api/managed/" + m.id + "/grants", {method: "POST", json: body});
    $("gurl").value = location.origin + j.path + "#k=" + b64u(k1); k1.fill(0);
    $("gout").classList.remove("hidden");
    $("gnote").textContent = "Shown once. Copy it now." + (pin ? " Send the PIN separately." : "");
    for (const x of ["glabel", "gpin", "gviews", "gdl"]) $(x).value = "";
    say("gmsg", ""); await refresh(); drawGrants();
  } catch (e) { say("gmsg", e.message, true); }
  gready();
};
$("gcopy").onclick = async () => { try { await navigator.clipboard.writeText($("gurl").value); $("gnote").textContent = "Copied."; }
  catch (e) { $("gurl").select(); $("gnote").textContent = "Select and copy it by hand."; } };

// ---------- links list
const MODE_WORD = {download: "Download", view: "View only", stream: "In my container"};
const STATE_WORD = {live: "Live.", viewing: "Being viewed now.", limit: "Used up.", burned: "Locked (wrong PINs).",
  revoked: "Revoked", expired: "Ended."};
function drawGrants() {
  const ul = $("grants"); ul.textContent = "";
  for (const g of S.cur.links) {
    const li = document.createElement("li"), ended = ["burned", "revoked", "expired", "limit"].includes(g.state);
    if (ended) li.className = "ended";
    const ring = document.createElement("span"); ring.className = "ring" + (ended ? " dead" : g.state === "viewing" ? " viewing" : "");
    ring.setAttribute("aria-hidden", "true");
    const t = document.createElement("div"), b = document.createElement("b");
    b.textContent = g.label + (g.pin ? " (PIN)" : "");
    for (const [on, word] of [[g.guest, "Guest"], [g.loan, "Loan"]]) if (on) {
      const s = document.createElement("span"); s.className = "badge"; s.textContent = word; b.append(s); }
    const s = document.createElement("small");
    let line = MODE_WORD[g.mode] + ", " + (g.version_n ? "pinned to v" + g.version_n : "follows the newest") + ". "
      + (g.kind === "open" ? "No end. " : (g.loan ? "Returns " : "Ends ") + when(g.until) + ". ")
      + g.views + (g.max_views ? " of " + g.max_views : "") + (g.views === 1 && !g.max_views ? " view" : " views")
      + (g.mode === "download" ? ", " + (g.downloads || 0) + (g.max_downloads ? " of " + g.max_downloads : "") + " downloads" : "")
      + (g.zip ? " (zip)" : "") + ". "
      + (g.last_used ? "Last used " + when(g.last_used) + (g.last_version ? ", gave v" + g.last_version : "") + ". " : "Not used yet. ");
    line += g.state === "revoked" ? "Revoked " + when(g.revoked_at) + "." : STATE_WORD[g.state] || "";
    if (g.pin_tries) line += " Wrong PINs: " + g.pin_tries + " of 5.";
    s.textContent = line; t.append(b, s); li.append(ring, t);
    if (!["revoked", "burned"].includes(g.state)) {
      const r = document.createElement("button"); r.type = "button"; r.className = "ghost danger"; r.textContent = "Revoke";
      r.setAttribute("aria-label", "Revoke the link for " + g.label);
      r.onclick = async () => { if (!confirm("Revoke the link for " + g.label + "? Only this link stops working.")) return;
        try { await api("/api/managed/" + S.cur.id + "/grants/" + g.id + "/revoke", {method: "POST", json: {}}); await refresh(); drawGrants(); }
        catch (e) { say("gmsg", e.message, true); } };
      li.append(r);
    } else li.append(document.createElement("span"));
    ul.append(li);
  }
  if (!S.cur.links.length) { const li = document.createElement("li"); li.textContent = "No links yet."; ul.append(li); }
}

// ---------- how the protected viewer plays (hold, seconds per photo / page; 0 = until the finger lifts)
function drawSettings() {
  const st = S.cur.settings || {hold: true, part_seconds: 10};
  $("sHold").checked = st.hold !== false;
  seg($("sSecs"), SECS, st.part_seconds, v => saveSettings({part_seconds: v}));
}
async function saveSettings(ch) {
  try { await api("/api/managed/" + S.cur.id + "/settings", {method: "POST", json: ch}); await refresh(); say("sMsg", "Saved."); }
  catch (e) { say("sMsg", e.message, true); }
  drawSettings();
}
$("sHold").onchange = () => saveSettings({hold: $("sHold").checked});

(async () => {
  await loadList();
  pinCard.draw().catch(() => {});                  // T1027: page load only draws the row; it stays closed
  const h = location.hash.slice(1);
  if (/^[A-Za-z0-9_-]{22}$/.test(h)) openItem(h);
})();
