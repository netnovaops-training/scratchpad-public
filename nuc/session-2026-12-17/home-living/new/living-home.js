/* living-home.js - 12-17: /home's background is a Living Scene (Jason: "just allow whatever happens during the day
   to be that page"; "Rotate daily"). Picks one scene per day from living/rotation.json (the newest finished scenes;
   add an id there to put a new scene in the rotation), sets the real season from the date, and mounts the engine
   with no controls and no sound (sound needs a tap and /home has no buttons). Time of day and weather come from the
   engine's sky part (real sun position + the same /home/wx feed the weather card uses).
   CSP: external file, no inline style except CSSOM custom properties. */
(() => {
  "use strict";
  const box = document.getElementById("scene");
  if (!box || !window.Living) return;
  const now = new Date(), m = now.getMonth();
  box.dataset.season = m < 2 || m === 11 ? "winter" : m < 5 ? "spring" : m < 8 ? "summer" : "autumn";
  const day = Math.floor((now - new Date(now.getFullYear(), 0, 0)) / 864e5);
  const pin = new URLSearchParams(location.search).get("scene");   // ?scene=<id> previews one (owner checks)
  fetch("living/rotation.json", { cache: "no-cache" }).then(r => r.json()).then(rot => {
    const ids = Array.isArray(rot.scenes) && rot.scenes.length ? rot.scenes : [null];
    const id = ids.includes(pin) ? pin : ids[day % ids.length];
    return window.Living.mount(box, { manifest: "living/manifest.json", scene: id, controls: null });
  }).then(L => {
    const sc = L.scene;
    box.style.setProperty("--ar", String(sc.w / sc.h));
    document.documentElement.style.setProperty("--ar", String(sc.w / sc.h));   // 12-18: the phone layout sizes .top from it
    document.documentElement.classList.add("scene-on");
  }).catch(() => { /* the plain dark page stays; the cards do not depend on the scene */ });
})();
