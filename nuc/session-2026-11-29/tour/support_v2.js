// ---------- 2026-11-29 step 3: where you are (shared by every page) ----------
// Location is personal data: it stays in this page. It is saved on this phone (localStorage) ONLY when the person
// ticks "Remember on this phone", and it is never sent to the server. A town pick works without GPS.
const TOWNS = {"Albany": [42.6526, -73.7562], "Troy": [42.7284, -73.6918], "Hometown": [42.8142, -73.9396],
  "Saratoga Springs": [43.0831, -73.7846], "Cohoes": [42.7742, -73.7001], "Watervliet": [42.7301, -73.7012],
  "Rensselaer": [42.6426, -73.7429], "Colonie": [42.7178, -73.8335], "Latham": [42.7470, -73.7590],
  "Clifton Park": [42.8656, -73.7709], "Delmar": [42.6223, -73.8326], "East Greenbush": [42.5906, -73.7024],
  "Niskayuna": [42.7798, -73.8457], "Scotia": [42.8265, -73.9640], "Guilderland": [42.7037, -73.9112],
  "Ballston Spa": [43.0009, -73.8490], "Rotterdam": [42.7870, -73.9707], "Mechanicville": [42.9028, -73.6873]};
const WKEY = "tour-capital-where";
const where = (() => {
  let me = null, label = "", mode = "drive", keep = false;
  try { const w = JSON.parse(localStorage.getItem(WKEY) || "null"); if (w && Array.isArray(w.me)) { me = w.me; label = w.label || ""; mode = w.mode || "drive"; keep = true; } } catch { /* private mode */ }
  const subs = [];
  let manual = false, watch = null, speeds = [];
  const box = document.createElement("section");
  box.className = "where"; box.setAttribute("aria-label", "Where you are");
  box.innerHTML = `<div class="wrow"><button type="button" id="w-gps">Use my location</button>
    <label for="w-town" class="sr">Or pick a town</label><select id="w-town"><option value="">or pick a town</option>${Object.keys(TOWNS).map(t => `<option>${esc(t)}</option>`).join("")}</select>
    <label for="w-mode" class="sr">How you get there</label><select id="w-mode"><option value="drive">By car</option><option value="bus">By bus</option><option value="walk">Walking</option></select></div>
    <label class="keep"><input type="checkbox" id="w-keep"> Remember on this phone</label>
    <p class="hint" id="w-msg" role="status"></p>`;
  $("mtabs").after(box);
  const save = () => { try { keep && me ? localStorage.setItem(WKEY, JSON.stringify({me, label, mode})) : localStorage.removeItem(WKEY); } catch { /* ignore */ } };
  const say = () => { $("w-msg").textContent = me ? `Distances from ${label || "your location"}${keep ? ", saved on this phone only" : ". Not saved: tick the box to keep it on this phone"}.` : "Pick a town or use your location to see distances and who you can still make."; };
  function set(ll, lab) {
    me = ll; label = lab; save(); say();
    st.me = ll; const d = document.querySelector('#sortby [data-g="dist"]'); if (d && ll) d.hidden = false;
    list(); eat(); subs.forEach(f => f());
  }
  // 2026-11-29 (Jason): the phone's own GPS speed picks walking or riding. watchPosition runs only after "Use my
  // location", only while the page is visible, at most 10 minutes; the readings never leave the phone. Speed alone
  // cannot tell a bus from a car, so riding keeps "By bus" if the person chose it; a manual pick always wins.
  function sense() {
    if (watch !== null || !navigator.geolocation) return;
    speeds = [];
    watch = navigator.geolocation.watchPosition(p => {
      const v = p.coords.speed;                    // metres per second, null when the phone does not know
      if (v == null || isNaN(v)) return;
      speeds = speeds.concat(v).slice(-5);
      if (speeds.length < 3 || manual) return;
      const m = [...speeds].sort((a, b) => a - b)[2];
      const want = m < 0.4 ? null : m < 2.5 ? "walk" : (mode === "bus" ? "bus" : "drive");
      if (want && want !== mode) { mode = want; $("w-mode").value = mode; save();
        $("w-msg").textContent = want === "walk" ? "Your phone's speed says you're walking: times use walking." : `Your phone's speed says you're riding: times use ${mode === "bus" ? "the bus" : "a car"}.`;
        subs.forEach(f => f()); }
    }, () => stop(), {enableHighAccuracy: true, maximumAge: 5000, timeout: 20000});
    setTimeout(stop, 10 * 60 * 1000);
  }
  function stop() { if (watch !== null) { navigator.geolocation.clearWatch(watch); watch = null; } }
  document.addEventListener("visibilitychange", () => { if (document.hidden) stop(); });
  $("w-gps").addEventListener("click", () => {
    if (!navigator.geolocation) { $("w-msg").textContent = "This browser cannot share where you are. Pick a town instead."; return; }
    $("w-msg").textContent = "Finding you…";
    navigator.geolocation.getCurrentPosition(p => { set([+p.coords.latitude.toFixed(4), +p.coords.longitude.toFixed(4)], "your location"); sense(); },
      () => { $("w-msg").textContent = "Location is off for this site. Pick a town instead."; }, {timeout: 12000, maximumAge: 300000});
  });
  $("w-town").addEventListener("change", e => { const t = e.target.value; if (t) set(TOWNS[t], t); });
  $("w-mode").addEventListener("change", e => { mode = e.target.value; manual = true; save(); subs.forEach(f => f()); });
  $("w-keep").addEventListener("change", e => { keep = e.target.checked; save(); say(); });
  $("w-keep").checked = keep; $("w-mode").value = mode; if (TOWNS[label]) $("w-town").value = label;
  say();
  if (me) { st.me = me; const d = document.querySelector('#sortby [data-g="dist"]'); if (d) d.hidden = false; list(); eat(); }
  return {get me() { return me; }, get mode() { return mode; }, on: f => subs.push(f)};
})();

// ---------- easier reading (2026-11-29) ----------
// One switch: light high-contrast colors, Atkinson Hyperlegible everywhere, bigger text, wider spacing, no race.
// Saved on this phone only. With no saved choice, a phone set to "increase contrast" starts in this mode.
(() => {
  const b = document.createElement("button");
  b.type = "button"; b.className = "readbtn"; b.id = "readbtn";
  const on = () => document.documentElement.dataset.read === "easy";
  const show = () => { b.setAttribute("aria-pressed", on()); b.textContent = "Easier reading"; };
  b.addEventListener("click", () => {
    if (on()) delete document.documentElement.dataset.read; else document.documentElement.dataset.read = "easy";
    try { localStorage.setItem("tour-read", on() ? "easy" : "normal"); } catch { /* private mode */ }
    show();
  });
  document.querySelector(".topbar").prepend(b); show();
})();

// ---------- can you make it? ----------
// Travel time is an estimate from straight-line distance: road factor 1.3, car 25 mph + 5 min parking, bus 10 mph
// + 10 min wait, walking 3 mph. Online items need no travel. Each status has a word and a symbol, not color alone.
const ymdTZ = d => d.toLocaleDateString("en-CA", TZ);
function atTZ(ymd, hm) {  // "2026-11-29" + "19:00" in the city's time zone -> Date
  const [y, m, d] = ymd.split("-").map(Number), [H, M] = hm.split(":").map(Number), g = Date.UTC(y, m - 1, d, H, M);
  const p = Object.fromEntries(new Intl.DateTimeFormat("en-US", {...TZ, hourCycle: "h23", year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit"})
    .formatToParts(g).map(x => [x.type, x.value]));
  return new Date(g - (Date.UTC(+p.year, p.month - 1, +p.day, +p.hour, +p.minute) - g));
}
function travelMin(lat, lon, online) {
  if (online) return 0;
  if (!where.me || lat == null) return null;
  const mi = miles(where.me, [lat, lon]);
  return {drive: mi * 1.3 / 25 * 60 + 5, bus: mi * 1.3 / 10 * 60 + 10, walk: mi * 1.25 / 3 * 60}[where.mode];
}
const hm12 = d => new Date(d).toLocaleTimeString("en-US", {hour: "numeric", minute: "2-digit", ...TZ});
function status(start, end, lat, lon, online) {   // -> {c: "g"|"y"|"r", t: text} or null
  const now = Date.now(), tm = travelMin(lat, lon, online);
  if (now > end) return {c: "r", t: "✕ Missed: it ended"};
  if (tm == null) {
    const mins = Math.round((start - now) / 6e4);
    return mins > 0 ? {c: "g", t: `✓ Starts in ${mins > 90 ? Math.round(mins / 60) + " h" : mins + " min"}`} : {c: "y", t: `! Started ${-mins} min ago`};
  }
  const arrive = now + tm * 6e4, leave = new Date(start - tm * 6e4);
  if (arrive <= start) return {c: "g", t: online ? `✓ You can make it: online at ${hm12(start)}` : `✓ You can make it: leave by ${hm12(leave)}`};
  if (arrive < end) return {c: "y", t: `! You'd be about ${Math.round((arrive - start) / 6e4)} min late`};
  return {c: "r", t: "✕ Too far to make it before it ends"};
}
const chip = s => s ? `<span class="mk ${s.c}">${esc(s.t)}</span>` : "";
// "Exact time in Google Maps": opens Google with the right travel mode only when tapped; the page sends nothing.
const gmode = () => ({drive: "driving", bus: "transit", walk: "walking"})[where.mode];
const gmaps = (lat, lon, addr) => (lat == null && !addr) ? "" :
  `<a class="gm" href="https://www.google.com/maps/dir/?api=1&destination=${encodeURIComponent(lat != null ? lat + "," + lon : addr)}&travelmode=${gmode()}" target="_blank" rel="noopener">Exact time in Google Maps</a>`;

// ---------- Support ----------
// Data: support.json (support_meetings.py, weekly): AA + NA meetings and the hand-checked groups list.
// Privacy: saved meetings and the location live in this browser only; nothing about who looks at which group is sent.
const support = (() => {
  const SAVE_KEY = "tour-capital-saved";
  let saved = new Set(); try { saved = new Set(JSON.parse(localStorage.getItem(SAVE_KEY) || "[]")); } catch { /* private mode: saving just does not stick */ }
  const keep = () => { try { localStorage.setItem(SAVE_KEY, JSON.stringify([...saved])); } catch { /* ignore */ } };
  const href = u => /^https?:\/\//i.test(u || "") ? u : "#";  // feed links: only http(s), never javascript:
  const DAYN = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];
  const todayN = DAYN.indexOf(new Date().toLocaleDateString("en-US", {weekday: "long", ...TZ}));
  const KINDS = {any: "All meetings", AA: "AA", NA: "NA"};
  const DAYS = {any: "Any day", today: "Today", tom: "Tomorrow", ...Object.fromEntries([1, 2, 3, 4, 5, 6, 0].map(d => [String(d), DAYN[d].slice(0, 3)]))};
  const TIMES = {any: "Any time", am: "Morning", pm: "Afternoon", eve: "Evening"};
  const HOW = {any: "Either", inperson: "In person", online: "Online"};
  const FOR = {open: "Open to anyone", newcomer: "Newcomers", wheelchair: "Wheelchair access", women: "Women", men: "Men",
    lgbtq: "LGBTQ+", spanish: "Spanish", "young people": "Young people", saved: "Saved on this phone"};
  const NEEDS = {any: "Everything", recovery: "Recovery", "mental health": "Mental health", "physical health": "Physical health",
    classes: "Classes", lgbtq: "LGBTQ+", veterans: "Veterans", family: "Family and friends", gambling: "Gambling"};
  const S = {kind: "any", day: "any", time: "any", how: "any", for: new Set(), town: "", q: "", near: false, shown: 30, gtag: "any", gnear: false};
  let data = null, M = [], G = [], started = false;
  const alive = x => !x.valid_until || new Date(x.valid_until) > Date.now();
  const hr = m => +m.time.slice(0, 2);
  const t12 = hm => { const [h, mi] = hm.split(":").map(Number); return `${(h % 12) || 12}:${String(mi).padStart(2, "0")} ${h < 12 ? "AM" : "PM"}`; };
  const rel = m => (m.day - todayN + 7) % 7;
  const dist = x => where.me && x.lat != null ? miles(where.me, [x.lat, x.lon]) : null;
  // today's meetings get a "can you make it" chip; the end is the listed end, else 60 minutes after the start
  function todayChip(m) {
    if (m.day !== todayN || !m.time) return "";
    const ymd = ymdTZ(new Date()), s = atTZ(ymd, m.time), e = m.end ? atTZ(ymd, m.end) : new Date(+s + 36e5);
    return chip(status(+s, +(e < s ? new Date(+e + 864e5) : e), m.lat, m.lon, m.online && !m.inperson));
  }
  // meetings that already ended today sort to the bottom under "Earlier today", not to the top of the list
  function over(m) {
    if (m.day !== todayN || !m.time) return false;
    const ymd = ymdTZ(new Date()), s = atTZ(ymd, m.time), e = m.end ? atTZ(ymd, m.end) : new Date(+s + 36e5);
    return Date.now() > +(e < s ? new Date(+e + 864e5) : e);
  }
  const order = m => rel(m) + (over(m) ? 7 : 0);
  function ok(m, s) {
    if (s.kind !== "any" && m.kind !== s.kind) return false;
    if (s.day === "today" ? m.day !== todayN : s.day === "tom" ? m.day !== (todayN + 1) % 7 : s.day !== "any" && m.day !== +s.day) return false;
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
    const n = count(g === "for" ? {...S, for: new Set([...S.for, k])} : {...S, [g]: k});
    return `<button class="pill" type="button" data-g="${g}" data-k="${esc(k)}" aria-pressed="${on}"${!n && !on ? " disabled" : ""}>${esc(l)} <span class="n">${n}</span></button>`; }).join(""); };
  function hash() {
    const p = new URLSearchParams();
    for (const g of ["kind", "day", "time", "how"]) if (S[g] !== "any") p.set(g, S[g]);
    if (S.for.size) p.set("for", [...S.for].join(","));
    if (S.town) p.set("town", S.town); if (S.q) p.set("q", S.q); if (S.gtag !== "any") p.set("g", S.gtag);
    return p.toString();
  }
  function load(q) {
    if (!q) return; const p = new URLSearchParams(q);
    for (const g of ["kind", "day", "time", "how"]) if (p.get(g)) S[g] = p.get(g);
    S.for = new Set((p.get("for") || "").split(",").filter(Boolean)); S.town = p.get("town") || ""; S.q = p.get("q") || ""; S.gtag = p.get("g") || "any";
  }
  function card(m) {
    const d = dist(m), where_ = [m.place, (m.address || "").replace(/, USA$/, "")].filter(Boolean).join(", ") || (m.online ? "Online: the listing has the link" : m.town);
    return `<article class="ev meet"><div><span class="kind">${esc(m.kind)}</span><span class="t">${esc(DAYN[m.day].slice(0, 3))} ${esc(t12(m.time))}</span>
      <div><b><a href="${esc(href(m.url))}" target="_blank" rel="noopener">${esc(m.name)}</a></b></div>
      <div class="meta">${esc(where_)}${d != null && m.inperson ? ` · ${d.toFixed(1)} mi` : ""}</div>${todayChip(m)}${m.inperson && m.lat != null ? `<div class="acts">${gmaps(m.lat, m.lon)}</div>` : ""}
      <div>${m.inperson ? '<span class="tag">In person</span>' : ""}${m.online ? '<span class="tag">Online</span>' : ""}${m.tags.filter(t => FOR[t]).map(t => `<span class="tag">${esc(FOR[t])}</span>`).join("")}</div></div>
      <button class="save" type="button" data-id="${esc(m.id)}" aria-pressed="${saved.has(m.id)}" aria-label="Save ${esc(m.name)}, ${esc(DAYN[m.day])} ${esc(t12(m.time))}"><span aria-hidden="true">${saved.has(m.id) ? "✓ " : ""}</span>Save</button></article>`;
  }
  // next time a scheduled group meets (within 7 days), with its chip when it is today
  function nextOf(g) {
    let best = null;
    for (const r of g.schedule || []) {
      if (r.rule !== "weekly") continue;
      const add = (r.day - todayN + 7) % 7, ymd = ymdTZ(new Date(Date.now() + add * 864e5));
      let s = atTZ(ymd, r.start), e = r.end ? atTZ(ymd, r.end) : new Date(+s + 36e5);
      if (add === 0 && Date.now() > +e) { const y2 = ymdTZ(new Date(Date.now() + 7 * 864e5)); s = atTZ(y2, r.start); e = r.end ? atTZ(y2, r.end) : new Date(+s + 36e5); }
      if (!best || s < best.s) best = {s, e, r};
    }
    return best;
  }
  function gcard(g) {
    const d = dist(g), n = nextOf(g), isToday = n && ymdTZ(n.s) === ymdTZ(new Date());
    const when = n ? `${isToday ? "Today" : n.s.toLocaleDateString("en-US", {weekday: "long", ...TZ})} ${hm12(n.s)}${n.r.label ? " · " + n.r.label : ""}` : "";
    const dir = g.address ? gmaps(g.lat, g.lon, g.address) : "";
    const tel = g.phone ? `<a href="tel:${esc(g.phone.replace(/[^0-9+]/g, ""))}">Call ${esc(g.phone)}</a>` : "";
    return `<div class="ev"><b><a href="${esc(href(g.url))}" target="_blank" rel="noopener">${esc(g.name)}</a></b>
      ${when ? `<div class="t">${esc(when)}</div>` : ""}${isToday ? chip(status(+n.s, +n.e, g.lat, g.lon, n.r.online)) : ""}
      <div class="meta">${esc(g.what)}</div>
      <div class="src">${esc([g.address || g.town, d != null ? d.toFixed(1) + " mi" : "", g.cost].filter(Boolean).join(" · "))}${g.confirm ? " · Call to confirm times" : ""}</div>
      ${tel || dir ? `<div class="acts">${tel}${dir}</div>` : ""}</div>`;
  }
  // free classes this week, from the events list: free items that read like a class
  const CLASSY = /class|workshop|yoga|tai chi|fitness|exercise|zumba|computer|tech help|esl|english|ged|cooking|knit|craft|art for|dance lesson|meditation|wellness/i;
  function classes() {
    const xs = ev.filter(x => x.free && CLASSY.test(x.title)).sort((a, b) => (dist(a) ?? 0) - (dist(b) ?? 0) || new Date(a.when) - new Date(b.when));
    $("s-classes").innerHTML = xs.slice(0, 20).map(x => { const s = new Date(x.when), e = x.end ? new Date(x.end) : new Date(+s + 36e5), d = dist(x);
      return `<div class="ev"><b><a href="${esc(href(x.url))}" target="_blank" rel="noopener">${esc(x.title)}</a></b><div class="t">${esc(dayLong(s))}, ${esc(hm12(s))}</div>
        ${ymdTZ(s) === ymdTZ(new Date()) ? chip(status(+s, +e, x.lat, x.lon, false)) : ""}<div class="meta">${esc(x.place)}${d != null ? ` · ${d.toFixed(1)} mi` : ""}</div></div>`; }).join("")
      || `<p class="lede">No free classes listed this week yet. Library programs show up every Wednesday.</p>`;
  }
  function render() {
    pillRow("s-kind", KINDS, "kind"); pillRow("s-day", DAYS, "day"); pillRow("s-time", TIMES, "time"); pillRow("s-how", HOW, "how"); pillRow("s-for", FOR, "for");
    const towns = {}; for (const m of M) if (m.town && ok(m, {...S, town: ""})) towns[m.town] = (towns[m.town] || 0) + 1;
    $("s-town").innerHTML = `<option value="">All towns</option>` + Object.entries(towns).sort((a, b) => b[1] - a[1])
      .map(([t, n]) => `<option value="${esc(t)}"${t === S.town ? " selected" : ""}>${esc(t)} (${n})</option>`).join("");
    $("s-near").setAttribute("aria-pressed", S.near); $("s-near").disabled = !where.me;
    $("s-near").title = where.me ? "" : "Pick a town or use your location at the top first";
    const xs = M.filter(m => ok(m, S));
    xs.sort(S.near && where.me ? (a, b) => (a.lat == null || !a.inperson) - (b.lat == null || !b.inperson) || dist(a) - dist(b)
                               : (a, b) => order(a) - order(b) || a.time.localeCompare(b.time));
    $("s-count").innerHTML = `<b>${xs.length}</b> meeting${xs.length === 1 ? "" : "s"}`;
    let html = "", last = -1;
    for (const m of xs.slice(0, S.shown)) {
      const o = order(m);
      if (!(S.near && where.me) && o !== last) { last = o; html += `<h4 class="group">${o === 7 ? "Earlier today (ended), " : o === 0 ? "Today, " : o === 1 ? "Tomorrow, " : ""}${DAYN[m.day]}</h4>`; }
      html += card(m);
    }
    if (!xs.length) html = `<p class="lede">No meeting matches all of these. Tap Clear, or undo one choice.</p>`;
    if (xs.length > S.shown) html += `<button class="more" type="button" id="s-more">Show ${Math.min(30, xs.length - S.shown)} more</button>`;
    $("slist").innerHTML = html;
    $("s-now").innerHTML = G.filter(g => g.sec === "now").map(g => `<div class="ev"><b><a href="${esc(href(g.url))}" target="_blank" rel="noopener">${esc(g.name)}</a></b>
      <span class="call">${g.phone ? `<a href="tel:${esc(g.phone.replace(/[^0-9+]/g, ""))}">${esc(g.contact)}</a>` : esc(g.contact || "")}</span><div class="meta">${esc(g.what)}</div></div>`).join("");
    const rest = G.filter(g => g.sec !== "now");
    $("s-gtag").innerHTML = Object.entries(NEEDS).map(([k, l]) => { const n = k === "any" ? rest.length : rest.filter(g => g.tags.includes(k)).length;
      return n ? `<button class="pill" type="button" data-k="${esc(k)}" aria-pressed="${S.gtag === k}">${esc(l)} <span class="n">${n}</span></button>` : ""; }).join("");
    $("g-near").setAttribute("aria-pressed", S.gnear); $("g-near").disabled = !where.me;
    let gs = rest.filter(g => S.gtag === "any" || g.tags.includes(S.gtag));
    if (S.gnear && where.me) gs = gs.sort((a, b) => (dist(a) ?? 1e9) - (dist(b) ?? 1e9));
    else gs = gs.sort((a, b) => (nextOf(a)?.s ?? 9e15) - (nextOf(b)?.s ?? 9e15));
    $("sgroups").innerHTML = gs.map(gcard).join("");
    classes();
    if (PART === "support") { const q = hash(); history.replaceState(null, "", q ? "#" + q : location.pathname); }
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
      if (b.id === "s-near") { S.near = !S.near; render(); return; }
      if (b.id === "g-near") { S.gnear = !S.gnear; render(); return; }
    });
    $("sq").addEventListener("input", () => { S.q = $("sq").value.trim().toLowerCase(); S.shown = 30; render(); });
    $("s-town").addEventListener("change", () => { S.town = $("s-town").value; S.shown = 30; render(); });
    $("s-clear").addEventListener("click", () => { Object.assign(S, {kind: "any", day: "any", time: "any", how: "any", town: "", q: "", near: false, shown: 30}); S.for.clear(); $("sq").value = ""; render(); });
    $("s-see").addEventListener("click", () => { $("slist").scrollIntoView({behavior: reduce ? "auto" : "smooth"}); $("slist").focus({preventScroll: true}); });
    where.on(() => { if (data) { if (where.me) { S.near = true; S.gnear = true; } render(); } });
    setInterval(() => { if (data && !document.hidden) render(); }, 60000);   // chips follow the clock
  }
  async function open() {
    if (started) return; started = true; wire();
    try {
      const r = await fetch(BASE + "support.json", {cache: "no-store"}); if (!r.ok) throw new Error("HTTP " + r.status);
      data = await r.json(); M = (data.meetings || []).filter(alive); G = (data.groups || []).filter(alive);
      if (where.me) { S.near = true; S.gnear = true; }
      $("s-load").textContent = `${M.length} meetings this week. Updated ${new Date(data.built).toLocaleDateString("en-US", {month: "long", day: "numeric", ...TZ})}.`;
      $("s-ui").hidden = false; $("sq").value = S.q; render();
    } catch (err) {
      $("s-load").textContent = "The meeting list did not load. Check your connection and reload, or use nenyaa.org/meetings.";
      started = false;
    }
  }
  return {open, hash, load};
})();
if (PART === "support") { support.load(decodeURIComponent(location.hash.slice(1))); support.open(); }
