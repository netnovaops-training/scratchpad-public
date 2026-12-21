# 12-18 damage v2: the first version drew the repair patches on the fx canvas (over the WebGL picture), so in a storm
# they showed as bright daylight squares. Now the patch is painted into a copy of the base photo and that copy is
# handed back to the shader as its picture texture: torn spots get the storm light, sway and reflections like the rest.
# living-sky.js: sky.baseImg (the loaded base) + sky.putBase(canvas). living.js: draws into dmg.cv and uploads once per tear.
# Usage: patch_damage2.py <worktree dir>
import sys, os
W = sys.argv[1]
def edit(rel, pairs):
    p = os.path.join(W, rel); s = open(p, encoding="utf-8", newline="").read()
    for a, b in pairs:
        assert s.count(a) == 1, (rel, a[:70]); s = s.replace(a, b)
    open(p, "w", encoding="utf-8", newline="").write(s)
edit("living/living-sky.js", [
 ("    gxImg = gx; moonImg = mo;\n",
  "    gxImg = gx; moonImg = mo;\n"
  "    sky.baseImg = b;   // 12-18 hurricane damage: living.js paints torn ivy heads into a copy and hands it back\n"
  "    sky.putBase = (cv) => { for (const g of G) g.put(0, cv); };\n"),
])
edit("living/living.js", [
 ("const dmg = { img: null, heads: [], torn: [], bits: [] };", "const dmg = { img: null, heads: [], torn: [], bits: [], falls: [] };"),
 ('''        const iw = dmg.img.naturalWidth, ih = dmg.img.naturalHeight;
        for (const h of dmg.torn) {
          const a = Math.min(1, (ts - h.t) / 1200), rr = h.r * 1.5;
          ctx.globalAlpha = a; ctx.drawImage(dmg.img, (h.x - rr) * iw, h.y * ih - rr * iw, 2 * rr * iw, 2 * rr * iw, (h.x - rr) * W, h.y * H - rr * W, 2 * rr * W, 2 * rr * W);
        }
        ctx.globalAlpha = 1; ctx.fillStyle = "rgba(250,250,244,.92)";''',
  '''        for (const q of dmg.falls) {   // torn heads: lift, then fall and blow downwind, spinning; gone off the edge
          q.t += dt; q.vx += (.0004 + .0012 * gale2) * f; q.vy += .00025 * f; q.x += q.vx * f * .5; q.y += q.vy * f; q.rot += q.vr * f;
          const s2 = q.r * W * 2 * Math.max(.5, 1 - q.t * .05);
          ctx.save(); ctx.filter = "brightness(" + (1 - .45 * (L.sky.rain || 0)).toFixed(2) + ")"; ctx.translate(q.x * W, q.y * H); ctx.rotate(q.rot);
          ctx.scale(1, Math.abs(Math.cos(q.rot * .6)) * .7 + .3); ctx.drawImage(q.c, -s2 / 2, -s2 / 2, s2, s2); ctx.restore();
        }
        dmg.falls = dmg.falls.filter(q => q.x < 1.15 && q.y < 1.15);
        ctx.fillStyle = "rgba(250,250,244,.92)";'''),
 ('''          const left = dmg.heads.filter(h => !h.t), h = left[Math.floor(Math.random() * left.length)]; h.t = ts; dmg.torn.push(h);''',
  '''          const left = dmg.heads.filter(h => !h.t), h = left[Math.floor(Math.random() * left.length)]; h.t = ts; dmg.torn.push(h);
          const B = L.sky.baseImg;   // the patch goes into the shader's picture, so it is lit, swayed and reflected like the rest
          if (!dmg.cv || dmg.base !== B) { dmg.cv = document.createElement("canvas"); dmg.cv.width = B.naturalWidth; dmg.cv.height = B.naturalHeight; dmg.cv.getContext("2d").drawImage(B, 0, 0); dmg.base = B; }
          const iw = dmg.cv.width, ih = dmg.cv.height, rr = h.r * 1.5, sw = dmg.img.naturalWidth / iw;
          // Jason 12-18 "since they're sprites they could fall down": the head itself is cut out (soft round edge) and tumbles off
          const hp = Math.ceil(2 * h.r * iw), hc = Object.assign(document.createElement("canvas"), { width: hp, height: hp }), hx = hc.getContext("2d");
          hx.drawImage(dmg.cv, h.x * iw - hp / 2, h.y * ih - hp / 2, hp, hp, 0, 0, hp, hp);
          hx.globalCompositeOperation = "destination-in"; const rg = hx.createRadialGradient(hp / 2, hp / 2, hp * .25, hp / 2, hp / 2, hp / 2);
          rg.addColorStop(0, "#000"); rg.addColorStop(1, "rgba(0,0,0,0)"); hx.fillStyle = rg; hx.fillRect(0, 0, hp, hp);
          dmg.falls.push({ c: hc, x: h.x, y: h.y, r: h.r, vx: 0, vy: -.002, rot: 0, vr: R(-.08, .08), t: 0 });
          dmg.cv.getContext("2d").drawImage(dmg.img, (h.x - rr) * iw * sw, (h.y * ih - rr * iw) * sw, 2 * rr * iw * sw, 2 * rr * iw * sw, (h.x - rr) * iw, h.y * ih - rr * iw, 2 * rr * iw, 2 * rr * iw);
          L.sky.putBase(dmg.cv);'''),
 ('''      if (dmg.img && still.src.endsWith(sc.base.split("/").pop())) {''',
  '''      if (dmg.img && L.sky && L.sky.putBase && L.sky.baseImg && still.src.endsWith(sc.base.split("/").pop())) {'''),
])
print("ok")
