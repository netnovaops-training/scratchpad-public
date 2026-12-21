#!/usr/bin/env python3
"""patch_split.py IN_PAGE OUTDIR -- step 2 (2026-11-29): one page per part.

IN_PAGE is the single page made by patch_capital.py (step 1 layout: ARIA tabs on one page). This turns it into
OUTDIR/index.html (This week) and OUTDIR/<part>/index.html for always, places, support, cal:
  * the tablist becomes a <nav> of links (capital_extra.js draws them with aria-current="page"),
  * panels lose their tab roles; CSS shows only the part named by <body data-part>,
  * fonts and data load by absolute path, and each page fetches only the data files its part uses.
Every replace is checked, so a changed input fails loudly.
"""
import sys
from pathlib import Path

src, outdir = Path(sys.argv[1]), Path(sys.argv[2])
s = src.read_text(encoding="utf-8")


def rep(a, b):
    global s
    n = s.count(a)
    assert n == 1, f"expected 1 of {a[:70]!r}, found {n}"
    s = s.replace(a, b)


rep('<div class="mtabs" id="mtabs" role="tablist" aria-label="Parts of this guide"></div>\n<section class="panel" id="p-week" role="tabpanel" aria-labelledby="t-week" tabindex="0">',
    '<nav class="mtabs" id="mtabs" aria-label="Parts of this guide"></nav>\n<main>\n<section class="panel" id="p-week">')
for k in ("always", "places", "support", "cal"):
    rep(f'<section class="panel" id="p-{k}" role="tabpanel" aria-labelledby="t-{k}" tabindex="0" hidden>', f'<section class="panel" id="p-{k}">')
rep('</div>\n</section>\n<p class="note" id="foot"></p>', '</div>\n</section>\n</main>\n<p class="note" id="foot"></p>')
rep('<link rel="stylesheet" href="../fonts/fonts.css">', '<link rel="stylesheet" href="/fonts/fonts.css">')
rep('  const [e, o, n, w, p] = await Promise.all(["events.json", "ongoing.json", "news.json", "weather.json", "places.json"].map(j));',
    '  const B = new URL(THEME.ics).pathname.replace(/[^/]+$/, ""), P = document.body.dataset.part || "week";\n'
    '  const NEED = {week: "weather", places: "places"}[P] || "";  // places.json is 330 KB: only its page loads it\n'
    '  // events, ongoing and news load everywhere: the page script builds its menus from them on every page (an empty\n'
    '  // ongoing list broke the Support page, "reading 0", 2026-11-29 sandbox)\n'
    '  const ALL = "events ongoing news " + NEED;\n'
    '  const [e, o, n, w, p] = await Promise.all(["events", "ongoing", "news", "weather", "places"].map(f => ALL.split(" ").includes(f) ? j(B + f + ".json") : null));')

TITLES = {"week": None, "always": "Always on", "places": "Places to go", "support": "Support", "help": "Food and help", "forms": "Forms", "cal": "Calendar"}
outdir.mkdir(parents=True, exist_ok=True)
for part, name in TITLES.items():
    page = s.replace("<body>", f'<body data-part="{part}">', 1)
    if name:
        page = page.replace("<title>This Week in the Capital District</title>", f"<title>{name}: Capital District guide</title>", 1)
    d = outdir if part == "week" else outdir / part
    d.mkdir(exist_ok=True)
    (d / "index.html").write_text(page, encoding="utf-8")
print("ok", outdir, len(s))
