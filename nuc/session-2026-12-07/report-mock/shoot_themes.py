"""shoot_themes.py - screenshot every ticket-report design version so Jason can choose later (2026-12-07).

Usage: py -3.14 shoot_themes.py BUILDS_DIR OUT_DIR
BUILDS_DIR holds the built pages (report-1060.html, pro/, mag/, mag2/, mag3/, honeycomb-bars.html); OUT_DIR gets
<version>/NN-name-{phone,desktop}.jpg plus index.html (a gallery of every shot, grouped by version).
Phone = 412x880 at scale 2, desktop = 1366x900. Ticket P2-UI-ticket-pages-theme-garden-edition-night, part 1.
OUTCOME 2026-12-07: run once over the five versions; see OUT_DIR/index.html.
"""
import html
import io
import pathlib
import sys

from PIL import Image
from playwright.sync_api import sync_playwright

B = pathlib.Path(sys.argv[1]).resolve()
OUT = pathlib.Path(sys.argv[2]).resolve()
SIZES = {"phone": dict(viewport={"width": 412, "height": 880}, device_scale_factor=2, is_mobile=True, has_touch=True),
         "desktop": dict(viewport={"width": 1366, "height": 900})}
shots = []   # (version, file, caption)
errors = []


def save(pg, version, nn, name, size, caption, full=False, el=None):
    """Screenshot (viewport, full page or one element) -> JPEG (max 1400 px wide) under OUT/version/."""
    d = OUT / version
    d.mkdir(parents=True, exist_ok=True)
    png = (pg.locator(el).first.screenshot() if el else pg.screenshot(full_page=full))
    im = Image.open(io.BytesIO(png)).convert("RGB")
    if im.width > 1400:
        im = im.resize((1400, round(im.height * 1400 / im.width)), Image.LANCZOS)
    if im.height > 9000:
        im = im.crop((0, 0, im.width, 9000))
    f = d / f"{nn:02d}-{name}-{size}.jpg"
    im.save(f, quality=84)
    shots.append((version, f.relative_to(OUT).as_posix(), f"{caption} ({size})"))


def page(b, size, url):
    pg = b.new_page(**SIZES[size])
    pg.on("pageerror", lambda e: errors.append(f"{url}: {e}"))
    pg.goto(url)
    pg.wait_for_timeout(1800)
    return pg


def scroll_to(pg, sel, inside=None):
    if inside:
        pg.evaluate(f"""()=>{{const p=document.querySelector('{inside}'), e=p.querySelector('{sel}');
          if(e) p.scrollTop += e.getBoundingClientRect().top - 70;}}""")
    else:
        pg.evaluate(f"()=>document.querySelector('{sel}')?.scrollIntoView({{block:'start'}})")
    pg.wait_for_timeout(700)


with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-gl=angle", "--enable-webgl"])
    for size in SIZES:
        # 1. the very first report (T-1060): story header, security then-and-now, page speed held at 100
        u = (B / "report-1060.html").as_uri()
        pg = page(b, size, u)
        save(pg, "1-first-report-1060", 1, "header", size, "First report: header and battle line")
        for nn, sid, cap in [(2, "#bl", "Battle line"), (3, "#story", "How it went"), (4, "#sec", "Security: then and now"),
                             (5, "#spd", "Page speed held at the top (100 scores, before/after dots)"),
                             (6, "#time", "Time and effort"), (7, "#next", "What finishes the job")]:
            scroll_to(pg, sid)
            save(pg, "1-first-report-1060", nn, sid[1:], size, cap)
        save(pg, "1-first-report-1060", 8, "full", size, "Whole page", full=True)
        for nn, sel, cap in [(9, ".patches", "Badges close-up: earned (green) and still open (red), e.g. 100 page speed, security"),
                             (10, ".stats", "Header stats close-up")]:
            if pg.locator(sel).count():
                pg.locator(sel).first.scroll_into_view_if_needed(); pg.wait_for_timeout(500)
                save(pg, "1-first-report-1060", nn, sel[1:] + "-closeup", size, cap, el=sel)
        pg.close()

        # 2. pro mode: sliding doors, bracket, characters, black-and-white
        u = (B / "pro" / "index.html").as_uri()
        pg = page(b, size, u)
        save(pg, "2-pro-doors", 1, "doors", size, "Pro mode: sliding doors, % seams")
        pg.locator(".door").nth(1).hover() if size == "desktop" else pg.locator(".door").nth(1).tap()
        pg.wait_for_timeout(600)
        save(pg, "2-pro-doors", 2, "bracket", size, "D4: bracket pulled down from a door")
        save(pg, "2-pro-doors", 3, "full", size, "Whole page", full=True)
        pg.close()
        pg = page(b, size, u + "?print=1")
        save(pg, "2-pro-doors", 4, "black-white", size, "Black-and-white print view (light grey veils)", full=True)
        pg.close()

        # 3. magazine, cyberpunk: tags, flip to the back, security + speed backs, console
        u = (B / "mag" / "index.html").as_uri()
        pg = page(b, size, u)
        save(pg, "3-magazine-cyberpunk", 1, "cover", size, "Magazine: cover, tag chips (M1), pages")
        pg.locator("#tags [data-k] >> nth=3").click(); pg.wait_for_timeout(700)
        save(pg, "3-magazine-cyberpunk", 2, "tag-filter", size, "M1: #security tag filter on")
        pg.locator("#tags [data-k] >> nth=0").click(); pg.wait_for_timeout(400)
        scroll_to(pg, "#index")
        save(pg, "3-magazine-cyberpunk", 3, "everything-done", size, "M2: everything that was done")
        for nn, i, cap in [(4, 2, "Security back: CVE/CWE, severity, before/after, steps"), (5, 3, "Speed back: scores and the code diff"),
                           (6, 1, "Programming back: scripts and minutes")]:
            pg.evaluate(f"openReader({i})"); pg.wait_for_timeout(2600)
            save(pg, "3-magazine-cyberpunk", nn, f"back-{i}", size, cap)
            pg.evaluate("closeReader()"); pg.wait_for_timeout(900)
        pg.close()

        # 4. premium: lift, preview, doorway of light, page
        u = (B / "mag2" / "index.html").as_uri()
        pg = page(b, size, u)
        save(pg, "4-premium", 1, "cover", size, "Premium: graphite cover")
        pg.evaluate("openPage(2)")
        for nn, ms, cap in [(2, 1300, "Opening: preview"), (3, 1950, "Opening: doorway of light"), (4, 4300, "Inside page (security)")]:
            pg.wait_for_timeout(ms - (0 if nn == 2 else prev)); prev = ms
            save(pg, "4-premium", nn, f"open-{nn}", size, cap)
        pg.close()

        # 5. garden edition, Pure mode and Nova mode: every page banner + big badges + rank badges, graphs, entries
        u = (B / "mag3" / "index.html").as_uri()
        for mode, q in [("pure", ""), ("nova", "?nova=1")]:
            v = f"5-garden-{mode}"
            pg = page(b, size, u + q)
            if mode == "pure":
                save(pg, v, 1, "cover", size, "Garden cover: tag chips, doors")
                if size == "desktop":
                    pg.hover(".page >> nth=1"); pg.wait_for_timeout(500)
                    save(pg, v, 2, "bracket", size, "D4: gold bracket card on hover")
                    pg.mouse.move(5, 5)
                scroll_to(pg, "#index")
                save(pg, v, 3, "everything-done", size, "M2: everything that was done")
            names = ["troubleshoot", "fix", "security", "speed", "brainstorm"]
            for i, n in enumerate(names):
                pg.evaluate(f"openPage({i})"); pg.wait_for_timeout(4500)
                save(pg, v, 10 + i * 4, f"{n}-banner", size, f"{n}: banner, big badges (G3), rank badges (G4) - {mode.title()} mode")
                scroll_to(pg, ".graph", "#paper")
                save(pg, v, 11 + i * 4, f"{n}-graphs", size, f"{n}: graph cards (G6) - {mode.title()} mode")
                scroll_to(pg, ".item", "#paper")
                save(pg, v, 12 + i * 4, f"{n}-entry", size, f"{n}: first entry in depth - {mode.title()} mode")
                scroll_to(pg, ".src", "#paper")
                save(pg, v, 13 + i * 4, f"{n}-worklog", size, f"{n}: M6 work-log lines and log console - {mode.title()} mode")
                pg.evaluate("closePage()"); pg.wait_for_timeout(2300)
            pg.close()
        pg = page(b, size, u + "?print=1")
        save(pg, "5-garden-pure", 40, "print", size, "Print: black-and-white, bracket row, every page in full", full=True)
        pg.close()

        # 6. honeycomb shader bar graph (WebGL)
        pg = page(b, size, (B / "honeycomb-bars.html").as_uri())
        pg.wait_for_timeout(2500)
        save(pg, "6-honeycomb-shader", 1, "bars", size, "Live 3D honeycomb bar graph")
        pg.close()
    b.close()

# gallery page
groups = {}
for v, f, cap in shots:
    groups.setdefault(v, []).append((f, cap))
body = "".join(f"<h2>{html.escape(v)}</h2><div class=g>" + "".join(
    f'<figure><a href="{f}"><img loading=lazy src="{f}" alt=""></a><figcaption>{html.escape(c)}</figcaption></figure>' for f, c in items)
    + "</div>" for v, items in groups.items())
(OUT / "index.html").write_text(f"""<!DOCTYPE html><html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>Ticket report designs: screenshots</title><style>body{{margin:0;padding:24px;background:#14121a;color:#ece8f2;font:15px/1.5 system-ui,sans-serif}}
h1{{font-weight:600}}h2{{margin:40px 0 12px;font-weight:500;border-top:1px solid #c9a75e66;padding-top:16px}}
.g{{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:16px}}figure{{margin:0}}
img{{width:100%;height:240px;object-fit:cover;object-position:top;border:1px solid #c9a75e55;border-radius:8px;background:#000}}
figcaption{{font-size:13px;color:#b9b3cc;margin-top:6px}}</style>
<h1>Ticket report designs, 2026-12-07</h1><p>Every version, phone and desktop. Tap a picture for full size.</p>{body}</html>""", encoding="utf-8")
print(len(shots), "shots;", len(errors), "page errors")
for e in errors[:10]:
    print(" ", e)
