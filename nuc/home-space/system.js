// system.js: seeded solar-system generator and canvas painters for the space home (prototype).
//
// One seed makes one system. The seed is a server-side value (the generator would write
// HMAC-SHA256(server secret, per-person random id) into me.json as "seed"); it is never the
// email. Same seed = same star, planets, rings, moons, orbits and sky on every device.
// Every random choice goes through rng(seed, key), so adding a planet never reshuffles the others.
//
// Outcome (2026-11-24): 3 seeds rendered in Edge at 390x844 and 1440x900, each visibly different;
// reloading the same seed gave identical pixels (tools/check.py "same seed twice" check).

/** xmur3 string hash: returns a function that yields 32-bit seeds. */
function xmur3(str) {
  let h = 1779033703 ^ str.length;
  for (let i = 0; i < str.length; i++) {
    h = Math.imul(h ^ str.charCodeAt(i), 3432918353);
    h = (h << 13) | (h >>> 19);
  }
  return () => {
    h = Math.imul(h ^ (h >>> 16), 2246822507);
    h = Math.imul(h ^ (h >>> 13), 3266489909);
    return (h ^= h >>> 16) >>> 0;
  };
}

/** sfc32 PRNG: small, fast, good enough for visuals. Returns floats in [0, 1). */
function sfc32(a, b, c, d) {
  return () => {
    a >>>= 0; b >>>= 0; c >>>= 0; d >>>= 0;
    let t = (a + b) | 0;
    a = b ^ (b >>> 9);
    b = (c + (c << 3)) | 0;
    c = (c << 21) | (c >>> 11);
    d = (d + 1) | 0;
    t = (t + d) | 0;
    c = (c + t) | 0;
    return (t >>> 0) / 4294967296;
  };
}

/** Independent random stream for one named thing inside one seed. */
export function rng(seed, key) {
  const h = xmur3(String(seed) + "|" + key);
  const r = sfc32(h(), h(), h(), h());
  for (let i = 0; i < 12; i++) r(); // warm up
  return r;
}

export const between = (r, a, b) => a + (b - a) * r();
export const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
export const hsl = (h, s, l, a = 1) =>
  `hsl(${(((h % 360) + 360) % 360).toFixed(1)} ${s.toFixed(1)}% ${l.toFixed(1)}% / ${a.toFixed(3)})`;

/** Weighted pick from [[value, weight], ...]. */
export function pickW(r, entries) {
  const total = entries.reduce((s, e) => s + e[1], 0);
  let x = r() * total;
  for (const [v, w] of entries) if ((x -= w) < 0) return v;
  return entries[entries.length - 1][0];
}

// Theme rules (horizon): hues may only come from these families, so every seed stays "Nova".
// Violet and ember carry the brand; rose, tide and gold are the supporting colours.
export const FAMILIES = {
  violet: [258, 292, 3],
  ember: [14, 34, 3],
  rose: [318, 346, 1.4],
  tide: [172, 198, 1.4],
  gold: [38, 50, 1],
};
const famHue = (r, fam) => between(r, FAMILIES[fam][0], FAMILIES[fam][1]);
const pickFam = (r) => pickW(r, Object.entries(FAMILIES).map(([k, v]) => [k, v[2]]));

export const STARS = [
  { kind: "violet nova", core: [270, 100, 96], glow: [268, 92, 72], w: 3 },
  { kind: "orange dwarf", core: [32, 100, 94], glow: [22, 100, 62], w: 3 },
  { kind: "amber giant", core: [42, 100, 92], glow: [36, 100, 62], w: 1.5 },
  { kind: "white dwarf", core: [230, 100, 98], glow: [228, 80, 80], w: 1 },
  { kind: "rose star", core: [340, 100, 96], glow: [336, 90, 70], w: 1 },
];
const PATTERNS = [["bands", 3], ["craters", 2], ["storm", 1.6], ["ice", 1], ["ember", 1.1], ["swirl", 1.6]];

/** Everything about one planet's look, from the seed and the planet id only. */
function genPlanet(seed, body) {
  const r = rng(seed, "planet:" + body.id);
  const fam = pickFam(r);
  const fam2 = r() < 0.6 ? fam : pickFam(r);
  const g = {
    fam,
    pattern: pickW(r, PATTERNS),
    hue: famHue(r, fam),
    hue2: famHue(r, fam2),
    sat: between(r, 46, 80),
    light: between(r, 46, 62),
    atmo: 0,
    atmoA: between(r, 0.28, 0.5),
    size: between(r, 0.82, 1.2),
    detail: Math.floor(r() * 2 ** 31),
    ring: null,
  };
  g.atmo = g.hue + between(r, -22, 22);
  if (r() < 0.4) {
    g.ring = {
      inner: between(r, 1.3, 1.5), outer: between(r, 1.75, 2.15), hue: famHue(r, pickFam(r)),
      sat: between(r, 30, 70), light: between(r, 62, 80), a: between(r, 0.35, 0.6),
      rot: between(r, -0.35, 0.35), tilt: between(r, 0.22, 0.4), glow: false,
    };
  }
  if (body.kind === "abyss") {
    // Abyss is always the event horizon: a black body with a hot orange accretion ring.
    Object.assign(g, { pattern: "void", hue: 268, sat: 30, light: 6, atmo: 24, atmoA: 0.5 });
    g.ring = { inner: 1.3, outer: 2.05, hue: 24, sat: 100, light: 62, a: 0.9,
      rot: between(r, -0.3, 0.3), tilt: between(r, 0.24, 0.34), glow: true };
  }
  if (body.soon) Object.assign(g, { sat: g.sat * 0.3, light: g.light * 0.8, atmoA: 0.12, ring: null, size: 1 });
  g.color = hsl(g.atmo, 85, 72);
  return g;
}

/**
 * The whole system for one seed.
 * bodies: [{id, kind, soon}] in importance order (most important first).
 */
export function makeSystem(seed, bodies) {
  const r = rng(seed, "system");
  const st = pickW(r, STARS.map((s) => [s, s.w]));
  const star = { ...st, size: between(r, 0.85, 1.18), rays: 7 + Math.floor(r() * 9),
    twist: r() * Math.PI * 2, flare: between(r, 0.55, 1) };
  const sys = {
    seed, star,
    tilt: between(r, 0.42, 0.56),
    planeRot: between(r, -0.07, 0.07),
    dir: r() < 0.5 ? 1 : -1,
    nebula: Array.from({ length: 2 + Math.floor(r() * 2) }, () => ({
      x: r(), y: r(), rad: between(r, 0.35, 0.7),
      hue: famHue(r, pickW(r, [["violet", 3], ["ember", 2], ["rose", 1], ["tide", 1]])),
      a: between(r, 0.07, 0.15),
    })),
    starDensity: between(r, 0.00028, 0.0005),
    rings: [], planets: [], byId: new Map(), belt: null,
  };
  const live = bodies.filter((b) => !b.soon);
  const soon = bodies.filter((b) => b.soon);
  const k = clamp(Math.round(live.length * 0.55), Math.min(3, live.length), 6);
  for (let i = 0; i < k; i++) {
    sys.rings.push({ dashed: false, period: between(r, 150, 200) * (1 + (i / Math.max(1, k - 1)) * 1.7),
      phase: r() * Math.PI * 2, members: [] });
  }
  if (soon.length) sys.rings.push({ dashed: true, period: 900, phase: r() * Math.PI * 2, members: [] });
  live.forEach((b, i) => sys.rings[i % k].members.push(b));
  soon.forEach((b) => sys.rings[sys.rings.length - 1].members.push(b));
  if (k >= 3 && r() < 0.75) sys.belt = { after: 1 + Math.floor(r() * (k - 2)), count: 110 + Math.floor(r() * 90) };

  sys.rings.forEach((ring, ri) => {
    const m = ring.members.length;
    ring.members.forEach((b, j) => {
      const imp = bodies.indexOf(b);
      const p = { id: b.id, ring: ri, imp, soon: !!b.soon,
        angle0: ring.phase + (j * Math.PI * 2) / m + between(r, -0.25, 0.25) / m,
        gen: genPlanet(seed, b), moonCache: [] };
      sys.planets.push(p);
      sys.byId.set(b.id, p);
    });
  });
  return sys;
}

/** Seeded look of moon j of a planet (orbit, speed, phase), cached on the planet. */
export function moonOf(sys, p, j) {
  if (!p.moonCache[j]) {
    const r = rng(sys.seed, `moon:${p.id}:${j}`);
    p.moonCache[j] = { phase: r() * Math.PI * 2, period: between(r, 14, 30), size: between(r, 0.8, 1.2) };
  }
  return p.moonCache[j];
}

/** Pixel geometry for one stage size. compact = the phone hero (decorative, no labels). */
export function layout(sys, w, h, compact) {
  const tilt = sys.tilt;
  const scale = compact ? 0.42 : clamp(Math.min(w / 1100, h / 820), 0.7, 1.12);
  const starR = (compact ? clamp(Math.min(w, h) * 0.065, 15, 22) : clamp(Math.min(w, h) * 0.045, 24, 40)) * sys.star.size;
  // wide: keep 90 px at each side so the outer labels (about 160 px wide) stay inside the sky
  const rxMax = Math.min(compact ? w * 0.47 : Math.min(w * 0.46, w / 2 - 90), (h * (compact ? 0.45 : 0.4)) / tilt);
  const liveRings = sys.rings.filter((x) => !x.dashed).length;
  const hasSoon = sys.rings.some((x) => x.dashed);
  const outer = hasSoon ? rxMax * 0.86 : rxMax;
  const r0 = Math.min((starR + 36 * scale) / tilt, outer * 0.42);
  const rings = sys.rings.map((ring, i) => {
    const rx = ring.dashed ? rxMax : r0 + (outer - r0) * (liveRings === 1 ? 0 : i / (liveRings - 1));
    return { rx, ry: rx * tilt };
  });
  return { w, h, cx: w * 0.5, cy: h * (compact ? 0.5 : 0.47), starR, scale, compact, rings };
}

/** Planet radius in px for the current geometry. */
export function radiusOf(sys, geom, p) {
  if (p.soon) return 8.5 * geom.scale * (geom.compact ? 1.6 : 1);
  const n = Math.max(1, sys.planets.length - 1);
  const base = 31 - (14 * p.imp) / n;
  return base * p.gen.size * geom.scale * (geom.compact ? 1.25 : 1);
}

/** Where a planet is at simulated time t (seconds). depth > 0 = in front of the star. */
export function bodyPos(sys, geom, p, t) {
  const ring = sys.rings[p.ring];
  const gr = geom.rings[p.ring];
  const th = p.angle0 + (sys.dir * Math.PI * 2 * t) / ring.period;
  const ex = gr.rx * Math.cos(th);
  const ey = gr.ry * Math.sin(th);
  const c = Math.cos(sys.planeRot), s = Math.sin(sys.planeRot);
  return { x: geom.cx + ex * c - ey * s, y: geom.cy + ex * s + ey * c, depth: Math.sin(th) };
}

// ---------- painters ----------

const PAINT = {
  bands(x, rad, g, r) {
    let y = -rad;
    while (y < rad) {
      const h = between(r, rad * 0.06, rad * 0.22);
      const amp = between(r, 0, rad * 0.06), f = between(r, 2, 5), ph = r() * 6;
      x.fillStyle = hsl(r() < 0.5 ? g.hue2 : g.hue, g.sat * between(r, 0.6, 1.1), clamp(g.light + between(r, -16, 14), 8, 88), between(r, 0.25, 0.6));
      x.beginPath();
      x.moveTo(-rad, y);
      for (let xx = -rad; xx <= rad; xx += rad / 8) x.lineTo(xx, y + Math.sin((xx / rad) * f + ph) * amp);
      for (let xx = rad; xx >= -rad; xx -= rad / 8) x.lineTo(xx, y + h + Math.sin((xx / rad) * f + ph + 1) * amp);
      x.closePath();
      x.fill();
      y += h;
    }
  },
  storm(x, rad, g, r) {
    PAINT.bands(x, rad, g, r);
    x.save();
    x.translate(between(r, -0.4, 0.4) * rad, between(r, -0.35, 0.35) * rad);
    x.scale(1, 0.55);
    const sr = rad * between(r, 0.2, 0.32);
    x.fillStyle = hsl(g.hue2, g.sat, clamp(g.light + 16, 0, 90), 0.85);
    x.beginPath(); x.arc(0, 0, sr, 0, Math.PI * 2); x.fill();
    x.lineWidth = sr * 0.25;
    x.strokeStyle = hsl(g.hue2, g.sat, clamp(g.light - 12, 0, 90), 0.6);
    x.stroke();
    x.restore();
  },
  craters(x, rad, g, r) {
    const n = 8 + Math.floor(r() * 14);
    for (let i = 0; i < n; i++) {
      const a = r() * Math.PI * 2, d = Math.sqrt(r()) * rad, cr = rad * between(r, 0.05, 0.2);
      const cx = Math.cos(a) * d, cy = Math.sin(a) * d;
      x.fillStyle = hsl(g.hue, g.sat * 0.8, clamp(g.light - 14, 4, 90), 0.7);
      x.beginPath(); x.arc(cx, cy, cr, 0, Math.PI * 2); x.fill();
      x.strokeStyle = hsl(g.hue, g.sat, clamp(g.light + 16, 0, 92), 0.55);
      x.lineWidth = Math.max(0.6, cr * 0.22);
      x.beginPath(); x.arc(cx, cy, cr, Math.PI * 0.1, Math.PI * 0.9); x.stroke();
    }
  },
  ice(x, rad, g, r) {
    x.fillStyle = hsl(g.hue2, 30, 82, 0.8);
    x.fillRect(-rad, -rad, rad * 2, rad * 2);
    x.strokeStyle = hsl(g.hue, 55, 60, 0.7);
    x.lineWidth = Math.max(0.6, rad * 0.03);
    for (let i = 0; i < 12; i++) {
      let px = between(r, -rad, rad), py = between(r, -rad, rad);
      x.beginPath(); x.moveTo(px, py);
      for (let s = 0; s < 5; s++) { px += between(r, -0.3, 0.3) * rad; py += between(r, -0.3, 0.3) * rad; x.lineTo(px, py); }
      x.stroke();
    }
  },
  ember(x, rad, g, r) {
    x.fillStyle = hsl(g.hue, 30, 12);
    x.fillRect(-rad, -rad, rad * 2, rad * 2);
    x.shadowColor = hsl(24, 100, 60);
    x.shadowBlur = rad * 0.25;
    x.lineWidth = Math.max(0.8, rad * 0.045);
    for (let i = 0; i < 9; i++) {
      x.strokeStyle = hsl(famHue(r, "ember"), 100, between(r, 52, 66), 0.9);
      let px = between(r, -rad, rad), py = between(r, -rad, rad);
      x.beginPath(); x.moveTo(px, py);
      for (let s = 0; s < 6; s++) { px += between(r, -0.28, 0.28) * rad; py += between(r, -0.28, 0.28) * rad; x.lineTo(px, py); }
      x.stroke();
    }
    x.shadowBlur = 0;
  },
  swirl(x, rad, g, r) {
    for (let i = 0; i < 9; i++) {
      x.save();
      x.rotate(r() * Math.PI);
      x.fillStyle = hsl(r() < 0.5 ? g.hue : g.hue2, g.sat, clamp(g.light + between(r, -18, 18), 6, 90), 0.32);
      x.beginPath();
      x.ellipse(between(r, -0.5, 0.5) * rad, between(r, -0.5, 0.5) * rad, rad * between(r, 0.4, 1), rad * between(r, 0.08, 0.22), 0, 0, Math.PI * 2);
      x.fill();
      x.restore();
    }
  },
  void(x, rad) {
    x.fillStyle = "#07050d";
    x.fillRect(-rad, -rad, rad * 2, rad * 2);
    const gr = x.createRadialGradient(0, 0, rad * 0.7, 0, 0, rad);
    gr.addColorStop(0, "rgba(179,136,255,0)");
    gr.addColorStop(1, "rgba(179,136,255,.22)");
    x.fillStyle = gr;
    x.fillRect(-rad, -rad, rad * 2, rad * 2);
  },
};

/** Paint a planet body (surface + atmosphere glow, no shading) once into an offscreen canvas. */
export function paintPlanet(g, rad, dpr) {
  const pad = 1.5;
  const S = Math.ceil(rad * 2 * pad * dpr);
  const cv = document.createElement("canvas");
  cv.width = cv.height = S;
  const x = cv.getContext("2d");
  x.scale(dpr, dpr);
  const c = S / dpr / 2;
  const ag = x.createRadialGradient(c, c, rad * 0.9, c, c, rad * pad);
  ag.addColorStop(0, hsl(g.atmo, 90, 70, g.atmoA));
  ag.addColorStop(1, hsl(g.atmo, 90, 70, 0));
  x.fillStyle = ag;
  x.fillRect(0, 0, c * 2, c * 2);
  x.save();
  x.beginPath(); x.arc(c, c, rad, 0, Math.PI * 2); x.clip();
  x.translate(c, c);
  x.fillStyle = hsl(g.hue, g.sat, g.light);
  x.fillRect(-rad, -rad, rad * 2, rad * 2);
  const r = sfc32(g.detail, g.detail ^ 0x9e3779b9, 7, 11);
  (PAINT[g.pattern] || PAINT.bands)(x, rad, g, r);
  const lg = x.createRadialGradient(0, 0, rad * 0.5, 0, 0, rad);
  lg.addColorStop(0, "rgba(4,2,10,0)");
  lg.addColorStop(1, "rgba(4,2,10,.42)");
  x.fillStyle = lg;
  x.fillRect(-rad, -rad, rad * 2, rad * 2);
  x.restore();
  return { cv, size: S / dpr };
}

/** Day/night shading, lit side toward +x; rotate it toward the star when drawing. */
export function makeShade(rad, dpr) {
  const S = Math.ceil(rad * 2 * dpr) + 2;
  const cv = document.createElement("canvas");
  cv.width = cv.height = S;
  const x = cv.getContext("2d");
  x.scale(dpr, dpr);
  const c = S / dpr / 2;
  x.translate(c, c);
  x.beginPath(); x.arc(0, 0, rad + 0.3, 0, Math.PI * 2); x.clip();
  const lg = x.createLinearGradient(rad, 0, -rad, 0);
  lg.addColorStop(0, "rgba(6,3,14,0)");
  lg.addColorStop(0.38, "rgba(6,3,14,.04)");
  lg.addColorStop(0.62, "rgba(6,3,14,.6)");
  lg.addColorStop(1, "rgba(6,3,14,.9)");
  x.fillStyle = lg;
  x.fillRect(-rad - 1, -rad - 1, rad * 2 + 2, rad * 2 + 2);
  const hg = x.createRadialGradient(rad * 0.45, -rad * 0.25, 0, rad * 0.45, -rad * 0.25, rad * 0.8);
  hg.addColorStop(0, "rgba(255,255,255,.2)");
  hg.addColorStop(1, "rgba(255,255,255,0)");
  x.fillStyle = hg;
  x.fillRect(-rad, -rad, rad * 2, rad * 2);
  return { cv, size: S / dpr };
}

/** Half a ring: back = the half behind the planet. */
export function drawRing(ctx, ring, px, py, rad, back) {
  const R = (rad * (ring.inner + ring.outer)) / 2;
  const w = rad * (ring.outer - ring.inner);
  const a0 = back ? Math.PI : 0, a1 = back ? Math.PI * 2 : Math.PI;
  ctx.beginPath();
  ctx.ellipse(px, py, R, R * ring.tilt, ring.rot, a0, a1);
  if (ring.glow) {
    ctx.lineWidth = w * 2.2;
    ctx.strokeStyle = hsl(ring.hue, 100, 60, 0.14);
    ctx.stroke();
  }
  ctx.lineWidth = w;
  ctx.strokeStyle = hsl(ring.hue, ring.sat, ring.light, ring.a * (back ? 0.7 : 1));
  ctx.stroke();
  ctx.lineWidth = Math.max(0.5, w * 0.14);
  ctx.strokeStyle = hsl(ring.hue, ring.sat, Math.min(94, ring.light + 16), ring.a);
  ctx.beginPath();
  ctx.ellipse(px, py, R + w * 0.3, (R + w * 0.3) * ring.tilt, ring.rot, a0, a1);
  ctx.stroke();
}

/** One planet without moons: ring back, body, shading toward lightAng, ring front. */
export function drawPlanetBody(ctx, g, spr, shade, px, py, rad, lightAng) {
  if (g.ring) drawRing(ctx, g.ring, px, py, rad, true);
  ctx.drawImage(spr.cv, px - spr.size / 2, py - spr.size / 2, spr.size, spr.size);
  ctx.save();
  ctx.translate(px, py);
  ctx.rotate(lightAng);
  ctx.drawImage(shade.cv, -shade.size / 2, -shade.size / 2, shade.size, shade.size);
  ctx.restore();
  if (g.ring) drawRing(ctx, g.ring, px, py, rad, false);
}

/** The static layer: sky colour, nebula, stars, belt, orbit lines and the star. */
export function paintBackground(ctx, sys, geom, dark) {
  const { w, h, cx, cy } = geom;
  ctx.fillStyle = dark ? "#07050d" : "#f5f1fb";
  ctx.fillRect(0, 0, w, h);
  for (const n of sys.nebula) {
    const R = n.rad * Math.max(w, h);
    const gr = ctx.createRadialGradient(n.x * w, n.y * h, 0, n.x * w, n.y * h, R);
    gr.addColorStop(0, dark ? hsl(n.hue, 90, 60, n.a) : hsl(n.hue, 85, 72, n.a * 0.8));
    gr.addColorStop(1, dark ? hsl(n.hue, 90, 60, 0) : hsl(n.hue, 85, 72, 0));
    ctx.fillStyle = gr;
    ctx.fillRect(0, 0, w, h);
  }
  const r = rng(sys.seed, "stars");
  const count = Math.round(w * h * sys.starDensity);
  for (let i = 0; i < count; i++) {
    const x = r() * w, y = r() * h, big = r() < 0.06, s = big ? between(r, 1.3, 2) : between(r, 0.5, 1.2);
    const a = between(r, 0.25, 0.9), tint = r();
    ctx.fillStyle = dark
      ? (tint < 0.15 ? hsl(270, 100, 85, a) : tint < 0.25 ? hsl(28, 100, 80, a) : `rgba(240,236,255,${a.toFixed(2)})`)
      : `rgba(70,40,130,${(a * 0.4).toFixed(2)})`;
    if (big) { ctx.beginPath(); ctx.arc(x, y, s / 1.6, 0, Math.PI * 2); ctx.fill(); }
    else ctx.fillRect(x, y, s, s);
  }
  const c = Math.cos(sys.planeRot), s = Math.sin(sys.planeRot);
  if (sys.belt && geom.rings[sys.belt.after + 1]) {
    const a = geom.rings[sys.belt.after], b = geom.rings[sys.belt.after + 1];
    const rb = rng(sys.seed, "belt");
    for (let i = 0; i < sys.belt.count; i++) {
      const th = rb() * Math.PI * 2, k = between(rb, 0.4, 0.6) + between(rb, -0.06, 0.06);
      const rx = a.rx + (b.rx - a.rx) * k, ry = a.ry + (b.ry - a.ry) * k;
      const ex = rx * Math.cos(th), ey = ry * Math.sin(th);
      ctx.fillStyle = dark ? `rgba(200,180,230,${between(rb, 0.15, 0.45).toFixed(2)})` : `rgba(90,60,140,${between(rb, 0.15, 0.35).toFixed(2)})`;
      const sz = between(rb, 0.6, 1.8) * (geom.compact ? 0.7 : 1);
      ctx.fillRect(cx + ex * c - ey * s, cy + ex * s + ey * c, sz, sz);
    }
  }
  ctx.lineWidth = 1;
  sys.rings.forEach((ring, i) => {
    const g = geom.rings[i];
    ctx.setLineDash(ring.dashed ? [3, 7] : []);
    ctx.strokeStyle = dark ? "rgba(179,136,255,.17)" : "rgba(80,50,150,.24)";
    ctx.beginPath();
    ctx.ellipse(cx, cy, g.rx, g.ry, sys.planeRot, 0, Math.PI * 2);
    ctx.stroke();
  });
  ctx.setLineDash([]);
  drawStar(ctx, sys, geom);
}

function drawStar(ctx, sys, geom) {
  const { cx, cy, starR } = geom;
  const st = sys.star;
  const [gh, gs, gl] = st.glow;
  const halo = ctx.createRadialGradient(cx, cy, starR * 0.6, cx, cy, starR * 5);
  halo.addColorStop(0, hsl(gh, gs, gl, 0.42 * st.flare));
  halo.addColorStop(0.35, hsl(gh, gs, gl, 0.12 * st.flare));
  halo.addColorStop(1, hsl(gh, gs, gl, 0));
  ctx.fillStyle = halo;
  ctx.beginPath(); ctx.arc(cx, cy, starR * 5, 0, Math.PI * 2); ctx.fill();
  const r = rng(sys.seed, "rays");
  for (let i = 0; i < st.rays; i++) {
    const a = st.twist + (i / st.rays) * Math.PI * 2 + between(r, -0.12, 0.12);
    const len = starR * between(r, 1.6, 3.4), wid = starR * between(r, 0.08, 0.22);
    ctx.save();
    ctx.translate(cx, cy);
    ctx.rotate(a);
    const gr = ctx.createLinearGradient(starR * 0.8, 0, len, 0);
    gr.addColorStop(0, hsl(gh, gs, gl + 8, 0.32));
    gr.addColorStop(1, hsl(gh, gs, gl, 0));
    ctx.fillStyle = gr;
    ctx.beginPath(); ctx.moveTo(starR * 0.8, -wid); ctx.lineTo(len, 0); ctx.lineTo(starR * 0.8, wid); ctx.closePath(); ctx.fill();
    ctx.restore();
  }
  const core = ctx.createRadialGradient(cx - starR * 0.25, cy - starR * 0.25, 0, cx, cy, starR);
  core.addColorStop(0, "#ffffff");
  core.addColorStop(0.45, hsl(...st.core));
  core.addColorStop(1, hsl(gh, gs, gl));
  ctx.fillStyle = core;
  ctx.beginPath(); ctx.arc(cx, cy, starR, 0, Math.PI * 2); ctx.fill();
}
