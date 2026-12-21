/* living-map.js - Living Scenes progress map (12-17; was part of live.js). Preview pages only.
   progress.json (progress.py / the pack job list) lists each planned clip as done / making / queued / retry; the map
   is the scene picture with every part boxed + lettered, data only from progress.json (base, w, h, parts, items), so
   any new background or pack gets the same map. Tap a done part, or Play on its card: the clip plays in place.
   Needs #pmap, #pnow, #prog, #plist on the page. Outcome: moved 2026-12-17, checked by mapcheck.py. */
Living.part("map", LV => {
  if (!document.getElementById("pmap")) return;
  const pct = (v, of) => (v / of * 100) + "%";
  // 12-17 Jason "send the progress ... a progress and a completed and a placeholder": progress.json (watch_pond.sh,
  // rewritten after every clip) lists each planned clip as done / making / queued / retry; done ones play on tap.
  // 12-17 Jason "the background and map of each part and the number ... progress and play button": the map is the
  // scene picture with each part boxed + lettered (data only from progress.json: base, w, h, parts), so every new
  // background works the same way. Tap a done part (or Play on its card) = its clip plays in place on the picture.
  const LBL = { done: "Done", making: "Making now", queued: "Queued", retry: "Retry queued" };
  const RANK = { making: 3, done: 2, retry: 1, queued: 0 };
  function mapPlace(el, box, p) {
    Object.assign(el.style, { left: pct(box[0], p.w), top: pct(box[1], p.h), width: pct(box[2], p.w), height: pct(box[3], p.h) });
  }
  function playOnMap(it, p) {
    const map = document.getElementById("pmap"); map.querySelector("video.inplace")?.remove();
    const v = document.createElement("video"); v.className = "inplace";
    Object.assign(v, { src: it.src, muted: true, playsInline: true, loop: true, autoplay: true });
    mapPlace(v, it.box, p); map.append(v); v.play().catch(() => {});
    map.scrollIntoView({ behavior: LV.calm ? "auto" : "smooth", block: "nearest" });
    document.getElementById("pnow").textContent = `Playing ${it.part}: ${it.label}`;
  }
  function stepBar(step) {
    const [a, b] = step.split("/").map(Number), bar = document.createElement("div");
    bar.className = "bar"; bar.setAttribute("role", "progressbar");
    bar.setAttribute("aria-valuemin", 0); bar.setAttribute("aria-valuemax", b); bar.setAttribute("aria-valuenow", a);
    bar.setAttribute("aria-label", `step ${a} of ${b}`);
    const fill = document.createElement("i"); fill.style.width = pct(a, b); bar.append(fill);
    return bar;
  }
  function drawMap(p) {
    const map = document.getElementById("pmap"); if (!map || !p.parts) return;
    let img = map.querySelector("img");
    if (!img) { img = document.createElement("img"); img.alt = "Map of the pond parts being animated"; map.append(img); }
    if (img.getAttribute("src") !== p.base) img.src = p.base;
    map.querySelectorAll(".pb").forEach(e => e.remove());
    for (const [L, part] of Object.entries(p.parts)) {
      const mine = p.items.filter(i => i.part === L);
      const st = mine.reduce((s, i) => RANK[i.status] > RANK[s] ? i.status : s, "queued");
      const done = mine.filter(i => i.status === "done").length;
      const b = document.createElement("button"); b.className = "pb " + st; b.type = "button";
      mapPlace(b, part.box, p);
      b.innerHTML = "<span></span>"; b.firstChild.textContent = `${L} ${done}/${mine.length}`;
      b.title = `${part.name}: ${done} of ${mine.length} done`; b.setAttribute("aria-label", b.title);
      const first = mine.find(i => i.src);
      b.disabled = !first; if (first) b.onclick = () => playOnMap(first, p);
      map.append(b);
    }
  }
  async function progress() {
    let p = null;
    try { const r = await fetch(LV.progress || "progress.json", { cache: "no-cache" }); if (r.ok) p = await r.json(); } catch (e) { /* none yet */ }
    if (!p) return;
    document.getElementById("prog").textContent = `Videos: ${p.done} of ${p.expect} ready (updated ${p.at}).`;
    drawMap(p);
    const box = document.getElementById("plist"); box.textContent = "";
    p.items.forEach((it, n) => {
      const li = document.createElement("li"); li.className = "pc " + it.status;
      const media = document.createElement("div"); media.className = "pm";
      if (it.src) {
        const v = document.createElement("video");
        Object.assign(v, { src: it.src, muted: true, playsInline: true, loop: true, preload: "metadata", controls: true });
        media.append(v);
      } else media.textContent = it.status === "making" ? "⏳" : "…";
      const cap = document.createElement("p");
      const tag = document.createElement("span"); tag.className = "tag"; tag.textContent = `#${n + 1}` + (it.part ? ` · ${it.part}` : "");
      const b = document.createElement("b"); b.textContent = LBL[it.status] || it.status;
      cap.append(tag, " ", b, document.createElement("br"), it.label);
      if (it.status === "making" && it.step) {
        const [a, t] = it.step.split("/"); cap.append(stepBar(it.step), `step ${a} of ${t}`);
      }
      if (it.src && it.box) {
        const pl = document.createElement("button"); pl.type = "button"; pl.className = "play";
        pl.textContent = "▶ Play on map"; pl.onclick = () => playOnMap(it, p); cap.append(document.createElement("br"), pl);
      }
      li.append(media, cap); box.append(li);
    });
  }
  progress(); setInterval(progress, 60000);   // auto update every minute
});
