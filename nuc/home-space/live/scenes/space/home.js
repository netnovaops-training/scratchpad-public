// home.js: the space SCENE of /home (LIVE at /home/scenes/space/ since 2026-11-24 for people whose me.json
// says "layout": "space"; Jason first). Reads the home v2 card contract (../../me.json), turns cards into
// planets around a star, keeps them live (poll once a minute), and shows each page in a "peek".
// "List view" (../../?view=list) is the v2.2 card page with the same cards; "Scene view" there comes back.
//
// SCENES (Jason, 11-24: "Every theme will be based on whatever it is: jungle, vacation, sunsets."): every scene is
// a folder wall/scenes/<name>/ (index.html, <name>.css, home.js, system.js) and "layout": "<name>" in
// home-cards/home_v2.json "layouts" (generator: SCENES in home_v2.py; list page: SCENES in ../../home.js).
// A scene keeps this same contract: cards -> scene objects (planets here; trees, islands, clouds later), the
// same peek, "Needs you", asteroid-style notifications, List view link, seed-driven generation from me.json
// "seed", a still frame under reduced motion, 20 fps cap, nothing drawn while hidden. Copy this folder, swap
// system.js (the generator/painter) and the palette in the css.
//
// Live changes against the prototype (2026-11-24, checked in the sandbox with tools/check_live.py):
// - data is ../../me.json (the server picks the file from the sign-in); the seed comes from the generator
//   (HMAC of a server key and a per-person random id), never from the email;
// - 20 fps cap (was 30); a person not on the space layout, or a file without a seed, goes to the list view;
// - every peek links to the same card in the list view (calendar connect and the dancing city live there);
// - Jason's metrics: fans, hardware, latency and the machines are planets; the city is a "station"
//   (traffic from ../../net.json, DJ live) for people who may see metrics;
// - list-like cards (notes, shelf) show titles as a list; every link passes safeHref (http(s) or same-site).
//
// Rules held here (checked by tools/check.py on 2026-11-24, see DESIGN-NOTE.md for numbers):
// - at most 30 frames a second; no frames while the tab is hidden, the sky is off screen, a peek is
//   open, a planet is under the pointer or focused, motion is paused, or the device asks for less motion;
// - nothing important lives only in the canvas: every planet is a real button with its name, status
//   and new-count in text; the canvas is aria-hidden decoration;
// - no inline script or style; styles change only through CSSOM (allowed by a strict CSP).

import {
  makeSystem, layout, radiusOf, bodyPos, moonOf, paintPlanet, makeShade,
  drawPlanetBody, paintBackground, hsl, clamp,
} from "./system.js";

const $ = (s, root = document) => root.querySelector(s);
const params = new URLSearchParams(location.search);
const DATA_URL = "../../me.json";
const LIST_URL = "../../?view=list";
const VIEW_KEY = "home-view"; // shared with the list page (same origin): "list" or "scene"
const DEMO = params.has("demo");
const POLL_MS = 60_000;
const FRAME_MS = 1000 / 20; // 20 fps cap (live rule, same as the list page's horizon): frames are due on a
// fixed 50 ms schedule (a plain "ms since last" gate overshot by ~5% in Edge on 11-24; the schedule did not)

const mqReduce = matchMedia("(prefers-reduced-motion: reduce)");
const mqWide = matchMedia("(min-width: 860px)");
const mqDark = matchMedia("(prefers-color-scheme: dark)");

const store = {
  get(k) { try { return JSON.parse(localStorage.getItem(k)); } catch { return null; } },
  set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch { /* private mode: fine */ } },
};

const S = {
  me: null, seed: "", sys: null, ids: "", bodies: [], day: null, geom: null, dpr: 1, compact: false,
  dark: true, sprites: new Map(), shades: new Map(), els: new Map(), labelW: new Map(), seen: {},
  impacts: [], pendingBadge: new Set(), simT: 0, paused: !!store.get("nova-paused"), hold: false,
  peekId: null, inView: true, raf: 0, lastDraw: 0, frames: 0, failed: false, lastOk: 0,
};
if (params.get("view") === "scene") { try { localStorage.setItem(VIEW_KEY, "scene"); } catch { /* fine */ } }
globalThis.__novaStats = { get frames() { return S.frames; }, get running() { return !!S.raf; } };

// ---------- small helpers ----------

function el(tag, cls, text) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text != null) e.textContent = text;
  return e;
}
const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;
const RANK = { bad: 3, warn: 2, unknown: 1, off: 0, ok: 0, soon: -1 }; // "off" = not connected, not a problem
const worst = (list) => list.reduce((w, s) => (RANK[s] > RANK[w] ? s : w), "ok");
/** Only http(s) links or same-site paths ever reach an href (same rule as the list page). */
function safeHref(h) {
  if (typeof h !== "string" || !h) return null;
  if (h.startsWith("/") && !h.startsWith("//")) return h;
  try { const u = new URL(h); return u.protocol === "https:" || u.protocol === "http:" ? u.href : null; } catch { return null; }
}
const listLink = (anchor) => `${LIST_URL}${anchor ? "#" + anchor : ""}`;
/** net.json numbers are bits per second (wall_net5.py: bytes * 8 / dt). */
function bits(n) {
  if (typeof n !== "number") return null;
  const u = [["Gb/s", 1e9], ["Mb/s", 1e6], ["kb/s", 1e3]].find(([, v]) => n >= v);
  return u ? `${(n / u[1]).toFixed(n / u[1] < 10 ? 1 : 0)} ${u[0]}` : `${Math.round(n)} b/s`;
}
const fmtVal = (it) => (it.value == null ? null : `${it.value}${it.unit || ""}`);
const lower1 = (s) => (s ? s[0].toLowerCase() + s.slice(1) : s);
const BRANDS = new Set(["Abyss", "Novashare", "SuperNova", "NUC", "Pi", "NAS"]);
const STATUS_WORD = { ok: "Fine", warn: "Needs a look", bad: "Down", unknown: "No reading", soon: "Not connected yet" };
const timeFmt = new Intl.DateTimeFormat(undefined, { hour: "numeric", minute: "2-digit" });
const hhmm = (unix) => timeFmt.format(new Date(unix * 1000));

function ago(unix) {
  if (!unix) return "";
  const s = Math.max(0, Date.now() / 1000 - unix);
  if (s < 90) return "Updated just now";
  if (s < 3600) return `Updated ${Math.round(s / 60)} min ago`;
  if (s < 86400) return `Updated ${Math.round(s / 3600)} h ago`;
  return `Updated ${new Date(unix * 1000).toLocaleDateString()}`;
}

// ---------- cards -> bodies ----------

/** Group the card list into planets, most important first; "soon" cards go to the outer orbit. */
function toBodies(me) {
  const cards = me.cards || [];
  const out = [];
  let day = null;
  for (const c of cards) {
    if (c.kind === "day") { day = c; continue; }
    if (c.kind === "machine") {
      let b = out.find((x) => x.id === "machines");
      if (!b) out.push((b = { id: "machines", kind: "machines", name: "Machines", cards: [] }));
      b.cards.push(c);
      continue;
    }
    if (c.kind === "app") {
      const shelf = c.shelf || "Apps";
      const id = "shelf-" + shelf.toLowerCase().replace(/[^a-z0-9]+/g, "-");
      let b = out.find((x) => x.id === id);
      if (!b) out.push((b = { id, kind: "apps", name: shelf, cards: [] }));  // body kind "apps": the card kind "shelf" is the library shelf (v2.2)
      b.cards.push(c);
      continue;
    }
    out.push({ id: c.id, kind: c.kind, name: c.title, card: c, soon: c.status === "soon" });
  }
  if (me.metrics === true) out.push({ id: "city", kind: "city", name: "City station", city: me.city || {} });
  const bodies = [...out.filter((b) => !b.soon), ...out.filter((b) => b.soon)];
  bodies.forEach(describe);
  return { day, bodies };
}

/** Fill in moons, attention (things that need Jason), short state words and worst status. */
function describe(b) {
  const att = [];
  let moons = [], state = "", status = "ok", ship = false;
  const c = b.card;
  if (b.kind === "machines") {
    moons = b.cards.map((m) => ({ label: m.title, status: m.status }));
    for (const m of b.cards) {
      if (RANK[m.status] >= 2) {
        const it = (m.items || []).filter((i) => RANK[i.status] >= 2).sort((x, y) => RANK[y.status] - RANK[x.status])[0];
        att.push({ text: it ? `${m.title}: ${it.label.toLowerCase()} ${fmtVal(it) ?? "no reading"}` : `${m.title}: ${lower1(STATUS_WORD[m.status])}`, n: 1 });
      }
    }
    status = worst(b.cards.map((m) => m.status));
    state = att.length ? att[0].text : `${plural(b.cards.length, "machine", "machines")}, all fine`;
  } else if (b.kind === "apps") {
    moons = b.cards.map((a) => ({ label: a.title, status: a.status }));
    for (const a of b.cards) {
      if (RANK[a.status] >= 2) att.push({ text: `${a.title}: ${lower1(a.items?.[0]?.detail || STATUS_WORD[a.status])}`, n: 1 });
    }
    status = worst(b.cards.map((a) => a.status));
    state = att.length ? att[0].text : b.cards.length === 1 ? "1 app, online" : `${b.cards.length} apps, all online`;
  } else if (b.kind === "abyss") {
    const w = c.items?.find((i) => /wait/i.test(i.label))?.value;
    if (w) att.push({ text: `${plural(w, "link", "links")} waiting`, n: w });
    moons = Array.from({ length: Math.min(6, w || 0) }, () => ({ label: "Waiting link", status: "ok" }));
    state = w ? `${plural(w, "link", "links")} waiting` : w === 0 ? "Nothing waiting" : "Counts not in yet";
    status = c.status;
  } else if (b.kind === "novashare") {
    const w = c.items?.find((i) => /wait/i.test(i.label))?.value;
    if (w) att.push({ text: `${plural(w, "file", "files")} waiting for you`, n: w });
    moons = Array.from({ length: Math.min(6, w || 0) }, () => ({ label: "Waiting file", status: "ok" }));
    state = w ? `${plural(w, "file", "files")} waiting` : c.line || STATUS_WORD[c.status];
    status = c.status;
    ship = c.status === "ok";
  } else if (b.kind === "city") {
    const live = b.city.live === true;
    moons = live ? [{ label: "On air", status: "ok" }] : [];
    state = live ? "The DJ is live" : bits(b.city.bps) ? `Network ${bits(b.city.bps)}` : "Quiet tonight";
    ship = live;
  } else if (b.soon) {
    state = "Not connected yet";
    status = "soon";
  } else if (b.kind === "calendar") {
    state = c.items?.length ? `${plural(c.items.length, "event", "events")} soon` : "Connect it in List view";
    status = c.status === "unknown" ? "ok" : c.status;
  } else {
    moons = (c.items || []).slice(0, 6).map((i) => ({ label: i.label, status: i.status || "ok" }));
    for (const i of c.items || []) if (RANK[i.status] >= 2) att.push({ text: `${i.label}: ${i.word || lower1(i.detail || "") || fmtVal(i) || lower1(STATUS_WORD[i.status])}`, n: 1 });
    status = c.status;
    if (!att.length && RANK[c.status] >= 2) att.push({ text: c.line || STATUS_WORD[c.status], n: 1 });
    state = att.length ? att[0].text : b.kind === "todo" && c.line ? c.line.split(",")[0] : STATUS_WORD[c.status] || "";
  }
  Object.assign(b, { attention: att, count: att.reduce((s, a) => s + a.n, 0), moons, state, status, ship,
    href: safeHref(c?.href || (b.kind === "machines" ? b.cards[0]?.href : null)), brand: BRANDS.has(b.name) });
}

// ---------- DOM: planets, needs, feed, header ----------

function buildPlanets() {
  const ol = $("#planets");
  ol.replaceChildren();
  S.els.clear();
  S.labelW.clear();
  for (const b of S.bodies) {
    const li = el("li");
    const btn = el("button", "planet");
    btn.type = "button";
    btn.dataset.id = b.id;
    const hit = el("span", "hit");
    hit.setAttribute("aria-hidden", "true");
    const thumb = el("canvas", "thumb");
    thumb.setAttribute("aria-hidden", "true");
    const txt = el("span", "txt");
    const name = el("span", "name", b.name);
    if (b.brand) name.setAttribute("translate", "no");
    const state = el("span", "state");
    txt.append(name, el("span", "vh", ". "), state);
    const badge = el("span", "badge");
    const bn = el("span", null, "");
    badge.append(el("span", "vh", ". "), bn, el("span", "vh", " new"));
    btn.append(hit, thumb, txt, badge);
    btn.addEventListener("click", () => openPeek(b.id, S.compact ? thumb : hit));
    btn.addEventListener("pointerenter", () => setHold(true));
    btn.addEventListener("pointerleave", () => setHold(false));
    li.append(btn);
    ol.append(li);
    S.els.set(b.id, { li, btn, hit, thumb, txt, state, badge, bn, tucked: false, z: 0 });
  }
  updateLabels();
}

function badgeCount(b) {
  const seen = S.seen[b.id] ?? 0;
  return Math.max(0, b.count - seen);
}

function updateLabels() {
  for (const b of S.bodies) {
    const e = S.els.get(b.id);
    if (!e) continue;
    e.state.textContent = b.state;
    e.btn.dataset.status = b.status;
    if (!S.pendingBadge.has(b.id)) {
      const n = badgeCount(b);
      e.bn.textContent = String(n);
      e.badge.hidden = n === 0;
    }
  }
  renderNeeds();
}

function renderNeeds() {
  const ul = $("#needs-list");
  ul.replaceChildren();
  let any = false;
  for (const b of S.bodies) {
    if (!b.attention.length) continue;
    any = true;
    const li = el("li");
    const btn = el("button", "need");
    btn.type = "button";
    const sw = el("span", "swatch");
    sw.setAttribute("aria-hidden", "true");
    const g = S.sys?.byId.get(b.id)?.gen;
    if (g) sw.style.setProperty("--c", g.color);
    const name = el("strong", null, b.name);
    if (b.brand) name.setAttribute("translate", "no");
    const more = b.attention.length - 1;
    const words = el("span", "need-text", b.attention[0].text + (more ? `, and ${more} more` : ""));
    const col = el("span", "need-col");
    col.append(name, el("span", "vh", ": "), words);
    btn.append(sw, col);
    btn.addEventListener("click", () => openPeek(b.id, btn));
    li.append(btn);
    ul.append(li);
  }
  $("#needs-empty").hidden = any;
}

function addFeed(text) {
  const ol = $("#feed-list");
  const li = el("li");
  const t = el("time", null, timeFmt.format(new Date()));
  t.dateTime = new Date().toISOString();
  li.append(t, el("span", null, text));
  ol.prepend(li);
  while (ol.children.length > 8) ol.lastElementChild.remove();
  $("#feed-empty").hidden = true;
}

let announceTimer = 0;
function announce(text) {
  const a = $("#announce");
  a.textContent = "";
  clearTimeout(announceTimer);
  announceTimer = setTimeout(() => { a.textContent = text; }, 60);
}

function renderHeader() {
  const me = S.me;
  const who = me.who || "Your";
  $("#title").textContent = `${who}'s system`;
  document.title = `${who}'s system`;
  const alert = me.alert || { level: 0, text: "All good." };
  $("#alert").dataset.level = String(alert.level ?? 0);
  $("#alert-text").textContent = S.failed
    ? `Couldn't refresh. Showing what came in at ${hhmm(me.at)}. Trying again in a minute.`
    : alert.text;
  $("#updated").textContent = ago(me.at);
  const d = S.day;
  $("#star-state").textContent = d?.now ? `${d.now.temp}°, ${lower1(d.now.word)}` : new Date().toLocaleDateString(undefined, { weekday: "long" });
}

// ---------- sprites ----------

function spriteFor(p, rad) {
  const key = `${p.id}:${rad.toFixed(2)}:${S.dpr}`;
  let s = S.sprites.get(key);
  if (!s) S.sprites.set(key, (s = paintPlanet(p.gen, rad, S.dpr)));
  return s;
}
function shadeFor(rad) {
  const key = `${rad.toFixed(2)}:${S.dpr}`;
  let s = S.shades.get(key);
  if (!s) S.shades.set(key, (s = makeShade(rad, S.dpr)));
  return s;
}

/** Draw one planet, still, into a small canvas (phone list and peek header). */
function drawStill(cv, p, cssSize) {
  const dpr = S.dpr;
  cv.width = cv.height = Math.round(cssSize * dpr);
  const x = cv.getContext("2d");
  x.setTransform(dpr, 0, 0, dpr, 0, 0);
  x.clearRect(0, 0, cssSize, cssSize);
  const rad = p.gen.ring ? (cssSize / 2 / p.gen.ring.outer) * 0.96 : cssSize * 0.36;
  drawPlanetBody(x, p.gen, spriteFor(p, rad), shadeFor(rad), cssSize / 2, cssSize / 2, rad, -Math.PI * 0.8);
}

function drawThumbs() {
  for (const b of S.bodies) {
    const e = S.els.get(b.id);
    const p = S.sys.byId.get(b.id);
    if (e && p) drawStill(e.thumb, p, 48);
  }
}

// ---------- the loop ----------

const moving = () => !S.reduce && !S.paused && !S.hold && !S.peekId && S.inView && !document.hidden;
const wanted = () => !document.hidden && S.inView && (moving() || (S.impacts.length && !S.reduce));

function kick() {
  if (!S.raf && wanted()) {
    S.lastDraw = 0;
    S.due = 0;
    S.raf = requestAnimationFrame(frame);
  }
}

function frame(now) {
  S.raf = 0;
  if (!wanted()) return;
  S.raf = requestAnimationFrame(frame);
  if (S.due && now < S.due - 1) return;
  S.due = (S.due && now - S.due < 100 ? S.due : now) + FRAME_MS;
  const dt = S.lastDraw ? Math.min(now - S.lastDraw, 100) : 0;
  S.lastDraw = now;
  if (moving()) S.simT += dt / 1000;
  draw(now);
}

function draw(now) {
  const g = S.geom;
  if (!g || !S.sys) return;
  S.frames++;
  const x = S.fx;
  x.setTransform(S.dpr, 0, 0, S.dpr, 0, 0);
  x.clearRect(0, 0, g.w, g.h);
  const t = S.simT;
  const list = S.bodies.map((b) => {
    const p = S.sys.byId.get(b.id);
    return { b, p, pos: bodyPos(S.sys, g, p, t), rad: radiusOf(S.sys, g, p) };
  });
  const posById = new Map();
  for (const it of [...list].sort((a, c) => a.pos.depth - c.pos.depth)) posById.set(it.b.id, drawBody(x, it, t));
  drawImpacts(x, now, posById);
  if (!g.compact) placeLabels(list);
}

const MOON = {
  dark: { ok: "#ddd4f2", warn: "#ffb547", bad: "#ff4d5e", unknown: "#8f84ad", soon: "#8f84ad" },
  light: { ok: "#6b5f86", warn: "#b86e00", bad: "#d42a3c", unknown: "#8f84ad", soon: "#8f84ad" },
};

/** Draw a planet with its moons (and ship); returns where its newest moon is, for impacts. */
function drawBody(x, it, t) {
  const g = S.geom;
  const { b, p, pos, rad } = it;
  const scale = 0.93 + 0.07 * ((pos.depth + 1) / 2);
  const r = rad * scale;
  const light = Math.atan2(g.cy - pos.y, g.cx - pos.x);
  const moonCols = S.dark ? MOON.dark : MOON.light;
  const moons = b.moons.map((m, j) => {
    const mo = moonOf(S.sys, p, j);
    const base = p.gen.ring ? r * (p.gen.ring.outer + 0.35) : r * 1.55;
    const R = base + j * Math.max(4, r * 0.28);
    const th = mo.phase + (Math.PI * 2 * t) / mo.period;
    return { x: pos.x + R * Math.cos(th), y: pos.y + R * S.sys.tilt * Math.sin(th), front: Math.sin(th) > 0,
      size: clamp(r * 0.14, 1.8, 4) * mo.size, col: moonCols[m.status] || moonCols.ok };
  });
  const drawMoon = (m) => { x.fillStyle = m.col; x.beginPath(); x.arc(m.x, m.y, m.size, 0, Math.PI * 2); x.fill(); };
  moons.filter((m) => !m.front).forEach(drawMoon);
  drawPlanetBody(x, p.gen, spriteFor(p, r), shadeFor(r), pos.x, pos.y, r, light);
  moons.filter((m) => m.front).forEach(drawMoon);
  if (b.ship) {
    const R = r * 2.5, th = (Math.PI * 2 * t) / 9;
    const sx = pos.x + R * Math.cos(th), sy = pos.y + R * S.sys.tilt * Math.sin(th);
    x.strokeStyle = S.dark ? "rgba(179,136,255,.45)" : "rgba(101,52,196,.45)";
    x.lineWidth = 1;
    x.beginPath(); x.ellipse(pos.x, pos.y, R, R * S.sys.tilt, 0, th - 0.9, th); x.stroke();
    x.save();
    x.translate(sx, sy);
    x.rotate(Math.atan2(R * S.sys.tilt * Math.cos(th), -R * Math.sin(th)));
    x.fillStyle = S.dark ? "#f1ecff" : "#1b1230";
    x.beginPath(); x.moveTo(4, 0); x.lineTo(-3, -2.6); x.lineTo(-1.6, 0); x.lineTo(-3, 2.6); x.closePath(); x.fill();
    x.restore();
  }
  const target = moons.length ? moons[moons.length - 1] : { x: pos.x, y: pos.y };
  return { x: target.x, y: target.y, px: pos.x, py: pos.y, r };
}

/** Labels follow their planets; a label that would overlap a more important one tucks away. */
function placeLabels(list) {
  const placed = [];
  const sw = S.starLabel;
  if (sw) placed.push(sw);
  const byImp = [...list].sort((a, c) => a.p.imp - c.p.imp);
  for (const it of byImp) {
    const e = S.els.get(it.b.id);
    if (!e) continue;
    const hitPx = hitSize(it.rad);
    const w = S.labelW.get(it.b.id) || 120;
    const rect = { x0: it.pos.x - w / 2, x1: it.pos.x + w / 2, y0: it.pos.y + hitPx / 2, y1: it.pos.y + hitPx / 2 + 42 };
    const clash = placed.some((q) => rect.x0 < q.x1 && rect.x1 > q.x0 && rect.y0 < q.y1 && rect.y1 > q.y0);
    if (!clash) placed.push(rect);
    if (clash !== e.tucked) { e.tucked = clash; e.btn.classList.toggle("tucked", clash); }
    e.li.style.transform = `translate(${it.pos.x.toFixed(1)}px, ${it.pos.y.toFixed(1)}px)`;
    const z = it.pos.depth > 0 ? 3 : 2;
    if (z !== e.z) { e.z = z; e.li.style.zIndex = String(z); }
    e.btn.style.setProperty("--hit", `${hitPx.toFixed(0)}px`);
  }
}
const hitSize = (rad) => Math.max(44, rad * 2 + 14);

// ---------- notifications: an asteroid hits a moon ----------

function impact(b, delta) {
  const first = b.attention[0]?.text || `${delta} new`;
  addFeed(`${b.name}: ${lower1(first)}`);
  announce(`${b.name}: ${delta} new. ${b.attention.map((a) => a.text).join(". ")}.`);
  if (S.reduce || !S.geom) { bump(b.id); return; }
  S.pendingBadge.add(b.id);
  const g = S.geom;
  const fromRight = Math.random() < 0.5;
  S.impacts.push({ id: b.id, t0: performance.now(), dur: 1400, bumped: false,
    from: { x: fromRight ? g.w + 30 : -30, y: Math.random() * g.h * 0.4 } });
  kick();
}

function drawImpacts(x, now, posById) {
  const ember = "#ff8a3d";
  S.impacts = S.impacts.filter((im) => {
    const tgt = posById.get(im.id);
    if (!tgt) return false;
    const p = (now - im.t0) / im.dur;
    if (p < 1) {
      const e = p * p * (3 - 2 * p);
      const cx = (im.from.x + tgt.x) / 2, cy = Math.min(im.from.y, tgt.y) - 80;
      const pt = (u) => ({ x: (1 - u) ** 2 * im.from.x + 2 * (1 - u) * u * cx + u * u * tgt.x,
        y: (1 - u) ** 2 * im.from.y + 2 * (1 - u) * u * cy + u * u * tgt.y });
      const a = pt(e), tail = pt(Math.max(0, e - 0.12));
      const gr = x.createLinearGradient(tail.x, tail.y, a.x, a.y);
      gr.addColorStop(0, "rgba(255,138,61,0)");
      gr.addColorStop(1, "rgba(255,180,120,.9)");
      x.strokeStyle = gr;
      x.lineWidth = 2.4;
      x.beginPath(); x.moveTo(tail.x, tail.y); x.lineTo(a.x, a.y); x.stroke();
      x.fillStyle = "#ffd9bf";
      x.beginPath(); x.arc(a.x, a.y, 2.8, 0, Math.PI * 2); x.fill();
      return true;
    }
    if (!im.bumped) { im.bumped = true; bump(im.id); }
    const q = (p - 1) / 0.6;
    if (q >= 1) return false;
    x.strokeStyle = `rgba(255,138,61,${(1 - q).toFixed(3)})`;
    x.lineWidth = 2;
    x.beginPath(); x.arc(tgt.x, tgt.y, 4 + q * 26, 0, Math.PI * 2); x.stroke();
    x.fillStyle = ember;
    for (let i = 0; i < 8; i++) {
      const a = (i / 8) * Math.PI * 2 + 0.3;
      x.globalAlpha = 1 - q;
      x.fillRect(tgt.x + Math.cos(a) * q * 20, tgt.y + Math.sin(a) * q * 20, 2, 2);
    }
    x.globalAlpha = 1;
    return true;
  });
}

function bump(id) {
  S.pendingBadge.delete(id);
  updateLabels();
  const e = S.els.get(id);
  if (!e || S.reduce) return;
  e.badge.classList.remove("bump");
  void e.badge.offsetWidth;
  e.badge.classList.add("bump");
}

// ---------- the peek ----------

let lastFocus = null;

function openPeek(id, origin) {
  const dlg = $("#peek");
  if (dlg.open) return;
  const isDay = id === "day";
  const b = isDay ? null : S.bodies.find((x) => x.id === id);
  if (!isDay && !b) return;
  lastFocus = document.activeElement;
  S.peekId = id;
  const p = b ? S.sys.byId.get(id) : null;
  const atmo = p ? p.gen.color : hsl(...S.sys.star.glow);
  dlg.style.setProperty("--atmo", atmo);
  fillPeek(b, p);
  dlg.classList.remove("shown", "closing");
  dlg.showModal();
  const o = origin?.getBoundingClientRect?.();
  const d = dlg.getBoundingClientRect();
  const ox = o ? o.left + o.width / 2 - d.left : d.width / 2;
  const oy = o ? o.top + o.height / 2 - d.top : 0;
  const rmax = Math.hypot(Math.max(ox, d.width - ox), Math.max(oy, d.height - oy)) + 160; // +160 so the glow shadow is not cut by the circle
  dlg.style.setProperty("--ox", `${ox.toFixed(0)}px`);
  dlg.style.setProperty("--oy", `${oy.toFixed(0)}px`);
  dlg.style.setProperty("--rmax", `${rmax.toFixed(0)}px`);
  requestAnimationFrame(() => requestAnimationFrame(() => dlg.classList.add("shown")));
  if (b) {
    S.seen[b.id] = b.count;
    store.set(seenKey(), S.seen);
    updateLabels();
  }
}

function closePeek() {
  const dlg = $("#peek");
  if (!dlg.open || dlg.classList.contains("closing")) return;
  dlg.classList.add("closing");
  dlg.classList.remove("shown");
  const done = () => {
    dlg.close();
    dlg.classList.remove("closing");
    S.peekId = null;
    if (lastFocus?.isConnected) lastFocus.focus();
    kick();
  };
  S.reduce ? done() : setTimeout(done, 230);
}

function fillPeek(b, p) {
  const head = $("#peek-title");
  const st = $("#peek-state");
  const body = $("#peek-body");
  const foot = $("#peek-foot");
  body.replaceChildren();
  foot.replaceChildren();
  const cv = $("#peek-planet");
  if (!b) {
    const d = S.day;
    head.textContent = d ? `Today in ${d.title}` : "Today";
    head.removeAttribute("translate");
    st.textContent = d?.now ? `${d.now.temp}°, feels like ${d.now.feels}°. ${d.now.word}.` : "No weather yet.";
    drawStarStill(cv);
    if (d) {
      if (d.hours?.length) {
        const ol = el("ol", "hours");
        for (const h of d.hours) {
          const li = el("li");
          li.append(el("span", "h-t", h.t), el("span", "h-v", `${h.temp}°`), el("span", "h-r", `${h.rain}% rain`));
          ol.append(li);
        }
        body.append(el("h3", null, "Next hours"), ol);
      }
      body.append(readings(d.items || []));
      if (d.sun) body.append(el("p", "note", `Sunrise ${d.sun.rise}, sunset ${d.sun.set}.`));
    }
    body.append(el("p", "note", `Your star is a ${S.sys.star.kind}. This whole system grows from your own seed, so it looks the same on every device and no one else has it.`));
    return;
  }
  head.textContent = b.name;
  if (b.brand) head.setAttribute("translate", "no"); else head.removeAttribute("translate");
  const upd = b.card?.updated ?? b.cards?.[0]?.updated;
  st.textContent = [b.state, upd ? ago(upd) : ""].filter(Boolean).join(". ") + ".";
  drawStill(cv, p, 72);
  const c = b.card;
  if (b.kind === "machines") {
    for (const m of b.cards) {
      const sec = el("section", "sub");
      const h = el("h3", null, m.title);
      if (BRANDS.has(m.title)) h.setAttribute("translate", "no");
      sec.append(h, el("p", "note", `${m.line}. ${STATUS_WORD[m.status]}.`), readings(m.items || []));
      body.append(sec);
    }
  } else if (b.kind === "apps") {
    const ul = el("ul", "apps");
    for (const a of b.cards) {
      const li = el("li");
      li.dataset.status = a.status;
      const link = el("a", null, a.title);
      link.href = safeHref(a.href) || listLink("h-apps");
      if (BRANDS.has(a.title)) link.setAttribute("translate", "no");
      li.append(el("span", "st-glyph"), link, el("span", "app-state", a.items?.[0]?.detail || STATUS_WORD[a.status]), el("p", "app-line", a.line || ""));
      li.firstChild.setAttribute("aria-hidden", "true");
      ul.append(li);
    }
    body.append(ul);
  } else if (b.kind === "city") {
    cityPeek(b, body);
  } else if (b.kind === "calendar") {
    if (c.line) body.append(el("p", "note", c.line));
    if (c.items?.length) body.append(itemList(c.items));
    body.append(el("p", "note", "Your calendar link stays in this browser. Connect or change it on the Calendar card in List view."));
  } else if (b.soon) {
    body.append(el("p", "empty", `${c.line} When it is, it moves in from the dashed outer orbit and its live items circle it as moons.`));
  } else if (b.kind === "todo") {
    if (c.line) body.append(el("p", "note", `${c.line}.`));
    const ol = el("ol", "todo");
    for (const i of c.items || []) {
      const li = el("li");
      const a = el("a", null, i.label);
      a.href = safeHref(i.href) || safeHref(c.href) || listLink("c-todo");
      li.append(a, el("span", null, ` ${i.detail || ""}`));
      ol.append(li);
    }
    body.append(ol);
  } else {
    if (c.line) body.append(el("p", "note", c.line));
    const items = c.items || [];
    const listy = items.length && items.every((i) => i.value == null && !i.unit);
    body.append(listy ? itemList(items) : readings(items));
    if (!items.length && !c.line) body.append(el("p", "empty", "Nothing here yet."));
  }
  const actions = (c?.actions || []).map((a) => ({ label: a.label, href: safeHref(a.href) })).filter((a) => a.label && a.href);
  if (b.href && !actions.some((a) => a.href === b.href)) actions.push({ label: `Open ${b.name}`, href: b.href });
  if (b.kind === "city" && b.city.live === true) actions.unshift({ label: "Listen to the DJ", href: "https://dj.home.example.net/" });
  actions.forEach((a, i) => {
    const link = el("a", i === 0 ? "btn primary" : "btn", a.label);
    link.href = a.href;
    foot.append(link);
  });
  const anchor = b.kind === "apps" ? "h-apps" : b.kind === "city" ? "" : b.kind === "machines" ? `c-${b.cards[0]?.id}` : `c-${b.id}`;
  const lv = el("a", "btn", b.kind === "city" ? "Watch the city in List view" : "Show in List view");
  lv.href = listLink(anchor.replace(/[^\w-]/g, ""));
  lv.addEventListener("click", rememberList);
  foot.append(lv);
}

/** Titles as a plain list (notes, shelf, calendar events): label, optional detail, link when safe. */
function itemList(items) {
  const ul = el("ul", "items");
  for (const it of items) {
    const li = el("li");
    const h = safeHref(it.href);
    if (h) { const a = el("a", null, it.label); a.href = h; li.append(a); } else li.append(el("span", "it-label", it.label));
    if (it.detail) li.append(el("span", "it-detail", ` ${it.detail}`));
    ul.append(li);
  }
  return ul;
}

/** The city station: the machines' traffic right now (net.json, metric viewers only) and the DJ. */
async function cityPeek(b, body) {
  const live = b.city.live === true;
  body.append(el("p", "note", live ? "The DJ is on air: the city is dancing." : "The DJ is off air."));
  const dl = el("dl", "readings");
  body.append(el("h3", null, "Network right now"), dl);
  const row = (label, v) => {
    const d = el("div");
    const dd = el("dd");
    dd.append(el("span", "val", v));
    d.append(el("dt", null, label), dd);
    dl.append(d);
  };
  row("All machines", bits(b.city.bps) || "—");
  try {
    const r = await fetch("../../net.json", { cache: "no-store", credentials: "same-origin" });
    if (!r.ok) return;
    const d = await r.json();
    const NAME = { supernova: "SuperNova", nuc: "NUC", pi: "Pi", nas: "NAS" };
    for (const [k, m] of Object.entries(d.machines || {})) {
      const n = NAME[k] || k;
      row(`${n} down`, bits(m.down) || "—");
      row(`${n} up`, bits(m.upl) || "—");
    }
  } catch { /* the minute number above is enough */ }
}

/** Readings as a grid; items with a "group" (the hardware cards) get a heading per group. */
function readings(items) {
  const groups = new Map();
  for (const it of items) {
    const k = it.group || "";
    if (!groups.has(k)) groups.set(k, []);
    groups.get(k).push(it);
  }
  const frag = document.createDocumentFragment();
  for (const [name, list] of groups) {
    if (name) frag.append(el("h3", null, name));
    const dl = el("dl", "readings");
    for (const it of list) {
      const div = el("div");
      if (it.status) div.dataset.status = it.status;
      const v = fmtVal(it);
      const dd = el("dd");
      if (v == null) {
        const dash = el("span", "dash", "—");
        dash.setAttribute("aria-hidden", "true");
        dd.append(dash, el("span", "vh", "No reading"));
      } else dd.append(el("span", "val", v));
      if (it.status && it.status !== "ok") dd.append(el("span", "st", it.word || STATUS_WORD[it.status] || it.status));
      div.append(el("dt", null, it.label), dd);
      if (it.detail && it.detail !== it.word) div.append(el("p", "detail", it.detail));
      dl.append(div);
    }
    frag.append(dl);
  }
  return frag;
}

function drawStarStill(cv) {
  const dpr = S.dpr, size = 72;
  cv.width = cv.height = size * dpr;
  const x = cv.getContext("2d");
  x.setTransform(dpr, 0, 0, dpr, 0, 0);
  x.clearRect(0, 0, size, size);
  const [h, s, l] = S.sys.star.glow;
  const gr = x.createRadialGradient(size / 2 - 5, size / 2 - 5, 0, size / 2, size / 2, 26);
  gr.addColorStop(0, "#fff");
  gr.addColorStop(0.45, hsl(...S.sys.star.core));
  gr.addColorStop(1, hsl(h, s, l));
  const halo = x.createRadialGradient(size / 2, size / 2, 16, size / 2, size / 2, 36);
  halo.addColorStop(0, hsl(h, s, l, 0.5));
  halo.addColorStop(1, hsl(h, s, l, 0));
  x.fillStyle = halo;
  x.fillRect(0, 0, size, size);
  x.fillStyle = gr;
  x.beginPath(); x.arc(size / 2, size / 2, 22, 0, Math.PI * 2); x.fill();
}

// ---------- layout, theme, motion ----------

function resolveDark() {
  const pref = document.documentElement.dataset.theme;
  return pref === "dark" ? true : pref === "light" ? false : mqDark.matches;
}

function paintBg() {
  const x = S.bg;
  x.setTransform(S.dpr, 0, 0, S.dpr, 0, 0);
  paintBackground(x, S.sys, S.geom, S.dark);
}

function resize() {
  if (!S.sys) return;
  const stage = $("#stage");
  const r = stage.getBoundingClientRect();
  const w = Math.round(r.width), h = Math.round(r.height);
  if (!w || !h) return;
  S.compact = !mqWide.matches;
  S.dpr = Math.min(window.devicePixelRatio || 1, 2);
  for (const cv of [S.bgCv, S.fxCv]) {
    cv.width = Math.round(w * S.dpr);
    cv.height = Math.round(h * S.dpr);
  }
  S.dark = resolveDark();
  S.geom = layout(S.sys, w, h, S.compact);
  S.sprites.clear();
  S.shades.clear();
  paintBg();
  placeStar();
  drawThumbs();
  measureLabels();
  if (S.compact) for (const e of S.els.values()) { e.li.style.transform = ""; e.li.style.zIndex = ""; e.z = 0; e.btn.classList.remove("tucked"); e.tucked = false; }
  draw(performance.now());
  kick();
}

function placeStar() {
  const g = S.geom;
  const wrap = $("#star-wrap");
  const hitPx = Math.max(44, g.starR * 2 + 10);
  wrap.style.transform = `translate(${g.cx.toFixed(1)}px, ${g.cy.toFixed(1)}px)`;
  $("#star").style.setProperty("--hit", `${hitPx.toFixed(0)}px`);
  const w = $("#star .txt").offsetWidth || 120;
  S.starLabel = g.compact ? null : { x0: g.cx - w / 2, x1: g.cx + w / 2, y0: g.cy - hitPx / 2, y1: g.cy + hitPx / 2 + 44 };
}

function measureLabels() {
  for (const [id, e] of S.els) S.labelW.set(id, e.txt.offsetWidth + 8);
}

function setHold(on) {
  S.hold = on;
  if (!on) kick();
}

function setMotionButton() {
  const btn = $("#motion");
  btn.hidden = S.reduce;
  btn.textContent = S.paused ? "Resume motion" : "Pause motion";
}

const THEMES = ["auto", "dark", "light"];
function applyTheme(pref) {
  if (pref === "auto") delete document.documentElement.dataset.theme;
  else document.documentElement.dataset.theme = pref;
  $("#scheme").textContent = `Theme: ${pref}`;
  if (S.geom) { S.dark = resolveDark(); paintBg(); draw(performance.now()); }
}

// ---------- data ----------

function rememberList() { try { localStorage.setItem(VIEW_KEY, "list"); } catch { /* fine */ } }

const seenKey = () => `nova-seen:${S.seed.slice(0, 12)}`;

function apply(me, first) {
  if (me.layout !== "space") { location.replace("../../"); return; }            // not on the space layout (yet)
  const seed = params.get("seed") || me.seed || "";
  if (!seed) { location.replace("../../?view=classic"); return; }                // no server key yet: the list view, once
  const { day, bodies } = toBodies(me);
  const ids = bodies.map((b) => b.id).join(",");
  const prev = new Map(S.bodies.map((b) => [b.id, b.count]));
  S.me = me;
  S.day = day;
  S.lastOk = Date.now();
  if (first || ids !== S.ids || seed !== S.seed) {
    S.seed = seed;
    S.ids = ids;
    S.bodies = bodies;
    S.sys = makeSystem(seed, bodies);
    S.seen = store.get(seenKey()) || {};
    buildPlanets();
    renderHeader();
    resize();
    return;
  }
  S.bodies = bodies;
  const grew = bodies.filter((b) => b.count > (prev.get(b.id) ?? 0));
  for (const b of bodies) if (b.count < (S.seen[b.id] ?? 0)) S.seen[b.id] = b.count;
  for (const b of grew) S.pendingBadge.add(b.id);
  renderHeader();
  updateLabels();
  for (const b of grew) impact(b, b.count - (prev.get(b.id) ?? 0));
  if (!S.raf) draw(performance.now());
}

async function load(first) {
  try {
    const r = await fetch(DATA_URL, { cache: "no-store", credentials: "same-origin" });
    if (!r.ok) throw new Error(`HTTP ${r.status}`);
    const me = await r.json();
    S.failed = false;
    apply(me, first);
  } catch {
    S.failed = true;
    if (S.me) renderHeader();
    else $("#alert-text").textContent = "Couldn't load your system. Check you're signed in, then reload the page.";
  }
}

/** Prototype only (?demo): two things land while you watch, to show the asteroid and the badge. */
function demo() {
  const clone = () => JSON.parse(JSON.stringify(S.me));
  setTimeout(() => {
    const me = clone();
    const a = me.cards.find((c) => c.kind === "abyss");
    const w = a?.items.find((i) => /wait/i.test(i.label));
    if (w) w.value = (w.value || 0) + 1;
    apply(me, false);
  }, 2600);
  setTimeout(() => {
    const me = clone();
    const n = me.cards.find((c) => c.kind === "novashare");
    const w = n?.items.find((i) => /wait/i.test(i.label));
    if (w) { w.value = 1; w.detail = "From the phone, 2 min ago"; }
    apply(me, false);
  }, 6200);
}

// ---------- start ----------

function start() {
  S.bgCv = $("#bg");
  S.fxCv = $("#fx");
  S.bg = S.bgCv.getContext("2d", { alpha: false });
  S.fx = S.fxCv.getContext("2d");
  S.reduce = mqReduce.matches;
  setMotionButton();
  applyTheme(store.get("nova-theme") || "auto");

  $("#motion").addEventListener("click", () => {
    S.paused = !S.paused;
    store.set("nova-paused", S.paused);
    setMotionButton();
    kick();
  });
  $("#scheme").addEventListener("click", () => {
    const cur = document.documentElement.dataset.theme || "auto";
    const next = THEMES[(THEMES.indexOf(cur) + 1) % THEMES.length];
    store.set("nova-theme", next);
    applyTheme(next);
  });
  $("#star").addEventListener("click", () => openPeek("day", $("#star .hit")));
  $("#peek-close").addEventListener("click", closePeek);
  const dlg = $("#peek");
  dlg.addEventListener("cancel", (e) => { e.preventDefault(); closePeek(); });
  dlg.addEventListener("click", (e) => { if (e.target === dlg) closePeek(); });
  const ol = $("#planets");
  ol.addEventListener("focusin", () => setHold(true));
  ol.addEventListener("focusout", (e) => { if (!ol.contains(e.relatedTarget)) setHold(false); });

  mqReduce.addEventListener("change", () => { S.reduce = mqReduce.matches; setMotionButton(); draw(performance.now()); kick(); });
  mqDark.addEventListener("change", () => applyTheme(document.documentElement.dataset.theme || "auto"));
  mqWide.addEventListener("change", resize);
  document.addEventListener("visibilitychange", kick);
  new ResizeObserver(() => resize()).observe($("#stage"));
  new IntersectionObserver((ents) => { S.inView = ents[0].isIntersecting; kick(); }).observe($("#stage"));
  document.fonts?.ready.then(() => { if (S.geom) { measureLabels(); placeStar(); } });

  $("#list-view").addEventListener("click", rememberList);
  load(true).then(() => { if (DEMO && S.me) demo(); });
  setInterval(() => { if (!document.hidden) load(false); }, POLL_MS);
  setInterval(() => { if (S.me) $("#updated").textContent = ago(S.me.at); }, 30_000);
}

start();
