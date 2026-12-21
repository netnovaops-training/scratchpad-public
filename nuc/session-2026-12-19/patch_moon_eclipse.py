"""12-19 Jason: "a more realistic filter over the moon and an image of the moon ... when it rises, it can have a halo
effect ... simulate a random event of an eclipse, a solar or a lunar eclipse" (OK'd: lunar ~1 night in 40, solar
~1 day in 90, relax + /home). Engine dir: living-sky.js (moon-v2.webp, moon glow + rising halo + reddening, moon cover,
eclipses) and living-lens.js (moon bloom). Run after patch_sun_cover.py. Skips a file already patched.
Usage: python3 patch_moon_eclipse.py <engine-dir> [...]"""
import sys

ECL = '''  // 12-19 Jason: "simulate a random event of an eclipse, a solar or a lunar eclipse" (most places never see one).
  // Like real ones: lunar only on a full-moon night, solar only around a new moon; about 1 night in 40 / 1 day in 90
  // (a date hash, so every screen shows the same eclipse that day). 40 min: 15 in, 10 total, 15 out, at an hour the
  // hash picks (lunar 21:00-02:00, solar 10:00-15:00). ?eclipse=lunar|solar runs a 90 s loop for checks.
  // sky.lunar / sky.solar = 0..1 (1 = totality), read by the lens part and the checks.
  const ECL = (location.search.match(/[?&]eclipse=(lunar|solar)\\b/) || [])[1] || null;
  const hashDay = (d, s) => { let h = Math.imul(d + 1, 2654435761) ^ Math.imul(s, 40503); h ^= h >>> 15; h = Math.imul(h, 2246822519); h ^= h >>> 13; return (h >>> 0) / 4294967296; };
  const eDir = { lunar: [0, -1], solar: [0, -1] };
  function eclipse(kind, L) {
    let k = 0;
    if (ECL) { if (ECL === kind) { const t = (performance.now() / 1000) % 90; k = t < 30 ? t / 30 : t < 60 ? 1 : (90 - t) / 30; } }
    else { const now = new Date(), f = L.ph.f, lun = kind === "lunar";
      const day = Math.floor((now.getTime() - now.getTimezoneOffset() * 6e4) / 864e5) - (lun && now.getHours() < 12 ? 1 : 0);
      if ((lun ? f > .95 : f < .06) && hashDay(day, lun ? 1 : 2) < (lun ? .33 : .17)) {
        const start = lun ? 21 + hashDay(day, 3) * 5 : 10 + hashDay(day, 4) * 5;
        let h = now.getHours() + now.getMinutes() / 60 + now.getSeconds() / 3600; if (lun && h < 12) h += 24;
        const m = (h - start) * 60; k = m < 0 || m > 40 ? 0 : m < 15 ? m / 15 : m < 25 ? 1 : (40 - m) / 15; } }
    k = k * k * (3 - 2 * k);
    const d = eDir[kind]; if (k > d[0] + 1e-4) d[1] = -1; else if (k < d[0] - 1e-4) d[1] = 1; d[0] = k;   // in from one side, out the other
    sky[kind] = k; return { k, dir: d[1] };
  }
  let dimWas = 0;
  const dimStage = k => { const q = Math.round(k * 25) / 25; if (q === dimWas) return; dimWas = q;   // daylight dims under a solar eclipse
    stage.style.filter = q > 0 ? `brightness(${(1 - .55 * q).toFixed(2)}) saturate(${(1 - .3 * q).toFixed(2)})` : ""; };
  let mcov = 0, mcovT = 0, mcovC = null;
  function moonCover(tr, L, H) {   // 12-19 like sunCover, for the moon's lens glow (it sits over the leaves)
    if (!tr || !sky.moonPos) { mcov *= .85; sky.moonCover = mcov; return; }
    const now = performance.now(); if (now - mcovT < 120) return; mcovT = now;
    const tw = tr.width || tr.naturalWidth, th = tr.height || tr.naturalHeight, k = th / H;
    const r = Math.max(3, .05 * sc.h / ROWS() * H * grow(L.m.alt) * k), sx = L.MS[0] * tw, sy = bandF(L.m.alt) * th;
    if (!mcovC) { mcovC = off(); mcovC.width = mcovC.height = 8; }
    const c = mcovC.getContext("2d", { willReadFrequently: true }); c.clearRect(0, 0, 8, 8);
    try { c.drawImage(tr, sx - r, sy - r, 2 * r, 2 * r, 0, 0, 8, 8); } catch (e) { return; }
    const d = c.getImageData(0, 0, 8, 8).data; let s = 0; for (let i = 3; i < d.length; i += 4) s += d[i];
    mcov += (s / 64 / 255 - mcov) * .6; sky.moonCover = mcov;
  }
'''

SKY = [
    ('load(LV.engine + "moon.png")', 'load(LV.engine + "moon-v2.webp")'),   # 12-19 NASA LROC near side (public domain)
    ("  function drawSun(c, L, w, H) {\n", ECL + "  function drawSun(c, L, w, H) {\n"),
    ("    const a = Math.min(1, L.SB[2] * 1.4); sky.sunPos = {",
     '    const se = eclipse("solar", L); dimStage(se.k);\n    const a0 = Math.min(1, L.SB[2] * 1.4), a = a0 * (1 - .92 * se.k); sky.sunPos = {'),
    ("    if (a < .02) { sky.sunAt = null; return; }\n    const alt = L.s.alt, cx = L.SB[0] * w",
     "    if (a0 < .02) { sky.sunAt = null; return; }\n    const alt = L.s.alt, cx = L.SB[0] * w"),
    ('c.globalCompositeOperation = "source-over"; c.globalAlpha = a;\n    const d = c.createRadialGradient(cx, cy, 0, cx, cy, r);',
     'c.globalCompositeOperation = "source-over"; c.globalAlpha = a0;\n    const d = c.createRadialGradient(cx, cy, 0, cx, cy, r);'),
    ("    c.fillStyle = d; c.beginPath(); c.arc(cx, cy, r, 0, 7); c.fill(); c.restore();\n  }",
     """    c.fillStyle = d; c.beginPath(); c.arc(cx, cy, r, 0, 7); c.fill();
    if (se.k > .01) { const ox = cx + (1 - se.k) * r * 2.2 * se.dir;   // 12-19 solar eclipse: the dark moon slides over
      if (se.k > .85) { const ck = (se.k - .85) / .15, cg = c.createRadialGradient(cx, cy, r, cx, cy, r * 3.4);   // corona at totality
        cg.addColorStop(0, `rgba(255,250,240,${(.75 * ck).toFixed(3)})`); cg.addColorStop(.25, `rgba(235,240,255,${(.25 * ck).toFixed(3)})`); cg.addColorStop(1, "rgba(235,240,255,0)");
        c.globalAlpha = 1; c.globalCompositeOperation = "lighter"; c.fillStyle = cg; c.fillRect(cx - r * 3.4, cy - r * 3.4, r * 6.8, r * 6.8); c.globalCompositeOperation = "source-over"; }
      c.globalAlpha = 1; c.fillStyle = "rgb(16,18,26)"; c.beginPath(); c.arc(ox, cy, r * 1.02, 0, 7); c.fill(); }
    c.restore();
  }"""),
    ("    if (a < .02 || !ok(moonImg)) return;", "    if (a < .02 || !ok(moonImg)) { sky.moonPos = null; return; }"),
    ("    const f = Math.max(.02, L.ph.f), s = L.ph.waxing ? 1 : -1, k = r * (1 - 2 * f);",
     '    const f = Math.max(.02, ECL === "lunar" ? 1 : L.ph.f), s = L.ph.waxing ? 1 : -1, k = r * (1 - 2 * f), le = eclipse("lunar", L), lk = le.k;\n'
     "    sky.moonPos = { x: L.MS[0], y: bandF(alt), a: a * f * (1 - .85 * lk), low: lo };   // 12-19 read by living-lens.js"),
    ("""    if (lo > .05) { const g = c.createRadialGradient(cx, cy, r, cx, cy, r * 4); g.addColorStop(0, `rgba(255,190,130,${(.25 * lo * a * f).toFixed(3)})`); g.addColorStop(1, "rgba(255,190,130,0)");
      c.globalCompositeOperation = "lighter"; c.fillStyle = g; c.fillRect(cx - r * 4, cy - r * 4, r * 8, r * 8); c.globalCompositeOperation = "source-over"; }""",
     """    // 12-19 Jason "when it rises, it can have a halo": moonlight glow, cool when high; while it rises wider, warm
    // and stronger, fading as it climbs (the sun's burst, moon-sized). Dimmed in a lunar eclipse.
    const glow = a * (.35 + .65 * f) * (1 - .85 * lk), gr = r * (3.2 + 4 * lo);
    if (glow > .02) { const col = lo > .05 ? [255, Math.round(228 - 48 * lo), Math.round(205 - 85 * lo)] : [215, 225, 255];
      const g = c.createRadialGradient(cx, cy, r * .9, cx, cy, gr);
      g.addColorStop(0, `rgba(${col},${(.22 * glow * (1 + .8 * lo)).toFixed(3)})`); g.addColorStop(.3, `rgba(${col},${(.07 * glow * (1 + lo)).toFixed(3)})`); g.addColorStop(1, `rgba(${col},0)`);
      c.globalCompositeOperation = "lighter"; c.fillStyle = g; c.fillRect(cx - gr, cy - gr, gr * 2, gr * 2); c.globalCompositeOperation = "source-over"; }"""),
    ("    c.closePath(); c.clip(); c.globalAlpha = a; c.drawImage(moonImg, cx - r, cy - r, 2 * r, 2 * r); c.restore();",
     """    c.closePath(); c.clip(); c.globalAlpha = a; c.drawImage(moonImg, cx - r, cy - r, 2 * r, 2 * r);
    if (lo > .05) { c.globalCompositeOperation = "multiply"; c.globalAlpha = a * .45 * lo; c.fillStyle = "rgb(255,196,150)"; c.fillRect(cx - r, cy - r, 2 * r, 2 * r); }   // low: reddened by the air
    if (lk > .01) { const R = r * 2.6, ux = cx + (1 - lk) * (R + r) * le.dir, deep = .55 + .4 * lk;   // 12-19 lunar eclipse: Earth's shadow turns it copper
      const g = c.createRadialGradient(ux, cy, R * .8, ux, cy, R * 1.12);
      g.addColorStop(0, `rgba(140,52,30,${deep.toFixed(3)})`); g.addColorStop(.6, `rgba(170,80,50,${(deep * .7).toFixed(3)})`); g.addColorStop(1, "rgba(255,255,255,0)");
      c.globalCompositeOperation = "multiply"; c.globalAlpha = 1; c.fillStyle = g; c.fillRect(cx - r, cy - r, 2 * r, 2 * r); }
    c.restore();"""),
    ("sunCover(tr, L, H);", "sunCover(tr, L, H); moonCover(tr, L, H);"),
    ("L.SB[2] * (1 - .85 * cov), L.SB[3]] : L.SB);", "L.SB[2] * (1 - .85 * cov) * (1 - .9 * (sky.solar || 0)), L.SB[3]] : L.SB);"),
    ("gl.uniform4fv(U.SUN, L.SUN);", "gl.uniform4fv(U.SUN, [L.SUN[0], L.SUN[1], L.SUN[2] * (1 - .9 * (sky.solar || 0)), L.SUN[3]]);"),
    ("sa = L.NIGHT * clear;", "sa = Math.max(L.NIGHT, .8 * Math.max(0, (sky.solar || 0) - .6) / .4) * clear;   // 12-19 stars at solar totality"),
]
LENS = [
    ("  function flare(u) {", """  function moonGlow(u) {   // 12-19 the moon's bloom: cool when high, warm and wider while it rises
    const p = sky.moonPos, band = stage.querySelector(".skyx");
    if (!p || !band || p.a < .05) return;
    const vis = p.a * (1 - Math.min(1, (sky.rain || 0) * 2)) * (1 - Math.min(1, (sky.cloud || 0) * 1.1)) * (1 - .85 * (sky.moonCover || 0));
    if (vis < .03) return;
    const sr = stage.getBoundingClientRect(), br = band.getBoundingClientRect();
    const sx = (br.left - sr.left + p.x * br.width) * D, sy = (br.top - sr.top + p.y * br.height) * D, lo = p.low || 0, k = vis * (.6 + .6 * lo);
    const col = lo > .05 ? "255,205,160" : "205,218,255", R0 = W * (.28 + .2 * lo);
    ctx.save(); ctx.globalCompositeOperation = "screen";
    const bl = ctx.createRadialGradient(sx, sy, 0, sx, sy, R0);
    bl.addColorStop(0, `rgba(${col},${(.14 * k).toFixed(3)})`); bl.addColorStop(.35, `rgba(${col},${(.04 * k).toFixed(3)})`); bl.addColorStop(1, `rgba(${col},0)`);
    ctx.fillStyle = bl; ctx.fillRect(sx - R0, sy - R0, R0 * 2, R0 * 2); ctx.restore();
  }
  function flare(u) {"""),
    ("    flare(u);", "    flare(u); moonGlow(u);"),
]


def edit(p, pairs, mark):
    s = open(p, encoding="utf-8").read()
    if mark in s:
        print("skip (patched)", p); return
    for old, new in pairs:
        assert s.count(old) == 1, (p, old[:60], s.count(old)); s = s.replace(old, new)
    with open(p, "r+", encoding="utf-8") as f:
        f.write(s); f.truncate()
    print("patched", p)


for d in sys.argv[1:]:
    edit(d + "/living-sky.js", SKY, "function eclipse(kind, L)")
    edit(d + "/living-lens.js", LENS, "function moonGlow(u)")
