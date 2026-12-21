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
  const wxFeed = () => { try { return window.parent !== window && window.parent.ScreenWX ? window.parent.ScreenWX() : null; } catch (e) { return null; } };
  window.Living.mount(box, { manifest: "living/manifest.json", scene: q.get("scene") || "ivy-pond", controls: null, dpr, wxFeed, time: q.get("time") })
    .then(L => { box.style.setProperty("--ar", String(L.scene.w / L.scene.h)); document.documentElement.classList.add("scene-on"); })
    .catch(() => { /* black frame; the screensaver keeps running */ });
})();
