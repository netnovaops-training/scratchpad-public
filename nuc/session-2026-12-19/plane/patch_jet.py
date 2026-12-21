"""12-19 Jason: "a simple plane that flys over head with jet trails and blinking red and green lights on either sides
at every 20 mins or so that leaves a reflection in the pond that flys in any direction from one side to the next".
Kept the old distant contrail planes too (his answer: "Keep both").

- One jet about every 20 min (17-23 min; the first 2-20 min after load), day or night, not in storms / heavy rain.
  ?plane=1 sends one after 3 s for checks.
- Any direction: enters on one side of the sky (left, right or top), leaves on another, ~70-110 s across.
- Small grey body + swept wings by day; two thin engine trails that widen and fade (dimmer at night).
- Red light on one wingtip, green on the other, blinking together ~once a second, white tail strobe double-flash.
- Reflection: the live pond mirror carries the plane and its trails; the lights also get their own rippled
  streaks on the water (uniform JET, glitter pass), so they show even where the mirror is weak.
- Reduced motion (calm): no jet, like the other sky life.

Usage on the NUC: python3 patch_jet.py <living dir>   (edits in place, r+ / truncate)
"""
import sys, pathlib

d = pathlib.Path(sys.argv[1])


def patch(name, pairs):
    p = d / name
    with open(p, "r+", encoding="utf-8") as f:
        s = f.read()
        for old, new in pairs:
            if new in s:
                continue
            assert s.count(old) == 1, (name, old[:70], s.count(old))
            s = s.replace(old, new)
        f.seek(0); f.write(s); f.truncate()
    print("patched", p)


JET_JS = r'''
  // 12-19 the jet: about every 20 min, any direction, blinking red + green wing lights, engine trails; mirrored in the pond
  const jets = []; let nextJet = /[?&]plane=1\b/.test(location.search) ? 3 : R2(120, 1200);
  function newJet() {
    const side = () => Math.floor(Math.random() * 3), at = s => s === 0 ? [-.04, R2(.3, .6)] : s === 1 ? [1.04, R2(.3, .6)] : [R2(.08, .92), .12];
    const s0 = side(); let s1 = side(); while (s1 === s0) s1 = side();
    const [x0, y0] = at(s0), [x1, y1] = at(s1);
    jets.push({ x0, y0, x1, y1, dur: R2(70, 110), t: 0, pts: [], ph: R2(0, 1) });
  }
  function drawJets(c, L, w, H, dt) {
    if (!calm && L.STORM < .5 && sky.rain < .6) { nextJet -= dt; if (nextJet <= 0 && !jets.length) { newJet(); nextJet = R2(17, 23) * 60; } }
    sky.jet = null;
    const night = L.NIGHT, u = H * .02;
    for (let i = jets.length - 1; i >= 0; i--) { const j = jets[i]; j.t += dt;
      const f = j.t / j.dur, x = j.x0 + (j.x1 - j.x0) * f, y = j.y0 + (j.y1 - j.y0) * f, a = Math.atan2((j.y1 - j.y0) * H, (j.x1 - j.x0) * w);
      if (f <= 1 && (!j.pts.length || j.t - j.pts[j.pts.length - 1][2] > .4)) j.pts.push([x, y, j.t]);
      j.pts = j.pts.filter(q => j.t - q[2] < 55); if (f > 1 && !j.pts.length) { jets.splice(i, 1); continue; }
      const vis = 1 - sky.cloud * .7;
      // engine trails: two thin lines just behind the wings, widening and fading
      c.save(); c.lineCap = "round";
      for (const off of [-.35, .35]) { const ox = -Math.sin(a) * u * off, oy = Math.cos(a) * u * off;
        for (let k = 1; k < j.pts.length; k++) { const [xa, ya, ta] = j.pts[k - 1], [xb, yb] = j.pts[k], age = j.t - ta;
          c.strokeStyle = `rgba(250,252,255,${(.5 * (1 - age / 55) * Math.min(1, age / 1.5 + .15) * vis * (1 - .7 * night)).toFixed(3)})`;
          c.lineWidth = (.8 + age * .07) * w / 1500; c.beginPath(); c.moveTo(xa * w + ox, ya * H + oy); c.lineTo(xb * w + ox, yb * H + oy); c.stroke(); } }
      c.restore();
      if (f > 1) continue;
      const fade = Math.min(1, j.t / 3, (j.dur - j.t) / 3), px = x * w, py = y * H;
      c.save(); c.translate(px, py); c.rotate(a);
      if (night < .8) { c.globalAlpha = fade * (1 - night) * vis * .85; c.fillStyle = "rgb(70,74,82)";   // body + swept wings + tail
        c.beginPath(); c.ellipse(0, 0, u * .55, u * .07, 0, 0, Math.PI * 2); c.fill();
        c.beginPath(); c.moveTo(u * .08, 0); c.lineTo(-u * .16, -u * .5); c.lineTo(-u * .24, -u * .5); c.lineTo(-u * .1, 0); c.lineTo(-u * .24, u * .5); c.lineTo(-u * .16, u * .5); c.closePath(); c.fill();
        c.beginPath(); c.moveTo(-u * .42, 0); c.lineTo(-u * .55, -u * .17); c.lineTo(-u * .58, u * .17); c.closePath(); c.fill(); }
      const bt = (j.t + j.ph) % 1.1, blink = bt < .5 ? 1 : bt < .65 ? 1 - (bt - .5) / .15 : 0, st = (j.t * 1.0) % 1.5, strobe = st < .05 || (st > .14 && st < .19) ? 1 : 0;
      const glow = (cx, cy, col, k, r) => { if (k <= 0) return; const g = c.createRadialGradient(cx, cy, 0, cx, cy, r);
        g.addColorStop(0, `rgba(${col},${k})`); g.addColorStop(.35, `rgba(${col},${k * .45})`); g.addColorStop(1, `rgba(${col},0)`); c.fillStyle = g; c.fillRect(cx - r, cy - r, 2 * r, 2 * r); };
      c.globalAlpha = fade * vis; c.globalCompositeOperation = "lighter"; const lr = u * (.18 + .3 * night);
      glow(-u * .2, -u * .52, "255,45,35", blink * (.55 + .45 * night), lr);    // red wingtip
      glow(-u * .2, u * .52, "60,255,110", blink * (.55 + .45 * night), lr);    // green wingtip
      glow(-u * .56, 0, "255,255,255", strobe * (.5 + .5 * night), lr * 1.2);   // white tail strobe
      c.restore();
      const m = sky.mirror; if (m) sky.jet = [x, (y - m[1]) / m[2], blink * fade * vis * (.35 + .65 * night), blink * fade * vis * (.35 + .65 * night)];
    }
  }
'''

SK = [
    ("  sky.life = { flocks, planes, flock: () => newFlock(), plane: () => { nextPlane = 0; } };",
     "  sky.life = { flocks, planes, flock: () => newFlock(), plane: () => { nextPlane = 0; }, jets, jet: () => { nextJet = 0; } };"
     + JET_JS),
    ("    const dt = Math.min(.25, Math.max(0, T - lastLifeT)); lastLifeT = T;\n    if (calm) return;",
     "    const dt = Math.min(.25, Math.max(0, T - lastLifeT)); lastLifeT = T;\n    drawJets(c, L, w, H, dt);\n    if (calm) return;"),
    ('"RB", "LUN", "MIR"])', '"RB", "LUN", "MIR", "JET"])'),
    ("gl.uniform4fv(U.MIR, sky.mirror || [0, 0, 1, 0]);",
     "gl.uniform4fv(U.MIR, sky.mirror || [0, 0, 1, 0]); gl.uniform4fv(U.JET, sky.jet || [0, 0, 0, 0]);"),
]

SH = [
    ("uniform vec4 MIR;", "uniform vec4 MIR;uniform vec4 JET;   // 12-19 jet: x, photo y, red, green"),
    ("  // 12-17 moon in the sky (real position + phase), halo, silver cloud edges, moonlight on far things",
     "  // 12-19 the jet's wing lights on the water: two rippled vertical streaks under the mirrored plane\n"
     "  if(JET.z+JET.w>.002){float jy=2.*(MIR.w>.5?MIR.x:WTOP)-JET.y;\n"
     "   for(int i=0;i<2;i++){float sx=i==0?-.0025:.0025;vec2 jd=vec2((p.x-JET.x-sx)*ASP,p.y-jy)+nr(p)*vec2(.004,.012);\n"
     "    float js=exp(-jd.x*jd.x/.000012)*exp(-jd.y*jd.y/.0009)*(.45+sp*1.5);\n"
     "    L+=(i==0?vec3(1.,.18,.12)*JET.z:vec3(.25,1.,.42)*JET.w)*js*wa*1.6;}}\n"
     "  // 12-17 moon in the sky (real position + phase), halo, silver cloud edges, moonlight on far things"),
]

patch("living-sky.js", SK)
patch("living-shader.js", SH)
