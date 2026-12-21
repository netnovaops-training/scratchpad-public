"""live_drafts.py - drafted badges live check (12-08). From live_judge.py: - AI judge live check (12-08, from part5/live_badges.py): #1094 badges 3 and 5 say "AI judged" with the
judge's reason, the 4 measured ones do not; screenshot of the badges. Earlier: part 5/8 live check: /tickets/beta/#t/1171 shows its 6 real badges, #1060 none (ssh tunnel +
owner header read into memory, never printed). Run: py -3.14 live_badges.py"""
import subprocess, time
ID = '1171'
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
        pg.goto("http://127.0.0.1:18788/beta/#t/1171"); pg.wait_for_timeout(5000)
        n = pg.locator("[data-sec=six] .six li").count()
        print("PASS" if n >= 1 else "FAIL", f"{ID} shows drafted badges", n); ok &= n >= 1
        aj = pg.evaluate("[...document.querySelectorAll('[data-sec=six] .six li')].map(l => (l.querySelector('.aj') ? 'J' : '-') + (l.querySelector('.why') ? 'W' : '-')).join('')")
        print("PASS" if all(x == "J" for x in aj[::2]) else "FAIL", "every badge has the AI label", aj); ok &= all(x == "J" for x in aj[::2])
        dr = pg.locator("[data-sec=six] .aj").all_inner_texts()
        print("PASS" if all("AI drafted" in x for x in dr) else "FAIL", "labels say AI drafted", dr); ok &= all("AI drafted" in x for x in dr)
        pg.locator("[data-sec=six]").screenshot(path="live-drafted-badges.png")
        pg.evaluate("location.hash='t/1060'"); pg.wait_for_timeout(4000)
        n = pg.locator("[data-sec=six]").count()
        print("PASS" if n == 0 else "FAIL", "1060 has no badge section"); ok &= n == 0
        print("PASS" if not errs else "FAIL", "no page errors", errs[:2]); ok &= not errs
        b.close()
finally:
    tun.terminate()
print("ALL PASS" if ok else "SOME FAILED")
