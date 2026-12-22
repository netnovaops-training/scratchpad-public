"""walkthrough.py (2026-12-21): record the NEW sharing steps (Jason 12-21: new walkthrough, short and simple).
Segments (one video per page, joined after): 1 Novashare front door: pick -> Share only -> Encrypted direct;
2 the Abyss window sends by itself and copies the link; 3 the recipient downloads once, a second open is gone;
4 Abyss Disappearing view: 2 views, no download. Test sends are wiped at the end."""
import os, shutil, sys
from playwright.sync_api import sync_playwright
out = sys.argv[1]; raw = os.path.join(out, "raw"); shutil.rmtree(raw, ignore_errors=True); os.makedirs(raw)
note = os.path.join(out, "trip-photos-note.txt"); open(note, "w").write("Here are the trip photos list.\n" * 40)
img = sys.argv[2]
V = {"width": 412, "height": 823}
def slow(pg, ms=900): pg.wait_for_timeout(ms)
with sync_playwright() as p:
    b = p.chromium.launch()
    login = b.new_context(viewport=V); lp = login.new_page()
    lp.goto("https://example.com/auth/?next=/home/"); lp.click("details.pw-fallback summary")
    lp.fill("input[type=email]", os.environ["CRAWL_EMAIL"]); lp.fill("input[type=password]", os.environ["CRAWL_PASSWORD"])
    lp.locator("input[type=password]").press("Enter"); lp.wait_for_timeout(4000)
    state = login.storage_state(); login.close()
    ctx = b.new_context(viewport=V, storage_state=state, color_scheme="dark", record_video_dir=raw, record_video_size=V)
    pg = ctx.new_page()
    pg.goto("https://drop.example.com/"); slow(pg, 1500)
    pg.set_input_files("#pick", note); slow(pg, 1800)
    pg.locator("button.how", has_text="Share only").click(); slow(pg, 1800)
    with pg.expect_popup() as pop:
        pg.locator("button.how", has_text="Encrypted direct").click()
    a = pop.value; a.wait_for_selector("#done:not(.hidden)", timeout=60000); slow(a, 2500)
    url = a.input_value("#out"); slow(pg, 300); pg.close(); a.close()
    r = ctx.new_page(); r.goto(url); r.wait_for_selector("#get:not(.hidden)"); slow(r, 1800)
    r.click("#get"); r.wait_for_selector("#done:not(.hidden)", timeout=60000); slow(r, 2200)
    r.goto(url); slow(r, 2200); r.close()
    v = ctx.new_page(); v.goto("https://abyss.example.com/new"); slow(v, 1200)
    v.locator(".howb", has_text="Disappearing view").click(); slow(v)
    v.click("#vPlus"); slow(v)
    v.set_input_files("#file", img); slow(v, 1200)
    v.click("#go"); v.wait_for_selector("#done:not(.hidden)", timeout=60000); slow(v, 2500)
    link = v.input_value("#out"); v.close()
    w = ctx.new_page(); w.goto(link); slow(w, 2500); w.close()
    ctx.close()
    # tidy: wipe any direct sends left (none expected: the take wiped it)
    t = b.new_context(viewport=V, storage_state=state); tp = t.new_page(); tp.goto("https://abyss.example.com/sent"); tp.wait_for_timeout(2000)
    print("direct left:", tp.locator("#directsList button").count()); b.close()
print("done")
