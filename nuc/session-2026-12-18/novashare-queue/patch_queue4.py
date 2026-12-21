"""12-18 Novashare part 4: Background Sync (Jason: uploads keep going while in another app).
Run in ~/nuc-homelab/intake (sandbox copy first). Needs patch_queue3 applied. Asserts each anchor exists once.
Why not Background Fetch: Chrome accepts only requests without a body (Chrome blog), so it cannot upload.
How:
  * atomic.js: req() falls back to fetch() where XMLHttpRequest does not exist (service workers); Atomic.stop()
    aborts what is in flight. Same /up/* protocol, same pieces, same checksums.
  * sw.js: importScripts('/atomic.js'); on sync 'ns-send' it sends waiting files for up to BUDGET ms, one file at a
    time, only shares the page already cleared (rec.bg: duplicate check + video library asked), and only when the
    page's lease is stale (> FRESH ms: the page is frozen/closed). Work left -> the sync rejects, Chrome retries later
    (exponential back-off, its schedule); lastChance -> resolves. A 'page-back' message makes it stop at once.
  * /sending page: stamps rec.bg + rec.shelf, keeps a lease {who:'page', at} fresh while it sends, re-reads each share
    before sending (so files the worker finished are not sent again), waits while the worker holds a fresh lease,
    registers the sync when hidden, says 'page-back' when visible.
"""
import pathlib

def patch(path, pairs):
    p = pathlib.Path(path); s = p.read_text()
    for a, b in pairs:
        assert s.count(a) == 1, (path, a[:80], s.count(a))
        s = s.replace(a, b)
    p.write_text(s); print("patched", path)

patch("atomic_ui.py", [
 # --- engine: fetch fallback + stop ---------------------------------------------------------------------
 ("  function req(method, url, body, onProgress, headers) {\n    return new Promise((ok, no) => {\n",
  "  // 12-18 Background Sync: service workers have no XMLHttpRequest, so the same request goes through fetch()\n"
  "  // there (no upload progress; a piece that takes over 90 s is aborted and re-sent, like a stall).\n"
  "  const ctrls = new Set();\n"
  "  async function freq(method, url, body, headers) {\n"
  "    const c = new AbortController(); ctrls.add(c); const t = setTimeout(() => c.abort(), body instanceof Blob ? 90000 : 120000);\n"
  "    const h = Object.assign({}, headers || {}); if (body && !(body instanceof Blob)) h['Content-Type'] = 'application/json';\n"
  "    let r;\n"
  "    try { r = await fetch(url, {method, headers: h, credentials: 'same-origin', signal: c.signal,\n"
  "                              body: body instanceof Blob ? body : body ? JSON.stringify(body) : null}); }\n"
  "    catch { throw new Error('network'); } finally { clearTimeout(t); ctrls.delete(c); }\n"
  "    if (r.status === 401 || /\\/auth\\//.test(r.url)) throw new Signin();\n"
  "    if (r.status >= 500 && r.status !== 507) throw new Busy();\n"
  "    let j = null; try { j = JSON.parse(await r.text()); } catch { /* not JSON */ }\n"
  "    if (j === null && r.status < 500) throw new Signin();\n"
  "    return {status: r.status, json: j};\n"
  "  }\n"
  "  // stop(): a real stop (12-18 sandbox: without it the worker's send() took the aborts for a lost signal and kept\n"
  "  // retrying beside the page, so 21 of 40 pieces went twice). Every send loop checks 'halted'; go() clears it.\n"
  "  let halted = false;\n"
  "  function stop() { halted = true; for (const c of ctrls) c.abort(); for (const x of live) x.abort(); for (const w of [...wakers]) w(); }\n"
  "  function go() { halted = false; }\n"
  "  function req(method, url, body, onProgress, headers) {\n"
  "    if (typeof XMLHttpRequest === 'undefined') return freq(method, url, body, headers);\n"
  "    return new Promise((ok, no) => {\n"),
 ("  return {send, req, poke, pause, plain, bad, mb, left, sleep, Signin, Busy};",
  "  return {send, req, poke, pause, plain, bad, mb, left, sleep, stop, go, Signin, Busy};"),
 ("      while (todo.length && !broken) {\n", "      while (todo.length && !broken && !halted) {\n"),
 ("    await Promise.all(Array.from({length: WIDTH}, lane));\n",
  "    await Promise.all(Array.from({length: WIDTH}, lane));\n    if (halted) throw new Error('stopped');\n"),
 ("        while (off < f.blob.size) {\n", "        while (off < f.blob.size && !halted) {\n"),
 ("        ui.sorting(false);\n", "        if (halted) return null;   // never finish a half-sent file\n        ui.sorting(false);\n"),
 ("      } catch (e) {\n        if (e instanceof Signin)", "      } catch (e) {\n        if (halted) return null;   // 12-18: stopped on purpose (the page took over)\n        if (e instanceof Signin)"),
 # --- service worker: the sync sender -------------------------------------------------------------------
 ("self.addEventListener('fetch', e => {\n  const req = e.request, u = new URL(req.url);",
  "// 12-18 BACKGROUND SYNC (Jason: keep uploading while I am in another app). Chrome runs 'sync' for a capped time:\n"
  "// send for BUDGET ms, then reject if work is left so Chrome retries later. Only shares the page has cleared\n"
  "// (rec.bg) and whose page lease is stale. See patch_queue4.py.\n"
  "// Trusted Types are required on this origin (sw.js carries the site CSP): a plain importScripts('/atomic.js')\n"
  "// throws and the worker never installs (seen in the 12-18 sandbox). Policy allows only /atomic.js.\n"
  "importScripts(self.trustedTypes ? trustedTypes.createPolicy('novashare-sw-import', {createScriptURL: u => {\n"
  "  if (u !== '/atomic.js') throw new Error('blocked'); return u; }}).createScriptURL('/atomic.js') : '/atomic.js');\n"
  "const SEND_DB = 'atomic' + '-share', BUDGET = 150000, FRESH = 20000;\n"
  "function sendDb() { return new Promise((ok, no) => { const r = indexedDB.open(SEND_DB, 1);\n"
  "  r.onupgradeneeded = () => r.result.createObjectStore('pending', {keyPath: 'key'});\n"
  "  r.onsuccess = () => ok(r.result); r.onerror = () => no(r.error); }); }\n"
  "async function sendTx(mode, fn) { const d = await sendDb(); return new Promise((ok, no) => {\n"
  "  const t = d.transaction('pending', mode), q = fn(t.objectStore('pending')); let v;\n"
  "  if (q) q.onsuccess = () => { v = q.result; }; t.oncomplete = () => ok(v); t.onerror = () => no(t.error); }); }\n"
  "let yieldNow = false;\n"
  "if (self.BroadcastChannel) new BroadcastChannel('novashare-send').onmessage = e => { if (e.data === 'page-back') { yieldNow = true; Atomic.stop(); } };\n"
  "async function bgSend(last) {\n"
  "  yieldNow = false; const end = Date.now() + BUDGET; let left = false;\n"
  "  const recs = ((await sendTx('readonly', s => s.getAll())) || []).sort((a, b) => a.created - b.created);\n"
  "  for (const rec of recs) {\n"
  "    if (!rec.files || !rec.files.length || !rec.files.some(f => !f.results)) continue;\n"
  "    if (!rec.bg) { left = true; continue; }                       // the page has not cleared it yet\n"
  "    const l = rec.lease; if (l && l.who === 'page' && Date.now() - l.at < FRESH) { left = true; continue; }\n"
  "    for (const f of rec.files) {\n"
  "      if (f.results) continue;\n"
  "      if (yieldNow || Date.now() > end) { left = true; break; }\n"
  "      const save = () => { rec.lease = {who: 'sw', at: Date.now()}; return sendTx('readwrite', s => s.put(rec)); };\n"
  "      await save(); const beat = setInterval(() => save().catch(() => {}), 5000);\n"
  "      let tick; const halt = new Promise(r => { tick = setInterval(() => { if (yieldNow || Date.now() > end) r('stop'); }, 500); });\n"
  "      const ui = {save, sending() {}, progress() {}, sorting() {}, waiting() {}, busy() {}, signin() { yieldNow = true; }};\n"
  "      const vid = /^video\\//.test(String(f.type || (f.blob && f.blob.type) || ''));\n"
  "      Atomic.go(); const sending = Atomic.send(f, vid ? {hint: 'video', shelf: rec.shelf || null} : {}, ui);\n"
  "      const res = await Promise.race([sending, halt]);\n"
  "      clearInterval(beat); clearInterval(tick);\n"
  "      if (res === 'stop' || res === null) { Atomic.stop(); await sending.catch(() => null); }   // ended for real before handing back\n"
  "      rec.lease = null; await sendTx('readwrite', s => s.put(rec));\n"
  "      if (res === 'stop' || res === null) { left = true; break; }\n"
  "    }\n"
  "    if (yieldNow || Date.now() > end) { left = left || rec.files.some(f => !f.results); break; }\n"
  "  }\n"
  "  if (left && !last && !yieldNow) throw new Error('more to send');   // Chrome schedules the next burst\n"
  "}\n"
  "self.addEventListener('sync', e => { if (String(e.tag).startsWith('ns-send')) e.waitUntil(bgSend(e.lastChance)); });   // ns-send*: tests use their own tags\n"
  "self.addEventListener('fetch', e => {\n  const req = e.request, u = new URL(req.url);"),
 # --- page: claim, lease, stamp, hidden/visible ----------------------------------------------------------
 ("async function main() {\n",
  "// 12-18 Background Sync (patch_queue4.py): the page and the service worker never send the same share at once.\n"
  "const bcast = globalThis.BroadcastChannel ? new BroadcastChannel('novashare-send') : null;\n"
  "const getOne = key => tx('readonly', s => s.get(key));\n"
  "const own = rec => { rec.lease = {who: 'page', at: Date.now()}; return put(rec); };\n"
  "async function claim(key) {                 // fresh copy; waits while the worker holds a fresh lease\n"
  "  for (;;) {\n"
  "    let r = null; try { r = await getOne(key); } catch { return null; }\n"
  "    if (!r) return null;\n"
  "    const l = r.lease;\n"
  "    if (l && l.who === 'sw' && Date.now() - l.at < 20000) {\n"
  "      if (bcast) bcast.postMessage('page-back'); mode('wait'); say('Finishing in the background…'); await Atomic.sleep(1500); continue; }\n"
  "    await own(r); return r;\n"
  "  }\n"
  "}\n"
  "document.addEventListener('visibilitychange', () => {\n"
  "  if (document.visibilityState === 'visible') { if (bcast) bcast.postMessage('page-back'); return; }\n"
  "  if (working && navigator.serviceWorker) navigator.serviceWorker.ready\n"
  "    .then(r => r.sync && r.sync.register('ns-send')).catch(() => { /* no Background Sync here: page only */ });\n"
  "});\n"
  "async function main() {\n"),
 ("  if (recs.some(r => r.files.some(f => isVid(f) && !f.results))) shelf = await askLibrary();\n",
  "  if (recs.some(r => r.files.some(f => isVid(f) && !f.results))) shelf = await askLibrary();\n"
  "  for (const r of recs) { r.bg = true; r.shelf = shelf; try { await put(r); } catch { /* kept on the page only */ } }   // 12-18: cleared for the worker\n"),
 ("    for (const r of all) if (!seen.has(r.key)) { seen.add(r.key); recs.push(r);",
  "    for (const r of all) if (!seen.has(r.key)) { seen.add(r.key); r.bg = true; r.shelf = shelf; put(r).catch(() => {}); recs.push(r);"),
 ("    const rec = recs[i];\n    if (gone.has(rec.key)) continue;\n",
  "    if (gone.has(recs[i].key)) continue;\n"
  "    const rec = await claim(recs[i].key); if (!rec) continue;   // 12-18: fresh copy (the worker may have sent some)\n"
  "    recs[i] = rec;\n"),
 ("    save: () => put(rec),\n",
  "    save: () => own(rec),   // 12-18: every save renews the page's lease\n"),
])
s = pathlib.Path("atomic_ui.py").read_text()
a = "    cur = rec; if (stop) stop.hidden = false;\n"
assert s.count(a) == 1
s = s.replace(a, "    cur = rec; if (stop) stop.hidden = false;\n"
                 "    const beat = setInterval(() => { if (cur) own(cur).catch(() => {}); }, 5000);   // 12-18 lease\n")
a = "    await del(rec.key); cur = null; if (stop) stop.hidden = true; done_recs.push(rec);\n"
assert s.count(a) == 1
s = s.replace(a, "    clearInterval(beat);\n" + a)
pathlib.Path("atomic_ui.py").write_text(s); print("patched lease beat")
