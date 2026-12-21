"""12-18 Jason: "Can the bugs be a reflection too and fireflys" / "fireflies also illuminate the scene and go anywhere
in the fore and background ... as well as the dragonflies" / "cut off in the water".
Patches s-/w- living.js (fx canvas) and living-sky.js (branch reflection fade). Run once; asserts each anchor."""
import pathlib, sys
D = pathlib.Path(__file__).parent

def sub(t, a, b, n=1):
    assert t.count(a) == n, (a[:70], t.count(a)); return t.replace(a, b)

for p in ("s", "w"):
    f = D / f"{p}-living.js"; t = f.read_text(encoding="utf-8")
    if "mirror = (x, y, lift)" in t: continue   # already patched
    # 1. firefly pulse was commented out by patch_fxsky (q.ph never advanced)
    t = sub(t, "q.y + q.vy * f));   // 12-18 up to just over the new tree tops q.ph += .04 * f;",
               "q.y + q.vy * f)); q.ph += .04 * f;   // 12-18 from just over the new tree tops down to the near bank")
    t = sub(t, "Math.min(.85, Math.max(want.flies", "Math.min(.96, Math.max(want.flies")
    t = sub(t, "y: R(EXF ? -.05 : .15, .8), vx: 0", "y: R(EXF ? -.05 : .15, .95), vx: 0")
    # 2. dragonflies roam the whole picture: high over the trees down to the near water
    t = sub(t, "else { b.tx = R(.15, .95); b.ty = R(.18, .55); b.dip = 0; }",
               "else { b.tx = R(.05, .95); b.ty = R(EXF ? -.12 : .1, .9); b.dip = 0; }   // 12-18 anywhere, near and far")
    # 3. water lookup + mirror helper, after the dips line
    t = sub(t, "    const dips = sc.dips.map(([x, y]) => [x / 100, y / 100]);\n",
      "    const dips = sc.dips.map(([x, y]) => [x / 100, y / 100]);\n"
      "    // 12-18 reflections of fireflies and dragonflies: a 192x104 copy of the water mask (alpha = water) and each\n"
      "    // column's first water row (the far shore). Over land: mirrored about that shore line, squashed (.7); over water:\n"
      "    // just below. Drawn only where the mirrored spot is water.\n"
      "    let wGrid = null, wTop = null; const WG = [192, 104];\n"
      "    if (sc.water) { const im = new Image(); im.onload = () => { try {\n"
      "      const c = document.createElement(\"canvas\"); [c.width, c.height] = WG; const g = c.getContext(\"2d\"); g.drawImage(im, 0, 0, WG[0], WG[1]);\n"
      "      const d = g.getImageData(0, 0, WG[0], WG[1]).data; wGrid = new Uint8Array(WG[0] * WG[1]); wTop = new Float32Array(WG[0]).fill(2);\n"
      "      for (let i = 0; i < wGrid.length; i++) wGrid[i] = d[i * 4 + 3] > 128;\n"
      "      for (let x = 0; x < WG[0]; x++) for (let y = 0; y < WG[1]; y++) if (wGrid[y * WG[0] + x]) { wTop[x] = y / WG[1]; break; }\n"
      "    } catch (e) { wGrid = null; } }; im.src = sc.water; }\n"
      "    const mirror = (x, y, lift) => {   // x, y in picture units -> reflected y, or -1 when it would not land on water\n"
      "      if (!wGrid || x < 0 || x >= 1) return -1;\n"
      "      const gx = Math.min(WG[0] - 1, x * WG[0] | 0), top = wTop[gx];\n"
      "      const yr = y < top ? top + (top - y) * .7 : y + lift;\n"
      "      if (yr >= 1) return -1; return wGrid[Math.min(WG[1] - 1, yr * WG[1] | 0) * WG[0] + gx] ? yr : -1;\n"
      "    };\n")
    # 4. dragonfly reflection: faint dark dot + wing tick under it, rippling
    t = sub(t, "        ctx.beginPath(); ctx.moveTo(bx - wg, by - 1.5 * k); ctx.lineTo(bx + wg, by - 1.5 * k); ctx.stroke();\n",
      "        ctx.beginPath(); ctx.moveTo(bx - wg, by - 1.5 * k); ctx.lineTo(bx + wg, by - 1.5 * k); ctx.stroke();\n"
      "        const byr = mirror(bx / W, by / H, .025);   // 12-18 its reflection in the water\n"
      "        if (byr > 0) { const rx = bx + Math.sin(ts / 260 + b.ph) * 1.2 * k, ry = byr * H;\n"
      "          ctx.fillStyle = \"rgba(12,16,14,.32)\"; ctx.beginPath(); ctx.ellipse(rx, ry, 1.5 * k, 1 * k, 0, 0, 7); ctx.fill();\n"
      "          ctx.strokeStyle = \"rgba(220,232,250,.12)\"; ctx.beginPath(); ctx.moveTo(rx - wg, ry + 1.2 * k); ctx.lineTo(rx + wg, ry + 1.2 * k); ctx.stroke(); }\n")
    # 5. fireflies: nearer = bigger (lower in the picture), a wide soft light pool on what is around them, reflection
    t = sub(t, "        const glow = Math.max(0, Math.sin(q.ph)) ** 2, x = q.x * W, y = q.y * H, rr = (3 + glow * 6) * k;\n"
               "        const g = ctx.createRadialGradient(x, y, 0, x, y, rr);\n"
               "        g.addColorStop(0, `rgba(230,255,140,${(.25 + glow * .7) * lvl.flies})`); g.addColorStop(1, \"rgba(200,255,100,0)\");\n"
               "        ctx.fillStyle = g; ctx.beginPath(); ctx.arc(x, y, rr, 0, 7); ctx.fill();\n",
      "        const near = .6 + 1.1 * Math.max(0, Math.min(1, q.y)), glow = Math.max(0, Math.sin(q.ph)) ** 2, x = q.x * W, y = q.y * H, rr = (3 + glow * 6) * k * near;\n"
      "        if (glow > .05) {                                     // 12-18 lights the leaves / water around it (additive, wide, faint)\n"
      "          const lr = 46 * k * near, lg = ctx.createRadialGradient(x, y, 0, x, y, lr); ctx.globalCompositeOperation = \"lighter\";\n"
      "          lg.addColorStop(0, `rgba(170,210,90,${(.16 * glow * lvl.flies).toFixed(3)})`); lg.addColorStop(1, \"rgba(170,210,90,0)\");\n"
      "          ctx.fillStyle = lg; ctx.beginPath(); ctx.arc(x, y, lr, 0, 7); ctx.fill(); ctx.globalCompositeOperation = \"source-over\";\n"
      "        }\n"
      "        const g = ctx.createRadialGradient(x, y, 0, x, y, rr);\n"
      "        g.addColorStop(0, `rgba(230,255,140,${(.25 + glow * .7) * lvl.flies})`); g.addColorStop(1, \"rgba(200,255,100,0)\");\n"
      "        ctx.fillStyle = g; ctx.beginPath(); ctx.arc(x, y, rr, 0, 7); ctx.fill();\n"
      "        const yr = mirror(q.x, q.y, .03);                     // 12-18 a dimmer, slightly stretched copy in the water\n"
      "        if (yr > 0) { const rx = x + Math.sin(ts / 300 + q.ph * 3) * 1.5 * k, ry = yr * H, g2 = ctx.createRadialGradient(rx, ry, 0, rx, ry, rr * 1.1);\n"
      "          g2.addColorStop(0, `rgba(220,250,140,${((.12 + glow * .4) * lvl.flies).toFixed(3)})`); g2.addColorStop(1, \"rgba(200,255,100,0)\");\n"
      "          ctx.fillStyle = g2; ctx.beginPath(); ctx.ellipse(rx, ry, rr * 1.1, rr * 1.5, 0, 0, 7); ctx.fill(); }\n")
    f.write_text(t, encoding="utf-8")

for p in ("s", "w"):
    f = D / f"{p}-living-sky.js"; t = f.read_text(encoding="utf-8")
    if "REF_FADE" in t: continue
    # 6. branch reflection: fade in over 60 photo rows from where the branch rows stop (no straight cut), lighter
    t = sub(t, "const BR_ROWS = 205, REF_TOP = 411, REF_A = .38;", "const BR_ROWS = 205, REF_TOP = 411, REF_A = .28, REF_FADE = 60;")
    t = sub(t, "    c.globalCompositeOperation = \"destination-in\"; c.drawImage(wMask, 0, 0, pw, ph); c.globalCompositeOperation = \"source-over\";\n  }\n",
      "    c.globalCompositeOperation = \"destination-in\"; c.drawImage(wMask, 0, 0, pw, ph);\n"
      "    const fg = c.createLinearGradient(0, REF_TOP * hy, 0, (REF_TOP + REF_FADE) * hy);   // 12-18 Jason \"cut off in the water\": soft top\n"
      "    fg.addColorStop(0, \"rgba(0,0,0,0)\"); fg.addColorStop(1, \"rgba(0,0,0,1)\");\n"
      "    c.fillStyle = fg; c.fillRect(0, 0, pw, ph); c.globalCompositeOperation = \"source-over\";\n  }\n")
    f.write_text(t, encoding="utf-8")
print("ok")

# 7. (second pass) stair-step edges came from the swayed 24x12 tiles: reflect the still layer (own ripple) at lower
#    resolution (.45 instead of .75 of the screen) so the browser's upscale softens it like water does.
for p in ("s", "w"):
    f = D / f"{p}-living-sky.js"; t = f.read_text(encoding="utf-8")
    if "branchReflect(ok(tr0)" in t: continue
    t = sub(t, "branchReflect(tr, T);", "branchReflect(ok(tr0) ? tr0 : null, T);   // 12-18 still layer: the sway tiles made stair-step edges")
    t = sub(t, "const k = Math.min(LV.dpr || 1.5, devicePixelRatio || 1) * .75, pw = Math.max(2, Math.round(skyw.clientWidth * k))",
               "const k = Math.min(LV.dpr || 1.5, devicePixelRatio || 1) * .45, pw = Math.max(2, Math.round(skyw.clientWidth * k))")
    f.write_text(t, encoding="utf-8")
print("ok2")
