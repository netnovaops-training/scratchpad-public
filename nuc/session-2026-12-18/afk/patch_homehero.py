# 12-18 Jason (/home): "the screensaver background is the hero banner ... cut it off since it doesn't fit the whole
# screen ... something else that fits off the bottom so it's not empty"; "I like the tree background as the bottom".
# Layout "hero" (preview ?g-layout=hero, or localStorage g-layout=hero): the live lake (living/rotation.json, rotates as
# scenes are added) fills the header, cut at the bottom with a soft edge; below it the pre-rendered garden picture
# (the tree scene, or the Christmas one in season) fills the page behind the cards, lightly washed so it stays visible.
# Usage: patch_homehero.py <garden.js> <garden.css>   (edits in place; run on copies first)
import sys
js, css = sys.argv[1], sys.argv[2]
s = open(js, encoding="utf-8", newline="").read()
def rep(a, b):
    global s
    assert s.count(a) == 1, a[:70]; s = s.replace(a, b)
rep('''    const q = Q.get("g-mode"); if (q === "scene" || q === "live") return q;''',
    '''    const q = Q.get("g-mode"); if (q === "scene" || q === "live") return q;
    if (HERO()) return "live";   // 12-18 hero layout: the lake is always the banner''')
rep('''  function FULL() {''', '''  function HERO() {   // 12-18 Jason: live lake banner on top, the tree picture below it
    try { const q = new URLSearchParams(location.search).get("g-layout"); if (q) return q === "hero"; return localStorage.getItem("g-layout") === "hero"; }
    catch (e) { return false; }
  }
  function FULL() {
    if (HERO()) return false;''')
rep('''    if (styleNow() === "live") { liveScene(top, s); return; }''',
    '''    // 12-18 hero layout: the page below the banner shows the pre-rendered garden picture (tree scene / Christmas scene)
    const back = (() => { if (xm) return url("xmas/" + pick(g.man.xmas, "x" + blk) + ".webp");
      const L = Array.isArray(g.man.scene) ? g.man.scene : [], w = r + "-" + s + "-" + MOOD[sky];
      const c = L.includes(w) ? w : L.find((n) => n.includes("-" + s + "-")); return c ? url((g.man.scenedir || "scene") + "/" + c + ".webp") : null; })();
    if (styleNow() === "live") { liveScene(top, s, back); return; }''')
rep('''  function liveScene(top, s) {
    const root = document.documentElement, full = FULL();''', '''  function liveScene(top, s, back) {
    const root = document.documentElement, full = FULL(), hero = HERO() && !!back;
    root.classList.toggle("ghero", hero); if (hero) root.style.setProperty("--gpage", back);''')
rep('''            root.style.setProperty("--gpage", `url("${LD}${L.scene.id}/base.webp")`); box.classList.add("on"); });''',
    '''            if (!root.classList.contains("ghero")) root.style.setProperty("--gpage", `url("${LD}${L.scene.id}/base.webp")`); box.classList.add("on"); });''')
open(js, "w", encoding="utf-8", newline="").write(s)
c = open(css, encoding="utf-8", newline="").read()
c += '''
/* ---------- hero layout (Jason 12-18): live lake banner on top, cut at the bottom; the tree picture fills the page below ---------- */
[data-theme="garden"].ghero .top { min-height: min(72vh, 46vw); overflow: hidden; }
[data-theme="garden"].ghero .gscene.live { -webkit-mask-image: linear-gradient(180deg, #000 82%, transparent); mask-image: linear-gradient(180deg, #000 82%, transparent); }
[data-theme="garden"].ghero body::before {
  background: linear-gradient(180deg, color-mix(in oklab, var(--bg) 30%, transparent), color-mix(in oklab, var(--bg) 18%, transparent)),
    var(--gpage, none) center / cover no-repeat, var(--bg); }
'''
open(css, "w", encoding="utf-8", newline="").write(c)
print("ok")
