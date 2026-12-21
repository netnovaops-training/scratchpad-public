"""Real memory of the browser before/after Start on live relax (sum of all chromium process private bytes)."""
import psutil, time
from playwright.sync_api import sync_playwright
def mem(pid):
    p = psutil.Process(pid); ps = [p] + p.children(recursive=True)
    return sum(x.memory_full_info().private for x in ps if x.is_running()) >> 20
with sync_playwright() as pw:
    b = pw.chromium.launch(); pid = [p.pid for p in psutil.Process().children(recursive=True) if "chrom" in p.name().lower()][0]
    while psutil.Process(pid).parent() and "chrom" in psutil.Process(pid).parent().name().lower(): pid = psutil.Process(pid).parent().pid
    pg = b.new_page(viewport={"width":1440,"height":900})
    pg.goto("https://relax.example.com/", wait_until="load"); pg.wait_for_timeout(6000)
    print("before Start MB", mem(pid))
    pg.click("#start")
    for s in (10, 30, 60): pg.wait_for_timeout(10000 if s==10 else 20000 if s==30 else 30000); print(f"after Start +{s}s MB", mem(pid))
    pg.evaluate("document.querySelector('#amb') && (document.querySelector('#amb').click())"); pg.wait_for_timeout(10000)
    print("nature sounds turned off +10s MB", mem(pid))
    b.close()
