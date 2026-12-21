from playwright.sync_api import sync_playwright
from urllib.parse import urljoin
with sync_playwright() as pw:
    b = pw.chromium.launch(); c = b.new_context(viewport={"width": 390, "height": 844})
    p = c.new_page(); errs = []
    p.on("console", lambda m: m.type == "error" and errs.append(m.text[:100]))
    p.goto("https://example.com/portfolio/", wait_until="load"); p.wait_for_timeout(1500)
    links = sorted(set(p.eval_on_selector_all("a[href]", "as => as.map(a => a.href)")))
    print("links", len(links), "errors", errs[:3])
    for u in links:
        if u.startswith("mailto") or u.startswith("tel"): print("  ", u[:6], "..."); continue
        try: r = c.request.get(u, max_redirects=5, timeout=15000); s = r.status
        except Exception as ex: s = "ERR " + str(ex)[:40]
        print("  ", s, u[:100])
    print(p.evaluate("({title: document.title, desc: document.querySelector('meta[name=description]')?.content?.slice(0,80), og: !!document.querySelector('meta[property=\"og:image\"]'), h1: document.querySelector('h1')?.innerText, imgs: document.images.length, noalt: [...document.images].filter(i=>!i.alt).length, ov: document.documentElement.scrollWidth>innerWidth})"))
    p.screenshot(path="C:/tmp/h8/portfolio-390.png", full_page=True)
    b.close()
