"""patch_live.py - one-off (2026-11-28, T1094 go-live): map, Near me, real calendar links, distance sort in city.tpl.html."""
from pathlib import Path

p = Path(__file__).with_name("city.tpl.html")
s = p.read_text(encoding="utf-8")
if 'id="mapbox"' in s:
    raise SystemExit("already patched")


def rep(old, new):
    global s
    assert old in s, old[:70]
    s = s.replace(old, new, 1)


rep('''<details class="mapbox"><summary>Show the map</summary>
  <div class="tools"><button type="button" id="near">Near me</button></div>
  <div class="map" role="img" aria-label="Map placeholder">The map of these places goes here on the live page.</div>''',
    '''<details class="mapbox" id="mapbox"><summary>Show the map</summary>
  <div class="map" id="map" role="region" aria-label="Map of the events in the list">The map shows on the live page.</div>''')
rep('''<div class="pills three" id="sortby">''', '''<div class="tools"><button type="button" id="near">Near me</button><span id="gpsmsg" class="hint" aria-live="polite"></span></div>
  <div class="pills three" id="sortby">''')
rep('''    <button class="pill" data-g="area" aria-pressed="false">Part of town</button>''',
    '''    <button class="pill" data-g="area" aria-pressed="false">Part of town</button>
    <button class="pill" data-g="dist" aria-pressed="false" hidden>Distance</button>''')
rep('<div class="calbtns"><span class="calbtn">Apple</span><span class="calbtn">Google</span><button class="calbtn" id="copy" type="button">Copy the link</button></div>',
    '<div class="calbtns"><a class="calbtn" id="apple" href="#">Apple</a><a class="calbtn" id="google" href="#" target="_blank" rel="noopener">Google</a><button class="calbtn" id="copy" type="button">Copy the link</button></div>')
rep('.map { margin-top: 14px; height: 200px;', '.map.live { display: block; padding: 0; height: 320px; }\n.map { margin-top: 14px; height: 200px;')

# Preview note only when there is one; distance in sorting and cards; map + GPS + calendar links.
rep('$("pvnote").textContent = T.preview;', '$("pvnote").textContent = T.preview || ""; $("pvnote").hidden = !T.preview;')
rep('''  area: `One heading per part of town, like ${T.areaEg}.`}''',
    '''  area: `One heading per part of town, like ${T.areaEg}.`, dist: "Closest first, from where your phone is now."}''')
rep('''  const key = {cat: x => x.cat, day: x => dayLong(new Date(x.when)), area: x => x.area || "Other places"}[st.group];''',
    '''  const band = d => d == null ? "Distance unknown" : d < 3 ? "Under 3 miles" : d < 5 ? "3 to 5 miles" : d < 10 ? "5 to 10 miles" : "10 miles or more";
  const key = {cat: x => x.cat, day: x => dayLong(new Date(x.when)), area: x => x.area || "Other places", dist: x => band(away(x))}[st.group];
  if (st.group === "dist") xs.sort((a, b) => (away(a) ?? 1e9) - (away(b) ?? 1e9));''')
rep('''  let ks = [...g.keys()]; if (st.group === "cat")''', '''  drawMap(xs);
  let ks = [...g.keys()]; if (st.group === "cat")''')
rep('''  <div><span class="when">${esc(dow(d))} ${esc(tm(d))}</span> <span class="meta">${esc(x.place)}${x.area ? ", " + esc(x.area) : ""}</span></div>''',
    '''  <div><span class="when">${esc(dow(d))} ${esc(tm(d))}</span> <span class="meta">${esc(x.place)}${x.area ? ", " + esc(x.area) : ""}${away(x) != null ? `, ${away(x).toFixed(1)} mi` : ""}</span></div>''')
rep('''$("near").addEventListener("click", x => { x.target.textContent = "Near me works on the live page"; });''',
    '''// Near me: the phone's position stays in this page (never sent anywhere); sorts the list and places by distance.
st.me = null;
const away = x => st.me && x.lat != null ? miles(st.me, [x.lat, x.lon]) : null;
function miles(a, b) { const r = v => v * Math.PI / 180, dLa = r(b[0] - a[0]), dLo = r(b[1] - a[1]);
  const h = Math.sin(dLa / 2) ** 2 + Math.cos(r(a[0])) * Math.cos(r(b[0])) * Math.sin(dLo / 2) ** 2; return 3958.8 * 2 * Math.asin(Math.sqrt(h)); }
$("near").addEventListener("click", () => {
  const m = $("gpsmsg");
  if (!navigator.geolocation) { m.textContent = "This phone can't share its location here."; return; }
  m.textContent = "Finding you…";
  navigator.geolocation.getCurrentPosition(pos => {
    st.me = [pos.coords.latitude, pos.coords.longitude]; st.group = "dist";
    document.querySelector('#sortby [data-g="dist"]').hidden = false; m.textContent = "Sorted by distance from you.";
    list(); if (typeof eat === "function") eat();
  }, () => { m.textContent = "Location is off. Sort by Part of town instead."; }, {timeout: 15000, maximumAge: 600000});
});
// Map: drawn only when "Show the map" is open and Leaflet loaded (live page); pins follow the filters.
let map = null, layer = null;
function drawMap(xs) {
  if (!window.L || !$("mapbox").open) return;
  if (!map) { const el = $("map"); el.textContent = ""; el.className = "map live";
    map = L.map(el, {scrollWheelZoom: false}).setView(T.center, 11);
    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {maxZoom: 18, attribution: "&copy; OpenStreetMap contributors"}).addTo(map);
    layer = L.layerGroup().addTo(map); }
  layer.clearLayers(); const pts = [];
  for (const x of xs) if (x.lat != null) { pts.push([x.lat, x.lon]); const d = new Date(x.when);
    L.circleMarker([x.lat, x.lon], {radius: 8, color: "#fff", weight: 2, fillColor: T.colors[x.cat] || "#ccc", fillOpacity: 1}).addTo(layer)
      .bindPopup(`<b>${esc(x.title)}</b><br>${esc(dayLong(d))}, ${esc(tm(d))}<br>${esc(x.place)}<br><a href="${esc(x.url)}" target="_blank" rel="noopener">Details</a>`); }
  if (st.me) { pts.push(st.me); L.circleMarker(st.me, {radius: 9, color: "#fff", weight: 3, fillColor: "#1971C2", fillOpacity: 1}).addTo(layer).bindPopup("You are here"); }
  if (pts.length) map.fitBounds(pts, {padding: [30, 30], maxZoom: 13});
  setTimeout(() => map.invalidateSize(), 50);
}
$("mapbox").addEventListener("toggle", () => list());
// Calendar: webcal = subscribe (updates by itself), not a one-time import.
$("apple").href = T.ics.replace(/^https:/, "webcal:");
$("google").href = "https://calendar.google.com/calendar/r?cid=" + encodeURIComponent(T.ics.replace(/^https:/, "webcal:"));''')
# places: distance too when known
rep('''    <div class="meta">${esc(food[0].toUpperCase() + food.slice(1))}, ${esc(q.a)}</div>''',
    '''    <div class="meta">${esc(food[0].toUpperCase() + food.slice(1))}, ${esc(q.a)}${away(q) != null ? `, ${away(q).toFixed(1)} mi` : ""}</div>''')
rep('''  const xs = PL.filter(q => ematch(q));''', '''  const xs = PL.filter(q => ematch(q));
  if (st.me) xs.sort((a, b) => away(a) - away(b));''')
p.write_text(s, encoding="utf-8")
print("patched")
