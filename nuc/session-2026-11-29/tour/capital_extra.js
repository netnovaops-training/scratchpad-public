// ---------- 2026-11-29 step 2: one page per part ----------
// Each part has its own page (/capital/, /capital/support/ ...), built from this one file with <body data-part>.
// The top menu is plain links with aria-current="page" (navigation, not tabs, now that each part is a page).
// Step 1 used ARIA tabs on one page; old links like /capital/#support or #eat are sent to the new page.
const PART = document.body.dataset.part || "week";
const BASE = new URL(T.ics).pathname.replace(/[^/]+$/, "");
const PARTS = [["week", "This week", ""], ["always", "Always on", "always/"], ["places", "Places to go", "places/"],
  ["support", "Support", "support/"], ["help", "Food and help", "help/"], ["forms", "Forms", "forms/"], ["cal", "Calendar", "cal/"]].filter(([k]) => hasWeek || k !== "cal");
$("mtabs").innerHTML = "<ul>" + PARTS.map(([k, l, path], i) => `<li><a class="mtab" href="${BASE}${path}"${k === PART ? ' aria-current="page"' : ""}>` +
  `<span class="no" aria-hidden="true">${i + 1}</span>${l}</a></li>`).join("") + "</ul>";
(() => {
  const h = decodeURIComponent(location.hash.slice(1)), k = h.split("/")[0];
  const to = {always: "always/", places: "places/", eat: "places/", support: "support/", help: "help/", forms: "forms/", cal: "cal/", calsec: "cal/"}[k];
  if (PART === "week" && to) location.replace(BASE + to + (k === "support" && h.includes("/") ? "#" + h.slice(8) : ""));
})();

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

// ---------- 2026-11-29 step 4 (T1106): help with food, bills and housing ----------
// Data: help.json (help_build.py): hand-checked pantries, county DSS, housing offices, HEAP and online help.
// Hours are weekly rules; open / closing soon / closed is worked out here from the clock and the visitor's travel
// time (same estimate as the meeting chips). Nothing about the visitor is sent anywhere.
const helpPage = (() => {
  const DAYN = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];
  const NEED = {any: "Everything", food: "Food", snap: "SNAP (food stamps)", cash: "Cash help", heat: "Heat and utilities", housing: "Housing", health: "Health insurance"};
  const KIND = {any: "All places", food: "Food pantries", office: "County social services", housing: "Housing offices"};
  const S = {need: "any", kind: "any", open: false, near: false};
  let I = [], started = false;
  const href = u => /^https?:\/\//i.test(u || "") ? u : "#";
  const tel = p => p ? `<a href="tel:${esc(p.replace(/[^0-9+]/g, ""))}">Call ${esc(p)}</a>` : "";
  const dist = x => where.me && x.lat != null ? miles(where.me, [x.lat, x.lon]) : null;
  const dayN = () => DAYN.indexOf(new Date().toLocaleDateString("en-US", {weekday: "long", ...TZ}));
  // today's opening ranges as Date pairs
  function today(x) {
    const d = dayN(), ymd = ymdTZ(new Date());
    return (x.hours || []).filter(h => h.days.includes(d)).map(h => ({o: atTZ(ymd, h.open), c: atTZ(ymd, h.close), note: h.note || ""}));
  }
  function nextOpen(x) {
    for (let add = 1; add <= 7; add++) {
      const d = (dayN() + add) % 7, h = (x.hours || []).find(h => h.days.includes(d));
      if (h) return `${add === 1 ? "tomorrow" : DAYN[d]} ${t12(h.open)}`;
    }
    return "";
  }
  const t12 = hm => { const [h, m] = hm.split(":").map(Number); return `${(h % 12) || 12}:${String(m).padStart(2, "0")} ${h < 12 ? "AM" : "PM"}`; };
  // -> {c, t} chip: green open / opens later and you can make it, yellow you'd arrive in the last 30 minutes, red closed or too late
  function hoursChip(x) {
    if (!x.hours) return null;
    const rs = today(x), now = Date.now(), tm = travelMin(x.lat, x.lon, false), arrive = now + (tm || 0) * 6e4;
    const by = tm != null ? ` · you'd get there ${hm12(arrive)}` : "";
    for (const r of rs) {
      if (now > +r.c) continue;
      if (arrive >= +r.c) return {c: "r", t: `✕ Closes ${hm12(r.c)}, before you'd get there`};
      if (arrive < +r.o) return {c: "g", t: `✓ Opens ${hm12(r.o)}${r.note ? " (" + r.note + ")" : ""}${tm != null ? ` · leave by ${hm12(+r.o - tm * 6e4)}` : ""}`};
      if (+r.c - arrive < 30 * 6e4) return {c: "y", t: `! Closes ${hm12(r.c)}${by}`};
      return {c: "g", t: `✓ Open until ${hm12(r.c)}${r.note ? " (" + r.note + ")" : ""}${by}`};
    }
    const n = nextOpen(x);
    return {c: "r", t: `✕ Closed now${n ? " · opens " + n : ""}`};
  }
  const openNow = x => { const c = hoursChip(x); return !!c && c.c !== "r"; };
  function hoursText(x) {
    if (!x.hours) return x.confirm ? "Call for hours" : "";
    return x.hours.map(h => `${h.days.map(d => DAYN[d].slice(0, 3)).join(", ")} ${t12(h.open)}–${t12(h.close)}${h.note ? " (" + h.note + ")" : ""}`).join(" · ");
  }
  function card(x) {
    const d = dist(x), ch = hoursChip(x);
    const acts = [tel(x.phone), x.address ? gmaps(x.lat, x.lon, x.address) : ""].filter(Boolean).join("");
    return `<div class="ev"><b><a href="${esc(href(x.url))}" target="_blank" rel="noopener">${esc(x.name)}</a></b>
      ${ch ? chip(ch) : ""}<div class="meta">${esc(x.what)}</div>
      <div class="src">${esc([x.address || x.town, d != null ? d.toFixed(1) + " mi" : "", hoursText(x)].filter(Boolean).join(" · "))}${x.confirm ? " · Call to confirm" : ""}</div>
      ${acts ? `<div class="acts">${acts}</div>` : ""}</div>`;
  }
  function ok(x, s) {
    if (s.need !== "any" && !(x.needs || []).includes(s.need)) return false;
    if (s.kind !== "any" && x.sec !== s.kind) return false;
    if (s.open && !openNow(x)) return false;
    return true;
  }
  function render() {
    const places = I.filter(x => ["food", "office", "housing"].includes(x.sec));
    const row = (id, opts, g) => { $(id).innerHTML = Object.entries(opts).map(([k, l]) => {
      const n = places.filter(x => ok(x, {...S, [g]: k})).length, on = S[g] === k;
      return `<button class="pill" type="button" data-g="${g}" data-k="${esc(k)}" aria-pressed="${on}"${!n && !on ? " disabled" : ""}>${esc(l)} <span class="n">${n}</span></button>`; }).join(""); };
    row("h-need", NEED, "need"); row("h-kind", KIND, "kind");
    $("h-open").setAttribute("aria-pressed", S.open); $("h-near").setAttribute("aria-pressed", S.near); $("h-near").disabled = !where.me;
    let xs = places.filter(x => ok(x, S));
    xs.sort(S.near && where.me ? (a, b) => (dist(a) ?? 1e9) - (dist(b) ?? 1e9) : (a, b) => openNow(b) - openNow(a) || a.name.localeCompare(b.name));
    $("h-count").innerHTML = `<b>${xs.length}</b> place${xs.length === 1 ? "" : "s"}`;
    $("hlist").innerHTML = xs.map(card).join("") || `<p class="lede">Nothing matches. Tap Clear, or call 211: they know what is open today.</p>`;
    $("h-now").innerHTML = I.filter(x => x.sec === "now").map(x => `<div class="ev"><b><a href="${esc(href(x.url))}" target="_blank" rel="noopener">${esc(x.name)}</a></b>
      <span class="call">${x.phone ? `<a href="tel:${esc(x.phone.replace(/[^0-9+]/g, ""))}">${esc(x.contact)}</a>` : esc(x.contact || "")}</span><div class="meta">${esc(x.what)}</div></div>`).join("");
    $("h-online").innerHTML = I.filter(x => x.sec === "online").map(x => `<div class="ev"><b><a href="${esc(href(x.url))}" target="_blank" rel="noopener">${esc(x.name)}</a></b>
      <div class="meta">${esc(x.what)}</div>${x.phone ? `<div class="acts">${tel(x.phone)}</div>` : ""}</div>`).join("");
  }
  async function open() {
    if (started) return; started = true;
    $("p-help").addEventListener("click", e => {
      const b = e.target.closest("button"); if (!b || b.disabled) return;
      if (b.dataset.g) { S[b.dataset.g] = S[b.dataset.g] === b.dataset.k ? "any" : b.dataset.k; render(); return; }
      if (b.id === "h-open") { S.open = !S.open; render(); return; }
      if (b.id === "h-near") { S.near = !S.near; render(); return; }
      if (b.id === "h-clear") { Object.assign(S, {need: "any", kind: "any", open: false, near: false}); render(); }
    });
    where.on(() => { if (I.length) { if (where.me) S.near = true; render(); } });
    setInterval(() => { if (I.length && !document.hidden) render(); }, 60000);
    try {
      const r = await fetch(BASE + "help.json", {cache: "no-store"}); if (!r.ok) throw new Error("HTTP " + r.status);
      const d = await r.json(); I = (d.items || []).filter(x => !x.valid_until || new Date(x.valid_until) > Date.now());
      if (where.me) S.near = true;
      $("h-load").textContent = `${I.filter(x => ["food", "office", "housing"].includes(x.sec)).length} places. Checked ${new Date(d.built).toLocaleDateString("en-US", {month: "long", day: "numeric", ...TZ})}.`;
      $("h-ui").hidden = false; render();
    } catch (err) {
      $("h-load").textContent = "The list did not load. Check your connection and reload, or call 211.";
      started = false;
    }
  }
  return {open};
})();
if (PART === "help") helpPage.open();

// ---------- 2026-11-29 step 5 (T1107): forms filled in the browser only ----------
// The list comes from forms.json. "Fill in here" appears only for entries with "local": true, set by forms_build.sh
// when a copy of the state PDF and its field list (forms_fields.js) are on this site (/forms/<id>.pdf + .fields.json). pdf-lib is self-hosted and pinned with SRI.
// Privacy: answers live only in this page's inputs; no fetch carries them, nothing is stored, Clear wipes them.
const formsPage = (() => {
  const ROOT = BASE.replace(/[^/]+\/$/, "");            // /capital/ -> / : forms are shared by every city
  const PDFLIB = {src: ROOT + "shared/pdf-lib.min.js", sri: "sha384-weMABwrltA6jWR8DDe9Jp5blk+tZQh7ugpCsF3JwSA53WZM9/14PjS5LAJNHNjAI"};
  const href = u => /^https?:\/\//i.test(u || "") ? u : "#";
  let F = [], cur = null, url = null;
  const loadLib = () => window.PDFLib ? Promise.resolve() : new Promise((ok, no) => {
    const s = document.createElement("script"); s.src = PDFLIB.src; s.integrity = PDFLIB.sri; s.crossOrigin = "anonymous";
    s.onload = ok; s.onerror = () => no(new Error("pdf-lib did not load")); document.head.append(s); });
  function list() {
    $("f-list").innerHTML = F.map(f => `<div class="ev"><b>${esc(f.title)}</b> <span class="tag">${esc(f.code)}</span>
      <div class="meta">${esc(f.what)}</div>
      <div class="acts">${f.local && f.fillable ? `<button class="calbtn" type="button" data-fill="${esc(f.id)}">Fill in here</button>`
        : f.local ? `<a class="calbtn" href="${esc(ROOT)}forms/${esc(f.id)}.pdf" target="_blank" rel="noopener">Print a blank copy</a>` : `<span class="src">Fill-in copy coming soon</span>`}
      <a href="${esc(href(f.online))}" target="_blank" rel="noopener">Apply online</a>
      <a href="${esc(href(f.official))}" target="_blank" rel="noopener">Official PDF</a>
      ${f.guide && f.guide !== f.online ? `<a href="${esc(href(f.guide))}" target="_blank" rel="noopener">How to fill it in</a>` : ""}
      <a href="${esc(BASE)}help/">Where to hand it in</a></div></div>`).join("");
  }
  function field(x, i) {
    const id = `ff${i}`, lab = esc(x.label || x.name);
    if (x.type === "check") return `<label class="keep" for="${id}"><input type="checkbox" id="${id}" data-n="${esc(x.name)}"> ${lab}</label>`;
    if (x.type === "radio") return `<fieldset><legend>${lab}</legend>${x.options.map((o, j) =>
      `<label class="keep"><input type="radio" name="${id}" value="${esc(o)}" data-n="${esc(x.name)}"> ${esc(o)}</label>`).join("")}</fieldset>`;
    if (x.type === "select") return `<label for="${id}">${lab}</label><select id="${id}" data-n="${esc(x.name)}"><option value=""></option>${x.options.map(o => `<option>${esc(o)}</option>`).join("")}</select>`;
    const ml = x.max ? ` maxlength="${x.max}"` : "";
    return x.multi ? `<label for="${id}">${lab}</label><textarea class="sq" id="${id}" rows="3" autocomplete="off" data-n="${esc(x.name)}"${ml}></textarea>`
                   : `<label for="${id}">${lab}</label><input class="sq" id="${id}" autocomplete="off" spellcheck="false" data-n="${esc(x.name)}"${ml}>`;
  }
  async function fill(id) {
    cur = F.find(f => f.id === id); if (!cur) return;
    const r = await fetch(ROOT + `forms/${id}.fields.json`, {cache: "no-store"}); const meta = await r.json();
    $("f-title").textContent = `${cur.title} (${cur.code})`;
    $("f-note").textContent = meta.fields.length ? `${meta.fields.length} boxes on ${meta.pages} pages. Leave any box empty that you'd rather write by hand.` : "This form has no boxes to type in. Make my PDF gives you the blank form to print.";
    const byPage = {}; meta.fields.forEach((x, i) => (byPage[x.page || 0] ||= []).push(field(x, i)));
    $("f-fields").innerHTML = Object.entries(byPage).map(([p, xs], k) => `<details class="fpage"${k === 0 ? " open" : ""}><summary>Page ${p || "?"} (${xs.length})</summary><div class="fgrid">${xs.join("")}</div></details>`).join("");
    $("f-list").hidden = true; $("f-fill").hidden = false; $("f-out").textContent = ""; $("f-title").focus();
  }
  function clear() {
    for (const el of $("f-fields").querySelectorAll("input, textarea, select")) { if (el.type === "checkbox" || el.type === "radio") el.checked = false; else el.value = ""; }
    if (url) { URL.revokeObjectURL(url); url = null; }
    $("f-out").textContent = "Your answers are cleared.";
  }
  async function make() {
    $("f-out").textContent = "Making your PDF…";
    try {
      await loadLib();
      const bytes = await (await fetch(ROOT + `forms/${cur.id}.pdf`)).arrayBuffer();
      const doc = await PDFLib.PDFDocument.load(bytes, {ignoreEncryption: true});
      let form = null; try { form = doc.getForm(); } catch { /* no form: blank copy */ }
      if (form) for (const el of $("f-fields").querySelectorAll("[data-n]")) {
        const f = form.getFieldMaybe ? form.getFieldMaybe(el.dataset.n) : form.getField(el.dataset.n);
        if (!f) continue;
        if (el.type === "checkbox") { el.checked ? f.check() : f.uncheck(); }
        else if (el.type === "radio") { if (el.checked) f.select(el.value); }
        else if (el.tagName === "SELECT") { if (el.value) f.select(el.value); }
        else if (el.value) f.setText(el.value);
      }
      const out = await doc.save({updateFieldAppearances: true});
      if (url) URL.revokeObjectURL(url);
      url = URL.createObjectURL(new Blob([out], {type: "application/pdf"}));
      $("f-out").innerHTML = `Ready. <a href="${url}" target="_blank" rel="noopener">Open it to print</a> · <a href="${url}" download="${esc(cur.code)}-filled.pdf">Save it</a>. It exists only on this phone.`;
    } catch (e) {
      $("f-out").textContent = "The PDF could not be made on this phone. Use Official PDF to print it blank, or Apply online.";
    }
  }
  async function open() {
    $("p-forms").addEventListener("click", e => {
      const b = e.target.closest("button"); if (!b) return;
      if (b.dataset.fill) fill(b.dataset.fill);
      else if (b.id === "f-make") make();
      else if (b.id === "f-clear") clear();
      else if (b.id === "f-back") { clear(); $("f-fill").hidden = true; $("f-list").hidden = false; $("f-out").textContent = ""; }
    });
    addEventListener("pagehide", () => { if (url) URL.revokeObjectURL(url); });
    try {
      F = (await (await fetch(BASE + "forms.json", {cache: "no-store"})).json()).filter(f => !f.verify_by || new Date(f.verify_by) > Date.now());
    } catch { F = []; }
    list();
  }
  return {open};
})();
if (PART === "forms") formsPage.open();

// ---------- the race (hero) ----------
// Horses and jockeys run toward the wire while the ground scrolls under them; dust blows back from the hooves.
// The finish pole comes by every ~14 s: the field bunches up and the tote pool ticks faster as it nears.
// Reduced motion: one still frame. Off screen or in a hidden browser tab: the loop stops.
(() => {
  if (PART !== "week" || !$("race")) return;   // the race runs on the home page only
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
