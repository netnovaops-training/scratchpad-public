/* living-sound.js - Living Scenes sound (was garden-sound.js) (12-17, Jason: sounds "based on things around like birds crickets frogs the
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
Living.part("sound", LV => {
  const body = LV.root, btn = LV.soundButton;
  if (!btn || !window.AudioContext) return;
  let ac = null, master = null, cfg = null, cuts = {}, on = false;
  const R = (a, b) => a + Math.random() * (b - a), pick = a => a[Math.floor(Math.random() * a.length)];
  const sc = () => LV.scene, sky = () => LV.sky || { wind: .2, rain: 0 };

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
    // 12-17 Jason "the bending of the tone is unnatural ... keep the pitch of the animals the same": pitch is kept
    el.preservesPitch = true; el.mozPreservesPitch = true; el.webkitPreservesPitch = true;
    const g = ac.createGain(); g.gain.value = 0;
    const p = ac.createStereoPanner ? ac.createStereoPanner() : ac.createGain();
    ac.createMediaElementSource(el).connect(g); g.connect(p); p.connect(master);
    return { el, g, p };
  }
  const ramp = (param, v, secs) => { const t = ac.currentTime; param.cancelScheduledValues(t); param.setValueAtTime(param.value, t); param.linearRampToValueAtTime(v, t + secs); };

  // ---- synth wind (12-17 Jason: the wind recording "sounds like shuffling rather than wind. It needs to sound like
  // whoosh"): pink noise through a band-pass that gusts open and shut = whoosh; soft and low on a breeze, a thin
  // whistle on top only when it is windy. Made in the browser: no file, never repeats. sounds.json: "synth": "wind".
  let noise = null;
  function pinkNoise() {                    // 6 s loop of pink noise (Paul Kellet's filter)
    if (noise) return noise;
    const n = ac.sampleRate * 6; noise = ac.createBuffer(1, n, ac.sampleRate);
    const d = noise.getChannelData(0); let b0 = 0, b1 = 0, b2 = 0, b3 = 0, b4 = 0, b5 = 0, b6 = 0;
    for (let i = 0; i < n; i++) {
      const w = Math.random() * 2 - 1;
      b0 = .99886 * b0 + w * .0555179; b1 = .99332 * b1 + w * .0750759; b2 = .969 * b2 + w * .153852;
      b3 = .8665 * b3 + w * .3104856; b4 = .55 * b4 + w * .5329522; b5 = -.7616 * b5 - w * .016898;
      d[i] = (b0 + b1 + b2 + b3 + b4 + b5 + b6 + w * .5362) * .11; b6 = w * .115926;
    }
    return noise;
  }
  function synthWind() {
    const src = ac.createBufferSource(); src.buffer = pinkNoise(); src.loop = true;
    const bp = ac.createBiquadFilter(); bp.type = "bandpass"; bp.Q.value = .8; bp.frequency.value = 320;
    const lp = ac.createBiquadFilter(); lp.type = "lowpass"; lp.frequency.value = 2200;
    const gust = ac.createGain(); gust.gain.value = .3;
    const wh = ac.createBiquadFilter(); wh.type = "bandpass"; wh.Q.value = 9; wh.frequency.value = 1300;
    const whg = ac.createGain(); whg.gain.value = 0;
    const g = ac.createGain(); g.gain.value = 0;
    const p = ac.createStereoPanner ? ac.createStereoPanner() : ac.createGain();
    src.connect(bp); bp.connect(lp); lp.connect(gust); src.connect(wh); wh.connect(whg); whg.connect(gust);
    gust.connect(g); g.connect(p); p.connect(master); src.start(0, R(0, 6));
    let paused = false;
    (function blow() {                      // one gust: swell (whoosh) then die away; more, longer, brighter with wind
      const w = sky().wind, t = ac.currentTime, up = R(1.2, 2.8), down = R(2, 4.5), pk = R(.45, 1);
      const set = (prm, v0, v1, v2) => { prm.cancelScheduledValues(t); prm.setValueAtTime(prm.value, t);
        prm.linearRampToValueAtTime(v1, t + up); prm.linearRampToValueAtTime(v2, t + up + down); };
      set(gust.gain, 0, .3 + pk * (.5 + .9 * w), .22 + .2 * w);
      set(bp.frequency, 0, 300 + pk * (250 + 900 * w), 220 + 200 * w);
      set(whg.gain, 0, Math.max(0, w - .55) * .5 * pk, 0);
      if (!paused) setTimeout(blow, (up + down * R(.3, 1)) * 1000 / (.6 + w));
      else setTimeout(blow, 3000);
    })();
    return { g, p, el: { get paused() { return paused; }, play() { paused = false; return Promise.resolve(); }, pause() { paused = true; } } };
  }

  // ---- beds ---------------------------------------------------------------------------------------------------------
  const beds = {};
  function bedTick() {
    for (const b of cfg.beds || []) {
      let v = fits(b.when) ? b.vol : 0;
      if (b.scale === "wind") v *= Math.min(1, .15 + sky().wind * 1.1);
      if (b.scale === "rain") v *= sky().rain;
      let n = beds[b.id];
      if (!n && v > .01) {                  // start lazily, from a random point, silent
        if (b.synth === "wind") n = beds[b.id] = synthWind();
        else {
          n = beds[b.id] = chain(b.src, true);
          n.el.addEventListener("loadedmetadata", () => { n.el.currentTime = R(0, Math.max(0, n.el.duration - 5)); }, { once: true });
        }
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
    // 12-17 "chop and screw" at the real pitch: a piece may repeat 1-3 times (a bird calling again), may be cut
    // shorter, and another piece answers from the other side at the same pitch (a second animal)
    const pan = R(-.9, .9), vol = s.vol * R(.7, 1), rate = 1;
    let [a, b] = pick(list);
    if (b - a > 1.6 && Math.random() < .35) { const c = R(a, b - .8); [a, b] = [c, Math.min(b, c + R(.8, 1.6))]; }
    const reps = Math.random() < (s.repeat ?? .3) ? pick([2, 2, 3]) : 1;
    let at = 0, len = 0;
    for (let i = 0; i < reps; i++) {
      setTimeout(() => play(s, [a, b], pan + R(-.08, .08), rate, vol * (i ? R(.75, .95) : 1)), at * 1000);
      len = (b - a); at += len + R(.15, .7);
    }
    if (Math.random() < (s.answer || 0)) {
      setTimeout(() => play(s, pick(list), -pan * R(.6, 1), rate, vol * R(.6, .9)), (at + R(.2, 1.6)) * 1000);
    }
  }
  function flyover(f) {
    const n0 = voice(f); if (!n0) return; n0.free = true;         // need the duration first
    const go = () => { const d = n0.el.duration || 60, L = R(...f.len), a = R(0, Math.max(0, d - L)), dir = pick([-1, 1]);
      play(f, [a, a + L], -.95 * dir, 1, f.vol, .95 * dir); };
    if (n0.el.readyState >= 1) go(); else n0.el.addEventListener("loadedmetadata", go, { once: true });
  }
  function schedule(item, fn) {             // every [min, max] seconds, only while it fits
    const next = () => setTimeout(() => { if (on && fits(item.when)) fn(item); next(); }, R(...item.every) * 1000);
    next();
  }

  async function start() {
    ac = new AudioContext(); master = ac.createGain(); master.connect(ac.destination);
    try { cfg = await (await fetch(LV.sounds, { cache: "no-cache" })).json(); } catch (e) { cfg = { beds: [], spots: [] }; }
    // paths in sounds.json are relative to sounds.json itself (engine default or a scene's own override)
    const base = new URL(LV.sounds, location.href);
    for (const s of [...(cfg.beds || []), ...(cfg.spots || []), ...(cfg.flyovers || [])]) s.src = new URL(s.src, base).href;
    try { cuts = await (await fetch(new URL(cfg.cuts || "cuts.json", base), { cache: "no-cache" })).json(); } catch (e) { cuts = {}; }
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
});
