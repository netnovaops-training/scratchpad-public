"""12-22 My appointments check on the live site (never prints, never adds to any calendar).
Temp device links for Mom and Jason are made on pat, used, then switched off in finally.
Checks: section shows; Mine/other/Both filter; Jason sees Mom's with a 'Mom' tag; Google link is Google's form;
.ics button downloads one event; 'Added' + Undo round trip; Casey: section stays hidden; 320/412 px no sideways scroll.
"""
import json
import subprocess
import sys

from playwright.sync_api import sync_playwright

SITE = "https://msdee.example.com"


def pat(cmd):
    return subprocess.run(["ssh", "pat", cmd], capture_output=True, text=True, check=True).stdout.strip()


def new(who):
    link = pat(f"docker exec printdammit python3 /app/devices.py new 'appts test {who} (temp)' {who}")
    assert link.startswith(SITE + "/d/"), "no link"
    return link


OFF = """docker exec printdammit python3 -c "
import devices
rows=devices._load()
[r.update(off=1) for r in rows if r['name'].startswith('appts test')]
devices._save(rows)" """

res = {}
try:
    links = {w: new(w) for w in ("mom", "jason", "z")}
    with sync_playwright() as p:
        b = p.chromium.launch()
        for who, width in (("mom", 412), ("jason", 320), ("z", 412)):
            ctx = b.new_context(viewport={"width": width, "height": 900}, accept_downloads=True)
            pg = ctx.new_page()
            errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.goto(links[who], wait_until="load")
            pg.wait_for_timeout(2500)
            r = {"errors": errs, "visible": pg.locator("#appts").is_visible()}
            if who != "z" and r["visible"]:
                r["mine"] = pg.locator("#appts .ap").count()
                r["pressed"] = pg.locator("#appts .apchips [aria-pressed=true]").inner_text()
                pg.locator("#appts .apchips button[data-show=both]").click()
                r["both"] = pg.locator("#appts .ap").count()
                r["tags"] = sorted(set(pg.locator("#appts .apname").all_inner_texts()))
                r["mine_empty_msg"] = None  # stay on Both: Jason has no upcoming of his own yet
                first = pg.locator("#appts .ap:not(.off)").first
                r["first"] = first.locator(".apwhen").inner_text() + " | " + first.locator(".aptitle").inner_text()
                r["google_host"] = first.locator(".apg").get_attribute("href").split("?")[0]
                with pg.expect_download() as dl:
                    first.locator(".apics").click()
                body = open(dl.value.path(), encoding="utf-8").read()
                r["ics_events"] = body.count("BEGIN:VEVENT")
                pg.wait_for_timeout(800)
                r["added_shown"] = first.locator(".apdone").is_visible()
                first.locator(".apundo").click()
                pg.wait_for_timeout(800)
                r["undo_hidden"] = not first.locator(".apdone").is_visible()
                r["sideways"] = pg.evaluate("document.documentElement.scrollWidth > innerWidth")
                pg.screenshot(path=f"appts-{who}-{width}.png", full_page=False, clip=None)
                pg.locator("#appts").screenshot(path=f"appts-{who}-section.png")
            res[who] = r
            ctx.close()
        b.close()
finally:
    pat(OFF)
print(json.dumps(res, indent=1))
ok = all(not r["errors"] for r in res.values()) and not res["z"]["visible"] and all(
    res[w].get("visible") and res[w]["both"] >= res[w]["mine"] and res[w]["ics_events"] == 1 and res[w]["added_shown"]
    and res[w]["undo_hidden"] and not res[w]["sideways"] and res[w]["google_host"] == "https://calendar.google.com/calendar/render"
    for w in ("mom", "jason"))
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
