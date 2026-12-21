"""Signed-out sweep: every host root + public main-site paths, phone 320, light scheme. Status, final URL, title,
console errors, failed requests, sideways scroll, images without alt, unnamed buttons/links."""
from playwright.sync_api import sync_playwright
HOSTS = "peewee bloodline studio tandoor homebox llm dashboard cloud office music n8n watch push media go grab abyss sandbox git torrent drop collage test tour help msdee".split()
URLS = [f"https://{h}.example.com/" for h in HOSTS] + ["https://example.com" + p for p in
        ["/", "/join", "/help/", "/learning/", "/cv/", "/portfolio/", "/projects/", "/code/", "/game/", "/ai-art/", "/landing/", "/robots.txt", "/nope-404-test"]]
CHK = """() => ({ov: document.documentElement.scrollWidth > innerWidth, title: document.title.slice(0,40),
  noalt: [...document.images].filter(i => !i.hasAttribute('alt')).length,
  unnamed: [...document.querySelectorAll('a[href],button,input:not([type=hidden]),select')].filter(e => {
     const n = (e.getAttribute('aria-label')||e.innerText||e.value||e.title||e.getAttribute('alt')||'').trim()
       || (e.labels && e.labels.length) || e.querySelector('img[alt]:not([alt=""]),svg title'); return !n; }).length})"""
with sync_playwright() as pw:
    b = pw.chromium.launch(); c = b.new_context(viewport={"width": 320, "height": 760}, color_scheme="light", accept_downloads=True)
    for u in URLS:
        p = c.new_page(); errs = []; bad = []
        p.on("pageerror", lambda e: errs.append("JS " + str(e)[:90]))
        p.on("console", lambda m: m.type == "error" and "cloudflareinsights" not in m.text and "Failed to load resource" not in m.text and errs.append(m.text[:90]))
        p.on("response", lambda r: r.status >= 400 and "cloudflareinsights" not in r.url and bad.append(f"{r.status} {r.url[:80]}"))
        try:
            r = p.goto(u, wait_until="load", timeout=20000); p.wait_for_timeout(1200); k = p.evaluate(CHK)
            print(f"{u[8:50]:42} {r.status if r else '-'} -> {p.url[8:55]:47} {k}")
            for e in (errs + bad)[:4]: print("      ", e)
        except Exception as ex: print(f"{u[8:50]:42} FAIL {str(ex).splitlines()[0][:80]}")
        p.close()
    b.close()
