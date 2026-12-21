# 12-18 Jason: dark cards over a lighter page under the dark lake hero; 3 palettes to choose from.
# Preview ?g-pal=moss|lake|dusk (or localStorage g-pal); only applies with the hero layout (class ghero).
# Usage: patch_homepal.py <garden.js> <garden.css>
import sys
js, css = sys.argv[1], sys.argv[2]
s = open(js, encoding="utf-8", newline="").read()
a = '''root.classList.toggle("ghero", hero);'''
assert s.count(a) == 1
s = s.replace(a, a + ''' try { root.dataset.gpal = new URLSearchParams(location.search).get("g-pal") || localStorage.getItem("g-pal") || "moss"; } catch (e) { root.dataset.gpal = "moss"; }''')
open(js, "w", encoding="utf-8", newline="").write(s)
c = open(css, encoding="utf-8", newline="").read()
c += '''
/* ---------- hero palettes (12-18): light page under the dark lake, dark cards on top ---------- */
[data-theme="garden"].ghero[data-gpal="moss"] { --bg: #e7eee0; --surface: #1f2d24; --surface-2: #283a2f; --line: #3a4d3f;
  --ink: #eef3e6; --ink-2: #c9d6c3; --ink-3: #a9b8a3; --unknown: #a9b8a3; --accent: #b5dd8a; }
[data-theme="garden"].ghero[data-gpal="lake"] { --bg: #e4eef1; --surface: #1a2b36; --surface-2: #223745; --line: #33495a;
  --ink: #eaf2f6; --ink-2: #c3d3dd; --ink-3: #a2b5c2; --unknown: #a2b5c2; --accent: #8fd3c7; }
[data-theme="garden"].ghero[data-gpal="dusk"] { --bg: #f1e8e4; --surface: #2a2233; --surface-2: #352b40; --line: #4a3d55;
  --ink: #f4ecf2; --ink-2: #d8c9d6; --ink-3: #b9a9b8; --unknown: #b9a9b8; --accent: #f2b38a; }
[data-theme="garden"].ghero .card:not(.gphoto), [data-theme="garden"].ghero .app:not(.gphoto) {
  background: color-mix(in oklab, var(--surface) 94%, transparent); color: var(--ink);
  box-shadow: 0 1px 2px rgb(0 0 0 / .18), 0 6px 18px rgb(0 0 0 / .14); }
[data-theme="garden"].ghero .sec-h h2 { color: #1d2a19; text-shadow: 0 0 12px rgb(255 255 255 / .7); }
[data-theme="garden"].ghero .gscene.live::before { display: none; }
[data-theme="garden"].ghero .gscene.live .glive { inset: 0; aspect-ratio: auto; height: auto; }
[data-theme="garden"].ghero .gscene.live .glive .stage { top: 0; left: 50%; translate: -50% 0; width: max(100cqw, calc(100cqh * var(--ar, 1.846))); }
'''
open(css, "w", encoding="utf-8", newline="").write(c)
print("ok")
