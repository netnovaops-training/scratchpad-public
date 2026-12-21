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
  const DEFAULT_LOC = { lat: 40.71, lon: -74.0, name: "New York" };   // city level only; "Use this device's location" overrides
  const S = Object.assign({ theme: "garden", mode: "live", season: "summer", time: "day", wx: "clear", group: "Theme mix",
    mVol: 45, aVol: 55, amb: true, pic: "auto", loc: null }, JSON.parse(localStorage.getItem("screen.v1") || "{}"));
  const save = () => localStorage.setItem("screen.v1", JSON.stringify(S));
  const rnd = (a, b) => a + Math.random() * (b - a);
  const pick = (arr) => arr[Math.floor(Math.random() * arr.length)];
  let IDX = null, live = { season: "summer", time: "day", wx: "clear", text: "" };

  /* ---------- scene ---------- */
  const seasonOf = (d) => ["winter", "winter", "spring", "spring", "spring", "summer", "summer", "summer", "autumn", "autumn", "autumn", "winter"][d.getMonth()];
  function scene() { return S.mode === "live" ? live : { season: S.season, time: S.time, wx: S.wx }; }
  async function refreshWeather() {
    const loc = S.loc || DEFAULT_LOC;
    try {
      const u = `https://api.open-meteo.com/v1/forecast?latitude=${loc.lat.toFixed(2)}&longitude=${loc.lon.toFixed(2)}` +
        "&current=temperature_2m,weather_code,wind_speed_10m,is_day&daily=sunset&timezone=auto&temperature_unit=fahrenheit&wind_speed_unit=mph";
      const j = await (await fetch(u)).json(), c = j.current, code = c.weather_code;
      let wx = "clear";
      if ([95, 96, 99].includes(code)) wx = code === 95 ? "storm" : "hail";
      else if ((code >= 51 && code <= 67) || (code >= 80 && code <= 82)) wx = "rain";
      else if ((code >= 71 && code <= 77) || code === 85 || code === 86) wx = "snow";
      else if (c.wind_speed_10m >= 22) wx = "wind";
      const now = new Date(), sunset = new Date(j.daily.sunset[0]);
      const time = !c.is_day ? "night" : (sunset - now < 90 * 60e3 && sunset > now ? "evening" : "day");
      live = { season: seasonOf(now), time, wx, text: `${Math.round(c.temperature_2m)}°  ${wx === "clear" ? (c.is_day ? "clear" : "clear night") : wx}  ·  ${loc.name}` };
    } catch (e) { live = Object.assign({}, live, { season: seasonOf(new Date()), text: "Weather unavailable" }); }
  }

  /* ---------- picture ---------- */
  const vids = [$("v0"), $("v1")], arts = [$("art0"), $("art1")];
  let vOn = 0, aOn = 0, lastVid = "", picTimer = 0, artTimer = 0;
  function matchVideos() {
    const sc = scene(), all = (IDX.videos || []).filter((v) => v.theme === S.theme);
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
  function nextPicture() {
    clearTimeout(picTimer); clearTimeout(artTimer);
    const list = S.pic === "art" ? [] : matchVideos();
    if (list.length) { showVideo(list); picTimer = setTimeout(nextPicture, rnd(6, 12) * 60e3); } else showArt();
    const sc = scene();
    $("wx").className = "fx " + ((S.pic === "art" || !list.length || sc.wx === "snow") ? sc.wx : "");
  }

  /* ---------- sound mixer ---------- */
  const P = {  // per theme: beds/layers by weather or time. Layers are quiet, faded, distance-muffled.
    garden: { clear: [["breeze_calm", "birds_morning"], ["mower_distant", "whacker_distant", "kids_distant", "dog_distant", "sprinkler", "bees", "wind_chimes", "suburb_day"]],
      night: [["crickets_night"], ["dog_distant", "wind_chimes", "train_distant", "breeze_calm"]],
      rain: [["rain_leaves", "rain_light"], ["rain_tinroof", "wind_gusts", "wind_chimes"]], storm: [["rain_heavy"], ["thunder_distant", "wind_gusts", "rain_tinroof"]],
      wind: [["wind_gusts"], ["wind_chimes", "breeze_calm", "dog_distant"]], snow: [["blizzard"], ["fire_crackle", "clock_ticking", "wind_chimes"]],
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
  let ctx = null, master = null, buffers = {}, beds = [], layers = 0, layerTimer = 0;
  async function buf(name) {
    if (!(IDX.sounds || []).includes(name)) return null;
    if (!buffers[name]) buffers[name] = fetch(MEDIA + "sounds/" + name + ".opus").then((r) => r.arrayBuffer()).then((a) => ctx.decodeAudioData(a)).catch(() => null);
    return buffers[name];
  }
  function voice(b, gain, pan, cutoff) {
    const src = ctx.createBufferSource(); src.buffer = b; src.loop = true;
    const g = ctx.createGain(); g.gain.value = 0; const p = ctx.createStereoPanner(); p.pan.value = pan;
    const f = ctx.createBiquadFilter(); f.type = "lowpass"; f.frequency.value = cutoff;
    src.connect(f).connect(p).connect(g).connect(master); src.start(0, rnd(0, b.duration));
    return { src, g, target: gain };
  }
  const fade = (v, to, sec) => { const t = ctx.currentTime; v.g.gain.cancelScheduledValues(t); v.g.gain.setValueAtTime(v.g.gain.value, t); v.g.gain.linearRampToValueAtTime(to, t + sec); };
  async function startBeds() {
    const old = beds; beds = [];
    old.forEach((v) => { fade(v, 0, 6); setTimeout(() => { try { v.src.stop(); } catch (e) {} }, 6500); });
    if (!S.amb || !ctx) return;
    const [bedNames] = profile();
    for (const n of bedNames) { const b = await buf(n); if (!b) continue; const v = voice(b, 0.55, rnd(-0.2, 0.2), 9000); fade(v, 0.55, 8); beds.push(v); }
  }
  async function layerTick() {
    clearTimeout(layerTimer); layerTimer = setTimeout(layerTick, rnd(15, 45) * 1000);
    if (!S.amb || !ctx || layers >= 2 || document.hidden) return;
    const [, names] = profile(); const n = pick(names); const b = await buf(n); if (!b) return;
    const near = Math.random();                       // 0 = far, 1 = near: quieter, more muffled, panned wider when far
    const v = voice(b, 0.12 + near * 0.3, rnd(-0.8, 0.8) * (1 - near * 0.5), 900 + near * 5000);
    layers++; const hold = rnd(20, 90), up = rnd(5, 15), down = rnd(6, 18);
    fade(v, v.target, up);
    if (n === "thunder_distant") setTimeout(() => { $("flash").classList.remove("go"); void $("flash").offsetWidth; $("flash").classList.add("go"); }, (up + rnd(1, 8)) * 1000);
    setTimeout(() => { fade(v, 0, down); setTimeout(() => { try { v.src.stop(); } catch (e) {} layers--; }, down * 1000 + 300); }, (up + hold) * 1000);
  }
  function setAmbVol() { if (master) master.gain.value = (S.amb ? S.aVol / 100 : 0) * (S.group === "Off" ? 1 : 0.7); }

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
    const s = stList[stIdx]; radio.src = s.url; radio.volume = S.mVol / 100;
    radio.play().catch(() => {}); $("station").textContent = "Playing " + s.name; setAmbVol();
  }
  let fails = 0;
  radio.addEventListener("error", () => { if (radio.src && ++fails <= stList.length) playRadio(true); });
  radio.addEventListener("playing", () => { fails = 0; });

  /* ---------- settings panel ---------- */
  function chips(el, items, key, after) {
    el.innerHTML = "";
    for (const [val, label, disabled] of items) {
      const b = document.createElement("button"); b.type = "button"; b.textContent = label; b.disabled = !!disabled;
      b.setAttribute("aria-pressed", String(S[key] === val));
      b.onclick = () => { S[key] = val; save(); chips(el, items, key, after); after(); };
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
    chips($("themes"), THEMES.map(([v, l]) => [v, l, !themeAvailable(v)]), "theme", () => { applyAll("music"); });
    chips($("wxmode"), [["live", "Live weather"], ["pinned", "Choose weather"]], "mode", () => applyAll());
    chips($("pic"), [["auto", "Videos when we have them"], ["art", "AI art only"]], "pic", () => nextPicture());
    for (const id of ["pSeason", "pTime", "pWx"]) {
      const key = { pSeason: "season", pTime: "time", pWx: "wx" }[id];
      $(id).value = S[key]; $(id).onchange = () => { S[key] = $(id).value; save(); applyAll(); };
    }
    const g = $("group"); g.innerHTML = "";
    for (const name of ["Theme mix", "Off", ...Object.keys(IDX.stations || {}).filter((k) => !/mix$/.test(k))]) g.add(new Option(name, name));
    g.value = S.group; g.onchange = () => { S.group = g.value; save(); playRadio(false); };
    $("mVol").value = S.mVol; $("mVol").oninput = (e) => { S.mVol = +e.target.value; radio.volume = S.mVol / 100; save(); };
    $("aVol").value = S.aVol; $("aVol").oninput = (e) => { S.aVol = +e.target.value; setAmbVol(); save(); };
    $("amb").checked = S.amb; $("amb").onchange = (e) => { S.amb = e.target.checked; save(); startBeds(); setAmbVol(); };
    $("nextSt").onclick = () => playRadio(true);
    $("nextPic").onclick = () => nextPicture();
    $("full").onclick = () => (document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen()).catch(() => {});
    $("geo").onclick = () => navigator.geolocation && navigator.geolocation.getCurrentPosition(async (p) => {
      S.loc = { lat: +p.coords.latitude.toFixed(2), lon: +p.coords.longitude.toFixed(2), name: "here" }; save();
      await refreshWeather(); applyAll(); }, () => { $("geo").textContent = "Location not allowed - using New York"; });
  }
  function openPanel(open) {
    $("panel").hidden = !open; $("menuBtn").setAttribute("aria-expanded", String(open));
    if (open) $("themes").querySelector("button:not(:disabled)")?.focus(); else $("menuBtn").focus();
  }
  $("menuBtn").onclick = () => openPanel($("panel").hidden);
  $("close").onclick = () => openPanel(false);
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && !$("panel").hidden) openPanel(false);
    else if ((e.key === "Enter" || e.key === "m") && $("panel").hidden && !$("start").isConnected) openPanel(true);
  });
  let wakeT = 0;
  document.addEventListener("pointermove", () => { document.body.classList.add("awake"); clearTimeout(wakeT); wakeT = setTimeout(() => document.body.classList.remove("awake"), 3000); });

  /* ---------- corner ---------- */
  function updateCorner() {
    const d = new Date(); $("clock").textContent = d.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
    const sc = scene(); $("cond").textContent = S.mode === "live" ? live.text : `${sc.season} ${sc.time}, ${sc.wx} (chosen)`;
  }

  /* ---------- start ---------- */
  let lock = null;
  async function wake() { try { lock = await navigator.wakeLock?.request("screen"); } catch (e) {} }
  document.addEventListener("visibilitychange", () => { if (!document.hidden && $("start").isConnected === false) wake(); });
  $("start").onclick = async () => {
    $("start").remove();
    ctx = new (window.AudioContext || window.webkitAudioContext)(); master = ctx.createGain(); master.connect(ctx.destination);
    setAmbVol(); startBeds(); layerTimer = setTimeout(layerTick, 8000); playRadio(false); wake();
    $("menuBtn").focus();
  };
  (async () => {
    IDX = await (await fetch(MEDIA + "index.json", { cache: "no-cache" })).json();
    if (!themeAvailable(S.theme)) S.theme = "garden";
    await refreshWeather(); buildPanel(); document.body.dataset.theme = S.theme; $("pinned").hidden = S.mode !== "pinned";
    nextPicture(); updateCorner(); $("start").focus();
    setInterval(updateCorner, 20e3);
    setInterval(async () => { const before = JSON.stringify(scene()); await refreshWeather();
      if (S.mode === "live" && JSON.stringify(scene()) !== before) { nextPicture(); startBeds(); } }, 10 * 60e3);
  })();
})();
