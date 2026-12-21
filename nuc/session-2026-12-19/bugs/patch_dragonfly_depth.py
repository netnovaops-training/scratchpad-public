"""12-20 Jason: "The dragonfly's needs depth when flying across the lake". Each dragonfly now lives on the water plane:
a ground point (x, gy) plus a height above it. Perspective scale s comes from gy (scene water_top = far shore, small
and slow; bottom of the picture = near, big): size, wobble, wing beat width and on-screen speed all follow s. The
reflection sits under its own ground point, the same height below the water (when that point is water).
Works for any scene (uses water_top + the water mask). Usage: python3 patch_dragonfly_depth.py <living dir>"""
import sys, pathlib

p = pathlib.Path(sys.argv[1]) / "living.js"
PAIRS = [
    # perspective helpers, next to mirror()
    ("    const bugs = Array.from({ length: 7 },",
     "    // 12-20 depth: perspective scale on the water plane (far shore small, near big) + a water test at a ground point\n"
     "    const WT = sc.water_top ?? .26, depthS = gy => .35 + 1.45 * Math.min(1, Math.max(0, (gy - WT) / (1 - WT))) ** 1.3;\n"
     "    const wetAt = (x, y) => !!wGrid && x >= 0 && x < 1 && y >= 0 && y < 1 && !!wGrid[Math.min(WG[1] - 1, y * WG[1] | 0) * WG[0] + Math.min(WG[0] - 1, x * WG[0] | 0)];\n"
     "    const bugs = Array.from({ length: 7 },"),
    ("Object.assign(b, { on: true, out: false, x: Math.random() < .5 ? -.06 : 1.06, y: R(.2, .5), vx: 0, vy: 0, t: 0 });",
     "Object.assign(b, { on: true, out: false, x: Math.random() < .5 ? -.06 : 1.06, gy: R(.35, .85), alt: R(.02, .06), vx: 0, vg: 0, va: 0, t: 0 });"),
    ("b.tx = b.x < .5 ? -.2 : 1.2; b.ty = b.y - R(.1, .25); b.t = 1e9; }",
     "b.tx = b.x < .5 ? -.2 : 1.2; b.tg = b.gy; b.ta = b.alt + R(.15, .3); b.t = 1e9; }"),
    ("if (Math.random() < .45 && dips.length) { [b.tx, b.ty] = dips[Math.floor(R(0, dips.length))]; b.dip = 1; }\n"
     "          else { b.tx = R(.05, .95); b.ty = R(EXF ? -.12 : .1, .9); b.dip = 0; }   // 12-18 anywhere, near and far",
     "if (Math.random() < .45 && dips.length) { [b.tx, b.tg] = dips[Math.floor(R(0, dips.length))]; b.ta = 0; b.dip = 1; }\n"
     "          else { b.tx = R(.05, .95); b.tg = R(WT + .03, .97); b.ta = R(.01, .05) + (b.tg < WT + .2 ? R(0, .08) : 0); b.dip = 0; }   // 12-20 a ground point + height, near and far"),
    ("        b.vx = (b.vx + (b.tx - b.x) * sp * f) * .9 ** f; b.vy = (b.vy + (b.ty - b.y) * sp * f) * .9 ** f;\n"
     "        b.x += b.vx * f; b.y += b.vy * f; b.t -= f; b.ph += .05 * f;\n"
     "        if (b.dip && Math.hypot(b.tx - b.x, b.ty - b.y) < .004) { rings.push({ x: b.tx, y: b.ty, r: 0 }); b.dip = 0; b.t = 0; }\n"
     "        const bx = (b.x + Math.sin(b.ph) * .004) * W, by = (b.y + Math.sin(b.ph * 1.7) * .006) * H;   // hover wobble",
     "        const s = depthS(b.gy);                             // 12-20 far = small and slow on screen\n"
     "        b.vx = (b.vx + (b.tx - b.x) * sp * f) * .9 ** f; b.vg = (b.vg + (b.tg - b.gy) * sp * f) * .9 ** f; b.va = (b.va + (b.ta - b.alt) * sp * f) * .9 ** f;\n"
     "        b.x += b.vx * f * s; b.gy += b.vg * f * s; b.alt = Math.max(0, b.alt + b.va * f * s); b.y = b.gy - b.alt * s; b.t -= f; b.ph += .05 * f;\n"
     "        if (b.dip && Math.hypot(b.tx - b.x, b.tg - b.gy) < .004 && b.alt < .006) { rings.push({ x: b.tx, y: b.tg, r: 0 }); b.dip = 0; b.t = 0; }\n"
     "        const bx = (b.x + Math.sin(b.ph) * .004 * s) * W, by = (b.y + Math.sin(b.ph * 1.7) * .006 * s) * H;   // hover wobble"),
    ("        ctx.beginPath(); ctx.arc(bx, by, 1.3 * k, 0, 7); ctx.fill();\n"
     "        ctx.strokeStyle = \"rgba(230,240,255,.35)\"; ctx.lineWidth = .7 * k;      // flickering wings\n"
     "        const wg = Math.sin(ts / 18) * 2.2 * k;\n"
     "        ctx.beginPath(); ctx.moveTo(bx - wg, by - 1.5 * k); ctx.lineTo(bx + wg, by - 1.5 * k); ctx.stroke();\n"
     "        const byr = mirror(bx / W, by / H, .025);   // 12-18 its reflection in the water\n"
     "        if (byr > 0) { const rx = bx + Math.sin(ts / 260 + b.ph) * 1.2 * k, ry = byr * H;\n"
     "          ctx.fillStyle = \"rgba(12,16,14,.32)\"; ctx.beginPath(); ctx.ellipse(rx, ry, 1.5 * k, 1 * k, 0, 0, 7); ctx.fill();\n"
     "          ctx.strokeStyle = \"rgba(220,232,250,.12)\"; ctx.beginPath(); ctx.moveTo(rx - wg, ry + 1.2 * k); ctx.lineTo(rx + wg, ry + 1.2 * k); ctx.stroke(); }",
     "        ctx.beginPath(); ctx.arc(bx, by, 1.3 * k * s, 0, 7); ctx.fill();\n"
     "        ctx.strokeStyle = \"rgba(230,240,255,.35)\"; ctx.lineWidth = .7 * k * Math.max(.6, s);      // flickering wings\n"
     "        const wg = Math.sin(ts / 18) * 2.2 * k * s;\n"
     "        ctx.beginPath(); ctx.moveTo(bx - wg, by - 1.5 * k * s); ctx.lineTo(bx + wg, by - 1.5 * k * s); ctx.stroke();\n"
     "        if (wetAt(b.x, b.gy)) {   // 12-20 reflection under its own water point, as far below as it flies above\n"
     "          const rx = bx + Math.sin(ts / 260 + b.ph) * 1.2 * k * s, ry = (b.gy + b.alt * s * .9) * H;\n"
     "          ctx.fillStyle = \"rgba(12,16,14,.32)\"; ctx.beginPath(); ctx.ellipse(rx, ry, 1.5 * k * s, 1 * k * s, 0, 0, 7); ctx.fill();\n"
     "          ctx.strokeStyle = \"rgba(220,232,250,.12)\"; ctx.beginPath(); ctx.moveTo(rx - wg, ry + 1.2 * k * s); ctx.lineTo(rx + wg, ry + 1.2 * k * s); ctx.stroke(); }"),
]
with open(p, "r+", encoding="utf-8") as f:
    s = f.read()
    for old, new in PAIRS:
        if new in s:
            continue
        assert s.count(old) == 1, (old[:80], s.count(old))
        s = s.replace(old, new)
    f.seek(0); f.write(s); f.truncate()
print("patched", p)
