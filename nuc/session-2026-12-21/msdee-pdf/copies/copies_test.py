"""12-22 Make copies + Share grid check on the live site (never scans, never prints, never sends).
A temp device link for Mom is made on pat and switched off in finally.
Checks at 320 / 412 / 1280 px: Make copies is first in Print & scan (then Scan, then Add); glass opens the scan box in
copy mode and Close resets it; phone/papers toggles its two choices (aria-expanded); Find focuses the search box;
the share sheet shows people as equal-width tiles; no sideways scroll; no page errors.
"""
import json
import subprocess

from playwright.sync_api import sync_playwright

SITE = "https://msdee.example.com"
SHOTS = "D:/scratchpad/nuc/session-2026-12-21/msdee-pdf/copies"


def pat(cmd):
    return subprocess.run(["ssh", "pat", cmd], capture_output=True, text=True, check=True).stdout.strip()


OFF = """docker exec printdammit python3 -c "
import devices
rows=devices._load()
[r.update(off=1) for r in rows if r['name'].startswith('copies test')]
devices._save(rows)" """

res = {}
try:
    link = pat("docker exec printdammit python3 /app/devices.py new 'copies test mom (temp)' mom")
    assert link.startswith(SITE + "/d/")
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={"width": 412, "height": 900})
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(link, wait_until="load")
        pg.wait_for_timeout(2000)
        for w in (320, 412, 1280):
            pg.set_viewport_size({"width": w, "height": 900})
            pg.reload(wait_until="load")
            pg.wait_for_timeout(1500)
            r = {}
            r["order"] = pg.evaluate("""() => [...document.querySelectorAll('#g-print > *')].map(e => e.id).filter(Boolean)""")
            pg.click("#copyglass")
            r["glass_title"] = pg.inner_text("#scantitle")
            r["glass_box"] = pg.is_visible("#scanbox")
            pg.click("#scanclose")
            r["reset_title"] = pg.inner_text("#scantitle")
            pg.click("#copyphone")
            r["pick_open"] = pg.is_visible("#copypick") and pg.get_attribute("#copyphone", "aria-expanded") == "true"
            r["copy_btn_widths"] = pg.evaluate("""() => [...document.querySelectorAll('#copybox .row .go')].filter(b => b.offsetParent).map(b => Math.round(b.getBoundingClientRect().width))""")
            if w == 412:
                pg.locator("#g-print").screenshot(path=f"{SHOTS}/copies-412.png")
            pg.click("#copyfind")
            r["find_focused"] = pg.evaluate("document.activeElement.id")
            pg.evaluate("window.pdShareSheet({kind: 'item', ref: 0, title: 'Test', fileUrl: '/api/file/0'})")
            pg.wait_for_timeout(1200)
            r["tiles"] = pg.evaluate("""() => [...document.querySelectorAll('#sharesheet .sto label')].map(l => Math.round(l.getBoundingClientRect().width))""")
            r["sheet_overflow"] = pg.evaluate("(() => { const s = document.querySelector('#sharesheet'); return s.scrollWidth > s.clientWidth; })()")
            if w == 412:
                pg.locator("#sharesheet").screenshot(path=f"{SHOTS}/share-412.png")
            pg.evaluate("document.querySelector('#sharesheet').close()")
            r["sideways"] = pg.evaluate("document.documentElement.scrollWidth > innerWidth")
            res[w] = r
        res["errors"] = errs
        b.close()
finally:
    pat(OFF)
print(json.dumps(res, indent=1))
