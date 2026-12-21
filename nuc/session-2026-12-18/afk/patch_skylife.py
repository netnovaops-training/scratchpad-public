"""AFK 12-18 (Jason: "sun bigger like it's rising and the moon bigger like it's setting ... clouds fluffy and bright ...
sunrise or sunset colours ... trails of planes ... migrating birds or flying birds ... going through so that something's
going on up there", "a basic sprite that moves", "they just have to flap").

On a sky-strip scene, in the band painter:
- sun and moon up to ~1.9x near the horizon (was 1.5x);
- sunrise / sunset clouds lit stronger, gold toward the sun, pink away from it;
- birds (living-birds sprite: body, head, tail, wings in 12 flap frames drawn once, then blitted): a V of geese, a
  small loose flock, or one crow; cross in any direction, flap-and-glide, fade in and out, sometimes shrink away into
  the distance; behind the branches, in front of the clouds; day, morning and evening, not at night or in a storm;
- plane contrails high up: a bright dot, a line that widens and fades over ~70 s, tinted at sunrise / sunset;
- reduced motion: none of the moving ones.
Run in the folder holding living/living-sky.js.
"""
import sys
P = "living/living-sky.js"
s = open(P, encoding="utf-8").read()
FN_AT = "  function drawSun(c, L, w, H) {"
FNS = r'''  // 12-18 sky life: birds and plane contrails passing through (never more than 2 groups and 1 plane at once)
  const BF = 12, birdSheet = (() => {                  // one sprite sheet, drawn once: 12 flap frames, 64 px cells
    const c = off(); c.width = 64 * BF; c.height = 64; const x = c.getContext("2d"); x.fillStyle = "#fff";
    for (let f = 0; f < BF; f++) {
      const a = Math.sin(f / BF * Math.PI * 2), cx = 32 + 64 * f, cy = 32, tipY = -20 * a, midY = -8 * a;
      x.beginPath();                                          // wings: tapered, the inner part lags the tip
      x.moveTo(cx - 3, cy - 1); x.quadraticCurveTo(cx - 12, cy + midY - 4, cx - 27, cy + tipY);
      x.quadraticCurveTo(cx - 13, cy + midY + 2, cx - 3, cy + 3);
      x.lineTo(cx + 3, cy + 3); x.quadraticCurveTo(cx + 13, cy + midY + 2, cx + 27, cy + tipY);
      x.quadraticCurveTo(cx + 12, cy + midY - 4, cx + 3, cy - 1); x.closePath(); x.fill();
      x.beginPath(); x.ellipse(cx, cy + 1, 7, 3.2, 0, 0, 7); x.fill();                  // body
      x.beginPath(); x.arc(cx + 8, cy - .5, 2.6, 0, 7); x.fill();                        // head
      x.beginPath(); x.moveTo(cx - 6, cy); x.lineTo(cx - 13, cy - 2.5); x.lineTo(cx - 13, cy + 4); x.closePath(); x.fill();   // tail
    }
    return c;
  })();
  const tinted = {};                                     // the sheet in one colour (silhouette), made once per colour
  function sheetIn(col) {
    if (tinted[col]) return tinted[col];
    const c = off(); c.width = birdSheet.width; c.height = 64; const x = c.getContext("2d");
    x.drawImage(birdSheet, 0, 0); x.globalCompositeOperation = "source-in"; x.fillStyle = col; x.fillRect(0, 0, c.width, 64);
    return (tinted[col] = c);
  }
  const R2 = (a, b) => a + Math.random() * (b - a), flocks = [], planes = [];
  let nextFlock = R2(8, 25), nextPlane = R2(30, 90), lastLifeT = 0;
  function newFlock() {
    const kind = Math.random(), ang = Math.random() < .7 ? (Math.random() < .5 ? 0 : Math.PI) + R2(-.25, .25) : R2(0, Math.PI * 2);
    const vx = Math.cos(ang), vy = Math.sin(ang) * .5, n = kind < .35 ? 5 + Math.floor(Math.random() * 7) : kind < .8 ? 3 + Math.floor(Math.random() * 4) : 1;
    const big = kind < .35 ? 1 : kind < .8 ? .6 : .95, sp = kind < .35 ? .022 : kind < .8 ? .04 : .03;   // screen widths per second
    const sx = vx > 0 ? -.05 : vx < 0 ? 1.05 : R2(.2, .8), sy = R2(.12, .55);
    const birds = Array.from({ length: n }, (_, i) => {
      const k = Math.ceil(i / 2), side = i % 2 ? 1 : -1;
      return kind < .35 ? { bx: -k * .025, by: side * k * .018, ph: R2(0, BF), fr: R2(.8, 1.1) }               // V of geese
        : { bx: R2(-.04, 0), by: R2(-.025, .025), ph: R2(0, BF), fr: R2(1.6, 2.4) };                            // loose flock / one crow
    });
    flocks.push({ x: sx, y: sy, vx: vx * sp, vy: vy * sp, ang, birds, big, glide: kind >= .35, t: 0, life: R2(28, 60), away: Math.random() < .35 });
  }
  sky.life = { flocks, planes, flock: () => newFlock(), plane: () => { nextPlane = 0; } };   // read / poked by the check scripts
  function skyLife(c, L, w, H, T) {
    const dt = Math.min(.25, Math.max(0, T - lastLifeT)); lastLifeT = T;
    if (calm) return;
    const ok2 = L.NIGHT < .55 && L.STORM < .3 && sky.rain < .5;
    nextFlock -= dt; nextPlane -= dt;
    if (ok2 && nextFlock <= 0 && flocks.length < 2) { newFlock(); nextFlock = R2(25, 80); }
    if (ok2 && nextPlane <= 0 && !planes.length && sky.cloud < .7) { const d = Math.random() < .5 ? 1 : -1;
      planes.push({ x: d > 0 ? -.02 : 1.02, y: R2(.05, .3), vx: d * R2(.0035, .006), vy: R2(-.0008, .0008), pts: [], t: 0 }); nextPlane = R2(120, 300); }
    const lo = lowK(L.s.alt) * (L.NIGHT < .9 ? 1 : 0);
    // contrails: a line that widens and fades, white by day, gold / pink when the sun is low
    const tc = lo > .3 ? [255, Math.round(210 - 60 * lo), Math.round(190 - 60 * lo)] : [250, 252, 255];
    for (let i = planes.length - 1; i >= 0; i--) { const p = planes[i]; p.t += dt;
      if (p.x > -.05 && p.x < 1.05) { p.x += p.vx * dt; p.y += p.vy * dt; if (!p.pts.length || p.t - p.pts[p.pts.length - 1][2] > .5) p.pts.push([p.x, p.y, p.t]); }
      p.pts = p.pts.filter(q => p.t - q[2] < 70); if (!p.pts.length) { planes.splice(i, 1); continue; }
      c.save(); c.lineCap = "round";
      for (let j = 1; j < p.pts.length; j++) { const [x0, y0, t0] = p.pts[j - 1], [x1, y1] = p.pts[j], age = p.t - t0;
        c.strokeStyle = `rgba(${tc},${(.42 * (1 - age / 70) * Math.min(1, age / 2 + .3) * (1 - sky.cloud * .6)).toFixed(3)})`;
        c.lineWidth = (1 + age * .09) * w / 1500; c.beginPath(); c.moveTo(x0 * w, y0 * H); c.lineTo(x1 * w, y1 * H); c.stroke(); }
      if (p.x > -.05 && p.x < 1.05) { c.fillStyle = "rgba(255,255,250,.85)"; c.fillRect(p.x * w - 1, p.y * H - .6, 2.2, 1.2); }
      c.restore();
    }
    // birds: dark silhouettes (warm-dark at sunrise / sunset), fade in 2 s and out 3 s, some shrink away
    const sheet = sheetIn(lo > .3 ? "rgb(34,22,24)" : "rgb(26,30,36)"), unit = H * .03;
    for (let i = flocks.length - 1; i >= 0; i--) { const g = flocks[i]; g.t += dt; g.x += g.vx * dt; g.y += g.vy * dt + Math.sin(g.t * .7) * .0006 * dt * 60;
      const fade = Math.min(1, g.t / 2, (g.life - g.t) / 3), far = g.away ? Math.max(.35, 1 - g.t / g.life * .65) : 1;
      if (fade <= 0 || g.x < -.15 || g.x > 1.15 || g.y < -.1 || g.y > .8) { flocks.splice(i, 1); continue; }
      const dir = Math.cos(g.ang) >= 0 ? 1 : -1;
      for (const b of g.birds) {
        const gl = g.glide && Math.sin(g.t * .9 + b.ph) > .4;                    // flap a few times, then glide
        if (!gl) b.ph = (b.ph + dt * b.fr * BF) % BF;
        const fr = gl ? 3 : Math.floor(b.ph), sz = unit * g.big * far * (.85 + .15 * Math.sin(b.ph));
        const x = (g.x + b.bx * far * (dir)) * w, y = (g.y + b.by * far) * H + Math.sin(g.t * 2 + b.ph) * unit * .08;
        c.save(); c.globalAlpha = .9 * fade * (L.NIGHT > .3 ? .6 : 1); c.translate(x, y); c.scale(dir, 1);
        c.drawImage(sheet, fr * 64, 0, 64, 64, -sz, -sz, sz * 2, sz * 2); c.restore();
      }
    }
  }
'''
if s.count(FN_AT) != 1:
    sys.exit("no drawSun")
s = s.replace(FN_AT, FNS + FN_AT)
PAIRS = [
    ("const grow = alt => 1 + .5 * (1 - Math.min(1, Math.max(0, alt) / .35));",
     "const grow = alt => 1 + .9 * Math.pow(1 - Math.min(1, Math.max(0, alt) / .3), 1.5);   // 12-18 Jason: big rising sun / setting moon"),
    ("const gold = lowK(L.s.alt) * Math.min(1, Math.max(0, (L.s.alt + .1) / .1)) * (1 - L.STORM) * .55;",
     "const gold = lowK(L.s.alt) * Math.min(1, Math.max(0, (L.s.alt + .1) / .1)) * (1 - L.STORM) * .8;"),
    ("rg.addColorStop(0, `rgba(255,150,80,${gold.toFixed(3)})`); rg.addColorStop(.5, `rgba(250,120,110,${(gold * .5).toFixed(3)})`); rg.addColorStop(1, `rgba(200,110,140,${(gold * .2).toFixed(3)})`);",
     "rg.addColorStop(0, `rgba(255,178,92,${gold.toFixed(3)})`); rg.addColorStop(.45, `rgba(255,128,104,${(gold * .7).toFixed(3)})`); rg.addColorStop(1, `rgba(214,112,160,${(gold * .45).toFixed(3)})`);"),
    ("    const mt = stage._meteor;", "    skyLife(v, L, w, H, T);   // 12-18 birds + contrails, in front of the clouds, behind the branches\n    const mt = stage._meteor;"),
]
for old, new in PAIRS:
    if s.count(old) != 1:
        sys.exit(f"pattern count {s.count(old)}: {old[:50]}")
    s = s.replace(old, new)
open(P, "w", encoding="utf-8").write(s)
print("ok")
