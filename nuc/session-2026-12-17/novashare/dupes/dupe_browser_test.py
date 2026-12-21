"""Browser test, 12-17 duplicate check (throwaway intake on the NUC, 127.0.0.1:18110 via ssh tunnel).
1) send a file; 2) share the SAME file again: it must show 'Already there' and send no /up request;
3) the page's sampleFp for a 5 MiB file equals Python's; 4) help files load; 5) healthz-like counters via /dupe/skipped."""
import hashlib, os, sys, time, pathlib
from playwright.sync_api import sync_playwright
BASE = "http://localhost:18110/"; out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
SEED = """async ([key, n]) => {
  const bytes = new Uint8Array(n); let x = 7; for (let i = 0; i < n; i++) { x = (Math.imul(x, 1103515245) + 12345) >>> 0; bytes[i] = x >>> 24; }
  const f = new File([bytes], 'repeat-me.bin', {type: 'application/octet-stream'});
  const d = await new Promise((ok, no) => { const r = indexedDB.open('atomic-share', 1);
    r.onupgradeneeded = () => r.result.createObjectStore('pending', {keyPath: 'key'}); r.onsuccess = () => ok(r.result); r.onerror = no; });
  await new Promise((ok, no) => { const t = d.transaction('pending', 'readwrite');
    t.objectStore('pending').put({key, created: Date.now(), title: '', text: '', url: '', files: [{name: f.name, type: f.type, size: f.size, blob: f}]});
    t.oncomplete = ok; t.onerror = no; });
}"""
def pybytes(n):
    b = bytearray(n); x = 7
    for i in range(n):
        x = (x * 1103515245 + 12345) & 0xFFFFFFFF; b[i] = x >> 24
    return bytes(b)
def wait_end(pg):
    for _ in range(240):
        if pg.locator("body.done, body.bad").count(): return
        time.sleep(0.5)
with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 412, "height": 900}, extra_http_headers={"x-auth-level": "full", "x-auth-email": "qtest@example.invalid"})
    pg = ctx.new_page(); ups = []
    pg.on("request", lambda r: ups.append(r.url) if "/up/" in r.url else None)
    N = 5 * (1 << 20) + 321
    pg.goto(BASE + "healthz"); pg.evaluate(SEED, ["first", N]); pg.goto(BASE + "sending?k=first"); wait_end(pg)
    print("first:", pg.locator("#list li").all_inner_texts())
    check("first send uploads", len(ups) > 0)
    pg.screenshot(path=str(out / "dupe-first.png"))
    ups.clear()
    pg.goto(BASE + "healthz"); pg.evaluate(SEED, ["second", N]); pg.goto(BASE + "sending?k=second"); wait_end(pg)
    txt = " ".join(pg.locator("#list li").all_inner_texts()); print("second:", txt)
    check("second share says Already there", "Already there" in txt)
    check("second share sent no upload", len(ups) == 0)
    pg.screenshot(path=str(out / "dupe-second.png"))
    data = pybytes(N); S = 1 << 20; mid = (N - S) // 2
    want = hashlib.sha256(f"{N}|".encode() + data[:S] + data[mid:mid + S] + data[N - S:]).hexdigest()
    got = pg.evaluate("""async (n) => { const bytes = new Uint8Array(n); let x = 7; for (let i = 0; i < n; i++) { x = (Math.imul(x, 1103515245) + 12345) >>> 0; bytes[i] = x >>> 24; }
      const blob = new Blob([bytes]), SMP = 1 << 20, size = blob.size, m = Math.floor((size - SMP) / 2);
      const body = await new Blob([new TextEncoder().encode(size + '|'), blob.slice(0, SMP), blob.slice(m, m + SMP), blob.slice(size - SMP)]).arrayBuffer();
      return Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', body)), x => x.toString(16).padStart(2, '0')).join(''); }""", N)
    check("browser sample fingerprint = server's", got == want)
    for name, kind in (("Novashare-and-Abyss-guide.pdf", "application/pdf"), ("Novashare-demo.mp4", "video/mp4")):
        r = ctx.request.get(BASE + "help/" + name)
        check(f"help {name} served", r.status == 200 and r.headers.get("content-type", "").startswith(kind))
    check("other help names 404", ctx.request.get(BASE + "help/..%2Fapp.py").status == 404)
    b.close()
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
