# 12-18 ticket P2-UI-living-hurricane-damage-plants-ivy-tops (Jason: "if they get damaged, the tops of the lilies get
# blown off ... and a page refresh brings them back"). living.js: in a strong gale (sky.gale > .5) ivy heads are torn off
# one at a time: that head's inpainted patch (ivy-repair-v1.webp, made by make_ivy_repair.py) fades in over the photo
# and its petals blow away downwind. Torn heads stay torn until the page reloads (in memory only); calmer weather stops
# the tearing and the petals already in the air finish flying off. manifest.json: ivy_repair + ivy_heads for ivy-pond.
# Usage: patch_damage.py <worktree dir>
import sys, os, json
W = sys.argv[1]
p = os.path.join(W, "living/living.js"); s = open(p, encoding="utf-8", newline="").read()
a = '      // spring petals drift with the wind: magnolia'
b = '''      // 12-18 hurricane damage: ivy heads torn off one by one (patch fades in, petals blow away); kept until reload
      if (dmg.img && still.src.endsWith(sc.base.split("/").pop())) {
        if (gale2 > .5 && dmg.torn.length < dmg.heads.length && Math.random() < dt * 1.2 * gale2) {
          const left = dmg.heads.filter(h => !h.t), h = left[Math.floor(Math.random() * left.length)]; h.t = ts; dmg.torn.push(h);
          for (let j = 0; j < 7; j++) dmg.bits.push({ x: h.x + R(-h.r, h.r), y: h.y + R(-h.r, h.r) * 1.8, s: R(.7, 1.3), r: R(0, 6.3), up: R(.002, .006) });
        }
        const iw = dmg.img.naturalWidth, ih = dmg.img.naturalHeight;
        for (const h of dmg.torn) {
          const a = Math.min(1, (ts - h.t) / 1200), rr = h.r * 1.5;
          ctx.globalAlpha = a; ctx.drawImage(dmg.img, (h.x - rr) * iw, h.y * ih - rr * iw, 2 * rr * iw, 2 * rr * iw, (h.x - rr) * W, h.y * H - rr * W, 2 * rr * W, 2 * rr * W);
        }
        ctx.globalAlpha = 1; ctx.fillStyle = "rgba(250,250,244,.92)";
        dmg.bits = dmg.bits.filter(q => q.x < 1.1 && q.y > -EXF - .1);
        for (const q of dmg.bits) {
          q.x += (.002 + .005 * gale2) * q.s * f; q.y -= q.up * f * (.4 + gale2); q.up *= .985; q.y += .0006 * f; q.r += .3 * q.s * f;
          ctx.save(); ctx.translate(q.x * W, q.y * H); ctx.rotate(q.r); ctx.scale(1, Math.abs(Math.cos(q.r * .8)) + .2);
          ctx.beginPath(); ctx.ellipse(0, 0, 4.5 * k * q.s, 2 * k * q.s, 0, 0, 7); ctx.fill(); ctx.restore();
        }
      }
''' + a
assert s.count(a) == 1; s = s.replace(a, b)
a2 = '    const leaves = Array.from('
b2 = '''    const dmg = { img: null, heads: [], torn: [], bits: [] };   // 12-18 hurricane damage (in memory: a reload restores every head)
    if (sc.ivy_repair && sc.ivy_heads) fetch(sc.ivy_heads).then(r => r.json()).then(hs => {
      dmg.heads = hs.map(([x, y, r]) => ({ x, y, r, t: 0 })); const im = new Image(); im.onload = () => { dmg.img = im; }; im.src = sc.ivy_repair; }).catch(() => {});
''' + a2
assert s.count(a2) == 1; s = s.replace(a2, b2)
s = s.replace("    L.fx = { bugs, flies, drops, petals, flakes, lvl };", "    L.fx = { bugs, flies, drops, petals, flakes, lvl, dmg };")
open(p, "w", encoding="utf-8", newline="").write(s)
mp = os.path.join(W, "living/manifest.json"); m = json.load(open(mp, encoding="utf-8"))
for sc in m["scenes"]:
    if sc["id"] == "ivy-pond":
        sc["ivy_repair"] = "living/ivy-pond/ivy-repair-v1.webp"; sc["ivy_heads"] = "living/ivy-pond/ivy-heads-v1.json"
json.dump(m, open(mp, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
print("ok")
