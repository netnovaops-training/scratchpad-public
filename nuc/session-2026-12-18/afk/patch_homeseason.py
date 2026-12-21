# 12-18 Jason: garden theme colours follow the season (spring brighter, winter bluer) and every picture is a real
# garden plant (Actual Garden Plants, pre-toned per season by bake_plants.py -> garden/plants/<season>/, plants.json):
# the page under the lake banner and every card. Usage: patch_homeseason.py <garden.js> <garden.css>  (applied last)
import sys
js, css = sys.argv[1], sys.argv[2]
s = open(js, encoding="utf-8", newline="").read()
def rep(a, b):
    global s
    assert s.count(a) == 1, a[:80]; s = s.replace(a, b)
rep('''localStorage.getItem("g-pal") || "moss"; } catch (e) { root.dataset.gpal = "moss"; }''',
    '''localStorage.getItem("g-pal") || s; } catch (e) { root.dataset.gpal = s; }   // 12-18: the season is the palette''')
rep('''    if (hero && !g.flower) g.flower = fetch(BASE + "flower-light.json", { cache: "no-cache" }).then((r) => r.json())   // plant photo under the banner
      .then((L) => { const l = L[s] || []; if (!l.length) return;
        root.style.setProperty("--gflower", url("flower-tone/" + (root.dataset.gpal || "moss") + "/" + l[Math.floor(Math.random() * l.length)] + ".webp")); root.classList.add("gflower"); })
      .catch(() => {});''', '''    if (hero && !g.plants) g.plantsP = fetch(BASE + "plants/plants.json", { cache: "no-cache" }).then((r) => r.json())   // real garden plants, this season
      .then((L) => { g.plants = L; const l = L[s] || []; if (!l.length) return;
        root.style.setProperty("--gflower", url("plants/" + s + "/" + l[Math.floor(Math.random() * l.length)])); root.classList.add("gflower"); cards(); })
      .catch(() => {});''')
rep('''  function pool() {
    const now = NOW(), r = region(), s = season(now), m = g.man;''', '''  function pool() {
    const now = NOW(), r = region(), s = season(now), m = g.man;
    if (g.plants && document.documentElement.classList.contains("ghero")) return (g.plants[s] || []).map((f) => "plants/" + s + "/" + f);   // 12-18 real plants only''')
open(js, "w", encoding="utf-8", newline="").write(s)
c = open(css, encoding="utf-8", newline="").read()
c += '''
/* ---------- season palettes (12-18): spring brighter, summer moss, autumn amber, winter bluer ---------- */
[data-theme="garden"].ghero[data-gpal="spring"] { --bg: #eef6e4; --surface: #1d3324; --surface-2: #26402e; --line: #3b5a43;
  --ink: #f0f6ea; --ink-2: #cfe0c6; --ink-3: #adc4a3; --unknown: #adc4a3; --accent: #c6ec8e; }
[data-theme="garden"].ghero[data-gpal="summer"] { --bg: #e7eee0; --surface: #1f2d24; --surface-2: #283a2f; --line: #3a4d3f;
  --ink: #eef3e6; --ink-2: #c9d6c3; --ink-3: #a9b8a3; --unknown: #a9b8a3; --accent: #b5dd8a; }
[data-theme="garden"].ghero[data-gpal="autumn"] { --bg: #f3e9dc; --surface: #2e2318; --surface-2: #3a2d1f; --line: #54412e;
  --ink: #f6ede2; --ink-2: #e0cdb8; --ink-3: #c3ab93; --unknown: #c3ab93; --accent: #f0b36a; }
[data-theme="garden"].ghero[data-gpal="winter"] { --bg: #e6eef6; --surface: #182838; --surface-2: #203345; --line: #314a63;
  --ink: #eaf1f8; --ink-2: #c4d3e2; --ink-3: #a3b5c8; --unknown: #a3b5c8; --accent: #9cc8ee; }
'''
open(css, "w", encoding="utf-8", newline="").write(c)
print("ok")
