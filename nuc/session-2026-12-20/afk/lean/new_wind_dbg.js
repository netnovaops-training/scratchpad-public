  // 12-20 tug (Jason "the foreground branches don't move at all especially during hurricanes"): branches and
  // hanging items lean with the wind (+x, like the clouds) and gust on top of their sway.
  // 12-20 perf rewrite (same motion): the w42 version wrote style.transform on every element every frame, which made
  // Chrome rebuild its compositor layers (Layerize) each frame: /home trace 9.8 -> 4.3 ms per main frame without it.
  // matrix(), translateZ(0) and will-change: transform did not avoid it, and a second Web Animation on top of the CSS
  // sway is refused by the compositor ("incompatible animations", trace bitmask 64). So each element now has exactly
  // one compositor animation on `rotate`: calm = an exact clone of its CSS hang-sway (same keyframes, timing and start
  // time; the CSS one is switched off); windy = sway + lean sampled at 15/s for 20 s, rebuilt every 20 s or when the
  // wind moves by .06. Each rebuild starts from the value on screen now (phases integrated, wind eased over 3 s), so
  // there are no jumps; the lean fades in over wind 0-.06 (was a small step at .03).
  (function wind() {
    if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const SPAN = 20000, HZ = 15, EASE = 3000, st = new Map();   // element -> its state
    const ss = u => u <= 0 ? 0 : u >= 1 ? 1 : u * u * (3 - 2 * u);
    const bez = (x1, y1, x2, y2) => p => {   // CSS cubic-bezier: solve x(s) = p, return y(s)
      let s = p; for (let i = 0; i < 8; i++) { const x = 3 * x1 * s * (1 - s) ** 2 + 3 * x2 * s * s * (1 - s) + s ** 3 - p,
        d = 3 * x1 * (1 - s) ** 2 + 6 * (x2 - x1) * s * (1 - s) + 3 * (1 - x2) * s * s; if (Math.abs(x) < 1e-5 || !d) break; s -= x / d; }
      s = Math.min(1, Math.max(0, s)); return 3 * y1 * s * (1 - s) ** 2 + 3 * y2 * s * s * (1 - s) + s ** 3; };
    const EASES = { "ease-in-out": bez(.42, 0, .58, 1), ease: bez(.25, .1, .25, 1), linear: p => p, "ease-in": bez(.42, 0, 1, 1), "ease-out": bez(0, 0, .58, 1) };
    const lean = (it, k, i, W, p1, p2) => -ss(W / .06) * (k * (.4 + 3.2 * W * W) + k * (.3 + 2.6 * W) * (.7 * Math.sin(p1 + i * 1.7) + .3 * Math.sin(p1 * 2.9 + i))
      + (it ? .8 * W * Math.sin(p2 + i * 2.3) : 0));
    function adopt(e, i) {   // take over the CSS sway: same keyframes, timing and start time, run by Web Animations
      const css = e.getAnimations().find(a => a.animationName === "hang-sway"); if (!css || css.startTime == null) return null;
      const kf = css.effect.getKeyframes(), tm = css.effect.getComputedTiming(), deg = v => parseFloat(v) || 0;
      const s = { i, it: e.classList.contains("hang-item"), a0: deg(kf[0].rotate), a1: deg(kf[kf.length - 1].rotate),
        ez: EASES[kf[0].easing] || EASES["ease-in-out"], kf: kf.map(k => ({ rotate: k.rotate, easing: k.easing })),
        dur: tm.duration, delay: tm.delay, dir: tm.direction, t0: css.startTime, an: null, mode: "" };
      s.k = s.it ? 2.2 : 1; s.p1 = 0; s.p2 = 0; s.W = 0; s.at = 0;
      e.style.animation = "none";   // the CSS one goes; calm() below starts its clone in the same task
      return s;
    }
    const swayAt = (s, t) => {   // the CSS sway's angle at document time t
      const l = (t - s.t0 - s.delay) / s.dur, n = Math.floor(l); let p = l - n;
      if (s.dir === "alternate" ? n % 2 : s.dir === "reverse") p = 1 - p;
      return s.a0 + (s.a1 - s.a0) * s.ez(p); };
    function calm(e, s) {
      s.an && s.an.cancel();
      s.an = e.animate(s.kf, { duration: s.dur, delay: s.delay, direction: s.dir, iterations: Infinity });
      s.an.startTime = s.t0; s.mode = "calm"; s.W = 0;
    }
    function windy(e, s, Wto, now) {   // phases and wind as they are on screen now, then 20 s ahead
      if (s.mode === "windy") { const j = Math.min(s.Ws.length - 1, Math.max(0, Math.round((now - s.at) / 1000 * HZ)));
        s.p1 = s.P1[j]; s.p2 = s.P2[j]; s.W = s.Ws[j]; }
      else { s.p1 = now / 1000 * .6; s.p2 = now / 1000 * 4; s.W = 0; }
      const n = SPAN / 1000 * HZ, dt = 1 / HZ, kf = [], P1 = [], P2 = [], Ws = []; let p1 = s.p1, p2 = s.p2;
      for (let j = 0; j <= n; j++) {
        const t = now + j * 1000 / HZ, W = s.W + (Wto - s.W) * ss((t - now) / EASE);
        P1.push(p1); P2.push(p2); Ws.push(W);
        kf.push({ rotate: (swayAt(s, t) + lean(s.it, s.k, s.i, W, p1, p2)).toFixed(3) + "deg" });
        p1 += (.6 + 1.2 * W) * dt; p2 += (4 + 3 * W) * dt;
      }
      s.an && s.an.cancel();
      s.an = e.animate(kf, { duration: SPAN, fill: "forwards" }); s.an.startTime = now;
      Object.assign(s, { mode: "windy", at: now, P1, P2, Ws, Wto }); if (s.i === 6) (window.__lb ||= []).push([Math.round(now), +Wto.toFixed(3)]);
    }
    setInterval(() => {
      const sky = window.gardenSky || {}, W = Math.min(1.3, (sky.wind || 0) + .3 * (sky.gale || 0)), now = document.timeline.currentTime;
      const els = [...document.querySelectorAll(".addon-hang .hang-branch, .addon-hang .hang-branch > .hang-item")];
      for (const [e, s] of st) if (!e.isConnected) { s.an && s.an.cancel(); st.delete(e); }
      els.forEach((e, i) => {
        let s = st.get(e); if (!s) { s = adopt(e, i); if (!s) return; st.set(e, s); calm(e, s); }
        if (s.mode === "calm") { if (W >= .03) windy(e, s, W, now); return; }
        const age = now - s.at;
        if (s.Wto < .001 && W < .03 && age > EASE + 200) calm(e, s);    // eased down to no lean: back to the plain sway
        else if (W < .03 && s.Wto >= .001) windy(e, s, 0, now);          // wind dropped: ease the lean out
        else if (W >= .03 && (Math.abs(W - s.Wto) > .06 || age > SPAN - 1500)) windy(e, s, W, now);
      });
    }, 1000);
  })();
})();
