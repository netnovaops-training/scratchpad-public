"""screen.js 12-20 (Jason: "I want the plane sounds ... a huge delay so after it passes it plays"): plane sounds follow
the planes the sky draws (window.gardenSky.life in the Outside frame), late like real sound from up high.
- high contrail plane (every 2-5 min, 3-5 min across): muffled rumble, heard from 25 s after it appears, placed where
  it was 25 s ago, still fading out 25 s after it leaves
- the low jet with blinking lights (about every 20 min, 70-110 s across): an overhead pass, 8 s late, whose loudest
  part (about 17 s into the clip) lands 8 s after the jet's midpoint
Usage: python3 patch_planes.py <path/to/screen.js>"""
import sys
p = sys.argv[1]; s = open(p).read()
def rep(a, b):
    global s
    assert s.count(a) == 1, ("count", s.count(a), a[:80]); s = s.replace(a, b)
rep('''  async function voice(names, gain, pan, cutoff) {''', '''  async function voice(names, gain, pan, cutoff, once) {''')
rep('''    const tick = setInterval(async () => {
      if (done || wait''', '''    const tick = once ? 0 : setInterval(async () => {
      if (done || wait''')
rep('''    return { g, target: gain, stop: () => { done = true; clearInterval(tick); free(cur); } };''',
    '''    return { g, pn, target: gain, stop: () => { done = true; clearInterval(tick); free(cur); } };''')
rep('''  setInterval(trainTick, 15e3);''', '''  setInterval(trainTick, 15e3);
  // 12-20 planes: see the file note in patch_planes.py (scratchpad). Sound arrives late, from where the plane was.
  const SKYS = { high: { delay: 25, names: ["plane_high"], gain: 0.16, cut: 1200 }, jet: { delay: 8, names: ["plane_overhead"], gain: 0.32, cut: 5000, once: true } };
  const skyFx = new Map();
  function planeTick() {
    let life = null; try { life = frame.contentWindow.gardenSky?.life; } catch (e) { /* frame not ready */ }
    const now = performance.now() / 1000, on = life && ctx && S.amb && !document.hidden;
    const seen = new Set();
    if (on) for (const [kind, list] of [["high", life.planes || []], ["jet", life.jets || []]]) for (const o of list) {
      seen.add(o); let e = skyFx.get(o); if (!e) skyFx.set(o, e = { kind, born: now, hist: [], v: null, left: 0 });
      const x = kind === "jet" ? o.x0 + (o.x1 - o.x0) * Math.min(1, o.t / o.dur) : o.x;
      e.hist.push([now, x]); if (!e.left && (kind === "jet" ? o.t > o.dur : x < -0.05 || x > 1.05)) e.left = now;
      if (kind === "jet") e.start = e.born + Math.max(SKYS.jet.delay, o.dur / 2 + SKYS.jet.delay - 17);
    }
    for (const [o, e] of skyFx) {
      const k = SKYS[e.kind], gone = !seen.has(o) && !e.left ? (e.left = now) : 0;
      while (e.hist.length > 1 && e.hist[1][0] <= now - k.delay) e.hist.shift();   // keep from "delay" seconds ago
      const pan = Math.max(-0.95, Math.min(0.95, e.hist[0][1] * 2 - 1));
      if (!on || (e.left && now > e.left + k.delay)) {   // the sound of it has passed: fade and forget
        if (e.v && e.v !== 1) { const v = e.v; fade(v, 0, 10); setTimeout(v.stop, 10500); }
        if (e.v !== 1) skyFx.delete(o); continue;
      }
      if (e.v && e.v !== 1) { e.v.pn.pan.setTargetAtTime(pan, ctx.currentTime, 0.8); continue; }
      if (!e.v && now >= (e.start || e.born + k.delay)) {
        e.v = 1; voice(k.names, k.gain, pan, k.cut, k.once).then((v) => { e.v = v; if (v) fade(v, k.gain, k.once ? 0.5 : 15); else skyFx.delete(o); });
      }
    }
  }
  setInterval(planeTick, 1000);''')
open(p, "w").write(s); print("ok")
