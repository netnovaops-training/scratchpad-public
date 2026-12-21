/* From Uiverse.io by MijailVillegas - https://uiverse.io/MijailVillegas/empty-otter-85
   MIT License, Copyright (c) MijailVillegas (Mijail Friedrich Alexander Villegas Murillo)
   (the card this script dresses; the script itself is ours)

   captain3.js - Captain card v3 page script (2026-12-09). Replaces captain2.js; needs captain-gen.js first.
   Per card: the monitor's still parts are ONE picture (.cp3-still):
   - baked: window.CP_BAKED[key] from captain-baked.js (bake.py wrote a WebP on the server) -> plain <img>;
   - not baked yet: captain-gen.js draws the same SVG here and it becomes an <img> data URL (the browser rasterises
     it once). Either way the page holds 1 picture instead of v2's 4 SVG layers.
   Only the flickering edge pieces stay live (.cp3-flick, a few paths). Flicker + 3D pointer tilt as v2.
   data-shape / data-damage / data-vines / data-tilt on .cp-card-link override the title's random picks.
   12-09 later (Jason: "Let's make pixel default then" + "What about starting and rolls of lines across the screen"):
   - pixel is the default style (<html data-cp-style="smooth"> or "cel" for the others). Pixel cards get class
     cp3-pixel (square-pixel scaling, CSS glass cracks hidden: they are in the picture). Not baked: the SVG is drawn
     small on a canvas once (1 px per 2 units), so the live page looks the same as the baked one.
   - power-on: the first time a card comes on screen it switches on like an old monitor (a bright line opens into the
     picture, ~0.7 s), cards on screen together go one after another. Transform + opacity only.
   - rolling lines: scan lines over each screen (static) + a faint bright bar that rolls down ONE random on-screen
     card at a time, every 0.7-1.6 s (own speed per card, steps in pixel style). First try rolled a bar on every
     card all the time: phone idle main thread 8% -> 15% (24 cards, 4x slow CPU), gate failed. Neither the roll nor
     the power-on runs under reduced motion.
   12-09 later (Jason: "only one on the screen at a time play animation and rest pause ... like a lazy load ... sync it
   with the clock and pretend to play off screen", "a bar of light that's behind it"):
   - ONE active card (cp3-active): the one under the pointer / finger, else a random on-screen card, changed every
     5-8 s. Only it pulses its glow, flickers, rolls, glitches (captain-card.js) and runs its infected band; every
     other card holds still (animation paused, nothing removed).
   - clock sync: when a card comes back on screen its glow pulse jumps to where the wall clock says it would be
     (--cp3-sync = minus (clock mod 16 s)), so it looks like it kept playing while off screen.
   - backlight: the rolling bar has a light bar behind the monitor (.cp3-back) that moves with it and spills past the
     edges in hard pixel bands.
   12-09 go-live on /home (Jason: "Make it live", light and dark): /home rebuilds its tiles every 60 s, so
   - window.CaptainHome.refresh() dresses only tiles not dressed yet (call it after each rebuild);
   - timers start once and look the cards up live; pointer handling is delegated on the document;
   - power-on plays once per card title per visit (a rebuilt tile with a known title starts on);
   - the active card is remembered by title across rebuilds; generator results are cached by title;
   - <html class="still"> (home.js Motion off button) counts as reduced motion.
   - no --cp-hue on the tile: the generator picks the hue from the title (same as the NUC baker). */
(() => {
  "use strict";
  const G = window.CaptainGen;
  const still = () => matchMedia("(prefers-reduced-motion: reduce)").matches || document.documentElement.classList.contains("still");
  const titleOf = (l) => (l.querySelector(".cp-title")?.textContent || l.getAttribute("href") || "").trim();
  const genCache = new Map(), pxCache = new Map();

  function dress(link) {
    const card = link.querySelector(".cp-card"); if (!card || link.dataset.cp3) return;
    const ds = link.dataset;
    const hv = getComputedStyle(link).getPropertyValue("--cp-hue").trim();
    const opts = { title: titleOf(link), hue: hv ? parseFloat(hv) || 0 : undefined,
      shape: ds.shape, damage: ds.damage, vines: ds.vines, tilt: ds.tilt,
      style: ds.style || document.documentElement.dataset.cpStyle };   // 12-09: <html data-cp-style="cel"> or per card
    const ck = JSON.stringify(opts);
    const c = genCache.get(ck) || G.card(opts); genCache.set(ck, c);
    const px = c.style === "pixel";
    const baked = window.CP_BAKED && window.CP_BAKED[c.key];
    if (!hv) link.style.setProperty("--cp-hue", c.hue + "deg");
    link.style.setProperty("--cp2-clip", c.clip);
    link.style.setProperty("--cp2-clip-m", c.clipM);
    link.style.setProperty("--cp2-clip-in", c.clipIn);
    if (c.tilt) link.style.setProperty("--cp2-tilt", c.tilt + "deg");
    const img = new Image(); img.alt = ""; img.decoding = "async"; img.className = "cp3-still"; img.setAttribute("aria-hidden", "true");
    const svgUrl = "data:image/svg+xml," + encodeURIComponent(c.still);
    if (baked) img.src = baked.img;
    else if (px) {
      if (!pxCache.has(c.key)) pxCache.set(c.key, pixelate(svgUrl, Math.round((c.W + 2 * c.pad) / 2), Math.round((c.H + 2 * c.pad) / 2)));
      pxCache.get(c.key).then((u) => { img.src = u; }, () => { img.src = svgUrl; });
    } else img.src = svgUrl;
    if (px) link.classList.add("cp3-pixel");
    // rolling lines: one span in the card (its clip-path trims it to the monitor shape); speed from the title
    const roll = document.createElement("span"); roll.className = "cp3-roll"; roll.setAttribute("aria-hidden", "true");
    roll.style.setProperty("--cp3-roll-t", (1.4 + (c.seed % 10) / 10).toFixed(1) + "s");
    card.appendChild(roll);
    const wrap = card.parentElement;
    const back = document.createElement("span"); back.className = "cp3-back"; back.setAttribute("aria-hidden", "true");
    wrap.insertBefore(back, card);   // behind the monitor, in front of the glow blobs
    wrap.appendChild(img);
    if (c.flick) wrap.insertAdjacentHTML("beforeend", c.flick);
    ds.cp3 = baked ? "baked" : "live";
  }

  // live pixel style (page not baked yet): draw the SVG once at 1 px per 2 units; the CSS scales it up with square pixels
  function pixelate(url, w, h) {
    return new Promise((ok, fail) => {
      const im = new Image();
      im.onload = () => { const cv = document.createElement("canvas"); cv.width = w; cv.height = h;
        cv.getContext("2d").drawImage(im, 0, 0, w, h); ok(cv.toDataURL("image/png")); };
      im.onerror = fail; im.src = url;
    });
  }

  // power-on: first time a title is on screen this visit; cards that show up together switch on 120 ms apart
  const booted = new Set();
  let bootN = 0, bootReset = 0;
  const bootIO = "IntersectionObserver" in window ? new IntersectionObserver((es) => {
    for (const e of es) {
      if (!e.isIntersecting) continue;
      const l = e.target; bootIO.unobserve(l); booted.add(titleOf(l));
      if (still()) { l.classList.remove("cp3-off"); continue; }
      l.style.setProperty("--cp3-boot-d", (bootN++ * 120) + "ms");
      l.classList.replace("cp3-off", "cp3-boot");
      l.addEventListener("animationend", (ev) => { if (ev.animationName === "cp3-boot") l.classList.remove("cp3-boot"); });
    }
    clearTimeout(bootReset); bootReset = setTimeout(() => { bootN = 0; }, 300);   // next batch starts at 0 again
  }, { threshold: 0.2 }) : null;
  function boot(l) {
    if (!bootIO || still() || booted.has(titleOf(l))) return;
    l.classList.add("cp3-off"); bootIO.observe(l);
  }

  // rolling bar: the active card gets class cp3-rolling for one pass every 1.5-3.5 s
  function rolls() {
    const tick = () => {
      if (!document.hidden && !still()) {
        const l = document.querySelector(".cp-card-link.cp3-active:not(.cp3-rolling)");
        if (l) { l.classList.add("cp3-rolling");
          l.querySelector(".cp3-roll").addEventListener("animationend", () => l.classList.remove("cp3-rolling"), { once: true }); }
      }
      setTimeout(tick, 1500 + Math.random() * 2000);
    };
    tick();
  }

  // one active card at a time (remembered by title across rebuilds); clock sync for cards coming back on screen
  const PULSE = 16;   // s: cp2-pulse 8 s alternate = 16 s round trip
  const sync = (l) => l.style.setProperty("--cp3-sync", -((Date.now() / 1000) % PULSE).toFixed(2) + "s");
  let curTitle = "", held = null, rotTimer = 0;
  const links = () => [...document.querySelectorAll(".cp-card-link")];
  const visible = (l) => { const b = l.getBoundingClientRect(); return b.bottom > 0 && b.top < innerHeight && b.right > 0 && b.left < innerWidth; };
  function setActive(l) {
    for (const x of document.querySelectorAll(".cp-card-link.cp3-active")) if (x !== l) x.classList.remove("cp3-active");
    curTitle = l ? titleOf(l) : ""; if (l) l.classList.add("cp3-active");
  }
  const current = () => links().find((l) => curTitle && titleOf(l) === curTitle) || null;
  function rotate() {
    clearTimeout(rotTimer);
    if (!still() && !held) {
      const cur = current(), pool = links().filter((l) => l !== cur && visible(l));
      if (pool.length) setActive(pool[Math.floor(Math.random() * pool.length)]); else if (cur && !visible(cur)) setActive(null);
    }
    rotTimer = setTimeout(rotate, 5000 + Math.random() * 3000);
  }
  const syncIO = "IntersectionObserver" in window ? new IntersectionObserver((es) => {
    for (const e of es) { if (e.isIntersecting) sync(e.target); else if (titleOf(e.target) === curTitle && !held) rotate(); } }) : null;

  // flicker: one flickering piece of the active card dims for ~90 ms every 250-550 ms
  function flicker() {
    const tick = () => {
      if (!document.hidden && !still()) {
        const segs = [...document.querySelectorAll(".cp-card-link.cp3-active .cp3-flick path.flick")];
        const s = segs[Math.floor(Math.random() * segs.length)];
        if (s) {
          const pair = [...s.ownerSVGElement.querySelectorAll(`path.flick[data-k="${s.dataset.k}"]`)];
          pair.forEach((x) => x.classList.add("off"));
          setTimeout(() => pair.forEach((x) => x.classList.remove("off")), 60 + Math.random() * 60);
        }
      }
      setTimeout(tick, 250 + Math.random() * 300);
    };
    tick();
  }

  // pointer, delegated (tiles are rebuilt): hovering / pressing makes a card active; 3D tilt toward the pointer
  function pointer() {
    let raf = 0, ev = null, tl = null;
    const apply = () => {
      raf = 0; if (!ev || !tl) return;
      const g = tl.querySelector(".cp-card-glow"); if (!g) return;
      const b = tl.getBoundingClientRect(), px = (ev.clientX - b.left) / b.width - 0.5, py = (ev.clientY - b.top) / b.height - 0.5;
      g.style.transform = `perspective(700px) rotateX(${(-py * 20).toFixed(1)}deg) rotateY(${(px * 20).toFixed(1)}deg) scale(1.03)`;
    };
    const reset = () => { if (tl) { const g = tl.querySelector(".cp-card-glow"); if (g) g.style.transform = ""; tl.classList.remove("cp2-tilting"); }
      ev = null; tl = null; };
    const move = (e) => {
      const l = e.target.closest && e.target.closest(".cp-card-link");
      if (!l) { if (tl) reset(); if (held) held = null; return; }
      if (held !== l) { held = l; setActive(l); }
      if (still() || (e.pointerType === "touch" && !e.buttons)) return;
      if (tl && tl !== l) reset();
      tl = l; ev = e; l.classList.add("cp2-tilting"); if (!raf) raf = requestAnimationFrame(apply);
    };
    document.addEventListener("pointermove", move, { passive: true });
    document.addEventListener("pointerdown", move, { passive: true });
    for (const t of ["pointerup", "pointercancel"]) document.addEventListener(t, () => { reset(); if (held && t === "pointercancel") held = null; }, { passive: true });
    document.addEventListener("pointerleave", () => { reset(); held = null; });
  }

  // dress new tiles; call again after the page rebuilds them
  function refresh() {
    for (const l of links()) {
      if (l.dataset.cp3) continue;
      dress(l); boot(l);
      sync(l); if (syncIO) syncIO.observe(l);
      if (curTitle && titleOf(l) === curTitle) l.classList.add("cp3-active");
    }
    if (window.CaptainCard) window.CaptainCard.refresh();
    if (!current()) rotate();
  }

  let started = false;
  function start() {
    if (started) return; started = true;
    document.documentElement.classList.add("cp3-js");
    refresh(); rolls(); flicker(); pointer();
  }
  window.CaptainHome = { refresh: () => { start(); refresh(); } };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start); else start();
})();
