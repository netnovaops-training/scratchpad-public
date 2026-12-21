/* garden-sound.js - Garden Live sound (12-17, Jason: sounds "based on things around like birds crickets frogs the
   breeze rain"; "fade in and out and go left to right speakers and fade at determined spots or be broken up so the
   sounds can appear randomly ... chopped at different hotspots ... pitched and slowed a tiny or speed up with another
   of its own to sound like it's communicating").

   Everything is set in sounds.json next to the page (edit it on the NUC, refresh: no re-render):
   - beds: long recordings looped from a random point, each fades to its own level as the time / season / weather
     / scene fit ("when"), optionally scaled by the live wind or rain (sky.js); each pans slowly left <-> right.
   - spots: short calls cut at hotspots (audio/cuts.json from sound_cuts.py, or hand-written [start, end] lists);
     every few seconds-to-minutes one piece plays with a fade in / out, a random pan, a slightly different speed +
     pitch; sometimes a second one answers from the other side, a little higher or lower ("communicating").
   - flyovers: a random stretch of a recording (geese) that glides from one speaker to the other and fades.
   Streams through <audio> elements (Web Audio MediaElementSource -> gain -> stereo pan), so phones never decode a
   7-minute file into memory. Browsers only allow sound after a tap: the "Sound" button starts it; off by default.
   Outcome: written 2026-12-17; checked with sound_check.py (graph builds, gains follow state, no errors). */
(() => {
  const body = document.body, btn = document.getElementById("sound");
  if (!btn || !window.AudioContext) return;
  let ac = null, master = null, cfg = null, cuts = {}, on = false;
  const R = (a, b) => a + Math.random() * (b - a), pick = a => a[Math.floor(Math.random() * a.length)];
  const sc = () => window.gardenScene || {}, sky = () => window.gardenSky || { wind: .2, rain: 0 };

  function fits(w) {                        // does a "when" block match the current scene state?
    if (!w) return true;
    const st = { time: body.dataset.time, season: body.dataset.season, weather: body.dataset.weather, scene: sc().id };
    for (const k of ["time", "season", "weather", "scene"]) {
      if (w[k] && !w[k].includes(st[k])) return false;
      const nk = "not" + k[0].toUpperCase() + k.slice(1);
      if (w[nk] && w[nk].includes(st[k])) return false;
    }
    if (w.dry && sky().rain > .3) return false;
    return true;
  }
  function chain(src, loop) {               // <audio> -> gain -> pan -> master
    const el = new Audio(); el.crossOrigin = "anonymous"; el.src = src; el.loop = loop; el.preload = "auto";
    el.preservesPitch = false; el.mozPreservesPitch = false; el.webkitPreservesPitch = false;   // speed changes pitch too
    const g = ac.createGain(); g.gain.value = 0;
    const p = ac.createStereoPanner ? ac.createStereoPanner() : ac.createGain();
    ac.createMediaElementSource(el).connect(g); g.connect(p); p.connect(master);
    return { el, g, p };
  }
  const ramp = (param, v, secs) => { const t = ac.currentTime; param.cancelScheduledValues(t); param.setValueAtTime(param.value, t); param.linearRampToValueAtTime(v, t + secs); };

  // ---- beds ---------------------------------------------------------------------------------------------------------
  const beds = {};
  function bedTick() {
    for (const b of cfg.beds || []) {
      let v = fits(b.when) ? b.vol : 0;
      if (b.scale === "wind") v *= Math.min(1, .15 + sky().wind * 1.1);
      if (b.scale === "rain") v *= sky().rain;
      let n = beds[b.id];
      if (!n && v > .01) {                  // start lazily, from a random point, silent
        n = beds[b.id] = chain(b.src, true);
        n.el.addEventListener("loadedmetadata", () => { n.el.currentTime = R(0, Math.max(0, n.el.duration - 5)); }, { once: true });
        n.el.play().catch(() => {});
      }
      if (!n) continue;
      ramp(n.g.gain, v, b.fade || 6);
      if (n.p.pan) ramp(n.p.pan, Math.sin(ac.currentTime / (b.drift || 40) + b.id.length) * (b.width ?? .5), 3);
      if (v <= .01 && !n.el.paused && n.g.gain.value < .005) n.el.pause();
      else if (v > .01 && n.el.paused) n.el.play().catch(() => {});
    }
  }

  // ---- spots (+ answers) and flyovers -------------------------------------------------------------------------------
  const pool = {};
  function voice(s) {                       // reuse up to 3 players per file
    const list = pool[s.id] = pool[s.id] || [];
    let n = list.find(x => x.free);
    if (!n && list.length < 3) { n = chain(s.src, false); list.push(n); }
    if (n) n.free = false;
    return n;
  }
  function play(s, piece, pan, rate, vol, panTo) {
    const n = voice(s); if (!n) return 0;
    const [a, b] = piece, len = (b - a) / rate, fade = Math.min(s.fade || .25, len / 3);
    n.el.currentTime = a; n.el.playbackRate = rate;
    const t = ac.currentTime + .05;
    n.g.gain.cancelScheduledValues(t); n.g.gain.setValueAtTime(0, t);
    n.g.gain.linearRampToValueAtTime(vol, t + fade); n.g.gain.setValueAtTime(vol, t + len - fade); n.g.gain.linearRampToValueAtTime(0, t + len);
    if (n.p.pan) { n.p.pan.cancelScheduledValues(t); n.p.pan.setValueAtTime(pan, t); if (panTo != null) n.p.pan.linearRampToValueAtTime(panTo, t + len); }
    n.el.play().catch(() => {});
    setTimeout(() => { n.el.pause(); n.free = true; }, (len + .3) * 1000);
    return len;
  }
  function pieces(s) { return Array.isArray(s.cuts) ? s.cuts : cuts[s.src.split("/").pop()] || []; }
  function spot(s) {
    const list = pieces(s); if (!list.length) return;
    const pan = R(-.9, .9), rate = R(...(s.rate || [.94, 1.06])), vol = s.vol * R(.7, 1);
    const len = play(s, pick(list), pan, rate, vol);
    if (Math.random() < (s.answer || 0)) {   // a second one answers from the other side, a little higher or lower
      setTimeout(() => play(s, pick(list), -pan * R(.6, 1), rate * pick([R(.88, .95), R(1.05, 1.12)]), vol * R(.6, .9)),
        (len + R(.2, 1.6)) * 1000);
    }
  }
  function flyover(f) {
    const n0 = voice(f); if (!n0) return; n0.free = true;         // need the duration first
    const go = () => { const d = n0.el.duration || 60, L = R(...f.len), a = R(0, Math.max(0, d - L)), dir = pick([-1, 1]);
      play(f, [a, a + L], -.95 * dir, R(.97, 1.03), f.vol, .95 * dir); };
    if (n0.el.readyState >= 1) go(); else n0.el.addEventListener("loadedmetadata", go, { once: true });
  }
  function schedule(item, fn) {             // every [min, max] seconds, only while it fits
    const next = () => setTimeout(() => { if (on && fits(item.when)) fn(item); next(); }, R(...item.every) * 1000);
    next();
  }

  async function start() {
    ac = new AudioContext(); master = ac.createGain(); master.connect(ac.destination);
    try { cfg = await (await fetch("sounds.json", { cache: "no-cache" })).json(); } catch (e) { cfg = { beds: [], spots: [] }; }
    try { cuts = await (await fetch(cfg.cuts || "../audio/cuts.json", { cache: "no-cache" })).json(); } catch (e) { cuts = {}; }
    master.gain.value = cfg.master ?? .8;
    for (const s of cfg.spots || []) schedule(s, spot);
    for (const f of cfg.flyovers || []) schedule(f, flyover);
    bedTick(); setInterval(() => on && bedTick(), 2000);
    window.gardenSound = { ac, cfg, beds, pool, spot: id => spot(cfg.spots.find(s => s.id === id)),
                           flyover: id => flyover(cfg.flyovers.find(s => s.id === id)) };
  }
  btn.addEventListener("click", async () => {
    on = !on; btn.setAttribute("aria-pressed", on);
    btn.textContent = on ? "Sound on" : "Sound off";
    if (on && !ac) await start();
    if (ac) { on ? ac.resume() : ac.suspend(); }
  });
})();
