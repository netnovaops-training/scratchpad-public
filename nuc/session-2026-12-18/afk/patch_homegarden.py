# 12-18 Jason (/home, garden live theme): lake hero is the default layout; under it ONLY real plant photos
# (garden-flower set, this season, random per visit) pre-toned per palette (tone_flowers.py, flat WebP); a clean banner edge
# (no white fade); garden serif headings (Fraunces 600, OFL, self-hosted in wall/fonts/).
# Usage: patch_homegarden.py <garden.js> <garden.css>   (after patch_homeflower, patch_homehero, patch_homepal)
import sys
js, css = sys.argv[1], sys.argv[2]
s = open(js, encoding="utf-8", newline="").read()
def rep(a, b):
    global s
    assert s.count(a) == 1, a[:70]; s = s.replace(a, b)
rep('''if (q) return q === "hero"; return localStorage.getItem("g-layout") === "hero"; }''',
    '''if (q) return q === "hero"; return localStorage.getItem("g-layout") !== "full"; }   // 12-18: hero is the default''')
rep('''root.classList.toggle("ghero", hero);''', '''root.classList.toggle("ghero", hero);
    if (hero && !g.flower) g.flower = fetch(BASE + "flower-light.json", { cache: "no-cache" }).then((r) => r.json())   // plant photo under the banner
      .then((L) => { const l = L[s] || []; if (!l.length) return;
        root.style.setProperty("--gflower", url("flower-tone/" + (root.dataset.gpal || "moss") + "/" + l[Math.floor(Math.random() * l.length)] + ".webp")); root.classList.add("gflower"); })
      .catch(() => {});''')
open(js, "w", encoding="utf-8", newline="").write(s)
c = open(css, encoding="utf-8", newline="").read()
c += '''
/* ---------- garden live theme, final pass (12-18) ---------- */
@font-face { font-family: "Fraunces"; font-weight: 600; font-display: swap; src: url("../fonts/fraunces-600.woff2") format("woff2"); }
/* page under the banner: a real plant photo, pre-toned to the palette (tone_flowers.py -> garden/flower-tone/<palette>/), light wash */
[data-theme="garden"].ghero body::before { inset: -24px; filter: blur(2px);
  background: linear-gradient(180deg, color-mix(in oklab, var(--bg) 40%, transparent), color-mix(in oklab, var(--bg) 22%, transparent)),
    var(--gflower, var(--gpage, none)) center / cover no-repeat, var(--bg); }
/* banner edge: the lake ends on a clean rounded edge with a soft shadow, not a fade to white */
[data-theme="garden"].ghero .gscene.live { -webkit-mask-image: none; mask-image: none; }
[data-theme="garden"].ghero .gscene::after { display: none; }
[data-theme="garden"].ghero .top { border-radius: 0 0 28px 28px; box-shadow: 0 1px 0 color-mix(in oklab, var(--accent) 45%, transparent), 0 14px 32px rgb(0 0 0 / .28); }
/* garden serif for headings; body stays Atkinson Hyperlegible */
[data-theme="garden"].ghero .hello h1, [data-theme="garden"].ghero .sec-h h2, [data-theme="garden"].ghero .card-h h3 { font-family: "Fraunces", Georgia, serif; letter-spacing: -.01em; }
'''
open(css, "w", encoding="utf-8", newline="").write(c)
print("ok")
