"""12-17: after All filed, 'Pick a person' opens /relay/share with the sent file in the picker."""
import os, sys, time
from playwright.sync_api import sync_playwright
BASE = "http://localhost:18110/"
SEED = """async () => { const f = new File([new Uint8Array(4096).fill(66)], 'offer-me.txt', {type: 'text/plain'});
  const d = await new Promise((ok, no) => { const r = indexedDB.open('atomic-share', 1);
    r.onupgradeneeded = () => r.result.createObjectStore('pending', {keyPath: 'key'}); r.onsuccess = () => ok(r.result); r.onerror = no; });
  await new Promise((ok, no) => { const t = d.transaction('pending', 'readwrite');
    t.objectStore('pending').put({key: 'off', created: Date.now(), title: '', text: '', url: '', files: [{name: f.name, type: f.type, size: f.size, blob: f}]});
    t.oncomplete = ok; t.onerror = no; }); }"""
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(viewport={"width": 412, "height": 900},
        extra_http_headers={"x-auth-level": "full", "x-auth-email": os.environ.get("TEST_EMAIL", "qtest@example.invalid")})
    pg = ctx.new_page(); pg.goto(BASE + "healthz"); pg.evaluate(SEED); pg.goto(BASE + "sending?k=off")
    for _ in range(120):
        if pg.locator("#offer:not([hidden])").count(): break
        time.sleep(0.5)
    pg.locator("#offeryes").click(); time.sleep(3)
    url = pg.url; body = pg.locator("body").inner_text()
    print("on picker:", "/relay/share" in url); print("has file:", "offer-me.txt" in body)
    pg.screenshot(path=sys.argv[1]); b.close()
    sys.exit(0 if "/relay/share" in url and "offer-me.txt" in body else 1)
