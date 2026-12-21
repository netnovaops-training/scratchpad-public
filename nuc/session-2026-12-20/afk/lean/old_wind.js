  // 12-20 tug (Jason "the foreground branches don't move at all especially during hurricanes"): branches and
  // hanging items lean with the wind (+x, like the clouds) and gust on top of their CSS sway; per frame, transform only.
  (function wind() {
    if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    let els = [], seen = 0, idle = false;
    const tick = now => {
      requestAnimationFrame(tick);
      if (now - seen > 2000) { seen = now; els = [...document.querySelectorAll(".addon-hang .hang-branch, .addon-hang .hang-branch > .hang-item")]; }
      const s = window.gardenSky || {}, W = Math.min(1.3, (s.wind || 0) + .3 * (s.gale || 0)), T = now / 1000;
      if (W < .03) { if (!idle) { els.forEach(e => e.style.transform = ""); idle = true; } return; }
      idle = false;
      els.forEach((e, i) => {
        const it = e.classList.contains("hang-item"), k = it ? 2.2 : 1, f = .6 + 1.2 * W;
        const a = -(k * (.4 + 3.2 * W * W) + k * (.3 + 2.6 * W) * (.7 * Math.sin(T * f + i * 1.7) + .3 * Math.sin(T * f * 2.9 + i)) + (it ? .8 * W * Math.sin(T * (4 + 3 * W) + i * 2.3) : 0));
        e.style.transform = `rotate(${a.toFixed(2)}deg)`;
      });
    };
    requestAnimationFrame(tick);
  })();
})();
