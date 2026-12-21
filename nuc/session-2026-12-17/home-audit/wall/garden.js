/* garden.js - the Garden theme's pictures for /home (2026-12-17). Loaded before home.js; home.js calls
   window.HomeGarden.on(), .weather(), .cards() and .picker(). No inline script or style: CSP-safe (CSSOM only).
   - Region from the browser's time zone, one direction per US zone, named after its biggest city (Jason 12-17):
     east New York, north Chicago, south Phoenix (Mountain), west Los Angeles. Unknown zone = east.
   - Header: a sky picked by the hour and the weather icon wx returns (it looks the city up from the visitor's address),
     two trees and a flower bed for the region and season laid over it; 20 Dec - 1 Jan one of 6 Christmas scenes
     with snow instead, for every region. The page background follows the header picture, washed pale.
   - Cards: a light flower photo each, changing every 3 hours. East uses Robin's own garden photos first (taken in this
     season, or undated outside winter), the drawn regional flowers fill the rest; other regions show their own drawn
     flowers with about 1 in 4 of the real photos mixed in. No people, no trip landscapes.
   - First visit (no theme saved in this browser): a two-picture choice at the bottom, Space or Garden. */
(() => {
  "use strict";
  const BASE = "garden/";
  const BLOCK = 3 * 3600 * 1000;
  const g = { man: null, on: false, icon: null, built: "", scene: null };
  // preview switches for screenshots only (?g-region=west&g-date=2027-04-20T08:00&g-wx=rain): pin place, time, weather
  const Q = new URLSearchParams(location.search);
  const NOW = () => { const d = Q.get("g-date"); const t = d ? new Date(d) : null; return t && !isNaN(t) ? t : new Date(); };
  const BLOCKNOW = () => Math.floor(NOW().getTime() / BLOCK);

  const ZONES = {
    east: ["America/New_York", "America/Detroit", "America/Toronto", "America/Indiana/", "America/Kentucky/", "America/Louisville", "America/Fort_Wayne", "America/Montreal"],
    north: ["America/Chicago", "America/Winnipeg", "America/Menominee", "America/North_Dakota/", "America/Indiana/Knox", "America/Indiana/Tell_City"],
    south: ["America/Phoenix"],   // 12-17 v2: the desert is Phoenix only; the mountain zones moved to rockies
    rockies: ["America/Denver", "America/Boise", "America/Edmonton", "America/Shiprock"],
    west: ["America/Los_Angeles", "America/Vancouver", "America/Tijuana", "Pacific/Honolulu", "America/Anchorage"],
  };
  // 12-17 v2 (Jason): Alaska is not a region, its scenes rotate in for everyone (ALASKA_EVERY); British is Casey's set,
  // built but off until her access is back: both can be pinned for a preview (?g-region=alaska|british).
  const PIN_ONLY = ["alaska", "british"], ALASKA_EVERY = 6;
  function region() {
    if (ZONES[Q.get("g-region")] || PIN_ONLY.includes(Q.get("g-region"))) return Q.get("g-region");
    let tz = ""; try { tz = Intl.DateTimeFormat().resolvedOptions().timeZone || ""; } catch (e) { /* old browser */ }
    let best = "east", len = 0;   // longest prefix wins, so Indiana/Knox (Central) beats Indiana/ (Eastern)
    for (const [r, list] of Object.entries(ZONES)) for (const z of list) if (tz.startsWith(z) && z.length > len) { best = r; len = z.length; }
    return best;
  }
  const SEASONS = ["winter", "winter", "spring", "spring", "spring", "summer", "summer", "summer", "autumn", "autumn", "autumn", "winter"];
  function season(d) { return SEASONS[d.getMonth()]; }
  function seasonWeek(d) {   // meteorological seasons: Mar 1, Robin 1, Sep 1, Dec 1; 13 weeks each
    const m = d.getMonth(), start = new Date(m < 2 ? d.getFullYear() - 1 : d.getFullYear(), m < 2 ? 11 : m - (m - 2) % 3, 1);
    return Math.min(13, Math.floor((d - start) / 864e5 / 7) + 1);
  }
  function seasonLine(d) {
    const w = seasonWeek(d), s = season(d), part = w <= 4 ? "Early" : w <= 9 ? "Mid" : "Late";
    return `${part} ${s}, week ${w} of 13`;
  }
  // Jason 12-17: "some days just around Christmas do a winter wonderland background for everyone": 20 Dec - 1 Jan,
  // every region (Phoenix and LA too), one of the 6 Christmas scenes with falling snow, header and page.
  function christmas(d) { const m = d.getMonth(), day = d.getDate(); return (m === 11 && day >= 20) || (m === 0 && day <= 1); }
  function hash(s) { let h = 2166136261; for (const ch of String(s)) h = Math.imul(h ^ ch.charCodeAt(0), 16777619) >>> 0; return h; }
  function pick(list, seed) { return list && list.length ? list[hash(seed) % list.length] : null; }
  function shuffled(list, seed) {
    const a = list.slice(); let s = hash(seed) || 1;
    for (let i = a.length - 1; i > 0; i--) { s = (s * 1664525 + 1013904223) >>> 0; const j = s % (i + 1); [a[i], a[j]] = [a[j], a[i]]; }
    return a;
  }

  function skyName(icon, h) {
    if (icon === "storm") return "storm";
    if (icon === "snow") return "snow";
    if (icon === "fog") return "fog";
    if (icon === "rain") return "light-rain";
    if (h < 5 || h >= 21) return "night-clear";
    if (icon === "cloud") return h < 7 ? "dawn" : h >= 19 ? "dusk" : "overcast";
    if (h < 7) return "dawn";
    if (h >= 20) return "dusk";
    if (h >= 19) return "sunset";
    if (h >= 17) return "golden-hour";
    if (icon === "cloud-sun") return ["partly-cloudy", "high-cirrus", "after-rain"][BLOCKNOW() % 3];
    return h < 10 ? "morning-clear" : "midday-clear";
  }
  const TREES = {
    east: { spring: ["dogwood-bloom", "redbud-bloom", "crabapple-bloom", "maple-spring", "birch"], summer: ["maple-summer", "birch"],
            autumn: ["maple-autumn", "birch"], winter: ["pine-snow", "bare-winter"] },
    south: { spring: ["palo-verde", "mesquite"], summer: ["mesquite", "palo-verde"], autumn: ["mesquite", "olive"], winter: ["mesquite", "olive"] },
    west: { spring: ["jacaranda", "palm", "olive"], summer: ["jacaranda", "palm"], autumn: ["palm", "olive"], winter: ["palm", "olive"] },
  };
  TREES.north = TREES.east;
  TREES.rockies = { spring: ["birch", "pine-snow"], summer: ["birch", "pine-snow"], autumn: ["birch", "pine-snow"], winter: ["pine-snow", "bare-winter"] };
  TREES.alaska = TREES.rockies; TREES.british = TREES.east;
  const FLOWERS_FROM = { rockies: "north", alaska: "north", british: "east" };   // no flower sets of their own yet
  const BEDS = { spring: "spring-tulips", summer: "summer-perennials", autumn: "autumn-mums", winter: "winter-evergreen" };
  function bedFor(r, s) { return r === "south" ? "desert-succulents" : r === "west" ? "coastal-mediterranean" : BEDS[s]; }
  const have = (kind, name) => g.man && Array.isArray(g.man[kind]) && g.man[kind].includes(name);
  // absolute: a url() inside a CSS variable resolves against the stylesheet (themes/), not this page
  const url = (p) => `url("${new URL(BASE + p, document.baseURI).href}?v=${g.man ? g.man.v : 1}")`;

  // whole pre-rendered scenes come in 5 moods per region and season (scene/<region>-<season>-<mood>.webp)
  const MOOD = { dawn: "morning", "morning-clear": "morning", "midday-clear": "day", "partly-cloudy": "day",
    "high-cirrus": "day", "after-rain": "day", "golden-hour": "evening", sunset: "evening", dusk: "night",
    "night-clear": "night", overcast: "wet", "light-rain": "wet", storm: "wet", fog: "wet", snow: "wet" };
  // Jason 12-17: a choice at the top, "Pre-rendered" (one drawn scene) or "Stitched" (sky + cut-out trees and bed)
  const STYLE_KEY = "home-garden-style";
  function styleNow() {
    const q = Q.get("g-mode"); if (q === "scene" || q === "layers") return q;
    let v = null; try { v = localStorage.getItem(STYLE_KEY); } catch (e) { /* private mode */ }
    return v === "scene" || v === "layers" ? v : (g.man && g.man.mode) || "scene";
  }
  function styleBox() {
    let box = document.getElementById("gstyle");
    const themes = document.getElementById("themes");
    if (!box && themes) {
      box = document.createElement("fieldset"); box.id = "gstyle"; box.className = "gstyle";
      const lg = document.createElement("legend"); lg.textContent = "Garden picture"; box.append(lg);
      for (const [v, name] of [["scene", "Pre-rendered"], ["layers", "Stitched"]]) {
        const lab = document.createElement("label"); lab.className = "gstyle-opt";
        const im = new Image(160, 67); im.alt = ""; im.decoding = "async"; im.src = BASE + "style-" + v + ".webp";
        im.addEventListener("error", () => im.remove(), { once: true });
        const row = document.createElement("span");
        const r = document.createElement("input"); r.type = "radio"; r.name = "gstyle"; r.value = v;
        r.addEventListener("change", () => {
          try { localStorage.setItem(STYLE_KEY, v); } catch (e) { /* private mode */ }
          g.built = ""; scene();
        });
        row.append(r, name); lab.append(im, row); box.append(lab);
      }
      themes.after(box);
    }
    if (!box) return;
    box.hidden = !g.on;
    const cur = styleNow(); for (const r of box.querySelectorAll("input")) r.checked = r.value === cur;
  }

  function img(cls, src) {
    const i = new Image(); i.className = cls; i.alt = ""; i.decoding = "async"; i.src = BASE + src + "?v=" + (g.man ? g.man.v : 1);
    i.addEventListener("error", () => i.remove(), { once: true });
    return i;
  }
  function bird(n) {
    const s = document.createElement("span"); s.className = "gbird b" + n;
    s.innerHTML = '<svg viewBox="0 0 22 10" aria-hidden="true"><path d="M1 8 Q6 1 11 7 Q16 1 21 8" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>';
    return s;
  }
  function FULL() {
    try { const q = new URLSearchParams(location.search).get("g-layout"); if (q) return q === "full"; return localStorage.getItem("g-layout") === "full"; }
    catch (e) { return false; }
  }
  function scene() {
    const top = document.querySelector(".top");
    if (!top || !g.man) return;
    const now = NOW(), h = now.getHours(), r = region(), s = season(now), blk = BLOCKNOW();
    const xm = christmas(now) && g.man.xmas && g.man.xmas.length;
    const sky = skyName(g.icon, h);
    // Jason 12-17: cards follow the season and the hour (garden.css): warm for summer and day, dark blue at night
    const rootEl = document.documentElement;
    rootEl.dataset.gseason = s; rootEl.dataset.gtime = h < 6 || h >= 20 ? "night" : h >= 17 ? "evening" : "day";
    const key = [r, s, sky, xm ? "x" : "", blk, styleNow()].join("|");
    if (key === g.built && g.scene && g.scene.isConnected) return;
    g.built = key;
    const box = document.createElement("div"); box.className = "gscene"; box.setAttribute("aria-hidden", "true");
    box.classList.toggle("xmas", !!xm);
    box.classList.toggle("night", h < 6 || h >= 20);
    box.classList.toggle("wet", ["rain", "storm", "snow", "fog"].includes(g.icon));
    const skyEl = document.createElement("div"); skyEl.className = "gsky";
    // Jason 12-17: a second version where the model draws the whole scene (sky, trees and beds in one picture).
    // "scene" mode uses scene/<region>-<season>-<sky>.webp when one exists; else the layered sky + cut-outs.
    const mode = styleNow();
    const whole = !xm && mode === "scene" && Array.isArray(g.man.scene) ? (() => {
      const ak = r !== "british" && !Q.get("g-region") && blk % ALASKA_EVERY === 0 && g.man.scene.includes("alaska-" + s + "-" + MOOD[sky]);
      let rr = ak ? "alaska" : r;
      if (!g.man.scene.some((n) => n.startsWith(rr + "-"))) rr = { rockies: "south", alaska: "west", british: "east" }[rr] || "east";   // v1 has no such set
      const want = rr + "-" + s + "-" + MOOD[sky];
      return g.man.scene.includes(want) ? want : pick(g.man.scene.filter((n) => n.startsWith(rr + "-" + s + "-")), "s" + blk);
    })() : null;
    box.classList.toggle("whole", !!whole);
    const pic = xm ? url("xmas/" + pick(g.man.xmas, "x" + blk) + ".webp")
      : whole ? url((g.man.scenedir || "scene") + "/" + whole + ".webp") : url("sky/" + (have("sky", sky) ? sky : "morning-clear") + ".webp");
    skyEl.style.backgroundImage = pic;
    box.append(skyEl);
    // Jason 12-17: the page background follows the header (same sky or Christmas scene, washed pale under the cards)
    const root = document.documentElement;
    root.style.setProperty("--gpage", pic);
    root.classList.toggle("gsnowing", !!xm || g.icon === "snow");
    if (xm || g.icon === "snow") { const sn = document.createElement("div"); sn.className = "gsnow"; box.append(sn); }
    if (!xm && !whole) {
      const trees = shuffled((TREES[r][s] || []).filter((t) => have("tree", t)), r + s + blk);
      if (trees[0]) box.append(img("gtree l", "sprite/tree-" + trees[0] + ".webp"));
      if (trees[1]) box.append(img("gtree r", "sprite/tree-" + trees[1] + ".webp"));
      const bed = bedFor(r, s);
      if (have("bed", bed)) { const b = document.createElement("div"); b.className = "gbed"; b.style.backgroundImage = url("sprite/bed-" + bed + ".webp"); box.append(b); }
    }
    // 12-17 v2 (Jason: "beds ... as something to put on top of the background as an add on"): the v2 scenes have no
    // beds drawn in, so a region bed sits on the ground in front (front-on cut-outs suit the eye-level scenes).
    if (whole) {
      const place = whole.split("-")[0];
      if (have("addon", "bed-" + place)) box.append(img("gaddon bed", "addon/bed-" + place + ".webp"));
    }
    const birds = document.createElement("div"); birds.className = "gbirds"; birds.append(bird(1), bird(2), bird(3));
    box.append(birds);
    // Jason 12-17: "the header becomes the background and everything slides over" (preview: ?g-layout=full or
    // localStorage g-layout=full; becomes the default once Jason approves). The scene is then a fixed layer on <body>.
    const full = FULL();
    root.classList.toggle("gfull", full);
    if (g.scene) g.scene.remove();
    if (full) document.body.prepend(box); else top.prepend(box);
    g.scene = box;
  }

  function pool() {
    const now = NOW(), r = region(), s = season(now), m = g.man;
    const ai = ((m.flower[r] || m.flower[FLOWERS_FROM[r]] || {})[s] || []).map((f) => "flower/" + f);
    if (!Array.isArray(m.robin)) return ai;
    const real = m.robin.filter((j) => j.s === s || (!j.s && s !== "winter")).map((j) => "robin/" + j.f);
    if (r === "east") return real.length >= 12 ? real : real.concat(ai);   // real first, the drawn ones fill in
    // Jason 12-17: "possibly randomly in others": other regions get their own drawn flowers with about 1 in 4 real
    const few = shuffled(real, "r" + BLOCKNOW()).slice(0, Math.ceil(ai.length / 3));
    return ai.concat(few);
  }
  // 12-17 speed: a card's flower photo is set when it comes within ~400px of the screen (cold Garden load was 795 KB)
  const near = "IntersectionObserver" in window ? new IntersectionObserver((es) => { for (const e of es) {
    if (!e.isIntersecting) continue; const c = e.target; near.unobserve(c);
    if (g.on && c.dataset.gp) { c.style.setProperty("--gphoto", c.dataset.gp); c.classList.add("gphoto"); delete c.dataset.gp; } } },
    { rootMargin: "400px 0px" }) : null;
  function cards() {
    icons();
    const list = document.querySelectorAll("main .card:not(.ghost), main .app");   // cards and app tiles
    if (!g.on || !g.man) { list.forEach((c) => { c.classList.remove("gphoto"); c.style.removeProperty("--gphoto"); delete c.dataset.gp; if (near) near.unobserve(c); }); return; }
    const p = shuffled(pool(), "c" + BLOCKNOW());
    let i = 0;
    list.forEach((c) => {
      if (!p.length) return;
      const u = url(p[i++ % p.length]);
      if (near && !c.classList.contains("gphoto")) { c.dataset.gp = u; near.observe(c); }   // 12-17 speed: only near the screen
      else c.style.setProperty("--gphoto", u), c.classList.add("gphoto");
    });
  }
  // Jason 12-17: garden-lifestyle icons on the app tiles while Garden is on (garden/icons/<name>.webp, one drawing per
  // app; the season ring is CSS). The normal icon comes back when Garden is off or a garden one is missing.
  const ICON_RE = /\/icons\/([a-z]+?)(?:-(?:action|drama|celebration|busy|frantic))?\.webp/;
  function gicon(im) {
    if (!im || !im.closest || !im.closest(".app .glyph")) return;
    if (g.on) {
      if (im.dataset.gorig) return;
      const m = ICON_RE.exec(im.src); if (!m || im.src.includes("/garden/icons/")) return;
      im.dataset.gorig = im.src;
      im.addEventListener("error", () => { if (im.dataset.gorig) { const o = im.dataset.gorig; delete im.dataset.gorig; im.dataset.gnone = "1"; im.src = o; } }, { once: true });
      if (!im.dataset.gnone) im.src = BASE + "icons/" + m[1] + ".webp";
    } else if (im.dataset.gorig) { const o = im.dataset.gorig; delete im.dataset.gorig; im.src = o; }
  }
  function icons() { document.querySelectorAll("main .app .glyph img").forEach(gicon); }
  document.addEventListener("load", (e) => { if (e.target && e.target.tagName === "IMG") gicon(e.target); }, true);
  // 12-17 fix: tile pictures load detached and are attached afterwards (home.js), so 'load' never reached us on a
  // fresh Garden load. Swap each one as it is attached; re-attaching after the swap is a no-op (gorig is set).
  new MutationObserver((ms) => { if (!g.on) return;
    for (const m of ms) for (const n of m.addedNodes) if (n.tagName === "IMG") gicon(n); })
    .observe(document.querySelector("main") || document.body, { childList: true, subtree: true });
  /* ---------- critters (Jason 12-17): "stars and fireflys ... ants and critters during the day and night both fun and
     bad that animate". Day: ants, bees, butterflies, ladybugs, dragonflies cross the page; night: stars over the
     header, fireflies (CSS glow, no picture) and moths, crickets, frogs. Bad ones (aphids, slugs, snails, beetles,
     wasps, mosquitoes) crawl along the top of a card that has a problem. At most 5 at once; nothing under Motion off
     or reduced motion. Pictures: garden/critters/<name>.webp (cut-outs, 12-17). Decorative: aria-hidden, no clicks. */
  const CRIT = {
    day: ["ant", "honeybee", "ladybug", "monarch", "dragonfly", "hummingbird", "earthworm"],
    night: ["luna-moth", "cricket", "tree-frog"],
    badDay: ["aphid", "japanese-beetle", "wasp", "caterpillar", "slug", "snail"],
    badNight: ["slug", "snail", "mosquito"],
    walk: new Set(["ant", "ladybug", "earthworm", "cricket", "tree-frog", "aphid", "japanese-beetle", "caterpillar", "slug", "snail"]),
  };
  const crit = { box: null, timer: 0, n: 0 };
  const still = () => document.documentElement.classList.contains("still") || matchMedia("(prefers-reduced-motion: reduce)").matches;
  const isNight = () => { const h = NOW().getHours(); return h < 6 || h >= 20; };
  const rnd = (a, b) => a + Math.random() * (b - a);
  function critBox() {
    if (crit.box && crit.box.isConnected) return crit.box;
    crit.box = document.createElement("div"); crit.box.className = "gcritters"; crit.box.setAttribute("aria-hidden", "true");
    document.body.append(crit.box); return crit.box;
  }
  function stars() {
    const top = document.querySelector(".gscene"); if (!top || top.querySelector(".gstars")) return;
    const st = document.createElement("div"); st.className = "gstars";
    for (let i = 0; i < 40; i++) { const d = document.createElement("i");
      d.style.left = rnd(0, 100) + "%"; d.style.top = rnd(0, 55) + "%"; d.style.animationDelay = -rnd(0, 6) + "s"; st.append(d); }
    top.append(st);
  }
  function sprite(name, x0, y0, x1, y1, secs, size, cls) {
    const box = critBox(); if (crit.n >= 5) return;
    const im = new Image(); im.alt = ""; im.decoding = "async"; im.className = "gcrit " + (cls || "");
    im.src = BASE + "critters/" + name + ".webp";
    im.style.setProperty("--x0", x0 + "px"); im.style.setProperty("--y0", y0 + "px");
    im.style.setProperty("--x1", x1 + "px"); im.style.setProperty("--y1", y1 + "px");
    im.style.setProperty("--s", size + "px"); im.style.setProperty("--flip", x1 < x0 ? "-1" : "1");
    im.style.animationDuration = secs + "s";
    crit.n++;
    const done = () => { if (im.isConnected) { im.remove(); crit.n--; } };
    im.addEventListener("animationend", done, { once: true }); im.addEventListener("error", done, { once: true });
    box.append(im);
  }
  function firefly() {
    const box = critBox(); if (crit.n >= 5) return;
    const f = document.createElement("i"); f.className = "gfly";
    const W = innerWidth, H = innerHeight;
    f.style.setProperty("--x0", rnd(0, W) + "px"); f.style.setProperty("--y0", rnd(H * .3, H) + "px");
    f.style.setProperty("--x1", rnd(0, W) + "px"); f.style.setProperty("--y1", rnd(H * .2, H) + "px");
    f.style.animationDuration = rnd(9, 16) + "s"; crit.n++;
    f.addEventListener("animationend", () => { f.remove(); crit.n--; }, { once: true }); box.append(f);
  }
  function critSpawn() {
    if (!g.on || still() || document.hidden) return;
    const W = innerWidth, H = innerHeight, night = isNight(), left = Math.random() < .5;
    // a card with a problem gets a pest along its top edge (fixed layer, so the card's place on screen now)
    const sick = [...document.querySelectorAll("main .app[data-s=bad], main .app[data-s=warn], main .card[data-s=bad], main .card[data-s=warn]")]
      .filter((c) => { const r = c.getBoundingClientRect(); return r.bottom > 0 && r.top < H; });
    if (sick.length && Math.random() < .5) {
      const r = sick[Math.floor(Math.random() * sick.length)].getBoundingClientRect();
      const list = night ? CRIT.badNight : CRIT.badDay, n = list[Math.floor(Math.random() * list.length)];
      return sprite(n, r.left + 8, r.top - 18, r.right - 40, r.top - 18, rnd(18, 30), 30, "walk");
    }
    if (night && Math.random() < .7) return firefly();
    const list = night ? CRIT.night : CRIT.day, n = list[Math.floor(Math.random() * list.length)];
    if (CRIT.walk.has(n)) {   // walkers cross along the bottom of the screen
      const y = H - rnd(24, 60);
      return sprite(n, left ? -60 : W + 20, y, left ? W + 20 : -60, y, rnd(16, 28), n === "tree-frog" ? 40 : 28, "walk");
    }
    sprite(n, left ? -70 : W + 20, rnd(H * .1, H * .6), left ? W + 20 : -70, rnd(H * .1, H * .7), rnd(9, 15), n === "hummingbird" ? 46 : 40, "fly");
  }
  function critters() {
    clearInterval(crit.timer);
    if (!g.on || still()) { if (crit.box) crit.box.replaceChildren(); crit.n = 0; return; }
    if (isNight()) stars();
    critSpawn(); crit.timer = setInterval(critSpawn, 7000);
  }
  function seasonText() {
    let el = document.getElementById("season");
    if (!el) {
      const date = document.getElementById("date"); if (!date) return;
      el = document.createElement("p"); el.id = "season"; el.className = "season"; date.after(el);
    }
    el.hidden = !g.on; el.textContent = seasonLine(NOW());
  }

  async function load() {
    if (g.man) return true;
    try {
      // 12-17 v2 preview (?g-v2=1): the straight-lens scenes + bed add-ons from index-v2.json, scene2/; live stays v1
      const r = await fetch(BASE + (Q.get("g-v2") ? "index-v2.json" : "index.json"), { cache: "no-cache", credentials: "same-origin" });
      if (r.ok) g.man = await r.json();
    } catch (e) { /* no pictures: the palette alone still works */ }
    return !!g.man;
  }
  async function on(yes) {
    g.on = !!yes;
    seasonText();
    styleBox();
    if (!g.on) { cards(); document.documentElement.style.removeProperty("--gpage"); document.documentElement.classList.remove("gsnowing"); critters();
      delete document.documentElement.dataset.gseason; delete document.documentElement.dataset.gtime; return; }
    if (Q.get("g-wx")) g.icon = Q.get("g-wx");
    if (await load() && g.on) { styleBox(); scene(); cards(); critters(); }
  }
  function weather(icon) { if (Q.get("g-wx")) icon = Q.get("g-wx");
    if (typeof icon === "string" && icon !== g.icon) { g.icon = icon; if (g.on && g.man) scene(); } }
  setInterval(() => { if (g.on && g.man && !document.hidden) { scene(); cards(); seasonText(); } }, 10 * 60 * 1000);

  /* first visit: two pictures, pick one; the choice is saved the same way the Theme buttons save it */
  function picker(opts) {
    if (opts.saved) return;
    const main = document.getElementById("main"); if (!main || document.getElementById("firstlook")) return;
    const sec = document.createElement("section"); sec.className = "firstlook"; sec.id = "firstlook";
    const fs = document.createElement("fieldset");
    const lg = document.createElement("legend"); lg.textContent = "Choose how your page looks";
    const hint = document.createElement("p"); hint.className = "hint"; hint.textContent = "You can change it any time with the Theme buttons at the top.";
    fs.append(lg, hint);
    const saved = document.createElement("p"); saved.className = "saved"; saved.setAttribute("role", "status");
    for (const [t, name, alt] of [["deep-space", "Space", "Space: a dark night sky with a glowing ring and star-lit cards"],
                                  ["garden", "Garden", "Garden: a sky with trees and a flower bed, light cards with flower photos"]]) {
      const lab = document.createElement("label"); lab.className = "lookopt";
      const im = new Image(640, 400); im.alt = alt; im.loading = "lazy"; im.decoding = "async";
      im.src = BASE + "preview-" + (t === "garden" ? "garden" : "space") + ".webp";
      const row = document.createElement("span");
      const r = document.createElement("input"); r.type = "radio"; r.name = "firstlook"; r.value = t;
      r.checked = document.documentElement.dataset.theme === t;
      r.addEventListener("change", () => { opts.choose(t); saved.textContent = `Saved. Your page now uses ${name}.`; });
      row.append(r, name); lab.append(im, row); fs.append(lab);
    }
    sec.append(fs, saved); main.append(sec);
  }

  window.HomeGarden = { on, weather, cards, picker, region, seasonLine, now: NOW };
})();
