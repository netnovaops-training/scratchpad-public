"""patch_chill.py - one-off (2026-11-28): "Places to go" = Food and drink + Parks and chill in city.tpl.html."""
from pathlib import Path

p = Path(__file__).with_name("city.tpl.html")
s = p.read_text(encoding="utf-8")
if 'id="e-kind"' in s:
    raise SystemExit("already patched")


def rep(old, new):
    global s
    assert old in s, old[:70]
    s = s.replace(old, new, 1)


rep('<h2 id="eat">Places to eat</h2>', '<h2 id="eat">Places to go</h2>')
rep('<label for="eq" class="lede" style="display:block;margin-bottom:6px">Search restaurants and cafes</label>',
    '<fieldset style="margin-top:0"><legend>What kind of place</legend><div class="pills" id="e-kind"></div></fieldset>\n'
    '<label for="eq" class="lede" style="display:block;margin:14px 0 6px">Search by name, food or part of town</label>')
rep('<fieldset><legend>Scene</legend><div class="pills" id="e-scene"></div></fieldset>\n<fieldset><legend>Food</legend><div class="pills" id="e-food"></div></fieldset>\n<fieldset><legend>Price</legend>',
    '<fieldset class="foodonly"><legend>Scene</legend><div class="pills" id="e-scene"></div></fieldset>\n'
    '<fieldset class="foodonly"><legend>Food</legend><div class="pills" id="e-food"></div></fieldset>\n'
    '<fieldset class="chillonly" hidden><legend>Kind of spot</legend><div class="pills" id="e-chill"></div></fieldset>\n'
    '<fieldset class="foodonly"><legend>Price</legend>')
rep('<fieldset><legend>Show</legend><div class="pills" id="e-more"></div></fieldset>',
    '<fieldset class="foodonly"><legend>Show</legend><div class="pills" id="e-more"></div></fieldset>')
rep('<p class="src">Restaurant list from OpenStreetMap contributors (ODbL).</p>', '<p class="src">Places from OpenStreetMap contributors (ODbL).</p>')

rep("const PL = DATA.places || [];", '''const PL = DATA.places || [];
const FOODK = new Set(["restaurant", "cafe", "fast_food", "ice_cream"]);
const KIND = {food: ["Food and drink", q => FOODK.has(q.k)], chill: ["Parks and chill", q => !FOODK.has(q.k)]};
const CHILL = {any: ["Any spot", () => true], park: ["Parks", q => q.k === "park"], garden: ["Gardens", q => q.k === "garden"],
  nature: ["Nature", q => q.k === "nature_reserve"], view: ["Views", q => q.k === "viewpoint"], picnic: ["Picnic spots", q => q.k === "picnic_site"]};
const KNAME = {park: "Park", garden: "Garden", nature_reserve: "Nature area", viewpoint: "Viewpoint", picnic_site: "Picnic spot"};''')
rep('const es = {q: "", scene: "any", food: "any", price: new Set(), chains: false, shown: 10};',
    'const es = {kind: "food", q: "", scene: "any", food: "any", chill: "any", price: new Set(), chains: false, shown: 10};')
rep('''  return (!t || (q.n + " " + cuis(q) + " " + q.a).toLowerCase().replace(/_/g, " ").includes(t))''',
    '''  if (!KIND[es.kind][1](q)) return false;
  if (es.kind === "chill") return (!t || (q.n + " " + q.a).toLowerCase().includes(t)) && (skip === "chill" || CHILL[es.chill][1](q));
  return (!t || (q.n + " " + cuis(q) + " " + q.a).toLowerCase().replace(/_/g, " ").includes(t))''')
rep('''  const food = q.c.map(c => c.replace(/_/g, " ")).join(", ") || {cafe: "cafe", fast_food: "quick food", ice_cream: "ice cream"}[q.k] || "restaurant";''',
    '''  const food = KNAME[q.k] || q.c.map(c => c.replace(/_/g, " ")).join(", ") || {cafe: "cafe", fast_food: "quick food", ice_cream: "ice cream"}[q.k] || "restaurant";''')
rep('''    <div class="src">${q.p || q.r ? esc(stars.trim()) : "Price and rating: coming soon"}</div></div>`;''',
    '''    ${KNAME[q.k] ? "" : `<div class="src">${q.p || q.r ? esc(stars.trim()) : "Price and rating: coming soon"}</div>`}</div>`;''')
rep('''function eat() {
  const pool = row => PL.filter(q => ematch(q, row));''', '''function eat() {
  $("e-kind").innerHTML = Object.entries(KIND).map(([k, [l, f]]) => pill(k, l, es.kind === k, PL.filter(f).length)).join("");
  for (const f of document.querySelectorAll("#eat ~ .foodonly")) f.hidden = es.kind !== "food";
  for (const f of document.querySelectorAll("#eat ~ .chillonly")) f.hidden = es.kind !== "chill";
  const pool = row => PL.filter(q => ematch(q, row));
  $("e-chill").innerHTML = one(CHILL, "chill", es.chill);''')
# `one` is declared after its first use above: move the declaration up
rep('''  $("e-chill").innerHTML = one(CHILL, "chill", es.chill);''', '''  const one = (set, row, cur) => { const p0 = pool(row); return Object.entries(set).map(([k, v]) => pill(k, v[0], cur === k, p0.filter(v[v.length === 3 ? 2 : 1]).length)).join(""); };
  $("e-chill").innerHTML = one(CHILL, "chill", es.chill);''')
rep('''  const one = (set, row, cur) => { const p0 = pool(row); return Object.entries(set).map(([k, v]) => pill(k, v[0], cur === k, p0.filter(v[v.length === 3 ? 2 : 1]).length)).join(""); };
  $("e-scene").innerHTML''', '''  $("e-scene").innerHTML''')
rep('''  const n = (es.scene !== "any") + (es.food !== "any") + es.price.size + !!es.q.trim();
  $("ecount").innerHTML = n ? `<b>${xs.length}</b> places match` : `<b>${xs.length}</b> places${es.chains ? "" : " (no chains)"}`;''',
    '''  const n = es.kind === "chill" ? (es.chill !== "any") + !!es.q.trim() : (es.scene !== "any") + (es.food !== "any") + es.price.size + !!es.q.trim();
  const what = es.kind === "chill" ? "parks and spots" : "places to eat";
  $("ecount").innerHTML = n ? `<b>${xs.length}</b> ${what} match` : `<b>${xs.length}</b> ${what}${es.kind === "food" && !es.chains ? " (no chains)" : ""}`;''')
rep('''etap("e-scene", k => { es.scene = k; });''', '''etap("e-kind", k => { es.kind = k; });
etap("e-chill", k => { es.chill = k; });
etap("e-scene", k => { es.scene = k; });''')
rep('''$("eclear").addEventListener("click", () => { Object.assign(es, {q: "", scene: "any", food: "any", shown: 10});''',
    '''$("eclear").addEventListener("click", () => { Object.assign(es, {q: "", scene: "any", food: "any", chill: "any", shown: 10});''')
rep('''$("eat-lede").textContent = `${PL.length.toLocaleString()} restaurants, cafes and sweet shops around ${T.place}. Pick a scene or a kind of food.`;''',
    '''$("eat-lede").textContent = `Restaurants, cafes, parks and quiet spots around ${T.place}. Tap "Near me" above to see the closest first.`;''')
p.write_text(s, encoding="utf-8")
print("patched")
