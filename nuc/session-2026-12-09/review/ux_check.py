"""UX checks on /tickets/preview/: tap sizes, labels, text contrast of the new pieces. Owner header never printed."""
import subprocess, time
from playwright.sync_api import sync_playwright
email = subprocess.run(["ssh", "server@100.64.0.10", "grep -m1 '^ADMIN = ' ~/learning-src/todo_api.py | cut -d'\"' -f2"],
                       capture_output=True, text=True).stdout.strip()
tun = subprocess.Popen(["ssh", "-N", "-L", "8790:127.0.0.1:8788", "server@100.64.0.10"]); time.sleep(3)
JS = r"""sel => [...document.querySelectorAll(sel)].slice(0,3).map(e => { const r = e.getBoundingClientRect(), s = getComputedStyle(e);
  return {sel, w: Math.round(r.width), h: Math.round(r.height), font: s.fontSize, color: s.color,
          label: e.getAttribute('aria-label') || (e.id && document.querySelector(`label[for="${e.id}"]`)?.textContent) || e.textContent.trim().slice(0,30)}; })"""
try:
    with sync_playwright() as pw:
        b = pw.chromium.launch(); p = b.new_page(viewport={"width": 390, "height": 844}, extra_http_headers={"X-Auth-Email": email})
        p.route("**/tickets/**", lambda r: r.continue_(url=r.request.url.replace("/tickets/", "/", 1)))
        p.goto("http://127.0.0.1:8790/preview/"); p.wait_for_timeout(2500)
        for s in ("[data-waitq]", "#q, input[type=search]"): print(p.evaluate(JS, s))
        p.goto("http://127.0.0.1:8790/preview/#t/1092"); p.wait_for_timeout(2500)
        for s in ("#ask-q", "svg .gtick", "svg .glab", "svg .ax", ".rtab td", "svg .rn", ".rsub"): print(p.evaluate(JS, s))
        print("svg titles:", p.evaluate("[...document.querySelectorAll('svg')].filter(s=>s.querySelector('title')||s.getAttribute('aria-label')).length"),
              "of", p.evaluate("document.querySelectorAll('svg.gline, svg.radar, svg[role=img]').length"))
        print("reduced-motion rules:", p.evaluate("[...document.styleSheets].flatMap(s=>{try{return [...s.cssRules]}catch(e){return []}}).filter(r=>r.conditionText&&r.conditionText.includes('reduced-motion')).length"))
        b.close()
finally:
    tun.terminate()
