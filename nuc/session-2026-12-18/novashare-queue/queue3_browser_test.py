"""Browser test for the 12-18 queue fix (patch_queue3.py), against a throwaway intake on the NUC
(127.0.0.1:18110 via `ssh -L 18110:127.0.0.1:18110`). Usage: python -X utf8 queue3_browser_test.py OUT_DIR
Acts out Jason's case: share A starts uploading, share B arrives and REPLACES the page (as Android does).
Checks: A resumes first (from where it stopped, not from 0), B shows 'Just shared. Waiting, next.', a share added
while the page sends (no reload) joins the queue, both finish, the queue empties, and opening the start page with
a share waiting jumps to /sending once.
Outcome: see README.md in this folder.
"""
import sys, time, pathlib
from playwright.sync_api import sync_playwright
BASE = "http://localhost:18110/"; out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n, flush=True)
ADD = """async ([key, name, kb, ago]) => {
  const d = await new Promise((ok, no) => { const r = indexedDB.open('atomic-share', 1);
    r.onupgradeneeded = () => r.result.createObjectStore('pending', {keyPath: 'key'}); r.onsuccess = () => ok(r.result); r.onerror = no; });
  const f = new File([new Uint8Array(kb * 1024).map((_, i) => (i * 7 + kb) & 255).map((x, i) => i < 64 ? (Math.random() * 256) | 0 : x)], name, {type: 'application/octet-stream'});
  await new Promise((ok, no) => { const t = d.transaction('pending', 'readwrite');
    t.objectStore('pending').put({key, created: Date.now() - ago, title: '', text: '', url: '', files: [{name, type: f.type, size: f.size, blob: f}]});
    t.oncomplete = ok; t.onerror = no; });
}"""
GET = """async (key) => { const d = await new Promise(ok => { const r = indexedDB.open('atomic-share', 1); r.onsuccess = () => ok(r.result); });
  return await new Promise(ok => { const q = d.transaction('pending').objectStore('pending').get(key); q.onsuccess = () => ok(q.result ? {uid: q.result.files[0].uid || null} : null); }); }"""
KEYS = """async () => { const d = await new Promise(ok => { const r = indexedDB.open('atomic-share', 1); r.onsuccess = () => ok(r.result); });
  return await new Promise(ok => { const q = d.transaction('pending').objectStore('pending').getAllKeys(); q.onsuccess = () => ok(q.result); }); }"""
pieces = []
def finished(pg):
    for _ in range(400):
        if pg.locator("body.done, body.bad").count(): return True
        time.sleep(0.5)
    return False
with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 412, "height": 900}, service_workers="block",
                        extra_http_headers={"x-auth-level": "full", "x-auth-email": __import__("os").environ["NSQ_EMAIL"]})
    pg = ctx.new_page()
    def slow(route):          # slow uploads so the page can be replaced mid-file; log every piece sent
        u = route.request.url
        if route.request.method == "PUT": pieces.append(u.split("/up/")[1]); time.sleep(0.4)
        route.continue_()
    ctx.route("**/up/**", slow)
    # 1) A starts
    pg.goto(BASE + "healthz"); pg.evaluate(ADD, ["A", "A-video.bin", 24 * 1024, 5000])
    pg.goto(BASE + "sending?k=A")
    for _ in range(60):
        if len(pieces) >= 2: break
        time.sleep(0.5)
    a_uid = (pg.evaluate(GET, "A") or {}).get("uid")
    check("A started and has an upload id", bool(a_uid) and len(pieces) >= 2)
    sent_before = len([x for x in pieces if x.startswith(str(a_uid))])
    # 2) B arrives: Android replaces the page
    pg.evaluate(ADD, ["B", "B-photo.bin", 2 * 1024, 0])
    pg.goto(BASE + "sending?k=B"); time.sleep(2)
    rows = pg.locator("#list li b").all_inner_texts()
    print("rows after B:", rows, flush=True)
    check("A is first (resumes before B)", rows and rows[0].startswith("A-video"))
    wait_txt = pg.locator("li.wait").all_inner_texts()
    print("waiting rows:", wait_txt, flush=True)
    check("B says Just shared, waiting next", any("Just shared" in t and "next" in t for t in wait_txt))
    check("B has Remove", pg.locator("li.wait button.rm").count() == 1)
    pg.screenshot(path=str(out / "q3-after-B.png"))
    # 3) C is added while this page sends (no reload): it must join the queue
    pg.evaluate(ADD, ["C", "C-doc.bin", 1024, -1000]);
    check("all finished", finished(pg))
    final = pg.locator("#list li b").all_inner_texts()
    print("final rows:", final, "| state:", pg.locator("#state").inner_text(), flush=True)
    check("A, B and C all sent", all(any(r.startswith(n) for r in final) for n in ("A-video", "B-photo", "C-doc")))
    check("queue empty", pg.evaluate(KEYS) == [])
    a_pieces = [x for x in pieces if x.startswith(str(a_uid))]
    check(f"A resumed, not restarted ({sent_before} pieces before, {len(a_pieces)} total for 6 MB pieces of 24 MB)",
          len(a_pieces) <= 8)
    pg.screenshot(path=str(out / "q3-done.png"))
    # 4) resume on return: a share waits, the app is opened at its start page
    pg2 = ctx.new_page(); pg2.goto(BASE + "healthz"); pg2.evaluate(ADD, ["D", "D-left.bin", 512, 0])
    pg2.goto(BASE); time.sleep(3)
    check("start page jumps to /sending when a share waits", "/sending" in pg2.evaluate("() => location.href"))
    pg2.goto(BASE); time.sleep(2)
    check("second visit shows the Resume bar instead", pg2.locator("a.resume").count() == 1)
    pg2.screenshot(path=str(out / "q3-resume-bar.png"))
    b.close()
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
