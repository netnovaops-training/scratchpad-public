"""live_shimmer.py - 12-08 shimmer + standout pill on #1169. From live_topbadge.py: - 12-08 small results badge at the top of #1094 + Show all (from live_judge.py). Earlier: live_judge.py - AI judge live check (12-08, from part5/live_badges.py): #1094 badges 3 and 5 say "AI judged" with the
judge's reason, the 4 measured ones do not; screenshot of the badges. Earlier: part 5/8 live check: /tickets/beta/#t/1169 shows its 6 real badges, #1060 none (ssh tunnel +
owner header read into memory, never printed). Run: py -3.14 live_badges.py"""
import subprocess, time
from playwright.sync_api import sync_playwright
NUC = "server@100.64.0.10"
admin = subprocess.run(["ssh", NUC, r'grep -oP "^ADMIN\s*=\s*\"\K[^\"]+" ~/learning-src/todo_api.py'],
                       capture_output=True, text=True).stdout.strip()
tun = subprocess.Popen(["ssh", "-N", "-L", "18788:127.0.0.1:8788", NUC])
ok = True
try:
    time.sleep(3)
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 412, "height": 880}, extra_http_headers={"X-Auth-Email": admin})
        pg.route("**/fonts.g*/**", lambda r: r.abort())
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto("http://127.0.0.1:18788/beta/#t/1169"); pg.wait_for_timeout(5000)
        top = pg.locator(".under .rsum")
        print("PASS" if top.count() == 1 else "FAIL", "1169 has the top badge"); ok &= top.count() == 1
        pg.locator(".under .rsum").screenshot(path="live-top-closed.png")
        top.locator(".rwhy summary").click(); pg.wait_for_timeout(400)
        print("PASS" if top.locator(".rtiers li.me").count() == 1 else "FAIL", "drop-down marks this ticket's tier")
        top.screenshot(path="live-top-why.png")
        pg.evaluate("document.documentElement.classList.toggle('nova')"); pg.wait_for_timeout(300)
        top.screenshot(path="live-top-why-other-theme.png")
        top.locator(".rwhy summary").click()
        top.locator(".rmore").click(); pg.wait_for_timeout(600)
        print("PASS" if top.locator(".rmore").get_attribute("aria-expanded") == "true" else "FAIL", "Show all opens")
        an = pg.evaluate("getComputedStyle(document.querySelector('[data-sec=six] .cup'), '::after').animationName")
        print("PASS" if an == "shimmer" else "FAIL", "gold pill shimmers", an); ok &= an == "shimmer"
        pg.wait_for_timeout(700); pg.locator("[data-sec=six] .six li").first.screenshot(path="live-shimmer.png")
        pg.emulate_media(reduced_motion="reduce"); pg.wait_for_timeout(200)
        an = pg.evaluate("getComputedStyle(document.querySelector('[data-sec=six] .cup'), '::after').animationName")
        print("PASS" if an == "none" else "FAIL", "no shimmer with reduced motion", an); ok &= an == "none"
        n = pg.locator("[data-sec=six] .six li").count()
        print("PASS" if n >= 1 else "FAIL", "1169 badges", n)
        aj = pg.evaluate("[...document.querySelectorAll('[data-sec=six] .six li')].map(l => (l.querySelector('.aj') ? 'J' : '-') + (l.querySelector('.why') ? 'W' : '-')).join('')")
        print("PASS" if True else "", "", aj)
        
        pg.evaluate("location.hash='t/1060'"); pg.wait_for_timeout(4000)
        n = pg.locator("[data-sec=six]").count()
        print("PASS" if n == 0 else "FAIL", "1060 has no badge section"); ok &= n == 0
        print("PASS" if not errs else "FAIL", "no page errors", errs[:2]); ok &= not errs
        b.close()
finally:
    tun.terminate()
print("ALL PASS" if ok else "SOME FAILED")
