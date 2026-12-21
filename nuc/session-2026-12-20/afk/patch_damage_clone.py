"""12-20 afk: hurricane torn ivy heads left blurred green SQUARES (seen on relax + /home): tear() pasted a 3r x 3r square
of damage-repair-v1.webp, an inpaint that came out as a soft smear. Now the hole is filled with real leaves cloned
from beside the head (of 8 nearby spots, the one with the fewest white petal pixels) through a soft round mask.
Runs ON THE NUC: python3 - <living dir> [...]  (in place, idempotent: marker "12-20 clone")."""
import sys, os
OLD = "    dmg.cv.getContext(\"2d\").drawImage(dmg.img, (h.x - rr) * iw * sw, (h.y * ih - rr * iw) * sw, 2 * rr * iw * sw, 2 * rr * iw * sw, (h.x - rr) * iw, h.y * ih - rr * iw, 2 * rr * iw, 2 * rr * iw);\n"
NEW = """    // 12-20 clone: the repair inpaint was a blurred smear pasted as a hard square; fill with nearby leaves, round + soft
    const cx = h.x * iw, cy = h.y * ih, q = Math.ceil(rr * iw), d = 2 * q, g = dmg.cv.getContext("2d"); let best = null, bw = 1e9;
    for (let a = 0; a < 8; a++) { const ox = Math.cos(a * Math.PI / 4) * 2.3 * h.r * iw, oy = Math.sin(a * Math.PI / 4) * 2.3 * h.r * iw;
      const sx = Math.round(cx + ox - q), sy = Math.round(cy + oy - q); if (sx < 0 || sy < 0 || sx + d > iw || sy + d > ih) continue;
      let w = 0; try { const px = g.getImageData(sx, sy, d, d).data; for (let i = 0; i < px.length; i += 16) if (Math.min(px[i], px[i + 1], px[i + 2]) > 165) w++; } catch (e) { w = 0; }
      if (w < bw) { bw = w; best = [sx, sy]; } }
    const pc = Object.assign(document.createElement("canvas"), { width: d, height: d }), px2 = pc.getContext("2d");
    if (best) px2.drawImage(dmg.cv, best[0], best[1], d, d, 0, 0, d, d); else px2.drawImage(dmg.img, (h.x - rr) * iw * sw, (h.y * ih - rr * iw) * sw, d * sw, d * sw, 0, 0, d, d);
    px2.globalCompositeOperation = "destination-in"; const mg = px2.createRadialGradient(q, q, q * .45, q, q, q);
    mg.addColorStop(0, "#000"); mg.addColorStop(1, "rgba(0,0,0,0)"); px2.fillStyle = mg; px2.fillRect(0, 0, d, d);
    g.drawImage(pc, Math.round(cx - q), Math.round(cy - q));
"""
for d in sys.argv[1:]:
    p = os.path.join(d, "living-damage.js")
    with open(p, "r+", encoding="utf-8") as f:
        s = f.read()
        if "12-20 clone" in s:
            s2 = s.replace('dmg.cv.height = B.naturalHeight; dmg.cv.getContext("2d").drawImage(B, 0, 0);', 'dmg.cv.height = B.naturalHeight; dmg.cv.getContext("2d", { willReadFrequently: true }).drawImage(B, 0, 0);', 1)
            if s2 != s: f.seek(0); f.write(s2); f.truncate(); print("readback hint", p)
            else: print("already", p)
            continue
        assert s.count(OLD) == 1, p
        s = s.replace(OLD, NEW)
        s = s.replace('dmg.base = B; }', 'dmg.base = B; }', 1)
        s = s.replace('dmg.cv.height = B.naturalHeight; dmg.cv.getContext("2d").drawImage(B, 0, 0);', 'dmg.cv.height = B.naturalHeight; dmg.cv.getContext("2d", { willReadFrequently: true }).drawImage(B, 0, 0);', 1)
        f.seek(0); f.write(s); f.truncate(); print("patched", p)
