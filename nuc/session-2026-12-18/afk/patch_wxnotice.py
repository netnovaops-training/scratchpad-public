# 12-18 ticket P3-UI-living-weather-change-notice-how-long (Jason: "a tuning ui notice that shows how long til the
# weather effect is loaded into the scene and changing it goes into the next").
# - living-sky.js: gale eases like wind (no jump); sky.from remembers where a change started; sky.settle() = 0..1 progress;
#   sky.setWeather(word, mph, quick) for the parent page.
# - living-screen.js: window.LivingPick(wx) changes the picked weather in place (no frame reload).
# - screen.js: a weather-only change calls LivingPick instead of reloading the frame, then shows progress in the OSD band.
# - screen-osd.js: a "wx" row whose label is the weather name.
# Usage: patch_wxnotice.py <worktree dir>
import sys, os
W = sys.argv[1]
def edit(rel, pairs):
    p = os.path.join(W, rel); s = open(p, encoding="utf-8", newline="").read()
    for a, b in pairs:
        assert s.count(a) == 1, (rel, a[:60]); s = s.replace(a, b)
    open(p, "w", encoding="utf-8", newline="").write(s)

edit("living/living-sky.js", [
 ('    sky.gale = mph != null ? Math.max(0, Math.min(1, (mph - 30) / 40)) : 0;   // 12-18 hurricane: 30-70 mph above "full wind" (rain sheets, flying leaves)\n'
  '    sky.tw = mph != null ? Math.min(1, mph / 25) : t[0]; sky.tc = t[1]; sky.tr = t[2];\n  }',
  '    sky.tg = mph != null ? Math.max(0, Math.min(1, (mph - 30) / 40)) : 0;   // 12-18 hurricane: 30-70 mph above "full wind" (rain sheets, flying leaves)\n'
  '    if (sky.gale == null) sky.gale = sky.tg;   // 12-18 notice ticket: gale now eases like wind (was set at once)\n'
  '    sky.tw = mph != null ? Math.min(1, mph / 25) : t[0]; sky.tc = t[1]; sky.tr = t[2];\n'
  '    sky.from = { wind: sky.wind, cloud: sky.cloud, rain: sky.rain, gale: sky.gale };\n  }\n'
  '  // 12-18: how far the scene has come from the last change to its new weather, 0..1 (1 = nothing left to change)\n'
  '  sky.settle = () => { let p = 1; const T = { wind: sky.tw, cloud: sky.tc, rain: sky.tr, gale: sky.tg };\n'
  '    for (const k in T) { const f = sky.from && sky.from[k]; if (f == null || Math.abs(T[k] - f) < .03) continue;\n'
  '      p = Math.min(p, 1 - Math.abs(T[k] - sky[k]) / Math.abs(T[k] - f)); }\n'
  '    return Math.max(0, p); };\n'
  '  sky.setWeather = (icon, mph, quick) => { sky.live = false; sky.mph = mph; sky.src = icon; const wd = word(icon, mph || 0);\n'
  '    target(wd, mph); LV.set("weather", wd); sky.quick = quick || 40; };'),
 ('ease("rain", sky.tr, TAU.rain);\n', 'ease("rain", sky.tr, TAU.rain); ease("gale", sky.tg, TAU.wind);\n'),
])

edit("living-screen.js", [
 ('      if (k && k.pinTime && q.get("time")) k.pinTime(q.get("time")); })',
  '      if (k && k.pinTime && q.get("time")) k.pinTime(q.get("time"));\n'
  '      // 12-18: the screensaver changes the picked weather in place, so the new weather fades in (no reload)\n'
  '      window.LivingPick = (wx) => { const P = PICKS[wx]; if (!P || !k) return false;\n'
  '        k.setWeather(P[0], P[1], 40); return true; }; })'),
 ('  const PICK = { clear:', '  const PICKS = { clear:'),
 ('    hurricane: ["thunderstorm", 70, "rain"] }[q.get("wx")];', '    hurricane: ["thunderstorm", 70, "rain"] }, PICK = PICKS[q.get("wx")];'),
])

edit("screen.js", [
 ('    if (frame.getAttribute("src") !== src) frame.src = src;\n',
  '    const cur = frame.getAttribute("src") || "", strip = (u) => u.replace(/&wx=[^&]*/, "");\n'
  '    // 12-18 notice ticket: only the picked weather changed -> fade it in inside the running scene and show progress\n'
  '    if (cur !== src && !frame.hidden && strip(cur) === strip(src) && /&wx=/.test(src) && wxFade(S.wx)) frame.setAttribute("data-src", src);\n'
  '    else if (cur !== src) frame.src = src;\n'),
 ('  function showArtFile(f) {',
  '  // 12-18: the OSD band shows the new weather arriving (HURRICANE 40%) until it is fully in ("here")\n'
  '  let wxT = 0;\n'
  '  function wxFade(wx) {\n'
  '    let w; try { w = frame.contentWindow; } catch (e) { return false; }\n'
  '    if (!w || !w.LivingPick || !w.gardenSky || !w.LivingPick(wx)) return false;\n'
  '    clearInterval(wxT); const name = String(wx).toUpperCase();\n'
  '    const tick = () => { const p = w.gardenSky.settle ? w.gardenSky.settle() : 1, done = p > .97;\n'
  '      window.ScreenOSD?.show([{ kind: "wx", label: name, value: done ? 100 : p * 100, text: done ? "here" : Math.round(p * 100) + "%" }]);\n'
  '      if (done) clearInterval(wxT); };\n'
  '    tick(); wxT = setInterval(tick, 500); return true;\n'
  '  }\n'
  '  function showArtFile(f) {'),
])

edit("screen-osd.js", [
 ('  for (const kind of ["mus", "sfx", "bri"]) {', '  for (const kind of ["mus", "sfx", "bri", "wx"]) {   // 12-18 wx: a weather change arriving (label = weather name)'),
 ('    for (const { kind, value, muted, text } of list) {', '    for (const { kind, value, muted, text, label } of list) {'),
 ('      r.classList.toggle("muted", !!muted);', '      r.classList.toggle("muted", !!muted); if (label) r.querySelector(".osd-label").textContent = label;'),
])
print("ok")
