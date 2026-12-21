/* living.js - Living Scenes engine core (12-17; was garden-live/live.js). Jason: "a framework to get other items
   unified on this concept so the work gets done once". One engine, any scene package, any page.

   Use:  <script src="living/living.js" data-mount="body" data-manifest="manifest.json" defer></script>
     or  Living.mount(rootEl, { manifest, scene, engine, parts: ["clouds", "sky", "sound"] })  (lazy loads the parts)
   rootEl carries data-season / data-time / data-weather (the CSS tints read them); the stage inside it is built here
   if empty. Scene data comes only from manifest.json (living_index.py): no scene names or numbers in engine code.
   Parts (living-clouds.js, living-sky.js, living-sound.js, living-map.js) register with Living.part(name, fn) and get
   the shared context L = { scene, root, stage, controls, engine, calm, set, say, rings, ... }.
   The core runs one scene:
   - weather picks the water variant (sun->sparkle, partly->clouds, cloudy->calm, rain, wind, breeze); a random seed
     set each switch; winter = the painted snow still, no water video;
   - fx canvas: bugs that dip and ring the water, fireflies, rain, snow, spring petals (scene "blossom");
   - every 30-90 s a moment (frogs, turtle ...); moments marked "last" close each round.
   Old global names (gardenScene, gardenSet, gardenSky ...) stay as aliases so the check scripts keep working.
   Outcome: split out of live.js 2026-12-17; parity checked with sky_check2 / flash_check / mapcheck / sound_check. */
(() => {
  const me = document.currentScript;
  const ENGINE = me ? new URL(".", me.src).href : "living/";
  const parts = {}, started = new Set();
  // 12-20 switches: ?off=a,b turns named features off (parts read Living.off); captions = the notes part
  const OFF = new Set((new URLSearchParams(location.search).get("off") || "").split(",").filter(Boolean)), PART_OFF = { notes: "captions" };
  let L = null;
  function run(n) {
    if (!L || started.has(n) || OFF.has(PART_OFF[n])) return; started.add(n);
    try { parts[n](L); } catch (e) { console.error("living part " + n, e); }
  }
  const loadScript = src => new Promise(ok => {
    if ([...document.scripts].some(s => s.src === src)) return ok();
    const s = document.createElement("script"); s.src = src; s.onload = s.onerror = ok; document.head.append(s);
  });
  window.Living = { part(n, fn) { parts[n] = fn; run(n); }, mount, get ctx() { return L; }, off: OFF };
  // 12-19 Jason "let the future scenes have the items that need them. But some places don't have water or other
  // items": a page calls Living.addons(base, v) after mount; it reads base + addons/live.json (the approved add-ons)
  // and loads each one whose addon.json "needs" (water, trees, path) the scene has, so a new scene gets every add-on
  // it can carry and none it cannot. Resolves to the names loaded.
  window.Living.features = sc => ({ water: !!sc.water, trees: !!sc.sky_trees, path: !!sc.path });
  window.Living.addons = (base, v) => { const sc = L && L.scene; if (!sc) return Promise.resolve([]);
    const has = window.Living.features(sc), q = "?v=" + v;
    return fetch(base + "addons/live.json" + q).then(r => r.json()).then(names => Promise.all(names.map(n =>
      fetch(base + "addons/" + n + "/addon.json" + q).then(r => r.json()).then(c => {
        if (!(c.needs || []).every(f => has[f])) return null;
        const s = document.createElement("script"); s.src = base + "addons/" + n + "/addon.js" + q; document.head.append(s); return n; })
      .catch(() => null)))).then(r => r.filter(Boolean)); };

  function buildStage(root) {
    let stage = root.querySelector(".stage");
    if (!stage) { stage = document.createElement("div"); stage.className = "stage"; root.append(stage); }
    if (!stage.querySelector(".base")) stage.innerHTML = '<img class="base" alt=""><canvas class="glb" aria-hidden="true"></canvas>' +
            // one layer per look, cross-faded by opacity (12-17: a gradient background cannot transition, it jumped)
      ["spring", "autumn", "winter"].map(k => `<div class="tint season s-${k}"></div>`).join("") +
      ["winter", "morning", "evening", "night"].map(k => `<div class="tint time t-${k}"></div>`).join("") +
      ["partly", "overcast", "wind", "snow"].map(k => `<div class="tint weather w-${k}"></div>`).join("") +
      '<canvas class="gll" aria-hidden="true"></canvas><canvas class="fx" aria-hidden="true"></canvas>';
    return stage;
  }

  async function mount(root, o = {}) {
    const man = await (await fetch(o.manifest || "manifest.json", { cache: "no-cache" })).json();
    const sc = man.scenes.find(x => x.id === o.scene) || man.scenes[0];
    const stage = buildStage(root), still = stage.querySelector(".base"), fx = stage.querySelector(".fx");
    if (sc.alt && !still.alt) still.alt = sc.alt;
    const st = root.dataset, controls = o.controls || null;
    const calmMotion = matchMedia("(prefers-reduced-motion: reduce)").matches;
    const pct = (v, of) => (v / of * 100) + "%";
    const place = (el, c) => Object.assign(el.style, {
      left: pct(c.x, sc.w), top: pct(c.y, sc.h), width: pct(c.w, sc.w), height: pct(c.h, sc.h) });
    stage.style.aspectRatio = `${sc.w} / ${sc.h}`;
    // 12-18 sky strip: the picture moves into .pic (all its layers keep their 0..1 coordinates), a .skyx canvas above it
    const ex = +sc.sky_extend || 0;
    sc.ar = sc.w / (sc.h * (1 + ex));
    if (ex > 0 && !stage.querySelector(".pic")) {
      const pic = document.createElement("div"); pic.className = "pic"; pic.append(...stage.childNodes); stage.append(pic);
      const band = document.createElement("canvas"); band.className = "skyx"; band.setAttribute("aria-hidden", "true"); stage.append(band);   // 12-18: above the picture, its .3% overlap hides the seam
      stage.append(fx);   // 12-18: fireflies / pollen / rain over the whole picture, sky strip included (was under the strip)
      if (sc.sky_mask && sc.sky_photo_rows) {   // 12-18 split sky: the same sky painter also covers the photo's own sky rows
        const sp = document.createElement("canvas"); sp.className = "skyp"; sp.setAttribute("aria-hidden", "true");
        pic.querySelector(".gll").before(sp);   // above the page tints: strip + photo sky tinted alike
        sp.style.height = (100 * sc.sky_photo_rows / sc.h).toFixed(3) + "%";
        if (sc.sky_rim) {   // 12-18: the photo's bright leaf edges drop to the sky colour (mix-blend darken), leaves untouched
          const rr = document.createElement("canvas"); rr.className = "skyr"; rr.setAttribute("aria-hidden", "true"); sp.after(rr); rr.style.height = sp.style.height;
        }
      }
      if (sc.water && sc.sky_trees) {   // 12-18 the overhanging branches' reflection in the near water (drawn by living-sky.js)
        const cw = document.createElement("canvas"); cw.className = "skyw"; cw.setAttribute("aria-hidden", "true"); pic.querySelector(".gll").after(cw);
      }
      pic.style.height = (100 / (1 + ex)).toFixed(3) + "%"; band.style.height = (100 * ex / (1 + ex) + .3).toFixed(3) + "%";
    }
    if (ex > 0) stage.style.aspectRatio = `${sc.w} / ${(sc.h * (1 + ex)).toFixed(1)}`;
    stage.style.setProperty("--foliage", `url("${new URL(sc.foliage, location.href).href}")`);   // absolute: the var is used inside living/living.css
    const VAR = { sun: "sparkle", partly: "clouds", cloudy: "calm", rain: "rain", wind: "wind", breeze: "breeze", calm: "calm" };
    if (o.minWind) { VAR.calm = "breeze"; VAR.cloudy = "breeze"; }   // 12-19 relax: water never dead still
    const say = t => { if (o.now) o.now.textContent = t; };

    function mkVideo(c, cls, loop) {
      const v = document.createElement("video");
      Object.assign(v, { muted: true, playsInline: true, loop, preload: "auto", className: cls, src: c.src });
      v.setAttribute("muted", ""); v.setAttribute("playsinline", "");
      place(v, c);
      return v;
    }

    // ---- water patches ---------------------------------------------------------------------------------------------
    // 12-17 fluid pass: a weather change used to swap the clips in one frame (the water "popped"). Now the clip
    // strength (vfade, read by living-sky.js) eases out, the new set loads, then eases back in; the DOM fallback
    // (no WebGL) cross-fades the <video> opacity the same way.
    const ease = t => t < .5 ? 2 * t * t : 1 - (-2 * t + 2) ** 2 / 2;
    function tween(to, ms) {
      return new Promise(done => {
        const from = L.vfade, t0 = performance.now();
        (function f(now) { const k = Math.min(1, (now - t0) / ms); L.vfade = from + (to - from) * ease(k);
          if (k < 1) requestAnimationFrame(f); else done(); })(t0);
      });
    }
    let patches = [], swap = 0;
    async function setWater() {
      const my = ++swap;
      if (patches.length) {
        patches.forEach(p => p.classList.remove("on"));
        await tween(0, calmMotion ? 0 : 700); if (my !== swap) return;
      }
      patches.forEach(p => p.remove()); patches = [];
      if (st.season === "winter" || st.weather === "snow") return;
      const sets = sc.variants[VAR[st.weather] || "calm"] || sc.variants.calm || [];
      if (!sets.length) return;
      const set = sets[Math.floor(Math.random() * sets.length)];
      const ready = [];
      for (const c of set) {
        const v = mkVideo(c, "patch", true);
        still.after(v); patches.push(v);
        ready.push(new Promise(r => { v.addEventListener("loadeddata", r, { once: true }); setTimeout(r, 4000); }));
        if (!calmMotion) v.play().catch(() => {});
      }
      await Promise.all(ready); if (my !== swap) return;
      patches.forEach(p => p.classList.add("on"));
      tween(1, calmMotion ? 0 : 1400);
    }
    function setBase() {
      const demo = (() => { try { return top.location.search.includes("demo=1"); } catch (e) { return false; } })();
      still.src = ((st.weather === "snow" || (demo && st.season === "winter")) && sc.winter) ? sc.winter : sc.base;   // snow still only while it really snows
    }

    // ---- moments (a "last" one closes each round) -------------------------------------------------------------------
    const layers = {};
    for (const m of sc.moments) {
      const el = m.layer ? Object.assign(document.createElement("img"), { src: m.layer, alt: "", className: "moment" }) : null;
      if (el) { Object.assign(el.style, { inset: 0, width: "100%", height: "100%" }); stage.querySelector(".season").before(el); }
      layers[m.id] = el;
    }
    let round = [];
    const wait = ms => new Promise(r => setTimeout(r, ms));
    const rings = [];
    async function playMoment(m) {
      if (st.season === "winter") return;
      const el = layers[m.id];
      let ringT = null;                     // "rise" layers (alligator) lift out of the water; long ripples spread from it
      if (el && m.rise) {
        el.classList.add("rise");
        const [rx, ry] = m.ring || [sc.w / 2, sc.h / 2];
        const ring = () => rings.push({ x: rx / sc.w, y: ry / sc.h, r: 0, m: 95, v: .55 });
        ring(); ringT = setInterval(ring, 1400);
      }
      // 12-17 Jason "leave him ... sending around the pond ... so he glides": swim moments surface, glide along a
      // gentle curve (scene.json "swim": {"dx", "dy", "secs"}, scene px), sway a little as they paddle, trail small
      // ripples, then dive (fade while still moving). Motion = transform on the full-frame layer, origin at the animal.
      if (el && m.swim && !calmMotion) { await swim(m, el); say(""); return; }
      if (m.story && L.story) { await L.story(m); say(""); return; }        // scripted scene (living-story.js)
      if (el) { el.classList.add("on"); await wait(m.rise ? 3200 : 2500); }
      for (const c of m.clips || []) {
        const v = mkVideo(c, "moment", false);
        stage.querySelector(".season").before(v);
        await new Promise(r => { v.onended = r; v.onerror = r; v.play().then(() => v.classList.add("on"), r); });
        v.classList.remove("on"); await wait(1500); v.remove();
      }
      if (el) { await wait(m.hold || 3000); el.classList.remove("on"); }
      if (ringT) { await wait(1800); clearInterval(ringT); }
      say("");
    }
    function centroid(img) {                // animal centre (0..1) from the layer's alpha, measured once
      if (img._c) return img._c;
      const c = document.createElement("canvas"); c.width = 192; c.height = Math.round(192 * sc.h / sc.w);
      const x = c.getContext("2d"); x.drawImage(img, 0, 0, c.width, c.height);
      const d = x.getImageData(0, 0, c.width, c.height).data; let sx = 0, sy = 0, n = 0;
      for (let i = 3; i < d.length; i += 4) if (d[i] > 60) { const j = (i - 3) / 4; sx += j % c.width; sy += Math.floor(j / c.width); n++; }
      return (img._c = n ? [sx / n / c.width, sy / n / c.height] : [.5, .5]);
    }
    function swim(m, el) {
      return new Promise(done => {
        const S = m.swim, secs = S.secs || 16, [cx, cy] = centroid(el), dx = (S.dx || -120) / sc.w, dy = (S.dy || 0) / sc.h;
        const bend = (S.bend ?? .35) * Math.abs(dx);          // curve sideways a little (a wake, not a ruler line)
        el.style.transformOrigin = `${cx * 100}% ${cy * 100}%`;
        const t0 = performance.now(); let lastRing = 0, diving = false;
        el.classList.add("on", "swim");
        (function f(now) {
          const t = Math.min(1, (now - t0) / 1000 / secs), e = t * t * (3 - 2 * t);       // ease in and out of the glide
          const x = dx * e, y = dy * e + bend * Math.sin(Math.PI * e) * .4 - .004 * (1 - Math.min(1, t * 6));   // surfaces
          const sway = Math.sin(now / 900) * 1.2, skew = Math.sin(now / 650 + 1) * 1.5;        // paddling
          el.style.transform = `translate(${x * 100}%, ${y * 100}%) rotate(${sway}deg) skewX(${skew}deg)`;
          if (now - lastRing > 800 && t > .05 && t < .92) {
            rings.push({ x: cx + x - Math.sign(dx) * .03, y: cy + y + .018, r: 0, m: 34, v: .32 }); lastRing = now;   // behind it, at the waterline
          }
          if (!diving && t > 1 - 3.2 / secs) { diving = true; el.classList.remove("on"); }   // dive: fade while moving
          if (t < 1) requestAnimationFrame(f);
          else { el.classList.remove("swim"); el.style.transform = ""; done(); }
        })(t0);
      });
    }
    async function momentLoop() {
      for (;;) {
        await wait(30000 + Math.random() * 60000);
        if (!round.length) {
          const mid = sc.moments.filter(m => !m.last).sort(() => Math.random() - .5);
          round = mid.concat(sc.moments.filter(m => m.last));
        }
        const m = round.shift();
        if (m) { say("Now: " + m.label); await playMoment(m); }
      }
    }
    const moment = id => { const m = sc.moments.find(x => x.id === id); if (m) playMoment(m); };

    // ---- fx canvas: bugs, fireflies, rain, petals, snow ---------------------------------------------------------------
    const ctx = fx.getContext("2d");
    let W = 0, H = 0, OY = 0;
    const EXF = fx.parentNode === stage ? ex : 0;   // 12-18: strip height in photo heights (fx spans strip + photo)
    // 12-18 o.dpr: the /screen resolution dial caps the pixel ratio (Low .75, High 2); default = the device's own
    const dpr = () => Math.min(o.dpr || 9, devicePixelRatio || 1);
    const fit = () => { W = fx.width = fx.clientWidth * dpr(); fx.height = fx.clientHeight * dpr(); H = fx.height / (1 + EXF); OY = fx.height - H; };
    new ResizeObserver(fit).observe(fx); fit();
    const R = (a, b) => a + Math.random() * (b - a);
    const dips = sc.dips.map(([x, y]) => [x / 100, y / 100]);
    // 12-18 reflections of fireflies and dragonflies: a 192x104 copy of the water mask (alpha = water) and each
    // column's first water row (the far shore). Over land: mirrored about that shore line, squashed (.7); over water:
    // just below. Drawn only where the mirrored spot is water.
    let wGrid = null, wTop = null; const WG = [192, 104];
    if (sc.water) { const im = new Image(); im.onload = () => { try {
      const c = document.createElement("canvas"); [c.width, c.height] = WG; const g = c.getContext("2d"); g.drawImage(im, 0, 0, WG[0], WG[1]);
      const d = g.getImageData(0, 0, WG[0], WG[1]).data; wGrid = new Uint8Array(WG[0] * WG[1]); wTop = new Float32Array(WG[0]).fill(2);
      for (let i = 0; i < wGrid.length; i++) wGrid[i] = d[i * 4 + 3] > 128;
      for (let x = 0; x < WG[0]; x++) for (let y = 0; y < WG[1]; y++) if (wGrid[y * WG[0] + x]) { wTop[x] = y / WG[1]; break; }
    } catch (e) { wGrid = null; } }; im.src = sc.water; }
    const mirror = (x, y, lift) => {   // x, y in picture units -> reflected y, or -1 when it would not land on water
      if (!wGrid || x < 0 || x >= 1) return -1;
      const gx = Math.min(WG[0] - 1, x * WG[0] | 0), top = wTop[gx];
      const yr = y < top ? top + (top - y) * .7 : y + lift;
      if (yr >= 1) return -1; return wGrid[Math.min(WG[1] - 1, yr * WG[1] | 0) * WG[0] + gx] ? yr : -1;
    };
    // 12-20 depth: perspective scale on the water plane (far shore small, near big) + a water test at a ground point
    const WT = sc.water_top ?? .26, depthS = OFF.has("dragonfly-depth") ? () => 1 : gy => .35 + 1.45 * Math.min(1, Math.max(0, (gy - WT) / (1 - WT))) ** 1.3;
    const wetAt = (x, y) => !!wGrid && x >= 0 && x < 1 && y >= 0 && y < 1 && !!wGrid[Math.min(WG[1] - 1, y * WG[1] | 0) * WG[0] + Math.min(WG[0] - 1, x * WG[0] | 0)];
    const bugs = Array.from({ length: 7 }, () => ({ x: R(.2, .9), y: R(.2, .5), vx: 0, vy: 0, tx: 0, ty: 0, t: 0, dip: 0, ph: R(0, 6.3) }));
    const flies = Array.from({ length: EXF ? 34 : 26 }, () => ({ x: R(0, 1), y: R(EXF ? -.05 : .15, .95), vx: 0, vy: 0, ph: R(0, 6.3), zip: 0 }));
    const leaves = Array.from({ length: 40 }, (_, i) => ({ s: R(.6, 1.4), c: ["#4d6b2f", "#6b7a35", "#7a5a2e", "#3f5a2a"][i % 4] }));   // 12-18 hurricane
    const drops = Array.from({ length: 520 }, () => ({ x: R(0, 1), y: R(0, 1), s: R(.8, 1.4) }));
    const flakes = Array.from({ length: 140 }, () => ({ x: R(0, 1), y: R(0, 1), s: R(.4, 1.2), ph: R(0, 6.3) }));
    const petals = Array.from({ length: 70 }, () => ({ x: R(-.2, 1), y: R(0, 1), s: R(.6, 1.3), ph: R(0, 6.3) }));
    const day = () => st.time !== "night";
    const dry = () => !["rain", "snow"].includes(st.weather) && st.season !== "winter";

    // 12-17 fluid pass: everything moves per second, not per frame (f = frames at 60 fps this frame took), so a
    // 120 Hz phone does not double the speed and a dropped frame does not jerk.
    let lastTs = 0;
    const lvl = { bugs: 0, flies: 0, petals: 0, snow: 0, pollen: 0 };
    let meteor = null, nextMeteor = 8000;                 // 12-18 shooting stars (clear nights)
    // 12-19 meteor-shower nights: [month, day, +-days, rate x]; peak night (local date, evening before counts) = more
    // shooting stars, all from one side. ?meteors=shower forces the Geminids for checks.
    const SHOWERS = [["Quadrantids", 1, 3, 1, 5], ["Lyrids", 4, 22, 1, 3], ["Eta Aquariids", 5, 6, 2, 3], ["Perseids", 8, 12, 2, 6],
      ["Orionids", 10, 21, 2, 3], ["Leonids", 11, 17, 1, 3], ["Geminids", 12, 14, 2, 6], ["Ursids", 12, 22, 1, 2]];
    const shower = (() => { if (OFF.has("meteors")) return null; if (/[?&]meteors=shower\b/.test(location.search)) return SHOWERS[6];
      const d = new Date(Date.now() + 6 * 36e5), y = d.getFullYear();   // after 6 PM counts as the next morning's peak
      return SHOWERS.find(s => Math.abs((d - new Date(y, s[1] - 1, s[2])) / 864e5) <= s[3] + .5) || null; })();
    const meteorSide = Math.random() < .5 ? -1 : 1; stage._shower = shower ? shower[0] : null;
    // 12-18 Jason: pollen + little spores, high in spring and summer (no live pollen data: season only; st.pollen
    // "high" / "off" overrides). They do not glow: golden-yellow specks and pale cream spores drifting with the
    // wind, dimmed (never lit) at night, so they read differently from the green-gold fireflies.
    const motes = Array.from({ length: EXF ? 200 : 150 }, (_, i) => ({ x: R(0, 1), y: R(EXF ? -.2 : .05, .95), s: R(.6, 1.4), ph: R(0, 6.3), spore: i % 4 === 0 }));
    window.gardenMeteor = () => { nextMeteor = 0; };
    // 12-18 Jason "different amounts of petals and pollen": a day's amount (date-seeded, the same on every screen
    // that day) times a slow ebb over minutes; a pollen reading (st.pollen) wins over the season guess.
    const hash = n => { const v = Math.sin(n * 12.9898) * 43758.5453; return v - Math.floor(v); };
    const dayAmt = (k, lo, hi) => lo + (hi - lo) * hash(Math.floor((Date.now() - new Date().getTimezoneOffset() * 6e4) / 864e5) * 7 + k);
    const ebb = (t, k) => .775 + .225 * Math.sin(t / 97 + k * 2.1) * Math.sin(t / 233 + k);
    const POLLEN = { off: 0, none: 0, low: .25, medium: .55, moderate: .55, high: 1, "very high": 1 };
    function pollenAmt() {
      const p = st.pollen, wet = L.sky ? Math.min(1, L.sky.wet || 0) : 0;
      const base = p ? (p in POLLEN ? POLLEN[p] : Math.max(0, Math.min(1, parseFloat(p) || 0)))
        : st.season === "spring" ? dayAmt(2, .35, 1) : st.season === "summer" ? dayAmt(2, .2, .7) : 0;
      return base * (1 - .7 * wet);
    }
    function frame(ts) {
      const f = Math.min(4, lastTs ? (ts - lastTs) / 16.667 : 1); lastTs = ts;
      ctx.setTransform(1, 0, 0, 1, 0, OY); ctx.clearRect(0, -OY, W, H + OY);   // y 0 = photo top; the strip is y < 0
      const k = dpr(), wx = st.weather;
      // 12-17 Jason "all the other animations need an intro and outro ... longer outro that exits them": nothing
      // pops any more. Each effect has a level that eases in (~3 s) and out (~8 s); bugs fly in from the edges and,
      // when their time is over, fly off out of the picture one by one; rain, petals and snow stop being re-made
      // at the top so the ones in the air finish falling; fireflies dim while drifting up.
      const dt = f / 60, want = {
        bugs: dry() && day() && ["calm", "sun", "breeze", "partly"].includes(wx),
        flies: dry() && ["evening", "night"].includes(st.time),
        petals: st.season === "spring" && !st.realSeason && day() && !!sc.blossom && !["rain", "snow"].includes(wx),
        snow: wx === "snow" || st.season === "winter",
        pollen: st.pollen ? pollenAmt() > 0 && !["rain", "snow"].includes(wx) : ["spring", "summer"].includes(st.season) && !["rain", "snow"].includes(wx) };
      const amt = { petals: dayAmt(1, .25, 1) * ebb(ts / 1000, 1), pollen: pollenAmt() * ebb(ts / 1000, 2) };
      for (const kk in want) lvl[kk] += ((want[kk] ? amt[kk] ?? 1 : 0) - lvl[kk]) * (1 - Math.exp(-dt / (want[kk] ? 3 : kk === "bugs" ? 4 : 8)));   // bugs leave within ~10 s, glows linger
      bugs.forEach((b, i) => {
        const wanted = i / bugs.length < lvl.bugs - .02;
        if (!b.on) {
          if (!wanted || Math.random() > .02 * f) return;     // staggered arrivals
          Object.assign(b, { on: true, out: false, x: Math.random() < .5 ? -.06 : 1.06, gy: R(.35, .85), alt: R(.02, .06), vx: 0, vg: 0, va: 0, t: 0 });
        }
        if (!wanted && !b.out) { b.out = true; b.dip = 0; b.tx = b.x < .5 ? -.2 : 1.2; b.tg = b.gy; b.ta = b.alt + R(.15, .3); b.t = 1e9; }
        if (b.out && (b.x < -.08 || b.x > 1.08 || b.y < -.05)) { b.on = false; return; }
        if (b.t <= 0) {                                     // new target: mostly a hover spot, sometimes a dip point
          if (Math.random() < .45 && dips.length) { [b.tx, b.tg] = dips[Math.floor(R(0, dips.length))]; b.ta = 0; b.dip = 1; }
          else { b.tx = R(.05, .95); b.tg = R(WT + .03, .97); b.ta = R(.01, .05) + (b.tg < WT + .2 ? R(0, .08) : 0); b.dip = 0; }   // 12-20 a ground point + height, near and far
          b.t = R(40, 120);
        }
        // spring-damper flight toward the target (no per-frame random jitter: that read as buzzing static)
        const sp = b.out ? .0009 : b.dip ? .0016 : .0011;
        const s = depthS(b.gy);                             // 12-20 far = small and slow on screen
        b.vx = (b.vx + (b.tx - b.x) * sp * f) * .9 ** f; b.vg = (b.vg + (b.tg - b.gy) * sp * f) * .9 ** f; b.va = (b.va + (b.ta - b.alt) * sp * f) * .9 ** f;
        b.x += b.vx * f * s; b.gy += b.vg * f * s; b.alt = Math.max(0, b.alt + b.va * f * s); b.y = b.gy - b.alt * s; b.t -= f; b.ph += .05 * f;
        if (b.dip && Math.hypot(b.tx - b.x, b.tg - b.gy) < .004 && b.alt < .006) { rings.push({ x: b.tx, y: b.tg, r: 0 }); b.dip = 0; b.t = 0; }
        // 12-20 Jason "impressions on the water": skimming low over water leaves small rings behind it
        if (!b.out && b.alt < .014 && (b.sk = (b.sk ?? R(0, 60)) - f) <= 0) { b.sk = R(45, 90); if (wetAt(b.x, b.gy)) rings.push({ x: b.x, y: b.gy, r: 0, m: 20, v: .28, o: 1 }); }
        const bx = (b.x + Math.sin(b.ph) * .004 * s) * W, by = (b.y + Math.sin(b.ph * 1.7) * .006 * s) * H;   // hover wobble
        ctx.fillStyle = "rgba(20,20,20,.85)";
        ctx.beginPath(); ctx.arc(bx, by, 1.3 * k * s, 0, 7); ctx.fill();
        ctx.strokeStyle = "rgba(230,240,255,.35)"; ctx.lineWidth = .7 * k * Math.max(.6, s);      // flickering wings
        const wg = Math.sin(ts / 18) * 2.2 * k * s;
        ctx.beginPath(); ctx.moveTo(bx - wg, by - 1.5 * k * s); ctx.lineTo(bx + wg, by - 1.5 * k * s); ctx.stroke();
        if (wetAt(b.x, b.gy)) {   // 12-20 reflection under its own water point, as far below as it flies above
          const rx = bx + Math.sin(ts / 260 + b.ph) * 1.2 * k * s, ry = (b.gy + b.alt * s * .9) * H;
          ctx.fillStyle = "rgba(12,16,14,.32)"; ctx.beginPath(); ctx.ellipse(rx, ry, 1.5 * k * s, 1 * k * s, 0, 0, 7); ctx.fill();
          ctx.strokeStyle = "rgba(220,232,250,.12)"; ctx.beginPath(); ctx.moveTo(rx - wg, ry + 1.2 * k * s); ctx.lineTo(rx + wg, ry + 1.2 * k * s); ctx.stroke(); }
      });
      for (let i = rings.length - 1; i >= 0; i--) {       // dip rings grow and fade (flattened = water perspective)
        const r = rings[i]; r.r += (r.v || .35) * k * f;
        const a = 1 - r.r / ((r.m || 22) * k); if (a <= 0) { rings.splice(i, 1); continue; }
        // 12-17: with WebGL the ring is drawn inside the water by living-sky.js (bends the reflection, under the
        // animals and tints); u = radius in picture heights, a = strength. Outlines only without WebGL.
        r.u = r.r / H; r.a = a;
        const glr = stage.classList.contains("gl-video"); if (glr && !r.o) continue;   // 12-20 r.o: a faint outline too (dragonfly skim rings)
        ctx.strokeStyle = `rgba(235,245,255,${a * (glr ? .45 : 1) * (st.time === "night" ? .22 : st.time === "evening" ? .4 : .55)})`; ctx.lineWidth = k;   // dim after dark
        ctx.beginPath(); ctx.ellipse(r.x * W, r.y * H, r.r, r.r * .32, 0, 0, 7); ctx.stroke();
      }
      if (lvl.pollen > .01) {
        const wnd = L.sky ? L.sky.wind : .3, dim = st.time === "night" ? .3 : st.time === "evening" ? .65 : 1;
        for (const [i, m] of motes.entries()) {
          if (i / motes.length > lvl.pollen) continue;
          m.ph += .01 * f; m.x += ((.00012 + wnd * .0011) * m.s + Math.sin(m.ph * 1.3) * .00018) * f; m.y += Math.sin(m.ph) * .00022 * f - .00003 * f;
          if (m.x > 1.02) { m.x = -.02; m.y = R(EXF ? -.2 : .05, .95); } if (m.y < (EXF ? -.24 : .02)) m.y = .95;   // 12-18 up into the sky under the branches
          const x = m.x * W, y = m.y * H, tw = .65 + .35 * Math.sin(m.ph * 3);   // turns in the light, no glow
          if (m.spore) {
            const r = 1.5 * m.s * k; ctx.strokeStyle = `rgba(236,230,212,${(.45 * dim * lvl.pollen).toFixed(3)})`; ctx.lineWidth = .6 * k;
            ctx.beginPath(); for (let a = 0; a < 6; a++) { const t = a * 1.047 + m.ph; ctx.moveTo(x, y); ctx.lineTo(x + Math.cos(t) * r * 1.8, y + Math.sin(t) * r * 1.8); } ctx.stroke();
            ctx.fillStyle = `rgba(240,235,220,${(.7 * dim * lvl.pollen).toFixed(3)})`; ctx.beginPath(); ctx.arc(x, y, r * .45, 0, 7); ctx.fill();
          } else {
            ctx.fillStyle = `rgba(232,${190 + Math.round(20 * tw)},52,${(.8 * tw * dim * lvl.pollen).toFixed(3)})`;
            ctx.beginPath(); ctx.arc(x, y, (.9 + .5 * m.s) * k, 0, 7); ctx.fill();
          }
        }
      }
      // 12-18 shooting stars on clear nights, one every 40-90 s, 0.4-0.9 s, inside the sky band only
      if (st.time === "night" && ["calm", "sun", "breeze", "partly"].includes(wx)) {
        const top = (sc.horizon || .1) * .85;
        if (!meteor && ts > nextMeteor) meteor = { t: 0, d: R(.4, .9), x: R(.08, .92), y: R(.005, top * .45), dx: R(.14, .26) * (shower ? meteorSide : Math.random() < .5 ? -1 : 1), dy: R(.2, .45) * top };
        if (meteor) {
          meteor.t += dt; const u = meteor.t / meteor.d;
          if (u >= 1) { meteor = null; stage._meteor = null; nextMeteor = ts + R(40e3, 90e3) / (shower ? shower[4] : 1); }
          else if (stage.querySelector(".skyx")) {             // 12-18: tall sky: the sky painter draws it, high up and behind the branches
            if (!meteor.sky) Object.assign(meteor, { sky: 1, x: R(.1, .9), y: R(.04, .3), dy: R(.15, .35) });
            stage._meteor = { x: meteor.x, y: meteor.y, dx: meteor.dx, dy: meteor.dy, u };
          } else {
            const at = v => [(meteor.x + meteor.dx * v) * W, (meteor.y + meteor.dy * v) * H], [hx, hy] = at(u), [tx, ty] = at(Math.max(0, u - .35));
            const g = ctx.createLinearGradient(tx, ty, hx, hy), a = Math.sin(u * Math.PI);
            g.addColorStop(0, "rgba(255,255,255,0)"); g.addColorStop(1, `rgba(238,244,255,${(.95 * a).toFixed(3)})`);
            ctx.strokeStyle = g; ctx.lineWidth = 1.5 * k; ctx.lineCap = "round";
            ctx.beginPath(); ctx.moveTo(tx, ty); ctx.lineTo(hx, hy); ctx.stroke();
          }
        }
      }
      if (lvl.flies > .01) for (const q of flies) {
        if (!want.flies) q.vy -= .00003 * f;                  // outro: drift up and away while dimming
        if (q.zip <= 0 && Math.random() < .004 * f) { q.zip = 40; q.vx = R(-.004, .004); q.vy = R(-.0015, .0015); }
        if (q.zip > 0) q.zip -= f; else { q.vx = q.vx * .95 ** f + R(-.0003, .0003) * f; q.vy = q.vy * .95 ** f + R(-.0002, .0002) * f; }
        q.x = (q.x + q.vx * f + 1) % 1; q.y = Math.min(.96, Math.max(want.flies ? (EXF ? -.06 : .1) : -.2 - EXF, q.y + q.vy * f)); q.ph += .04 * f;   // 12-18 from just over the new tree tops down to the near bank
        const near = .6 + 1.1 * Math.max(0, Math.min(1, q.y)), glow = Math.max(0, Math.sin(q.ph)) ** 2, x = q.x * W, y = q.y * H, rr = (3 + glow * 6) * k * near;
        if (glow > .05) {                                     // 12-18 lights the leaves / water around it (additive, wide, faint)
          const lr = 46 * k * near, lg = ctx.createRadialGradient(x, y, 0, x, y, lr); ctx.globalCompositeOperation = "lighter";
          lg.addColorStop(0, `rgba(170,210,90,${(.16 * glow * lvl.flies).toFixed(3)})`); lg.addColorStop(1, "rgba(170,210,90,0)");
          ctx.fillStyle = lg; ctx.beginPath(); ctx.arc(x, y, lr, 0, 7); ctx.fill(); ctx.globalCompositeOperation = "source-over";
        }
        const g = ctx.createRadialGradient(x, y, 0, x, y, rr);
        g.addColorStop(0, `rgba(230,255,140,${(.25 + glow * .7) * lvl.flies})`); g.addColorStop(1, "rgba(200,255,100,0)");
        ctx.fillStyle = g; ctx.beginPath(); ctx.arc(x, y, rr, 0, 7); ctx.fill();
        const yr = mirror(q.x, q.y, .03);                     // 12-18 a dimmer, slightly stretched copy in the water
        if (yr > 0) { const rx = x + Math.sin(ts / 300 + q.ph * 3) * 1.5 * k, ry = yr * H, g2 = ctx.createRadialGradient(rx, ry, 0, rx, ry, rr * 1.1);
          g2.addColorStop(0, `rgba(220,250,140,${((.12 + glow * .4) * lvl.flies).toFixed(3)})`); g2.addColorStop(1, "rgba(200,255,100,0)");
          ctx.fillStyle = g2; ctx.beginPath(); ctx.ellipse(rx, ry, rr * 1.1, rr * 1.5, 0, 0, 7); ctx.fill(); }
      }
      const rn = L.sky ? L.sky.rain : (wx === "rain" ? 1 : 0);     // rain eases with living-sky.js
      if (rn > .03 || drops.some(d => d.on)) {
        // 12-17 Jason "or rain": streaks were 1 px at 38 %; now wider, brighter, slanted by the wind
        // 12-18 hurricane (sky.gale): twice the drops, driven nearly sideways, faster, longer, in gusting sheets
        const wnd = L.sky ? L.sky.wind : .4, gale = L.sky ? L.sky.gale || 0 : 0, sl = .002 + .006 * wnd + .022 * gale, sp = 1 + .5 * gale;
        ctx.strokeStyle = `rgba(215,225,240,${(.55 - .12 * gale) * Math.min(1, rn * 1.4)})`; ctx.lineWidth = (1.5 - .2 * gale) * k;
        ctx.beginPath();                    // one path for all drops (was one stroke per drop)
        const nOn = Math.ceil(drops.length * rn * (.5 + .5 * gale * (.7 + .3 * Math.sin(ts / 1700))));
        drops.forEach((d, i) => {
          if (!d.on) { if (i >= nOn || Math.random() > .08 * f) return; Object.assign(d, { on: true, y: R(-.25, 0) - EXF, x: R(-.05, 1) }); }
          d.y += .026 * d.s * sp * f; d.x += sl * f;
          if (d.y > 1) {                    // landed: a ring; only re-made at the top while it still rains this hard
            if (dips.length && Math.random() < .5) { const p = dips[Math.floor(R(0, dips.length))]; rings.push({ x: p[0], y: p[1], r: 0 }); }
            if (i >= nOn) { d.on = false; return; }
            d.y = R(-.1, 0) - EXF; d.x = R(-.05 - sl * 40, 1);
          }
          const vx = sl * W, vy = .026 * d.s * sp * H, ln = 20 * k * d.s * (1 + .5 * gale) / Math.hypot(vx, vy);   // streak along the drop's own path
          ctx.moveTo(d.x * W, d.y * H); ctx.lineTo(d.x * W - vx * ln, d.y * H - vy * ln);
        });
        ctx.stroke();
      }
      // 12-18 hurricane: torn leaves and twigs tumbling across, fast and low-to-high (only with sky.gale)
      const gale2 = L.sky ? L.sky.gale || 0 : 0;
      if (gale2 > .05 || leaves.some(q => q.on)) {
        const nL = Math.ceil(leaves.length * gale2);
        for (const [i, q] of leaves.entries()) {
          if (!q.on) { if (i >= nL || Math.random() > .03 * f) continue; Object.assign(q, { on: true, x: R(-.15, -.02), y: R(.05, .9) - EXF * R(0, 1), r: R(0, 6.3) }); }
          q.x += (.006 + .01 * gale2) * q.s * f; q.y += (Math.sin(q.r * 1.7) * .004 - .0008) * f; q.r += .25 * q.s * f;
          if (q.x > 1.1) { q.on = false; continue; }
          ctx.save(); ctx.translate(q.x * W, q.y * H); ctx.rotate(q.r); ctx.scale(1, Math.abs(Math.cos(q.r * .7)) + .15);
          ctx.fillStyle = q.c; ctx.beginPath(); ctx.ellipse(0, 0, 5 * k * q.s, 2.2 * k * q.s, 0, 0, 7); ctx.fill(); ctx.restore();
        }
      }
      // 12-18 parts that draw on the fx canvas every frame (living-damage.js, more later): photo y 0 = top, strip y < 0
      for (const fn of L.fxHooks) fn({ ctx, W, H, f, dt, ts, k, EXF, R, gale: gale2, still });
      // spring petals drift with the wind: magnolia = big cream-pink (pond, swamp, countryside), cherry = small pink
      if (sc.blossom && (want.petals || petals.some(q => q.on))) {
        const wnd = L.sky ? L.sky.wind : .3, big = sc.blossom === "magnolia";
        const live = want.petals ? Math.ceil(petals.length * Math.min(1, .35 + wnd) * lvl.petals) : 0;
        for (const [i, q] of petals.entries()) {
          if (!q.on) { if (i >= live || Math.random() > .02 * f) continue; Object.assign(q, { on: true, y: R(-.15, -.02) - EXF, x: R(-.3, .9) }); }
          q.ph += (.03 + wnd * .05) * f; q.y += (.0009 + .0006 * q.s) * (big ? .8 : 1) * f; q.x += ((.0004 + wnd * .004) * q.s + Math.sin(q.ph) * .0008) * f;
          if (q.y > 1.02 || q.x > 1.05) { if (i >= live) { q.on = false; continue; } q.y = R(-.1, 0) - EXF; q.x = R(-.3, .9); }
          const x = q.x * W, y = q.y * H, r = (big ? 5 : 2.6) * q.s * k;
          ctx.save(); ctx.translate(x, y); ctx.rotate(q.ph * .7); ctx.scale(1, .45 + .55 * Math.abs(Math.sin(q.ph)));
          ctx.fillStyle = big ? "rgba(250,226,232,.85)" : "rgba(255,183,205,.9)";
          ctx.beginPath(); ctx.ellipse(0, 0, r, r * .62, 0, 0, 7); ctx.fill();
          if (big) { ctx.fillStyle = "rgba(205,120,160,.45)"; ctx.beginPath(); ctx.ellipse(-r * .35, 0, r * .4, r * .25, 0, 0, 7); ctx.fill(); }
          ctx.restore();
        }
      }
      if (want.snow || flakes.some(q => q.on)) {
        ctx.fillStyle = "rgba(255,255,255,.85)";
        ctx.beginPath();
        const nOn = want.snow ? Math.ceil(flakes.length * lvl.snow) : 0;
        for (const [i, s] of flakes.entries()) {
          if (!s.on) { if (i >= nOn || Math.random() > .03 * f) continue; Object.assign(s, { on: true, y: R(-.1, 0) - EXF, x: R(0, 1) }); }
          s.y += .0016 * s.s * f; s.ph += .02 * f;
          if (s.y > 1) { if (i >= nOn) { s.on = false; continue; } s.y = R(-.05, 0) - EXF; s.x = R(0, 1); }
          const x = (s.x + Math.sin(s.ph) * .006) * W, y = s.y * H, r = 1.6 * s.s * k;
          ctx.moveTo(x + r, y); ctx.arc(x, y, r, 0, 7);
        }
        ctx.fill();
      }
      requestAnimationFrame(frame);
    }

    // ---- state + optional controls ------------------------------------------------------------------------------------
    function sync() {
      if (controls) for (const b of controls.querySelectorAll("fieldset button[data-k]"))
        b.setAttribute("aria-pressed", st[b.dataset.k] === b.dataset.v);
    }
    function set(k, v, user) {              // user = a button press (always applies, picks a new seed set)
      // 12-18 Jason: "stop using the snow edition ... no more holiday stuff" -> a scene with no_winter shows spring
      // in winter; real snow (the weather feed) still shows snow
      const demo = (() => { try { return top.location.search.includes("demo=1"); } catch (e) { return false; } })();   // 12-18 demo video only
      if (k === "season" && v === "winter" && !demo) v = "spring";   // every scene, every viewer (Jason 12-18: "don't give me snow if it's not snowing to anybody")
      if (!user && st[k] === v) return;
      if (k === "season") delete st.realSeason;
      st[k] = v; sync();
      if (k === "season" || k === "weather") setBase();
      if (k === "weather" || k === "season") setWater();
    }
    if (controls) controls.addEventListener("click", e => {
      const b = e.target.closest("button[data-k]"); if (!b) return;
      if (b.dataset.k === "moment") { moment(b.dataset.v); return; }
      set(b.dataset.k, b.dataset.v, true);
    });
    const hr = new Date().getHours();
    st.season ||= "summer"; st.weather ||= "sun";
    if (st.season === "winter") { st.season = "spring"; st.realSeason = "winter"; }   // look only: no petals
    st.time ||= hr < 6 || hr >= 21 ? "night" : hr < 10 ? "morning" : hr < 18 ? "day" : "evening";

    L = { scene: sc, root, stage, controls, engine: ENGINE, calm: calmMotion, set, say, rings, moment, place, pct, vfade: 0, fxHooks: [],
          sky: null, clouds: null, sound: null, tune: o.tune || ENGINE + "tune.json", sounds: o.sounds || sc.sounds || ENGINE + "sounds.json",
          skyLine: o.skyLine || null, soundButton: o.soundButton || null, progress: o.progress || null,
          dpr: o.dpr || null, wxFeed: o.wxFeed || null, minWind: o.minWind || 0 };   // 12-19 relax: breeze floor   // 12-18 /screen: resolution cap + weather from the page
    L.fx = { bugs, flies, drops, petals, flakes, lvl };   // read by the check scripts (intro / outro counts)
    window.living = L;
    // aliases for the check scripts and older pages
    window.gardenScene = sc; window.gardenSet = (k, v) => set(k, v); window.gardenMoment = moment;
    sync(); setBase(); setWater();
    if (!calmMotion) { requestAnimationFrame(frame); momentLoop(); }
    for (const n of Object.keys(parts)) run(n);
    dispatchEvent(new Event("living:ready")); dispatchEvent(new Event("garden:ready"));
    // 12-18 a scene with library sprites (scene.layers) loads its own part: no page has to list it
    const want = [...new Set([...(o.parts || []), ...(sc.layers ? ["layers"] : [])])];
    await Promise.all(want.map(p => loadScript(ENGINE + "living-" + p + ".js")));
    return L;
  }

  // auto mount: <script src="living/living.js" data-mount="body" data-manifest="manifest.json" ...>
  if (me && me.dataset.mount) {
    const d = me.dataset, q = new URLSearchParams(location.search), id = x => x && document.getElementById(x);
    const go = () => mount(document.querySelector(d.mount), {
      manifest: d.manifest, scene: q.get("scene") || d.scene, controls: document.querySelector(d.controls || "header"),
      now: id(d.now || "now"), skyLine: id(d.sky || "sky"), soundButton: id(d.sound || "sound"),
      progress: d.progress, tune: d.tune, sounds: d.sounds, parts: d.parts ? d.parts.split(",") : [] }).then(L2 => {
      const nm = document.getElementById("scene-name");      // preview page: caption + current scene link
      if (nm) nm.textContent = L2.scene.id.replace(/-/g, " ").replace(/^./, c => c.toUpperCase());
      for (const a of document.querySelectorAll("a.scn")) if (a.search === "?scene=" + L2.scene.id) a.setAttribute("aria-current", "page");
    });
    if (document.readyState === "loading") addEventListener("DOMContentLoaded", go, { once: true }); else go();
  }
})();
