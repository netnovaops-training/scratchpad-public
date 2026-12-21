/* living-clouds.js - Living Scenes clouds (was skyclouds.js) (12-17, Jason: clouds "from distances ... chug along at slow smooth speeds where
   there is an obvious sky", "lazy clouds", "storm clouds").
   Paints cloud cut-outs (web/clouds/*.webp, made by RealVisXL + rekey.py) onto an off-screen canvas the size of the
   scene; sky.js uploads it as a texture and shows it only where the sky mask (and, fainter, the far hills band) is,
   so clouds pass behind trees and buildings and in front of distant mountains, and mirror faintly in the water.
   - three distances: far (small, near the horizon, slowest), mid, near (big, higher up); speed also grows with wind;
   - the set follows the weather: sun = a few lazy puffs, partly = more + cirrus, cloudy = stratocumulus layer,
     rain / snow = the shader's storm deck (gardenClouds.storm 0..1), morning / evening = sunset-lit cumulus;
   - a weather change cross-fades: old clouds fade out over ~20 s while the new set fades in, never a jump.
   Outcome: written 2026-12-17; checked in sky_check.py screenshots (meadow, day / evening / rain). */
Living.part("clouds", LV => {
  const SETS = {          // weather -> [sprite group, distance, count]; each cut-out already holds 1-6 clouds (lazy sky)
    sun: [["cumulus-far", "far", 1], ["cumulus-mid", "mid", 1]],
    calm: [["cirrus", "near", 1], ["cumulus-far", "far", 1]],
    partly: [["cumulus-near", "near", 1], ["cumulus-mid", "mid", 1], ["cumulus-far", "far", 1], ["cirrus", "near", 1]],
    breeze: [["cumulus-mid", "mid", 1], ["cumulus-far", "far", 1], ["cirrus", "near", 1]],
    wind: [["cumulus-mid", "mid", 2], ["cumulus-far", "far", 1]],
    cloudy: [["stratocumulus", "near", 2], ["cumulus-mid", "mid", 1], ["cumulus-far", "far", 1]],
    rain: [["stratocumulus", "mid", 1]], snow: [["stratocumulus", "mid", 1]] };
  // 12-18 summer storms: towering thunderheads that the lightning lights from inside (living-sky.js)
  const THUNDER = [["cumulus-near", "near", 2], ["cumulus-mid", "mid", 1], ["stratocumulus", "mid", 1]];
  const STORM = { cloudy: .45, rain: 1, snow: .7 };                       // procedural deck strength
  const FILES = { "cumulus-far": ["cumulus-far-1"], "cumulus-mid": ["cumulus-mid-1", "cumulus-mid-2"],
    "cumulus-near": ["cumulus-near-1", "cumulus-near-2"], cirrus: ["cirrus-1", "cirrus-2"],
    stratocumulus: ["stratocumulus-1"], sunset: ["sunset-2"] };   // 12-20 sunset-1 left out: sky baked into the cut-out (box edge)
  // 12-17 speeds x2.4 (Jason: no "faint hint ... of a passing cloud"): mid cloud crosses the frame in ~2 min on a breeze
  const DIST = { far: { w: .2, y: [.72, .95], v: 6, a: .8 }, mid: { w: .32, y: [.35, .75], v: 12, a: .9 }, near: { w: .5, y: [.05, .45], v: 22, a: .95 } };
  // 12-20 lazy: a picture is fetched the first time a cloud uses it (was all 10 at start; 2-4 are on screen at a time)
  const img = {};
  const pic = f => img[f] || (img[f] = Object.assign(new Image(), { decoding: "async", src: `${LV.engine}clouds/${f}.webp` }));

  const W = 768, H = Math.round(W * LV.scene.h / LV.scene.w);                 // half the scene size is plenty for soft clouds
  const cv = document.createElement("canvas"); cv.width = W; cv.height = H;
  const ctx = cv.getContext("2d");
  let clouds = [], key = "", storm = 0;
  const R = (a, b) => a + Math.random() * (b - a);

  function make(weather, time, horizon) {
    const warm = time === "evening" || time === "morning";
    const out = [];
    const summerStorm = weather === "rain" && LV.root.dataset.season === "summer";
    for (const [grp, dist, count] of summerStorm ? THUNDER : SETS[weather] || SETS.calm) {
      for (let i = 0; i < count; i++) {
        // 12-20 Jason wants the sunset clouds: at morning/evening the first near/mid cumulus is the sunset one
        const g = warm && i === 0 && (grp === "cumulus-near" || grp === "cumulus-mid") ? "sunset" : grp;
        const files = FILES[g], d = DIST[dist];
        const yb = Math.max(.08, horizon);                                   // sky runs from 0 to the horizon row
        const f = files[Math.floor(R(0, files.length))]; pic(f);
        out.push({ f, dist, x: R(-.3, 1), y: R(d.y[0], d.y[1]) * yb,
                   w: d.w * R(.8, 1.2), v: d.v * R(.8, 1.25), a: 0, to: d.a });
      }
    }
    return out;
  }
  function update(dt, sky, weather, time, horizon) {
    const k = weather + "/" + (time === "evening" || time === "morning" ? "warm" : "plain") + "/" + (LV.root.dataset.season === "summer");
    if (k !== key) {                      // fade the old set out, bring the new one in
      clouds.forEach(c => { c.to = 0; }); clouds = clouds.concat(make(weather, time, horizon)); key = k;
    }
    storm += ((STORM[weather] || 0) - storm) * (1 - Math.exp(-dt / 10));
    const wind = .4 + 2 * (sky ? sky.wind : .2);
    ctx.clearRect(0, 0, W, H);
    for (const c of clouds) {
      const im = img[c.f]; if (!im.complete || !im.naturalWidth) continue;   // 12-20 still loading: wait, then fade in from 0
      c.a += (c.to - c.a) * (1 - Math.exp(-dt / 5));
      c.x += c.v * wind * dt / 1536;                                       // scene px per second -> 0..1
      const w = c.w * W, h = w * im.naturalHeight / im.naturalWidth;
      if (c.x * W > W + 10) c.x = -c.w - R(0, .2);                         // wrap round, lazily
      ctx.globalAlpha = Math.max(0, Math.min(1, c.a));
      ctx.drawImage(im, c.x * W, c.y * H - h * .5, w, h);
    }
    ctx.globalAlpha = 1;
    clouds = clouds.filter(c => c.to > 0 || c.a > .01);
    // far clouds first next time (painter's order: far -> near)
    clouds.sort((a, b) => ["far", "mid", "near"].indexOf(a.dist) - ["far", "mid", "near"].indexOf(b.dist));
  }
  LV.clouds = window.gardenClouds = { canvas: cv, update, get storm() { return storm; } };
});
