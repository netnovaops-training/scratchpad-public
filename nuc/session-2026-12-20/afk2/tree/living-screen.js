/* living-screen.js - 12-18: mounts one Living Scene for the /screen "Outside" channel (living.html?scene=&dpr=).
   Real season from the date; time of day from the real sun (engine); weather from the parent screensaver's
   Open-Meteo reading via window.parent.ScreenWX() (engine option wxFeed), re-read every 10 min by the engine.
   dpr = the resolution dial's pixel-ratio cap (engine option dpr). No controls, no sound. */
(() => {
  "use strict";
  const box = document.getElementById("scene");
  if (!box || !window.Living) return;
  const q = new URLSearchParams(location.search), m = new Date().getMonth();
  const pin = q.get("season");   // 12-18: the screensaver's "Choose weather" season
  box.dataset.season = ["spring", "summer", "autumn", "winter"].includes(pin) ? pin : m < 2 || m === 11 ? "winter" : m < 5 ? "spring" : m < 8 ? "summer" : "autumn";
  if (q.get("fit") === "fill") document.documentElement.classList.add("fill");
  const dpr = Number(q.get("dpr")) || null;
  // 12-18 Jason (hurricane picked, nothing changed): with Choose weather on, the picked weather drives the scene
  // instead of the live reading. Engine words: rain (+ lightning when heavy), wind, snow, sun; mph sets the wind.
  const PICKS = { clear: ["clear", 4, "sun"], rain: ["rain", 8, "rain"], storm: ["thunderstorm", 20, "rain"],
    wind: ["clear", 26, "wind"], snow: ["snow", 8, "snow"], hail: ["thunderstorm hail", 24, "rain"],
    hurricane: ["thunderstorm", 70, "rain"] }, PICK = PICKS[q.get("wx")];
  if (PICK) box.dataset.weather = PICK[2];
  if (/^(none|low|high)$/.test(q.get("pollen") || "")) box.dataset.pollen = q.get("pollen");   // 12-19 AFK #7: picked pollen   // start in it, no slow ease-in
  const wxFeed = PICK ? () => ({ icon: PICK[0], mph: PICK[1] }) : () => { try { const w = window.parent !== window && window.parent.ScreenWX ? window.parent.ScreenWX() : null;
    if (w && w.pollen) box.dataset.pollen = w.pollen; else delete box.dataset.pollen;   // 12-18 weather-based pollen estimate
    return w; } catch (e) { return null; } };
  window.Living.mount(box, { manifest: "living/manifest.json", scene: q.get("scene") || "ivy-pond", controls: null, dpr, wxFeed, time: q.get("time"), minWind: .35 })   // 12-19 Jason: always a light breeze
    .then(L => { box.style.setProperty("--ar", String(L.scene.ar || L.scene.w / L.scene.h)); document.documentElement.classList.add("scene-on");
      window.Living.addons("living/", "20261220w45").catch(() => {});   // 12-19 approved add-ons the scene can carry (needs-matched)
      const k = window.gardenSky;   // a picked weather is there at once (the live feed eases over minutes)
      if (PICK && k) { if (PICK[1] != null) k.tw = Math.max(.35, Math.min(1, PICK[1] / 25)); k.wind = k.tw; k.cloud = k.tc; k.rain = k.tr; k.quick = 30; }
      if (k && k.pinTime && q.get("time")) k.pinTime(q.get("time"));
      // 12-18: the screensaver changes the picked weather in place, so the new weather fades in (no reload)
      window.LivingPick = (wx) => { const P = PICKS[wx]; if (!P || !k) return false;
        k.setWeather(P[0], P[1], 40); return true; }; })
    .catch(() => { /* black frame; the screensaver keeps running */ });
})();
