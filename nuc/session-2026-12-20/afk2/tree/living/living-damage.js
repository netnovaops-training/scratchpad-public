/* living-damage.js - storm damage for any Living Scene (12-18, Jason: "the tops of the lilies get blown off ... and a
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
    if (!dmg.cv || dmg.base !== B) { dmg.cv = document.createElement("canvas"); dmg.cv.width = B.naturalWidth; dmg.cv.height = B.naturalHeight; dmg.cv.getContext("2d", { willReadFrequently: true }).drawImage(B, 0, 0); dmg.base = B; }
    const iw = dmg.cv.width, ih = dmg.cv.height, rr = h.r * 1.5, sw = dmg.img.naturalWidth / iw;
    const hp = Math.ceil(2 * h.r * iw), hc = Object.assign(document.createElement("canvas"), { width: hp, height: hp }), hx = hc.getContext("2d");
    hx.drawImage(dmg.cv, h.x * iw - hp / 2, h.y * ih - hp / 2, hp, hp, 0, 0, hp, hp);   // the head as a sprite, soft round edge
    hx.globalCompositeOperation = "destination-in"; const rg = hx.createRadialGradient(hp / 2, hp / 2, hp * .25, hp / 2, hp / 2, hp / 2);
    rg.addColorStop(0, "#000"); rg.addColorStop(1, "rgba(0,0,0,0)"); hx.fillStyle = rg; hx.fillRect(0, 0, hp, hp);
    dmg.falls.push({ c: hc, x: h.x, y: h.y, r: h.r, vx: 0, vy: -.002, rot: 0, vr: R(-.08, .08), t: 0 });
    // 12-20 clone: the repair inpaint was a blurred smear pasted as a hard square; fill with nearby leaves, round + soft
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
