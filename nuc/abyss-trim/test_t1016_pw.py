#!/usr/bin/env python3
"""T1016 browser check (2026-11-24): Find filters, sticky "Add (n)", several files -> one zip share link.
  python test_t1016_pw.py BASE --fx DIR [--axe PATH/TO/axe.min.js] [--shots DIR]
Against the SANDBOX only (abyss1016-sb: Caddy adds the proxy secret; the admin context sends X-Auth-Email), Edge at
390x844. DIR holds the fixture folders the sandbox's Find indexes (nas/, pi/) and local/ (two files to upload).
Checks: Find dates start EMPTY; From after To is swapped and the page says so; a type chip that hides everything
is dropped when a source is tapped; chips show counts; Reset filters clears all; "Add (n)" stays on screen (>= 44 px)
while the page scrolls through the picker; 2 Find picks -> Shareable -> "Zip them into one file" -> the NUC zips
them (/api/library/find/zip) -> a link that opens with a contents list of both files, each per-file Download and
both members of "Download all (.zip)" byte-identical to the originals, PDF preview drawn; 2 files uploaded from
this device -> zipped in the browser (zip.js, no /find/zip call) -> the same checks, photo preview shown.
Outcome 11-24: see README-FIND.md "T1016"."""
import io
import sys
import time
import zipfile
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = sys.argv[1].rstrip("/")
FX = Path(sys.argv[sys.argv.index("--fx") + 1])
AXE = Path(sys.argv[sys.argv.index("--axe") + 1]).read_text(encoding="utf-8") if "--axe" in sys.argv else None
SHOTS = Path(sys.argv[sys.argv.index("--shots") + 1]) if "--shots" in sys.argv else None
fails = 0


def check(ok, msg):
    global fails
    fails += not ok
    print(("PASS " if ok else "FAIL ") + msg, flush=True)


def wait_until(fn, timeout=20):
    """Poll in Python: the Abyss CSP (no unsafe-eval) refuses Playwright's string wait_for_function."""
    end = time.time() + timeout
    while time.time() < end:
        if fn():
            return True
        time.sleep(0.2)
    return False


def settle(pg):
    time.sleep(0.5)
    return wait_until(lambda: not pg.text_content("#findMsg").startswith("Searching"))


def shot(pg, name):
    if SHOTS:
        SHOTS.mkdir(parents=True, exist_ok=True)
        pg.screenshot(path=str(SHOTS / name))


def axe(pg, where):
    if not AXE:
        return
    pg.evaluate(AXE + "\n;true")
    res = pg.evaluate("""async () => { const r = await axe.run(document, {runOnly: {type: 'tag',
        values: ['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa','best-practice']}});
        return r.violations.map(v => v.id + ': ' + v.nodes.length + ' ' + v.nodes.slice(0,2).map(n => n.target.join(' ')).join(' | ')); }""")
    check(not res, f"{where}: axe {len(res)} violations {res[:3]}")


def make_share(pg, label):
    """Shareable + Zip them into one file + a name -> the link."""
    pg.click("#linkType button:has-text('Shareable')")
    check(pg.is_visible("#zipBox") and pg.is_visible("#zipBtn") and pg.is_disabled("#go"),
          f"{label}: Shareable with 2 files offers 'Zip them into one file' (no dead end), Make is off until then")
    check("A shareable link is for one file. Remove the others" not in (pg.text_content("#msg") or ""),
          f"{label}: the old error is gone")
    pg.click("#zipBtn")
    pg.fill("#to", "Tester")
    check(pg.get_attribute("#zipBtn", "aria-pressed") == "true" and "Novashare-files.zip" in pg.text_content("#zipNote")
          and not pg.is_disabled("#go"), f"{label}: zipped = one file 'Novashare-files.zip', Make is on")
    pg.click("#go")
    ok = wait_until(lambda: pg.is_visible("#done"), 60)
    check(ok, f"{label}: the shareable link was made" + ("" if ok else " msg=" + (pg.text_content("#msg") or "")))
    return pg.input_value("#out")


def recipient(browser, url, originals, label, preview):
    """Open the link as a stranger: contents list, per-file downloads, Download all, a preview."""
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, color_scheme="dark", accept_downloads=True)
    rp = ctx.new_page()
    errs = []
    rp.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    rp.goto(url, wait_until="load")
    wait_until(lambda: rp.is_visible("#open"))
    rp.click("#open")
    ok = wait_until(lambda: rp.is_visible(".zipls"), 30)
    names = rp.eval_on_selector_all(".zrow .ztx b", "els => els.map(e => e.textContent)") if ok else []
    check(ok and names == list(originals), f"{label}: the link opens to a contents list of both files {names}")
    check(rp.get_attribute(".zipls", "open") is not None and "2 files inside" in rp.text_content(".zipls summary"),
          f"{label}: the list is expanded and says '2 files inside'")
    check(rp.text_content("#dl").strip() == "Download all (.zip)", f"{label}: 'Download all (.zip)' is there")
    for name, data in originals.items():
        with rp.expect_download() as d:
            rp.click(f".zrow:has-text('{name}') a.zdl")
        got = Path(d.value.path()).read_bytes()
        check(got == data and d.value.suggested_filename == name, f"{label}: per-file Download of {name} is byte-identical")
    with rp.expect_download() as d:
        rp.click("#dl")
    zf = zipfile.ZipFile(io.BytesIO(Path(d.value.path()).read_bytes()))
    check(d.value.suggested_filename == "Novashare-files.zip" and zf.testzip() is None and zf.namelist() == list(originals)
          and all(zf.read(n) == b for n, b in originals.items()),
          f"{label}: Download all = Novashare-files.zip holding both files, byte-identical {zf.namelist()}")
    rp.click(f".zrow:has-text('{preview}') button:has-text('Preview')")
    sel = ".zprev .pdf-page canvas" if preview.endswith(".pdf") else ".zprev img"
    ok = wait_until(lambda: rp.query_selector(sel) is not None, 20)
    if ok and sel.endswith("img"):
        ok = wait_until(lambda: rp.eval_on_selector(sel, "e => e.naturalWidth") > 0, 10)
    check(ok, f"{label}: inline preview of {preview} shows")
    sizes = rp.eval_on_selector_all(".zacts .ghost", "els => els.map(e => e.getBoundingClientRect().height)")
    check(sizes and min(sizes) >= 44, f"{label}: per-file buttons >= 44 px {sizes}")
    check(rp.evaluate("document.documentElement.scrollWidth") <= 390, f"{label}: no horizontal scroll at 390 px")
    shot(rp, f"t1016-{label}-recipient-390x844.png")
    axe(rp, f"{label} recipient")
    check(not [e for e in errs if "Content Security Policy" in e or "Uncaught" in e], f"{label}: no CSP or script errors {errs[:2]}")
    ctx.close()


with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge")
    ctx = b.new_context(viewport={"width": 390, "height": 844}, color_scheme="dark",
                        extra_http_headers={"X-Auth-Email": "pw@example.test"})
    pg = ctx.new_page()
    zip_calls = []
    pg.on("request", lambda r: zip_calls.append(r.url) if "/api/library/find/zip" in r.url else None)
    pg.goto(BASE + "/new", wait_until="load")
    wait_until(lambda: pg.is_visible("#libOpen"))
    pg.click("#libOpen")
    wait_until(lambda: pg.is_visible("#libFind"))
    settle(pg)
    # (1) dates
    check(pg.input_value("#findFrom") == "" and pg.input_value("#findTo") == "", "Find dates start EMPTY")
    check(pg.get_attribute("#findFrom", "autocomplete") == "off", "date inputs: autocomplete off (no restored dates)")
    pg.fill("#findFrom", "2026-11-24"); settle(pg)
    pg.fill("#findTo", "2026-11-03"); settle(pg)
    check(pg.input_value("#findFrom") == "2026-11-03" and pg.input_value("#findTo") == "2026-11-24"
          and "swapped" in pg.text_content("#findMsg") and pg.eval_on_selector_all("#findList .frow", "e => e.length") > 0,
          "From after To is swapped and still finds files: " + pg.text_content("#findMsg"))
    check(pg.is_visible("#findFromX") and pg.is_visible("#findToX"), "each set date has a Clear button")
    pg.click("#findToX"); settle(pg)
    check(pg.input_value("#findTo") == "" and not pg.is_visible("#findToX"), "Clear empties To (its Clear hides)")
    # (2) chips: counts, stale type dropped on a source tap, Reset filters
    kinds = pg.eval_on_selector_all("#findKind button", "els => els.map(e => e.textContent)")
    check(any("·" in k for k in kinds), f"type chips show counts {kinds}")
    pg.click("#findKind button:has-text('PDFs')"); settle(pg)
    pg.click("#findSrc button:has-text('pi')"); settle(pg)
    pressed = pg.eval_on_selector_all("#findKind button[aria-pressed=true]", "els => els.map(e => e.textContent)")
    rows = pg.eval_on_selector_all("#findList .frow b", "els => els.map(e => e.textContent)")
    check(pressed and pressed[0].startswith("All") and rows == ["song.mp3"] and "No PDFs there" in pg.text_content("#findMsg"),
          f"tapping a source drops the stale PDFs chip: {pressed} {rows} {pg.text_content('#findMsg')}")
    pg.fill("#findQ", "zzz"); settle(pg)
    pg.click("#findReset"); settle(pg)
    srcp = pg.eval_on_selector_all("#findSrc button[aria-pressed=true]", "els => els.map(e => e.textContent)")
    check(pg.input_value("#findQ") == "" and pg.input_value("#findFrom") == "" and srcp and srcp[0].startswith("Everywhere")
          and pg.eval_on_selector_all("#findList .frow", "e => e.length") > 10, "Reset filters clears words, dates, type and source")
    shot(pg, "t1016-find-filters-390x844.png")
    # (3) pick 2, sticky Add
    pg.click("#findList .frow:has-text('Trip-Report.pdf')")
    pg.fill("#findQ", "song"); settle(pg)
    pg.click("#findList .frow:has-text('song.mp3')")
    pg.fill("#findQ", ""); settle(pg)
    check(pg.text_content("#libAdd").strip() == "Add (2)" and pg.get_attribute("#libAdd", "aria-label") == "Add 2 files",
          "the Add button says 'Add (2)' (accessible name 'Add 2 files')")
    card = pg.eval_on_selector("#lib", "e => { const r = e.getBoundingClientRect(); return [r.top + scrollY, r.height]; }")
    seen = []
    for frac in (0.0, 0.25, 0.5):
        pg.evaluate(f"window.scrollTo(0, {card[0] + card[1] * frac})")
        time.sleep(0.3)
        r = pg.eval_on_selector("#libAdd", "e => { const r = e.getBoundingClientRect(); return [r.top, r.bottom, r.height]; }")
        seen.append(r)
    check(card[1] > 844 and all(r[0] >= 0 and r[1] <= 844 and r[2] >= 44 for r in seen),
          f"'Add (2)' stays on screen (>= 44 px, above the bottom edge) while scrolling the {int(card[1])} px picker {seen}")
    shot(pg, "t1016-sticky-add-390x844.png")
    axe(pg, "/new picker")
    pg.click("#libAdd")
    wait_until(lambda: "Added 2" in (pg.text_content("#msg") or ""), 30)
    check("Added 2" in pg.text_content("#msg"), "both Find picks are added")
    url = make_share(pg, "find")
    check(len(zip_calls) == 1, f"the NUC zipped the Find picks (/api/library/find/zip called {len(zip_calls)}x)")
    shot(pg, "t1016-find-done-390x844.png")
    recipient(b, url, {"Trip-Report.pdf": (FX / "nas" / "Trip-Report.pdf").read_bytes(),
                       "song.mp3": (FX / "pi" / "song.mp3").read_bytes()}, "find", "Trip-Report.pdf")
    # (4) two files from this device -> zip.js in the browser
    pg.click("#again")
    zip_calls.clear()
    pg.set_input_files("#file", [str(FX / "local" / "local-a.png"), str(FX / "local" / "local-b.pdf")])
    url2 = make_share(pg, "local")
    check(not zip_calls, "files from this device are zipped in the browser (no /find/zip call)")
    recipient(b, url2, {"local-a.png": (FX / "local" / "local-a.png").read_bytes(),
                        "local-b.pdf": (FX / "local" / "local-b.pdf").read_bytes()}, "local", "local-a.png")
    b.close()
print("ALL PASS" if not fails else f"{fails} FAILED")
sys.exit(1 if fails else 0)
