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
  const BLOCK = 4 * 3600 * 1000;   // 12-17 Jason: the garden changes every 4 hours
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
  const PIN_ONLY = ["alaska", "british", "japan"], ALASKA_EVERY = 6;
  // 12-17 Jason: "a location changer so others can move": a place chosen in the Garden place list (this browser)
  const PLACE_KEY = "g-region";
  function savedPlace() { let v = null; try { v = localStorage.getItem(PLACE_KEY); } catch (e) { /* private mode */ }
    return ZONES[v] || v === "alaska" || v === "japan" ? v : null; }
  function region() {
    if (ZONES[Q.get("g-region")] || PIN_ONLY.includes(Q.get("g-region"))) return Q.get("g-region");
    if (savedPlace()) return savedPlace();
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
    const q = Q.get("g-mode"); if (q === "scene" || q === "live") return q;
    if (HERO()) return "live";   // 12-18 hero layout: the lake is always the banner
    let v = null; try { v = localStorage.getItem(STYLE_KEY); } catch (e) { /* private mode */ }
    return v === "live" ? v : "scene";   // 12-18 Jason: Stitched retired, Live (the lake) instead; Pre-rendered by default
  }
  function styleBox() {
    let box = document.getElementById("gstyle");
    const themes = document.getElementById("themes");
    if (!box && themes) {
      box = document.createElement("fieldset"); box.id = "gstyle"; box.className = "gstyle";
      const lg = document.createElement("legend"); lg.textContent = "Garden picture"; box.append(lg);
      for (const [v, name] of [["scene", "Pre-rendered"], ["live", "Live"]]) {
        const lab = document.createElement("label"); lab.className = "gstyle-opt";
        const im = new Image(160, 67); im.alt = ""; im.decoding = "async"; im.src = BASE + "style-" + v + ".webp";
        im.addEventListener("error", () => im.remove(), { once: true });
        const row = document.createElement("span");
        const r = document.createElement("input"); r.type = "radio"; r.name = "gstyle"; r.value = v;
        r.addEventListener("change", () => {
          const was = styleNow();
          try { localStorage.setItem(STYLE_KEY, v); } catch (e) { /* private mode */ }
          if (was === "live" && v !== "live") { location.reload(); return; }   // stops the Live engine cleanly
          g.built = ""; scene();
        });
        row.append(r, name); lab.append(im, row); box.append(lab);
      }
      themes.after(box);
      // 12-17: Garden place: Auto (from the time zone) or a region, kept in this browser
      const pl = document.createElement("fieldset"); pl.id = "gplace"; pl.className = "gstyle gplace";
      const plg = document.createElement("legend"); plg.textContent = "Garden place"; pl.append(plg);
      const lab = document.createElement("label"); lab.className = "gplace-l";
      const sel = document.createElement("select"); sel.id = "gplace-sel";
      for (const [v, name] of [["", "Auto, from your time zone"], ["east", "East: New York"], ["north", "North: Chicago"],
                               ["south", "South: Arizona desert"], ["west", "West: California"],
                               ["rockies", "Rockies: Colorado"], ["alaska", "Alaska: Anchorage"], ["japan", "Japan: a temple garden"]]) {
        const o = document.createElement("option"); o.value = v; o.textContent = name; sel.append(o);
      }
      sel.value = savedPlace() || "";
      sel.addEventListener("change", () => {
        try { if (sel.value) localStorage.setItem(PLACE_KEY, sel.value); else localStorage.removeItem(PLACE_KEY); } catch (e) { /* private mode */ }
        g.built = ""; scene(); cards(); seasonText();
      });
      const vis = document.createElement("span"); vis.className = "vh"; vis.textContent = "Garden place";
      lab.append(vis, sel); pl.append(lab); box.after(pl);
    }
    const plBox = document.getElementById("gplace"); if (plBox) plBox.hidden = !g.on;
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
  function HERO() {   // 12-18 Jason: live lake banner on top, the tree picture below it
    try { const q = new URLSearchParams(location.search).get("g-layout"); if (q) return q === "hero"; return localStorage.getItem("g-layout") !== "full"; }   // 12-18: hero is the default
    catch (e) { return false; }
  }
  function FULL() {
    if (HERO()) return false;
    try { const q = new URLSearchParams(location.search).get("g-layout"); if (q) return q === "full"; return localStorage.getItem("g-layout") !== "card"; }   // 12-17 full is the default
    catch (e) { return false; }
  }
  // ---------- 12-17 grounding v2: slot maps (garden-art/tools/slot_map.py) ----------
  // Each scene has slots [x, y, s, maxH, maxW, ph]: base point (0..1 of the picture), size from distance, the tallest
  // item in metres and the widest base (0..1 of the picture width) that passed the hitbox test with 5 plain shapes.
  // An item goes on a slot only when its own box fits that slot and does not cover one already placed. At layout the
  // real picture size is checked again (naturalWidth / naturalHeight) and the item is shrunk to its slot, so a wrong
  // catalogue number cannot make it spill off (Jason 12-17: "test what happens if ... a large image pops up instead of
  // a small one"). ?g-stress=1 lies about sizes, shapes and count on purpose; window.gGround reports what the guards did.
  const MPX = 0.31, IMG_W = 1344, IMG_H = 768, CAP = .42, MAX_ITEMS = 16;
  const SEAS = { winter: "w", spring: "s", summer: "u", autumn: "a" };
  const PEOPLE = /person-|neighbor-/, ANIMAL = /\/(cat|dog-|deer|rabbit|squirrel)/;
  const CLUSTER = /\/(plant-|flower-|bush-|pot-)/;
  const NIGHT = /\/(lantern-|path-light|tiki-torch|firepit-|chiminea|fireplace-|fire-table|campfire)/;
  const HUES = /\/(flower-|bush-rose|plant-trailing|pot-geranium|plant-hydrangea|plant-lavender|plant-heuchera|plant-camellia)/;
  const STRESS = Q.get("g-stress") === "1";
  function cover() {                                       // where the picture lands: background cover, centre 62%
    const el = g.scene, W = el ? el.clientWidth : innerWidth, H = el ? el.clientHeight : innerHeight;
    const k = Math.max(W / IMG_W, H / IMG_H), w = IMG_W * k, h = IMG_H * k;
    return { W, x: (W - w) / 2, y: (H - h) * 0.62, w, h };
  }
  function groundLayout() {
    const layer = g.scene && g.scene.querySelector(".gground"); if (!layer) return;
    const c = cover(); let clamped = 0;
    for (const im of layer.children) {
      const d = im.dataset, s = +d.s, x = c.x + (+d.x + +d.dx) * c.w, y = c.y + (+d.y + +d.dy) * c.h;
      let hgt = +d.m * s * MPX * c.h * +d.sc;
      const a = im.naturalHeight ? im.naturalWidth / im.naturalHeight : +d.a;     // the real shape once it has loaded
      const k = Math.min(1, (+d.mh * s * MPX * c.h) / hgt, (+d.mw * c.w * +d.sc) / (hgt * a), (CAP * c.h) / hgt,
        (y - c.y - .02 * c.h) / hgt);
      if (k < .999) { hgt *= Math.max(0, k); clamped++; }
      im.style.left = x + "px"; im.style.top = y + "px"; im.style.height = Math.max(6, hgt) + "px";
      const base = "translate(-50%,-100%) rotate(" + d.r + "deg) scaleX(" + d.fl + ")";
      if (+d.tip) {                                   // tipped: lies on its side, pivot at the bottom corner it falls toward
        const key = "gtip:" + d.blk + ":" + im.src.split("/").pop().split("?")[0], seen = (() => { try { return localStorage.getItem(key); } catch (e) { return 1; } })();
        im.style.transformOrigin = (+d.tip > 0 ? "100%" : "0%") + " 100%";
        const down = base + " rotate(" + (+d.tip * 84) + "deg)";
        if (seen || still() || d.fell) im.style.transform = down;
        else { im.style.transform = base; d.fell = 1; setTimeout(() => { im.classList.add("gfall"); im.style.transform = down;
          try { localStorage.setItem(key, "1"); } catch (e) { /* private mode */ } }, 1500 + Math.random() * 4000); }
      } else im.style.transform = base;
      im.hidden = x < -40 || x > c.W + 40 || hgt < 6;
    }
    // last guard (stress test 12-17: a wrong shape in the catalogue made two items cover each other): measure the
    // drawn boxes; when two from different slots overlap by more than a third of the smaller, hide the smaller one
    const R = [...layer.children].filter((i) => !i.hidden).map((i) => { const h = parseFloat(i.style.height), a = i.naturalHeight ? i.naturalWidth / i.naturalHeight : +i.dataset.a;
      const x = parseFloat(i.style.left), y = parseFloat(i.style.top); return { i, k: i.dataset.x + "," + i.dataset.y, l: x - h * a / 2, r: x + h * a / 2, t: y - h, b: y, area: h * h * a }; });
    let hid = 0;
    for (let u = 0; u < R.length; u++) for (let v = u + 1; v < R.length; v++) {
      const A = R[u], B = R[v]; if (A.k === B.k || A.i.hidden || B.i.hidden) continue;
      const w = Math.min(A.r, B.r) - Math.max(A.l, B.l), h = Math.min(A.b, B.b) - Math.max(A.t, B.t);
      if (w > 0 && h > 0 && w * h > Math.min(A.area, B.area) / 3) { (A.area < B.area ? A : B).i.hidden = true; hid++; }
    }
    if (window.gGround) { window.gGround.clamped = clamped; window.gGround.hidden = hid; }
  }
  addEventListener("resize", () => { clearTimeout(groundLayout.t); groundLayout.t = setTimeout(groundLayout, 150); });
  // 12-17 (Jason: "the background gets dark ... the sprites don't"): items take the picture's light. Sample the ground
  // part of the scene (below its lawn line) at 48 px wide: brightness sets --gb, colour sets --gs (saturation) and
  // --gw (warm cast, sepia). Lanterns and fires (.lit) keep their own glow.
  function lightItems(layer, name, g0) {
    const im = new Image(); im.decoding = "async";
    im.addEventListener("load", () => {
      try {
        const W = 48, H = Math.round(48 * im.naturalHeight / im.naturalWidth), cv = document.createElement("canvas"); cv.width = W; cv.height = H;
        const cx = cv.getContext("2d", { willReadFrequently: true }); cx.drawImage(im, 0, 0, W, H);
        const y0 = Math.min(H - 2, Math.floor((g0 || .6) * H)), d = cx.getImageData(0, y0, W, H - y0).data, all = cx.getImageData(0, 0, W, H).data;
        let La = 0; for (let i = 0; i < all.length; i += 4) La += .2126 * all[i] + .7152 * all[i + 1] + .0722 * all[i + 2]; La /= all.length / 4 * 255;
        let r = 0, gg = 0, b = 0, n = 0; for (let i = 0; i < d.length; i += 4) { r += d[i]; gg += d[i + 1]; b += d[i + 2]; n++; }
        r /= n * 255; gg /= n * 255; b /= n * 255;
        const L = .2126 * r + .7152 * gg + .0722 * b, mx = Math.max(r, gg, b), sat = mx ? (mx - Math.min(r, gg, b)) / mx : 0;
        // snow stays bright at night: the darker of the ground and the whole picture wins
        layer.style.setProperty("--gb", Math.min(1.08, Math.max(.25, Math.min(L / .42, La / .36))).toFixed(2));
        layer.style.setProperty("--gs", Math.min(1, Math.max(.45, .5 + sat * 1.2)).toFixed(2));
        layer.style.setProperty("--gw", Math.min(.35, Math.max(0, (r - b) * 1.2)).toFixed(2));
      } catch (e) { /* no canvas: items keep plain light */ }
    }, { once: true });
    im.src = BASE + (g.man.scenedir || "scene") + "/" + name + ".webp";
  }
  function ground(box, name, season, blk) {
    const sp = g.man.spots && g.man.spots[name]; if (!sp || !sp.p || !sp.p.length) return;
    const place = name.split("-")[0], se = SEAS[season] || "", c0 = cover(), dark = /-(night|evening)$/.test(name);
    const rnd = (k) => hash(name + blk + k) / 4294967296;
    const slot = (p) => ({ x: p[0], y: p[1], s: p[2], mh: p[3] == null ? 9 : p[3], mw: p[4] == null ? 1 : p[4],
      ch: p[6] == null ? 9 : p[6], lb: p[7] == null ? "FBTH" : p[7] });   // 12-17 ch: room before things already drawn; lb: F B T H
    const vis = sp.p.map(slot).filter((p) => { const px = c0.x + p.x * c0.w; return px > 30 && px < c0.W - 30; });
    if (!vis.length) return;
    const report = { tried: 0, placed: 0, rejected: 0, clamped: 0, stress: STRESS };
    const wOf = (m, a, s) => m * s * MPX * a * IMG_H / IMG_W;
    const fits = (m, a, p) => m <= p.mh && wOf(m, a, p.s) <= p.mw && m * p.s * MPX <= CAP;
    const boxOf = (m, a, p, wide) => { const h = m * p.s * MPX, w = wOf(m, a, p.s) * (wide || 1); return [p.x - w / 2, p.x + w / 2, p.y - h, p.y]; };
    const put = [];
    const hits = (b) => put.some((q) => { const o = q.box; return b[0] < o[1] - .01 && b[1] > o[0] + .01 && b[2] < o[3] && b[3] > o[2]; });
    const add = (f, m, a, p, extra) => put.push(Object.assign({ f, m, a, p, box: boxOf(m, a, p), sc: 1, dx: 0, dy: 0, r: 0, fl: 1, hue: 0, tip: 0 }, extra));
    // the bed: a near slot wide enough for it, closest to the middle
    if (have("addon", "bed-" + place) && season !== "winter") {   // 12-17 no flower bed in the snow
      const b = vis.filter((p) => p.s >= .45 && fits(1, 1.7, p)).sort((p, q) => Math.abs(p.x - .4) - Math.abs(q.x - .4))[0];
      if (b) add("addon/bed-" + place + ".webp", 1, 1.7, b);
    }
    // 12-17 the catalogue (garden/items.json, edited by hand): one rule set per item, every picture variant listed in
    // index-v2.json "itemfiles" {file: width/height}. Without it, the old list in the manifest still works.
    const cat = g.cat && g.cat.items, files = g.man.itemfiles || {};
    let ok = [];
    if (cat) {
      for (const [n, it] of Object.entries(cat)) {
        if (it.off || it.themes || (it.seasons && !it.seasons.includes(se)) || (it.places && !it.places.split(" ").includes(place)) ||
          (it.time === "night" && !dark) || (it.time === "day" && dark)) continue;
        for (const f in files) if (f.split("~")[0] === n) {
          const [k0, k1] = it.scale || [.85, 1.15], k = k0 + rnd("k" + f) * (k1 - k0);   // Jason: not always the built size
          ok.push(["item/" + f, it.m * k, "", "", files[f], it]);
        }
      }
    } else ok = (g.man.items || []).filter(([f, , ss, pl]) => (!ss || ss.includes(se)) && (!pl || pl.split(" ").includes(place)) && (dark || !NIGHT.test(f)));
    const homeOf = (f, it) => { const sd = it.side || "any"; return typeof sd === "string" ? sd : sd[(f.match(/~(\d+)/) || [])[1]] || "any"; };
    const litOf = (r) => (r[5] ? !!r[5].lit : NIGHT.test(r[0]));
    if (STRESS) ok = ok.map(([f, m, ss, pl, a, it], i) => [f, m * [.25, .5, 2, 4, 6][i % 5], ss, pl, (a || 1) * [.4, 1, 2.5][i % 3], it]);
    let pool = shuffled(ok, "i" + name + blk);
    if (dark) pool = pool.filter(litOf).slice(0, 3).concat(pool.filter((r) => !litOf(r)));   // 1-3 lights first
    const free = shuffled(vis.filter((p) => !put.some((q) => q.p === p)), "p" + name + blk);
    // small side spots inside each slot's own ground (Jason 12-17: more, smaller things): +-1/3 of its free width
    for (const q of free.slice()) if (q.mw > .05) for (const sgn of [-1, 1])
      free.push({ x: q.x + sgn * q.mw / 3, y: Math.min(q.y + .006, .985), s: q.s, mh: Math.min(q.mh, .6), mw: q.mw / 3, ch: q.ch, lb: "F", sub: 1 });
    const want = STRESS ? 40 : c0.W < 700 ? 4 + (blk % 5) : 6 + (blk % 10); let people = 0, animals = 0;   // phone 4-8, desk 6-15
    for (const p of free) {
      if (put.length > want || put.length >= MAX_ITEMS) break;
      const half = p.x < .5 ? "left" : "right";
      const i = pool.findIndex(([f, m, , , a, it]) => {
        report.tried++;
        // Jason 12-17: no crowding what the picture already has (ch), except small things and flower drifts;
        // a tree only on a T spot, a shed or house only on an H spot, a bush on a B spot
        const kind = it && it.kind, small = m < .6 || (it ? it.group : CLUSTER.test(f));
        const good = fits(m, a || 1, p) && (small || m <= p.ch) && !(kind && !p.lb.includes({ tree: "T", building: "H", bush: "B", flowers: "F" }[kind] || "")) && !hits(boxOf(m, a || 1, p)) && !(PEOPLE.test(f) && people) && !(ANIMAL.test(f) && animals) &&
          put.filter((q) => q.f.split("~")[0] === f.split("~")[0]).length < (it ? it.max || 1 : 1) &&
          !(it && ((it.depth === "front" && p.s < .5) || (it.depth === "back" && p.s >= .5) || (homeOf(f, it) !== "any" && homeOf(f, it) !== half && it.mirror === false)));
        if (!good) report.rejected++;
        return good;
      });
      if (i < 0) continue;
      const [f, m, , , a0, it] = pool.splice(i, 1)[0], a = a0 || 1; if (PEOPLE.test(f)) people++; if (ANIMAL.test(f)) animals++;
      const lit = (it ? it.lit : NIGHT.test(f)) ? 1 : 0, grp = it ? it.group : CLUSTER.test(f);
      // Jason 12-17: on the half it was drawn for it stays as is; on the other half it is mirrored so the perspective fits
      const home = it ? homeOf(f, it) : "rand";
      const fl = home === "rand" ? (rnd("f" + f) > .6 ? -1 : 1) : home === "any" || home === half ? 1 : -1;
      // Jason 12-17: plants as drifts, not one: 2-5 copies in two depth rows, bigger and smaller, tilted, mirrored, and
      // flowers in other colours (hue turn), so a wide slot reads as a bed of that plant
      if (grp && p.mw >= wOf(m, a, p.s) * 2.8 && !hits(boxOf(m, a, p, 2.8))) {
        const w = wOf(m, a, p.s), n = Math.min(5, 2 + Math.floor(rnd(f) * 4), Math.floor(p.mw / (w * .55)));
        // Jason 12-17: variations, not new colours: mostly a small shift, sometimes the next colour over
        // (red to orange or yellow, purple to blue), never a rainbow
        const hue = () => { if (!HUES.test(f)) return 0; const v = rnd("h" + f + put.length), sgn = rnd("s" + f + put.length) > .5 ? 1 : -1;
          return v < .35 ? 0 : v < .8 ? Math.round(sgn * (4 + v * 14)) : Math.round(sgn * (30 + v * 25)); };
        add(f, m, a, p, { box: boxOf(m, a, p, 2.8), lit, hue: hue() });   // reserve the whole drift
        for (let k = 1; k < n; k++) {
          const side = k % 2 ? -1 : 1, back = k > 2;
          put.push({ f, m, a, p, box: [0, 0, 0, 0], sc: (back ? .6 : .75) + rnd(f + k) * .35,
            dx: side * w * ((back ? .25 : .5) + rnd(k + f) * .3), dy: back ? -.012 : -.004 * k,
            r: (rnd("r" + k + f) - .5) * 8, fl: rnd("f" + k + f) > .5 ? -1 : 1, lit, hue: hue() });
        }
      } else {
        // Jason 12-17: rain or storms tip light things over (medium ones only in storms); same for the whole 4-hour block
        const wt = it ? it.weight || "medium" : "heavy", wx = g.icon === "storm" ? 2 : ["rain", "light-rain"].includes(g.icon) ? 1 : 0;
        const tip = wx && ((wt === "light" && rnd("t" + f) < (wx === 2 ? .75 : .35)) || (wt === "medium" && wx === 2 && rnd("t" + f) < .3))
          ? (rnd("d" + f) > .5 ? 1 : -1) : 0;
        add(f, m, a, p, { lit, fl, tip });
      }
    }
    put.sort((a, b) => (a.p.y + a.dy) - (b.p.y + b.dy));   // far first, so near things overlap them
    const layer = document.createElement("div"); layer.className = "gground";
    for (const q of put) {
      const im = img("gaddon gg" + (q.lit ? " lit" : ""), q.f), d = im.dataset;
      Object.assign(d, { x: q.p.x, y: q.p.y, s: q.p.s, m: q.m, a: q.a, mh: q.p.mh, mw: q.p.mw, sc: q.sc, dx: q.dx, dy: q.dy, r: q.r, fl: q.fl, tip: q.tip || 0, blk });
      if (q.hue) im.style.setProperty("--hue", q.hue + "deg");
      if (q.sc !== 1) { im.style.setProperty("--sat", (.85 + rnd("t" + q.dx) * .3).toFixed(2)); im.style.setProperty("--bri", (.9 + rnd("b" + q.dx) * .18).toFixed(2)); }
      im.addEventListener("load", () => requestAnimationFrame(groundLayout), { once: true });
      im.addEventListener("error", () => im.remove(), { once: true });                     // a missing picture just goes
      layer.append(im);
    }
    report.placed = put.length; window.gGround = report;
    lightItems(layer, name, sp.g);
    box.append(layer);
    requestAnimationFrame(groundLayout);
  }
  // ---------- 12-17 time-of-day light: [hour, r, g, b, strength] blended between neighbours ----------
  const TINT = [[0, 20, 30, 80, .5], [5, 20, 30, 80, .5], [6, 255, 150, 140, .3], [7.5, 255, 215, 180, .12], [10, 255, 255, 255, 0],
    [16, 255, 255, 255, 0], [17.5, 255, 190, 110, .18], [19, 240, 120, 90, .32], [20.5, 50, 50, 120, .45], [24, 20, 30, 80, .5]];
  function tint() {
    const el = g.scene && g.scene.querySelector(".gtint"); if (!el) return;
    const d = NOW(), h = d.getHours() + d.getMinutes() / 60;
    let i = 0; while (i < TINT.length - 2 && TINT[i + 1][0] <= h) i++;
    const [h0, ...a] = TINT[i], [h1, ...b] = TINT[i + 1], t = Math.min(1, Math.max(0, (h - h0) / (h1 - h0)));
    const v = a.map((x, k) => x + (b[k] - x) * t), dark = g.scene.classList.contains("night") ? .5 : 1;
    el.style.backgroundColor = "rgb(" + v.slice(0, 3).map(Math.round).join(" ") + " / " + (v[3] * dark).toFixed(3) + ")";
  }
  setInterval(() => { if (g.on && !document.hidden) tint(); }, 60 * 1000);
  // ---------- 12-17 sky layers: stars + a rare aurora, masked to the picture's sky ----------
  function auroraTonight(place, season) {
    if (Q.get("g-aurora") === "1") return true;
    const d = NOW(); if (d.getHours() >= 5 && d.getHours() < 12) d.setDate(d.getDate() - 1);    // one draw per night
    const n = place === "alaska" ? 2 : ["north", "rockies"].includes(place) ? (season === "winter" ? 4 : 8) : season === "winter" ? 12 : 25;
    return hash("aurora" + d.toDateString()) % n === 0;
  }
  function skyLayers(box, whole, season) {
    if (!whole || !have("skymask", whole)) return;
    const h = NOW().getHours(), dark = h < 5 || h >= 20 || /-night$/.test(whole);
    const clear = !["rain", "storm", "snow", "fog", "overcast"].includes(g.icon);
    if (!dark || !clear) return;
    const fx = document.createElement("div"); fx.className = "gskyfx";
    fx.style.setProperty("--skymask", "url(\"" + new URL(BASE + "skymask/" + whole + ".png", location.href).href + "\")");
    if (auroraTonight(whole.split("-")[0], season)) {
      const au = document.createElement("div"); au.className = "gaurora";
      for (let i = 0; i < 3; i++) { const r = document.createElement("i"); au.append(r); }
      fx.append(au);
    }
    box.append(fx);
  }
  function scene() {
    const top = document.querySelector(".top");
    if (!top || !g.man) return;
    const now = NOW(), h = now.getHours(), r = region(), s = season(now), blk = BLOCKNOW() + (+Q.get("g-seed") || 0);
    const xm = christmas(now) && g.man.xmas && g.man.xmas.length;
    const sky = skyName(g.icon, h);
    // Jason 12-17: cards follow the season and the hour (garden.css): warm for summer and day, dark blue at night
    const rootEl = document.documentElement;
    rootEl.dataset.gseason = s; rootEl.dataset.gtime = h < 6 || h >= 20 ? "night" : h >= 17 ? "evening" : "day";
    // 12-18 hero layout: the page below the banner shows the pre-rendered garden picture (tree scene / Christmas scene)
    const back = (() => { if (xm) return url("xmas/" + pick(g.man.xmas, "x" + blk) + ".webp");
      const L = Array.isArray(g.man.scene) ? g.man.scene : [], w = r + "-" + s + "-" + MOOD[sky];
      const c = L.includes(w) ? w : L.find((n) => n.includes("-" + s + "-")); return c ? url((g.man.scenedir || "scene") + "/" + c + ".webp") : null; })();
    if (styleNow() === "live") { liveScene(top, s, back); return; }   // 12-18: the Living lake is the garden picture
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
      const pin = Q.get("g-scene"); if (pin && g.man.scene.includes(pin)) return pin;   // screenshots / gallery
      const ak = r !== "british" && !Q.get("g-region") && !savedPlace() && blk % ALASKA_EVERY === 0 && g.man.scene.includes("alaska-" + s + "-" + MOOD[sky]);
      let rr = ak ? "alaska" : r;
      if (!g.man.scene.some((n) => n.startsWith(rr + "-"))) rr = { rockies: "south", alaska: "west", british: "east" }[rr] || "east";   // v1 has no such set
      const want = rr + "-" + s + "-" + MOOD[sky];
      if (g.man.scene.includes(want)) return want;
      // 12-18: sloped / high-overlook scenes were dropped (all of west): same season+mood from another region first
      const near = (f) => g.man.scene.filter(f);
      const l1 = near((n) => n.startsWith(rr + "-" + s + "-")), l2 = near((n) => n.endsWith("-" + s + "-" + MOOD[sky]) && !n.startsWith("british-")),
        l3 = near((n) => n.includes("-" + s + "-"));
      return pick(l1.length ? l1 : l2.length ? l2 : l3, "s" + blk);
    })() : null;
    box.classList.toggle("whole", !!whole);
    const pic = xm ? url("xmas/" + pick(g.man.xmas, "x" + blk) + ".webp")
      : whole ? url((g.man.scenedir || "scene") + "/" + whole + ".webp") : url("sky/" + (have("sky", sky) ? sky : "morning-clear") + ".webp");
    skyEl.style.backgroundImage = pic;
    box.append(skyEl);
    const tintEl = document.createElement("div"); tintEl.className = "gtint"; box.append(tintEl);   // 12-17 time-of-day light
    // Jason 12-17: the page background follows the header (same sky or Christmas scene, washed pale under the cards)
    const root = document.documentElement;
    root.style.setProperty("--gpage", pic);
    // 12-18 Jason: below the hero, one light flower picture from this season (garden/flower-light.json), random per visit, no picker
    if (!g.flower) g.flower = fetch(BASE + "flower-light.json", { cache: "no-cache" }).then((r) => r.json())
      .then((L) => { const l = L[s] || []; if (!l.length) return;
        root.style.setProperty("--gflower", url("flower/" + l[Math.floor(Math.random() * l.length)] + ".webp")); root.classList.add("gflower"); })
      .catch(() => {});
    root.classList.toggle("gsnowing", !!xm || g.icon === "snow");
    if (xm || g.icon === "snow") { const sn = document.createElement("div"); sn.className = "gsnow"; box.append(sn); }
    if (!xm && !whole) {
      const trees = shuffled(((TREES[r] || TREES.east)[s] || []).filter((t) => have("tree", t)), r + s + blk);
      if (trees[0]) box.append(img("gtree l", "sprite/tree-" + trees[0] + ".webp"));
      if (trees[1]) box.append(img("gtree r", "sprite/tree-" + trees[1] + ".webp"));
      const bed = bedFor(r, s);
      if (have("bed", bed)) { const b = document.createElement("div"); b.className = "gbed"; b.style.backgroundImage = url("sprite/bed-" + bed + ".webp"); box.append(b); }
    }
    // 12-17 v2 (Jason: "beds ... as something to put on top of the background as an add on"): the v2 scenes have no
    // beds drawn in, so a region bed sits on the ground in front (front-on cut-outs suit the eye-level scenes).
    skyLayers(box, whole, s);   // 12-17 stars + rare aurora in the sky only
    if (whole) ground(box, whole, s, blk);   // 12-17: the bed and items stand on the scene's own ground
    const birds = document.createElement("div"); birds.className = "gbirds"; birds.append(bird(1), bird(2), bird(3));
    box.append(birds);
    // Jason 12-17: "the header becomes the background and everything slides over" (preview: ?g-layout=full or
    // localStorage g-layout=full; becomes the default once Jason approves). The scene is then a fixed layer on <body>.
    const full = FULL();
    root.classList.toggle("gfull", full);
    if (g.scene) g.scene.remove();
    if (full) document.body.prepend(box); else top.prepend(box);
    g.scene = box; groundLayout(); tint();
  }

  // 12-18 Jason: "Live" garden picture = a Living Scene (living/ engine + scene packs, the lake for now; the list is
  // living/rotation.json, one per day when there are more). Real sun and the /home/wx weather drive it. Scripts load
  // on first use, in order; the engine is mounted once and its layer is moved, never rebuilt, when the page re-lays.
  const LIVE = { started: false };
  function liveScene(top, s, back) {
    const root = document.documentElement, full = FULL(), hero = HERO() && !!back;
    root.classList.toggle("ghero", hero);
    if (hero && !g.plants) g.plantsP = fetch(BASE + "plants/plants.json", { cache: "no-cache" }).then((r) => r.json())   // real garden plants, this season
      .then((L) => { g.plants = L; const l = L[s] || []; if (!l.length) return;
        root.style.setProperty("--gflower", url("plants/" + s + "/" + l[Math.floor(Math.random() * l.length)])); root.classList.add("gflower"); cards(); })
      .catch(() => {}); try { root.dataset.gpal = new URLSearchParams(location.search).get("g-pal") || localStorage.getItem("g-pal") || s; } catch (e) { root.dataset.gpal = s; }   // 12-18: the season is the palette if (hero) root.style.setProperty("--gpage", back);
    root.classList.toggle("gfull", full); root.classList.remove("gsnowing");
    if (g.scene && !g.scene.classList.contains("live")) { g.scene.remove(); g.scene = null; }
    if (!g.scene) { g.scene = document.createElement("div"); g.scene.className = "gscene live"; g.scene.setAttribute("aria-hidden", "true"); }
    const box = g.scene;
    if (full) { if (box.parentNode !== document.body) document.body.prepend(box); } else if (box.parentNode !== top) top.prepend(box);
    g.built = "live";
    if (LIVE.started) return; LIVE.started = true;
    const V = "?v=20261218w19", LD = Q.get("g-prev") ? "living-p/" : "living/";   // 12-18 ?g-prev=1: the preview engine + pictures (living-p/)
    const css = document.createElement("link"); css.rel = "stylesheet"; css.href = LD + "living.css" + V; document.head.append(css);
    const js = (f) => new Promise((ok, no) => { const sc = document.createElement("script"); sc.src = LD + f + V; sc.onload = ok; sc.onerror = no; document.head.append(sc); });
    ["living.js", "living-clouds.js", "living-shader.js", "living-sky.js", "living-story.js"]
      .reduce((p, f) => p.then(() => js(f)), Promise.resolve())
      .then(() => fetch(LD + "rotation.json", { cache: "no-cache" })).then((r) => r.json())
      .then((rot) => {
        const ids = Array.isArray(rot.scenes) && rot.scenes.length ? rot.scenes : ["ivy-pond"];
        const now = NOW(), day = Math.floor((now - new Date(now.getFullYear(), 0, 0)) / 864e5);
        const el = document.createElement("div"); el.className = "glive"; el.dataset.season = s; box.append(el);
        return window.Living.mount(el, { manifest: LD + "manifest.json",   // ?g-time=day pins the time (no night)
          scene: ids[day % ids.length], controls: null, time: Q.get("g-time") })
          .then((L) => { el.style.setProperty("--ar", String(L.scene.ar || L.scene.w / L.scene.h));
            if (!root.classList.contains("ghero")) root.style.setProperty("--gpage", `url("${LD}${L.scene.id}/base.webp")`); box.classList.add("on"); });
      })
      .catch(() => { /* no lake: the garden colours alone still work */ });
  }

  function pool() {
    const now = NOW(), r = region(), s = season(now), m = g.man;
    if (g.plants && document.documentElement.classList.contains("ghero")) return (g.plants[s] || []).map((f) => "plants/" + s + "/" + f);   // 12-18 real plants only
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
  const still = () => document.documentElement.classList.contains("still") ||
    (matchMedia("(prefers-reduced-motion: reduce)").matches && document.documentElement.dataset.motion !== "force");   // 12-17
  const isNight = () => { const h = NOW().getHours(); return h < 6 || h >= 20; };
  const rnd = (a, b) => a + Math.random() * (b - a);
  function critBox() {
    if (crit.box && crit.box.isConnected) return crit.box;
    crit.box = document.createElement("div"); crit.box.className = "gcritters"; crit.box.setAttribute("aria-hidden", "true");
    document.body.append(crit.box); return crit.box;
  }
  function stars() {
    const top = document.querySelector(".gscene .gskyfx") || document.querySelector(".gscene"); if (!top || top.querySelector(".gstars")) return;
    const st = document.createElement("div"); st.className = "gstars";
    for (let i = 0; i < 40; i++) { const d = document.createElement("i");
      d.style.left = rnd(0, 100) + "%"; d.style.top = rnd(0, top.classList.contains("gskyfx") ? 75 : 55) + "%"; d.style.animationDelay = -rnd(0, 6) + "s"; st.append(d); }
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
      const r = await fetch(BASE + (Q.get("g-v2") === "0" ? "index.json" : "index-v2.json")   /* 12-17 v2 live */, { cache: "no-cache", credentials: "same-origin" });
      if (r.ok) g.man = await r.json();
      try { const c = await fetch(BASE + "items.json", { cache: "no-cache", credentials: "same-origin" }); if (c.ok) g.cat = await c.json(); }
      catch (e) { /* no catalogue: the manifest list is used */ }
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

  window.HomeGarden = { on, weather, cards, picker, region, seasonLine, now: NOW, critters };
})();
