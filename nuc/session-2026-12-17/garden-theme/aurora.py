"""12-17 sky layers (Jason: "stars ... aurora borealis ... like layers in a video game", "a rare event ... animated
northern lights" on clear nights, mostly winter). Over the pre-rendered scene, masked to its sky (skymask/<scene>.png,
garden-art/tools/sky_masks.py, same cover geometry as the picture) so nothing shows over hills or trees.
Aurora: 3 soft ribbons (green, teal, violet), CSS only. Odds per clear night (date-seeded, the same all night):
alaska 1 in 2, north/rockies 1 in 4 in winter else 1 in 8, elsewhere 1 in 12 in winter else 1 in 25.
?g-aurora=1 forces it. Reduced motion: still ribbons, no drift."""
import pathlib, sys
w = pathlib.Path(sys.argv[1]); js = w / "garden.js"; css = w / "themes/garden.css"; s = js.read_text()
fn = '''  // ---------- 12-17 sky layers: stars + a rare aurora, masked to the picture's sky ----------
  function auroraTonight(place, season) {
    if (Q.get("g-aurora") === "1") return true;
    const d = NOW(); if (d.getHours() >= 5 && d.getHours() < 12) d.setDate(d.getDate() - 1);    // one draw per night
    const n = place === "alaska" ? 2 : ["north", "rockies"].includes(place) ? (season === "winter" ? 4 : 8) : season === "winter" ? 12 : 25;
    return hash("aurora" + d.toDateString()) % n === 0;
  }
  function skyLayers(box, whole, season) {
    if (!whole || !have("skymask", whole)) return;
    const h = NOW().getHours(), dark = h < 5 || h >= 20 || /-night$/.test(whole);
    const clear = !["rain", "storm", "snow", "fog", "overcast"].includes(g.icon);
    if (!dark || !clear) return;
    const fx = document.createElement("div"); fx.className = "gskyfx";
    fx.style.setProperty("--skymask", "url(" + BASE + "skymask/" + whole + ".png)");
    if (auroraTonight(whole.split("-")[0], season)) {
      const au = document.createElement("div"); au.className = "gaurora";
      for (let i = 0; i < 3; i++) { const r = document.createElement("i"); au.append(r); }
      fx.append(au);
    }
    box.append(fx);
  }
'''
a = "  function scene() {"; assert s.count(a) == 1; s = s.replace(a, fn + a)
o = "    if (whole) ground(box, whole, s, blk);"; assert s.count(o) == 1
s = s.replace(o, "    skyLayers(box, whole, s);   // 12-17 stars + rare aurora in the sky only\n" + o)
o = '    const top = document.querySelector(".gscene"); if (!top || top.querySelector(".gstars")) return;'
assert s.count(o) == 1
s = s.replace(o, '    const top = document.querySelector(".gscene .gskyfx") || document.querySelector(".gscene"); if (!top || top.querySelector(".gstars")) return;')
o = 'd.style.top = rnd(0, 55) + "%";'; assert s.count(o) == 1; s = s.replace(o, 'd.style.top = rnd(0, top.classList.contains("gskyfx") ? 75 : 55) + "%";')
js.write_text(s)
c = css.read_text()
c += """
/* 12-17 sky layers: only where the picture is sky (mask = garden/skymask/<scene>.png, placed like the picture) */
.gskyfx { position: absolute; inset: 0; pointer-events: none; z-index: 1;
  -webkit-mask: var(--skymask) center 62% / cover no-repeat; mask: var(--skymask) center 62% / cover no-repeat; }
.gaurora { position: absolute; inset: 0 0 25% 0; mix-blend-mode: screen; }
.gaurora i { position: absolute; left: -10%; width: 120%; height: 38%; border-radius: 50%; filter: blur(22px); opacity: .55;
  background: linear-gradient(180deg, transparent, var(--au) 45%, transparent); transform-origin: 50% 100%; }
.gaurora i:nth-child(1) { --au: rgb(60 255 150 / .85); top: 6%; transform: skewX(-18deg) rotate(-4deg); }
.gaurora i:nth-child(2) { --au: rgb(40 220 200 / .7); top: 18%; transform: skewX(14deg) rotate(3deg); opacity: .45; }
.gaurora i:nth-child(3) { --au: rgb(170 90 255 / .55); top: 0; height: 26%; transform: skewX(-6deg); opacity: .35; }
@media (prefers-reduced-motion: no-preference) {
  .gaurora i:nth-child(1) { animation: gau1 26s ease-in-out infinite alternate; }
  .gaurora i:nth-child(2) { animation: gau2 34s ease-in-out infinite alternate; }
  .gaurora i:nth-child(3) { animation: gau3 41s ease-in-out infinite alternate; }
}
html[data-motion="force"] .gaurora i:nth-child(1) { animation: gau1 26s ease-in-out infinite alternate; }
html[data-motion="force"] .gaurora i:nth-child(2) { animation: gau2 34s ease-in-out infinite alternate; }
html[data-motion="force"] .gaurora i:nth-child(3) { animation: gau3 41s ease-in-out infinite alternate; }
.still .gaurora i { animation: none !important; }
@keyframes gau1 { 0% { transform: translateX(-6%) skewX(-18deg) rotate(-4deg) scaleY(.9); opacity: .35; }
  50% { opacity: .7; } 100% { transform: translateX(6%) skewX(-8deg) rotate(2deg) scaleY(1.15); opacity: .5; } }
@keyframes gau2 { 0% { transform: translateX(5%) skewX(14deg) rotate(3deg); opacity: .25; }
  100% { transform: translateX(-7%) skewX(4deg) rotate(-2deg) scaleY(1.2); opacity: .55; } }
@keyframes gau3 { 0% { transform: translateX(-3%) skewX(-6deg); opacity: .15; } 60% { opacity: .45; }
  100% { transform: translateX(8%) skewX(10deg) scaleY(1.3); opacity: .3; } }
"""
css.write_text(c); print("ok")
