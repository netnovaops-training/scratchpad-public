"""12-20 Jason: "the dragon flys and the laterns don't leave any impressions on the water". Lanterns: each one sends
out soft rings as it bobs (every ~2-3.5 s), drawn in its own warm light on the add-on canvas (so they show at night),
flattened like the light pool; every other ring also goes into the engine's ring list (L.rings) so the water shader
bends the reflection around it. Dragonflies: a small ring under one skimming low over water (about once a second),
besides the dip rings they already make. Reduced motion: no new rings (same as the other ripples).
Usage: python3 patch_water_marks.py <living dir> <lanterns addon.js>   (in place, r+ / truncate)"""
import sys, pathlib

def patch(p, pairs, mark):
    p = pathlib.Path(p); s = p.read_text(encoding="utf-8")
    if mark in s: print("already", p); return
    for o, n in pairs:
        assert s.count(o) == 1, (p.name, o[:70], s.count(o)); s = s.replace(o, n)
    with open(p, "r+", encoding="utf-8") as f: f.write(s); f.truncate()
    print("patched", p)

patch(pathlib.Path(sys.argv[1]) / "living.js", [
    ("        if (b.dip && Math.hypot(b.tx - b.x, b.tg - b.gy) < .004 && b.alt < .006) { rings.push({ x: b.tx, y: b.tg, r: 0 }); b.dip = 0; b.t = 0; }\n",
     "        if (b.dip && Math.hypot(b.tx - b.x, b.tg - b.gy) < .004 && b.alt < .006) { rings.push({ x: b.tx, y: b.tg, r: 0 }); b.dip = 0; b.t = 0; }\n"
     "        // 12-20 Jason \"impressions on the water\": skimming low over water leaves small rings behind it\n"
     "        if (!b.out && b.alt < .014 && (b.sk = (b.sk ?? R(0, 60)) - f) <= 0) { b.sk = R(45, 90); if (wetAt(b.x, b.gy)) rings.push({ x: b.x, y: b.gy, r: 0, m: 20, v: .28, o: 1 }); }\n"),
    ("        if (stage.classList.contains(\"gl-video\")) continue;\n        ctx.strokeStyle = `rgba(235,245,255,${a * (st.time",
     "        const glr = stage.classList.contains(\"gl-video\"); if (glr && !r.o) continue;   // 12-20 r.o: a faint outline too (dragonfly skim rings)\n        ctx.strokeStyle = `rgba(235,245,255,${a * (glr ? .45 : 1) * (st.time"),
], "impressions on the water")

if len(sys.argv) < 3 or not pathlib.Path(sys.argv[2]).exists(): print("no lanterns add-on here, living.js only"); sys.exit()
patch(sys.argv[2], [
    ("    function draw(o, k, t, reflect) {\n",
     "    // 12-20 Jason \"impressions on the water\": rings spreading from each lantern as it bobs, in its own light\n"
     "    function ripples(o, k) {\n"
     "      if (!o.rg || !o.rg.length) return;\n"
     "      const depth = (o.v - wt) / (1 - wt), S = px.w * (cfg.size ?? .018) * (.45 + 1.1 * depth), bx = px.x + o.u * px.w, by = px.y + o.v * px.h + S * .12;\n"
     "      g.save(); g.globalCompositeOperation = \"lighter\"; g.lineWidth = Math.max(.8, S * .045);\n"
     "      for (const a of o.rg) { const q = a / 3.2, r = S * (.75 + 2.6 * q), al = (1 - q) * (1 - q) * .5 * k;\n"
     "        g.strokeStyle = `rgba(255,186,105,${al.toFixed(3)})`; g.beginPath(); g.ellipse(bx, by, r, r * .28, 0, 0, 6.29); g.stroke(); }\n"
     "      g.restore();\n"
     "    }\n\n"
     "    function draw(o, k, t, reflect) {\n"),
    ("          o.yaw += o.spin * dt * (1 + wind);\n",
     "          o.yaw += o.spin * dt * (1 + wind);\n"
     "          o.rg = (o.rg || []).map(a => a + dt).filter(a => a < 3.2);\n"
     "          if (vis > .3 && (o.rk = (o.rk ?? R(0, 3)) - dt) <= 0) { o.rk = R(2, 3.5); o.rg.push(0);\n"
     "            if ((o.rn = !o.rn) && L && L.rings) L.rings.push({ x: o.u, y: o.v + .004, r: 0, m: 22, v: .18 }); }   // every other one bends the reflection too\n"),
    ("      for (const o of lan) draw(o, vis, T, true);    // reflections first\n",
     "      for (const o of lan) ripples(o, vis);          // 12-20 rings on the water, under everything\n"
     "      for (const o of lan) draw(o, vis, T, true);    // reflections first\n"),
], "impressions on the water")
