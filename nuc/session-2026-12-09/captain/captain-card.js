/* From Uiverse.io by MijailVillegas - https://uiverse.io/MijailVillegas/empty-otter-85
   MIT License, Copyright (c) MijailVillegas (Mijail Friedrich Alexander Villegas Murillo)
   (the card this script drives; the script itself is ours)

   captain-card.js - random glitch + random cracks for the Captain starter card (2026-12-09).
   Jason sent a PixiJS effect (RGBSplitFilter + GlitchFilter, random bursts) and chose "Same look, no library",
   "Whole card". Built with one SVG filter instead of PixiJS: no 450 KB library, and no WebGL canvas per card
   (browsers cap those at about 16; the page has 24 cards).
   - Glitch: every 1.2-4.5 s one random card on screen glitches for about 0.35 s: horizontal slices shift sideways
     (feTurbulence bands -> feDisplacementMap) and the red / blue channels split apart. cp-infected cards are picked
     three times as often. Only one card at a time, so never more than one burst a second (WCAG 2.3.1 allows 3).
   - Cracks: about one card in three gets a crack patch; which card, where and how big come from a hash of the
     title, so a card keeps its cracks across reloads.
   - Off: prefers-reduced-motion (no glitch; cracks stay, they do not move), and paused while the tab is hidden.
   Tested 12-09 in Chromium on captain-card.html (see README). */
(() => {
  "use strict";
  const NS = "http://www.w3.org/2000/svg";

  // one shared filter: slices (displacement by banded noise) then RGB split
  function addFilter() {
    if (document.getElementById("cp-glitch")) return;
    const svg = document.createElementNS(NS, "svg");
    svg.setAttribute("width", "0"); svg.setAttribute("height", "0"); svg.setAttribute("aria-hidden", "true");
    svg.style.position = "absolute";
    svg.innerHTML = `<filter id="cp-glitch" x="-10%" y="0" width="120%" height="100%" color-interpolation-filters="sRGB">
      <feTurbulence id="cp-g-noise" type="fractalNoise" baseFrequency="0.00001 0.06" numOctaves="1" seed="1" result="n"/>
      <feComponentTransfer in="n" result="bands">
        <feFuncR id="cp-g-steps" type="discrete" tableValues="0.5 0.5 0.2 0.5 0.8 0.5"/>
        <feFuncG type="discrete" tableValues="0.5"/>
      </feComponentTransfer>
      <feDisplacementMap id="cp-g-shift" in="SourceGraphic" in2="bands" scale="0" xChannelSelector="R" yChannelSelector="G" result="sliced"/>
      <feColorMatrix in="sliced" type="matrix" values="1 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 1 0" result="r"/>
      <feOffset id="cp-g-r" in="r" dx="0" dy="0" result="r2"/>
      <feColorMatrix in="sliced" type="matrix" values="0 0 0 0 0  0 1 0 0 0  0 0 0 0 0  0 0 0 1 0" result="g"/>
      <feColorMatrix in="sliced" type="matrix" values="0 0 0 0 0  0 0 0 0 0  0 0 1 0 0  0 0 0 1 0" result="b"/>
      <feOffset id="cp-g-b" in="b" dx="0" dy="0" result="b2"/>
      <feBlend in="r2" in2="g" mode="screen" result="rg"/>
      <feBlend in="rg" in2="b2" mode="screen"/>
    </filter>`;
    document.body.appendChild(svg);
  }

  function hash(text) {   // same idea as home.js appTile's --bd hash
    let h = 7;
    for (const ch of String(text)) h = (h * 31 + ch.charCodeAt(0)) >>> 0;
    return h;
  }

  function crack(cards) {
    for (const c of cards) {
      const h = hash(c.querySelector(".cp-title")?.textContent || c.href);
      if (h % 3 !== 0) continue;
      c.classList.add("cp-cracked");
      if ((h >> 3) & 1) c.classList.add("cp-cracked-2");
      c.style.setProperty("--cp-crack-s", 45 + ((h >> 5) % 30) + "%");   // 45-74% of the card width
      c.style.setProperty("--cp-crack-x", 10 + ((h >> 9) % 80) + "%");
      c.style.setProperty("--cp-crack-y", 10 + ((h >> 13) % 80) + "%");
    }
  }

  const rnd = (a, b) => a + Math.random() * (b - a);

  function burst(card) {
    const noise = document.getElementById("cp-g-noise"), steps = document.getElementById("cp-g-steps");
    const shift = document.getElementById("cp-g-shift");
    const r = document.getElementById("cp-g-r"), b = document.getElementById("cp-g-b");
    const end = performance.now() + rnd(250, 420);
    let last = 0;
    card.classList.add("cp-glitching");
    return new Promise((done) => {
      const frame = (t) => {
        if (t >= end) {
          card.classList.remove("cp-glitching");
          shift.setAttribute("scale", "0"); r.setAttribute("dx", "0"); b.setAttribute("dx", "0");
          return done();
        }
        if (t - last > 55) {   // about 18 changes a second, like the PixiJS demo's ticker steps
          last = t;
          noise.setAttribute("seed", String(Math.floor(rnd(1, 999))));
          noise.setAttribute("baseFrequency", `0.00001 ${rnd(0.02, 0.12).toFixed(3)}`);
          steps.setAttribute("tableValues", Array.from({ length: 6 }, () => (Math.random() < 0.5 ? 0.5 : rnd(0, 1).toFixed(2))).join(" "));
          shift.setAttribute("scale", rnd(8, 40).toFixed(0));
          r.setAttribute("dx", rnd(-6, 6).toFixed(1)); r.setAttribute("dy", rnd(-2, 2).toFixed(1));
          b.setAttribute("dx", rnd(-6, 6).toFixed(1)); b.setAttribute("dy", rnd(-2, 2).toFixed(1));
        }
        requestAnimationFrame(frame);
      };
      requestAnimationFrame(frame);
    });
  }

  function onScreen(el) {
    const r = el.getBoundingClientRect();
    return r.bottom > 0 && r.top < innerHeight && r.right > 0 && r.left < innerWidth;
  }

  // 12-09 go-live: /home rebuilds its tiles every 60 s. refresh() cracks and watches only tiles not seen yet; the
  // glitch timer looks the cards up live and, with captain3.js, glitches only the active card.
  const seen = new WeakSet();
  let io = null;
  const still = () => matchMedia("(prefers-reduced-motion: reduce)").matches || document.documentElement.classList.contains("still");
  function refresh() {
    const fresh = [...document.querySelectorAll(".cp-card-link")].filter((l) => !seen.has(l));
    fresh.forEach((l) => seen.add(l));
    crack(fresh);
    // 12-09 review: pause the CSS animations of cards off screen (45% -> 22% main thread on a slowed phone, 24 cards)
    if (io) fresh.forEach((l) => io.observe(l));
  }

  function start() {
    if ("IntersectionObserver" in window)
      io = new IntersectionObserver((es) => es.forEach((e) => e.target.classList.toggle("cp-asleep", !e.isIntersecting)),
        { rootMargin: "100px" });
    refresh();
    window.CaptainCard = { refresh };
    if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    addFilter();
    const next = () => setTimeout(async () => {
      if (!document.hidden && !still()) {
        const links = [...document.querySelectorAll(".cp-card-link")];
        // 12-09: with captain3.js only the active card glitches (one animated card at a time)
        const act = links.filter((l) => l.classList.contains("cp3-active"));
        const pool = (act.length ? act : document.querySelector(".cp3-roll") ? [] : links.filter(onScreen)).flatMap((l) => (l.classList.contains("cp-infected") ? [l, l, l] : [l]));
        const pick = pool[Math.floor(Math.random() * pool.length)];
        const card = pick && pick.querySelector(".cp-card");
        if (card) await burst(card);
      }
      next();
    }, rnd(1200, 4500));
    next();
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
  else start();
})();
