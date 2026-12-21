/* addons/plants/addon.js - ivy beta add-on 4 (12-19). Jason: put the new library sprites on the beta; the sprites are
   a GLOBAL asset for any project, so this add-on keeps no copy: it reads /ai-art/scene-library/ (library.json lists
   every sprite with kind, species, season and base anchor; approved-ivy-pond.json is what this scene may pick).
   Garden border plants and hydrangeas stand in a row along the edge of the path, wild onions / garlic / lake-shore
   weeds in front of them, re-picked on every load; each sways from its base in the wind (the placer is layers.js,
   the engine's sprite part, run after mount). Reduced motion: one still frame. 30 fps cap, pauses when hidden. */
(() => {
  "use strict";
  const L = window.Living && window.Living.ctx; if (!L || !L.scene) return;
  const here = new URL(".", document.currentScript.src).href, V = "?v=20261219p3";
  fetch(here + "addon.json" + V).then(r => r.json()).then(c => {
    const P = L.scene.path || c.path, far = P.map(([x, y, h]) => [x + .045, y - .01, h * 1.7]);
    L.scene.layers = { lib: c.lib, list: c.list, addons: c.addons, slots: [
      { fg: "border", path: far, n: 6, vary: .18, kinds: ["ground"], only: ["hydrangea", "border", "foxglove", "white ivy"], k: .3, base: false, haze: .05 },
      { fg: "path-edge", path: P, n: 5, vary: .15, kinds: ["ground"], only: ["Allium", "plantain", "arrowhead", "smartweed"], k: .35, base: false, hues: [0], haze: .12 }] };
    const css = document.createElement("link"); css.rel = "stylesheet"; css.href = here + "addon.css" + V; document.head.append(css);
    const s = document.createElement("script"); s.src = here + "layers.js" + V; document.head.append(s);
  }).catch(e => console.error("plants add-on", e));
})();
