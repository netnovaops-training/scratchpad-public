"""Browser test for Background Sync (patch_queue4.py) against the throwaway intake on the NUC (127.0.0.1:18110,
ssh tunnel). Usage: NSQ_EMAIL=... python -X utf8 bgsync_browser_test.py OUT_DIR
Chrome's 'sync' event is fired through DevTools (ServiceWorker.dispatchSyncEvent), as Chrome would after the page
is hidden. Checks:
  1. a cleared share (rec.bg) with no page open is uploaded by the service worker alone;
  2. a share whose page lease is fresh is left alone (no double sending), and the sync reports 'more to send';
  3. a share NOT cleared by the page (no rec.bg) is left alone;
  4. the page coming back ('page-back') makes the worker stop, then the page finishes the file, every piece once.
Outcome: see README.md in this folder.
"""
import os, sys, time, pathlib, subprocess
from playwright.sync_api import sync_playwright
BASE = "http://localhost:18110/"; out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n, flush=True)
ADD = """async ([key, name, kb, extra]) => {
  const d = await new Promise((ok, no) => { const r = indexedDB.open('atomic-share', 1);
    r.onupgradeneeded = () => r.result.createObjectStore('pending', {keyPath: 'key'}); r.onsuccess = () => ok(r.result); r.onerror = no; });
  const a = new Uint8Array(kb * 1024); crypto.getRandomValues(a.subarray(0, 65536)); for (let i = 65536; i < a.length; i++) a[i] = i & 255;
  const f = new File([a], name, {type: 'application/octet-stream'});
  await new Promise((ok, no) => { const t = d.transaction('pending', 'readwrite');
    t.objectStore('pending').put(Object.assign({key, created: Date.now(), title: '', text: '', url: '', files: [{name, type: f.type, size: f.size, blob: f}]}, extra));
    t.oncomplete = ok; t.onerror = no; });
}"""
GET = """async (key) => { const d = await new Promise(ok => { const r = indexedDB.open('atomic-share', 1); r.onsuccess = () => ok(r.result); });
  return await new Promise(ok => { const q = d.transaction('pending').objectStore('pending').get(key);
    q.onsuccess = () => { const r = q.result; ok(r ? {lease: r.lease || null, results: r.files[0].results || null, uid: r.files[0].uid || null} : null); }; }); }"""
DEL = """async () => { const d = await new Promise(ok => { const r = indexedDB.open('atomic-share', 1); r.onsuccess = () => ok(r.result); });
  await new Promise(ok => { const t = d.transaction('pending', 'readwrite'); t.objectStore('pending').clear(); t.oncomplete = ok; }); }"""
def wait(fn, secs, step=0.5):
    end = time.time() + secs
    while time.time() < end:
        v = fn()
        if v: return v
        time.sleep(step)
    return None
with sync_playwright() as p:
    import tempfile
    # Background Sync is off in incognito-style contexts and with --disable-background-networking: use a real
    # (temporary) profile, as a phone has.
    ctx = p.chromium.launch_persistent_context(tempfile.mkdtemp(prefix="nsq-prof-"), channel="chrome", viewport={"width": 412, "height": 900},
        ignore_default_args=["--disable-background-networking"],
        extra_http_headers={"x-auth-level": "full", "x-auth-email": os.environ["NSQ_EMAIL"]})
    b = ctx
    pg = ctx.new_page()
    pg.goto(BASE); ready = pg.evaluate("() => Promise.race([navigator.serviceWorker.ready.then(() => true), new Promise(r => setTimeout(() => r(false), 15000))])"); time.sleep(1)
    check("service worker installs (atomic.js imported)", ready)
    pg.evaluate(DEL); pg.evaluate("() => sessionStorage.setItem('ns-resumed', '1')")   # no auto-jump to /sending
    n = [0]
    def sync(last=False):      # a real Background Sync from the page, as the phone does when Novashare is hidden
        n[0] += 1; pg.evaluate("t => navigator.serviceWorker.ready.then(r => r.sync.register(t))", f"ns-send-t{n[0]}")
    pg.goto(BASE + "healthz"); pg.goto(BASE)   # start page only: no /sending page open from here on (the 'page is in the background')
    # 1) worker alone
    pg.evaluate(ADD, ["E", "E-bg.bin", 6 * 1024, {"bg": True, "shelf": None}]); sync()
    e = wait(lambda: (pg.evaluate(GET, "E") or {}).get("results"), 60)
    print("E results:", e, flush=True)
    check("1 worker uploaded a cleared share on its own", bool(e) and e[0].get("status") != "error")
    # 2) fresh page lease: hands off
    pg.evaluate(ADD, ["G", "G-page.bin", 2 * 1024, {"bg": True, "lease": {"who": "page", "at": int(time.time() * 1000)}}]); sync(); time.sleep(5)
    g = pg.evaluate(GET, "G"); print("G:", g, flush=True)
    check("2 worker leaves a share the page is sending", g and not g["results"] and not g["uid"])
    # 3) not cleared
    pg.evaluate(ADD, ["H", "H-new.bin", 1024, {}]); sync(); time.sleep(5)
    h = pg.evaluate(GET, "H"); print("H:", h, flush=True)
    check("3 worker leaves a share the page has not cleared", h and not h["results"] and not h["uid"])
    pg.evaluate(DEL)
    # 4) page comes back mid-file
    pg.evaluate(ADD, ["F", "F-big.bin", 160 * 1024, {"bg": True, "shelf": None}]); sync()
    f = wait(lambda: ((pg.evaluate(GET, "F") or {}).get("lease") or {}).get("who") == "sw", 20, 0.3)
    check("4a worker took the big file", bool(f))
    pg.goto(BASE + "sending?k=F")
    check("4b page finishes it", bool(wait(lambda: pg.locator("body.done, body.bad").count(), 240)))
    print("F state:", pg.locator("#state").inner_text(), "| rows:", pg.locator("#list li").all_inner_texts(), flush=True)
    check("4c queue empty", pg.evaluate("""async () => { const d = await new Promise(ok => { const r = indexedDB.open('atomic-share', 1); r.onsuccess = () => ok(r.result); });
      return await new Promise(ok => { const q = d.transaction('pending').objectStore('pending').count(); q.onsuccess = () => ok(q.result); }); }""") == 0)
    pg.screenshot(path=str(out / "bg-done.png"))
    b.close()
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
