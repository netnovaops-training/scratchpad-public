/* screen.js - /screen house screensaver (2026-12-17, Jason: "streaming screensaver with radio", "random other
   variations so they don't get stale", "blend ... sound unpredictable", "nothing loud or distracting").
   Scene = theme + season + time + weather, from live weather (Open-Meteo, no key) or pinned in Settings.
   Picture: a random matching video loop (never the same one twice in a row), cross-faded every 6-12 min from a
   random start point; no matching video -> AI art slideshow with CSS rain/snow. Sound: Web Audio mixer, one or two
   "bed" clips looping plus quiet random layers (fade in/out at random times, volumes, pan and muffle for distance),
   never more than 2 layers at once; thunder layers flash the screen. Radio: <audio>, next station on error.
   Data: media/index.json (build_screen_index.py). Settings saved in localStorage "screen.v1". */
(() => {
  const $ = (id) => document.getElementById(id);
  const MEDIA = "media/";
  const THEMES = [["garden", "Garden"], ["beach", "Beach"], ["travel", "Travel"], ["city", "City traffic"], ["cyber", "Cyberpunk"], ["steampunk", "Steampunk"]];
  // 12-18 Jason: "don't use anybody's location by default unless they enable it": no default city. Without a saved
  // location (Settings > Weather > Use this device's location) there is no live weather: clear sky, time from the clock.
  const S = Object.assign({ theme: "garden", mode: "live", season: "summer", time: "day", wx: "clear", pollen: "auto", group: "Theme mix",
    mVol: 45, aVol: 55, mMute: false, aMute: false, amb: true, pic: "auto", loc: null,
    wall: "live", chan: "outside:ivy-pond", art: "shuffle", tv: "modern", res: "auto", fit: "whole", bri: 100 }, JSON.parse(localStorage.getItem("screen.v1") || "{}"));
  const save = () => localStorage.setItem("screen.v1", JSON.stringify(S));
  const rnd = (a, b) => a + Math.random() * (b - a);
  const pick = (arr) => arr[Math.floor(Math.random() * arr.length)];
  let IDX = null, live = { season: "summer", time: "day", wx: "clear", text: "" }, wxNow = null;
  window.ScreenWX = () => wxNow;   // 12-18: living-screen.js (the Outside frame) reads this through window.parent
  // 12-18 audit: index.json is loaded once, as a promise both Start and the init below await. A failed or partial
  // read (it is rewritten in place) used to stop the whole page; now it starts empty (no radio, no sounds) and tries
  // once more after 30 s, then starts the radio and sounds if Start was already tapped.
  const loadIdx = async () => { const r = await fetch(MEDIA + "index.json", { cache: "no-cache" }); if (!r.ok) throw r.status; return r.json(); };
  const idxReady = loadIdx().catch(() => {
    setTimeout(() => loadIdx().then((j) => { IDX = j; if (ctx) { startBeds(); playRadio(false); } }).catch(() => {}), 30e3);
    return { sounds: [], stations: {}, videos: [], art: [] };
  });

  /* ---------- scene ---------- */
  const seasonOf = (d) => ["winter", "winter", "spring", "spring", "spring", "summer", "summer", "summer", "autumn", "autumn", "autumn", "winter"][d.getMonth()];
  function scene() { return S.mode === "live" ? live : { season: S.season, time: S.time, wx: S.wx }; }
  async function refreshWeather() {
    const loc = S.loc;
    if (!loc) {
      const now = new Date(), h = now.getHours();
      live = { season: seasonOf(now), time: h < 6 || h >= 20 ? "night" : h >= 17 ? "evening" : "day", wx: "clear",
        text: "Location off: no live weather" };
      wxNow = null; return;
    }
    try {
      const u = `https://api.open-meteo.com/v1/forecast?latitude=${loc.lat.toFixed(2)}&longitude=${loc.lon.toFixed(2)}` +
        "&current=temperature_2m,weather_code,wind_speed_10m,is_day,cloud_cover,relative_humidity_2m&daily=sunset,precipitation_sum&past_days=2&timezone=auto&temperature_unit=fahrenheit&wind_speed_unit=mph";
      const r = await fetch(u, { signal: AbortSignal.timeout(15e3) }); if (!r.ok) throw new Error("weather " + r.status);
      const j = await r.json(), c = j.current, code = c.weather_code;
      let wx = "clear";
      if ([95, 96, 99].includes(code)) wx = code === 95 ? "storm" : "hail";
      else if ((code >= 51 && code <= 67) || (code >= 80 && code <= 82)) wx = "rain";
      else if ((code >= 71 && code <= 77) || code === 85 || code === 86) wx = "snow";
      else if (c.wind_speed_10m >= 22) wx = "wind";
      const now = new Date(), di = Math.max(0, j.daily.time.indexOf(c.time.slice(0, 10))), sunset = new Date(j.daily.sunset[di]);   // past_days: today is not [0]
      const time = !c.is_day ? "night" : (sunset - now < 90 * 60e3 && sunset > now ? "evening" : "day");
      // 12-18: words the Living engine's sky understands (living-sky.js word()), read by the Outside frame
      const icon = wx === "storm" || wx === "hail" ? "thunderstorm" : wx === "rain" ? "rain" : wx === "snow" ? "snow"
        : (code === 45 || code === 48 || c.cloud_cover >= 85) ? "overcast" : c.cloud_cover >= 30 ? "partly cloudy" : "clear";
      wxNow = { icon, mph: c.wind_speed_10m, lat: loc.lat, lng: loc.lon, pollen: pollenGuess(now, c, wx, j.daily.precipitation_sum.slice(Math.max(0, di - 2), di + 1)) };
      live = { season: seasonOf(now), time, wx, text: `${Math.round(c.temperature_2m)}°  ${wx === "clear" ? (icon === "overcast" ? "cloudy" : icon === "partly cloudy" ? "partly cloudy" : c.is_day ? "clear" : "clear night") : wx}  ·  ${loc.name}` };
    } catch (e) { const h = new Date().getHours();   // offline: keep the last weather, but let the clock move day/evening/night
      live = Object.assign({}, live, { season: seasonOf(new Date()), time: h < 6 || h >= 20 ? "night" : h >= 17 ? "evening" : "day", text: "Weather unavailable" }); }
  }

  // 12-18 pollen estimate from the weather (no pollen feed exists for free in the US): a guess that moves the way
  // pollen does - high on warm, dry, breezy spring days, low after rain and in the cold.
  function pollenGuess(now, c, wx, rainDays) {
    const m = now.getMonth(), t = c.temperature_2m, mph = c.wind_speed_10m;
    let p = m >= 2 && m <= 4 ? 1 : m >= 5 && m <= 6 ? .7 : m >= 7 && m <= 9 ? .5 : m === 10 ? .35 : 0;
    p *= Math.max(0, Math.min(1, (t - 45) / 17));
    if (wx === "rain" || wx === "storm" || wx === "hail") p *= .2; else if (rainDays.reduce((a, b) => a + (b || 0), 0) > 5) p *= .5;
    if (c.relative_humidity_2m > 85) p *= .7;
    if (mph >= 5 && mph <= 20) p = Math.min(1, p * 1.15);
    return p < .1 ? "off" : p < .35 ? "low" : p < .65 ? "medium" : "high";
  }

  // 12-18 pollen estimate from the weather (no pollen feed exists for free in the US): a guess that moves the way
  // pollen does - high on warm, dry, breezy spring days, low after rain and in the cold.
  function pollenGuess(now, c, wx, rainDays) {
    const m = now.getMonth(), t = c.temperature_2m, mph = c.wind_speed_10m;
    let p = m >= 2 && m <= 4 ? 1 : m >= 5 && m <= 6 ? .7 : m >= 7 && m <= 9 ? .5 : m === 10 ? .35 : 0;
    p *= Math.max(0, Math.min(1, (t - 45) / 17));
    if (wx === "rain" || wx === "storm" || wx === "hail") p *= .2; else if (rainDays.reduce((a, b) => a + (b || 0), 0) > 5) p *= .5;
    if (c.relative_humidity_2m > 85) p *= .7;
    if (mph >= 5 && mph <= 20) p = Math.min(1, p * 1.15);
    return p < .1 ? "off" : p < .35 ? "low" : p < .65 ? "medium" : "high";
  }

  /* ---------- picture ---------- */
  const vids = [$("v0"), $("v1")], arts = [$("art0"), $("art1")];
  let vOn = 0, aOn = 0, lastVid = "", picTimer = 0, artTimer = 0;
  function matchVideos() {
    const sc0 = scene(), sc = sc0.time === "morning" ? Object.assign({}, sc0, { time: "evening" }) : sc0;   // 12-18 no morning clips: golden-hour ones
    const all = (IDX.videos || []).filter((v) => v.theme === S.theme);
    const tiers = [
      (v) => v.season === sc.season && v.time === sc.time && v.wx === sc.wx,
      (v) => (v.season === sc.season || v.season === "any") && v.time === sc.time && v.wx === sc.wx,
      (v) => v.wx === sc.wx && (v.time === sc.time || sc.time === "evening"),
      (v) => v.wx === sc.wx,
      (v) => v.time === sc.time || (sc.time === "evening" && v.time === "day")];
    for (const t of tiers) { const m = all.filter(t); if (m.length) return m; }
    return [];
  }
  function showVideo(list) {
    let c = list.filter((v) => v.f !== lastVid); if (!c.length) c = list;
    const v = pick(c); lastVid = v.f;
    const next = vids[1 - vOn];
    next.src = MEDIA + "video/" + v.f; next.loop = true;
    next.onloadedmetadata = () => { try { next.currentTime = rnd(0, Math.max(0, next.duration - 30)); } catch (e) {} };
    next.oncanplay = () => { next.oncanplay = null; next.play().catch(() => {});
      next.classList.add("on"); vids[vOn].classList.remove("on"); arts.forEach((a) => a.classList.remove("on"));
      const old = vids[vOn]; setTimeout(() => { old.pause(); old.removeAttribute("src"); old.load(); }, 3500); vOn = 1 - vOn; };
    next.style.transform = Math.random() < 0.3 ? "scaleX(-1)" : "";   // mirrored now and then
    $("now").textContent = "";
  }
  function showArt() {
    const list = IDX.art || []; if (!list.length) return;
    const next = arts[1 - aOn];
    next.onload = () => { next.classList.add("on"); arts[aOn].classList.remove("on"); vids.forEach((x) => x.classList.remove("on")); aOn = 1 - aOn; };
    next.src = MEDIA + "art/" + pick(list);
    clearTimeout(artTimer); artTimer = setTimeout(showArt, rnd(25, 45) * 1000);
  }
  // 12-18 TV: Live = an Outside scene (living.html in a frame) or a video channel (theme); Still = one AI picture
  // or all of them shuffled. The frame is dropped (src cleared) whenever something else is on, so it costs nothing.
  const frame = $("outside");
  const DPR = { auto: 1.5, low: 0.6, high: 3 };   // 12-18 fix (Jason: "the resolution doesn't work"): High was 2, below Auto on phones
  function outsideOff() { if (!frame.hidden) { frame.hidden = true; frame.removeAttribute("src"); } }
  function showOutside(id) {
    const src = `living.html?scene=${encodeURIComponent(id)}` + (DPR[S.res] ? `&dpr=${DPR[S.res]}` : "") + (S.fit === "fill" ? "&fit=fill" : "")
      + (S.mode === "pinned" && S.season ? `&season=${encodeURIComponent(S.season)}&time=${encodeURIComponent(S.time)}&wx=${encodeURIComponent(S.wx)}` + (S.pollen && S.pollen !== "auto" ? `&pollen=${encodeURIComponent(S.pollen)}` : "") : "");   // 12-18: "Choose weather" season, time and weather reach Outside
    const cur = frame.getAttribute("src") || "", strip = (u) => u.replace(/&wx=[^&]*/, "");
    // 12-18 notice ticket: only the picked weather changed -> fade it in inside the running scene and show progress
    if (cur !== src && !frame.hidden && strip(cur) === strip(src) && /&wx=/.test(src) && wxFade(S.wx)) frame.setAttribute("data-src", src);
    else if (cur !== src) frame.src = src;
    frame.hidden = false;
    vids.forEach((x) => { x.classList.remove("on"); x.pause(); }); arts.forEach((a) => a.classList.remove("on"));
    $("wx").className = "fx"; $("now").textContent = "";
  }
  // 12-18: the OSD band shows the new weather arriving (HURRICANE 40%) until it is fully in ("here")
  let wxT = 0;
  function wxFade(wx) {
    let w; try { w = frame.contentWindow; } catch (e) { return false; }
    if (!w || !w.LivingPick || !w.gardenSky || !w.LivingPick(wx)) return false;
    clearInterval(wxT); const name = String(wx).toUpperCase();
    const tick = () => { const p = w.gardenSky.settle ? w.gardenSky.settle() : 1, done = p > .97;
      window.ScreenOSD?.show([{ kind: "wx", label: name, value: done ? 100 : p * 100, text: done ? "here" : Math.round(p * 100) + "%" }]);
      if (done) clearInterval(wxT); };
    tick(); wxT = setInterval(tick, 500); return true;
  }
  function showArtFile(f) {
    const next = arts[1 - aOn];
    next.onload = () => { next.classList.add("on"); arts[aOn].classList.remove("on"); vids.forEach((x) => x.classList.remove("on")); aOn = 1 - aOn; };
    next.src = MEDIA + "art/" + f;
  }
  function nextPicture() {
    clearTimeout(picTimer); clearTimeout(artTimer);
    if (S.audioOnly) {   // 12-18 Jason "audio only": radio + sounds, no picture (also a Cast speaker)
      outsideOff(); vids.forEach((x) => { x.classList.remove("on"); x.pause(); }); arts.forEach((a) => a.classList.remove("on"));
      $("wx").className = "fx"; $("now").textContent = "Audio only"; return; }
    if (S.wall === "live" && S.chan.startsWith("outside:")) return showOutside(S.chan.slice(8));
    outsideOff();
    if (S.wall === "still") { $("wx").className = "fx"; if (S.art !== "shuffle" && (IDX.art || []).includes(S.art)) return showArtFile(S.art); return showArt(); }
    const list = matchVideos();
    if (list.length) { showVideo(list); picTimer = setTimeout(nextPicture, rnd(6, 12) * 60e3); } else showArt();
    const sc = scene();
    $("wx").className = "fx " + ((!list.length || sc.wx === "snow") ? sc.wx : "");
  }

  /* ---------- sound mixer ---------- */
  const P = {  // per theme: beds/layers by weather or time. Layers are quiet, faded, distance-muffled.
    garden: { clear: [["breeze_calm", "birds_morning"], ["bees", "cicadas"]],   // 12-18 wilderness only
      night: [["crickets_night"], ["breeze_calm"]],
      rain: [["rain_leaves", "rain_light"], ["wind_gusts"]], storm: [["rain_heavy"], ["thunder_distant", "wind_gusts"]],
      wind: [["wind_gusts"], ["breeze_calm"]], snow: [["blizzard"], ["wind_gusts"]],
      hail: [["hail", "rain_heavy"], ["thunder_distant", "wind_gusts"]], hurricane: [["hurricane", "rain_heavy"], ["thunder_distant", "wind_gusts"]] },
    beach: { clear: [["ocean_calm"], ["seagulls", "breeze_calm", "kids_distant"]], night: [["ocean_calm"], ["breeze_calm", "crickets_night"]],
      rain: [["ocean_calm", "rain_light"], ["wind_gusts"]], storm: [["surf_rough", "rain_heavy"], ["thunder_distant", "wind_gusts"]],
      wind: [["surf_rough"], ["wind_gusts", "seagulls"]], hurricane: [["hurricane", "surf_rough"], ["thunder_distant", "rain_heavy"]] },
    travel: { clear: [["breeze_calm", "birds_morning"], ["train_distant", "airport_hall", "seagulls", "wind_chimes"]], night: [["crickets_night"], ["train_distant", "breeze_calm"]],
      rain: [["rain_light"], ["train_distant", "wind_gusts"]], storm: [["rain_heavy"], ["thunder_distant"]] },
    city: { clear: [["traffic_hum"], ["city_crowd", "horns_distant", "train_distant", "dog_distant"]], night: [["traffic_hum"], ["horns_distant", "train_distant"]],
      rain: [["neon_rain_street"], ["traffic_hum", "horns_distant"]], storm: [["neon_rain_street", "rain_heavy"], ["thunder_distant", "horns_distant"]],
      airport: [["airport_hall"], ["traffic_hum", "city_crowd"]], crowd: [["city_crowd"], ["traffic_hum", "horns_distant"]] },
    cyber: { clear: [["traffic_hum"], ["horns_distant", "train_distant", "neon_rain_street"]], night: [["neon_rain_street"], ["traffic_hum", "horns_distant", "train_distant"]],
      rain: [["neon_rain_street"], ["traffic_hum", "thunder_distant"]], storm: [["neon_rain_street", "rain_heavy"], ["thunder_distant"]] },
    steampunk: { clear: [["steam_gears"], ["clockwork_tower", "clock_ticking", "ship_creak", "train_distant"]], night: [["clock_ticking"], ["ship_creak", "steam_gears", "fire_crackle"]],
      rain: [["rain_heavy"], ["clock_ticking", "steam_gears", "ship_creak"]], storm: [["rain_heavy", "ship_creak"], ["thunder_distant", "wind_gusts"]] } };
  function profile() {
    const sc = scene(), t = P[S.theme] || P.garden;
    if (sc.wx !== "clear" && t[sc.wx]) return t[sc.wx];
    if (sc.wx === "snow" || sc.wx === "hail" || sc.wx === "hurricane") return t.storm || t.rain || t.clear;
    if (sc.time === "night" && t.night) return t.night;
    return t.clear;
  }
  // 12-20 streamed: each playing clip is an <audio> player read a bit at a time and fed into the mixer. Was: whole
  // clip unpacked (6 min stereo = ~138 MB) and kept all night; live went 420 -> 1,006 MB in a minute and sounds off
  // freed nothing. Phones only let a player start later if a tap started it first: 8 are started (silent) in Start.
  let ctx = null, master = null, beds = [], layers = 0, layerTimer = 0;
  const players = [];
  function unlockPlayers() {
    const w = new DataView(new ArrayBuffer(46)), t = "RIFF\x26\0\0\0WAVEfmt \x10\0\0\0\x01\0\x01\0\x40\x1f\0\0\x80\x3e\0\0\x02\0\x10\0data\x02\0\0\0";
    for (let i = 0; i < 44; i++) w.setUint8(i, t.charCodeAt(i));   // 1 silent sample, 8 kHz mono WAV (CSP allows blob:)
    const url = URL.createObjectURL(new Blob([w], { type: "audio/wav" }));
    for (let i = 0; i < 8; i++) { const p = { a: new Audio(url), src: null, busy: false }; players.push(p);
      p.a.play().then(() => { if (!p.busy) p.a.pause(); }).catch(() => {}); }   // not if a sound already took this player
  }
  function free(p) { const a = p.a; a.onerror = a.onloadedmetadata = null; a.pause(); a.removeAttribute("src"); a.load(); try { p.src.disconnect(); } catch (e) {} p.busy = false; }
  function stream(name, rand) {   // -> a playing player (not yet connected = silent) or null (missing file, failed load)
    return new Promise((ok) => {
      if (!ctx || !(IDX.sounds || []).includes(name)) return ok(null);
      let p = players.find((x) => !x.busy); if (!p) players.push(p = { a: new Audio(), src: null });
      p.busy = true; const a = p.a; a.loop = false; a.preload = "auto";
      if (!p.src) p.src = ctx.createMediaElementSource(a);
      a.onerror = () => { free(p); ok(null); };
      a.onloadedmetadata = () => { a.onloadedmetadata = null; if (rand) a.currentTime = rnd(0, a.duration - 8); a.play().then(() => ok(p), a.onerror); };
      a.src = MEDIA + "sounds-st/" + name + ".opus?v=20261220";   // 12-20 re-encoded 48/64 kbps
    });
  }
  // 12-20 loops itself: near the end a fresh player of the same clip fades in over 3 s while this one fades out
  // (<audio loop> left a 20-40 ms dropout at the wrap, the old unpacked clips had none)
  async function voice(name, gain, pan, cutoff) {
    let cur = await stream(name, true); if (!cur) return null;
    const g = ctx.createGain(); g.gain.value = 0; const pn = ctx.createStereoPanner(); pn.pan.value = pan;
    const f = ctx.createBiquadFilter(); f.type = "lowpass"; f.frequency.value = cutoff;
    f.connect(pn).connect(g).connect(master);
    const join = (p, v) => { p.g = ctx.createGain(); p.g.gain.value = v; p.src.connect(p.g).connect(f); };
    join(cur, 1);
    let wait = false, done = false;
    const tick = setInterval(async () => {
      if (done || wait || cur.a.currentTime < cur.a.duration - 4) return;
      wait = true; const nx = await stream(name, false); wait = false;
      if (!nx) return; if (done) return free(nx);
      join(nx, 0); const t = ctx.currentTime, old = cur; cur = nx;
      nx.g.gain.setValueAtTime(0, t); nx.g.gain.linearRampToValueAtTime(1, t + 3);
      old.g.gain.setValueAtTime(1, t); old.g.gain.linearRampToValueAtTime(0, t + 3);
      setTimeout(() => free(old), 3500);
    }, 500);
    return { g, target: gain, stop: () => { done = true; clearInterval(tick); free(cur); } };
  }
  const fade = (v, to, sec) => { const t = ctx.currentTime; v.g.gain.cancelScheduledValues(t); v.g.gain.setValueAtTime(v.g.gain.value, t); v.g.gain.linearRampToValueAtTime(to, t + sec); };
  async function startBeds() {
    const old = beds, mine = beds = [];
    old.forEach((v) => { fade(v, 0, 6); setTimeout(v.stop, 6500); });
    if (!S.amb || !ctx) return;
    const [bedNames] = profile();
    // 12-18 Jason "redone in stereo": every clip is mono, so a bed plays as two copies from different points in the
    // clip, one left and one right (different sound each side = wide stereo, not one sound in the middle)
    for (const n of bedNames) { const v = await voice(n, 0.55, 0, 9000); if (!v) continue;
      if (beds !== mine) { v.stop(); continue; }   // 12-20 weather changed while this one loaded: it would play forever
      fade(v, 0.55, 8); beds.push(v); }   // 12-18 the files are stereo now (sounds-st)
  }
  async function layerTick() {
    clearTimeout(layerTimer); layerTimer = setTimeout(layerTick, rnd(15, 45) * 1000);
    if (!S.amb || !ctx || layers >= 2 || document.hidden) return;
    const [, names] = profile(); const pool = names.filter((x) => x !== "train_distant"); if (!pool.length) return;   // 12-18 train: own schedule
    const n = pick(pool);
    const near = Math.random();                       // 0 = far, 1 = near: quieter, more muffled, panned wider when far
    const v = await voice(n, 0.12 + near * 0.3, MOVERS.has(n) ? 0 : rnd(-0.8, 0.8) * (1 - near * 0.5), 900 + near * 5000); if (!v) return;   // movers carry their own movement
    layers++; const hold = rnd(20, 90), up = rnd(5, 15), down = rnd(6, 18);
    fade(v, v.target, up);
    if (n === "thunder_distant") setTimeout(() => { $("flash").classList.remove("go"); void $("flash").offsetWidth; $("flash").classList.add("go"); }, (up + rnd(1, 8)) * 1000);
    setTimeout(() => { fade(v, 0, down); setTimeout(() => { v.stop(); layers--; }, down * 1000 + 300); }, (up + hold) * 1000);
  }
  // 12-18 Jason: "if the train is coming, it needs to go from one speaker to the next" + "it can also play in reverse
  // ... once an hour on the 20s": the clip holds 40 s passes (quiet far left -> loud middle -> quiet far right); at
  // hh:20 one pass plays, sides swapped half the time (= right to left), only where the scene has a train.
  const MOVERS = new Set(["train_distant", "mower_distant", "whacker_distant", "horns_distant", "seagulls", "dog_distant"]);
  let trainHour = -1;
  async function trainTick() {
    const d = new Date(); if (d.getMinutes() !== 20 || trainHour === d.getHours() || !S.amb || !ctx || document.hidden) return;
    if (!profile()[1].includes("train_distant") && !profile()[0].includes("train_distant")) return;
    const p = await stream("train_distant", false); if (!p) return; trainHour = d.getHours();
    const src = p.src; const g = ctx.createGain(); g.gain.value = 0.5;
    const sp = ctx.createChannelSplitter(2), mg = ctx.createChannelMerger(2), rev = Math.random() < 0.5;
    src.connect(sp); sp.connect(mg, 0, rev ? 1 : 0); sp.connect(mg, 1, rev ? 0 : 1); mg.connect(g).connect(master);
    setTimeout(() => free(p), 40e3);   // one 40 s pass
    try { frame.contentWindow.Living?.note?.("A train passes in the distance", "train", 50 * 60e3); } catch (e) { /* frame not ready */ }   // 12-19 caption (living-notes.js)
  }
  setInterval(trainTick, 15e3);
  function setAmbVol() { if (master) master.gain.value = (S.amb && !S.aMute ? S.aVol / 100 : 0) * (S.group === "Off" ? 1 : 0.7); }

  /* ---------- radio ---------- */
  const radio = $("radio"); let stIdx = 0, stList = [];
  function groupStations() {
    if (S.group === "Off") return [];
    const st = IDX.stations || {};
    if (S.group === "Theme mix") {
      const mix = { garden: "Garden mix", beach: "Beach mix", travel: "Travel mix", city: "City mix", cyber: "Cyber mix", steampunk: "Steampunk mix" }[S.theme];
      return (new Date().getMonth() === 11 && st.Christmas && Math.random() < 0.3) ? st.Christmas : (st[mix] || st.Relax || []);
    }
    return st[S.group] || [];
  }
  function playRadio(step) {
    stList = groupStations();
    if (!stList.length) { radio.pause(); radio.removeAttribute("src"); $("station").textContent = "Music off"; setAmbVol(); return; }
    stIdx = step ? (stIdx + 1) % stList.length : Math.floor(Math.random() * stList.length);
    const s = stList[stIdx]; radio.src = s.url; radio.volume = S.mMute ? 0 : S.mVol / 100;
    radio.play().catch(() => {}); $("station").textContent = "Playing " + s.name; setAmbVol();
  }
  let fails = 0;
  radio.addEventListener("error", () => { if (radio.src && ++fails <= stList.length) playRadio(true); });
  radio.addEventListener("playing", () => { fails = 0; });

  /* ---------- volume (12-18): one path for sliders, MUS/SFX buttons and keys; shows the old-TV bars ---------- */
  // 12-18 b (Jason): VOL -/+ moves both, skipping a muted one; MUS / SFX buttons mute one. Phone side buttons never
  // reach a web page (they set the phone's volume, which already moves both), so these are on screen instead.
  const row = (kind) => ({ kind, value: kind === "mus" ? S.mVol : S.aVol, muted: kind === "mus" ? S.mMute : S.aMute });
  function apply(kind, v) {
    v = Math.max(0, Math.min(100, Math.round(v)));
    if (kind === "mus") { S.mVol = v; radio.volume = S.mMute ? 0 : v / 100; $("mVol").value = v; }
    else { S.aVol = v; setAmbVol(); $("aVol").value = v; }
    document.dispatchEvent(new Event("screen:vol"));   // 12-18: the old TV's dials follow
  }
  function syncMute() { for (const b of document.querySelectorAll("[data-mute]")) b.setAttribute("aria-pressed", String(b.dataset.mute === "mus" ? S.mMute : S.aMute)); }
  function setVol(kind, v) { apply(kind, v); save(); window.ScreenOSD?.show([row(kind)]); }
  function nudge(kind, d) {
    if (kind !== "all") return setVol(kind, (kind === "mus" ? S.mVol : S.aVol) + d);
    if (!S.mMute) apply("mus", S.mVol + d);
    if (!S.aMute) apply("sfx", S.aVol + d);
    save(); window.ScreenOSD?.show([row("mus"), row("sfx")]);
  }
  function toggleMute(kind) {
    if (kind === "mus") S.mMute = !S.mMute; else S.aMute = !S.aMute;
    apply(kind, kind === "mus" ? S.mVol : S.aVol); syncMute(); save(); window.ScreenOSD?.show([row(kind)]);
  }
  document.addEventListener("keydown", (e) => {
    if (e.target.matches?.("input, select") || e.ctrlKey || e.metaKey || e.altKey) return;
    const k = { "+": ["mus", 5], "=": ["mus", 5], "-": ["mus", -5], "_": ["mus", -5], AudioVolumeUp: ["all", 5], AudioVolumeDown: ["all", -5],
      "]": ["sfx", 5], "[": ["sfx", -5] }[e.key];
    if (k) { e.preventDefault(); nudge(k[0], k[1]); }
  });

  /* ---------- settings panel ---------- */
  function chips(el, items, key, after) {
    el.innerHTML = "";
    for (const [val, label, disabled] of items) {
      const b = document.createElement("button"); b.type = "button"; b.textContent = label; b.disabled = !!disabled;
      b.setAttribute("aria-pressed", String(S[key] === val));
      // 12-20 the row is rebuilt on a pick: focus moves to the new button in the same place (was lost to the page)
      b.onclick = () => { const i = [...el.children].indexOf(b); S[key] = val; save(); chips(el, items, key, after); after(); el.children[i]?.focus(); };
      el.appendChild(b);
    }
  }
  function themeAvailable(t) { return t === "garden" || (IDX.videos || []).some((v) => v.theme === t); }
  function applyAll(changed) {
    document.body.dataset.theme = S.theme;
    $("pinned").hidden = S.mode !== "pinned";
    nextPicture(); startBeds(); setAmbVol(); updateCorner();
    if (changed === "music") playRadio(false);
  }
  function buildPanel() {
    chips($("wxmode"), [["live", "Live weather"], ["pinned", "Choose weather"]], "mode", () => applyAll());
    for (const id of ["pSeason", "pTime", "pWx", "pPollen"]) {
      const key = { pSeason: "season", pTime: "time", pWx: "wx", pPollen: "pollen" }[id];
      $(id).value = S[key] || "auto"; $(id).onchange = () => { S[key] = $(id).value; save(); applyAll(); };
    }
    const g = $("group"); g.innerHTML = "";
    for (const name of ["Theme mix", "Off", ...Object.keys(IDX.stations || {}).filter((k) => !/mix$/.test(k))]) g.add(new Option(name, name));
    g.value = S.group; g.onchange = () => { S.group = g.value; save(); playRadio(false); };
    $("mVol").value = S.mVol; $("mVol").oninput = (e) => setVol("mus", +e.target.value);
    $("aVol").value = S.aVol; $("aVol").oninput = (e) => setVol("sfx", +e.target.value);
    for (const b of document.querySelectorAll("[data-vol]")) b.onclick = () => { const [k, d] = b.dataset.vol.split(":"); nudge(k, +d); };
    for (const b of document.querySelectorAll("[data-mute]")) b.onclick = () => toggleMute(b.dataset.mute);
    syncMute();
    $("amb").checked = S.amb; $("amb").onchange = (e) => { S.amb = e.target.checked; save(); startBeds(); setAmbVol(); };
    $("nextSt").onclick = () => playRadio(true);
    $("nextPic").onclick = () => nextPicture();
    $("full").onclick = () => (document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen()).catch(() => {});
    $("geo").onclick = () => navigator.geolocation && navigator.geolocation.getCurrentPosition(async (p) => {
      S.loc = { lat: +p.coords.latitude.toFixed(2), lon: +p.coords.longitude.toFixed(2), name: "your location" }; save();
      await refreshWeather(); applyAll(); }, () => { $("geo").textContent = "Location is blocked. Allow it for this site in your browser settings, then tap here again."; });
  }
  // 12-18 audit: focus moves only for keyboard/remote use (kb). A mouse or touch tap that moved it left a green ring
  // on Settings over the running screensaver and kept it at full opacity. click e.detail is 0 for Enter/Space.
  function openPanel(open, kb = true) {
    $("panel").hidden = !open; $("menuBtn").setAttribute("aria-expanded", String(open));
    document.body.classList.toggle("menu-open", open);
    if (!kb) return;
    if (open) $("panel").querySelector("details[open] summary, summary")?.focus(); else $("menuBtn").focus();
  }
  $("menuBtn").onclick = (e) => openPanel($("panel").hidden, e.detail === 0);
  $("close").onclick = (e) => openPanel(false, e.detail === 0);
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && !$("panel").hidden) openPanel(false);
    else if ((e.key === "Enter" || e.key === "m") && $("panel").hidden && !$("start") && !e.target.closest?.("button, input, select, summary")) openPanel(true);
  });
  let wakeT = 0;
  for (const ev of ["pointermove", "pointerdown"]) document.addEventListener(ev, () => { document.body.classList.add("awake"); clearTimeout(wakeT); wakeT = setTimeout(() => document.body.classList.remove("awake"), 3000); });

  /* ---------- corner ---------- */
  function updateCorner() {
    const d = new Date(); $("clock").textContent = d.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
    const sc = scene(); $("cond").textContent = S.mode === "live" ? live.text : `${sc.season} ${sc.time}, ${sc.wx} (chosen)`;
  }

  /* ---------- start ---------- */
  let lock = null;
  async function wake() { try { lock = await navigator.wakeLock?.request("screen"); } catch (e) {} }
  document.addEventListener("visibilitychange", () => { if (!document.hidden && !$("start")) wake(); });
  // 12-18 audit: Start tapped before index.json arrived ran startBeds/playRadio on IDX = null (two page errors, no
  // radio, no sounds, and Start already gone). The AudioContext is still made inside the tap; the rest waits for idxReady.
  $("start").onclick = async (e) => {
    const kb = e.detail === 0;
    $("start").remove();
    ctx = new (window.AudioContext || window.webkitAudioContext)(); master = ctx.createGain(); master.connect(ctx.destination);
    unlockPlayers();
    await idxReady;
    setAmbVol(); startBeds(); layerTimer = setTimeout(layerTick, 8000); playRadio(false); wake();
    if (kb) $("menuBtn").focus();
  };
  // 12-18: shared with screen-tv.js (menu sections, wallpaper picker, TV style, dials, resolution)
  // 12-18 screen-cast.js: refreshWeather (a Cast TV gets the sender's location), quiet (this page goes silent while casting)
  const quiet = (on) => { if (ctx) (on ? ctx.suspend() : ctx.resume()).catch(() => {}); players.forEach((p) => { if (p.busy) on ? p.a.pause() : p.a.play().catch(() => {}); }); if (on) radio.pause(); else if (radio.src) radio.play().catch(() => {}); };
  window.ScreenApp = { S, save, chips, THEMES, themeAvailable, get IDX() { return IDX; }, nextPicture, applyAll, setVol, nudge, openPanel, refreshWeather, quiet,
    audio: () => ({ ctx, master }), restoreVol: () => { if (master) master.gain.cancelScheduledValues(0); setAmbVol(); radio.volume = S.mMute ? 0 : S.mVol / 100; } };   // 12-20 screen-sleep.js
  (async () => {
    IDX = await idxReady;
    document.dispatchEvent(new Event("screen:ready"));   // 12-18 audit: screen-cast.js waits for this instead of polling
    if (!themeAvailable(S.theme)) S.theme = "garden";
    await refreshWeather(); buildPanel(); document.body.dataset.theme = S.theme; $("pinned").hidden = S.mode !== "pinned";
    // 12-18 relax (public, no clips, no art): a saved video channel or still picture falls back to the lake
    if (S.chan.startsWith("video:") && !(IDX.videos || []).length) S.chan = "outside:ivy-pond";
    if (S.wall === "still") S.wall = "live";
    if (S.chan.startsWith("video:")) S.theme = S.chan.slice(6);
    window.ScreenTV?.init(); nextPicture(); updateCorner(); $("start")?.focus();   // 12-18: gone already if Start was tapped while loading
    setInterval(updateCorner, 20e3);
    setInterval(async () => { const before = JSON.stringify(scene()); await refreshWeather();
      if (S.mode === "live" && JSON.stringify(scene()) !== before) { nextPicture(); startBeds(); } }, 10 * 60e3);
  })();
})();
