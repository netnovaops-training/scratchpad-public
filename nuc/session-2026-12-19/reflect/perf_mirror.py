"""12-19 beta: frame time with the live mirror + jet + cat's paws vs ?mirror=0 (5 s of rAF each, real GPU). Signed in."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
M = """() => new Promise(r => { const t = []; let last = performance.now(); const f = now => { t.push(now - last); last = now;
  if (t.length < 300) requestAnimationFrame(f); else { t.sort((a, b) => a - b); r({ med: +t[150].toFixed(1), p95: +t[285].toFixed(1), max: +t[299].toFixed(1) }); } };
  requestAnimationFrame(f); })"""
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
    pg = b.new_page(viewport={"width": 1600, "height": 900}); sign_in(pg)
    for q in ("mirror=0", "plane=1", "mirror=0", "plane=1"):
        pg.goto("https://example.com/home/ivy-beta/app/beta.html?xmas=0&time=day&wx=wind&" + q, wait_until="networkidle"); pg.wait_for_timeout(8000)
        print(q, pg.evaluate(M))
