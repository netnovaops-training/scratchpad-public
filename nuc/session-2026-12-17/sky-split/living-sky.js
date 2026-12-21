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
  const sc = LV.scene, body = LV.root, stage = LV.stage;
  const glb = stage && stage.querySelector(".glb"), gll = stage && stage.querySelector(".gll");
  const still = stage && stage.querySelector(".base"), out = LV.skyLine;
  if (!sc || !glb || !gll) return;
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
    sky.tw = mph != null ? Math.min(1, mph / 25) : t[0]; sky.tc = t[1]; sky.tr = t[2];
  }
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
    ease("wind", sky.tw, TAU.wind); ease("cloud", sky.tc, TAU.cloud); ease("rain", sky.tr, TAU.rain);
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
    const U = {}; for (const k of ["B", "F", "Wt", "V0", "V1", "S", "C", "M", "HZ", "STORM", "SKYK", "MSV", "MOONL", "NIGHT", "SKYTOP", "SKYHOR", "MS", "SB", "GLINT", "SPARK", "VCLAMP", "VMIX", "SWAY", "RIP", "SUP", "CLOUD", "T", "WIND", "RAIN", "WET", "FROZEN", "ASP", "WTOP", "MODE", "SUN", "MOON", "TI", "NT", "RG", "NR", "SKY", "G", "GAL"])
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

  const load = src => new Promise(ok => { if (!src) return ok(null); const i = new Image(); i.onload = () => ok(i); i.onerror = () => ok(null); i.src = src; });
  let skyCol = [.7, .75, .8], ready = false, hasGx = false, gxImg = null;
  async function textures() {
    const [b, f, w, sp, mo] = await Promise.all([load(still.currentSrc || still.src), load(sc.foliage), load(sc.water), load(sc.skypack), load(LV.engine + "moon.png")]);
    if (!b) return;
    const c = document.createElement("canvas"); c.width = 32; c.height = 4;      // sky colour = top band average
    const x = c.getContext("2d"); x.drawImage(b, 0, 0, b.width, b.height * .12, 0, 0, 32, 4);
    const px = x.getImageData(0, 0, 32, 4).data; let s = [0, 0, 0];
    for (let i = 0; i < px.length; i += 4) { s[0] += px[i]; s[1] += px[i + 1]; s[2] += px[i + 2]; }
    skyCol = s.map(v => v / (px.length / 4) / 255);
    const blank = document.createElement("canvas"); blank.width = blank.height = 1;
    const gx = await load(LV.engine + "galaxy-" + (body.dataset.season || "summer") + ".webp");   // 12-18 clear-night Milky Way
    for (const g of G) { g.put(0, b); g.put(1, f || blank); g.put(2, w || blank); g.put(5, sp || blank); g.put(7, mo || blank); if (g.nine) g.put(8, gx || blank); hasGx = !!gx; }
    gxImg = gx;
    ready = true;
  }
  if (G.length) { still.addEventListener("load", textures); if (still.complete && still.src) textures(); }

  // live-tune (12-17 Jason: "fix on the fly ... without a re-render"): tune.json next to the page, read every minute.
  // Edit it on the NUC, refresh the page: no video, no GPU, nothing rebuilt.
  const TUNE = { glint: 1, sparkle_speed: 1, video_clamp: .07, video_mix: 1, sway: 1, ripple: 1 };
  async function tune() {
    try { const r = await fetch(LV.tune, { cache: "no-cache" }); if (r.ok) Object.assign(TUNE, await r.json()); } catch (e) { /* defaults */ }
  }
  tune(); setInterval(tune, 60000);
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
    const k = Math.min(LV.dpr || 1.5, devicePixelRatio || 1), w = Math.round(cv.clientWidth * k), hh = Math.round(cv.clientHeight * k);
    if (cv.width !== w || cv.height !== hh) { cv.width = w; cv.height = hh; }
  }
  let cloudsDirty = false;
  // 12-18 lightning in heavy rain: every 6-20 s a double flash (CSS --flash over the whole picture) and, in the sky
  // strip, a forked bolt; none in reduced motion
  let flashAt = -1e9, nextBolt = 4000, bolt = null;
  function lightning(ts) {
    if (!calm && sky.rain > .55 && ts > nextBolt) {
      flashAt = ts; nextBolt = ts + 6000 + Math.random() * 14000;
      let x = .15 + Math.random() * .7, y = 0; bolt = [[x, 0]];
      while (y < .95) { y += .06 + Math.random() * .1; x += (Math.random() - .5) * .06; bolt.push([x, Math.min(1, y)]); }
    }
    const t = (ts - flashAt) / 1000;
    LV.flash = t < 1.2 ? Math.exp(-t * 11) + (t > .16 ? .75 * Math.exp(-(t - .16) * 8) : 0) : 0;
    body.style.setProperty("--flash", Math.min(1, LV.flash).toFixed(3));
  }
  // 12-18 sky strip above the picture (scene sky_extend): painted on a small 2D canvas, ~30 fps
  const band = stage.querySelector(".skyx"), bx = band && band.getContext("2d");
  const stars = Array.from({ length: 260 }, () => [Math.random(), Math.random() ** 1.4, .3 + Math.random() * .7, Math.random() * 6.3]);
  const rgb = (a, al = 1) => `rgba(${a.map(v => Math.round(Math.max(0, Math.min(1, v)) * 255)).join(",")},${al})`;
  const bandImg = n => { if (!n) return null; const i = new Image(); i.src = n; return i; };
  const bPic = bandImg(sc.sky_band), bWin = bandImg(sc.sky_band_winter), bMaskS = bandImg(sc.sky_band_mask), bMaskW = bandImg(sc.sky_band_mask_winter) || bMaskS;
  let bMask = bMaskS;
  const off = () => document.createElement("canvas"), E = [off(), off()];
  function masked(c, w, h, fn) {                         // draw fn() into an offscreen canvas, keep only the open sky
    if (c.width !== w || c.height !== h) { c.width = w; c.height = h; }
    const x = c.getContext("2d"); x.globalCompositeOperation = "source-over"; x.clearRect(0, 0, w, h); fn(x);
    if (bMask && bMask.complete && bMask.naturalWidth) { x.globalCompositeOperation = "destination-in"; x.drawImage(bMask, 0, 0, w, h); }
    x.globalCompositeOperation = "source-over"; return c;
  }
  function drawBand(L, T) {
    const k = Math.min(LV.dpr || 1.5, devicePixelRatio || 1) * .75, w = Math.max(2, Math.round(band.clientWidth * k)), h = Math.max(2, Math.round(band.clientHeight * k));
    if (band.width !== w || band.height !== h) { band.width = w; band.height = h; }
    const x = bx, snowy = sc.winter && (still.currentSrc || still.src || "").includes(sc.winter.split("/").pop());
    const pic = snowy && bWin ? bWin : bPic; bMask = snowy && bWin ? bMaskW : bMaskS;
    x.globalCompositeOperation = "source-over"; x.globalAlpha = 1;
    if (pic && pic.complete && pic.naturalWidth) x.drawImage(pic, 0, 0, w, h); else { x.fillStyle = rgb(L.SKYHOR); x.fillRect(0, 0, w, h); }
    // the hour's sky colour over the painted daytime sky: sunrise / sunset glow, night blue, storm grey
    const a = Math.min(.95, L.SKYK * .7 + L.NIGHT * .85 + L.STORM * .55);
    if (a > .01) x.drawImage(masked(E[0], w, h, c => {
      const g = c.createLinearGradient(0, 0, 0, h); g.addColorStop(0, rgb(L.SKYTOP, a)); g.addColorStop(1, rgb(L.SKYHOR, a));
      c.fillStyle = g; c.fillRect(0, 0, w, h);
      if (L.STORM > .02) { c.fillStyle = `rgba(112,118,130,${(L.STORM * .6).toFixed(3)})`; c.fillRect(0, 0, w, h); }
    }), 0, 0);
    if (LV.clouds) x.drawImage(masked(E[1], w, h, c => {   // clouds: true shape, larger up here, fading into the haze at the treeline
      const cv = LV.clouds.canvas, hz = Math.min(1, (sc.horizon || .1) * 1.25), s2 = w / cv.width * 1.7, dw = cv.width * s2, dh = cv.height * hz * s2;
      c.drawImage(cv, 0, 0, cv.width, cv.height * hz, (w - dw) / 2, h * .95 - dh, dw, dh);
      const top = h * .95 - dh, f = c.createLinearGradient(0, 0, 0, h);   // soft top edge and haze toward the treeline
      f.addColorStop(0, "rgba(0,0,0,1)"); f.addColorStop(Math.max(.01, Math.min(.5, (top + dh * .18) / h)), "rgba(0,0,0,0)");
      f.addColorStop(.7, "rgba(0,0,0,0)"); f.addColorStop(1, "rgba(0,0,0,.85)");
      c.globalCompositeOperation = "destination-out"; c.fillStyle = f; c.fillRect(0, 0, w, h);
    }), 0, 0);
    const tm = body.dataset.time, nightA = tm === "night" ? parseFloat(getComputedStyle(body).getPropertyValue("--night")) || .42 : 0;
    x.globalCompositeOperation = "multiply";            // the same tints as the picture below
    if (tm === "evening") { x.fillStyle = "rgba(255,170,120,.5)"; x.fillRect(0, 0, w, h); }
    if (nightA) { x.globalAlpha = nightA; x.fillStyle = "#1c2b55"; x.fillRect(0, 0, w, h); x.globalAlpha = 1; }
    if (L.NIGHT > .3) { x.globalAlpha = .35 * L.NIGHT; x.fillStyle = "#2a3550"; x.fillRect(0, 0, w, h); x.globalAlpha = 1; }   // trees go dark at night
    const clear = Math.max(0, 1 - sky.cloud * 1.4) * (1 - sky.rain) * (1 - L.STORM);
    const gal = hasGx && gxImg ? L.NIGHT * clear * (1 - .5 * L.MOONL) : 0, sa = L.NIGHT * clear;
    if (gal > .01 || sa > .02) {
      x.globalCompositeOperation = "screen";
      x.drawImage(masked(E[0], w, h, c => {
        if (gal > .01) { c.globalAlpha = Math.min(1, gal * 1.15); c.drawImage(gxImg, 0, -h * .1, w, h * 1.25); c.globalAlpha = 1; }
        for (const [sx, sy, sb, sp] of stars) {
          const tw = .65 + .35 * Math.sin(T * (1 + sb) + sp);
          c.fillStyle = `rgba(235,240,255,${(sa * sb * tw * (1 - sy * .6)).toFixed(3)})`; c.fillRect(sx * w, sy * h * .85, 1.3, 1.3);
        }
      }), 0, 0);
    }
    if (LV.flash > .03) {                               // lightning: the sky lights up, the bolt shows in it
      x.globalCompositeOperation = "screen"; x.fillStyle = `rgba(200,210,255,${(.55 * Math.min(1, LV.flash)).toFixed(3)})`; x.fillRect(0, 0, w, h);
      if (bolt) { x.strokeStyle = `rgba(245,248,255,${Math.min(1, LV.flash * 1.4).toFixed(3)})`; x.lineWidth = 2.2; x.shadowColor = "rgba(190,200,255,.9)"; x.shadowBlur = 14;
        x.beginPath(); bolt.forEach(([px, py], i) => i ? x.lineTo(px * w, py * h) : x.moveTo(px * w, py * h)); x.stroke(); x.shadowBlur = 0; }
    }
    x.globalCompositeOperation = "source-over";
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
      gl.uniform1f(U.WTOP, WTOP); gl.uniform1f(U.MODE, mode); gl.uniform4fv(U.SUN, L.SUN); gl.uniform4fv(U.MOON, L.MOON);
      gl.uniform4fv(U.TI, flat); gl.uniform1i(U.NT, rects.length); gl.uniform4fv(U.RG, rg); gl.uniform1i(U.NR, nr); gl.uniform3fv(U.SKY, skyCol);
      gl.uniform1f(U.GLINT, TUNE.glint); gl.uniform1f(U.SPARK, TUNE.sparkle_speed); gl.uniform1f(U.VCLAMP, TUNE.video_clamp);
      gl.uniform1f(U.HZ, L.HZ); gl.uniform1f(U.STORM, L.STORM); gl.uniform1f(U.SKYK, L.SKYK); gl.uniform1f(U.MSV, L.MSV);
      gl.uniform1f(U.MOONL, L.MOONL); gl.uniform1f(U.NIGHT, L.NIGHT);
      gl.uniform1f(U.GAL, hasGx ? L.NIGHT * Math.max(0, 1 - sky.cloud * 1.6) * (1 - sky.rain) * (1 - .5 * L.MOONL) * (1 - L.STORM) : 0); gl.uniform3fv(U.SKYTOP, L.SKYTOP); gl.uniform3fv(U.SKYHOR, L.SKYHOR);
      gl.uniform4fv(U.MS, L.MS); gl.uniform4fv(U.SB, L.SB);
      gl.uniform1f(U.VMIX, TUNE.video_mix * (LV.vfade ?? 1)); gl.uniform1f(U.SWAY, TUNE.sway); gl.uniform1f(U.RIP, TUNE.ripple);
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
    if (band && (!band.drawn || ts - band.drawn > (calm ? 3000 : 33))) { drawBand(L, ts / 1000); band.drawn = ts; }
    requestAnimationFrame(tick);
  }
  feed(); setInterval(feed, 10 * 60000);
  requestAnimationFrame(tick);
});
