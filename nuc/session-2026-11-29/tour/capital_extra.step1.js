// ---------- 2026-11-29: page parts as real tabs (WAI-ARIA tabs pattern) ----------
// Roving tabindex: only the selected tab is in the Tab order; arrows / Home / End move between tabs and select.
// The URL hash names the part (#support, #places ...), so a link or a reload lands on the same part.
const PARTS = [["week", "This week"], ["always", "Always on"], ["places", "Places to go"], ["support", "Support"], ["cal", "Calendar"]]
  .filter(([k]) => hasWeek || (k !== "cal"));
$("mtabs").innerHTML = PARTS.map(([k, l], i) =>
  `<button class="mtab" type="button" role="tab" id="t-${k}" aria-controls="p-${k}" aria-selected="false" tabindex="-1"><span class="no" aria-hidden="true">${i + 1}</span>${l}</button>`).join("");
if (!hasWeek) $("p-cal").hidden = true;
let part = null;
function pick(k, focus) {
  if (!PARTS.some(([p]) => p === k)) k = PARTS[0][0];
  part = k;
  for (const [p] of PARTS) {
    const t = $("t-" + p), on = p === k;
    t.setAttribute("aria-selected", on); t.tabIndex = on ? 0 : -1; $("p-" + p).hidden = !on;
  }
  if (focus) $("t-" + k).focus();
  if (k === "week" && typeof map !== "undefined" && map) setTimeout(() => map.invalidateSize(), 50);
  if (k === "support") support.open();
  const want = k === "support" ? support.hash() : k;
  if (location.hash.slice(1) !== want) history.replaceState(null, "", "#" + want);
}
$("mtabs").addEventListener("click", x => { const b = x.target.closest("[role=tab]"); if (b) pick(b.id.slice(2)); });
$("mtabs").addEventListener("keydown", x => {
  const i = PARTS.findIndex(([p]) => p === part), n = PARTS.length;
  const to = {ArrowRight: i + 1, ArrowDown: i + 1, ArrowLeft: i - 1, ArrowUp: i - 1, Home: 0, End: n - 1}[x.key];
  if (to === undefined) return;
  x.preventDefault(); pick(PARTS[(to + n) % n][0], true);
});
// a hash that names an element (#eat, #browse) opens the part that holds it
function fromHash() {
  const h = decodeURIComponent(location.hash.slice(1)), k = h.split("/")[0];
  if (PARTS.some(([p]) => p === k)) { if (k === "support") support.load(h.slice(8)); return pick(k); }
  const el = h ? document.getElementById(h) : null, panel = el?.closest("[role=tabpanel]");
  pick(panel ? panel.id.slice(2) : PARTS[0][0]);
  if (el) el.scrollIntoView();
}
addEventListener("hashchange", fromHash);

// ---------- Support ----------
// Data: support.json (support_meetings.py, weekly). Loaded only when the Support tab first opens.
// Privacy: saved meetings live in this browser's localStorage only; nothing about who looks at which group is sent.
const support = (() => {
  const SAVE_KEY = "tour-capital-saved";
  let saved = new Set(); try { saved = new Set(JSON.parse(localStorage.getItem(SAVE_KEY) || "[]")); } catch { /* private mode: saving just does not stick */ }
  const keep = () => { try { localStorage.setItem(SAVE_KEY, JSON.stringify([...saved])); } catch { /* ignore */ } };
  const DAYN = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];
  const today = DAYN.indexOf(new Date().toLocaleDateString("en-US", {weekday: "long", ...TZ}));
  const KINDS = {any: "All meetings", AA: "AA", NA: "NA"};
  const DAYS = {any: "Any day", today: "Today", tom: "Tomorrow", ...Object.fromEntries([1, 2, 3, 4, 5, 6, 0].map(d => [String(d), DAYN[d].slice(0, 3)]))};
  const TIMES = {any: "Any time", am: "Morning", pm: "Afternoon", eve: "Evening"};
  const HOW = {any: "Either", inperson: "In person", online: "Online"};
  const FOR = {open: "Open to anyone", newcomer: "Newcomers", wheelchair: "Wheelchair access", women: "Women", men: "Men",
    lgbtq: "LGBTQ+", spanish: "Spanish", "young people": "Young people", saved: "Saved on this phone"};
  const GTAGS = {any: "Everything", recovery: "Recovery", "mental health": "Mental health", "physical health": "Physical health",
    classes: "Classes", lgbtq: "LGBTQ+", veterans: "Veterans", family: "Family and friends", gambling: "Gambling"};
  const S = {kind: "any", day: "any", time: "any", how: "any", for: new Set(), town: "", q: "", near: false, shown: 30, gtag: "any"};
  let data = null, M = [], me = null, started = false, pending = "";
  const href = u => /^https?:\/\//i.test(u || "") ? u : "#";  // feed links: only http(s), never javascript:
  const alive = x => !x.valid_until || new Date(x.valid_until) > Date.now();
  const hr = m => +m.time.slice(0, 2);
  const t12 = m => { const [h, mi] = m.time.split(":").map(Number); return `${(h % 12) || 12}:${String(mi).padStart(2, "0")} ${h < 12 ? "AM" : "PM"}`; };
  const rel = m => (m.day - today + 7) % 7;
  function ok(m, s) {
    if (s.kind !== "any" && m.kind !== s.kind) return false;
    if (s.day === "today" ? m.day !== today : s.day === "tom" ? m.day !== (today + 1) % 7 : s.day !== "any" && m.day !== +s.day) return false;
    if (s.time === "am" && hr(m) >= 12 || s.time === "pm" && (hr(m) < 12 || hr(m) >= 17) || s.time === "eve" && hr(m) < 17) return false;
    if (s.how === "inperson" && !m.inperson || s.how === "online" && !m.online) return false;
    for (const f of s.for) if (f === "saved" ? !saved.has(m.id) : !m.tags.includes(f)) return false;
    if (s.town && m.town !== s.town) return false;
    if (s.q) { const h = `${m.name} ${m.place} ${m.address} ${m.town} ${m.tags.join(" ")}`.toLowerCase();
      if (!s.q.split(/\s+/).every(w => h.includes(w))) return false; }
    return true;
  }
  const count = s => M.reduce((a, m) => a + ok(m, s), 0);
  const pillRow = (id, opts, g) => { $(id).innerHTML = Object.entries(opts).map(([k, l]) => {
    const on = g === "for" ? S.for.has(k) : S[g] === k;
    const t = g === "for" ? {...S, for: new Set([...S.for, k])} : {...S, [g]: k};
    const n = count(t);
    return `<button class="pill" type="button" data-g="${g}" data-k="${esc(k)}" aria-pressed="${on}"${!n && !on ? " disabled" : ""}>${esc(l)} <span class="n">${n}</span></button>`; }).join(""); };
  function hash() {
    const p = new URLSearchParams();
    for (const g of ["kind", "day", "time", "how"]) if (S[g] !== "any") p.set(g, S[g]);
    if (S.for.size) p.set("for", [...S.for].join(","));
    if (S.town) p.set("town", S.town); if (S.q) p.set("q", S.q); if (S.gtag !== "any") p.set("g", S.gtag);
    const q = p.toString(); return "support" + (q ? "/" + q : "");
  }
  function load(q) {
    if (!q) return; const p = new URLSearchParams(q);
    for (const g of ["kind", "day", "time", "how"]) if (p.get(g)) S[g] = p.get(g);
    S.for = new Set((p.get("for") || "").split(",").filter(Boolean)); S.town = p.get("town") || ""; S.q = p.get("q") || ""; S.gtag = p.get("g") || "any";
    pending = q;
  }
  function card(m) {
    const d = me && m.lat != null ? ` · ${miles(me, [m.lat, m.lon]).toFixed(1)} mi` : "";
    const where = [m.place, m.address.replace(/, USA$/, "")].filter(Boolean).join(", ") || (m.online ? "Online: the listing has the link" : m.town);
    return `<article class="ev meet"><div><span class="kind">${esc(m.kind)}</span><span class="t">${esc(DAYN[m.day].slice(0, 3))} ${esc(t12(m))}</span>
      <div><b><a href="${esc(href(m.url))}" target="_blank" rel="noopener">${esc(m.name)}</a></b></div>
      <div class="meta">${esc(where)}${esc(d)}</div>
      <div>${m.inperson ? '<span class="tag">In person</span>' : ""}${m.online ? '<span class="tag">Online</span>' : ""}${m.tags.filter(t => FOR[t]).map(t => `<span class="tag">${esc(FOR[t])}</span>`).join("")}</div></div>
      <button class="save" type="button" data-id="${esc(m.id)}" aria-pressed="${saved.has(m.id)}" aria-label="Save ${esc(m.name)}, ${esc(DAYN[m.day])} ${esc(t12(m))}"><span aria-hidden="true">${saved.has(m.id) ? "✓ " : ""}</span>Save</button></article>`;
  }
  function render() {
    pillRow("s-kind", KINDS, "kind"); pillRow("s-day", DAYS, "day"); pillRow("s-time", TIMES, "time"); pillRow("s-how", HOW, "how"); pillRow("s-for", FOR, "for");
    const towns = {}; for (const m of M) if (m.town && ok(m, {...S, town: ""})) towns[m.town] = (towns[m.town] || 0) + 1;
    $("s-town").innerHTML = `<option value="">All towns</option>` + Object.entries(towns).sort((a, b) => b[1] - a[1])
      .map(([t, n]) => `<option value="${esc(t)}"${t === S.town ? " selected" : ""}>${esc(t)} (${n})</option>`).join("");
    let xs = M.filter(m => ok(m, S));
    xs.sort(S.near && me ? (a, b) => (a.lat == null) - (b.lat == null) || miles(me, [a.lat, a.lon]) - miles(me, [b.lat, b.lon])
                         : (a, b) => rel(a) - rel(b) || a.time.localeCompare(b.time));
    $("s-count").innerHTML = `<b>${xs.length}</b> meeting${xs.length === 1 ? "" : "s"}`;
    let html = "", last = -1;
    for (const m of xs.slice(0, S.shown)) {
      if (!(S.near && me) && m.day !== last) { last = m.day; html += `<h4 class="group">${rel(m) === 0 ? "Today, " : rel(m) === 1 ? "Tomorrow, " : ""}${DAYN[m.day]}</h4>`; }
      html += card(m);
    }
    if (!xs.length) html = `<p class="lede">No meeting matches all of these. Tap Clear, or turn off one choice: the numbers on each button show what you would get.</p>`;
    if (xs.length > S.shown) html += `<button class="more" type="button" id="s-more">Show ${Math.min(30, xs.length - S.shown)} more</button>`;
    $("slist").innerHTML = html;
    const G = (data.groups || []).filter(alive);
    $("s-now").innerHTML = G.filter(g => g.sec === "now").map(g => `<div class="ev"><b><a href="${esc(href(g.url))}" target="_blank" rel="noopener">${esc(g.name)}</a></b>
      <span class="call">${esc(g.contact || "")}</span><div class="meta">${esc(g.what)}</div></div>`).join("");
    const rest = G.filter(g => g.sec !== "now");
    $("s-gtag").innerHTML = Object.entries(GTAGS).map(([k, l]) => { const n = k === "any" ? rest.length : rest.filter(g => g.tags.includes(k)).length;
      return n ? `<button class="pill" type="button" data-k="${esc(k)}" aria-pressed="${S.gtag === k}">${esc(l)} <span class="n">${n}</span></button>` : ""; }).join("");
    $("sgroups").innerHTML = rest.filter(g => S.gtag === "any" || g.tags.includes(S.gtag)).map(g => `<div class="ev"><b><a href="${esc(href(g.url))}" target="_blank" rel="noopener">${esc(g.name)}</a></b>
      <div class="meta">${esc(g.what)}</div><div class="src">${esc([g.town, g.cost].filter(Boolean).join(". "))}</div></div>`).join("");
    if (part === "support") history.replaceState(null, "", "#" + hash());
  }
  function wire() {
    $("p-support").addEventListener("click", x => {
      const b = x.target.closest("button"); if (!b || b.disabled) return;
      if (b.dataset.g) { const g = b.dataset.g, k = b.dataset.k;
        if (g === "for") S.for.has(k) ? S.for.delete(k) : S.for.add(k); else S[g] = S[g] === k ? "any" : k;
        S.shown = 30; render(); return; }
      if (b.closest("#s-gtag")) { S.gtag = b.dataset.k; render(); return; }
      if (b.classList.contains("save")) { const id = b.dataset.id; saved.has(id) ? saved.delete(id) : saved.add(id); keep(); render(); return; }
      if (b.id === "s-more") { S.shown += 30; render(); return; }
    });
    $("sq").addEventListener("input", () => { S.q = $("sq").value.trim().toLowerCase(); S.shown = 30; render(); });
    $("s-town").addEventListener("change", () => { S.town = $("s-town").value; S.shown = 30; render(); });
    $("s-clear").addEventListener("click", () => { Object.assign(S, {kind: "any", day: "any", time: "any", how: "any", town: "", q: "", near: false, shown: 30}); S.for.clear(); $("sq").value = ""; render(); });
    $("s-see").addEventListener("click", () => { $("slist").scrollIntoView({behavior: reduce ? "auto" : "smooth"}); $("slist").focus({preventScroll: true}); });
    $("s-near").addEventListener("click", () => {
      if (!navigator.geolocation) { $("s-gps").textContent = "This browser cannot share where you are."; return; }
      $("s-gps").textContent = "Finding you…";
      navigator.geolocation.getCurrentPosition(p => { me = [p.coords.latitude, p.coords.longitude]; S.near = true; $("s-gps").textContent = "Nearest first. Your location stays on this phone."; render(); },
        () => { $("s-gps").textContent = "Location is off. Turn it on for this site, or pick a town instead."; }, {timeout: 10000, maximumAge: 300000});
    });
  }
  async function open() {
    if (started) return; started = true; wire();
    try {
      const r = await fetch("support.json", {cache: "no-store"}); if (!r.ok) throw new Error("HTTP " + r.status);
      data = await r.json(); M = (data.meetings || []).filter(alive);
      $("s-load").textContent = `${M.length} meetings this week. Updated ${new Date(data.built).toLocaleDateString("en-US", {month: "long", day: "numeric", ...TZ})}.`;
      $("s-ui").hidden = false; $("sq").value = S.q; render();
    } catch (err) {
      $("s-load").textContent = "The meeting list did not load. Check your connection and open this tab again, or use nenyaa.org/meetings.";
      started = false;
    }
  }
  return {open, hash, load};
})();
fromHash();

// ---------- the race (hero) ----------
// Horses and jockeys run toward the wire while the ground scrolls under them; dust blows back from the hooves.
// The finish pole comes by every ~14 s: the field bunches up and the tote pool ticks faster as it nears.
// Reduced motion: one still frame. Off screen or in a hidden browser tab: the loop stops.
(() => {
  const cv = $("race"), W = 760, H = 300, dpr = Math.min(2, devicePixelRatio || 1);
  cv.width = W * dpr; cv.height = H * dpr; const c = cv.getContext("2d"); c.scale(dpr, dpr);
  const FONT = '"Alfa Slab One", Rockwell, Georgia, serif';
  const field = [
    {coat: "#5A2E14", silk: "#F2A20C", cap: "#1D4C8A", no: 3, lane: 0, ph: 0.0, a: 1.1},
    {coat: "#1C120B", silk: "#1D4C8A", cap: "#FBF1DE", no: 7, lane: 1, ph: 1.7, a: 0.8},
    {coat: "#8A3D12", silk: "#E0661B", cap: "#2B1A0E", no: 1, lane: 2, ph: 3.1, a: 1.3},
    {coat: "#8D8478", silk: "#FBF1DE", cap: "#9E3F0E", no: 5, lane: 3, ph: 4.4, a: 0.95},
  ];
  const dust = []; let t = 0, last = 0, run = false, pool = 1284560;
  function bg(scroll, pole) {
    const sky = c.createLinearGradient(0, 0, 0, 180); sky.addColorStop(0, "#F7B84A"); sky.addColorStop(1, "#E3762A");
    c.fillStyle = sky; c.fillRect(0, 0, W, 180);
    c.fillStyle = "#FFE3A6"; c.beginPath(); c.arc(610, 70, 26, 0, 7); c.fill();
    // grandstand: the long peaked roofline, striped awnings
    c.fillStyle = "#3A2212"; c.beginPath(); c.moveTo(0, 150);
    for (let x = 0; x <= 500; x += 50) { c.lineTo(x, 96); c.lineTo(x + 25, 78); c.lineTo(x + 50, 96); }
    c.lineTo(500, 150); c.closePath(); c.fill();
    for (let x = 6; x < 500; x += 50) for (let i = 0; i < 5; i++) { c.fillStyle = i % 2 ? "#FBF1DE" : "#9E3F0E"; c.fillRect(x + i * 8, 100, 8, 12); }
    c.fillStyle = "#2B1A0E"; c.fillRect(0, 112, 500, 38);
    c.fillStyle = "#F2A20C55"; for (let x = 12; x < 500; x += 22) c.fillRect(x, 120, 10, 6);
    // trees and the blue bus waiting past the rail
    c.fillStyle = "#4B5E2A"; for (const [x, r] of [[540, 34], [585, 28], [735, 36], [690, 26]]) { c.beginPath(); c.arc(x, 150 - r * 0.6, r, 0, 7); c.fill(); }
    c.fillStyle = "#1D4C8A"; c.beginPath(); c.roundRect(560, 128, 150, 40, 8); c.fill();
    c.fillStyle = "#DDE9F8"; for (let x = 572; x < 690; x += 22) c.fillRect(x, 135, 16, 12);
    c.fillStyle = "#FBF1DE"; c.fillRect(560, 154, 150, 3);
    c.fillStyle = "#1E1208"; for (const x of [588, 680]) { c.beginPath(); c.arc(x, 168, 8, 0, 7); c.fill(); }
    // the track: harrowed dirt that scrolls, the white inner rail
    c.fillStyle = "#B8652B"; c.fillRect(0, 168, W, H - 168);
    c.strokeStyle = "#C98A4E"; c.lineWidth = 2;
    for (let y = 186; y < H; y += 14) { c.beginPath(); for (let x = -40 + ((scroll * (0.6 + y / 600)) % 40); x < W; x += 40) { c.moveTo(x, y); c.lineTo(x + 18, y); } c.stroke(); }
    c.fillStyle = "#FBF1DE"; c.fillRect(0, 172, W, 5);
    for (let x = -(scroll % 60); x < W; x += 60) c.fillRect(x, 172, 4, 18);
    // finish pole
    if (pole > -40 && pole < W + 40) { for (let i = 0; i < 9; i++) { c.fillStyle = i % 2 ? "#FBF1DE" : "#C0281B"; c.fillRect(pole, 92 + i * 10, 7, 10); }
      c.fillStyle = "#C0281B"; c.beginPath(); c.arc(pole + 3.5, 88, 9, 0, 7); c.fill(); }
  }
  function tote(near) {
    c.fillStyle = "#120B05"; c.beginPath(); c.roundRect(14, 12, 318, 50, 6); c.fill();
    c.strokeStyle = "#5A4129"; c.lineWidth = 2; c.stroke();
    c.fillStyle = "#F2A20C"; c.font = `14px ${FONT}`; c.fillText("WIN POOL", 26, 32);
    c.font = `24px ${FONT}`; c.fillText("$" + Math.floor(pool).toLocaleString("en-US"), 26, 55);
    c.font = `14px ${FONT}`; c.fillText(near ? "TO THE WIRE" : "ODDS 3  7  1  5", 200, 32);
    c.fillStyle = near ? "#FFC23D" : "#F2A20C88"; c.fillText(near ? "▲ ▲ ▲" : "POST TIME", 200, 55);
  }
  function legs(x, y, s, ph, col) {
    c.strokeStyle = col; c.lineCap = "round";
    for (const [hx, off] of [[-22, 0], [-16, 0.6], [18, 3.3], [24, 3.9]]) {
      const a = Math.sin(ph + off) * 0.75, kx = x + hx * s + Math.sin(a) * 14 * s, ky = y + 10 * s + Math.cos(a) * 14 * s;
      const fx = kx + Math.sin(a * 1.6 - 0.3) * 14 * s, fy = ky + Math.cos(a * 1.6 - 0.3) * 13 * s;
      c.lineWidth = 5 * s; c.beginPath(); c.moveTo(x + hx * s, y + 6 * s); c.lineTo(kx, ky); c.lineTo(fx, fy); c.stroke();
    }
  }
  function horse(h, x, y, s, ph) {
    const bob = Math.sin(ph * 2) * 2 * s;
    y += bob;
    legs(x, y, s, ph, h.coat);
    c.fillStyle = h.coat;
    c.beginPath(); c.ellipse(x, y, 34 * s, 13 * s, 0, 0, 7); c.fill();                     // body
    c.beginPath(); c.moveTo(x + 20 * s, y - 8 * s); c.lineTo(x + 44 * s, y - 30 * s); c.lineTo(x + 52 * s, y - 22 * s); c.lineTo(x + 32 * s, y + 4 * s); c.fill(); // neck
    c.beginPath(); c.ellipse(x + 54 * s, y - 24 * s, 13 * s, 6 * s, 0.5, 0, 7); c.fill();  // head
    c.strokeStyle = h.coat; c.lineWidth = 4 * s; c.beginPath(); c.moveTo(x - 32 * s, y - 4 * s);
    c.quadraticCurveTo(x - 50 * s, y - 6 * s + Math.sin(ph) * 4 * s, x - 58 * s, y + 6 * s); c.stroke(); // tail
    c.fillStyle = "#1E1208"; c.beginPath(); c.moveTo(x + 40 * s, y - 32 * s); c.lineTo(x + 46 * s, y - 34 * s); c.lineTo(x + 30 * s, y - 12 * s); c.fill(); // mane
    c.fillStyle = "#FBF1DE"; c.fillRect(x - 12 * s, y - 9 * s, 18 * s, 14 * s);           // saddle cloth
    c.fillStyle = "#2B1A0E"; c.font = `${Math.round(11 * s)}px ${FONT}`; c.fillText(h.no, x - 7 * s, y + 2 * s);
    // jockey: crouched over the withers, silks and cap
    c.fillStyle = h.silk; c.beginPath(); c.ellipse(x + 8 * s, y - 20 * s, 13 * s, 7 * s, -0.35, 0, 7); c.fill();
    c.strokeStyle = h.silk; c.lineWidth = 4 * s; c.beginPath(); c.moveTo(x + 16 * s, y - 22 * s); c.lineTo(x + 34 * s, y - 20 * s); c.stroke();
    c.fillStyle = h.cap; c.beginPath(); c.arc(x + 22 * s, y - 29 * s, 6 * s, 0, 7); c.fill();
    c.strokeStyle = "#FBF1DE"; c.lineWidth = 3 * s; c.beginPath(); c.moveTo(x + 4 * s, y - 14 * s); c.lineTo(x + 10 * s, y - 2 * s); c.stroke();
  }
  function frame(dt) {
    t += dt; const speed = 9, scroll = t * speed * 60;
    const cyc = (t % 14) / 14, pole = W + 60 - cyc * (W + 260), near = pole < W && pole > 200;
    pool += dt * (near ? 9000 : 1800);
    bg(scroll, pole); tote(near);
    const tight = near ? 0.45 : 1;
    const placed = field.map(h => ({h, x: 230 + h.lane * 46 + Math.sin(t * 0.35 * h.a + h.ph) * 80 * tight, y: 198 + h.lane * 26, s: 0.82 + h.lane * 0.08}));
    for (const p of placed) {
      if (!reduce || dust.length < 120) for (let i = 0; i < 2; i++) dust.push({x: p.x - 20 * p.s, y: p.y + 24 * p.s, vx: -2 - Math.random() * 4, vy: -0.3 - Math.random() * 1.1, r: 3 + Math.random() * 4, a: 0.55, life: 0});
    }
    for (const p of placed) horse(p.h, p.x, p.y, p.s, t * 14 + p.h.ph);
    for (let i = dust.length - 1; i >= 0; i--) {
      const d = dust[i]; d.x += d.vx * dt * 60 - 2; d.y += d.vy * dt * 60; d.r += dt * 9; d.a -= dt * 0.55; d.life += dt;
      if (d.a <= 0 || d.x < -40) { dust.splice(i, 1); continue; }
      c.fillStyle = `rgba(226,196,148,${d.a.toFixed(3)})`; c.beginPath(); c.arc(d.x, d.y, d.r, 0, 7); c.fill();
    }
    if (dust.length > 420) dust.splice(0, dust.length - 420);
  }
  function loop(now) { if (!run) return; const dt = Math.min(0.05, (now - (last || now)) / 1000); last = now; frame(dt); requestAnimationFrame(loop); }
  // WCAG 2.2.2: motion that runs past 5 s gets a visible pause button (a11y audit 2026-11-29).
  let held = false; const pb = $("race-pause");
  const go = on => { on = on && !held; if (reduce || on === run) return; run = on; last = 0; if (on) requestAnimationFrame(loop); };
  if (reduce) pb.hidden = true;
  pb.addEventListener("click", () => { held = !held; pb.setAttribute("aria-pressed", held); pb.textContent = held ? "Run the race" : "Pause the race"; go(!held); });
  if (reduce) { for (let i = 0; i < 40; i++) frame(1 / 30); }   // still frame with a little dust already in the air
  else {
    let seen = true, shown = !document.hidden;
    new IntersectionObserver(es => { seen = es[0].isIntersecting; go(seen && shown); }).observe(cv);
    document.addEventListener("visibilitychange", () => { shown = !document.hidden; go(seen && shown); });
    go(true);
  }
  document.fonts?.ready.then(() => { if (reduce) { t = 0; dust.length = 0; for (let i = 0; i < 40; i++) frame(1 / 30); } });
})();
