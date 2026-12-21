/* From Uiverse.io by MijailVillegas - https://uiverse.io/MijailVillegas/empty-otter-85
   MIT License, Copyright (c) MijailVillegas (Mijail Friedrich Alexander Villegas Murillo)
   (the card this script reshapes; the script itself is ours)

   captain2.js - unique monitor per card (2026-12-09, Jason: "change the shape of the monitors ... so they appear
   unique", "not all parts being lit"). Run it before captain-card.js (cracks read the shape vars).
   Per card, from a seed (data-shape="<number>" if set, else a hash of the title, so a card keeps its monitor):
   - outline: cut or square corners, a notch on the right (Uiverse style) and/or the left, a chin; becomes the card's
     clip-path (--cp2-clip), an inset copy for the scan lines (--cp2-clip-in) and a mirrored copy for crack pattern 2;
   - edge: every outline segment is lit (cyan to magenta along the edge, turned by --cp-hue), dim, or dead; about one
     lit segment in five flickers (opacity only); a blurred halo copy of the lit ones glows (static, one layer);
   - parts: bolts, vent slots, maybe an antenna on top and a stand foot below.
   Nothing here redraws per frame: the SVG is built once. */
(() => {
  "use strict";
  const NS = "http://www.w3.org/2000/svg";
  const W = 100, H = 178;   // card is 9:16

  function hash(text) { let h = 7; for (const ch of String(text)) h = (h * 31 + ch.charCodeAt(0)) >>> 0; return h; }
  function rng(seed) {   // mulberry32: same seed, same monitor
    let a = seed >>> 0;
    return () => { a = (a + 0x6d2b79f5) >>> 0; let t = a; t = Math.imul(t ^ (t >>> 15), t | 1);
      t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  }

  function outline(r) {
    const pick = (a, b) => a + r() * (b - a);
    const cut = (p) => (r() < p ? pick(5, 16) : 0);
    const tl = cut(0.5), tr = pick(8, 18), br = cut(0.75), bl = cut(0.35);
    const pts = [];
    pts.push(tl ? [0, tl] : [0, 0]); if (tl) pts.push([tl, 0]);
    pts.push([W - tr, 0], [W, tr]);
    if (r() < 0.7) { const n = pick(80, 120), d = pick(5, 9); pts.push([W, n], [W - d, n + 5], [W - d + 1, n + 20], [W, n + 25]); }
    pts.push([W, H - br]); if (br) pts.push([W - br, H]);
    if (r() < 0.4) { const c = pick(25, 45), w = pick(20, 34); pts.push([c + w + 4, H], [c + w, H - 4], [c, H - 4], [c - 4, H]); }   // chin
    pts.push([bl, H]); if (bl) pts.push([0, H - bl]);
    if (r() < 0.35) { const m = pick(40, 80), d = pick(4, 7); pts.push([0, m + 24], [d, m + 19], [d, m + 5], [0, m]); }
    return pts;
  }

  const poly = (pts, f = (x) => x) => "polygon(" + pts.map(([x, y]) => `${f(x).toFixed(2)}% ${(y / H * 100).toFixed(2)}%`).join(", ") + ")";

  function el(name, attrs, parent) {
    const e = document.createElementNS(NS, name);
    for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
    if (parent) parent.appendChild(e);
    return e;
  }

  function build(link) {
    const card = link.querySelector(".cp-card"); if (!card || link.querySelector(".cp2-frame")) return;
    const seed = link.dataset.shape ? Number(link.dataset.shape) : hash(link.querySelector(".cp-title")?.textContent || link.href);
    const r = rng(seed);
    const pts = outline(r);
    link.style.setProperty("--cp2-clip", poly(pts));
    link.style.setProperty("--cp2-clip-m", poly(pts, (x) => W - x));   // pattern 2 is flipped: mirror the clip too
    const cx = W / 2, cy = H / 2;
    link.style.setProperty("--cp2-clip-in", poly(pts.map(([x, y]) => [cx + (x - cx) * 0.98, cy + (y - cy) * 0.988])));

    const hue = parseFloat(getComputedStyle(link).getPropertyValue("--cp-hue")) || 0;
    const mk = (cls) => el("svg", { class: cls, viewBox: `0 0 ${W} ${H}`, preserveAspectRatio: "none", "aria-hidden": "true" });
    const frame = mk("cp2-frame"), halo = mk("cp2-halo");
    pts.forEach((p, i) => {
      const q = pts[(i + 1) % pts.length];
      const roll = r(), state = roll < 0.58 ? "lit" : roll < 0.86 ? "dim" : "dead";
      const t = i / pts.length, h = 192 + (290 - 192) * t + hue;   // cyan to magenta along the edge, like the Uiverse edge
      const col = `hsl(${h.toFixed(0)} 100% 70%)`;
      const a = { class: "seg " + state, d: `M${p[0]} ${p[1]}L${q[0]} ${q[1]}`, stroke: col };
      const s = el("path", a, frame);
      if (state === "lit") {
        const g = el("path", { ...a, class: "seg" }, halo);
        if (r() < 0.22) { s.classList.add("flick"); g.classList.add("flick"); s.dataset.k = g.dataset.k = String(i); }
      }
    });
    const blur = el("filter", { id: "cp2-blur-" + seed, x: "-20%", y: "-20%", width: "140%", height: "140%" }, el("defs", {}, halo));
    el("feGaussianBlur", { stdDeviation: "1.8" }, blur);
    halo.querySelectorAll("path").forEach((p) => p.setAttribute("filter", `url(#cp2-blur-${seed})`));

    // parts
    for (const [x, y] of [[7, 7], [W - 7, 22], [7, H - 8], [W - 10, H - 10]]) if (r() < 0.75) el("circle", { class: "bolt", cx: x, cy: y, r: 1.6 }, frame);
    if (r() < 0.6) { const n = 3 + Math.floor(r() * 3), x0 = 12 + r() * 20; for (let i = 0; i < n; i++) el("path", { class: "vent", d: `M${x0 + i * 4} ${H - 7}v-6` }, frame); }
    if (r() < 0.35) { const x = 20 + r() * 50; el("path", { class: "ant", d: `M${x} 0L${x - 6 + r() * 12} -14` }, frame); }
    if (r() < 0.3) el("path", { class: "foot", d: `M${cx - 18} ${H}L${cx + 18} ${H}L${cx + 24} ${H + 8}L${cx - 24} ${H + 8}Z` }, frame);

    damage(link, card, pts, seed);
    vines(link, card, pts, seed);
    crooked(link, seed);
    card.parentElement.appendChild(halo);   // inside .cp-card-glow, over the card
    card.parentElement.appendChild(frame);
  }

  // ---------- damage (12-09 Jason: "growth or rust on them or be really cracked, like a bullet") ----------
  // One of: none, rust, moss, bullet, rust+bullet. data-damage="rust|moss|bullet|rust bullet|none" overrides,
  // else the title hash picks (about half the cards stay clean). Each layer is an <img> of an SVG data URL: the
  // browser rasterises it once and keeps the bitmap, so the noise filters never re-run (the flicker repaints only
  // the frame SVG). Its own random stream (seed ^ 0x9e3779b9), so damage does not change the monitor shapes.
  const svgImg = (body, cls) => {
    const img = new Image(); img.alt = ""; img.decoding = "async"; img.className = cls; img.setAttribute("aria-hidden", "true");
    img.src = "data:image/svg+xml," + encodeURIComponent(
      `<svg xmlns="${NS}" viewBox="0 0 ${W} ${H}" width="${W * 3}" height="${H * 3}" preserveAspectRatio="none">${body}</svg>`);
    return img;
  };

  function growth(pts, seed, kind) {   // rust or moss creeping in from the edge, patchy
    const d = "M" + pts.map((p) => p.join(" ")).join("L") + "Z";
    const c = kind === "rust"
      ? { f: 0.07, o: 4, mat: "0 0 0 0 0.42  0 0 0 0 0.17  0 0 0 0 0.05  0 0 0 1 0", hi: "0.78 0.36 0.12", w: 26 }
      : { f: 0.11, o: 3, mat: "0 0 0 0 0.16  0 0 0 0 0.36  0 0 0 0 0.12  0 0 0 1 0", hi: "0.45 0.66 0.22", w: 20 };
    return `<defs><filter id="g" x="-10%" y="-10%" width="120%" height="120%">
      <feGaussianBlur in="SourceAlpha" stdDeviation="5" result="edge"/>
      <feTurbulence type="fractalNoise" baseFrequency="${c.f}" numOctaves="${c.o}" seed="${seed % 997}" result="n"/>
      <feComponentTransfer in="n" result="blot"><feFuncA type="table" tableValues="0 0 0 0.1 0.9 1 1"/></feComponentTransfer>
      <feComposite in="blot" in2="edge" operator="arithmetic" k1="1.6" k2="0" k3="0" k4="0" result="mask"/>
      <feTurbulence type="turbulence" baseFrequency="0.35" numOctaves="2" seed="${(seed >> 4) % 997}" result="fine"/>
      <feColorMatrix in="fine" type="matrix" values="${c.mat}" result="base"/>
      <feFlood flood-color="rgb(${c.hi.split(" ").map((v) => Math.round(v * 255)).join(",")})" flood-opacity="0.55" result="hi"/>
      <feComposite in="hi" in2="fine" operator="in" result="spots"/>
      <feMerge result="col"><feMergeNode in="base"/><feMergeNode in="spots"/></feMerge>
      <feComposite in="col" in2="mask" operator="in"/>
    </filter></defs>
    <path d="${d}" fill="none" stroke="#fff" stroke-width="${c.w}" filter="url(#g)"/>`;
  }

  function bullet(r) {   // a hole, white spall, broken rings, long jagged cracks
    const side = r() < 0.5;
    const bx = side ? 14 + r() * 22 : 64 + r() * 22, by = 34 + r() * 110;
    let out = `<defs><radialGradient id="sp"><stop offset="0" stop-color="#eaf6ff" stop-opacity=".55"/>
      <stop offset=".45" stop-color="#cfe8ff" stop-opacity=".18"/><stop offset="1" stop-color="#cfe8ff" stop-opacity="0"/></radialGradient></defs>
      <circle cx="${bx}" cy="${by}" r="${9 + r() * 4}" fill="url(#sp)"/>`;
    const n = 10 + Math.floor(r() * 6), rays = [];
    for (let i = 0; i < n; i++) {
      const a = (i / n) * Math.PI * 2 + r() * 0.4, len = 25 + r() * 80;
      let x = bx, y = by; const p = [[x, y]];
      for (let k = 1; k <= 6; k++) { const aa = a + (r() - 0.5) * 0.5, step = len / 6; x += Math.cos(aa) * step; y += Math.sin(aa) * step; p.push([x, y]); }
      rays.push({ a, p });
      out += `<polyline points="${p.map((q) => q.map((v) => v.toFixed(1)).join(",")).join(" ")}" fill="none" stroke="#e8f6ff" stroke-opacity="${(0.45 + r() * 0.4).toFixed(2)}" stroke-width="${(0.35 + r() * 0.4).toFixed(2)}"/>`;
    }
    for (const rad of [4 + r() * 2, 9 + r() * 3, 16 + r() * 5]) {   // fracture rings: short chords between rays
      for (let i = 0; i < rays.length; i++) {
        if (r() < 0.3) continue;
        const a1 = rays[i].a, a2 = rays[(i + 1) % rays.length].a, j = rad * (0.85 + r() * 0.3);
        out += `<path d="M${(bx + Math.cos(a1) * rad).toFixed(1)} ${(by + Math.sin(a1) * rad).toFixed(1)}L${(bx + Math.cos(a2) * j).toFixed(1)} ${(by + Math.sin(a2) * j).toFixed(1)}" stroke="#e8f6ff" stroke-opacity=".5" stroke-width=".35"/>`;
      }
    }
    const hole = Array.from({ length: 9 }, (_, i) => { const a = (i / 9) * Math.PI * 2, rr = 2 + r() * 1.4; return `${(bx + Math.cos(a) * rr).toFixed(1)},${(by + Math.sin(a) * rr).toFixed(1)}`; }).join(" ");
    return out + `<polygon points="${hole}" fill="#05030a" stroke="#f2f8ff" stroke-opacity=".8" stroke-width=".4"/>`;
  }

  function damage(link, card, pts, seed) {
    const r = rng(seed ^ 0x9e3779b9);
    let kinds = link.dataset.damage;
    if (kinds == null) { const x = r(); kinds = x < 0.5 ? "none" : x < 0.64 ? "rust" : x < 0.76 ? "moss" : x < 0.9 ? "bullet" : "rust bullet"; }
    const wrap = document.createElement("span"); wrap.className = "cp2-dmg";
    for (const k of kinds.split(/\s+/)) {
      if (k === "rust" || k === "moss") wrap.appendChild(svgImg(growth(pts, seed, k), "cp2-" + k));
      if (k === "bullet") wrap.appendChild(svgImg(bullet(r), "cp2-bullet"));
    }
    if (wrap.childElementCount) { link.dataset.damaged = kinds; card.parentElement.appendChild(wrap); }
  }

  // ---------- 12-09 Jason: tilt ("Crooked monitors", "3D tilt to pointer") and "Vines too" ----------
  // crooked: about one in five monitors (12-09 Jason "Not all have to be tilted": was one in three) hang 2-7 degrees off level (title hash; data-tilt="-4" overrides, "0" = level).
  // Uses the separate CSS rotate property so the pointer tilt (transform) stacks on top. Static: no speed cost.
  function crooked(link, seed) {
    const r = rng(seed ^ 0x51ed270b);
    let deg = link.dataset.tilt != null ? Number(link.dataset.tilt) : r() < 0.2 ? (2 + r() * 5) * (r() < 0.5 ? -1 : 1) : 0;
    if (deg) link.style.setProperty("--cp2-tilt", deg.toFixed(1) + "deg");
  }

  // vines: about one card in four (data-vines="1" / "0" overrides). A creeper follows part of the outline just inside
  // the edge and curls in at the end; sometimes a second one hangs down from the top. Leaves alternate sides.
  // One SVG image, drawn once, a little bigger than the card so leaves can hang over the edge.
  function vines(link, card, pts, seed) {
    const r = rng(seed ^ 0x2545f491);
    const on = link.dataset.vines != null ? link.dataset.vines === "1" : r() < 0.25;
    if (!on) return;
    const cx = W / 2, cy = H / 2, P = 12;   // P: overhang room around the card in the image
    const along = (start, len) => {   // points along the outline from vertex `start`, nudged inward, for `len` units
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
    const curl = (line) => {   // spiral inward at the end
      const [x, y] = line[line.length - 1]; let a = Math.atan2(cy - y, cx - x), rad = 7;
      for (let k = 0; k < 14; k++) { a += 0.55; rad *= 0.86; line.push([x + Math.cos(a) * rad + (cx - x) * 0.05, y + Math.sin(a) * rad + (cy - y) * 0.05]); }
      return line;
    };
    const lines = [curl(wobble(along(Math.floor(r() * pts.length), 60 + r() * 110)))];
    if (r() < 0.5) {   // a hanging strand from the top edge
      const x0 = 15 + r() * 70, drop = 30 + r() * 60, hang = [];
      for (let y = 0; y <= drop; y += 3) hang.push([x0 + Math.sin(y * 0.15 + seed) * 3, y]);
      lines.push(curl(hang));
    }
    let body = "";
    const leaf = (x, y, ang, sc, hue) => `<g transform="translate(${x.toFixed(1)} ${y.toFixed(1)}) rotate(${ang.toFixed(0)}) scale(${sc.toFixed(2)})">
      <path d="M0 0C2-2.4 6-2.6 8.5 0C6 2.6 2 2.4 0 0Z" fill="hsl(${hue} 52% ${(30 + r() * 14).toFixed(0)}%)" stroke="hsl(${hue} 60% 16%)" stroke-width=".3"/>
      <path d="M0.6 0L7.6 0" stroke="hsl(${hue} 40% 55%)" stroke-width=".25" stroke-opacity=".7"/></g>`;
    for (const line of lines) {
      const d = "M" + line.map((q) => q.map((v) => v.toFixed(1)).join(" ")).join("L");
      body += `<path d="${d}" fill="none" stroke="#1e3416" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>
        <path d="${d}" fill="none" stroke="#4f7a32" stroke-width=".6" stroke-linecap="round" stroke-linejoin="round"/>`;
      for (let k = 2; k < line.length - 14; k += 2 + Math.floor(r() * 2)) {
        const [x, y] = line[k], [x2, y2] = line[k + 1], ang = (Math.atan2(y2 - y, x2 - x) * 180) / Math.PI;
        body += leaf(x, y, ang + (k % 4 < 2 ? -55 : 55) + (r() - 0.5) * 30, 0.8 + r() * 0.7, (95 + r() * 40).toFixed(0));
      }
    }
    const img = new Image(); img.alt = ""; img.decoding = "async"; img.className = "cp2-vines"; img.setAttribute("aria-hidden", "true");
    img.src = "data:image/svg+xml," + encodeURIComponent(`<svg xmlns="${NS}" viewBox="${-P} ${-P} ${W + 2 * P} ${H + 2 * P}" width="${(W + 2 * P) * 3}" height="${(H + 2 * P) * 3}" preserveAspectRatio="none">${body}</svg>`);
    img.style.cssText = `left:${(-P / W * 100).toFixed(2)}%;top:${(-P / H * 100).toFixed(2)}%;width:${((W + 2 * P) / W * 100).toFixed(2)}%;height:${((H + 2 * P) / H * 100).toFixed(2)}%`;
    link.dataset.vines = "1";
    card.parentElement.appendChild(img);
  }

  // 3D tilt: the card under the mouse (or a held finger) leans toward it, up to 10 degrees, and settles back when
  // left. One rAF per pointer move on that card only; will-change only while tilting. Off under reduced motion.
  function tilt(links) {
    if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    for (const link of links) {
      const g = link.querySelector(".cp-card-glow"); if (!g) continue;
      let raf = 0, ev = null;
      const apply = () => {
        raf = 0; if (!ev) return;
        const b = link.getBoundingClientRect(), px = (ev.clientX - b.left) / b.width - 0.5, py = (ev.clientY - b.top) / b.height - 0.5;
        g.style.transform = `perspective(700px) rotateX(${(-py * 20).toFixed(1)}deg) rotateY(${(px * 20).toFixed(1)}deg) scale(1.03)`;
      };
      const move = (e) => { if (e.pointerType === "touch" && !e.buttons) return; ev = e; link.classList.add("cp2-tilting"); if (!raf) raf = requestAnimationFrame(apply); };
      const reset = () => { ev = null; g.style.transform = ""; link.classList.remove("cp2-tilting"); };
      link.addEventListener("pointermove", move);
      link.addEventListener("pointerdown", move);
      for (const t of ["pointerleave", "pointerup", "pointercancel"]) link.addEventListener(t, reset);
    }
  }

  // flicker: one random lit-and-flickery segment on an awake card dims for ~90 ms, every 250-550 ms. A few class
  // changes a second instead of a CSS animation per segment (those repainted the SVG every frame).
  function flicker() {
    if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const tick = () => {
      if (!document.hidden) {
        const segs = [...document.querySelectorAll(".cp-card-link:not(.cp-asleep) .cp2-frame .flick")];
        const s = segs[Math.floor(Math.random() * segs.length)];
        if (s) {
          const pair = [s, s.closest(".cp-card-glow").querySelector(`.cp2-halo .flick[data-k="${s.dataset.k}"]`)].filter(Boolean);
          pair.forEach((x) => x.classList.add("off"));
          setTimeout(() => pair.forEach((x) => x.classList.remove("off")), 60 + Math.random() * 60);
        }
      }
      setTimeout(tick, 250 + Math.random() * 300);
    };
    tick();
  }

  function start() { const links = [...document.querySelectorAll(".cp-card-link")]; links.forEach(build); flicker(); tilt(links); }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start); else start();
})();
