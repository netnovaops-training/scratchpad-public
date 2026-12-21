/* beta-mount.js - 12-19 mounts ivy-pond on the live engine, then loads the add-ons named in ?add= (comma list,
   names = folders under addons/). ?time=day|night pins the time, ?wx=rain|wind|clear the weather. After 4 s it
   measures 6 s of frames and posts {fps, p95ms} to the parent (the beta page shows the cost of each add-on). */
(() => {
  "use strict";
  const q = new URLSearchParams(location.search), box = document.getElementById("scene");
  const add = (q.get("add") || "").split(",").filter(n => /^[a-z0-9-]+$/.test(n));
  const PICKS = { clear: ["clear", 4], rain: ["rain", 8], wind: ["clear", 26], storm: ["thunderstorm", 20] }, P = PICKS[q.get("wx")];
  box.dataset.season = q.get("season") || "summer";
  window.Living.mount(box, { manifest: "living/manifest.json", scene: "ivy-pond", controls: null,
                             wxFeed: P ? () => ({ icon: P[0], mph: P[1] }) : () => null, time: q.get("time") })
    .then(L => {
      box.style.setProperty("--ar", String(L.scene.w / (L.scene.h * (1 + (L.scene.sky_extend || 0)))));
      const k = window.gardenSky; if (k && k.pinTime && q.get("time")) k.pinTime(q.get("time"));
      for (const n of add) { const s = document.createElement("script"); s.src = `addons/${n}/addon.js?v=BETAV`; document.head.append(s); }
      setTimeout(() => { const t = []; let last = performance.now(); const end = last + 6000;
        (function f(now) { t.push(now - last); last = now; if (now < end) requestAnimationFrame(f);
          else { t.sort((a, b) => a - b); const fps = t.length / 6, p95 = t[Math.floor(t.length * .95)];
            parent.postMessage({ beta: "perf", add: add.join(",") || "none", fps: +fps.toFixed(1), p95: +p95.toFixed(1) }, location.origin); } })(last); }, 4000);
    }).catch(e => console.error("beta mount", e));
})();
