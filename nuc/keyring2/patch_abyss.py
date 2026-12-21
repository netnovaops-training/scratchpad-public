#!/usr/bin/env python3
"""patch_abyss.py DIR - Abyss OWNER PIN (2026-11-24): /album/ and /shares stop using the Novashare keyring popup
(it had no window.opener on Android, so Jason could not make or unlock anything) and open with this browser's own
key store, an optional owner PIN, or the recovery code (ownerpin.py, static/ownerpin.js).

Applied to a FRESH copy of live ~/nuc-homelab/abyss each time (another job edits the nav), so every edit is an
exact-text replace that must hit once; it stops on a miss. Idempotent: an already-patched DIR is left as it is.
"""
import pathlib
import shutil
import sys

D = pathlib.Path(sys.argv[1])
HERE = pathlib.Path(__file__).resolve().parent


def sub(rel, pairs):
    p = D / rel
    s = p.read_text(encoding="utf-8")
    for old, new in pairs:
        if new in s and old not in s:
            continue
        n = s.count(old)
        if n != 1:
            sys.exit("patch_abyss: %s: %d hits for %r" % (rel, n, old[:80]))
        s = s.replace(old, new)
    p.write_text(s, encoding="utf-8", newline="\n")


for f in ("ownerpin.py", "test_ownerpin.py"):
    shutil.copyfile(HERE / "abyss" / f, D / f)
shutil.copyfile(HERE / "abyss" / "static" / "ownerpin.js", D / "static" / "ownerpin.js")
for page, js in (("album.html", "album.js"), ("shares.html", "shares.js")):
    sub("static/" + page, [('<script src="/static/%s"></script>' % js,
                            '<script src="/static/ownerpin.js"></script>\n<script src="/static/%s"></script>' % js)])
sub("Dockerfile", [("COPY app.py find.py album.py share.py trim.py managed.py /app/",
                    "COPY app.py find.py album.py share.py trim.py managed.py ownerpin.py /app/"),
                   ("COPY test_abyss.py test_album.py test_share.py test_trim.py test_pdf.py test_managed.py /app/",
                    "COPY test_abyss.py test_album.py test_share.py test_trim.py test_pdf.py test_managed.py test_ownerpin.py test_noend.py test_finddup.py /app/")])

# ------------------------------------------------------------------ app.py: router + COOP same-origin (no popup now)
sub("app.py", [
    ('''    # /album/ opens the Novashare keyring page as a popup and talks to it by postMessage (album.js): it keeps that
    # popup's handle with same-origin-allow-popups. Everything else keeps same-origin.
    resp.headers["Cross-Origin-Opener-Policy"] = ("unsafe-none" if handoff else "same-origin-allow-popups"
                                                  if path in ("/album/", "/shares") else "same-origin")''',
     '''    # Owner PIN (2026-11-24, ownerpin.py): /album/ and /shares no longer open the Novashare keyring popup, so they
    # keep same-origin like everything else.
    resp.headers["Cross-Origin-Opener-Policy"] = "unsafe-none" if handoff else "same-origin"'''),
    ('''app.include_router(managed.router)''',
     '''app.include_router(managed.router)
import ownerpin                 # noqa: E402  (owner PIN for albums + managed shares, 2026-11-24; ownerpin.py)
app.include_router(ownerpin.router)'''),
])
sub("test_album.py", [('''check("/album/ as admin -> 200, strict CSP, COOP keeps the keyring popup",''',
                       '''check("/album/ as admin -> 200, strict CSP, COOP same-origin (owner PIN: no popup)",'''),
                      ('''and r.headers["cross-origin-opener-policy"] == "same-origin-allow-popups"''',
                       '''and r.headers["cross-origin-opener-policy"] == "same-origin"''')])
sub("test_managed.py", [('''check("/shares page for Jason, COOP allows the keyring popup",''',
                         '''check("/shares page for Jason, COOP same-origin (owner PIN: no popup)",'''),
                        ('''pg.status_code == 200 and pg.headers.get("cross-origin-opener-policy") == "same-origin-allow-popups"''',
                         '''pg.status_code == 200 and pg.headers.get("cross-origin-opener-policy") == "same-origin"''')])

# ------------------------------------------------------------------ album.py / managed.py: the optional pwrap field
sub("album.py", [
    ('''def _settings_ok(j: dict, base: dict | None = None) -> dict | None:''',
     '''def _pwrap_ok(w) -> dict | None:
    """Owner-PIN wrap (ownerpin.py, 2026-11-24): {salt: 16 bytes, box: iv + 32-byte key + tag} base64url; else None."""
    if not isinstance(w, dict) or not _b64d(w.get("salt"), 16) or not _b64d(w.get("box"), WRAP_LEN):
        return None
    return {"salt": w["salt"], "box": w["box"]}


def _settings_ok(j: dict, base: dict | None = None) -> dict | None:'''),
    ('''"bytes": sum(i["size"] for i in a["items"]), "wraps": a["wraps"],''',
     '''"bytes": sum(i["size"] for i in a["items"]), "wraps": a["wraps"], "pwrap": a.get("pwrap"),'''),
    ('''    return {"id": a["id"], "name_ct": a["name_ct"], "wraps": a["wraps"], "rwrap": a["rwrap"],
            "settings": a["settings"],''',
     '''    return {"id": a["id"], "name_ct": a["name_ct"], "wraps": a["wraps"], "rwrap": a["rwrap"], "pwrap": a.get("pwrap"),
            "settings": a["settings"],'''),
    ('''    if settings is None:
        return _err(400, "settings: stream/hold true or false, " + core.PART_SECONDS_TEXT[13:])
    now = int(time.time())''',
     '''    if settings is None:
        return _err(400, "settings: stream/hold true or false, " + core.PART_SECONDS_TEXT[13:])
    pwrap = _pwrap_ok(j.get("pwrap"))
    if j.get("pwrap") is not None and not pwrap:
        return _err(400, "pwrap: the owner-PIN wrap {salt, box}")
    now = int(time.time())'''),
    ('''        write_album({"v": 1, "id": aid, "by": me, "created_at": now, "name_ct": j["name_ct"], "wraps": wraps,
                     "rwrap": j["rwrap"], "settings": settings, "items": [], "grants": []})''',
     '''        write_album({"v": 1, "id": aid, "by": me, "created_at": now, "name_ct": j["name_ct"], "wraps": wraps,
                     "rwrap": j["rwrap"], "settings": settings, "items": [], "grants": [],
                     **({"pwrap": pwrap} if pwrap else {})})'''),
])
sub("managed.py", [
    ('''    return {"id": a["id"], "name": a["name"], "wraps": a["wraps"], "rwrap": a["rwrap"], "created_at": a["created_at"],''',
     '''    return {"id": a["id"], "name": a["name"], "wraps": a["wraps"], "rwrap": a["rwrap"], "pwrap": a.get("pwrap"),
            "created_at": a["created_at"],'''),
    ('''    if not album._b64d(j.get("rwrap"), album.WRAP_LEN):
        return album._err(400, "rwrap: the recovery wrap (60 bytes)")
    with album._alock:''',
     '''    if not album._b64d(j.get("rwrap"), album.WRAP_LEN):
        return album._err(400, "rwrap: the recovery wrap (60 bytes)")
    pwrap = album._pwrap_ok(j.get("pwrap"))
    if j.get("pwrap") is not None and not pwrap:
        return album._err(400, "pwrap: the owner-PIN wrap {salt, box}")
    with album._alock:'''),
    ('''                           "items": [], "grants": []})''',
     '''                           "items": [], "grants": [], **({"pwrap": pwrap} if pwrap else {})})'''),
])

POPUP = '''function keyring(request) {
  return new Promise((resolve, reject) => {
    if (!/^https?:\\/\\//.test(KEYRING)) return reject(new Error("The device keyring isn't set up."));
    const w = window.open(KEYRING + "/keyring", "abyss-keyring", "popup,width=480,height=640");
    if (!w) return reject(new Error("The browser blocked the keyring window. Allow pop-ups for this page."));
    let sent = false, done = false;
    const finish = (fn, v) => { if (done) return; done = true; removeEventListener("message", on); clearInterval(t);
      try { w.close(); } catch (e) {} fn(v); };
    const on = e => {
      if (e.origin !== KEYRING || e.source !== w || !e.data || typeof e.data !== "object") return;
      const d = e.data;
      if (d.type === "keyring-ready" && !sent) { sent = true; w.postMessage(request, KEYRING); }
      else if (d.type === "keyring-error") finish(reject, new Error(d.why || "The keyring said no."));
      else if (d.type === "keyring-wrapped" || d.type === "keyring-keys") finish(resolve, d);
    };
    addEventListener("message", on);
    const t = setInterval(() => { if (w.closed) finish(reject, new Error("The keyring window was closed.")); }, 500);
  });
}
async function wrapToDevices(%(v)s, key) {
  const d = await keyring({type: "keyring-wrap", id: "abyss-album/" + %(v)s, key: key.slice()});
  if (!Array.isArray(d.wraps) || !d.wraps.length) throw new Error("No device of yours could be used.");
  return d.wraps;
}'''


def keys_block(kind):
    """The shared page glue: this browser's store, the PIN rows and card (ownerpin.js). kind: album | item."""
    lst, cur, noun, draw, reload_ = (("S.albums", "S.cur", "album", "drawAlbum", "loadList") if kind == "album"
                                     else ("S.items", "S.cur", "item", "drawItem", "loadList"))
    return '''// ---------- keys without the keyring (owner PIN, 2026-11-24; static/ownerpin.js). A key opens from this browser's own
// store, from the owner PIN (when set and typed on this page), or from the recovery code. No popup anywhere.
const OP = globalThis.OwnerPin;
async function keep(id, key) {          // a key this page made or opened by recovery code: this browser keeps it
  S.keys.set(id, key); await OP.local.save(id, key);
  const r = %(lst)s.find(x => x.id === id) || (%(cur)s && %(cur)s.id === id ? %(cur)s : null);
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
const pinCard = OP.card("%(noun)s", () => S.keys, async () => { await %(reload_)s(); if (%(cur)s) await %(draw)s(); });
const pinRow = OP.unlockRow("pinUnlock", async () => { await %(reload_)s(); await OP.migrate(S.keys); await %(reload_)s(); });
const pinRow2 = OP.unlockRow("pinUnlock2", async () => { await openKnown([%(cur)s]); await OP.migrate(S.keys); await %(draw)s(); });
const pinBtn = Object.assign(document.createElement("button"), {type: "button", className: "ghost", id: "pinOpen", textContent: "Owner PIN"});
pinBtn.onclick = () => pinCard.show(true);
$("unlock").classList.add("hidden"); $("unlock").after(pinRow, pinBtn);
$("lockbar").after(pinCard);
$("unlockOne").classList.add("hidden"); $("unlockOne").after(pinRow2);
$("relock").classList.add("hidden");
$("lockedBox").querySelector("p.dim").textContent = "Open it with your owner PIN, or type its recovery code.";
$("recover").querySelector("p.dim").textContent = "It opens this %(noun)s on a device that has no PIN for it. "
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
}''' % {"lst": lst, "cur": cur, "noun": noun, "draw": draw, "reload_": reload_}


# ------------------------------------------------------------------ album.js
sub("static/album.js", [
    ('''//   * the Novashare keyring page (another origin, Jason's device keys are non-extractable there): a popup opened on a
//     click; this page talks to it by postMessage, only with that origin and only with the window it opened;''',
     '''//   * this browser's own key store or the optional owner PIN (static/ownerpin.js, 2026-11-24; the Novashare
//     keyring popup that was here had no window.opener on Android, so Jason could not make or unlock albums);'''),
    ('''// ---------- the Novashare keyring (a popup on the Novashare origin; postMessage only with it)
// Messages: it says {type:"keyring-ready", device, devices}; we send {type:"keyring-wrap", id, key} or
// {type:"keyring-unwrap", jobs:[{id, wraps}]}; it answers {type:"keyring-wrapped", id, wraps} / {type:"keyring-keys",
// keys:[{id, key|null}]} / {type:"keyring-error", why}. The key bytes cross by structured clone and are zeroed after.
''' + POPUP % {"v": "aid"}, keys_block("album")),
    ('''    const j = await api("/api/album/list");
    S.albums = j.albums;''',
     '''    const j = await api("/api/album/list");
    S.albums = j.albums;
    await openKnown(S.albums);'''),
    ('''  $("lockText").textContent = !S.albums.length ? "Albums are locked to your Novashare devices and a recovery code."
    : locked ? locked + (locked === 1 ? " album is" : " albums are") + " locked. Unlock with this device to read names and edit."
    : "Unlocked on this page. Closing the page locks them again.";
  $("unlock").classList.toggle("hidden", !locked);''',
     '''  $("lockText").textContent = !S.albums.length ? "Each album opens on this browser, with your owner PIN if you set one, and with its recovery code."
    : locked ? locked + (locked === 1 ? " album is" : " albums are") + " locked here. " + (S.pinSet ? "Type your owner PIN, or open one and use its recovery code."
      : "Open one and use its recovery code, or set an owner PIN on the browser that holds them.")
    : "Open on this page.";
  pinRows(locked).then(() => { if (locked && S.pinSet) $("lockText").textContent = locked + (locked === 1 ? " album is" : " albums are")
    + " locked here. Type your owner PIN, or open one and use its recovery code."; });'''),
    ('''async function unlockAll(msgId) {
  const jobs = S.albums.filter(a => !S.keys.has(a.id) && a.wraps.length).map(a => ({id: "abyss-album/" + a.id, wraps: a.wraps}));
  if (!jobs.length) return say(msgId, "No album is locked to a device. Use its recovery code.", true);
  say(msgId, "Opening your keyring...");
  try {
    const d = await keyring({type: "keyring-unwrap", jobs});
    let n = 0;
    for (const x of d.keys || []) {
      const aid = String(x.id || "").replace(/^abyss-album\\//, "");
      if (x.key && x.key.byteLength === 32) { S.keys.set(aid, new Uint8Array(x.key)); n++; }
    }
    for (const a of S.albums) await decName(a);
    drawList();
    say(msgId, n ? "Unlocked " + n + "." : "This device has no key for these albums. Use the recovery code, then lock them to this device.", !n);
  } catch (e) { say(msgId, e.message, true); }
}
$("unlock").onclick = () => unlockAll("lockMsg");''', ''),
    ('''    let wraps = [];
    say("newMsg", "Locking it to your devices...");
    try { wraps = await wrapToDevices(aid, key); }
    catch (e) {
      if (!confirm(e.message + "\\n\\nCreate it with the recovery code only? You can lock it to your devices later.")) throw e;
    }
    const body = {id: aid, name_ct: b64u(await seal(key, enc.encode(name), AAD.name(aid))), wraps,''',
     '''    const wraps = [], pwrap = await OP.wrap(aid, key);     // a PIN wrap only when the PIN is open on this page
    const body = {id: aid, name_ct: b64u(await seal(key, enc.encode(name), AAD.name(aid))), wraps, pwrap,'''),
    ('''    await api("/api/album/new", {method: "POST", json: body});
    S.keys.set(aid, key);''',
     '''    await api("/api/album/new", {method: "POST", json: body});
    S.keys.set(aid, key); await OP.local.save(aid, key);'''),
    ('''  $("recDone").onclick = () => { $("recCode").textContent = ""; $("recover").classList.add("hidden"); openAlbum(aid); };''',
     '''  $("recDone").onclick = () => { $("recCode").textContent = ""; $("recover").classList.add("hidden"); openAlbum(aid); pinCard.show(false); };'''),
    ('''async function drawAlbum() {
  const a = S.cur, key = S.keys.get(a.id);''',
     '''async function drawAlbum() {
  if (S.cur && !S.keys.has(S.cur.id)) await openKnown([S.cur]);
  await pinRows(false);
  const a = S.cur, key = S.keys.get(a.id);'''),
    ('''  $("keysText").textContent = "Locked to " + a.wraps.length + (a.wraps.length === 1 ? " device" : " devices")
    + " and the recovery code. Lock again after you add or remove a device in Novashare.";''',
     '''  $("keysText").textContent = keysLine(a);'''),
    ('''$("unlockOne").onclick = async () => {
  if (!S.cur.wraps.length) return say("lockedMsg", "This album isn't locked to a device. Use its recovery code.", true);
  S.albums = S.albums.length ? S.albums : [S.cur];
  if (!S.albums.some(a => a.id === S.cur.id)) S.albums.push(S.cur);
  await unlockAll("lockedMsg"); if (S.keys.has(S.cur.id)) drawAlbum();
};''', ''),
    ('''    S.keys.set(S.cur.id, k); $("recIn").value = ""; say("lockedMsg", ""); drawAlbum();''',
     '''    await keep(S.cur.id, k); $("recIn").value = ""; say("lockedMsg", ""); drawAlbum();'''),
    ('''$("relock").onclick = async () => {
  try { const wraps = await wrapToDevices(S.cur.id, S.keys.get(S.cur.id));
    await api("/api/album/" + S.cur.id + "/wraps", {method: "POST", json: {wraps}}); S.cur.wraps = wraps;
    say("keysMsg", "Locked to " + wraps.length + (wraps.length === 1 ? " device." : " devices.")); drawAlbum(); }
  catch (e) { say("keysMsg", e.message, true); }
};''', ''),
    ('''  try { await api("/api/album/" + S.cur.id, {method: "DELETE"}); S.keys.delete(S.cur.id); $("back").onclick(); }''',
     '''  try { await api("/api/album/" + S.cur.id, {method: "DELETE"}); S.keys.delete(S.cur.id); OP.local.drop(S.cur.id); $("back").onclick(); }'''),
    ('''(async () => {
  await loadList();
  const q = new URLSearchParams(location.search);''',
     '''(async () => {
  await loadList();
  pinCard.show(false).catch(() => {});
  const q = new URLSearchParams(location.search);'''),
])

# ------------------------------------------------------------------ shares.js
sub("static/shares.js", [
    ('''// memory; it comes from the Novashare keyring popup (Jason's devices, as for albums) or the item's recovery code.''',
     '''// memory; it comes from this browser's own key store, the optional owner PIN (static/ownerpin.js, 2026-11-24; the
// Novashare keyring popup that was here had no window.opener on Android) or the item's recovery code.'''),
    ('''// ---------- the Novashare keyring popup (same protocol as album.js; ids "abyss-album/<id>")
''' + POPUP % {"v": "mid"}, keys_block("item")),
    ('''async function loadList() {
  try { S.items = (await api("/api/managed/list")).items; drawList(); } catch (e) { say("homeMsg", e.message, true); }
}''',
     '''async function loadList() {
  try { S.items = (await api("/api/managed/list")).items; await openKnown(S.items); drawList(); } catch (e) { say("homeMsg", e.message, true); }
}'''),
    ('''  $("lockText").textContent = !S.items.length ? "Items are locked to your Novashare devices and a recovery code."
    : locked ? locked + (locked === 1 ? " item is" : " items are") + " locked. Unlock with this device to add versions and links."
    : "Unlocked on this page. Closing the page locks them again.";
  $("unlock").classList.toggle("hidden", !locked);''',
     '''  $("lockText").textContent = !S.items.length ? "Each item opens on this browser, with your owner PIN if you set one, and with its recovery code."
    : locked ? locked + (locked === 1 ? " item is" : " items are") + " locked here. Open one and use its recovery code, or set an owner PIN on the browser that holds them."
    : "Open on this page.";
  pinRows(locked).then(() => { if (locked && S.pinSet) $("lockText").textContent = locked + (locked === 1 ? " item is" : " items are")
    + " locked here. Type your owner PIN, or open one and use its recovery code."; });'''),
    ('''async function unlockAll(msgId) {
  const jobs = S.items.filter(m => !S.keys.has(m.id) && m.wraps.length).map(m => ({id: "abyss-album/" + m.id, wraps: m.wraps}));
  if (!jobs.length) return say(msgId, "No item is locked to a device. Use its recovery code.", true);
  say(msgId, "Opening your keyring...");
  try {
    const d = await keyring({type: "keyring-unwrap", jobs});
    let n = 0;
    for (const x of d.keys || []) {
      const mid = String(x.id || "").replace(/^abyss-album\\//, "");
      if (x.key && x.key.byteLength === 32) { S.keys.set(mid, new Uint8Array(x.key)); n++; }
    }
    drawList();
    say(msgId, n ? "Unlocked " + n + "." : "This device has no key for these items. Use the recovery code.", !n);
  } catch (e) { say(msgId, e.message, true); }
}
$("unlock").onclick = () => unlockAll("lockMsg");''', ''),
    ('''    let wraps = [];
    say("newMsg", "Locking it to your devices...");
    try { wraps = await wrapToDevices(mid, key); }
    catch (e) { if (!confirm(e.message + "\\n\\nCreate it with the recovery code only? You can lock it to your devices later.")) throw e; }
    await api("/api/managed/new", {method: "POST", json: {id: mid, name, wraps, rwrap: b64u(await seal(await recKek(code), key, AAD.rec(mid)))}});
    S.keys.set(mid, key);''',
     '''    const wraps = [], pwrap = await OP.wrap(mid, key);     // a PIN wrap only when the PIN is open on this page
    await api("/api/managed/new", {method: "POST", json: {id: mid, name, wraps, pwrap, rwrap: b64u(await seal(await recKek(code), key, AAD.rec(mid)))}});
    S.keys.set(mid, key); await OP.local.save(mid, key);'''),
    ('''    $("recDone").onclick = () => { $("recCode").textContent = ""; $("recover").classList.add("hidden"); openItem(mid); };''',
     '''    $("recDone").onclick = () => { $("recCode").textContent = ""; $("recover").classList.add("hidden"); openItem(mid); pinCard.show(false); };'''),
    ('''function drawItem() {
  const m = S.cur, key = S.keys.get(m.id);''',
     '''async function drawItem() {
  if (S.cur && !S.keys.has(S.cur.id)) await openKnown([S.cur]);
  await pinRows(false);
  const m = S.cur, key = S.keys.get(m.id);'''),
    ('''  $("keysText").textContent = "Locked to " + m.wraps.length + (m.wraps.length === 1 ? " device" : " devices") + " and the recovery code.";''',
     '''  $("keysText").textContent = keysLine(m);'''),
    ('''$("unlockOne").onclick = async () => { await unlockAll("lockedMsg"); if (S.keys.has(S.cur.id)) drawItem(); };''', ''),
    ('''    S.keys.set(S.cur.id, k); $("recIn").value = ""; say("lockedMsg", ""); drawItem(); }''',
     '''    await keep(S.cur.id, k); $("recIn").value = ""; say("lockedMsg", ""); drawItem(); }'''),
    ('''$("relock").onclick = async () => {
  try { const wraps = await wrapToDevices(S.cur.id, S.keys.get(S.cur.id));
    await api("/api/managed/" + S.cur.id + "/wraps", {method: "POST", json: {wraps}}); await refresh();
    say("keysMsg", "Locked to " + wraps.length + (wraps.length === 1 ? " device." : " devices.")); drawItem(); }
  catch (e) { say("keysMsg", e.message, true); }
};''', ''),
    ('''  try { await api("/api/managed/" + S.cur.id, {method: "DELETE"}); S.keys.delete(S.cur.id); $("back").onclick(); }''',
     '''  try { await api("/api/managed/" + S.cur.id, {method: "DELETE"}); S.keys.delete(S.cur.id); OP.local.drop(S.cur.id); $("back").onclick(); }'''),
    ('''(async () => {
  await loadList();
  const h = location.hash.slice(1);''',
     '''(async () => {
  await loadList();
  pinCard.show(false).catch(() => {});
  const h = location.hash.slice(1);'''),
])
print("patched", D)

exec(open(HERE / "patch_new.py", encoding="utf-8").read())
