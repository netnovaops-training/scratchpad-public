#!/usr/bin/env python3
"""patch_capital.py IN OUT -- Capital District page redesign (2026-11-29, plan wondrous-tickling-pine).

Takes the live tour/capital/index.html and makes:
  * Saratoga race-day theme: dirt-track brown, Saratoga gold, silks orange, dust-colored cards, bus-blue links.
  * A canvas hero: horses and jockeys racing for the wire, dust blowing back, a tote board ticking the pool up,
    a blue city bus parked past the rail. Still frame for reduced motion; pauses off screen / hidden tab.
  * Real ARIA tabs for the page's parts (This week, Always on, Places to go, Support, Calendar), roving tabindex,
    arrow/Home/End keys, tab kept in the URL hash.
  * A Support tab: help lines, AA + NA meetings (support.json, lazy-loaded) with filters and counts, groups and
    classes; saved meetings in this browser only.
  * Expiry on the page: events past their end (or start + 3 h) and any item past valid_until are hidden.
Every replace is checked (assert), so a changed live page fails loudly instead of half-patching.
"""
import sys
from pathlib import Path

src, dst = Path(sys.argv[1]), Path(sys.argv[2])
s = src.read_text(encoding="utf-8")
HERE = Path(__file__).resolve().parent


def rep(a, b, count=1):
    global s
    n = s.count(a)
    assert n == count, f"expected {count} of {a[:60]!r}, found {n}"
    s = s.replace(a, b)


# ---------- tokens ----------
rep('<meta name="theme-color" content="#1C2731">', '<meta name="theme-color" content="#2B1A0E">')
# easier reading: applied before first paint (no flash); saved choice, else the phone's "increase contrast" setting
rep('<title>This Week in the Capital District</title>', '<title>This Week in the Capital District</title>\n<script>try{var r=localStorage.getItem("tour-read");if(r==="easy"||(!r&&matchMedia("(prefers-contrast: more)").matches))document.documentElement.dataset.read="easy"}catch(e){}</script>')
rep('''  /* Capital District: Hudson slate night, Troy brick, autumn gold, river teal; Alfa Slab One = painted brick-warehouse signs */
  --bg: #1C2731; --card: #2A3A47; --deep: #131B22; --fg: #F6F1E7; --dim: #D3DCE3; --edge: #6F8597;
  --hot: #F2B84B; --link: #8CD3E3; --stub: #C9573F; --paper: #F6F1E7; --on-light: #1C2731;
  --ink-link: #8A2E1C; --ink-dim: #3E4C57; --reel-bg: #111; --reel-fg: #F2B84B; --reel-big: #F2B84B; --reel-edge: #3E4C57; --reel-r: 6px;
  --sign-bg: linear-gradient(#8E3B2B, #6E2C21);
  --machine-bg: #131B22;
  --machine-ring: 0 0 0 4px #1C2731, 0 0 0 6px #6F8597;
  --go-bg: #F2B84B; --go-shadow: 0 5px 0 #A9761C;
  --glow: 0 3px 0 #4A1C14; --glow-sm: none;
  --map-bg: repeating-linear-gradient(0deg, #24323D 0 16px, #273642 16px 32px);''',
'''  /* Capital District, 2026-11-29: Saratoga race day. Dirt track at dusk, Saratoga gold, silks orange, dust-colored
     cards, CDTA bus blue for links. Alfa Slab One = the racing program and the painted grandstand signs. */
  --bg: #2B1A0E; --card: #DCC6A0; --card-fg: #2B1A0E; --card-dim: #5A4129; --card-link: #1D4C8A; --ctl: #3D2817;
  --deep: #1E1208; --fg: #FBF1DE; --dim: #E8D4B2; --edge: #9C7A52;
  --hot: #F2A20C; --link: #A7C7F5; --stub: #E0661B; --paper: #F3E2BF; --on-light: #2B1A0E; --burnt: #9E3F0E;
  --ink-link: #1D4C8A; --ink-dim: #5A4129; --reel-bg: #120B05; --reel-fg: #F2A20C; --reel-big: #FFC23D; --reel-edge: #5A4129; --reel-r: 4px;
  --sign-bg: linear-gradient(#3A2212, #2B1A0E);
  --machine-bg: #120B05;
  --machine-ring: 0 0 0 4px #2B1A0E, 0 0 0 6px #9C7A52;
  --go-bg: #F2A20C; --go-shadow: 0 5px 0 #9E5A06;
  --glow: 0 3px 0 #5A2408; --glow-sm: none;
  --map-bg: repeating-linear-gradient(0deg, #3D2817 0 16px, #442D1A 16px 32px);''')

# ---------- extra CSS ----------
CSS = (HERE / "capital_extra.css").read_text(encoding="utf-8")
rep("</style>\n\n</head>", CSS + "</style>\n\n</head>")

# ---------- hero: race canvas replaces the skyline ----------
a = s.index('  <svg viewBox="0 0 400 90" aria-hidden="true" focusable="false">')
b = s.index("</svg>\n</header>") + len("</svg>")
s = s[:a] + '''  <figure class="race">
    <canvas id="race" width="760" height="300" aria-hidden="true"></canvas>
    <button type="button" class="pause" id="race-pause" aria-pressed="false">Pause the race</button>
    <figcaption class="sr">Drawing: horses and jockeys racing for the finish at a Saratoga-style track, dust blowing back, a blue city bus past the rail.</figcaption>
  </figure>''' + s[b:]
rep('<header class="sign ">', '<header class="sign racing">')

# ---------- tabs ----------
rep('<div class="wx" id="wx" aria-label="Weather"></div>\n',
    '<div class="wx" id="wx" aria-label="Weather"></div>\n\n<div class="mtabs" id="mtabs" role="tablist" aria-label="Parts of this guide"></div>\n'
    '<section class="panel" id="p-week" role="tabpanel" aria-labelledby="t-week" tabindex="0">\n')
rep('<h2 id="always">Always on</h2>', '</section>\n<section class="panel" id="p-always" role="tabpanel" aria-labelledby="t-always" tabindex="0" hidden>\n<h2 id="always">Always on</h2>')
rep('<h2 id="eat">Places to go</h2>', '</section>\n<section class="panel" id="p-places" role="tabpanel" aria-labelledby="t-places" tabindex="0" hidden>\n<h2 id="eat">Places to go</h2>')
SUPPORT = (HERE / "capital_support.html").read_text(encoding="utf-8")
HELP = (HERE / "capital_help.html").read_text(encoding="utf-8")   # step 4 (T1106)
rep('<div id="calsec">', '</section>\n' + SUPPORT + HELP + (HERE / "capital_forms.html").read_text(encoding="utf-8") + '<section class="panel" id="p-cal" role="tabpanel" aria-labelledby="t-cal" tabindex="0" hidden>\n<div id="calsec">')
rep('</div>\n<p class="note" id="foot"></p>', '</div>\n</section>\n<p class="note" id="foot"></p>')

# ---------- theme words: tote board instead of departures board ----------
rep('"machine": "Next departure", "machineLede": "Like the board at Albany-Rensselaer station: tap and it posts an outing for you this week.", '
    '"button": "Post my next outing", "spinning": "Updating the board…", "winIdle": "Tap the gold button to post an outing.", "winTag": "Now boarding"',
    '"machine": "The tote board", "machineLede": "Like the board in the Saratoga infield: tap and it calls an outing for you this week.", '
    '"button": "Call the race", "spinning": "And they\'re off…", "winIdle": "Tap the gold button and the board calls a winner.", "winTag": "Winner"')

# ---------- expiry: never show what is over ----------
rep("const ev = DATA.events, ORDER = Object.keys(T.colors);",
    "// 2026-11-29: data is only kept while valid. valid_until wins; else an event is over 3 h after it starts.\n"
    "const alive = x => x.valid_until ? new Date(x.valid_until) > Date.now() : !x.when || new Date(x.end || x.when).getTime() + 3 * 36e5 > Date.now();\n"
    "const ev = DATA.events.filter(alive), ORDER = Object.keys(T.colors);")

# ---------- JS: tabs, support, race ----------
JS = (HERE / "capital_extra.js").read_text(encoding="utf-8")
rep("show();\n$(\"copy\")", "show();\n" + JS + "\n$(\"copy\")")

dst.write_text(s, encoding="utf-8")
print("ok", dst, len(s))
