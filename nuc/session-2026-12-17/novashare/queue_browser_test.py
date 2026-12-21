"""Browser test for the 12-17 share-queue fix, against a throwaway intake on the NUC (127.0.0.1:18110, ssh tunnel).
Seeds the phone queue with 2 old shares + 1 new, opens /sending?k=<new>, and checks: the new share is sent FIRST,
the old ones show 'Waiting' + Remove, Remove drops one from the phone, Done is hidden while sending."""
import sys, time, pathlib
from playwright.sync_api import sync_playwright
BASE = "http://localhost:18110/"; out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
SEED = """async () => {
  const mk = (n, kb) => new File([new Uint8Array(kb * 1024).fill(65)], n, {type: 'text/plain'});
  const d = await new Promise((ok, no) => { const r = indexedDB.open('atomic-share', 1);
    r.onupgradeneeded = () => r.result.createObjectStore('pending', {keyPath: 'key'}); r.onsuccess = () => ok(r.result); r.onerror = no; });
  const now = Date.now();
  const recs = [
    {key: 'old-1', created: now - 9000, title: '', text: '', url: '', files: [{name: 'old-video.txt', type: 'text/plain', size: 3072*1024, blob: mk('old-video.txt', 3072)}]},
    {key: 'old-2', created: now - 5000, title: '', text: '', url: '', files: [{name: 'old-two.txt', type: 'text/plain', size: 1024*1024, blob: mk('old-two.txt', 1024)}]},
    {key: 'new-1', created: now, title: '', text: '', url: '', files: [{name: 'NEW-share.txt', type: 'text/plain', size: 2048*1024, blob: mk('NEW-share.txt', 2048)}]}];
  await new Promise((ok, no) => { const t = d.transaction('pending', 'readwrite'); for (const x of recs) t.objectStore('pending').put(x); t.oncomplete = ok; t.onerror = no; });
}"""
KEYS = """async () => { const d = await new Promise(ok => { const r = indexedDB.open('atomic-share', 1); r.onsuccess = () => ok(r.result); });
  return await new Promise(ok => { const q = d.transaction('pending').objectStore('pending').getAllKeys(); q.onsuccess = () => ok(q.result); }); }"""
with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 412, "height": 900}, device_scale_factor=1,
                        extra_http_headers={"x-auth-level": "full", "x-auth-email": "qtest@example.invalid"})
    pg = ctx.new_page()
    def slow(route):          # make uploads slow so the waiting rows are on screen long enough to test
        time.sleep(0.6); route.continue_()
    pg.route("**/up/**", slow)
    pg.goto(BASE + "healthz"); pg.evaluate(SEED)
    pg.goto(BASE + "sending?k=new-1")
    pg.wait_for_selector("#list li", timeout=15000); time.sleep(1.5)
    items = pg.locator("#list li b").all_inner_texts()
    print("rows:", items)
    check("new share is first", items and items[0].startswith("NEW-share"))
    check("old shares wait with Remove", pg.locator("button.rm").count() == 2)
    check("title counts 3 shares", "3 shares" in pg.locator("#title").inner_text())
    check("Done hidden while sending", not pg.locator("a.done").is_visible())
    check("keep-open note shown", pg.locator("#keep").is_visible())
    check("Stop button shown", pg.locator("#stop").is_visible())
    pg.screenshot(path=str(out / "queue-sending.png"))
    pg.locator("li", has_text="old-two.txt").locator("button.rm").click(); time.sleep(0.8)
    check("Remove drops the row", pg.locator("li", has_text="old-two.txt").count() == 0)
    check("Remove drops it from the phone", "old-2" not in pg.evaluate(KEYS))
    check("title now 2 shares", "2 shares" in pg.locator("#title").inner_text())
    for _ in range(240):      # page CSP forbids eval, so poll the body class from here
        if pg.locator("body.done, body.bad").count(): break
        time.sleep(0.5)
    order = pg.locator("#list li b").all_inner_texts()
    print("final rows:", order, "| state:", pg.locator("#state").inner_text())
    check("queue empty at the end", pg.evaluate(KEYS) == [])
    check("Done visible at the end", pg.locator("a.done").is_visible())
    pg.screenshot(path=str(out / "queue-done.png"))
    b.close()
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
