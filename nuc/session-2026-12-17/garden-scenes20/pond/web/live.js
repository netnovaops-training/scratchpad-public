/* live.js - Garden Live preview player (12-17).
   Reads manifest.json (built by garden_live_index.py) and runs one scene:
   - weather picks the pond variant (sun->sparkle, partly->clouds, cloudy->calm, rain->rain, wind->wind, breeze->breeze);
     each variant has 1+ seed sets, a random one is chosen each switch (variety);
   - winter swaps the base for the painted snow still and plays no water video (Jason: winter = still);
   - the fx canvas draws bugs that dip and leave a ring on open water (calm/sparkle/breeze, daytime), fireflies
     (evening/night, dry weather), rain streaks and snow flakes;
   - every 30-90 s a moment fades in (frogs, turtle, turning ivy ...); the alligator always comes last in a round.
   Controls set data-season / data-time / data-weather on <body>; live.css does the colour. Reduced motion: no
   videos autoplay and the canvas stays empty.
   Outcome: written 2026-12-17; checked with Playwright (every switch, no console errors) before Jason saw it. */
(async () => {
  const man = await (await fetch("manifest.json", { cache: "no-cache" })).json();
  // 12-17: ?scene=meadow picks a scene (ivy pond = the first, with the clips; meadow = wide sky for moon / clouds)
  const want = new URLSearchParams(location.search).get("scene");
  const sc = man.scenes.find(x => x.id === want) || man.scenes[0];
  const body = document.body, stage = document.querySelector(".stage");
  const still = stage.querySelector(".base"), fx = stage.querySelector(".fx");
  const calmMotion = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const pct = (v, of) => (v / of * 100) + "%";
  const place = (el, c) => Object.assign(el.style, {
    left: pct(c.x, sc.w), top: pct(c.y, sc.h), width: pct(c.w, sc.w), height: pct(c.h, sc.h) });
  stage.style.setProperty("--foliage", `url("${sc.foliage}")`);
  const VAR = { sun: "sparkle", partly: "clouds", cloudy: "calm", rain: "rain", wind: "wind", breeze: "breeze", calm: "calm" };

  function mkVideo(c, cls, loop) {
    const v = document.createElement("video");
    Object.assign(v, { muted: true, playsInline: true, loop, preload: "auto", className: cls, src: c.src });
    v.setAttribute("muted", ""); v.setAttribute("playsinline", "");
    place(v, c);
    return v;
  }

  // ---- water patches -------------------------------------------------------------------------------------------
  let patches = [];
  function setWater() {
    patches.forEach(p => p.remove()); patches = [];
    if (body.dataset.season === "winter" || body.dataset.weather === "snow") return;
    const sets = sc.variants[VAR[body.dataset.weather] || "calm"] || sc.variants.calm || [];
    if (!sets.length) return;
    const set = sets[Math.floor(Math.random() * sets.length)];
    for (const c of set) {
      const v = mkVideo(c, "patch", true);
      still.after(v); patches.push(v);
      if (!calmMotion) v.play().catch(() => {});
    }
  }
  function setBase() {
    still.src = (body.dataset.season === "winter" && sc.winter) ? sc.winter : sc.base;
  }

  // ---- moments (frogs, turtle, ivy turn ... alligator last) ------------------------------------------------------
  const layers = {};
  for (const m of sc.moments) {
    const el = m.layer ? Object.assign(document.createElement("img"), { src: m.layer, alt: "", className: "moment" }) : null;
    if (el) { Object.assign(el.style, { inset: 0, width: "100%", height: "100%" }); stage.querySelector(".season").before(el); }
    layers[m.id] = el;
  }
  let round = [];
  const wait = ms => new Promise(r => setTimeout(r, ms));
  async function playMoment(m) {
    if (body.dataset.season === "winter") return;
    const el = layers[m.id];
    // 12-17 alligator: the painted layer rises out of the water (CSS .rise), bobs, sinks; long ripples spread from it
    let ringT = null;
    if (el && m.rise) {
      el.classList.add("rise");
      const [rx, ry] = m.ring || [sc.w / 2, sc.h / 2];
      const ring = () => rings.push({ x: rx / sc.w, y: ry / sc.h, r: 0, m: 95, v: .55 });
      ring(); ringT = setInterval(ring, 1400);
    }
    if (el) { el.classList.add("on"); await wait(m.rise ? 3200 : 2500); }
    for (const c of m.clips || []) {
      const v = mkVideo(c, "moment", false);
      stage.querySelector(".season").before(v);
      await new Promise(r => { v.onended = r; v.onerror = r; v.play().then(() => v.classList.add("on"), r); });
      v.classList.remove("on"); await wait(1500); v.remove();
    }
    if (el) { await wait(m.hold || 3000); el.classList.remove("on"); }
    if (ringT) { await wait(1800); clearInterval(ringT); }      // last ripples keep spreading and fade on their own
    document.getElementById("now").textContent = "";
  }
  async function momentLoop() {
    for (;;) {
      await wait(30000 + Math.random() * 60000);
      if (!round.length) {
        const mid = sc.moments.filter(m => !m.last).sort(() => Math.random() - .5);
        round = mid.concat(sc.moments.filter(m => m.last));
      }
      const m = round.shift();
      if (m) { document.getElementById("now").textContent = "Now: " + m.label; await playMoment(m); }
    }
  }
  window.gardenMoment = id => { const m = sc.moments.find(x => x.id === id); if (m) playMoment(m); };

  // ---- fx canvas: bugs, fireflies, rain, snow -----------------------------------------------------------------------
  const ctx = fx.getContext("2d");
  let W = 0, H = 0;
  const fit = () => { W = fx.width = fx.clientWidth * devicePixelRatio; H = fx.height = fx.clientHeight * devicePixelRatio; };
  new ResizeObserver(fit).observe(fx); fit();
  const R = (a, b) => a + Math.random() * (b - a);
  const dips = sc.dips.map(([x, y]) => [x / 100, y / 100]);
  const bugs = Array.from({ length: 7 }, () => ({ x: R(.2, .9), y: R(.2, .5), tx: 0, ty: 0, t: 0, dip: 0 }));
  const flies = Array.from({ length: 26 }, () => ({ x: R(0, 1), y: R(.15, .8), vx: 0, vy: 0, ph: R(0, 6.3), zip: 0 }));
  const drops = Array.from({ length: 160 }, () => ({ x: R(0, 1), y: R(0, 1), s: R(.8, 1.4) }));
  const flakes = Array.from({ length: 140 }, () => ({ x: R(0, 1), y: R(0, 1), s: R(.4, 1.2), ph: R(0, 6.3) }));
  const rings = [];
  const petals = Array.from({ length: 70 }, () => ({ x: R(-.2, 1), y: R(0, 1), s: R(.6, 1.3), ph: R(0, 6.3) }));
  const day = () => !["night"].includes(body.dataset.time);
  const dry = () => !["rain", "snow"].includes(body.dataset.weather) && body.dataset.season !== "winter";

  function frame(ts) {
    ctx.clearRect(0, 0, W, H);
    const k = devicePixelRatio, wx = body.dataset.weather;
    if (dry() && day() && ["calm", "sun", "breeze", "partly"].includes(wx)) for (const b of bugs) {
      if (b.t <= 0) {                                       // new target: mostly a hover spot, sometimes a dip point
        if (Math.random() < .45 && dips.length) { [b.tx, b.ty] = dips[Math.floor(R(0, dips.length))]; b.dip = 1; }
        else { b.tx = R(.15, .95); b.ty = R(.18, .55); b.dip = 0; }
        b.t = R(40, 120);
      }
      b.x += (b.tx - b.x) * .045 + R(-.002, .002); b.y += (b.ty - b.y) * .045 + R(-.002, .002); b.t--;
      if (b.dip && Math.hypot(b.tx - b.x, b.ty - b.y) < .004) { rings.push({ x: b.tx, y: b.ty, r: 0 }); b.dip = 0; b.t = 0; }
      ctx.fillStyle = "rgba(20,20,20,.85)";
      ctx.beginPath(); ctx.arc(b.x * W, b.y * H, 1.3 * k, 0, 7); ctx.fill();
      ctx.strokeStyle = "rgba(230,240,255,.35)"; ctx.lineWidth = .7 * k;        // flickering wings
      const f = Math.sin(ts / 18) * 2.2 * k;
      ctx.beginPath(); ctx.moveTo(b.x * W - f, b.y * H - 1.5 * k); ctx.lineTo(b.x * W + f, b.y * H - 1.5 * k); ctx.stroke();
    }
    for (let i = rings.length - 1; i >= 0; i--) {         // dip rings: grow and fade (flattened = water perspective)
      const r = rings[i]; r.r += (r.v || .35) * k;            // r.m / r.v: long slow ripples (alligator)
      const a = 1 - r.r / ((r.m || 22) * k); if (a <= 0) { rings.splice(i, 1); continue; }
      ctx.strokeStyle = `rgba(235,245,255,${a * .55})`; ctx.lineWidth = k;
      ctx.beginPath(); ctx.ellipse(r.x * W, r.y * H, r.r, r.r * .32, 0, 0, 7); ctx.stroke();
    }
    if (dry() && ["evening", "night"].includes(body.dataset.time)) for (const f of flies) {
      if (f.zip <= 0 && Math.random() < .004) { f.zip = 40; f.vx = R(-.006, .006); f.vy = R(-.002, .002); }
      if (f.zip > 0) f.zip--; else { f.vx = f.vx * .95 + R(-.0004, .0004); f.vy = f.vy * .95 + R(-.0003, .0003); }
      f.x = (f.x + f.vx + 1) % 1; f.y = Math.min(.85, Math.max(.1, f.y + f.vy)); f.ph += .05;
      const glow = Math.max(0, Math.sin(f.ph)) ** 2, x = f.x * W, y = f.y * H, rr = (3 + glow * 6) * k;
      const g = ctx.createRadialGradient(x, y, 0, x, y, rr);
      g.addColorStop(0, `rgba(230,255,140,${.25 + glow * .7})`); g.addColorStop(1, "rgba(200,255,100,0)");
      ctx.fillStyle = g; ctx.beginPath(); ctx.arc(x, y, rr, 0, 7); ctx.fill();
    }
    // 12-17 rain eases in and out with sky.js (gardenSky.rain 0..1) instead of switching on/off with the button
    const rn = window.gardenSky ? window.gardenSky.rain : (wx === "rain" ? 1 : 0);
    if (rn > .03) {
      ctx.strokeStyle = `rgba(210,220,235,${.38 * Math.min(1, rn * 1.4)})`; ctx.lineWidth = k;
      for (const d of drops.slice(0, Math.ceil(drops.length * rn))) {
        d.y += .022 * d.s; d.x += .002;
        if (d.y > 1) { d.y = 0; d.x = R(-.05, 1); if (dips.length && Math.random() < .5) { const p = dips[Math.floor(R(0, dips.length))]; rings.push({ x: p[0], y: p[1], r: 0 }); } }
        ctx.beginPath(); ctx.moveTo(d.x * W, d.y * H); ctx.lineTo((d.x - .003) * W, d.y * H - 14 * k * d.s); ctx.stroke();
      }
    }
    // 12-17 Jason "magnolia or cherry blossoms hailing down in the spring": petals drift down and sideways with the
    // wind (gardenSky.wind), flutter and turn; more on gusty days. magnolia = big cream-pink cupped petals (pond,
    // swamp, countryside), cherry = small pink ones (cities, fields). scene.json "blossom" picks; none = no petals.
    if (body.dataset.season === "spring" && sc.blossom && !["rain", "snow"].includes(wx)) {
      const wnd = window.gardenSky ? window.gardenSky.wind : .3, big = sc.blossom === "magnolia";
      const live = Math.ceil(petals.length * Math.min(1, .35 + wnd));
      for (const q of petals.slice(0, live)) {
        q.ph += .03 + wnd * .05; q.y += (.0009 + .0006 * q.s) * (big ? .8 : 1); q.x += (.0004 + wnd * .004) * q.s + Math.sin(q.ph) * .0008;
        if (q.y > 1.02 || q.x > 1.05) { q.y = R(-.1, 0); q.x = R(-.3, .9); }
        const x = q.x * W, y = q.y * H, r = (big ? 5 : 2.6) * q.s * k;
        ctx.save(); ctx.translate(x, y); ctx.rotate(q.ph * .7); ctx.scale(1, .45 + .55 * Math.abs(Math.sin(q.ph)));
        ctx.fillStyle = big ? `rgba(250,226,232,${.85})` : `rgba(255,183,205,${.9})`;
        ctx.beginPath(); ctx.ellipse(0, 0, r, r * .62, 0, 0, 7); ctx.fill();
        if (big) { ctx.fillStyle = "rgba(205,120,160,.45)"; ctx.beginPath(); ctx.ellipse(-r * .35, 0, r * .4, r * .25, 0, 0, 7); ctx.fill(); }
        ctx.restore();
      }
    }
    if (wx === "snow" || body.dataset.season === "winter") {
      ctx.fillStyle = "rgba(255,255,255,.85)";
      for (const s of flakes) {
        s.y += .0016 * s.s; s.ph += .02; if (s.y > 1) { s.y = 0; s.x = R(0, 1); }
        ctx.beginPath(); ctx.arc((s.x + Math.sin(s.ph) * .006) * W, s.y * H, 1.6 * s.s * k, 0, 7); ctx.fill();
      }
    }
    requestAnimationFrame(frame);
  }

  // ---- controls -----------------------------------------------------------------------------------------------------
  function sync() {
    for (const b of document.querySelectorAll("fieldset button[data-k]"))
      b.setAttribute("aria-pressed", body.dataset[b.dataset.k] === b.dataset.v);
  }
  document.querySelector("header").addEventListener("click", e => {
    const b = e.target.closest("button[data-k]"); if (!b) return;
    if (b.dataset.k === "moment") { window.gardenMoment(b.dataset.v); return; }
    body.dataset[b.dataset.k] = b.dataset.v; sync();
    if (b.dataset.k === "season") setBase();
    if (b.dataset.k === "weather" || b.dataset.k === "season") setWater();   // new random seed set each switch
  });
  const hr = new Date().getHours();
  body.dataset.time ||= hr < 6 || hr >= 21 ? "night" : hr < 10 ? "morning" : hr < 18 ? "day" : "evening";
  // 12-17 Jason "send the progress ... a progress and a completed and a placeholder": progress.json (watch_pond.sh,
  // rewritten after every clip) lists each planned clip as done / making / queued / retry; done ones play on tap.
  // 12-17 Jason "the background and map of each part and the number ... progress and play button": the map is the
  // scene picture with each part boxed + lettered (data only from progress.json: base, w, h, parts), so every new
  // background works the same way. Tap a done part (or Play on its card) = its clip plays in place on the picture.
  const LBL = { done: "Done", making: "Making now", queued: "Queued", retry: "Retry queued" };
  const RANK = { making: 3, done: 2, retry: 1, queued: 0 };
  function mapPlace(el, box, p) {
    Object.assign(el.style, { left: pct(box[0], p.w), top: pct(box[1], p.h), width: pct(box[2], p.w), height: pct(box[3], p.h) });
  }
  function playOnMap(it, p) {
    const map = document.getElementById("pmap"); map.querySelector("video.inplace")?.remove();
    const v = document.createElement("video"); v.className = "inplace";
    Object.assign(v, { src: it.src, muted: true, playsInline: true, loop: true, autoplay: true });
    mapPlace(v, it.box, p); map.append(v); v.play().catch(() => {});
    map.scrollIntoView({ behavior: calmMotion ? "auto" : "smooth", block: "nearest" });
    document.getElementById("pnow").textContent = `Playing ${it.part}: ${it.label}`;
  }
  function stepBar(step) {
    const [a, b] = step.split("/").map(Number), bar = document.createElement("div");
    bar.className = "bar"; bar.setAttribute("role", "progressbar");
    bar.setAttribute("aria-valuemin", 0); bar.setAttribute("aria-valuemax", b); bar.setAttribute("aria-valuenow", a);
    bar.setAttribute("aria-label", `step ${a} of ${b}`);
    const fill = document.createElement("i"); fill.style.width = pct(a, b); bar.append(fill);
    return bar;
  }
  function drawMap(p) {
    const map = document.getElementById("pmap"); if (!map || !p.parts) return;
    let img = map.querySelector("img");
    if (!img) { img = document.createElement("img"); img.alt = "Map of the pond parts being animated"; map.append(img); }
    if (img.getAttribute("src") !== p.base) img.src = p.base;
    map.querySelectorAll(".pb").forEach(e => e.remove());
    for (const [L, part] of Object.entries(p.parts)) {
      const mine = p.items.filter(i => i.part === L);
      const st = mine.reduce((s, i) => RANK[i.status] > RANK[s] ? i.status : s, "queued");
      const done = mine.filter(i => i.status === "done").length;
      const b = document.createElement("button"); b.className = "pb " + st; b.type = "button";
      mapPlace(b, part.box, p);
      b.innerHTML = "<span></span>"; b.firstChild.textContent = `${L} ${done}/${mine.length}`;
      b.title = `${part.name}: ${done} of ${mine.length} done`; b.setAttribute("aria-label", b.title);
      const first = mine.find(i => i.src);
      b.disabled = !first; if (first) b.onclick = () => playOnMap(first, p);
      map.append(b);
    }
  }
  async function progress() {
    let p = null;
    try { const r = await fetch("progress.json", { cache: "no-cache" }); if (r.ok) p = await r.json(); } catch (e) { /* none yet */ }
    if (!p) return;
    document.getElementById("prog").textContent = `Pond videos: ${p.done} of ${p.expect} ready (updated ${p.at}).`;
    drawMap(p);
    const box = document.getElementById("plist"); box.textContent = "";
    p.items.forEach((it, n) => {
      const li = document.createElement("li"); li.className = "pc " + it.status;
      const media = document.createElement("div"); media.className = "pm";
      if (it.src) {
        const v = document.createElement("video");
        Object.assign(v, { src: it.src, muted: true, playsInline: true, loop: true, preload: "metadata", controls: true });
        media.append(v);
      } else media.textContent = it.status === "making" ? "⏳" : "…";
      const cap = document.createElement("p");
      const tag = document.createElement("span"); tag.className = "tag"; tag.textContent = `#${n + 1}` + (it.part ? ` · ${it.part}` : "");
      const b = document.createElement("b"); b.textContent = LBL[it.status] || it.status;
      cap.append(tag, " ", b, document.createElement("br"), it.label);
      if (it.status === "making" && it.step) {
        const [a, t] = it.step.split("/"); cap.append(stepBar(it.step), `step ${a} of ${t}`);
      }
      if (it.src && it.box) {
        const pl = document.createElement("button"); pl.type = "button"; pl.className = "play";
        pl.textContent = "▶ Play on map"; pl.onclick = () => playOnMap(it, p); cap.append(document.createElement("br"), pl);
      }
      li.append(media, cap); box.append(li);
    });
  }
  // 12-17 sky.js (live weather, fast-forward) switches weather and time through these, same as a button press
  window.gardenSet = (k, v) => {
    if (body.dataset[k] === v) return;
    body.dataset[k] = v; sync();
    if (k === "weather") setWater();
  };
  window.gardenScene = sc; dispatchEvent(new Event("garden:ready"));
  progress(); setInterval(progress, 60000);   // auto update every minute
  sync(); setBase(); setWater();
  if (!calmMotion) { requestAnimationFrame(frame); momentLoop(); }
})();
