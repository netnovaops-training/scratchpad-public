# 12-18 Jason: under the /home hero, one light flower picture (this season, picked at random per visit) instead of a flat page.
# Usage: patch_homeflower.py <garden.js> <garden.css>   (edits both in place; run on copies first)
import sys
js, css = sys.argv[1], sys.argv[2]
s = open(js, encoding="utf-8", newline="").read()
a = '    root.style.setProperty("--gpage", pic);\n'
b = a + '''    // 12-18 Jason: below the hero, one light flower picture from this season (garden/flower-light.json), random per visit, no picker
    if (!g.flower) g.flower = fetch(BASE + "flower-light.json", { cache: "no-cache" }).then((r) => r.json())
      .then((L) => { const l = L[s] || []; if (!l.length) return;
        root.style.setProperty("--gflower", url("flower/" + l[Math.floor(Math.random() * l.length)] + ".webp")); root.classList.add("gflower"); })
      .catch(() => {});
'''
assert s.count(a) == 1
s = s.replace(a, b)
open(js, "w", encoding="utf-8", newline="").write(s)
c = open(css, encoding="utf-8", newline="").read()
c += '''
/* ---------- under the hero: one light flower picture (Jason 12-18), soft and pale so the cards stay the focus ---------- */
[data-theme="garden"].gflower body::before { inset: -24px; filter: blur(6px);
  background: linear-gradient(180deg, rgb(255 255 255 / .35), rgb(255 255 255 / .2)), var(--gflower) center / cover no-repeat, #f4f1ea; }
/* full-page scene: the live scene stays fixed on top; the flower fills the space below it and the scene's lower edge fades into it */
[data-theme="garden"].gfull.gflower body::before { display: block; }
[data-theme="garden"].gfull.gflower .gscene { background: transparent; }
[data-theme="garden"].gfull.gflower .gscene.live .glive { -webkit-mask-image: linear-gradient(180deg, #000 78%, transparent); mask-image: linear-gradient(180deg, #000 78%, transparent); }
'''
open(css, "w", encoding="utf-8", newline="").write(c)
print("ok")
