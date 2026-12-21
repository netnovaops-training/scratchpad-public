# 12-18 Jason: "make the effects separate ... so they apply to whatever background is next, not solo to this one".
# Moves the hurricane-damage code out of living.js into living/living-damage.js (a Living.part, like sky / clouds / story)
# and gives living.js one generic seam: L.fxHooks, functions called every frame on the fx canvas with the frame values.
# Any scene gets damage when its manifest entry names damage_repair + damage_heads (made by make_damage.py from its base).
# Usage: patch_damage_split.py <worktree dir>
import sys, os, json, re
W = sys.argv[1]
p = os.path.join(W, "living/living.js"); s = open(p, encoding="utf-8", newline="").read()
start = s.index("      // 12-18 hurricane damage: ivy heads torn off")
end = s.index("      // spring petals drift with the wind: magnolia")
s = s[:start] + ("      // 12-18 parts that draw on the fx canvas every frame (living-damage.js, more later): photo y 0 = top, strip y < 0\n"
                 "      for (const fn of L.fxHooks) fn({ ctx, W, H, f, dt, ts, k, EXF, R, gale: gale2, still });\n") + s[end:]
a = s.index("    const dmg = { img: null"); b = s.index("    const leaves = Array.from(")
s = s[:a] + s[b:]
s = s.replace("    L.fx = { bugs, flies, drops, petals, flakes, lvl, dmg };", "    L.fx = { bugs, flies, drops, petals, flakes, lvl };")
s = s.replace("    L = { scene: sc, root, stage, controls, engine: ENGINE, calm: calmMotion, set, say, rings, moment, place, pct, vfade: 0,",
              "    L = { scene: sc, root, stage, controls, engine: ENGINE, calm: calmMotion, set, say, rings, moment, place, pct, vfade: 0, fxHooks: [],")
assert "dmg" not in s and s.count("fxHooks") == 2
open(p, "w", encoding="utf-8", newline="").write(s)

part = r'''/* living-damage.js - storm damage for any Living Scene (12-18, Jason: "the tops of the lilies get blown off ... and a
   page refresh brings them back"; "make the effects separate ... they apply to whatever background is next").
   A scene opts in with two files in its manifest entry, made once from its base picture by make_damage.py:
     damage_heads  [[x, y, r], ...] flower heads in photo 0..1 (r in photo widths)
     damage_repair the base picture with those heads painted out (RGBA, transparent elsewhere)
   In a strong gale (sky.gale > .5) heads are torn off one at a time: the head is cut out of the picture as a sprite that
   lifts, spins and blows away with its petals, and its repaired patch is painted into the shader's picture (so the spot
   gets the storm light, sway and reflections like the rest). Torn heads stay torn until the page reloads (memory only);
   calmer weather stops the tearing and what is in the air finishes flying off. Draws through LV.fxHooks (living.js).
   Outcome: look_damage.py 12-18 - 18 of 51 heads torn in 30 s of hurricane, 21 after clear, 0 after reload, no errors. */
Living.part("damage", LV => {
  const sc = LV.scene;
  if (!sc.damage_heads || !sc.damage_repair || !LV.fxHooks) return;
  const dmg = { img: null, heads: [], torn: [], bits: [], falls: [] };
  fetch(sc.damage_heads).then(r => r.json()).then(hs => {
    dmg.heads = hs.map(([x, y, r]) => ({ x, y, r, t: 0 })); const im = new Image(); im.onload = () => { dmg.img = im; }; im.src = sc.damage_repair; }).catch(() => {});
  LV.fx && (LV.fx.dmg = dmg);   // read by the check scripts
  function tear(h, ts, R) {
    h.t = ts; dmg.torn.push(h);
    for (let j = 0; j < 7; j++) dmg.bits.push({ x: h.x + R(-h.r, h.r), y: h.y + R(-h.r, h.r) * 1.8, s: R(.7, 1.3), r: R(0, 6.3), up: R(.002, .006) });
    const B = LV.sky.baseImg;
    if (!dmg.cv || dmg.base !== B) { dmg.cv = document.createElement("canvas"); dmg.cv.width = B.naturalWidth; dmg.cv.height = B.naturalHeight; dmg.cv.getContext("2d").drawImage(B, 0, 0); dmg.base = B; }
    const iw = dmg.cv.width, ih = dmg.cv.height, rr = h.r * 1.5, sw = dmg.img.naturalWidth / iw;
    const hp = Math.ceil(2 * h.r * iw), hc = Object.assign(document.createElement("canvas"), { width: hp, height: hp }), hx = hc.getContext("2d");
    hx.drawImage(dmg.cv, h.x * iw - hp / 2, h.y * ih - hp / 2, hp, hp, 0, 0, hp, hp);   // the head as a sprite, soft round edge
    hx.globalCompositeOperation = "destination-in"; const rg = hx.createRadialGradient(hp / 2, hp / 2, hp * .25, hp / 2, hp / 2, hp / 2);
    rg.addColorStop(0, "#000"); rg.addColorStop(1, "rgba(0,0,0,0)"); hx.fillStyle = rg; hx.fillRect(0, 0, hp, hp);
    dmg.falls.push({ c: hc, x: h.x, y: h.y, r: h.r, vx: 0, vy: -.002, rot: 0, vr: R(-.08, .08), t: 0 });
    dmg.cv.getContext("2d").drawImage(dmg.img, (h.x - rr) * iw * sw, (h.y * ih - rr * iw) * sw, 2 * rr * iw * sw, 2 * rr * iw * sw, (h.x - rr) * iw, h.y * ih - rr * iw, 2 * rr * iw, 2 * rr * iw);
    LV.sky.putBase(dmg.cv);
  }
  LV.fxHooks.push(({ ctx, W, H, f, dt, ts, k, EXF, R, gale, still }) => {
    if (!dmg.img || !LV.sky || !LV.sky.putBase || !LV.sky.baseImg || !still.src.endsWith(sc.base.split("/").pop())) return;
    if (gale > .5 && dmg.torn.length < dmg.heads.length && Math.random() < dt * 1.2 * gale) {
      const left = dmg.heads.filter(h => !h.t); tear(left[Math.floor(Math.random() * left.length)], ts, R);
    }
    for (const q of dmg.falls) {   // torn heads: lift, then fall and blow downwind, spinning
      q.t += dt; q.vx += (.0004 + .0012 * gale) * f; q.vy += .00025 * f; q.x += q.vx * f * .5; q.y += q.vy * f; q.rot += q.vr * f;
      const s2 = q.r * W * 2 * Math.max(.5, 1 - q.t * .05);
      ctx.save(); ctx.filter = "brightness(" + (1 - .45 * (LV.sky.rain || 0)).toFixed(2) + ")"; ctx.translate(q.x * W, q.y * H); ctx.rotate(q.rot);
      ctx.scale(1, Math.abs(Math.cos(q.rot * .6)) * .7 + .3); ctx.drawImage(q.c, -s2 / 2, -s2 / 2, s2, s2); ctx.restore();
    }
    dmg.falls = dmg.falls.filter(q => q.x < 1.15 && q.y < 1.15);
    ctx.fillStyle = "rgba(250,250,244,.92)";
    dmg.bits = dmg.bits.filter(q => q.x < 1.1 && q.y > -EXF - .1);
    for (const q of dmg.bits) {   // petals
      q.x += (.002 + .005 * gale) * q.s * f; q.y -= q.up * f * (.4 + gale); q.up *= .985; q.y += .0006 * f; q.r += .3 * q.s * f;
      ctx.save(); ctx.translate(q.x * W, q.y * H); ctx.rotate(q.r); ctx.scale(1, Math.abs(Math.cos(q.r * .8)) + .2);
      ctx.beginPath(); ctx.ellipse(0, 0, 4.5 * k * q.s, 2 * k * q.s, 0, 0, 7); ctx.fill(); ctx.restore();
    }
  });
});
'''
open(os.path.join(W, "living/living-damage.js"), "w", encoding="utf-8", newline="").write(part)

mp = os.path.join(W, "living/manifest.json"); m = json.load(open(mp, encoding="utf-8"))
for e in m["scenes"]:
    if e.get("ivy_repair"):
        e.pop("ivy_repair"); e.pop("ivy_heads")
        e["damage_repair"] = "living/ivy-pond/damage-repair-v1.webp"; e["damage_heads"] = "living/ivy-pond/damage-heads-v1.json"
json.dump(m, open(mp, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
for a, b in (("ivy-repair-v1.webp", "damage-repair-v1.webp"), ("ivy-heads-v1.json", "damage-heads-v1.json")):
    os.replace(os.path.join(W, "living/ivy-pond", a), os.path.join(W, "living/ivy-pond", b))
h = os.path.join(W, "living.html"); t = open(h, encoding="utf-8", newline="").read()
a = '<script src="living/living-story.js?v=20261218w23" defer></script>'
t = t.replace(a, a + '\n<script src="living/living-damage.js?v=20261218w23" defer></script>'); open(h, "w", encoding="utf-8", newline="").write(t)
print("ok")
