"""patch_learn.py - one-off (2026-11-28, T1101): "Museums and learning" kind in Places to go.

Adds a third kind next to "Food and drink" and "Parks and chill": museums, galleries, zoos, aquariums, libraries,
colleges and schools from OpenStreetMap (osm_places.py now pulls them), with a "Free to visit" filter for places
OSM marks fee=no (field "f"). Parks and chill no longer swallows every non-food kind. Run beside city.tpl.html.
"""
from pathlib import Path

p = Path("city.tpl.html")
s = p.read_text(encoding="utf-8")


def rep(old: str, new: str) -> None:
    global s
    assert s.count(old) == 1, old[:80]
    s = s.replace(old, new)


rep('<fieldset class="chillonly" hidden><legend>Kind of spot</legend><div class="pills" id="e-chill"></div></fieldset>',
    '<fieldset class="chillonly" hidden><legend>Kind of spot</legend><div class="pills" id="e-chill"></div></fieldset>\n'
    '<fieldset class="learnonly" hidden><legend>Kind of place</legend><div class="pills" id="e-learn"></div></fieldset>')
rep('const KIND = {food: ["Food and drink", q => FOODK.has(q.k)], chill: ["Parks and chill", q => !FOODK.has(q.k)]};',
    'const LEARNK = new Set(["museum", "gallery", "zoo", "aquarium", "library", "college", "university", "school"]);\n'
    'const KIND = {food: ["Food and drink", q => FOODK.has(q.k)], chill: ["Parks and chill", q => !FOODK.has(q.k) && !LEARNK.has(q.k)],\n'
    '  learn: ["Museums and learning", q => LEARNK.has(q.k)]};\n'
    'const LEARN = {any: ["Any place", () => true], free: ["Free to visit", q => q.f], museum: ["Museums and galleries", q => q.k === "museum" || q.k === "gallery"],\n'
    '  zoo: ["Zoos and aquariums", q => q.k === "zoo" || q.k === "aquarium"], library: ["Libraries", q => q.k === "library"],\n'
    '  college: ["Colleges", q => q.k === "college" || q.k === "university"], school: ["Schools", q => q.k === "school"]};')
rep('const KNAME = {park: "Park", garden: "Garden", nature_reserve: "Nature area", viewpoint: "Viewpoint", picnic_site: "Picnic spot"};',
    'const KNAME = {park: "Park", garden: "Garden", nature_reserve: "Nature area", viewpoint: "Viewpoint", picnic_site: "Picnic spot",\n'
    '  museum: "Museum", gallery: "Gallery", zoo: "Zoo", aquarium: "Aquarium", library: "Library", college: "College", university: "College",\n'
    '  school: "School"};')
rep('const es = {kind: "food", q: "", scene: "any", food: "any", chill: "any", price: new Set(), chains: false, shown: 10};',
    'const es = {kind: "food", q: "", scene: "any", food: "any", chill: "any", learn: "any", price: new Set(), chains: false, shown: 10};')
rep('''  if (es.kind === "chill") return (!t || (q.n + " " + q.a).toLowerCase().includes(t)) && (skip === "chill" || CHILL[es.chill][1](q));''',
    '''  if (es.kind === "chill") return (!t || (q.n + " " + q.a).toLowerCase().includes(t)) && (skip === "chill" || CHILL[es.chill][1](q));
  if (es.kind === "learn") return (!t || (q.n + " " + q.a).toLowerCase().includes(t)) && (skip === "learn" || LEARN[es.learn][1](q));''')
rep('''${q.chain ? '<span class="flag">Chain</span>' : ""}
    <div><b>''', '''${q.chain ? '<span class="flag">Chain</span>' : ""}${q.f ? '<span class="flag">Free</span>' : ""}
    <div><b>''')
rep('''  for (const f of document.querySelectorAll("#eat ~ .chillonly")) f.hidden = es.kind !== "chill";''',
    '''  for (const f of document.querySelectorAll("#eat ~ .chillonly")) f.hidden = es.kind !== "chill";
  for (const f of document.querySelectorAll("#eat ~ .learnonly")) f.hidden = es.kind !== "learn";''')
rep('''  $("e-chill").innerHTML = one(CHILL, "chill", es.chill);''',
    '''  $("e-chill").innerHTML = one(CHILL, "chill", es.chill);
  $("e-learn").innerHTML = one(LEARN, "learn", es.learn);''')
rep('''  const n = es.kind === "chill" ? (es.chill !== "any") + !!es.q.trim() : (es.scene !== "any") + (es.food !== "any") + es.price.size + !!es.q.trim();
  const what = es.kind === "chill" ? "parks and spots" : "places to eat";''',
    '''  const n = es.kind === "chill" ? (es.chill !== "any") + !!es.q.trim() : es.kind === "learn" ? (es.learn !== "any") + !!es.q.trim()
    : (es.scene !== "any") + (es.food !== "any") + es.price.size + !!es.q.trim();
  const what = {chill: "parks and spots", learn: "museums and places to learn"}[es.kind] || "places to eat";''')
rep('''etap("e-chill", k => { es.chill = k; });''', '''etap("e-chill", k => { es.chill = k; });
etap("e-learn", k => { es.learn = k; });''')
rep('''Object.assign(es, {q: "", scene: "any", food: "any", chill: "any", shown: 10})''',
    '''Object.assign(es, {q: "", scene: "any", food: "any", chill: "any", learn: "any", shown: 10})''')
rep('''`Restaurants, cafes, parks and quiet spots around ${T.place}.''',
    '''`Restaurants, cafes, parks, museums and schools around ${T.place}.''')
p.write_text(s, encoding="utf-8")
print("patched", p)
