/* screen-osd.js - old-TV volume display for /screen (2026-12-18, Jason: "MUS + or - and SFX + or -", "high dark
   contrast bars flash on the screen that scale up like an old tv at the bottom", "small to large", "stay on for
   three seconds and disappear", "according to how loud or soft the volume is").
   12-18 b (Jason: "volume up or down move both of them unless one is muted"): one band can hold two rows.
   ScreenOSD.show([{kind: "mus" | "sfx", value: 0-100, muted}]): per row the label, 20 bars that grow from short
   to tall (a staircase) lit up to the volume, and the number, or MUTE. It appears at once (pressed again and
   again, so no entrance motion), stays 3 s after the last change, then fades out. Screen readers already hear
   the sliders and buttons, so the band is aria-hidden. 12-18 c: a "bri" row (brightness), optional text for the number. Checked: osd_check.py (bars per value, rows, 3 s hide). */
(() => {
  const N = 20, HOLD = 3000;
  const band = document.createElement("div");
  band.id = "osd"; band.setAttribute("aria-hidden", "true");
  const rows = {};
  for (const kind of ["mus", "sfx", "bri", "wx"]) {   // 12-18 wx: a weather change arriving (label = weather name)
    const r = document.createElement("div"); r.className = "osd-row"; r.dataset.kind = kind;
    const label = document.createElement("span"); label.className = "osd-label"; label.textContent = kind.toUpperCase();
    const bars = document.createElement("span"); bars.className = "osd-bars";
    for (let i = 0; i < N; i++) {
      const b = document.createElement("i");
      b.style.setProperty("--h", String(0.18 + 0.82 * (i / (N - 1))));   // short on the left, full height on the right
      bars.appendChild(b);
    }
    const num = document.createElement("span"); num.className = "osd-num";
    r.append(label, bars, num); band.appendChild(r); rows[kind] = r;
  }
  document.body.appendChild(band);
  let t = 0;
  function show(list) {
    const shown = new Set(list.map((x) => x.kind));
    for (const kind in rows) rows[kind].hidden = !shown.has(kind);
    for (const { kind, value, muted, text, label } of list) {
      const v = Math.max(0, Math.min(100, Math.round(value))), lit = muted ? 0 : Math.round(v / 100 * N), r = rows[kind];
      r.classList.toggle("muted", !!muted); if (label) r.querySelector(".osd-label").textContent = label;
      r.querySelector(".osd-num").textContent = muted ? "MUTE" : text || String(v);
      r.querySelectorAll("i").forEach((b, i) => { b.className = i < lit ? (i === lit - 1 ? "on tip" : "on") : ""; });
    }
    band.classList.add("show");
    clearTimeout(t); t = setTimeout(() => band.classList.remove("show"), HOLD);
  }
  window.ScreenOSD = { show };
})();
