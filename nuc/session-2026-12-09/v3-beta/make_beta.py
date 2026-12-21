"""make_beta.py - part 3/7: /home-beta + theme template (P2-UI-home-beta-page-theme-boilerplate-home), 2026-12-09.

Reads the LIVE /home files (index.html, home.js, home.css) from SRC and writes the beta set to OUT:
  OUT/index.html, OUT/home.js, OUT/home.css      the live page with the changes below
  OUT/themes/<name>.css                          one file per theme (the template; see TEMPLATE below)

Changes against live:
  1. home.css loses its palette blocks (horizon/grove/harbor/aurora/ember, dark + light). It keeps a small :root base
     (status colours, shadow, the --hero default) and reads two new theme slots: --hero (header background) and
     --particle (shooting-star colour).
  2. themes/: deep-space (NEW, the home theme: black hole, Interstellar orange/yellow with a purple edge), horizon,
     aurora, grove. Harbor and ember retire: a saved or server-sent harbor/ember shows as horizon.
  3. Theme picker: small pills in the header bar; each pill's dot carries data-theme=<name>, so it is drawn with that
     theme's own tokens (a true tiny preview). Chosen pill: outlined + aria-pressed. Saved in localStorage
     "home-theme" (per browser; per person on the server comes at go-live via home_v2.py CONFIG "themes").
     Default with nothing saved: owner -> deep-space, everyone else -> the server's theme (mapped).
  4. A "Live page" link back to /home/, title "Home (beta)", assets ?v=b1.
Run: python make_beta.py <SRC dir> <OUT dir>     (re-run from fresh live copies; it asserts every anchor it edits)
"""
import re
import sys
from pathlib import Path

SRC, OUT = Path(sys.argv[1]), Path(sys.argv[2])
(OUT / "themes").mkdir(parents=True, exist_ok=True)


def sub1(text, old, new, what):
    """Replace exactly one occurrence of old, or stop with the anchor name (live file changed under us)."""
    n = text.count(old)
    assert n == 1, f"{what}: expected 1 match, found {n}"
    return text.replace(old, new)


TEMPLATE = """/* themes/{name}.css - /home theme "{label}" (template v1, 2026-12-09, part 3/7).
   Every theme file fills the same slots, nothing else:
     palette   --bg --bg-2 --surface --surface-2 --line --ink --ink-2 --ink-3 --accent --flare --ring-a --ring-b --unknown
               (dark block, then the same names in the light block; ink-3 on surface must stay >= 4.5:1)
     --hero    the header background (any background layers; the last should be the bg-2 -> bg gradient)
     --particle the colour of the header's moving bits (shooting stars here; part 5 themes may restyle .shoot)
   Selectors use [data-theme="{name}"] so the picker's preview dot (an element with the same attribute) gets the same
   tokens. Motion, layout and cards live in home.css and are the same for every theme. {note} */
"""


def theme(name, label, note, dark, light, hero, particle, default=False):
    sel = (':root, ' if default else '') + f'[data-theme="{name}"]'
    lsel = (':root, ' if default else '') + f'[data-theme="{name}"]'
    return (TEMPLATE.format(name=name, label=label, note=note)
            + f"{sel} {{\n  color-scheme: dark;\n  {dark}\n  --hero: {hero};\n  --particle: {particle[0]};\n}}\n"
            + f"@media (prefers-color-scheme: light) {{\n  {lsel} {{\n    color-scheme: light;\n    {light}\n"
            + f"    --hero: linear-gradient(180deg, var(--bg-2), var(--bg));\n    --particle: {particle[1]};\n  }}\n}}\n")


BASE_HERO = "linear-gradient(180deg, var(--bg-2), var(--bg))"
THEMES = {
    "deep-space": theme(
        "deep-space", "Deep Space", "The home theme (spec 11-28): black, accretion orange and yellow, a purple edge.",
        "--bg: #050306; --bg-2: #0c0710; --surface: #130c16; --surface-2: #1c1220; --line: #33213a;\n"
        "  --ink: #fbf1e6; --ink-2: #cdbcc8; --ink-3: #a896a8;\n"
        "  --accent: #ffa44f; --flare: #ffd66b; --ring-a: #ff8a3d; --ring-b: #a06cf0; --unknown: #a896a8;",
        "--bg: #f8f2ec; --bg-2: #f0e6dc; --surface: #ffffff; --surface-2: #fbf7f2; --line: #e6d6c8;\n"
        "    --ink: #1d1018; --ink-2: #4e3a46; --ink-3: #66525e;\n"
        "    --accent: #a2470a; --flare: #6a3fcf; --ring-a: #ff8a3d; --ring-b: #9b6cf0; --unknown: #66525e;",
        "radial-gradient(70rem 26rem at 88% -6%, color-mix(in oklab, var(--ring-a) 13%, transparent), transparent 70%), "
        + BASE_HERO, ("#ffe2b8", "#b4500e"), default=True),
    "horizon": theme(
        "horizon", "Horizon", "Was the live default until 12-09 (violet with an orange ring).",
        "--bg: #07050d; --bg-2: #0e0a1a; --surface: #120d1f; --surface-2: #1a1430; --line: #2c2346;\n"
        "  --ink: #f1ecff; --ink-2: #bdb3da; --ink-3: #9a90b6;\n"
        "  --accent: #b388ff; --flare: #ff8a3d; --ring-a: #ff8a3d; --ring-b: #b388ff; --unknown: #9a90b6;",
        "--bg: #f4f1fa; --bg-2: #ebe5f6; --surface: #ffffff; --surface-2: #f6f3fc; --line: #ddd4ee;\n"
        "    --ink: #17112a; --ink-2: #4b4266; --ink-3: #635a7e;\n"
        "    --accent: #6a3fcf; --flare: #b4500e; --ring-a: #ff8a3d; --ring-b: #9b6cf0; --unknown: #635a7e;",
        BASE_HERO, ("#dfe7ff", "#6a3fcf")),
    "aurora": theme(
        "aurora", "Aurora", "Polar night: green light, violet edge.",
        "--bg: #04090c; --bg-2: #08131a; --surface: #0c1a20; --surface-2: #12242c; --line: #1f3a42;\n"
        "  --ink: #e9f7f3; --ink-2: #a9cbc2; --ink-3: #88aca3;\n"
        "  --accent: #7ef0c4; --flare: #c58cff; --ring-a: #7ef0c4; --ring-b: #8a9dff; --unknown: #88aca3;",
        "--bg: #eef6f4; --bg-2: #e1efeb; --surface: #ffffff; --surface-2: #f3f9f7; --line: #cfe2dc;\n"
        "    --ink: #0b1d19; --ink-2: #3a5650; --ink-3: #506c66;\n"
        "    --accent: #0b6b52; --flare: #6b3fc4; --ring-a: #3fcf9b; --ring-b: #8a9dff; --unknown: #506c66;",
        "linear-gradient(170deg, color-mix(in oklab, var(--ring-a) 9%, transparent), transparent 45%), " + BASE_HERO,
        ("#c9ffe9", "#0b6b52")),
    "grove": theme(
        "grove", "Grove", "Evening woods: warm lamp light, green.",
        "--bg: #060b09; --bg-2: #0b130f; --surface: #101a15; --surface-2: #16231c; --line: #24382d;\n"
        "  --ink: #eef6ef; --ink-2: #b6c8bb; --ink-3: #93a899;\n"
        "  --accent: #f0b46b; --flare: #9fd6a3; --ring-a: #f0b46b; --ring-b: #6fbf86; --unknown: #93a899;",
        "--bg: #f1f5f0; --bg-2: #e6eee4; --surface: #ffffff; --surface-2: #f5f8f3; --line: #d3e0d2;\n"
        "    --ink: #13201a; --ink-2: #3f5446; --ink-3: #566b5d;\n"
        "    --accent: #95500c; --flare: #2f7240; --ring-a: #f0a34b; --ring-b: #6fbf86; --unknown: #566b5d;",
        BASE_HERO, ("#f6e7a0", "#95500c")),
}
for n, css in THEMES.items():
    (OUT / "themes" / f"{n}.css").write_text(css, encoding="utf-8", newline="\n")

# ---- home.css: palette blocks out, base + slots in --------------------------------------------------------------
css = (SRC / "home.css").read_text(encoding="utf-8")
start = css.index("/* ---------- tokens: dark first")
end = css.index("/* ---------- base ---------- */")
BASE = """/* ---------- tokens: the base only (beta, 12-09). Palettes are in themes/<name>.css, one file per theme. ----------
   Status colours and the shadow are the same for every theme; a theme may still override them. */
:root {
  color-scheme: dark;
  --ok: #5fd3a6; --warn: #f2b441; --bad: #ff6b85;
  --shadow: 0 1px 0 rgb(255 255 255 / .04) inset, 0 12px 28px -14px rgb(0 0 0 / .8);
  --hero: linear-gradient(180deg, var(--bg-2), var(--bg)); --particle: #dfe7ff;
}
@media (prefers-color-scheme: light) {
  :root {
    color-scheme: light;
    --ok: #18794f; --warn: #8a5600; --bad: #c0243e;
    --shadow: 0 1px 2px rgb(40 20 80 / .06), 0 10px 24px -16px rgb(40 20 80 / .35);
  }
}

"""
css = css[:start] + BASE + css[end:]
css = sub1(css, "  background: linear-gradient(180deg, var(--bg-2), var(--bg)); border-bottom: 1px solid var(--line); }",
           "  background: var(--hero); border-bottom: 1px solid var(--line); }", ".top background")
css = sub1(css, "  linear-gradient(180deg, var(--bg-2), var(--bg)); }\n@media (prefers-color-scheme: light) { .lensing .top { background: linear-gradient(180deg, var(--bg-2), var(--bg)); } }",
           "  var(--hero); }\n@media (prefers-color-scheme: light) { .lensing .top { background: var(--hero); } }", ".lensing .top")
css = sub1(css, "border-radius: 1px; background: #dfe7ff; opacity: 0;", "border-radius: 1px; background: var(--particle); opacity: 0;", ".shoot")
css = sub1(css, "   Themes: the base comes from the person (data-theme on <html>: horizon = Jason, grove = family,\n",
           "   Themes (beta 12-09): palettes in themes/<name>.css; the person picks one with the pills in the header.\n"
           "   Was: the base comes from the person (data-theme on <html>: horizon = Jason, grove = family,\n", "header comment")
css += """
/* ---------- theme picker (beta, 12-09): small pills, each dot a live preview of its theme ---------- */
.themes { display: flex; flex-wrap: wrap; gap: .5rem; align-items: center; margin: 0; padding: 0; border: 0; }
.themes legend { float: left; margin-right: .25rem; color: var(--ink-2); font-size: .9375rem; }
.tpill { display: inline-flex; align-items: center; gap: .5rem; min-height: 2.75rem; padding: .35rem .85rem .35rem .45rem;
  border-radius: 999px; border: 1px solid var(--line); background: color-mix(in oklab, var(--surface) 70%, transparent);
  color: var(--ink); font: inherit; font-size: .875rem; cursor: pointer; }
.tpill:hover { border-color: color-mix(in oklab, var(--accent) 60%, var(--line)); }
.tpill:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
.tpill[aria-pressed="true"] { border-color: var(--accent); box-shadow: 0 0 0 1px var(--accent) inset; }
.tpill .sw { width: 1.75rem; height: 1.75rem; border-radius: 50%; flex: none; position: relative;
  background: radial-gradient(circle at 50% 50%, var(--bg) 0 34%, transparent 36%),
    conic-gradient(from 200deg, var(--ring-a), var(--ring-b), var(--accent), var(--ring-a));
  box-shadow: 0 0 0 1px var(--line); }
.tpill .sw::after { content: ""; position: absolute; inset: 0; border-radius: 50%;
  background: radial-gradient(circle at 70% 28%, var(--particle) 0 1.5px, transparent 2px); }
.live-link { color: var(--ink-2); font-size: .9375rem; }
"""
(OUT / "home.css").write_text(css, encoding="utf-8", newline="\n")

# ---- home.js: theme pick + picker ----------------------------------------------------------------------------------
js = (SRC / "home.js").read_text(encoding="utf-8")
OLD_TC = """    const TC = { horizon: ["#07050d", "#f4f1fa"], grove: ["#060b09", "#f1f5f0"], harbor: ["#050a0e", "#eff5f8"],
                 aurora: ["#04090c", "#eef6f4"], ember: ["#0b0605", "#f8f1ee"] };
    if (TC[d.theme]) {
      const changed = root.dataset.theme !== d.theme;
      root.dataset.theme = d.theme;
      $("tc-dark").content = TC[d.theme][0]; $("tc-light").content = TC[d.theme][1];  // the phone's bar matches the page
      if (changed) lens.colors();
    }"""
NEW_TC = """    themes.server = d.theme; themes.owner = d.role === "owner";
    themes.apply(themes.pick());"""
js = sub1(js, OLD_TC, NEW_TC, "TC block")
THEME_MOD = """
  /* ---------- themes (beta 12-09, part 3/7): the picker + applying one ----------
     Palettes live in themes/<name>.css. The choice is kept in this browser (localStorage "home-theme"); with none
     saved the owner gets Deep Space (the home theme) and everyone else the server's theme. Harbor and ember retired
     12-09: they show as Horizon. Switching recolours the canvases (lens + city) once; nothing else re-renders. */
  const themes = (() => {
    const LIST = [["deep-space", "Deep Space"], ["horizon", "Horizon"], ["aurora", "Aurora"], ["grove", "Grove"]];
    const TC = { "deep-space": ["#050306", "#f8f2ec"], horizon: ["#07050d", "#f4f1fa"], aurora: ["#04090c", "#eef6f4"],
                 grove: ["#060b09", "#f1f5f0"] };
    const ALIAS = { harbor: "horizon", ember: "horizon" };
    const ok = (t) => Object.prototype.hasOwnProperty.call(TC, t);
    const st = { server: null, owner: false };
    function saved() { try { return localStorage.getItem("home-theme"); } catch (e) { return null; } }
    st.pick = () => {
      const s = saved(); if (ok(s)) return s;
      if (st.owner) return "deep-space";
      const t = ALIAS[st.server] || st.server; return ok(t) ? t : "deep-space";
    };
    st.apply = (t) => {
      if (!ok(t)) return;
      const root = document.documentElement, changed = root.dataset.theme !== t;
      root.dataset.theme = t;
      $("tc-dark").content = TC[t][0]; $("tc-light").content = TC[t][1];   // the phone's bar matches the page
      for (const b of document.querySelectorAll(".tpill")) b.setAttribute("aria-pressed", String(b.dataset.t === t));
      if (changed) {
        lens.colors();
        if (city.cv) { citySprites(); city.dirty = true; cityFrame(performance.now(), true); }
      }
    };
    const box = $("themes");
    if (box) {
      for (const [t, label] of LIST) {
        const b = document.createElement("button");
        b.type = "button"; b.className = "tpill"; b.dataset.t = t; b.setAttribute("aria-pressed", "false");
        const sw = document.createElement("span"); sw.className = "sw"; sw.dataset.theme = t; sw.setAttribute("aria-hidden", "true");
        b.append(sw, label);
        b.addEventListener("click", () => { try { localStorage.setItem("home-theme", t); } catch (e) { /* private mode */ } st.apply(t); });
        box.append(b);
      }
    }
    const s0 = saved(); if (ok(s0)) st.apply(s0);   // before me.json arrives, so a saved theme does not flash
    return st;
  })();
"""
# the module needs lens + city (both defined before render); put it right before the render function's me.json fetch
js = sub1(js, "  async function load() {", THEME_MOD.lstrip("\n") + "\n  async function load() {", "load()")
(OUT / "home.js").write_text(js, encoding="utf-8", newline="\n")

# ---- index.html ----------------------------------------------------------------------------------------------------
html = (SRC / "index.html").read_text(encoding="utf-8")
html = re.sub(r'<title>([^<]*)</title>', r'<title>\1 (beta)</title>', html, count=1)
html = re.sub(r'home\.(css|js)\?v=[0-9a-z]+', r'home.\1?v=b1', html)
links = "".join(f'<link rel="stylesheet" href="themes/{n}.css?v=b1">\n' for n in THEMES)
html = sub1(html, '<link rel="stylesheet" href="home.css?v=b1">\n', links + '<link rel="stylesheet" href="home.css?v=b1">\n', "css link")
html = sub1(html, '      <span id="updated"></span>\n',
            '      <span id="updated"></span>\n'
            '      <a class="live-link" href="/home/">Live page</a>\n', "updated span")
html = sub1(html, '    </div>\n  </div>\n  <canvas class="city"',
            '    </div>\n    <fieldset class="themes" id="themes"><legend>Theme</legend></fieldset>\n  </div>\n  <canvas class="city"',
            "bar end")
(OUT / "index.html").write_text(html, encoding="utf-8", newline="\n")
print("beta written:", sorted(p.name for p in OUT.rglob("*") if p.is_file()))
