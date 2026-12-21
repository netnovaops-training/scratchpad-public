/* living-story.js - Living Scenes story moments (12-17). Jason: "Can the alligator appear to see the frog? The frog
   jumps into the water and disappears, and the alligator then smiles and goes under the water ... and then waves of
   water are supposed to appear after him" + "it didn't look like it did anything".
   A story = a list of steps in scene.json (moment "story"), played on "actors": full-frame cut-out layers, each in its
   own wrapper so they can move (translate / rotate / scale) and swap faces (e.g. gator -> gator smile) without a jump.
   Steps (scene px for points, seconds for times):
     {"show": actor, "fade": s}           {"hide": actor, "fade": s}          {"wait": s}
     {"rise": actor, "secs", "ring": [x, y]}   surfaces from under the water with ripples, then bobs
     {"turn": actor, "deg", "secs"}             leans / looks (rotation round the animal's centre)
     {"hop": actor, "from": layer to hide, "rest": layer shown instead, "refl": reflection layer, "to": [x, y],
      "height", "secs"}                         crouch, arc through the air, plunge: splash + rings, gone
     {"face": actor, "to": face name, "fade"}   cross-fade to another painting of the same animal (only if it exists)
     {"sink": actor, "secs", "ring": [x, y], "rings": n}   slides under, opacity out, waves spread after it
   Moves use the Web Animations API (smooth, interruptible) on the separate translate / rotate / scale properties so
   they never fight each other. Reduced motion: only cross-fades. Missing actor files: that step is skipped.
   Outcome: written 2026-12-17; checked by story_check.py frame sheets (afternoon light). */
Living.part("story", LV => {
  const sc = LV.scene, stage = LV.stage, calm = LV.calm;
  const wait = s => new Promise(r => setTimeout(r, s * 1000));
  const px = ([x, y]) => [x / sc.w, y / sc.h];
  const actors = {};
  function centroid(img) {                  // animal centre (0..1) from its alpha
    const c = document.createElement("canvas"); c.width = 192; c.height = Math.round(192 * sc.h / sc.w);
    const x = c.getContext("2d"); x.drawImage(img, 0, 0, c.width, c.height);
    const d = x.getImageData(0, 0, c.width, c.height).data; let sx = 0, sy = 0, n = 0, by = 0;
    for (let i = 3; i < d.length; i += 4) if (d[i] > 60) { const j = (i - 3) / 4, y = Math.floor(j / c.width); sx += j % c.width; sy += y; n++; by = Math.max(by, y); }
    return n ? [sx / n / c.width, sy / n / c.height, (by + 1) / c.height] : [.5, .5, .5];   // centre x, y, waterline
  }
  function actor(name) {
    if (actors[name] !== undefined) return actors[name];
    const a = (sc.actors || {})[name];
    if (!a) return (actors[name] = null);
    const box = document.createElement("div"); box.className = "moment actor"; box.style.opacity = 0;
    const faces = {};
    for (const [face, src] of Object.entries({ main: a.src, ...(a.faces || {}) })) {
      const im = Object.assign(document.createElement("img"), { src, alt: "", className: "face" });
      im.style.opacity = face === "main" ? 1 : 0; box.append(im); faces[face] = im;
    }
    // 12-17 Jason "reflection ... both": an actor with "reflect" gets a live mirror image (flipped at its waterline,
    // squashed 25 % for the low viewing angle, faint, slightly soft); it moves with the animal, and in a hop it is
    // driven the opposite way so it drops away as the animal rises.
    let rf = null;
    if (a.reflect) { rf = Object.assign(document.createElement("img"), { src: a.src, alt: "", className: "face refl" }); box.prepend(rf); }
    // 12-18 props (meadow swing + treehouse glow): "blend" sets mix-blend-mode; a blended light ("top") goes above the
    // time / weather tints, so the night tint does not darken the window it is lighting
    if (a.blend) box.style.mixBlendMode = a.blend;
    (a.top ? stage.querySelector(".gll") : stage.querySelector(".season")).before(box);
    const act = actors[name] = { box, faces, rf, c: [.5, .5, .5] };
    // story_check 12-17: actors made lazily were still loading (blank) at the frog's take-off and its centre was
    // unknown (it flew from the wrong spot). play() now awaits act.ready for every actor before the first step.
    act.ready = Promise.all(Object.values(faces).map(im => im.decode().catch(() => {}))).then(() => {
      act.c = centroid(faces.main);
      // "pivot" [x, y] scene px: turn round that point (a swing's rope top), not the centre
      const o = a.pivot ? [a.pivot[0] / sc.w, a.pivot[1] / sc.h] : act.c;
      box.style.transformOrigin = `${o[0] * 100}% ${o[1] * 100}%`;
      if (rf) rf.style.transformOrigin = `${act.c[0] * 100}% ${act.c[2] * 100}%`; });
    return act;
  }
  const anim = (el, kf, secs, easing = "ease-in-out") =>
    el.animate(kf, { duration: calm && !("opacity" in kf[0] && Object.keys(kf[0]).length === 1) ? 1 : secs * 1000, easing, fill: "forwards" }).finished;
  const ringLoop = (pt, every, n, big) => {
    const [x, y] = px(pt); let i = 0;
    const one = () => LV.rings.push({ x, y, r: 0, m: big ? 110 : 60, v: big ? .55 : .4 });
    one(); const t = setInterval(() => { if (++i >= n) clearInterval(t); else one(); }, every * 1000);
  };

  const STEP = {
    async show(s, a) { await anim(a.box, [{ opacity: getComputedStyle(a.box).opacity }, { opacity: 1 }], s.fade ?? 1.5); },
    async hide(s, a) { await anim(a.box, [{ opacity: getComputedStyle(a.box).opacity }, { opacity: 0 }], s.fade ?? 1.5); },
    async rise(s, a) {
      if (s.ring) ringLoop(s.ring, 1.1, Math.ceil((s.secs || 3.5) / 1.1) + 1, true);
      await Promise.all([
        anim(a.box, [{ opacity: 0 }, { opacity: 1 }], (s.secs || 3.5) * .8, "ease-out"),
        anim(a.box, [{ translate: "0 1.2%" }, { translate: "0 0" }], s.secs || 3.5, "cubic-bezier(.2,0,0,1)")]);
      if (!calm) a.bob = a.box.animate([{ scale: "1" }, { scale: "1.004 0.996" }, { scale: "1" }],
        { duration: 3400, iterations: Infinity, easing: "ease-in-out" });         // breathing bob on the surface
    },
    async turn(s, a) { await anim(a.box, [{ rotate: getComputedStyle(a.box).rotate === "none" ? "0deg" : getComputedStyle(a.box).rotate }, { rotate: `${s.deg || -2}deg` }], s.secs || 1.2); },
    async face(s, a) {
      const to = a.faces[s.to]; if (!to) return;
      await Promise.all(Object.entries(a.faces).map(([k, im]) =>
        anim(im, [{ opacity: getComputedStyle(im).opacity }, { opacity: k === s.to ? 1 : 0 }], s.fade ?? .9)));
    },
    async hop(s, a) {
      const from = s.from && actor(s.from), rest = s.rest && actor(s.rest), refl = s.refl && actor(s.refl);
      a.box.style.opacity = 1;                                    // same frame: the frog leaves the cluster
      if (rest) rest.box.style.opacity = 1;
      if (from) { from.box.getAnimations().forEach(x => x.cancel()); from.box.style.opacity = 0; }
      if (refl) { refl.box.style.opacity = 1; anim(refl.box, [{ opacity: 1 }, { opacity: 0 }], .35); }
      if (calm) { await anim(a.box, [{ opacity: 1 }, { opacity: 0 }], .6); return; }
      const [tx, ty] = px(s.to), dx = tx - a.c[0], dy = ty - a.c[1], h = (s.height || 45) / sc.h, secs = s.secs || .75;
      await anim(a.box, [{ scale: "1" }, { scale: "1.06 0.86" }], .16, "ease-out");      // crouch
      const kf = [];
      for (let i = 0; i <= 12; i++) {                             // parabola, stretched in the air
        const t = i / 12, y = dy * t - 4 * h * t * (1 - t);
        kf.push({ translate: `${dx * t * 100}% ${y * 100}%`, scale: t < .15 ? "0.94 1.12" : t > .85 ? "1.04 0.94" : "0.97 1.06",
                  rotate: `${(t - .5) * 18}deg`, offset: t });
      }
      if (a.rf) a.rf.animate(kf.map(k => ({ translate: `0 ${-2 * parseFloat(k.translate.split(" ")[1])}%`, offset: k.offset })),
        { duration: secs * 1000, easing: "linear", fill: "forwards" });                  // mirror moves the other way
      await anim(a.box, kf, secs, "linear");
      LV.splash && LV.splash(tx, ty, 14);
      ringLoop(s.to, .35, 4, false);
      await anim(a.box, [{ opacity: 1, translate: `${dx * 100}% ${dy * 100}%`, scale: "1.04 0.94" },
                         { opacity: 0, translate: `${dx * 100}% ${(dy + .012) * 100}%`, scale: "0.7 0.5" }], .22, "ease-in");   // plunge
    },
    async sink(s, a) {
      if (a.bob) { a.bob.cancel(); a.bob = null; }
      if (s.ring) setTimeout(() => ringLoop(s.ring, .55, s.rings || 5, true), (s.secs || 3) * 400);   // waves after him
      await Promise.all([
        anim(a.box, [{ translate: "0 0" }, { translate: "0 1.4%" }], s.secs || 3, "cubic-bezier(.4,0,1,1)"),
        anim(a.box, [{ opacity: 1 }, { opacity: 0 }], (s.secs || 3) * .9, "ease-in")]);
    },
  };
  let busy = false;                         // one story at a time (a second press or the timer would fight it)
  async function play(m) { if (busy) return; busy = true; try { await run(m); } finally { busy = false; } }
  async function run(m) {
    const names = new Set(m.story.flatMap(s => Object.entries(s).filter(([k]) => k in STEP || ["from", "rest", "refl"].includes(k)).map(([, v]) => v)));
    await Promise.all([...names].map(n => actor(n)).filter(Boolean).map(a => a.ready));
    for (const s of m.story) {
      if (s.wait) { await wait(s.wait); continue; }
      const k = Object.keys(STEP).find(x => x in s); if (!k) continue;
      const a = actor(s[k]); if (!a) continue;                    // missing file: skip that step
      await STEP[k](s, a);
    }
    for (const a of Object.values(actors)) if (a && !a.home) {    // tidy: story actors back to rest, hidden
      if (a.rf) a.rf.getAnimations().forEach(x => x.cancel());
      a.box.getAnimations().forEach(x => x.cancel()); a.box.style.opacity = 0;
      for (const [k, im] of Object.entries(a.faces)) { im.getAnimations().forEach(x => x.cancel()); im.style.opacity = k === "main" ? 1 : 0; }
    }
  }
  LV.story = play;

  // ---- residents (12-17 Jason: "a herd of ducks on the back of the pond tending to their feathers and one shaking
  // water off. There needs to be something going on in the back") --------------------------------------------------
  // scene.json "residents": [{ "actors": [...], "when": {"time": [...], "dry": true}, "enter": {"dx", "secs"},
  // "exit": {"dx", "secs"}, "shake": true }]. While "when" fits they paddle in (drift + fade, staggered), then each
  // bobs on its own rhythm, preens now and then (a quick head-down tilt) and one sometimes shakes (fast wobble + a
  // ripple inside the water). When it stops fitting they paddle off and fade (longer outro).
  const st = LV.root.dataset;
  const fits = w => !w || ((!w.time || w.time.includes(st.time)) && (!w.season || w.season.includes(st.season)) &&
    (!w.weather || w.weather.includes(st.weather)) && (!w.dry || ((LV.sky ? LV.sky.rain : 0) < .2 && st.season !== "winter")));
  // 12-18: idle "swing" = a pendulum from the pivot, wider in wind (each half swing re-reads the wind);
  // idle "flicker" = a lamp-lit window, opacity breathing a little; default = the ducks' bob + preen
  function swing(a, R) {
    let dir = 1;
    const half = () => { if (!a.home) return;
      const w = LV.sky ? Math.min(1, LV.sky.wind || 0) : .2, amp = 2.2 + 7 * w;
      a.sw = a.box.animate([{ rotate: `${-dir * amp}deg` }, { rotate: `${dir * amp}deg` }],
        { duration: R(1500, 1800), easing: "ease-in-out", fill: "forwards" });
      dir = -dir; a.sw.finished.then(half, () => {}); };
    half();
  }
  function flicker(a, R) {
    const one = () => { if (!a.home) return;
      a.box.animate([{ filter: "brightness(1)" }, { filter: `brightness(${R(.78, .92)})` }, { filter: "brightness(1)" }],
        { duration: R(900, 2400), easing: "ease-in-out" });
      a.pt = setTimeout(one, R(1500, 6000)); };
    a.pt = setTimeout(one, R(500, 3000));
  }
  function idle(a, R, kind) {
    if (kind === "swing") return calm ? undefined : swing(a, R);
    if (kind === "flicker") return calm ? undefined : flicker(a, R);
    a.bob = a.box.animate([{ transform: "translateY(0)" }, { transform: "translateY(0.09%)" }, { transform: "translateY(0)" }],
      { duration: R(2600, 4200), iterations: Infinity, easing: "ease-in-out", delay: -R(0, 3000) });
    const preen = () => { if (!a.home) return;
      a.box.animate([{ rotate: "0deg" }, { rotate: `${R(-5, -2.5)}deg`, offset: .35 }, { rotate: `${R(-5, -2.5)}deg`, offset: .7 }, { rotate: "0deg" }],
        { duration: R(1400, 2600), easing: "ease-in-out" });
      a.pt = setTimeout(preen, R(7000, 16000)); };
    a.pt = setTimeout(preen, R(2000, 9000));
  }
  function shake(a) {
    if (!a.home) return;
    a.box.animate([0, 4, -4, 3.5, -3.5, 2.5, -2, 0].map(d => ({ rotate: `${d}deg`, scale: d ? "1.03 0.97" : "1" })),
      { duration: 750, easing: "linear" });
    LV.rings.push({ x: a.c[0], y: a.c[1] + .01, r: 0, m: 26, v: .45 });
  }
  for (const R0 of sc.residents || []) {
    const R = (x, y) => x + Math.random() * (y - x);
    let present = false, busyR = false;
    const list = () => R0.actors.map(actor).filter(Boolean);
    async function arrive() {
      busyR = true; const as = list(); await Promise.all(as.map(a => a.ready));
      const E = R0.enter || {}, dx = (E.dx ?? 40) / sc.w * 100, secs = calm ? .5 : E.secs || 10;
      await Promise.all(as.map((a, i) => new Promise(ok => setTimeout(() => {
        a.home = true; idle(a, R, R0.idle);
        Promise.all([a.box.animate([{ opacity: 0 }, { opacity: 1 }], { duration: secs * 700, easing: "ease-out", fill: "forwards" }).finished,
          a.box.animate([{ translate: `${dx}% 0` }, { translate: "0 0" }], { duration: secs * 1000, easing: "cubic-bezier(.2,0,0,1)", fill: "forwards" }).finished]).then(ok);
      }, i * R(400, 1200)))));
      busyR = false;
    }
    async function leave() {
      busyR = true; const as = list();
      const X = R0.exit || {}, dx = (X.dx ?? -60) / sc.w * 100, secs = calm ? .5 : X.secs || 14;
      await Promise.all(as.map((a, i) => new Promise(ok => setTimeout(() => {
        a.home = false; clearTimeout(a.pt); if (a.sw) a.sw.cancel();
        Promise.all([a.box.animate([{ opacity: getComputedStyle(a.box).opacity }, { opacity: 0 }], { duration: secs * 1000, easing: "ease-in", fill: "forwards" }).finished,
          a.box.animate([{ translate: "0 0" }, { translate: `${dx}% 0` }], { duration: secs * 1000, easing: "ease-in-out", fill: "forwards" }).finished])
          .then(() => { a.bob && a.bob.cancel(); ok(); });
      }, i * R(300, 900)))));
      busyR = false;
    }
    setInterval(() => {
      if (busyR || storyOn()) return;
      const want = fits(R0.when);
      if (want && !present) { present = true; arrive(); }
      else if (!want && present) { present = false; leave(); }
      else if (present && R0.shake && !calm && Math.random() < .04) { const as = list(); shake(as[Math.floor(Math.random() * as.length)]); }
    }, 1000);
  }
  function storyOn() { return busy; }
});
