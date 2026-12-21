/* living-sky.js - Living Scenes sky + light (was garden-live/sky.js) (12-17, Jason: "windy and make its own reflections ... any moon or sun ... a TOD
   or night and moon phase reflect off any water ... effects last in the next and fade ... wet land after a rain and
   stay after 20 mins of rain ... blend together like real weather" + "plants sway in the wind in heavy sway days").

   What it does (no extra video, no GPU job: the phone draws it):
   - .glb canvas (under the CSS tints) redraws the still with plants swaying (strong on windy days, a faint rustle
     otherwise), water rippling outside the video tiles, and wet ground: darker earth plus puddles that mirror the
     sky. Inside the video tiles the water is left see-through so the VACE clip shows.
   - .gll canvas (screen-blended above the tints) adds light: a sun glitter path on the water and puddles when the sun
     is up and the sky is clear, warm when the sun is low; at night a moon reflection in the moon's real phase.
   - Weather never switches hard: wind, cloud and rain ease toward their target (1.5 / 4 / 0.75 min), and "wetness"
     builds while it rains (full after 20 min) then dries over ~25-45 min (faster in sun). Saved in localStorage, so a
     reload keeps the wet ground.
   - Live weather (default): the same /home/wx feed and saved place as /home, every 10 min; real sun, moon and phase
     for that place and time (math from SunCalc, BSD-2-Clause, (c) Vladimir Agafonkin). Pressing a Time or Weather
     button pins that choice (Live off). "Fast-forward a rain day" plays ~75 weather minutes in ~75 seconds.
   Camera heading is unknown, so the picture is treated as facing south: east = left, west = right; a sun or moon
   behind the viewer gives no glint. Reduced motion: drawn still (no sway, no ripples), redrawn every few seconds.
   Outcome: written 2026-12-17; see sky_check.py for the Playwright check. */
Living.part("sky", LV => {
  const OFF = (window.Living && window.Living.off) || new Set();   // 12-20 switches (?off=)
  const sc = LV.scene, body = LV.root, stage = LV.stage;
  const glb = stage && stage.querySelector(".glb"), gll = stage && stage.querySelector(".gll");
  const still = stage && stage.querySelector(".base"), out = LV.skyLine;
  if (!sc || !glb || !gll) return;
  // 12-20 perf: element sizes from a ResizeObserver cache instead of clientWidth/clientHeight each frame (forced layout)
  const SZC = new WeakMap(), SZO = new ResizeObserver(es => { for (const e of es) SZC.set(e.target, [e.target.clientWidth, e.target.clientHeight]); });
  const SZ = el => { let s = SZC.get(el); if (!s) { s = [el.clientWidth, el.clientHeight]; SZC.set(el, s); SZO.observe(el); } return s; };
  const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;

  // ---- sun and moon (SunCalc formulas, trimmed) ---------------------------------------------------------------------
  const rad = Math.PI / 180, e = rad * 23.4397;
  const days = d => d / 864e5 - 0.5 + 2440588 - 2451545;
  const ra = (l, b) => Math.atan2(Math.sin(l) * Math.cos(e) - Math.tan(b) * Math.sin(e), Math.cos(l));
  const dec = (l, b) => Math.asin(Math.sin(b) * Math.cos(e) + Math.cos(b) * Math.sin(e) * Math.sin(l));
  function sunC(d) {
    const M = rad * (357.5291 + 0.98560028 * d);
    const L = M + rad * (1.9148 * Math.sin(M) + 0.02 * Math.sin(2 * M) + 0.0003 * Math.sin(3 * M)) + rad * 102.9372 + Math.PI;
    return { dec: dec(L, 0), ra: ra(L, 0) };
  }
  function moonC(d) {
    const L = rad * (218.316 + 13.176396 * d), M = rad * (134.963 + 13.064993 * d), F = rad * (93.272 + 13.229350 * d);
    const l = L + rad * 6.289 * Math.sin(M), b = rad * 5.128 * Math.sin(F);
    return { ra: ra(l, b), dec: dec(l, b), dist: 385001 - 20905 * Math.cos(M) };
  }
  function pos(c, d, lat, lng) {            // azimuth from south (west +), altitude, radians
    const H = rad * (280.16 + 360.9856235 * d) - rad * -lng - c.ra, phi = rad * lat;
    return { az: Math.atan2(Math.sin(H), Math.cos(H) * Math.sin(phi) - Math.tan(c.dec) * Math.cos(phi)),
             alt: Math.asin(Math.sin(phi) * Math.sin(c.dec) + Math.cos(phi) * Math.cos(c.dec) * Math.cos(H)) };
  }
  function moonPhase(d) {                   // fraction lit 0..1, waxing true/false
    const s = sunC(d), m = moonC(d), sd = 149598000;
    const phi = Math.acos(Math.sin(s.dec) * Math.sin(m.dec) + Math.cos(s.dec) * Math.cos(m.dec) * Math.cos(s.ra - m.ra));
    const inc = Math.atan2(sd * Math.sin(phi), m.dist - sd * Math.cos(phi));
    const ang = Math.atan2(Math.cos(s.dec) * Math.sin(s.ra - m.ra),
      Math.sin(s.dec) * Math.cos(m.dec) - Math.cos(s.dec) * Math.sin(m.dec) * Math.cos(s.ra - m.ra));
    return { f: (1 + Math.cos(inc)) / 2, waxing: ang < 0 };
  }
  const PHASE = f => f < .04 ? "new" : f < .35 ? "crescent" : f < .65 ? "half" : f < .96 ? "gibbous" : "full";

  // ---- weather state: targets, eased current values, wetness ------------------------------------------------------
  const TGT = {                             // button / feed word -> wind, cloud, rain targets (0..1)
    sun: [.15, .08, 0], partly: [.25, .45, 0], cloudy: [.25, .85, 0], calm: [.03, .3, 0],
    breeze: [.45, .3, 0], wind: [.85, .45, 0], rain: [.4, .92, 1], snow: [.2, .8, 0] };
  const TAU = { wind: 90, cloud: 240, rain: 45 };               // seconds to get ~63 % of the way
  const KEY = "garden-sky";
  const sky = { wind: .15, cloud: .1, rain: 0, wet: 0, tw: .15, tc: .1, tr: 0, live: true, ff: null, speed: 1,
                hour: null, lat: 42.9, lng: -73.8, mph: null, sunUp: 0 };
  try {
    const s = JSON.parse(localStorage.getItem(KEY) || "null");
    if (s) {                                // dry the saved wetness for the time the page was closed
      const gone = (Date.now() - s.at) / 1000;
      Object.assign(sky, { wind: s.wind, cloud: s.cloud, wet: Math.max(0, s.wet - gone / (35 * 60)) });
    }
  } catch (e) { /* private window */ }
  const save = () => { try { localStorage.setItem(KEY, JSON.stringify({ wind: sky.wind, cloud: sky.cloud, wet: sky.wet, at: Date.now() })); } catch (e) { /* */ } };
  function target(word, mph) {
    const t = TGT[word] || TGT.calm;
    sky.tg = mph != null ? Math.max(0, Math.min(1, (mph - 30) / 40)) : 0;   // 12-18 hurricane: 30-70 mph above "full wind" (rain sheets, flying leaves)
    if (sky.gale == null) sky.gale = sky.tg;   // 12-18 notice ticket: gale now eases like wind (was set at once)
    sky.tw = Math.max(LV.minWind || 0, mph != null ? Math.min(1, mph / 25) : t[0]);   // 12-19 relax: breeze floor sky.tc = t[1]; sky.tr = t[2];
    sky.from = { wind: sky.wind, cloud: sky.cloud, rain: sky.rain, gale: sky.gale };
  }
  // 12-18: how far the scene has come from the last change to its new weather, 0..1 (1 = nothing left to change)
  sky.settle = () => { let p = 1; const T = { wind: sky.tw, cloud: sky.tc, rain: sky.tr, gale: sky.tg };
    for (const k in T) { const f = sky.from && sky.from[k]; if (f == null || Math.abs(T[k] - f) < .03) continue;
      p = Math.min(p, 1 - Math.abs(T[k] - sky[k]) / Math.abs(T[k] - f)); }
    return Math.max(0, p); };
  sky.setWeather = (icon, mph, quick) => { sky.live = false; sky.mph = mph; sky.src = icon; const wd = word(icon, mph || 0);
    target(wd, mph); LV.set("weather", wd); sky.quick = quick || 40; };
  target(body.dataset.weather || "sun");
  LV.sky = sky; window.gardenSky = sky;

  // 12-17 fluid pass: the shown hour eases toward the pinned hour (Time button) or the real clock over ~3 s, so
  // the sun, sky colour, sunburst and moon glide instead of jumping. Shortest way round the clock (night -> morning).
  const realHour = () => { const d = new Date(); return d.getHours() + d.getMinutes() / 60 + d.getSeconds() / 3600; };
  sky.hourV = realHour();
  // fluid_check 12-17: an exponential ease raced through dusk (54 % of the change in one 0.4 s step); now a fixed
  // 4 s ease-in-out glide whenever the target hour moves (live clock drift is followed directly).
  let hT = null, lastT = null;
  function easeHour(dt) {
    const t = sky.hour != null ? sky.hour : realHour(), wrap = x => ((x + 36) % 24) - 12;
    if (lastT == null || Math.abs(wrap(t - lastT)) > .02) hT = { from: sky.hourV, d: wrap(t - sky.hourV), k: 0 };
    lastT = t;
    if (!hT) { sky.hourV = t; return; }
    const dusk = sky.sunDeg != null && sky.sunDeg > -14 && sky.sunDeg < 6 ? .33 : 1;   // linger in twilight
    hT.k = Math.min(1, hT.k + dt * dusk / (calm ? .01 : 4));
    const e = hT.k * hT.k * (3 - 2 * hT.k);
    sky.hourV = (hT.from + hT.d * e + 24) % 24;
    if (hT.k >= 1) hT = null;
  }
  function now() {
    const d = new Date(); d.setHours(0, 0, 0, 0); d.setTime(d.valueOf() + sky.hourV * 3600000);
    return d;
  }
  function step(dt) {                       // dt in weather seconds
    // 12-17 Jason "the breeze does nothing ... or rain": a button press used the slow live easing (1.5-4 min), so
    // nothing showed for a minute. A press now eases in ~5 s for the next 30 s; the live feed stays slow.
    const q = sky.quick > 0; if (q) sky.quick -= dt;
    const ease = (k, t, tau) => { sky[k] += (t - sky[k]) * (1 - Math.exp(-dt / (q ? 5 : tau))); };
    ease("wind", sky.tw, TAU.wind); ease("cloud", sky.tc, TAU.cloud); ease("rain", sky.tr, TAU.rain); ease("gale", sky.tg, TAU.wind);
    if (sky.rain > .1) sky.wet = Math.min(1, sky.wet + dt / (20 * 60) * sky.rain);
    else sky.wet = Math.max(0, sky.wet - dt / (45 * 60) * (1 + .8 * sky.sunUp));   // ~45 min shade, ~25 min sun
  }

  // ---- live feed: the /home weather (same saved place) ------------------------------------------------------------
  function word(icon, mph, rainPct) {
    const i = String(icon || "").toLowerCase();
    if (/snow|sleet|flurr/.test(i)) return "snow";
    if (/rain|shower|drizzle|storm|thunder/.test(i)) return "rain";
    if (mph >= 18) return "wind";
    if (/overcast|cloudy|fog|mist/.test(i) && !/partly|mostly ?sunny/.test(i)) return "cloudy";
    if (/partly|mostly ?sunny|few|scattered/.test(i)) return "partly";
    if (mph >= 10) return "breeze";
    return /clear|sun/.test(i) ? "sun" : "calm";
  }
  async function feed() {
    if (!sky.live || sky.ff) return;
    // 12-18 /screen (gallery host, no /home/wx): the page hands over {icon, mph, lat, lng} from its own weather
    if (LV.wxFeed) { const w = LV.wxFeed(); if (!w) return;
      if (isFinite(w.lat) && isFinite(w.lng)) { sky.lat = w.lat; sky.lng = w.lng; }
      sky.mph = w.mph ?? null; sky.src = w.icon; const wd = word(w.icon, w.mph || 0); target(wd, w.mph); LV.set("weather", wd); return; }
    let at = null; try { at = localStorage.getItem("home-wx-at"); } catch (e) { /* */ }
    if (at) { const [a, b] = at.split(",").map(Number); if (isFinite(a) && isFinite(b)) { sky.lat = a; sky.lng = b; } }
    try {
      const r = await fetch(at ? `/home/wx?at=${encodeURIComponent(at)}` : "/home/wx",
        { cache: "no-store", credentials: "same-origin", headers: { "X-Home": "1" } });
      if (!r.ok) return;
      const w = await r.json(); if (!w || typeof w.temp !== "number") return;
      const mph = typeof w.wind === "number" ? (w.wind_unit === "km/h" ? w.wind / 1.609 : w.wind) : null;
      sky.mph = mph; sky.src = w.icon;
      const wd = word(w.icon, mph || 0, w.rain);
      target(wd, mph); LV.set("weather", wd);
    } catch (e) { /* offline or signed out: keep the current weather */ }
  }

  // ---- fast-forward: a rain day in about 75 seconds (x60) -----------------------------------------------------------
  const DAY = [[0, "sun"], [4, "partly"], [8, "cloudy"], [11, "rain"], [35, "partly"], [40, "sun"], [75, null]];
  function fastForward() {
    sky.ff = { t: 0, i: 0 }; sky.speed = 60; sky.live = false; sky.wet = 0; press();
  }
  function ffTick(dt) {
    const f = sky.ff; if (!f) return; f.t += dt / 60;           // weather minutes
    while (f.i < DAY.length && f.t >= DAY[f.i][0]) {
      const w = DAY[f.i][1]; f.i++;
      if (!w) { sky.ff = null; sky.speed = 1; press(); return; }
      target(w); LV.set("weather", w);
    }
  }

  // ---- buttons ------------------------------------------------------------------------------------------------------
  const HOUR = { morning: 8, day: 13, evening: 18.6, night: 22.5 };
  // Morning / Evening follow the real sun (12-17: fixed 18:36 was full dark in December): the hour when the sun stands
  // 3 deg above the horizon, rising or setting, today at this place, so the sun burst shows.
  function hourFor(t) {
    if (t !== "morning" && t !== "evening") return HOUR[t];
    const d = new Date(); let best = HOUR[t];
    for (let h = 0; h < 24; h += 1 / 30) {
      d.setHours(Math.floor(h), Math.round((h % 1) * 60), 0, 0);
      const day = days(d.valueOf()), a = pos(sunC(day), day, sky.lat, sky.lng).alt / rad;
      if (a > 3) { if (t === "morning") return h; best = h; }
    }
    return best;
  }
  sky.pinTime = t => { if (!(t in HOUR)) return; sky.hour = hourFor(t); LV.set("time", t); };   // 12-18 /screen pin
  function press() {
    if (LV.controls) for (const b of LV.controls.querySelectorAll("button[data-sky]"))
      b.setAttribute("aria-pressed", b.dataset.sky === "live" ? sky.live : !!sky.ff);
  }
  if (LV.controls) LV.controls.addEventListener("click", e => {
    const b = e.target.closest("button"); if (!b) return;
    if (b.dataset.sky === "live") { sky.live = !sky.live; sky.ff = null; sky.speed = 1; if (sky.live) { sky.hour = null; feed(); } press(); return; }
    if (b.dataset.sky === "ff") { fastForward(); return; }
    if (b.dataset.k === "weather") { sky.live = false; sky.ff = null; sky.speed = 1; target(b.dataset.v); sky.quick = 30; press(); }
    if (b.dataset.k === "time") { sky.live = false; sky.hour = hourFor(b.dataset.v); press(); }
  });
  press();

  // ---- WebGL --------------------------------------------------------------------------------------------------------
  const { VS, FS } = window.LivingShader;   // living-shader.js (split out 12-17: file was over 400 lines)
  function mkGL(cv) {
    const gl = cv.getContext("webgl", { premultipliedAlpha: true, alpha: true, antialias: false });
    if (!gl) return null;
    const sh = (t, s) => { const o = gl.createShader(t); gl.shaderSource(o, s); gl.compileShader(o);
      if (!gl.getShaderParameter(o, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(o)); return o; };
    const pr = gl.createProgram(); gl.attachShader(pr, sh(gl.VERTEX_SHADER, VS)); gl.attachShader(pr, sh(gl.FRAGMENT_SHADER, FS));
    gl.linkProgram(pr); gl.useProgram(pr);
    const buf = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, buf);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
    const loc = gl.getAttribLocation(pr, "a"); gl.enableVertexAttribArray(loc); gl.vertexAttribPointer(loc, 2, gl.FLOAT, false, 0, 0);
    const U = {}; for (const k of ["SKR", "B", "F", "Wt", "V0", "V1", "S", "C", "M", "HZ", "STORM", "SKYK", "MSV", "MOONL", "NIGHT", "SKYTOP", "SKYHOR", "MS", "SB", "GLINT", "SPARK", "VCLAMP", "VMIX", "SWAY", "TRS", "RIP", "SUP", "CLOUD", "T", "WIND", "RAIN", "WET", "FROZEN", "ASP", "WTOP", "MODE", "SUN", "MOON", "TI", "NT", "RG", "NR", "SKY", "G", "GAL", "FLASH", "RB", "LUN", "MIR", "JET", "PAWK"])
      U[k] = gl.getUniformLocation(pr, k);
    gl.uniform1i(U.B, 0); gl.uniform1i(U.F, 1); gl.uniform1i(U.Wt, 2); gl.uniform1i(U.V0, 3); gl.uniform1i(U.V1, 4); gl.uniform1i(U.S, 5); gl.uniform1i(U.C, 6); gl.uniform1i(U.M, 7);
    // 12-18 Milky Way texture on unit 8 only where the GPU has 9+ units (WebGL1 promises 8); else no galaxy (GAL stays 0)
    const nine = gl.getParameter(gl.MAX_TEXTURE_IMAGE_UNITS) >= 9; if (nine) gl.uniform1i(U.G, 8);
    const tex = (nine ? [0, 1, 2, 3, 4, 5, 6, 7, 8] : [0, 1, 2, 3, 4, 5, 6, 7]).map(i => { const t = gl.createTexture(); gl.activeTexture(gl.TEXTURE0 + i); gl.bindTexture(gl.TEXTURE_2D, t);
      for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]])
        gl.texParameteri(gl.TEXTURE_2D, k, v);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 1, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array(4)); return t; });
    const put = (i, img) => { gl.activeTexture(gl.TEXTURE0 + i); gl.bindTexture(gl.TEXTURE_2D, tex[i]);
      gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, img); };
    return { gl, U, put, nine };
  }
  let G = [];
  try { G = [mkGL(glb), mkGL(gll)].filter(Boolean); } catch (err) { console.warn("sky.js: no WebGL effects", err); }
  if (G.length < 2) { glb.remove(); gll.remove(); G = []; }

  const load = (src, cors) => new Promise(ok => { if (!src) return ok(null); const i = new Image(); if (cors) i.crossOrigin = "anonymous"; i.onload = () => ok(i); i.onerror = () => ok(null); i.src = src; });
  let skyCol = [.7, .75, .8], ready = false, hasGx = false, gxImg = null, moonImg = null;
  async function textures() {
    const [b, f, w, sp, mo] = await Promise.all([load(still.currentSrc || still.src), load(sc.foliage, true), load(sc.water)   /* 12-19 optimize: CORS like the CSS mask of the same file, so it downloads once (was twice, 186 KB) */, load(sc.skypack), load(LV.engine + "moon-v2.webp")]);
    if (!b) return;
    const c = document.createElement("canvas"); c.width = 32; c.height = 4;      // sky colour = top band average
    const x = c.getContext("2d"); x.drawImage(b, 0, 0, b.width, b.height * .12, 0, 0, 32, 4);
    const px = x.getImageData(0, 0, 32, 4).data; let s = [0, 0, 0];
    for (let i = 0; i < px.length; i += 4) { s[0] += px[i]; s[1] += px[i + 1]; s[2] += px[i + 2]; }
    skyCol = s.map(v => v / (px.length / 4) / 255);
    const blank = document.createElement("canvas"); blank.width = blank.height = 1;
    const gx = await load(LV.engine + "galaxy-" + (body.dataset.season || "summer") + ".webp");   // 12-18 clear-night Milky Way
    for (const g of G) { g.put(0, b); g.put(1, f || blank); g.put(2, w || blank); g.put(5, sp || blank); g.put(7, mo || blank); if (g.nine) g.put(8, gx || blank); hasGx = !!gx; }
    gxImg = gx; moonImg = mo;
    sky.baseImg = b;   // 12-18 hurricane damage: living.js paints torn ivy heads into a copy and hands it back
    sky.putBase = (cv) => { for (const g of G) g.put(0, cv); };
    ready = true;
  }
  if (G.length) { still.addEventListener("load", textures); if (still.complete && still.src) textures(); }

  // live-tune (12-17 Jason: "fix on the fly ... without a re-render"): tune.json next to the page, read every minute.
  // Edit it on the NUC, refresh the page: no video, no GPU, nothing rebuilt.
  const TUNE = { glint: 1, sparkle_speed: 1, video_clamp: .07, video_mix: 1, sway: 1, ripple: 1 };
  async function tune() {
    try { const r = await fetch(LV.tune, { cache: "no-cache" }); if (r.ok) Object.assign(TUNE, await r.json()); } catch (e) { /* defaults */ }
  }
  // 12-18 audit: every open screen polled tune.json each minute forever (1,440 req/day, hidden tabs too). Now read once;
  // add ?tune=1 to the page URL to keep the every-minute live read while tuning (skipped while the tab is hidden).
  tune(); if (/[?&]tune=1\b/.test(location.search)) setInterval(() => { if (!document.hidden) tune(); }, 60000);
  if (G.length) stage.classList.add("gl-video");                // the <video> patches keep playing, drawn via WebGL
  function tileRects() {                    // the playing water videos, as 0..1 rects (water there is left to the video)
    return [...stage.querySelectorAll("video.patch")].slice(0, 4).map(v =>
      [parseFloat(v.style.left) / 100, parseFloat(v.style.top) / 100, parseFloat(v.style.width) / 100, parseFloat(v.style.height) / 100]);
  }
  const WTOP = sc.water_top ?? .265;        // top of the water (scene.json water_top, measured from water.png)
  function lights(d) {
    const day = days(d.valueOf()), s = pos(sunC(day), day, sky.lat, sky.lng), m = pos(moonC(day), day, sky.lat, sky.lng);
    const ph = moonPhase(day), clear = Math.pow(1 - sky.cloud, 1.5);
    const face = az => Math.max(0, Math.cos(az));                  // behind the viewer = no glint
    const x = az => .5 + Math.max(-1, Math.min(1, az / (Math.PI / 2))) * .4;
    const y = alt => WTOP + .03 + Math.min(1, Math.max(0, alt) / 1.0) * .35;
    const sunUp = Math.min(1, Math.max(0, (s.alt + .02) / .17));
    sky.sunUp = sunUp * clear;
    const moonUp = Math.min(1, Math.max(0, m.alt / .1)) * (1 - sunUp);
    // sky positions: altitude 0 = the scene's horizon row (lowest sky), 35 deg = near the top of the frame
    const hz = sc.horizon || .1, ys = alt => hz - (alt / .61) * (hz - .02);
    const storm = LV.clouds ? LV.clouds.storm : 0, deg = s.alt / rad;
    const low = 1 - Math.min(1, Math.max(0, (deg - 3) / 12));                 // 1 near the horizon, 0 above 15 deg
    const sbz = Math.min(1, Math.max(0, (deg + 2.5) / 2.5)) * clear * (1 - storm) * face(s.az) * (.55 + .45 * low);
    const night = 1 - Math.min(1, Math.max(0, (deg + 12) / 10));
    const mup = Math.min(1, Math.max(0, (m.alt + .03) / .06));
    const sky0 = [[15, [.35, .5, .8], [.75, .82, .9], 0], [5, [.33, .45, .75], [1, .66, .38], .5], [0, [.25, .3, .55], [1, .5, .32], .65],
                  [-6, [.1, .12, .3], [.6, .3, .35], .75], [-12, [.02, .03, .08], [.06, .08, .16], .8]];
    let a = sky0[0], b2 = sky0[0];
    for (let i = 0; i < sky0.length - 1; i++) if (deg <= sky0[i][0] && deg >= sky0[i + 1][0]) { a = sky0[i]; b2 = sky0[i + 1]; }
    if (deg < -12) a = b2 = sky0[4];
    const t = a === b2 ? 0 : (a[0] - deg) / (a[0] - b2[0]), mix = (u, v) => u.map((x, i) => x + (v[i] - x) * t);
    return { s, m, ph, HZ: hz, STORM: storm, NIGHT: night, SKYTOP: mix(a[1], b2[1]), SKYHOR: mix(a[2], b2[2]),
      SKYK: (a[3] + (b2[3] - a[3]) * t) * (1 - .7 * storm),
      MS: [x(m.az), ys(m.alt), .045, (ph.waxing ? 1 : -1) * Math.max(.02, ph.f)],
      MSV: mup * face(m.az) * (1 - .75 * sunUp), MOONL: mup * ph.f * clear * (1 - sunUp),
      SB: [x(s.az), ys(s.alt), sbz, low],
      SUN: [x(s.az), y(s.alt), sunUp * clear * face(s.az) * (1 - .8 * sky.rain), 1 - Math.min(1, Math.max(0, (s.alt - .05) / .45))],
      MOON: [x(m.az), y(m.alt), moonUp * clear * face(m.az) * (.25 + .75 * ph.f) * (1 - .8 * sky.rain), (ph.waxing ? 1 : -1) * Math.max(.02, ph.f)] };
  }
  function autoTime(L) {                    // live: Time follows the real sun
    if (sky.hour != null || !sky.live) return;
    const a = L.s.alt / rad, t = a < -6 ? "night" : a < 9 ? (now().getHours() < 12 ? "morning" : "evening") : "day";
    LV.set("time", t);
  }
  function fit(cv) {
    const k = Math.min(LV.dpr || 1.5, devicePixelRatio || 1), w = Math.round(SZ(cv)[0] * k), hh = Math.round(SZ(cv)[1] * k);
    if (cv.width !== w || cv.height !== hh) { cv.width = w; cv.height = hh; }
  }
  let cloudsDirty = false;
  // 12-18 lightning in heavy rain: every 6-20 s a double flash (CSS --flash over the whole picture) and, in the sky
  // strip, a forked bolt; none in reduced motion
  let flashAt = -1e9, nextBolt = 4000, bolt = null;
  function lightning(ts) {
    if (!calm && sky.rain > .55 && ts > nextBolt) {
      const summer = body.dataset.season === "summer";
      flashAt = ts; nextBolt = ts + (summer ? 4000 + Math.random() * 8000 : 6000 + Math.random() * 14000);
      let x = .15 + Math.random() * .7, y = 0; bolt = [[x, 0]];
      while (y < .95) { y += .06 + Math.random() * .1; x += (Math.random() - .5) * .06; bolt.push([x, Math.min(1, y)]); }
      LV.flashX = bolt[0][0]; LV.flashK = 1;
      if (Math.random() < (summer ? .45 : .3)) { bolt = null; LV.flashX = .1 + Math.random() * .8; LV.flashK = .55; }   // inside the cloud
    }
    const t = (ts - flashAt) / 1000;
    LV.flash = t < 1.2 ? Math.exp(-t * 11) + (t > .16 ? .75 * Math.exp(-(t - .16) * 8) : 0) : 0;
    body.style.setProperty("--flash", Math.min(1, LV.flash * (LV.flashK ?? 1)).toFixed(3));
  }
  // 12-18 sky strip above the picture (scene sky_extend): painted on a small 2D canvas, ~30 fps
  const band = stage.querySelector(".skyx"), bx = band && band.getContext("2d");
  const stars = Array.from({ length: 260 }, () => [Math.random(), Math.random() ** 1.4, .3 + Math.random() * .7, Math.random() * 6.3]);
  const rgb = (a, al = 1) => `rgba(${a.map(v => Math.round(Math.max(0, Math.min(1, v)) * 255)).join(",")},${al})`;
  const bandImg = n => { if (!n) return null; const i = new Image(); i.src = n; return i; };
  const lazyW = (n, fb) => { if (!n) return () => fb; let i = null; return () => { if (!i) i = bandImg(n); return i.complete && i.naturalWidth ? i : fb; }; };
  const skyw = stage && stage.querySelector(".skyw"), wcx = skyw && skyw.getContext("2d"), wMask = skyw ? bandImg(sc.water) : null;
  // 12-18 Jason "If the trees in the foreground cast reflection add that too": the overhanging branches (tree layer rows
  // 0..BR_ROWS; below that are the far trees, whose reflection is baked into the picture) mirrored into the nearer open
  // water: branch bottom at photo row REF_TOP, rows go down from there (a branch overhead shows nearer to you). A dark
  // see-through silhouette (leaves block the bright sky's reflection), rippled in thin rows, on water only.
  const brImg = bandImg(sc.sky_branches);   // 12-18 branches only (no far tree tops)
  let BR_ROWS = 205; const REF_TOP = 411, REF_A = .28, REF_FADE = 60;
  function branchReflect(tr, T) {
    if (!wcx || !tr || !ok(wMask)) return;
    BR_ROWS = tr === brImg ? 300 : 205;   // the branch layer: all of each branch
    const k = Math.min(LV.dpr || 1.5, devicePixelRatio || 1) * .45, pw = Math.max(2, Math.round(SZ(skyw)[0] * k)), ph = Math.max(2, Math.round(SZ(skyw)[1] * k));
    if (skyw.width !== pw || skyw.height !== ph) { skyw.width = pw; skyw.height = ph; }
    const sw = tr.width || tr.naturalWidth, sh = tr.height || tr.naturalHeight, hy = ph / sc.h, br = BR_ROWS * sh / (256 + (sc.sky_photo_rows || 80));
    const c = wcx; c.globalCompositeOperation = "source-over"; c.clearRect(0, 0, pw, ph);
    const W = calm ? 0 : sky.wind, step = 3;
    for (let r = 0; r < br; r += step) {                     // source row r lands at REF_TOP + (br - r) photo rows, flipped
      const y = (REF_TOP + (br - r - step) / br * BR_ROWS) * hy, dx = (Math.sin(r * .21 + T * (1.3 + 2 * W)) * (1.2 + 4 * W) + Math.sin(r * .07 - T * .8) * 1.5) * pw / 1536;
      c.save(); c.translate(dx, y + step / br * BR_ROWS * hy); c.scale(1, -1);
      c.drawImage(tr, 0, r, sw, step, 0, 0, pw, step / br * BR_ROWS * hy); c.restore();
    }
    c.globalCompositeOperation = "source-in"; c.fillStyle = `rgba(14,22,16,${REF_A})`; c.fillRect(0, 0, pw, ph);
    c.globalCompositeOperation = "destination-in"; c.drawImage(wMask, 0, 0, pw, ph);
    const fg = c.createLinearGradient(0, REF_TOP * hy, 0, (REF_TOP + REF_FADE) * hy);   // 12-18 Jason "cut off in the water": soft top
    fg.addColorStop(0, "rgba(0,0,0,0)"); fg.addColorStop(1, "rgba(0,0,0,1)");
    c.fillStyle = fg; c.fillRect(0, 0, pw, ph);   // whole canvas: destination-in clears whatever the rect leaves out c.globalCompositeOperation = "source-over";
  }
  // 12-18 split sky: pieces, one at a time - (1) sky colour, (2) clouds, (3) Milky Way + stars, all kept to the open
  // sky (sky_mask), (4) the trees / overhanging branches (sky_trees) laid on top. One virtual canvas spans the strip
  // and the photo's sky rows, so both match; the strip half goes to .skyx (+ the page tints), the photo half to .skyp
  // (under the page tints, like the photo).
  const skyp = stage.querySelector(".skyp"), px = skyp && skyp.getContext("2d");
  const skyr = stage.querySelector(".skyr"), rx = skyr && skyr.getContext("2d"), rimS = bandImg(sc.sky_rim), rimW = lazyW(sc.sky_rim_winter, rimS);
  const tS = bandImg(sc.sky_trees), tW = lazyW(sc.sky_trees_winter, tS), sMaskS = bandImg(sc.sky_mask), sMaskW = lazyW(sc.sky_mask_winter, sMaskS);   // 12-18 summer: new Gemini treeline (own mask); winter keeps the photo's
  const ok = i => i && i.complete && i.naturalWidth;
  const PR = (sc.sky_photo_rows || 0) / (sc.h * (+sc.sky_extend || 1));
  const off = () => document.createElement("canvas"), E = [off(), off(), off(), off()];
  function masked(c, w, h, fn) {                         // draw fn() into an offscreen canvas, keep only the open sky
    if (c.width !== w || c.height !== h) { c.width = w; c.height = h; }
    const x = c.getContext("2d"); x.globalCompositeOperation = "source-over"; x.globalAlpha = 1; x.clearRect(0, 0, w, h); fn(x);
    // 12-18: no mask here any more; the whole piece is cut to shape once, after the tints (a per-layer cut + multiply drew a dark line)
    x.globalCompositeOperation = "source-over"; return c;
  }
  // 12-18 "light the milky way": the band drawn once per size with a soft glow under it (blurred copy, screen),
  // then reused every frame (no per-frame blur cost)
  const GL = off(); let glKey = "";
  function galaxyLit(w, H) {
    const key = w + "x" + H + (gxImg && gxImg.naturalWidth ? "+" : "-");
    if (key !== glKey && gxImg && gxImg.naturalWidth) {
      GL.width = w; GL.height = H; const g = GL.getContext("2d"); g.clearRect(0, 0, w, H);
      g.filter = `blur(${Math.max(4, Math.round(w / 140))}px)`; g.globalAlpha = .9; g.drawImage(gxImg, 0, -H * .05, w, H * 1.15);
      g.filter = "none"; g.globalCompositeOperation = "screen"; g.globalAlpha = 1; g.drawImage(gxImg, 0, -H * .05, w, H * 1.15);
      g.globalCompositeOperation = "source-over"; glKey = key;
    }
    return GL;
  }
  const mixc = (u, v, t) => u.map((x, i) => x + (v[i] - x) * t);
  // 12-18 Jason "they still need to move when the wind blows" / "All of them": the strip's trees, tree tops and
  // branches sway like the photo's (the shader's amplitude: 1.6 + 5.5W + 8W^2 px at 1536 wide, gust waves rolling
  // across). The layer is cut into 48 x 12 tiles (only tiles with leaves) that shift sideways by whole pixels at the
  // layer's own size (no seams from scaling); the phase runs slowly along x so neighbours differ by under a pixel.
  // Branches hang from the top edge: still at row 0, most at the tips; crowns move most at the top and match the
  // photo's top-row sway at the cut line. Reduced motion: the still layer.
  const TW = 24, TH = 12, PAD = 3;   // tiles overlap by PAD px: neighbours that move apart leave no gap
  function swayed(img, T) {
    if (calm || !ok(img)) return img;
    const sw = img.naturalWidth, sh = img.naturalHeight, bt0 = sh - (sc.sky_photo_rows || 80), ct = bt0 - 60;
    if (!img._tiles) { const t = [];
      try { const c = off(); c.width = sw; c.height = sh; const cx = c.getContext("2d"); cx.drawImage(img, 0, 0);
        const d = cx.getImageData(0, 0, sw, sh).data;
        for (let y = 0; y < sh; y += TH) for (let x = 0; x < sw; x += TW) { let on = false;
          for (let yy = y; yy < Math.min(sh, y + TH) && !on; yy += 2) for (let xx = x; xx < Math.min(sw, x + TW); xx += 3) if (d[(yy * sw + xx) * 4 + 3] > 8) { on = true; break; }
          if (on) t.push(x, y); }
        const A = new Uint8Array(sw * sh); for (let i = 0; i < A.length; i++) A[i] = d[i * 4 + 3]; img._alpha = A;   // 12-20 for coverAt (no GPU readback)
      } catch (e) { for (let y = 0; y < sh; y += TH) for (let x = 0; x < sw; x += TW) t.push(x, y); }
      img._tiles = t; const cols = Math.ceil(sw / TW), ti = new Int32Array(cols * Math.ceil(sh / TH)).fill(-1);
      for (let i = 0; i < t.length; i += 2) ti[(t[i + 1] / TH) * cols + t[i] / TW] = i >> 1; img._ti = ti; img._cols = cols; }
    const S = E[6] || (E[6] = off()); let fresh = false; if (S.width !== sw || S.height !== sh) { S.width = sw; S.height = sh; fresh = true; }
    const DX = img._dxBuf || (img._dxBuf = new Int16Array(img._tiles.length >> 1));
    const W = sky.wind, base = (TUNE.sway ?? 1) * (.8 + 1.6 * W + 2.5 * W * W), t = img._tiles;   // 12-19 Jason: gentle (was 1.6 + 5.5W + 8W^2: crowns sheared like a reeled line)
    for (let i = 0; i < t.length; i += 2) {
      const x = t[i], y = t[i + 1], yc = y + TH / 2, xu = (x + TW / 2) / sw;
      const ed = Math.min(x + TW / 2, sw - x - TW / 2), hang = yc < ct * .75 ? Math.min(1.3, ed / 420) : 0;   // 12-19: overhanging corner branches sway from the frame edge
      const f = yc < ct ? Math.max(2.2 * yc / ct, hang) : yc < bt0 ? 1.6 + .6 * (bt0 - yc) / 60 : 1.6;
      const gust = Math.pow(.5 + .5 * Math.sin(xu * 3.2 - yc / sh * .45 - T * (.5 + 1.6 * W)), 4) * (.25 + 1.6 * W);
      const ph = T * (.6 + .9 * W) + xu * 7, fl = T * (1.7 + 2 * W) + xu * 11;   // 12-19: slower, and each crown on its own phase
      const ef = Math.min(1, ed / 90);   // still where branches meet the frame edge
      DX[i >> 1] = Math.round(base * (1 + .45 * gust) * f * ef * (Math.sin(ph) * .8 + Math.sin(fl) * .12));
    }
    // 12-20 perf: same picture as before, far fewer draws. Nothing moved by a whole pixel -> keep the last picture;
    // otherwise one drawImage per run of touching tiles in a row that share a shift (was one per tile, ~1,570).
    let same = !fresh && S._src === img && S._dx && S._dx.length === DX.length;
    for (let j = 0; same && j < DX.length; j++) if (S._dx[j] !== DX[j]) same = false;
    if (same) return S;
    S._src = img; S._dx = DX.slice();
    const s = S.getContext("2d"); s.globalCompositeOperation = "source-over"; s.clearRect(0, 0, sw, sh);
    for (let i = 0, n = t.length >> 1; i < n;) {
      const y = t[2 * i + 1], dx = DX[i], xs = t[2 * i]; let j = i + 1;
      while (j < n && t[2 * j + 1] === y && t[2 * j] === t[2 * j - 2] + TW && DX[j] === dx) j++;
      const x0 = Math.max(0, xs - PAD), x1 = Math.min(sw, t[2 * j - 2] + TW + PAD);
      s.drawImage(img, x0, y, x1 - x0, TH, x0 + dx, y, x1 - x0, TH); i = j;
    }
    return S;
  }
  // 12-19 Jason "foreground trees affecting the sunlight": how much of the sun disc the swayed strip trees cover
  // right now (alpha over 1.5x the disc, centre-weighted, ~11 checks/s, eased) -> the glare on the photo dims and
  // flickers as the leaves move. sky.sunCover is read-only for add-ons. Reduced motion: the still layer, no flicker.
  let cov = 0, covT = 0;
  // 12-20 perf: tree cover of a disc / square around (sx, sy) in the tree layer's own pixels, 0..1, read from the alpha
  // kept on the CPU; on the swayed canvas each point takes its tile's current shift. n x n cells, 2 x 2 points each;
  // disc = centre-weighted circle (sun), else an even square (moon). null = no alpha yet (image not scanned).
  function coverAt(tr, sx, sy, r, n, disc) {
    const img = tr && tr._src ? tr._src : tr; if (!img || !img.naturalWidth) return null;
    if (!img._alpha) { try { const c = off(); c.width = img.naturalWidth; c.height = img.naturalHeight; const g = c.getContext("2d", { willReadFrequently: true });
      g.drawImage(img, 0, 0); const d = g.getImageData(0, 0, c.width, c.height).data, a = new Uint8Array(c.width * c.height);
      for (let i = 0; i < a.length; i++) a[i] = d[i * 4 + 3]; img._alpha = a; } catch (e) { return null; } }   // calm: never tiled, scan once
    const A = img._alpha;
    const sw = img.naturalWidth, sh = img.naturalHeight, dx = tr._src ? tr._dx : null, ti = img._ti, cols = img._cols;
    let s = 0, wsum = 0;
    for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) {
      let wgt = 1; if (disc) { const q = Math.hypot(x - (n - 1) / 2, y - (n - 1) / 2) / (n / 2); if (q > 1) continue; wgt = 1 - .6 * q; }
      let a = 0;
      for (let k = 0; k < 4; k++) {
        const px = Math.floor(sx - r + (x + .25 + .5 * (k & 1)) * 2 * r / n), py = Math.floor(sy - r + (y + .25 + .5 * (k >> 1)) * 2 * r / n);
        if (py < 0 || py >= sh || px < 0 || px >= sw) continue;
        const t = dx && ti ? ti[((py / TH) | 0) * cols + ((px / TW) | 0)] : -1, qx = px - (dx && t >= 0 ? dx[t] : 0);
        if (qx >= 0 && qx < sw) a += A[py * sw + qx];
      }
      s += a / 4 * wgt; wsum += wgt;
    }
    return wsum ? s / wsum / 255 : 0;
  }
  function sunCover(tr, L, H) {
    if (OFF.has("sun-cover")) { sky.sunCover = 0; return 0; }
    if (!tr || L.SB[2] < .02) { cov *= .85; sky.sunCover = cov; return cov; }
    const now = performance.now(); if (now - covT < 90) return cov; covT = now;
    const tw = tr.width || tr.naturalWidth, th = tr.height || tr.naturalHeight, k = th / H;
    const r = Math.max(3, .042 * sc.h / ROWS() * H * grow(L.s.alt) * k), sx = L.SB[0] * tw, sy = bandF(L.s.alt) * th;
    const v = coverAt(tr, sx, sy, r, 12, true); if (v == null) return cov;
    cov += (v - cov) * .6; sky.sunCover = cov; return cov;
  }
  // 12-18 sun and moon on the strip: altitude 0 = the treeline (low in the open sky), ~55 deg = near the top, below 0
  // they sink behind the trees; same x as their light on the water; bigger near the horizon (up to 1.5x).
  const EXR = () => sc.h * (+sc.sky_extend || 0), ROWS = () => EXR() + (sc.sky_photo_rows || 0);
  const bandF = alt => .62 - .55 * Math.max(-.2, Math.min(1, alt / .95));      // 0..1 of the strip + photo sky rows; 0 deg = just over the treeline
  const photoY = alt => (bandF(alt) * ROWS() - EXR()) / sc.h;                  // the same place in photo units (shader)
  const grow = alt => 1 + 1.6 * Math.pow(1 - Math.min(1, Math.max(0, alt) / .6), 2);   // 12-18 Jason: super sunrise / moonrise: 2.6x at the horizon, shrinking smoothly to normal by ~35 deg up (every scene)
  const lowK = alt => 1 - Math.min(1, Math.max(0, alt) / .3);
  // 12-18 sky life: birds and plane contrails passing through (never more than 2 groups and 1 plane at once)
  const BF = 12, birdSheet = (() => {                  // one sprite sheet, drawn once: 12 flap frames, 64 px cells
    const c = off(); c.width = 64 * BF; c.height = 64; const x = c.getContext("2d"); x.fillStyle = "#fff";
    for (let f = 0; f < BF; f++) {
      const a = Math.sin(f / BF * Math.PI * 2), cx = 32 + 64 * f, cy = 32, tipY = -20 * a, midY = -8 * a;
      x.beginPath();                                          // wings: tapered, the inner part lags the tip
      x.moveTo(cx - 3, cy - 1); x.quadraticCurveTo(cx - 12, cy + midY - 4, cx - 27, cy + tipY);
      x.quadraticCurveTo(cx - 13, cy + midY + 2, cx - 3, cy + 3);
      x.lineTo(cx + 3, cy + 3); x.quadraticCurveTo(cx + 13, cy + midY + 2, cx + 27, cy + tipY);
      x.quadraticCurveTo(cx + 12, cy + midY - 4, cx + 3, cy - 1); x.closePath(); x.fill();
      x.beginPath(); x.ellipse(cx, cy + 1, 7, 3.2, 0, 0, 7); x.fill();                  // body
      x.beginPath(); x.arc(cx + 8, cy - .5, 2.6, 0, 7); x.fill();                        // head
      x.beginPath(); x.moveTo(cx - 6, cy); x.lineTo(cx - 13, cy - 2.5); x.lineTo(cx - 13, cy + 4); x.closePath(); x.fill();   // tail
    }
    return c;
  })();
  // 12-18 Jason: the Blender raven (CC0 OpenGameArt, rendered on the PC, 34-frame flight loop, 9x4 cells of 96 px,
  // faces right) flies the loose flocks and the lone crow; the V of geese keeps the drawn silhouettes
  const RF = 34, raven = new Image(); raven.decoding = "async"; raven.src = LV.engine + "raven-fly-96.webp";
  const tinted = {};                                     // the sheet in one colour (silhouette), made once per colour
  function sheetIn(col) {
    if (tinted[col]) return tinted[col];
    const c = off(); c.width = birdSheet.width; c.height = 64; const x = c.getContext("2d");
    x.drawImage(birdSheet, 0, 0); x.globalCompositeOperation = "source-in"; x.fillStyle = col; x.fillRect(0, 0, c.width, 64);
    return (tinted[col] = c);
  }
  const R2 = (a, b) => a + Math.random() * (b - a), flocks = [], planes = [];
  let nextFlock = R2(8, 25), nextPlane = R2(30, 90), lastLifeT = 0;
  function newFlock() {
    let kind = OFF.has("ravens") ? Math.random() * .35 : Math.random();
    if (kind >= .35 && flocks.some(f => f.raven)) kind = R2(0, .35);   // 12-18 Jason: never two raven groups at once
    const rv = kind >= .35, ang = rv ? (Math.random() < .5 ? 0 : Math.PI) + R2(-.6, .6) : Math.random() < .7 ? (Math.random() < .5 ? 0 : Math.PI) + R2(-.25, .25) : R2(0, Math.PI * 2);
    const vx = Math.cos(ang), vy = Math.sin(ang) * .5, n = kind < .35 ? 5 + Math.floor(Math.random() * 7) : kind < .8 ? 4 + Math.floor(Math.random() * 5) : 1;   // 12-18 Jason: more ravens in a group
    const big = kind < .35 ? 1 : kind < .8 ? .6 : .95, sp = kind < .35 ? .012 : kind < .8 ? .02 : .016;   // screen widths per second
    // ravens: any direction across the top of the sky, entering anywhere along that band (or from the top edge)
    const fromTop = rv && Math.random() < .3 && vy > 0;
    const sx = fromTop ? R2(.1, .9) : vx > 0 ? -.05 : vx < 0 ? 1.05 : R2(.2, .8), sy = fromTop ? -.04 : rv ? R2(.03, .3) : R2(.12, .55);
    const birds = Array.from({ length: n }, (_, i) => {
      const k = Math.ceil(i / 2), side = i % 2 ? 1 : -1;
      return kind < .35 ? { bx: -k * .035, by: side * k * .03, ph: R2(0, BF), fr: R2(.7, 1) }               // V of geese
        : { bx: i ? -R2(.02, .06) * i : 0, by: R2(-.06, .06), ph: R2(0, BF), fr: R2(.6, 2.2), dv: R2(-.004, .004) };   // 12-18 Jason: one direction, uneven spacing, own flap timing; dv lets the gaps drift
    });
    for (const bd of birds) bd.rph = R2(0, RF);
    flocks.push({ raven: kind >= .35, x: sx, y: sy, vx: vx * sp, vy: vy * sp, ang, birds, big, glide: kind >= .35, t: 0, life: R2(28, 60), away: Math.random() < .35 });
  }
  // 12-19 the jet: about every 20 min, any direction, blinking red + green wing lights, engine trails; mirrored in the pond
  const jets = []; let nextJet = /[?&]plane=1\b/.test(location.search) ? 3 : R2(120, 1200);
  function newJet() {
    const side = () => Math.floor(Math.random() * 3), at = s => s === 0 ? [-.04, R2(.3, .6)] : s === 1 ? [1.04, R2(.3, .6)] : [R2(.08, .92), .12];
    const s0 = side(); let s1 = side(); while (s1 === s0) s1 = side();
    const [x0, y0] = at(s0), [x1, y1] = at(s1);
    jets.push({ x0, y0, x1, y1, dur: R2(70, 110), t: 0, pts: [], ph: R2(0, 1) });
  }
  function drawJets(c, L, w, H, dt) {
    if (!calm && !OFF.has("jet") && L.STORM < .5 && sky.rain < .6) { nextJet -= dt; if (nextJet <= 0 && !jets.length) { newJet(); nextJet = R2(17, 23) * 60; } }
    sky.jet = null;
    const night = L.NIGHT, u = H * .02;
    for (let i = jets.length - 1; i >= 0; i--) { const j = jets[i]; j.t += dt;
      const f = j.t / j.dur, x = j.x0 + (j.x1 - j.x0) * f, y = j.y0 + (j.y1 - j.y0) * f, a = Math.atan2((j.y1 - j.y0) * H, (j.x1 - j.x0) * w);
      if (f <= 1 && (!j.pts.length || j.t - j.pts[j.pts.length - 1][2] > .4)) j.pts.push([x, y, j.t]);
      j.pts = j.pts.filter(q => j.t - q[2] < 55); if (f > 1 && !j.pts.length) { jets.splice(i, 1); continue; }
      const vis = 1 - sky.cloud * .7;
      // engine trails: two thin lines just behind the wings, widening and fading
      c.save(); c.lineCap = "round";
      for (const off of [-.35, .35]) { const ox = -Math.sin(a) * u * off, oy = Math.cos(a) * u * off;
        for (let k = 1; k < j.pts.length; k++) { const [xa, ya, ta] = j.pts[k - 1], [xb, yb] = j.pts[k], age = j.t - ta;
          c.strokeStyle = `rgba(250,252,255,${(.5 * (1 - age / 55) * Math.min(1, age / 1.5 + .15) * vis * (1 - .7 * night)).toFixed(3)})`;
          c.lineWidth = (.8 + age * .07) * w / 1500; c.beginPath(); c.moveTo(xa * w + ox, ya * H + oy); c.lineTo(xb * w + ox, yb * H + oy); c.stroke(); } }
      c.restore();
      if (f > 1) continue;
      const fade = Math.min(1, j.t / 3, (j.dur - j.t) / 3), px = x * w, py = y * H;
      c.save(); c.translate(px, py); c.rotate(a);
      if (night < .8) { c.globalAlpha = fade * (1 - night) * vis * .85; c.fillStyle = "rgb(70,74,82)";   // body + swept wings + tail
        c.beginPath(); c.ellipse(0, 0, u * .55, u * .07, 0, 0, Math.PI * 2); c.fill();
        c.beginPath(); c.moveTo(u * .08, 0); c.lineTo(-u * .16, -u * .5); c.lineTo(-u * .24, -u * .5); c.lineTo(-u * .1, 0); c.lineTo(-u * .24, u * .5); c.lineTo(-u * .16, u * .5); c.closePath(); c.fill();
        c.beginPath(); c.moveTo(-u * .42, 0); c.lineTo(-u * .55, -u * .17); c.lineTo(-u * .58, u * .17); c.closePath(); c.fill(); }
      const bt = (j.t + j.ph) % 1.1, blink = bt < .5 ? 1 : bt < .65 ? 1 - (bt - .5) / .15 : 0, st = (j.t * 1.0) % 1.5, strobe = st < .05 || (st > .14 && st < .19) ? 1 : 0;
      const glow = (cx, cy, col, k, r) => { if (k <= 0) return; const g = c.createRadialGradient(cx, cy, 0, cx, cy, r);
        g.addColorStop(0, `rgba(${col},${k})`); g.addColorStop(.35, `rgba(${col},${k * .45})`); g.addColorStop(1, `rgba(${col},0)`); c.fillStyle = g; c.fillRect(cx - r, cy - r, 2 * r, 2 * r); };
      c.globalAlpha = fade * vis; c.globalCompositeOperation = "lighter"; const lr = u * (.18 + .3 * night);
      glow(-u * .2, -u * .52, "255,45,35", blink * (.55 + .45 * night), lr);    // red wingtip
      glow(-u * .2, u * .52, "60,255,110", blink * (.55 + .45 * night), lr);    // green wingtip
      glow(-u * .56, 0, "255,255,255", strobe * (.5 + .5 * night), lr * 1.2);   // white tail strobe
      c.restore();
      const m = sky.mirror; if (m) sky.jet = [x, (y - m[1]) / m[2], blink * fade * vis * (.35 + .65 * night), blink * fade * vis * (.35 + .65 * night)];
    }
  }
   // read / poked by the check scripts
  sky.life = { flocks, planes, flock: () => newFlock(), plane: () => { nextPlane = 0; }, jets, jet: () => { nextJet = 0; } };
  function skyLife(c, L, w, H, T) {
    const dt = Math.min(.25, Math.max(0, T - lastLifeT)); lastLifeT = T;
    drawJets(c, L, w, H, dt);
    if (calm) return;
    const ok2 = L.NIGHT < .55 && L.STORM < .3 && sky.rain < .5;
    nextFlock -= dt; nextPlane -= dt;
    if (ok2 && nextFlock <= 0 && flocks.length < 2) { newFlock(); nextFlock = R2(25, 80); }
    if (ok2 && nextPlane <= 0 && !planes.length && sky.cloud < .7) { const d = Math.random() < .5 ? 1 : -1;
      planes.push({ x: d > 0 ? -.02 : 1.02, y: R2(.05, .3), vx: d * R2(.0035, .006), vy: R2(-.0008, .0008), pts: [], t: 0 }); nextPlane = R2(120, 300); }
    const lo = lowK(L.s.alt) * (L.NIGHT < .9 ? 1 : 0);
    // contrails: a line that widens and fades, white by day, gold / pink when the sun is low
    const tc = lo > .3 ? [255, Math.round(210 - 60 * lo), Math.round(190 - 60 * lo)] : [250, 252, 255];
    for (let i = planes.length - 1; i >= 0; i--) { const p = planes[i]; p.t += dt;
      if (p.x > -.05 && p.x < 1.05) { p.x += p.vx * dt; p.y += p.vy * dt; if (!p.pts.length || p.t - p.pts[p.pts.length - 1][2] > .5) p.pts.push([p.x, p.y, p.t]); }
      p.pts = p.pts.filter(q => p.t - q[2] < 70); if (!p.pts.length) { planes.splice(i, 1); continue; }
      c.save(); c.lineCap = "round";
      for (let j = 1; j < p.pts.length; j++) { const [x0, y0, t0] = p.pts[j - 1], [x1, y1] = p.pts[j], age = p.t - t0;
        c.strokeStyle = `rgba(${tc},${(.42 * (1 - age / 70) * Math.min(1, age / 2 + .3) * (1 - sky.cloud * .6)).toFixed(3)})`;
        c.lineWidth = (1 + age * .09) * w / 1500; c.beginPath(); c.moveTo(x0 * w, y0 * H); c.lineTo(x1 * w, y1 * H); c.stroke(); }
      if (p.x > -.05 && p.x < 1.05) { c.fillStyle = "rgba(255,255,250,.85)"; c.fillRect(p.x * w - 1, p.y * H - .6, 2.2, 1.2); }
      c.restore();
    }
    // birds: dark silhouettes (warm-dark at sunrise / sunset), fade in 2 s and out 3 s, some shrink away
    const sheet = sheetIn(lo > .3 ? "rgb(34,22,24)" : "rgb(26,30,36)"), unit = H * .055;
    for (let i = flocks.length - 1; i >= 0; i--) { const g = flocks[i]; g.t += dt; g.x += g.vx * dt; g.y += g.vy * dt + Math.sin(g.t * .7) * .0006 * dt * 60;
      if (g.raven && g.y > .36 && g.vy > 0) g.vy *= Math.pow(.6, dt);          // ravens stay up in the top of the sky
      const fade = Math.min(1, g.t / 2, (g.life - g.t) / 3), far = g.away ? Math.max(.35, 1 - g.t / g.life * .65) : 1;
      if (fade <= 0 || g.x < -.15 || g.x > 1.15 || g.y < -.1 || g.y > .8) { flocks.splice(i, 1); continue; }
      const dir = Math.cos(g.ang) >= 0 ? 1 : -1;
      for (const b of g.birds) {
        if (b.dv) b.bx += b.dv * dt;
        const gl = g.glide && Math.sin(g.t * .9 + b.ph) > .4;                    // flap a few times, then glide
        if (!gl) b.ph = (b.ph + dt * b.fr * BF) % BF;
        const fr = gl ? 3 : Math.floor(b.ph), sz = unit * g.big * far * (.85 + .15 * Math.sin(b.ph));
        const x = (g.x + b.bx * far * (dir)) * w, y = (g.y + b.by * far) * H + Math.sin(g.t * 2 + b.ph) * unit * .08;
        c.save(); c.globalAlpha = .9 * fade * (L.NIGHT > .3 ? .6 : 1); c.translate(x, y); c.scale(dir, 1);
        if (g.raven) c.rotate(Math.max(-.35, Math.min(.35, Math.atan2(g.vy, Math.abs(g.vx)))));   // nose follows a climb / dive
        if (g.raven && raven.complete && raven.naturalWidth) {
          if (!gl) b.rph = (b.rph + dt * 24 * (.7 + .2 * b.fr)) % RF;
          const f = gl ? 4 : Math.floor(b.rph), q = raven.naturalWidth / 9, rs = sz * 1.5;
          if (lo > .3) c.filter = "brightness(.7) sepia(.3)";
          c.drawImage(raven, (f % 9) * q, Math.floor(f / 9) * q, q, q, -rs, -rs, rs * 2, rs * 2);
        } else c.drawImage(sheet, fr * 64, 0, 64, 64, -sz, -sz, sz * 2, sz * 2);
        c.restore();
      }
    }
  }
  // 12-19 Jason: "simulate a random event of an eclipse, a solar or a lunar eclipse" (most places never see one).
  // Like real ones: lunar only on a full-moon night, solar only around a new moon; about 1 night in 40 / 1 day in 90
  // (a date hash, so every screen shows the same eclipse that day). 40 min: 15 in, 10 total, 15 out, at an hour the
  // hash picks (lunar 21:00-02:00, solar 10:00-15:00). ?eclipse=lunar|solar runs a 90 s loop for checks.
  // sky.lunar / sky.solar = 0..1 (1 = totality), read by the lens part and the checks.
  const ECL = (location.search.match(/[?&]eclipse=(lunar|solar)\b/) || [])[1] || null;
  const hashDay = (d, s) => { let h = Math.imul(d + 1, 2654435761) ^ Math.imul(s, 40503); h ^= h >>> 15; h = Math.imul(h, 2246822519); h ^= h >>> 13; return (h >>> 0) / 4294967296; };
  const eDir = { lunar: [0, -1], solar: [0, -1] };
  function eclipse(kind, L) {
    let k = 0;
    if (OFF.has("moon")) return { k: 0, dir: 1 };
    if (ECL) { if (ECL === kind) { const t = (performance.now() / 1000) % 90; k = t < 30 ? t / 30 : t < 60 ? 1 : (90 - t) / 30; } }
    else { const now = new Date(), f = L.ph.f, lun = kind === "lunar";
      const day = Math.floor((now.getTime() - now.getTimezoneOffset() * 6e4) / 864e5) - (lun && now.getHours() < 12 ? 1 : 0);
      if ((lun ? f > .95 : f < .06) && hashDay(day, lun ? 1 : 2) < (lun ? .33 : .17)) {
        const start = lun ? 21 + hashDay(day, 3) * 5 : 10 + hashDay(day, 4) * 5;
        let h = now.getHours() + now.getMinutes() / 60 + now.getSeconds() / 3600; if (lun && h < 12) h += 24;
        const m = (h - start) * 60; k = m < 0 || m > 40 ? 0 : m < 15 ? m / 15 : m < 25 ? 1 : (40 - m) / 15; } }
    k = k * k * (3 - 2 * k);
    const d = eDir[kind]; if (k > d[0] + 1e-4) d[1] = -1; else if (k < d[0] - 1e-4) d[1] = 1; d[0] = k;   // in from one side, out the other
    sky[kind] = k; return { k, dir: d[1] };
  }
  // 12-19 real eclipse pictures (NASA, public domain), fetched on the first eclipse frame only
  const EIMG = {};
  function eAsset(n) { const v = EIMG[n]; if (v === undefined) { EIMG[n] = null; load(LV.engine + n).then(i => { EIMG[n] = i || false; }); return null; } return v && ok(v) ? v : null; }
  let dimWas = 0;
  const dimStage = k => { const q = Math.round(k * 25) / 25; if (q === dimWas) return; dimWas = q;   // daylight dims under a solar eclipse
    stage.style.filter = q > 0 ? `brightness(${(1 - .55 * q).toFixed(2)}) saturate(${(1 - .3 * q).toFixed(2)})` : ""; };
  let mcov = 0, mcovT = 0;
  function moonCover(tr, L, H) {   // 12-19 like sunCover, for the moon's lens glow (it sits over the leaves)
    if (!tr || !sky.moonPos) { mcov *= .85; sky.moonCover = mcov; return; }
    const now = performance.now(); if (now - mcovT < 120) return; mcovT = now;
    const tw = tr.width || tr.naturalWidth, th = tr.height || tr.naturalHeight, k = th / H;
    const r = Math.max(3, .05 * sc.h / ROWS() * H * grow(L.m.alt) * k), sx = L.MS[0] * tw, sy = bandF(L.m.alt) * th;
    const v = coverAt(tr, sx, sy, r, 8, false); if (v == null) return;
    mcov += (v - mcov) * .6; sky.moonCover = mcov;
  }
  function drawSun(c, L, w, H) {
    const se = eclipse("solar", L); dimStage(se.k);
    const a0 = Math.min(1, L.SB[2] * 1.4), a = a0 * (1 - .92 * se.k); sky.sunPos = { x: L.SB[0], y: bandF(L.s.alt), a, low: lowK(L.s.alt) };   // 12-18 read by living-lens.js (y = share of the sky strip)
    if (a0 < .02) { sky.sunAt = null; return; }
    const alt = L.s.alt, cx = L.SB[0] * w, cy = H * bandF(alt), r = .028 * sc.h / ROWS() * H * grow(alt), lo = lowK(alt);
    sky.sunAt = [L.SB[0], cy / band.height, a];   // 12-19 read-only for add-ons (hang: leaves over the sun): x of the strip width, y in strip heights from its top (>1 = on the photo's sky rows)
    const col = [255, Math.round(236 - 96 * lo), Math.round(200 - 140 * lo)];
    c.save(); c.globalCompositeOperation = "lighter";
    const g = c.createRadialGradient(cx, cy, r * .6, cx, cy, r * 8);
    g.addColorStop(0, `rgba(${col},${(.55 * a).toFixed(3)})`); g.addColorStop(.35, `rgba(${col},${(.16 * a).toFixed(3)})`); g.addColorStop(1, `rgba(${col},0)`);
    c.fillStyle = g; c.fillRect(cx - r * 8, cy - r * 8, r * 16, r * 16);
    c.globalCompositeOperation = "source-over"; c.globalAlpha = a0;
    const d = c.createRadialGradient(cx, cy, 0, cx, cy, r); d.addColorStop(0, "rgba(255,252,240,1)"); d.addColorStop(.7, `rgba(${col},1)`); d.addColorStop(1, `rgba(${col},0)`);
    c.fillStyle = d; c.beginPath(); c.arc(cx, cy, r, 0, 7); c.fill();
    if (se.k > .01) { const ox = cx + (1 - se.k) * r * 2.2 * se.dir;   // 12-19 solar eclipse: the dark moon slides over
      const co = se.k > .6 ? eAsset("eclipse-solar-corona.webp") : null;
      if (co && se.k > .85) { const ck = (se.k - .85) / .15, W = r * 1.02 * 8;   // NASA 2017 corona photo; its moon disc is 1/8 of the picture
        c.globalAlpha = ck; c.drawImage(co, ox - W / 2, cy - W / 2, W, W); }
      else if (se.k > .85) { const ck = (se.k - .85) / .15, cg = c.createRadialGradient(cx, cy, r, cx, cy, r * 3.4);   // drawn corona (fallback)
        cg.addColorStop(0, `rgba(255,250,240,${(.75 * ck).toFixed(3)})`); cg.addColorStop(.25, `rgba(235,240,255,${(.25 * ck).toFixed(3)})`); cg.addColorStop(1, "rgba(235,240,255,0)");
        c.globalAlpha = 1; c.globalCompositeOperation = "lighter"; c.fillStyle = cg; c.fillRect(cx - r * 3.4, cy - r * 3.4, r * 6.8, r * 6.8); c.globalCompositeOperation = "source-over"; }
      c.globalAlpha = 1; c.fillStyle = "rgb(16,18,26)"; c.beginPath(); c.arc(ox, cy, r * 1.02, 0, 7); c.fill(); }
    c.restore();
  }
  function drawMoon(c, L, w, H) {
    const a = L.MSV * (1 - sky.rain * .8) * (1 - L.STORM * .9);
    if (a < .02 || !ok(moonImg)) { sky.moonPos = null; return; }
    const alt = L.m.alt, r = .045 * sc.h / ROWS() * H * grow(alt), cx = L.MS[0] * w, cy = H * bandF(alt), lo = lowK(alt);
    const f = Math.max(.02, ECL === "lunar" ? 1 : L.ph.f), s = L.ph.waxing ? 1 : -1, k = r * (1 - 2 * f), le = eclipse("lunar", L), lk = le.k;
    sky.moonPos = { x: L.MS[0], y: bandF(alt), a: a * f * (1 - .85 * lk), low: lo };   // 12-19 read by living-lens.js
    c.save();
    // 12-19 Jason "when it rises, it can have a halo": moonlight glow, cool when high; while it rises wider, warm
    // and stronger, fading as it climbs (the sun's burst, moon-sized). Dimmed in a lunar eclipse.
    const glow = a * (.35 + .65 * f) * (1 - .85 * lk), gr = r * (3.2 + 4 * lo);
    if (glow > .02) { const col = lo > .05 ? [255, Math.round(228 - 48 * lo), Math.round(205 - 85 * lo)] : [215, 225, 255];
      const g = c.createRadialGradient(cx, cy, r * .9, cx, cy, gr);
      g.addColorStop(0, `rgba(${col},${(.22 * glow * (1 + .8 * lo)).toFixed(3)})`); g.addColorStop(.3, `rgba(${col},${(.07 * glow * (1 + lo)).toFixed(3)})`); g.addColorStop(1, `rgba(${col},0)`);
      c.globalCompositeOperation = "lighter"; c.fillStyle = g; c.fillRect(cx - gr, cy - gr, gr * 2, gr * 2); c.globalCompositeOperation = "source-over"; }
    const haze = Math.max(0, Math.min(1, (sky.cloud - .2) / .25)) * Math.max(0, Math.min(1, (.8 - sky.cloud) / .2)) * (1 - sky.rain) * L.NIGHT;
    if (haze > .03) {   // 12-18 22-degree moon halo under thin, high cloud (a pale ring with a faint warm inside edge)
      const R0 = r / grow(alt) * 9, hg = c.createRadialGradient(cx, cy, R0 * .86, cx, cy, R0 * 1.08);
      hg.addColorStop(0, "rgba(230,232,245,0)"); hg.addColorStop(.38, `rgba(255,214,190,${(.05 * haze * a).toFixed(3)})`);
      hg.addColorStop(.55, `rgba(232,236,250,${(.11 * haze * a).toFixed(3)})`); hg.addColorStop(1, "rgba(230,232,245,0)");
      c.globalCompositeOperation = "lighter"; c.fillStyle = hg; c.fillRect(cx - R0 * 1.1, cy - R0 * 1.1, R0 * 2.2, R0 * 2.2); c.globalCompositeOperation = "source-over";
      sky.halo = haze;
    } else sky.halo = 0;
    c.globalAlpha = a * .06; c.drawImage(moonImg, cx - r, cy - r, 2 * r, 2 * r);   // earthshine
    c.beginPath(); c.arc(cx, cy, r, -Math.PI / 2, Math.PI / 2, s < 0);
    if (s * k >= 0) c.ellipse(cx, cy, Math.abs(k), r, 0, Math.PI / 2, -Math.PI / 2, true);
    else c.ellipse(cx, cy, Math.abs(k), r, 0, Math.PI / 2, 3 * Math.PI / 2, false);
    c.closePath(); c.clip(); c.globalAlpha = a; c.drawImage(moonImg, cx - r, cy - r, 2 * r, 2 * r);
    if (lo > .05) { c.globalCompositeOperation = "multiply"; c.globalAlpha = a * .45 * lo; c.fillStyle = "rgb(255,196,150)"; c.fillRect(cx - r, cy - r, 2 * r, 2 * r); }   // low: reddened by the air
    const ls = lk > .005 ? eAsset("eclipse-lunar-strip.webp") : null;
    if (ls) { const fi = le.dir < 0 ? lk * 13 : 31 - lk * 13, i0 = Math.floor(fi), t = fi - i0, C = ls.width / 8;   // NASA SVS 5472 frames
      const cell = (i, al) => { if (al < .004) return; c.globalAlpha = al; c.drawImage(ls, (i % 8) * C, (i >> 3) * C, C, C, cx - r, cy - r, 2 * r, 2 * r); };
      c.globalCompositeOperation = "source-over"; cell(i0, a); cell(Math.min(31, i0 + 1), a * t); }
    else if (lk > .01) { const R = r * 2.6, ux = cx + (1 - lk) * (R + r) * le.dir, deep = .55 + .4 * lk;   // drawn umbra (fallback until the frames load)
      const g = c.createRadialGradient(ux, cy, R * .8, ux, cy, R * 1.12);
      g.addColorStop(0, `rgba(140,52,30,${deep.toFixed(3)})`); g.addColorStop(.6, `rgba(170,80,50,${(deep * .7).toFixed(3)})`); g.addColorStop(1, "rgba(255,255,255,0)");
      c.globalCompositeOperation = "multiply"; c.globalAlpha = 1; c.fillStyle = g; c.fillRect(cx - r, cy - r, 2 * r, 2 * r); }
    c.restore();
  }
  // 12-18 rainbow: after rain (or in light rain) with a low sun shining, a partial bow opposite the sun; one end fades
  // out, it brightens and fades over ~6 min. Drawn on its own canvas, then laid on the sky with "screen".
  const bowC = document.createElement("canvas"); let bowT = -1, bowSide = 1, bowWas = 0;
  function drawRainbow(c, L, w, H, T) {
    const now = performance.now() / 1000, alt = L.s.alt, sunA = Math.min(1, L.SB[2] * 1.6);
    if (sky.rain > .25) bowWas = now;                                       // raining hard: remember when it eased
    const fresh = bowWas > 0 && now - bowWas < 360, light = sky.rain > .03 && sky.rain < .25;
    sky.bowG = null;   // 12-19 geometry for the pond reflection, set below when a bow shows
    const want = (/[?&]bow=1\b/.test(location.search) && alt > .02) || (fresh || light) && alt > .02 && alt < .7 && sunA > .15 && L.NIGHT < .2 && L.STORM < .4;
    if (want && bowT < 0) { bowT = now; bowSide = Math.random() < .5 ? -1 : 1; }
    if (!want && bowT >= 0 && now - bowT > 8) bowT = -1;
    if (bowT < 0) return;
    const life = now - bowT, k = Math.min(1, life / 25) * Math.min(1, fresh ? (360 - (now - bowWas)) / 90 : 1) * sunA * (1 - alt / .7);
    if (k < .01) return;
    if (bowC.width !== w || bowC.height !== H) { bowC.width = w; bowC.height = H; }
    const b = bowC.getContext("2d"); b.clearRect(0, 0, w, H);
    const cx = w * (.5 - (L.SB[0] - .5) * .6), cy = H * bandF(0) + alt * H * 1.2, R = Math.min(w * .46, Math.max(H * .5, cy - H * .18)), bw = R * .11;   // arc top sits inside the strip
    const cols = ["255,70,60", "255,150,50", "255,230,80", "90,220,110", "70,150,255", "150,90,230"];
    b.globalCompositeOperation = "lighter";
    cols.forEach((col, i) => { b.strokeStyle = `rgba(${col},${(.34 * k).toFixed(3)})`; b.lineWidth = bw / cols.length * 1.6;
      b.beginPath(); b.arc(cx, cy, R - i * bw / cols.length, Math.PI, 2 * Math.PI); b.stroke(); });
    b.globalCompositeOperation = "destination-in";                       // partial: one end fades away, soft top
    const g = b.createLinearGradient(cx - R, 0, cx + R, 0);
    g.addColorStop(bowSide > 0 ? 0 : 1, "rgba(0,0,0,1)"); g.addColorStop(.55, "rgba(0,0,0,.75)"); g.addColorStop(bowSide > 0 ? 1 : 0, "rgba(0,0,0,0)");
    b.fillStyle = g; b.fillRect(0, 0, w, H);
    c.save(); c.globalCompositeOperation = "screen"; c.filter = "blur(" + Math.max(1, bw * .06).toFixed(1) + "px)"; c.drawImage(bowC, 0, 0); c.restore();
    sky.bow = k;   // read by the check scripts
    sky.bowG = [k * bowSide, cx / w, (cy / H * ROWS() - EXR()) / sc.h, R / H * ROWS() / sc.h];   // strip px -> photo fractions
  }
  // 12-19 live pond mirror: a small copy of the drawn sky (V) on texture unit 8, mirrored by the water shader
  const MIRROR = !/[?&]mirror=0\b/.test(location.search) && !OFF.has("mirror-live"), MR = document.createElement("canvas"); let mirT = 0, mirG = null;
  function mirrorPut() {
    const V = E[2]; if (!mirG || !mirG.ph || !V.width || !V.height || !G.length || !G.every(g => g.nine)) return;
    const mw = Math.min(384, V.width), mh = Math.max(2, Math.round(V.height * mw / V.width));
    if (MR.width !== mw || MR.height !== mh) { MR.width = mw; MR.height = mh; }
    const m = MR.getContext("2d"); m.globalCompositeOperation = "copy"; m.drawImage(V, 0, 0, mw, mh);
    for (const g of G) g.put(8, MR);
    const bt = V.height - mirG.ph;   // V rows: strip (bt) then the photo's sky rows (ph = sky_photo_rows)
    sky.mirror = [+(location.search.match(/[?&]mirror_y=([\d.]+)/) || [])[1] || (sc.mirror_y ?? WTOP), bt / V.height, mirG.ph * sc.h / ((sc.sky_photo_rows || 1) * V.height), 1];
  }
  function drawBand(L, T) {
    const k = Math.min(LV.dpr || 1.5, devicePixelRatio || 1) * .75, w = Math.max(2, Math.round(SZ(band)[0] * k)), bh = Math.max(2, Math.round(SZ(band)[1] * k));
    if (band.width !== w || band.height !== bh) { band.width = w; band.height = bh; }
    const bt = Math.round(bh * (sc.sky_extend / (1 + sc.sky_extend)) / (sc.sky_extend / (1 + sc.sky_extend) + .003));   // strip without its .3% overlap
    const ph = px ? Math.max(1, Math.round(bt * PR)) : 0, H = bt + ph; mirG = { ph };
    const V = E[2]; if (V.width !== w || V.height !== H) { V.width = w; V.height = H; }
    const v = V.getContext("2d"); v.globalCompositeOperation = "source-over"; v.globalAlpha = 1; v.clearRect(0, 0, w, H);
    const snowy = sc.winter && (still.currentSrc || still.src || "").includes(sc.winter.split("/").pop());
    const sMask = snowy ? sMaskW() : sMaskS, rimImg = snowy ? rimW() : rimS;
    // (1) sky colour: the hour's gradient, greyer under cloud, storm grey
    const gcl = Math.min(1, sky.cloud * .85 + L.STORM * .3), grey = [.62, .65, .7].map(c => c * (1 - L.NIGHT * .9));
    v.drawImage(masked(E[0], w, H, c => {
      const g = c.createLinearGradient(0, 0, 0, H); g.addColorStop(0, rgb(mixc(L.SKYTOP, grey, gcl * .8))); g.addColorStop(1, rgb(mixc(L.SKYHOR, grey, gcl * .6)));
      c.fillStyle = g; c.fillRect(0, 0, w, H);
      if (L.STORM > .02) { c.fillStyle = `rgba(112,118,130,${(L.STORM * .6).toFixed(3)})`; c.fillRect(0, 0, w, H); }
    }), 0, 0);
    drawSun(v, L, w, H); drawMoon(v, L, w, H); drawRainbow(v, L, w, H, T);   // 12-18 behind the clouds and the branches
    // (2) clouds: true shape, larger up here, soft top, hazy toward the treeline
    const cloudShape = LV.clouds ? E[1] : null;
    if (LV.clouds) v.drawImage(masked(E[1], w, H, c => {
      const cv = LV.clouds.canvas, hz = Math.min(1, (sc.horizon || .1) * 1.25), s2 = w / cv.width * 2.2, dw = cv.width * s2, dh = cv.height * hz * s2;
      const top = H - dh; c.drawImage(cv, 0, 0, cv.width, cv.height * hz, (w - dw) / 2, top, dw, dh);
      const slate = Math.min(.42, L.STORM * .4 + sky.rain * .15);   // storm clouds are slate, not fair-weather white
      if (slate > .02) { c.globalCompositeOperation = "source-atop"; c.fillStyle = `rgba(58,64,80,${slate.toFixed(3)})`; c.fillRect(0, 0, w, H); }
      const gold = lowK(L.s.alt) * Math.min(1, Math.max(0, (L.s.alt + .1) / .1)) * (1 - L.STORM) * .8;   // 12-18 sunrise / sunset: lit from the sun's side
      if (gold > .02) { const sx = L.SB[0] * w, sy = H * bandF(L.s.alt), rg = c.createRadialGradient(sx, sy, 0, sx, sy, w * .9);
        rg.addColorStop(0, `rgba(255,178,92,${gold.toFixed(3)})`); rg.addColorStop(.45, `rgba(255,128,104,${(gold * .7).toFixed(3)})`); rg.addColorStop(1, `rgba(214,112,160,${(gold * .45).toFixed(3)})`);
        c.globalCompositeOperation = "source-atop"; c.fillStyle = rg; c.fillRect(0, 0, w, H); }
      if (L.NIGHT > .02) { c.globalCompositeOperation = "source-atop"; c.fillStyle = `rgba(14,18,34,${(L.NIGHT * (.62 - .3 * L.MOONL)).toFixed(3)})`; c.fillRect(0, 0, w, H); }
      const f = c.createLinearGradient(0, 0, 0, H), q = Math.max(0, top / H);   // soft top: no straight cut along the cloud band
      f.addColorStop(0, "rgba(0,0,0,1)"); f.addColorStop(Math.min(.98, q + .01), "rgba(0,0,0,1)"); f.addColorStop(Math.min(.99, q + dh / H * .4), "rgba(0,0,0,0)");
      f.addColorStop(1, "rgba(0,0,0,.25)");
      c.globalCompositeOperation = "destination-out"; c.fillStyle = f; c.fillRect(0, 0, w, H);
    }), 0, 0);
    // (3) Milky Way + stars on clear nights (before the tints, so strip and photo rows dim alike)
    const clear = Math.max(0, 1 - sky.cloud * 1.4) * (1 - sky.rain) * (1 - L.STORM);
    const gal = hasGx && gxImg ? L.NIGHT * clear * (1 - .5 * L.MOONL) : 0, sa = Math.max(L.NIGHT, .8 * Math.max(0, (sky.solar || 0) - .6) / .4) * clear;   // 12-19 stars at solar totality
    if (gal > .01 || sa > .02) {
      v.globalCompositeOperation = "lighter";
      v.drawImage(masked(E[0], w, H, c => {
        if (gal > .01) { c.globalAlpha = Math.min(1, gal * 1.5); c.drawImage(galaxyLit(w, H), 0, 0); c.globalAlpha = 1; }
        for (const [sx, sy, sb, sp] of stars) {
          const tw = .65 + .35 * Math.sin(T * (1 + sb) + sp);
          c.fillStyle = `rgba(235,240,255,${Math.min(1, 1.5 * sa * sb * tw * (1 - sy * .6)).toFixed(3)})`; c.fillRect(sx * w, sy * H * .9, 1.4, 1.4);
        }
      }), 0, 0);
      v.globalCompositeOperation = "source-over";
    }
    skyLife(v, L, w, H, T);   // 12-18 birds + contrails, in front of the clouds, behind the branches
    const mt = stage._meteor;                           // shooting star (living.js times it), behind the branches
    if (mt && mt.u < 1 && sa > .02) {   // only on a clear night (a storm right after one kept the last streak)
      const at = q => [(mt.x + mt.dx * q) * w, (mt.y + mt.dy * q) * H], [hx, hy] = at(mt.u), [tx, ty] = at(Math.max(0, mt.u - .35)), al = Math.sin(mt.u * Math.PI);
      const g = v.createLinearGradient(tx, ty, hx, hy); g.addColorStop(0, "rgba(255,255,255,0)"); g.addColorStop(1, `rgba(238,244,255,${(.95 * al).toFixed(3)})`);
      v.strokeStyle = g; v.lineWidth = 1.6; v.lineCap = "round"; v.beginPath(); v.moveTo(tx, ty); v.lineTo(hx, hy); v.stroke();
    }
    // (4) the trees and overhanging branches, their own piece on top
    const tr0 = snowy ? tW() : tS, tr = ok(tr0) ? swayed(tr0, T) : null; if (tr) v.drawImage(tr, 0, 0, w, H); sunCover(tr, L, H); moonCover(tr, L, H);
    branchReflect(ok(brImg) ? brImg : ok(tr0) ? tr0 : null, T);   // 12-18 still layer: the sway tiles made stair-step edges
    // 12-18 the picture's top edge sits on a fraction of a pixel (211.79 px on a 1600 x 900 view): its first screen
    // row was half black stage, a thin dark line along the cut (probe: seam_probe.py). The strip's overlap rows are now
    // solid: the strip's last row carried down (the crowns' base, or sky), the tree layer laid back over it. (First try
    // pasted the picture's own top rows there: they came out blue-grey, a light line under the crowns.)
    const oh = bh - bt;
    if (oh > 0) { const P = E[7] || (E[7] = off()); if (P.width !== w || P.height !== oh) { P.width = w; P.height = oh; }
      const pp = P.getContext("2d"); pp.globalCompositeOperation = "copy"; pp.drawImage(V, 0, bt - 1, w, 1, 0, 0, w, oh);
      v.globalCompositeOperation = "source-over"; v.drawImage(P, 0, bt);
      if (tr) { const sh = tr.height, k2 = sh / H; v.drawImage(tr, 0, bt * k2, tr.width, oh * k2, 0, bt, w, oh); } }
    // tints by hand on the whole sky piece (strip and photo rows alike; .skyp sits above the page tints)
    const tm = body.dataset.time, nightA = tm === "night" ? parseFloat(body.style.getPropertyValue("--night") || getComputedStyle(body).getPropertyValue("--night")) || .42 : 0;
    const A = E[3]; if (A.width !== w || A.height !== H) { A.width = w; A.height = H; }
    const ax = A.getContext("2d"); ax.globalCompositeOperation = "copy";   // the piece's shape: open sky + the tree layer
    if (ok(sMask)) ax.drawImage(sMask, 0, 0, w, H); else { ax.fillStyle = "#fff"; ax.fillRect(0, 0, w, H); }
    ax.globalCompositeOperation = "source-over"; if (tr) ax.drawImage(tr, 0, 0, w, H); if (oh > 0) { ax.fillStyle = "#fff"; ax.fillRect(0, bt, w, oh); }
    v.globalCompositeOperation = "multiply";
    if (tm === "evening") { const g = v.createLinearGradient(0, 0, 0, H); g.addColorStop(0, "rgba(255,154,92,.4)"); g.addColorStop(1, "rgba(255,154,92,.4)"); v.fillStyle = g; v.fillRect(0, 0, w, H); }
    if (nightA) { v.globalAlpha = nightA; v.fillStyle = "#1c2b55"; v.fillRect(0, 0, w, H); v.globalAlpha = 1; }
    if (body.dataset.weather === "cloudy" || body.dataset.weather === "rain") { v.globalAlpha = .45; v.fillStyle = "#6d7680"; v.fillRect(0, 0, w, H); v.globalAlpha = 1; }
    if (L.STORM > .02) { v.globalAlpha = Math.min(.5, L.STORM * .45); v.fillStyle = "#5a5f6e"; v.fillRect(0, 0, w, H); v.globalAlpha = 1; }   // storm light on the branches too
    if (body.dataset.weather === "wind") { v.globalAlpha = .2; v.fillStyle = "#8a949e"; v.fillRect(0, 0, w, H); v.globalAlpha = 1; }
    v.globalCompositeOperation = "soft-light";                   // the same tints the page lays over the picture (living.css)
    if (tm === "morning") { const g = v.createLinearGradient(0, 0, w * .35, H); g.addColorStop(0, "rgba(255,217,168,.33)"); g.addColorStop(.6, "rgba(255,255,255,0)"); v.fillStyle = g; v.fillRect(0, 0, w, H); }
    if (body.dataset.season === "winter") { v.fillStyle = "rgba(207,227,255,.33)"; v.fillRect(0, 0, w, H); }
    if (LV.flash > .03 && cloudShape) {
      const F = E[4] || (E[4] = off()); if (F.width !== w || F.height !== H) { F.width = w; F.height = H; }
      const f = F.getContext("2d"); f.globalCompositeOperation = "copy"; f.drawImage(cloudShape, 0, 0);
      const cx = (LV.flashX ?? .5) * w, rg = f.createRadialGradient(cx, H * .7, 0, cx, H * .7, w * .38);
      rg.addColorStop(0, "rgba(235,240,255,1)"); rg.addColorStop(.45, "rgba(190,200,240,.55)"); rg.addColorStop(1, "rgba(160,170,220,0)");
      f.globalCompositeOperation = "source-in"; f.fillStyle = rg; f.fillRect(0, 0, w, H);
      v.globalCompositeOperation = "screen"; v.globalAlpha = Math.min(1, LV.flash * 1.3); v.drawImage(F, 0, 0); v.globalAlpha = 1;
    }
    if (rx) { const U = E[5] || (E[5] = off()); if (U.width !== w || U.height !== H) { U.width = w; U.height = H; }
      const ux = U.getContext("2d"); ux.globalCompositeOperation = "copy"; ux.drawImage(V, 0, 0); }   // uncut sky, for the rim
    v.globalCompositeOperation = "destination-in"; v.drawImage(A, 0, 0);   // tints only on the piece, the photo trees stay clear
    v.globalCompositeOperation = "source-over";
    const x = bx; x.globalCompositeOperation = "copy"; x.drawImage(V, 0, 0, w, bh, 0, 0, w, bh);
    if (LV.flash > .03 && bolt) {                       // lightning bolt in the strip (the flash itself is the CSS --flash)
      x.globalCompositeOperation = "screen"; x.strokeStyle = `rgba(245,248,255,${Math.min(1, LV.flash * 1.4).toFixed(3)})`; x.lineWidth = 2.2; x.shadowColor = "rgba(190,200,255,.9)"; x.shadowBlur = 14;
      x.beginPath(); bolt.forEach(([bxp, byp], i) => i ? x.lineTo(bxp * w, byp * bh) : x.moveTo(bxp * w, byp * bh)); x.stroke(); x.shadowBlur = 0;
    }
    x.globalCompositeOperation = "source-over";
    if (px) {
      const pw = Math.max(2, Math.round(SZ(skyp)[0] * k)), phh = Math.max(1, Math.round(SZ(skyp)[1] * k));
      if (skyp.width !== pw || skyp.height !== phh) { skyp.width = pw; skyp.height = phh; }
      px.globalCompositeOperation = "copy"; px.drawImage(V, 0, bt, w, ph, 0, 0, pw, phh); px.globalCompositeOperation = "source-over";
      if (rx && ok(rimImg)) {
        if (skyr.width !== pw || skyr.height !== phh) { skyr.width = pw; skyr.height = phh; }
        rx.globalCompositeOperation = "copy"; rx.drawImage(E[5], 0, bt, w, ph, 0, 0, pw, phh);
        rx.globalCompositeOperation = "destination-in"; rx.drawImage(rimImg, 0, 0, pw, phh); rx.globalCompositeOperation = "source-over";
      }
    }
  }

  function draw(T, L) {
    const frozen = body.dataset.season === "winter" || body.dataset.weather === "snow" ? 1 : 0;
    const vids = [...stage.querySelectorAll("video.patch")];
    const rects = tileRects(), flat = new Float32Array(16); rects.forEach((r, i) => flat.set(r, i * 4));
    const rg = new Float32Array(32), list = (LV.rings || []).filter(r => r.u != null).slice(-8), nr = list.length;
    list.forEach((r, i) => rg.set([r.x, r.y, r.u, r.a * Math.min(1, (1 - r.a) * 5) * (r.m ? Math.min(1.5, r.m / 40) : 1)], i * 4));   // eases in, then fades as it spreads
    if (cloudsDirty && LV.clouds) G.forEach(g2 => g2.put(6, LV.clouds.canvas));   // once per draw (was 4x, inside the loop)
    G.forEach(({ gl, U }, mode) => {
      const cv = gl.canvas; fit(cv); gl.viewport(0, 0, cv.width, cv.height);
      gl.uniform1f(U.T, T); gl.uniform1f(U.CLOUD, sky.cloud); gl.uniform1f(U.SUP, sky.sunUp * (1 - sky.rain)); gl.uniform1f(U.WIND, calm ? 0 : sky.wind); gl.uniform1f(U.RAIN, calm ? 0 : sky.rain);
      gl.uniform1f(U.WET, sky.wet); gl.uniform1f(U.FROZEN, frozen); gl.uniform1f(U.ASP, sc.w / sc.h);
      gl.uniform1f(U.WTOP, WTOP); gl.uniform1f(U.MODE, mode); gl.uniform4fv(U.SUN, [L.SUN[0], L.SUN[1], L.SUN[2] * (1 - .9 * (sky.solar || 0)), L.SUN[3]]); gl.uniform4fv(U.MOON, L.MOON); gl.uniform4fv(U.RB, !OFF.has("reflect-sky") && sky.bowG || [0, 0, 0, 1]); gl.uniform1f(U.LUN, OFF.has("reflect-sky") ? 0 : sky.lunar || 0); gl.uniform1f(U.PAWK, OFF.has("catpaws") ? 0 : 1); gl.uniform4fv(U.MIR, sky.mirror || [0, 0, 1, 0]); gl.uniform4fv(U.JET, sky.jet || [0, 0, 0, 0]);
      gl.uniform4fv(U.TI, flat); gl.uniform1i(U.NT, rects.length); gl.uniform4fv(U.RG, rg); gl.uniform1i(U.NR, nr); gl.uniform3fv(U.SKY, skyCol);
      gl.uniform1f(U.GLINT, TUNE.glint); gl.uniform1f(U.SPARK, TUNE.sparkle_speed); gl.uniform1f(U.VCLAMP, TUNE.video_clamp);
      gl.uniform1f(U.SKR, band && px ? (sc.sky_photo_rows || 0) / sc.h : 0); gl.uniform1f(U.HZ, L.HZ); gl.uniform1f(U.STORM, L.STORM); gl.uniform1f(U.SKYK, L.SKYK); gl.uniform1f(U.MSV, band ? 0 : L.MSV);
      gl.uniform1f(U.MOONL, L.MOONL); gl.uniform1f(U.NIGHT, L.NIGHT); gl.uniform1f(U.FLASH, Math.min(1, (LV.flash || 0) * (LV.flashK ?? 1)));
      gl.uniform1f(U.GAL, hasGx && !sky.mirror ? L.NIGHT * Math.max(0, 1 - sky.cloud * 1.6) * (1 - sky.rain) * (1 - .5 * L.MOONL) * (1 - L.STORM) : 0); gl.uniform3fv(U.SKYTOP, L.SKYTOP); gl.uniform3fv(U.SKYHOR, L.SKYHOR);
      gl.uniform4fv(U.MS, band ? [L.MS[0], photoY(L.m.alt), L.MS[2], L.MS[3]] : L.MS); gl.uniform4fv(U.SB, band ? [L.SB[0], photoY(L.s.alt), L.SB[2] * (1 - .85 * cov) * (1 - .9 * (sky.solar || 0)), L.SB[3]] : L.SB);   // 12-18 flare + halo aimed at the strip's sun / moon
      gl.uniform1f(U.VMIX, TUNE.video_mix * (LV.vfade ?? 1)); gl.uniform1f(U.SWAY, TUNE.sway); gl.uniform1f(U.TRS, sc.treemap ? 1 : 0); gl.uniform1f(U.RIP, TUNE.ripple);
      if (mode === 0) vids.slice(0, 2).forEach((vd, i) => { if (vd.readyState >= 2) G[0].put(3 + i, vd); });
      gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
    });
  }
  const WIND_WORD = w => w < .12 ? "still" : w < .35 ? "light air" : w < .6 ? "breezy" : w < .8 ? "windy, plants swaying" : "gusty, heavy sway";
  function report(L) {
    if (!out) return;
    const wet = sky.wet < .03 ? "dry" : `wet ${Math.round(sky.wet * 100)} %` + (sky.rain > .1 ? ", soaking" : ", drying");
    const sunDeg = Math.round(L.s.alt / rad), mph = sky.mph != null ? ` (${Math.round(sky.mph)} mph)` : "";
    const moon = `moon ${Math.round(L.ph.f * 100)} % ${L.ph.waxing ? "waxing" : "waning"} ${PHASE(L.ph.f)}` + (L.m.alt > 0 ? ", up" : ", below horizon");
    out.textContent = (sky.ff ? `Fast-forward: ${Math.round(sky.ff.t)} weather min. ` : sky.live ? "Live. " : "Pinned. ") +
      `Wind: ${WIND_WORD(sky.wind)}${mph}. Rain ${Math.round(sky.rain * 100)} %. Ground ${wet}. ` +
      `Sun ${sunDeg}° ${sunDeg > 0 ? "up" : "down"}, ${moon}.`;
  }

  let lastCloud = 0, last = performance.now(), lastSave = 0, lastRep = 0, lastDraw = 0, frameMs = 16.7, lastTs0 = performance.now();
  function tick(ts) {
    const dt = Math.min(.5, (ts - last) / 1000); last = ts;
    step(dt * sky.speed); ffTick(dt * sky.speed); easeHour(dt);
    frameMs += ((ts - lastTs0) - frameMs) * .05; lastTs0 = ts;
    const L = lights(now()); sky.sunDeg = L.s.alt / rad;
    if (ts - lastRep > 1000) { report(L); autoTime(L); lastRep = ts; }
    if (ts - lastSave > 15000) { save(); lastSave = ts; }
    // 12-17 fluid pass: draw every display frame (was 30 fps: sway and glints judder at 60 Hz); a device that
    // cannot keep up (frames > 22 ms on average) drops to 30 fps. Clouds repaint at 30 fps (was 10: visible steps).
    const gap = calm ? 3000 : frameMs > 22 ? 33 : 0;
    if (LV.clouds && ts - lastCloud > (calm ? 3000 : 33)) {
      LV.clouds.update(calm ? 0 : (ts - lastCloud) / 1000 * sky.speed, sky, body.dataset.weather, body.dataset.time, sc.horizon || .1);
      lastCloud = ts; cloudsDirty = true;
    }
    // night tint follows the moon: new moon = dark (.88), full moon high in a clear sky = lighter (.6)
    body.style.setProperty("--night", (.42 - .12 * L.MOONL).toFixed(3));   // 12-18 Jason "so dark I can't see": was .88 - .28
    if (ready && G.length && ts - lastDraw >= gap) { draw(calm ? 0 : ts / 1000, L); cloudsDirty = false; lastDraw = ts; }
    lightning(ts);
    if (band && (!band.drawn || ts - band.drawn > (calm ? 3000 : 33))) { drawBand(L, ts / 1000); band.drawn = ts;
      if (MIRROR && (!mirT || ts - mirT > 66)) { mirT = ts; mirrorPut(); } }
    requestAnimationFrame(tick);
  }
  feed(); setInterval(feed, 10 * 60000);
  requestAnimationFrame(tick);
});
