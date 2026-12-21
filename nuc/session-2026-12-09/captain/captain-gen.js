/* From Uiverse.io by MijailVillegas - https://uiverse.io/MijailVillegas/empty-otter-85
   MIT License, Copyright (c) MijailVillegas (Mijail Friedrich Alexander Villegas Murillo)
   (the card these monitors dress; the generator itself is ours)

   captain-gen.js - the Captain monitor generator, ONE copy for the browser and the baker (2026-12-09, v3).
   Jason: "hyper threaded py script", "html optimizing", "GPU render" -> plan: bake each card's still parts into one
   WebP on the server, browser only stacks pictures. Same drawing rules as captain2.js (outline, lit / dim / dead edge,
   bolts, vents, antenna, foot, rust / moss / bullet, vines, crooked), but pure: no DOM, returns SVG text + CSS values.
     CaptainGen.card({title, hue, shape, damage, vines, tilt}) -> {key, clip, clipM, clipIn, tilt, pad, still, flick}
   still = SVG (card box plus a PAD margin for vines / antenna / foot) with halo, edge, parts, damage, vines.
   flick = small SVG (card box) with only the flickering edge pieces, so the flicker never repaints the still picture.
   Loads as a classic <script> (window.CaptainGen) or with require() in Node (bake-gen.js).
   12-09 style option (ticket P3-UI-captain-cards-cel-shaded-style-option, Jason: "Try it but keep the current
   settings"): opts.style "cel" draws rust / moss as flat ink-edged blotches with hatching (no noise filters), inks the
   leaves, stems, bolts and cracks, keeps the neon glow smooth. Default (no style) is unchanged, same random picks:
   cel only changes how things are painted, never where they go.
   12-09 later, Jason: "Let's make pixel default then". Styles now: "pixel" (DEFAULT when no style is given), "smooth"
   (the old default: same picture and same keys as before), "cel". Pixel = the smooth drawing, baked at 1 px per 2 units
   by bake.py; here it only draws the thin things thicker so they survive the big pixels: bullet cracks ~2 units wide,
   and the glass cracks (captain-card.js cp-cracked, a CSS layer that cannot be pixelated) are drawn INTO the picture
   with the same title-hash pick and position, so captain3.css hides the CSS layer on pixel cards.
   12-09 go-live: pixel cracks lighter (glass .5/.35, bullet .6/.45 opacity): at .85-.95 on /home they hid the status
   text under them (the picture lies over the card's text). */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.CaptainGen = factory();
})(this, function () {
  "use strict";
  const NS = "http://www.w3.org/2000/svg";
  const W = 100, H = 178, PAD = 14;   // card is 9:16; PAD = room around it for vines, antenna, stand foot

  function hash(text) { let h = 7; for (const ch of String(text)) h = (h * 31 + ch.charCodeAt(0)) >>> 0; return h; }
  function rng(seed) {   // mulberry32: same seed, same monitor
    let a = seed >>> 0;
    return () => { a = (a + 0x6d2b79f5) >>> 0; let t = a; t = Math.imul(t ^ (t >>> 15), t | 1);
      t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  }
  const f1 = (v) => (Math.round(v * 10) / 10).toString();

  function outline(r) {
    const pick = (a, b) => a + r() * (b - a);
    const cut = (p) => (r() < p ? pick(5, 16) : 0);
    const tl = cut(0.5), tr = pick(8, 18), br = cut(0.75), bl = cut(0.35);
    const pts = [];
    pts.push(tl ? [0, tl] : [0, 0]); if (tl) pts.push([tl, 0]);
    pts.push([W - tr, 0], [W, tr]);
    if (r() < 0.7) { const n = pick(80, 120), d = pick(5, 9); pts.push([W, n], [W - d, n + 5], [W - d + 1, n + 20], [W, n + 25]); }
    pts.push([W, H - br]); if (br) pts.push([W - br, H]);
    if (r() < 0.4) { const c = pick(25, 45), w = pick(20, 34); pts.push([c + w + 4, H], [c + w, H - 4], [c, H - 4], [c - 4, H]); }
    pts.push([bl, H]); if (bl) pts.push([0, H - bl]);
    if (r() < 0.35) { const m = pick(40, 80), d = pick(4, 7); pts.push([0, m + 24], [d, m + 19], [d, m + 5], [0, m]); }
    return pts;
  }
  // 12-09 pixel style (Jason: "making the edges more pixelated"): the card body's clip outline as a staircase on the
  // same 2-unit grid as the baked picture (1 px = 2 units), so the screen edge steps like the neon line around it.
  function stairs(pts, step = 2) {
    const snap = (v) => Math.round(v / step) * step, out = [];
    const add = (x, y) => { const l = out[out.length - 1]; if (!l || l[0] !== x || l[1] !== y) out.push([x, y]); };
    pts.forEach((p, i) => {
      const q = pts[(i + 1) % pts.length], n = Math.max(1, Math.round(Math.max(Math.abs(q[0] - p[0]), Math.abs(q[1] - p[1])) / step));
      let a = [snap(p[0]), snap(p[1])]; add(...a);
      for (let k = 1; k <= n; k++) {
        const b = [snap(p[0] + (q[0] - p[0]) * k / n), snap(p[1] + (q[1] - p[1]) * k / n)];
        if (b[0] !== a[0] && b[1] !== a[1]) add(b[0], a[1]);   // step across, then down
        add(...b); a = b;
      }
    });
    if (out.length > 1 && out[0][0] === out[out.length - 1][0] && out[0][1] === out[out.length - 1][1]) out.pop();
    // drop points in the middle of a straight run (same x or same y as both neighbours)
    return out.filter((p, i) => { const a = out[(i - 1 + out.length) % out.length], b = out[(i + 1) % out.length];
      return !((a[0] === p[0] && p[0] === b[0]) || (a[1] === p[1] && p[1] === b[1])); });
  }
  const poly = (pts, f = (x) => x) => "polygon(" + pts.map(([x, y]) => `${f(x).toFixed(2)}% ${(y / H * 100).toFixed(2)}%`).join(", ") + ")";

  function growth(pts, seed, kind, id) {   // rust or moss creeping in from the edge (as captain2.js)
    const d = "M" + pts.map((p) => p.join(" ")).join("L") + "Z";
    const c = kind === "rust"
      ? { f: 0.07, o: 4, mat: "0 0 0 0 0.42  0 0 0 0 0.17  0 0 0 0 0.05  0 0 0 1 0", hi: "199,92,31", w: 26 }
      : { f: 0.11, o: 3, mat: "0 0 0 0 0.16  0 0 0 0 0.36  0 0 0 0 0.12  0 0 0 1 0", hi: "115,168,56", w: 20 };
    return `<filter id="${id}" x="-10%" y="-10%" width="120%" height="120%">
      <feGaussianBlur in="SourceAlpha" stdDeviation="5" result="edge"/>
      <feTurbulence type="fractalNoise" baseFrequency="${c.f}" numOctaves="${c.o}" seed="${seed % 997}" result="n"/>
      <feComponentTransfer in="n" result="blot"><feFuncA type="table" tableValues="0 0 0 0.1 0.9 1 1"/></feComponentTransfer>
      <feComposite in="blot" in2="edge" operator="arithmetic" k1="1.6" k2="0" k3="0" k4="0" result="mask"/>
      <feTurbulence type="turbulence" baseFrequency="0.35" numOctaves="2" seed="${(seed >> 4) % 997}" result="fine"/>
      <feColorMatrix in="fine" type="matrix" values="${c.mat}" result="base"/>
      <feFlood flood-color="rgb(${c.hi})" flood-opacity="0.55" result="hi"/>
      <feComposite in="hi" in2="fine" operator="in" result="spots"/>
      <feMerge result="col"><feMergeNode in="base"/><feMergeNode in="spots"/></feMerge>
      <feComposite in="col" in2="mask" operator="in"/>
    </filter><path d="${d}" fill="none" stroke="#fff" stroke-width="${c.w}" filter="url(#${id})" opacity="0.92"/>`;
  }

  // cel: flat blotches along the edge, 3 tones + ink edge + a few hatch lines (no feTurbulence: small files, cheap)
  function celGrowth(pts, seed, kind) {
    const rc = rng(seed ^ (kind === "rust" ? 0x7f4a7c15 : 0x3c6ef372));
    const tone = kind === "rust" ? { base: "#8a3f16", shade: "#5a2409", hi: "#c9692a", ink: "#1a0c05" }
                                 : { base: "#3f6b2a", shade: "#264419", hi: "#7fae46", ink: "#0f1a0a" };
    const cx = W / 2, cy = H / 2;
    const per = pts.reduce((a, p, i) => a + Math.hypot(pts[(i + 1) % pts.length][0] - p[0], pts[(i + 1) % pts.length][1] - p[1]), 0);
    const at = (d) => {   // point at distance d along the outline
      for (let i = 0; i < pts.length; i++) {
        const a = pts[i], b = pts[(i + 1) % pts.length], seg = Math.hypot(b[0] - a[0], b[1] - a[1]);
        if (d <= seg) return [a[0] + (b[0] - a[0]) * (d / seg), a[1] + (b[1] - a[1]) * (d / seg)];
        d -= seg;
      }
      return pts[0];
    };
    const blob = (x, y, rad, n) => Array.from({ length: n }, (_, i) => {
      const a = (i / n) * Math.PI * 2, rr = rad * (0.65 + rc() * 0.55);
      return `${f1(x + Math.cos(a) * rr)},${f1(y + Math.sin(a) * rr)}`; }).join(" ");
    let out = "";
    const n = 9 + Math.floor(rc() * 8);
    for (let k = 0; k < n; k++) {
      let [x, y] = at(rc() * per);
      const inward = rc() * 6; x += (cx - x) * inward / 50; y += (cy - y) * inward / 90;
      const rad = 3 + rc() * 7;
      out += `<polygon points="${blob(x, y, rad, 8)}" fill="${tone.base}" stroke="${tone.ink}" stroke-width=".55" stroke-linejoin="round"/>`;
      out += `<polygon points="${blob(x + rad * 0.25, y + rad * 0.25, rad * 0.55, 7)}" fill="${tone.shade}"/>`;
      if (rc() < 0.6) out += `<polygon points="${blob(x - rad * 0.3, y - rad * 0.3, rad * 0.3, 6)}" fill="${tone.hi}"/>`;
      if (rc() < 0.5) for (let h = 0; h < 3; h++) out += `<path d="M${f1(x - rad * 0.5 + h * 1.6)} ${f1(y + rad * 0.1)}l${f1(rad * 0.35)} ${f1(-rad * 0.35)}" stroke="${tone.ink}" stroke-width=".35" stroke-opacity=".8"/>`;
    }
    return out;
  }

  function bullet(r, cel, px) {   // px: pixel style, thick lines (1 px = 2 units)   // hole, white spall, broken rings, long jagged cracks (as captain2.js)
    const side = r() < 0.5;
    const bx = side ? 14 + r() * 22 : 64 + r() * 22, by = 34 + r() * 110;
    const spR = 9 + r() * 4;
    let out = cel
      ? `<circle cx="${f1(bx)}" cy="${f1(by)}" r="${f1(spR)}" fill="#cfe8ff" fill-opacity=".16" stroke="#0b0710" stroke-width=".5"/><circle cx="${f1(bx)}" cy="${f1(by)}" r="${f1(spR * 0.45)}" fill="#eaf6ff" fill-opacity=".38"/>`
      : `<radialGradient id="sp"><stop offset="0" stop-color="#eaf6ff" stop-opacity=".55"/>
      <stop offset=".45" stop-color="#cfe8ff" stop-opacity=".18"/><stop offset="1" stop-color="#cfe8ff" stop-opacity="0"/></radialGradient>
      <circle cx="${f1(bx)}" cy="${f1(by)}" r="${f1(spR)}" fill="url(#sp)"/>`;
    const n = 10 + Math.floor(r() * 6), rays = [];
    for (let i = 0; i < n; i++) {
      const a = (i / n) * Math.PI * 2 + r() * 0.4, len = 25 + r() * 80;
      let x = bx, y = by; const p = [[x, y]];
      for (let k = 1; k <= 6; k++) { const aa = a + (r() - 0.5) * 0.5, step = len / 6; x += Math.cos(aa) * step; y += Math.sin(aa) * step; p.push([x, y]); }
      rays.push({ a });
      const pl = p.map((q) => q.map(f1).join(",")).join(" "), op = (0.45 + r() * 0.4).toFixed(2), sw = px ? 1.6 + r() * 0.8 : 0.35 + r() * 0.4;
      if (cel) out += `<polyline points="${pl}" fill="none" stroke="#0b0710" stroke-width="${(sw + 0.6).toFixed(2)}"/>`;   // ink under the crack
      out += `<polyline points="${pl}" fill="none" stroke="#e8f6ff" stroke-opacity="${cel ? "0.95" : px ? "0.6" : op}" stroke-width="${sw.toFixed(2)}"/>`;
    }
    for (const rad of [4 + r() * 2, 9 + r() * 3, 16 + r() * 5]) {
      for (let i = 0; i < rays.length; i++) {
        if (r() < 0.3) continue;
        const a1 = rays[i].a, a2 = rays[(i + 1) % rays.length].a, j = rad * (0.85 + r() * 0.3);
        out += `<path d="M${f1(bx + Math.cos(a1) * rad)} ${f1(by + Math.sin(a1) * rad)}L${f1(bx + Math.cos(a2) * j)} ${f1(by + Math.sin(a2) * j)}" stroke="#e8f6ff" stroke-opacity="${px ? ".45" : ".5"}" stroke-width="${px ? "1.4" : ".35"}"/>`;
      }
    }
    const hole = Array.from({ length: 9 }, (_, i) => { const a = (i / 9) * Math.PI * 2, rr = (2 + r() * 1.4) * (px ? 1.8 : 1); return `${f1(bx + Math.cos(a) * rr)},${f1(by + Math.sin(a) * rr)}`; }).join(" ");
    return out + `<polygon points="${hole}" fill="#05030a" stroke="#f2f8ff" stroke-opacity=".8" stroke-width=".4"/>`;
  }

  // pixel style: captain-card.js's glass crack patch drawn into the still (same pick + spot from the title hash,
  // same paths as captain-card.css's data URL, viewBox 90x160), lines thick enough for 1 px = 2 units.
  const GLASS = ["M62 38L48 22L41 4", "M62 38L80 30L90 33", "M62 38L70 60L66 84L74 112", "M62 38L38 50L18 47L0 58", "M62 38L52 70L40 92L44 128L36 160"];
  const GLASS2 = ["M48 22L58 14", "M70 60L84 66", "M38 50L32 66L20 74", "M52 70L64 78", "M40 92L26 100"];
  function glass(title) {
    const h = hash(title);
    if (h % 3 !== 0) return "";
    const k = ((45 + ((h >> 5) % 30)) / 100) * W / 90, x = (W - 90 * k) * (10 + ((h >> 9) % 80)) / 100, y = (H - 160 * k) * (10 + ((h >> 13) % 80)) / 100;
    const flip = (h >> 3) & 1 ? `translate(${W} 0) scale(-1 1) ` : "";
    return `<g transform="${flip}translate(${f1(x)} ${f1(y)}) scale(${k.toFixed(3)})" fill="none" stroke="#e8f6ff" stroke-linecap="round" stroke-linejoin="round">`
      + `<g stroke-opacity=".5" stroke-width="${(2 / k).toFixed(2)}">${GLASS.map((d) => `<path d="${d}"/>`).join("")}</g>`
      + `<g stroke-opacity=".35" stroke-width="${(1.5 / k).toFixed(2)}">${GLASS2.map((d) => `<path d="${d}"/>`).join("")}<circle cx="62" cy="38" r="4"/></g></g>`;
  }

  function vines(pts, seed, r, cel) {   // creeper along the edge curling in, sometimes a hanging strand (as captain2.js)
    const cx = W / 2, cy = H / 2;
    const along = (start, len) => {
      const out = []; let i = start, left = len;
      while (left > 0) {
        const a = pts[i % pts.length], b = pts[(i + 1) % pts.length];
        const seg = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1, n = Math.max(2, Math.ceil(Math.min(seg, left) / 3));
        for (let k = 0; k < n; k++) {
          const t = (k / n) * Math.min(1, left / seg), x = a[0] + (b[0] - a[0]) * t, y = a[1] + (b[1] - a[1]) * t;
          out.push([x + (cx - x) * 0.04, y + (cy - y) * 0.025]);
        }
        left -= seg; i++;
      }
      return out;
    };
    const wobble = (line) => line.map(([x, y], k) => [x + Math.sin(k * 0.9 + seed) * 1.2, y + Math.cos(k * 0.7 + seed) * 1.2]);
    const curl = (line) => {
      const [x, y] = line[line.length - 1]; let a = Math.atan2(cy - y, cx - x), rad = 7;
      for (let k = 0; k < 14; k++) { a += 0.55; rad *= 0.86; line.push([x + Math.cos(a) * rad + (cx - x) * 0.05, y + Math.sin(a) * rad + (cy - y) * 0.05]); }
      return line;
    };
    const lines = [curl(wobble(along(Math.floor(r() * pts.length), 60 + r() * 110)))];
    if (r() < 0.5) {
      const x0 = 15 + r() * 70, drop = 30 + r() * 60, hang = [];
      for (let y = 0; y <= drop; y += 3) hang.push([x0 + Math.sin(y * 0.15 + seed) * 3, y]);
      lines.push(curl(hang));
    }
    let body = "";
    const leafCel = (x, y, ang, sc, hue, l) => `<g transform="translate(${f1(x)} ${f1(y)}) rotate(${ang.toFixed(0)}) scale(${sc.toFixed(2)})"><path d="M0 0C2-2.4 6-2.6 8.5 0C6 2.6 2 2.4 0 0Z" fill="hsl(${hue},55%,${l}%)" stroke="#0d1a08" stroke-width=".55" stroke-linejoin="round"/><path d="M0 0C2 2.4 6 2.6 8.5 0C6 1.2 2 1.1 0 0Z" fill="hsl(${hue},55%,${l - 13}%)"/><path d="M0.6 0L7.6 0" stroke="#0d1a08" stroke-width=".3"/></g>`;
    const leaf = (x, y, ang, sc, hue) => `<g transform="translate(${f1(x)} ${f1(y)}) rotate(${ang.toFixed(0)}) scale(${sc.toFixed(2)})"><path d="M0 0C2-2.4 6-2.6 8.5 0C6 2.6 2 2.4 0 0Z" fill="hsl(${hue},52%,${(30 + r() * 14).toFixed(0)}%)" stroke="hsl(${hue},60%,16%)" stroke-width=".3"/><path d="M0.6 0L7.6 0" stroke="hsl(${hue},40%,55%)" stroke-width=".25" stroke-opacity=".7"/></g>`;
    for (const line of lines) {
      const d = "M" + line.map((q) => q.map(f1).join(" ")).join("L");
      body += cel
        ? `<path d="${d}" fill="none" stroke="#0d1a08" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><path d="${d}" fill="none" stroke="#5b8a36" stroke-width=".9" stroke-linecap="round" stroke-linejoin="round"/>`
        : `<path d="${d}" fill="none" stroke="#1e3416" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/><path d="${d}" fill="none" stroke="#4f7a32" stroke-width=".6" stroke-linecap="round" stroke-linejoin="round"/>`;
      for (let k = 2; k < line.length - 14; k += 2 + Math.floor(r() * 2)) {
        const [x, y] = line[k], [x2, y2] = line[k + 1], ang = (Math.atan2(y2 - y, x2 - x) * 180) / Math.PI;
        const a2 = ang + (k % 4 < 2 ? -55 : 55) + (r() - 0.5) * 30, sc = 0.8 + r() * 0.7, hue = (95 + r() * 40).toFixed(0);
        body += cel ? leafCel(x, y, a2, sc, hue, Math.round(36 + r() * 8)) : leaf(x, y, a2, sc, hue);   // both draw r() once for lightness: same picks after
      }
    }
    return body;
  }

  /** Build one card. opts: style ("pixel" default, "smooth", "cel"), title (seed source), hue (deg, the frame tint), shape (seed override), damage ("none",
   *  "rust", "moss", "bullet", "rust bullet"; else picked), vines (true/false; else picked), tilt (deg; else picked). */
  function card(opts) {
    const seed = opts.shape != null && opts.shape !== "" ? Number(opts.shape) >>> 0 : hash(opts.title || "");
    const style = opts.style || "pixel";   // 12-09: pixel is the default
    const cel = style === "cel", px = style === "pixel";
    // 12-09 go-live: no hue given = a slight tint from the title (-20..20 deg), same in the browser and the NUC baker
    const hue = opts.hue != null && opts.hue !== "" ? Number(opts.hue) || 0 : ((hash(opts.title || "") >>> 4) % 41) - 20;
    const r = rng(seed);
    const pts = outline(r);
    const cx = W / 2, cy = H / 2;
    const inner = pts.map(([x, y]) => [cx + (x - cx) * 0.98, cy + (y - cy) * 0.988]);
    const cp = px ? stairs(pts) : pts;   // pixel: stepped clip outline (picture, keys and random picks unchanged)
    const out = { seed, pad: PAD, W, H,
      clip: poly(cp), clipM: poly(cp, (x) => W - x),
      clipIn: poly(px ? stairs(inner) : inner) };

    // edge: lit / dim / dead; ~1 lit in 5 flickers (those go in the small flick SVG, not in the still picture)
    let edge = "", halo = "", flick = "", flickHalo = "";
    pts.forEach((p, i) => {
      const q = pts[(i + 1) % pts.length];
      const roll = r(), state = roll < 0.58 ? "lit" : roll < 0.86 ? "dim" : "dead";
      const h = 192 + (290 - 192) * (i / pts.length) + hue;
      const col = `hsl(${h.toFixed(0)},100%,70%)`, d = `M${f1(p[0])} ${f1(p[1])}L${f1(q[0])} ${f1(q[1])}`;
      if (state === "dead") { edge += `<path d="${d}" stroke="#2a2033" stroke-opacity=".9" stroke-width="1"/>`; return; }
      if (state === "dim") { edge += `<path d="${d}" stroke="${col}" stroke-opacity=".28" stroke-width="1"/>`; return; }
      if (r() < 0.22) {
        flick += `<path class="flick" data-k="${i}" d="${d}" stroke="${col}" stroke-width="1"/>`;
        flickHalo += `<path class="flick" data-k="${i}" d="${d}" stroke="${col}" stroke-width="2.6" opacity=".55" filter="url(#fb)"/>`;
      } else {
        edge += `<path d="${d}" stroke="${col}" stroke-width="1"/>`;
        halo += `<path d="${d}" stroke="${col}" stroke-width="2.6"/>`;
      }
    });

    let parts = "";
    for (const [x, y] of [[7, 7], [W - 7, 22], [7, H - 8], [W - 10, H - 10]]) if (r() < 0.75) parts += cel
      ? `<circle cx="${x}" cy="${y}" r="1.7" fill="#3a2c48" stroke="#0b0710" stroke-width=".6"/><circle cx="${x - 0.5}" cy="${y - 0.5}" r=".6" fill="#8a7a9a"/>`
      : `<circle cx="${x}" cy="${y}" r="1.6" fill="#1b1222" stroke="#7a6a8a" stroke-width=".4"/>`;
    if (r() < 0.6) { const n = 3 + Math.floor(r() * 3), x0 = 12 + r() * 20; for (let i = 0; i < n; i++) parts += `<path d="M${f1(x0 + i * 4)} ${H - 7}v-6" stroke="#5c4d6e" stroke-width=".6"/>`; }
    if (r() < 0.35) { const x = 20 + r() * 50; parts += `<path d="M${f1(x)} 0L${f1(x - 6 + r() * 12)} -14" stroke="#8a7a9a" stroke-width=".6" fill="none"/>`; }
    if (r() < 0.3) parts += `<path d="M${cx - 18} ${H}L${cx + 18} ${H}L${cx + 24} ${H + 8}L${cx - 24} ${H + 8}Z" fill="#160f1c" stroke="#3b2f47" stroke-width=".5"/>`;

    // damage, vines, tilt: each its own random stream, so they never change the monitor shape
    const rd = rng(seed ^ 0x9e3779b9);
    let kinds = opts.damage;
    if (kinds == null || kinds === "") { const x = rd(); kinds = x < 0.5 ? "none" : x < 0.64 ? "rust" : x < 0.76 ? "moss" : x < 0.9 ? "bullet" : "rust bullet"; }
    let dmg = "";
    for (const k of String(kinds).split(/\s+/)) {
      if (k === "rust" || k === "moss") dmg += cel ? celGrowth(pts, seed, k) : growth(pts, seed, k, "g" + k);
      if (k === "bullet") dmg += bullet(rd, cel, px);
    }
    const rv = rng(seed ^ 0x2545f491);
    const hasVines = opts.vines != null && opts.vines !== "" ? opts.vines === true || opts.vines === "1" : rv() < 0.25;
    const vine = hasVines ? vines(pts, seed, rv, cel) : "";
    const rt = rng(seed ^ 0x51ed270b);
    out.tilt = opts.tilt != null && opts.tilt !== "" ? Number(opts.tilt) : rt() < 0.2 ? Math.round((2 + rt() * 5) * (rt() < 0.5 ? -1 : 1) * 10) / 10 : 0;
    out.damage = kinds; out.vines = hasVines; out.style = style; out.hue = hue;
    if (px) dmg += glass(opts.title || "");

    const shape = pts.map((p) => p.map(f1).join(",")).join(" ");
    out.still = `<svg xmlns="${NS}" viewBox="${-PAD} ${-PAD} ${W + 2 * PAD} ${H + 2 * PAD}" width="${W + 2 * PAD}" height="${H + 2 * PAD}">
      <defs><clipPath id="cs"><polygon points="${shape}"/></clipPath>
        <filter id="hb" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="1.8"/></filter></defs>
      <g clip-path="url(#cs)">${dmg}</g>
      <g fill="none" stroke-linecap="square" opacity=".55" filter="url(#hb)">${halo}</g>
      <g fill="none" stroke-linecap="square">${edge}</g>${parts}${vine}</svg>`;
    out.flick = flick ? `<svg xmlns="${NS}" class="cp3-flick" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" aria-hidden="true"><defs><filter id="fb" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="1.8"/></filter></defs><g fill="none" stroke-linecap="square">${flickHalo}${flick}</g></svg>` : "";
    out.key = (hash([seed, hue, kinds, hasVines, out.tilt].concat(cel ? ["cel"] : px ? ["px"] : []).join("|")) >>> 0).toString(36);   // smooth keys = the old default keys
    return out;
  }

  return { card, hash, W, H, PAD };
});
