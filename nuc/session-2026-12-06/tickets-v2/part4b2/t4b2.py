"""t4b2.py - browser check of the 4b leftovers (Technician note editor + Pictures) on the NUC sandbox server
(sandbox_srv.py on 127.0.0.1:8799, reached through `ssh -L 8799:127.0.0.1:8799`). Uses ticket 1100 in the sandbox
copy, never the live tickets. Chromium + WebKit, 390 and 1280 wide: save a note, upload a picture, see it render,
remove it with the two-step button, no sideways scroll, no JS errors."""
import pathlib
import sys
import time
from playwright.sync_api import sync_playwright

U = "http://127.0.0.1:8799/todo/t/1100"
HERE = pathlib.Path(__file__).parent
PNG = HERE / "test.png"
fails = 0
with sync_playwright() as p:
    for eng in ("chromium", "webkit"):
        b = getattr(p, eng).launch()
        for w, h in ((390, 844), (1280, 900)):
            ctx = b.new_context(viewport={"width": w, "height": h}, extra_http_headers={"X-Auth-Email": "user1@example.com"},
                                bypass_csp=True)   # lets Playwright evaluate its checks; the page code is the same
            pg = ctx.new_page()
            errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            tag = f"{eng}-{w}-{int(time.time() * 1000) % 100000}"
            pg.goto(U + "#notes")
            pg.wait_for_selector("#nt-text")
            pg.fill("#nt-text", f"Browser test note {tag}")
            pg.select_option("#nt-kind", "ui")
            pg.click("form.note button[type=submit]")
            pg.get_by_text(f"Browser test note {tag}").wait_for(timeout=8000)   # wait_for_function = eval, CSP refuses it
            note_ok = pg.evaluate("location.hash") == "#notes"
            pg.click("#tab-5")
            pg.set_input_files("#pic-in", str(PNG))
            pg.wait_for_selector("figure img", timeout=8000)
            for _ in range(40):
                if pg.evaluate("()=>[...document.querySelectorAll('figure img')].every(i=>i.complete&&i.naturalWidth>0)"):
                    break
                pg.wait_for_timeout(100)
            else:
                errs.append("picture did not render")
            n_before = pg.evaluate("document.querySelectorAll('figure').length")
            r = pg.evaluate("({sw:document.documentElement.scrollWidth,cw:document.documentElement.clientWidth})")
            pg.screenshot(path=str(HERE / f"shot-{eng}-{w}.png"), full_page=True)
            pg.click("figure button")
            first = pg.text_content("figure button")
            pg.click("figure button")
            pg.wait_for_load_state("load")
            for _ in range(40):
                if pg.evaluate("()=>document.querySelectorAll('figure').length") < n_before:
                    break
                pg.wait_for_timeout(100)
            else:
                errs.append("picture not removed")
            ok = not errs and note_ok and r["sw"] <= r["cw"] and first == "Sure? Remove"
            fails += not ok
            print("PASS" if ok else "FAIL", eng, w, r, "note", note_ok, "2-step", first, "errors", errs)
            ctx.close()
        b.close()
print("ALL PASS" if not fails else f"{fails} FAIL")
sys.exit(1 if fails else 0)
