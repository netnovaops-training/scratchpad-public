"""/home runtime audit (12-17), both themes x phone/desktop: console errors, failed requests, horizontal overflow,
tap targets under 24px, axe-core (WCAG A/AA) violations. Signed in as the crawl account."""
import os, json
from playwright.sync_api import sync_playwright
AXE = open("D:/scratchpad/nuc/landing/sandbox/vendor/axe.min.js", encoding="utf-8").read()
CHECK = """() => {
  const vw = document.documentElement.clientWidth, over = [];
  for (const e of document.querySelectorAll('body *')) { const r = e.getBoundingClientRect();
    if (r.right > vw + 1 && r.width > 0 && getComputedStyle(e).position !== 'fixed' && !e.closest('[aria-hidden=true]')) over.push(e.tagName + '.' + e.className.toString().slice(0,30)); }
  const small = [];
  for (const e of document.querySelectorAll('a[href], button, input, select, [role=button]')) { const r = e.getBoundingClientRect();
    if (r.width && r.height && (r.width < 24 || r.height < 24) && getComputedStyle(e).display !== 'inline') small.push((e.textContent || e.getAttribute('aria-label') || e.tagName).trim().slice(0,30) + ' ' + Math.round(r.width) + 'x' + Math.round(r.height)); }
  const h = [...document.querySelectorAll('h1,h2,h3,h4')].map(x => x.tagName).join('');
  return {scrollW: document.documentElement.scrollWidth, vw, over: [...new Set(over)].slice(0,8), small: small.slice(0,10), headings: h.slice(0,80)}; }"""
report = {}
with sync_playwright() as p:
    b = p.chromium.launch()
    for name, vp in (("phone", {"width": 390, "height": 844}), ("desk", {"width": 1440, "height": 900})):
        ctx = b.new_context(viewport=vp, bypass_csp=True); pg = ctx.new_page()
        pg.goto("https://example.com/auth/?next=/home/"); pg.click("details.pw-fallback summary")
        pg.fill("input[type=email]", os.environ["CRAWL_EMAIL"]); pg.fill("input[type=password]", os.environ["CRAWL_PASSWORD"])
        pg.keyboard.press("Enter"); pg.wait_for_timeout(4000)
        for theme in ("deep-space", "garden"):
            errs, bad = [], []
            pg.on("console", lambda m, errs=errs: m.type == "error" and "cloudflareinsights" not in m.text and errs.append(m.text[:150]))
            pg.on("pageerror", lambda e, errs=errs: errs.append("JS: " + str(e)[:150]))
            pg.on("response", lambda r, bad=bad: r.status >= 400 and bad.append(f"{r.status} {r.url.split('example.com')[-1][:80]}"))
            pg.goto("https://example.com/home/"); pg.evaluate(f"localStorage.setItem('home-theme','{theme}')")
            pg.goto("https://example.com/home/", wait_until="load"); pg.wait_for_timeout(5000)
            pg.evaluate("window.scrollTo(0, document.body.scrollHeight)"); pg.wait_for_timeout(1500); pg.evaluate("window.scrollTo(0,0)")
            lay = pg.evaluate(CHECK)
            pg.add_script_tag(content=AXE)
            ax = pg.evaluate("async () => (await axe.run(document, {runOnly: ['wcag2a','wcag2aa','wcag22aa']})).violations.map(v => ({id: v.id, impact: v.impact, n: v.nodes.length, ex: v.nodes.slice(0,3).map(n => n.target.join(' ') + ' :: ' + (n.failureSummary||'').split('\\n').slice(1,2).join('').slice(0,110))}))")
            report[f"{theme}/{name}"] = {"errors": errs[:8], "failed": sorted(set(bad))[:15], **lay, "axe": ax}
            pg.screenshot(path=f"{theme}-{name}-full.png", full_page=True)
            pg.remove_listener("console", pg.listeners("console")[0]) if hasattr(pg, "listeners") else None
        ctx.close()
    b.close()
json.dump(report, open("runtime.json", "w"), indent=1)
for k, v in report.items():
    print("==", k, "| scrollW", v["scrollW"], "vw", v["vw"], "| h:", v["headings"][:40])
    print("  errors:", v["errors"]); print("  failed:", v["failed"]); print("  over:", v["over"]); print("  small:", v["small"])
    for a in v["axe"]: print("  axe", a["impact"], a["id"], a["n"], "|", a["ex"][0][:160] if a["ex"] else "")
