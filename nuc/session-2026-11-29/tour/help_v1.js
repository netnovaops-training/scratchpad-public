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
