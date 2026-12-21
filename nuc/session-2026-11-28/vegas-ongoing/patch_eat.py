"""patch_eat.py - one-off (2026-11-28): add Scenes (events filter) and "Places to eat" (OSM restaurants) to city.tpl.html."""
from pathlib import Path

p = Path(__file__).with_name("city.tpl.html")
s = p.read_text(encoding="utf-8")
if 'id="eat"' in s:
    raise SystemExit("already patched")


def rep(old, new):
    global s
    assert old in s, old[:70]
    s = s.replace(old, new, 1)


# --- HTML: Scene row in the events filters, and the Places to eat section before the calendar ---
rep('<fieldset><legend>Type of event</legend><div class="pills" id="f-cat"></div></fieldset>',
    '<fieldset><legend>Type of event</legend><div class="pills" id="f-cat"></div></fieldset>\n'
    '<fieldset><legend>Scene</legend><div class="pills" id="f-scene"></div></fieldset>')
rep('<h2 id="cal">Add to your calendar</h2>', '''<h2 id="eat">Places to eat</h2>
<p class="lede" id="eat-lede"></p>
<label for="eq" class="lede" style="display:block;margin-bottom:6px">Search restaurants and cafes</label>
<input id="eq" class="q" type="search" placeholder="Try: pho, tacos, breakfast" autocomplete="off">
<fieldset><legend>Scene</legend><div class="pills" id="e-scene"></div></fieldset>
<fieldset><legend>Food</legend><div class="pills" id="e-food"></div></fieldset>
<fieldset><legend>Price</legend><div class="pills three" id="e-price"></div><p class="hint">Prices and star ratings are being added a few places a day.</p></fieldset>
<fieldset><legend>Show</legend><div class="pills" id="e-more"></div></fieldset>
<div class="status"><span id="ecount" aria-live="polite"></span><span class="sbtns"><button type="button" id="esee">See them</button><button type="button" id="eclear">Clear</button></span></div>
<div id="elist" tabindex="-1"></div>
<p class="src">Restaurant list from OpenStreetMap contributors (ODbL).</p>

<h2 id="cal">Add to your calendar</h2>''')
rep('#q { width: 100%;', '#q, .q { width: 100%;')
rep('#q::placeholder { color: var(--dim); }', '#q::placeholder, .q::placeholder { color: var(--dim); }\n.price { font-weight: 700; color: var(--hot); letter-spacing: .05em; }\n.price .off { opacity: .35; }')

# --- JS: scenes for events; the whole restaurant section ---
rep('const st = {q: "", days: "any", times: "any", for: new Set(), cats: new Set(), group: "day"};',
    '''const st = {q: "", days: "any", times: "any", for: new Set(), cats: new Set(), scene: "any", group: "day"};
// Scenes: starter rules (Jason 11-28). Events match on words in the title; places on OSM cuisine/diet tags.
// They are guesses until ratings and visits come in, so the page calls them "Scene", not a promise.
const cuis = p => p.c.join(" ");
const ASIAN = /chinese|japanese|korean|thai|vietnamese|filipino|indian|sushi|ramen|dim_sum|asian|hawaiian|poke|pho|bubble_tea|taiwanese|malaysian|indonesian|nepalese|pakistani|cantonese|szechuan|dumpling/;
const SCENES = {
  any: ["Any scene", () => true, () => true],
  lgbt: ["LGBTQ+", x => /lgbt|queer|pride|drag|gay|lesbian|trans\\b/i.test(x.title), q => /lgbt|queer|gay|pride/i.test(q.n)],
  asian: ["Asian", x => /asian|chinese|japanese|korean|lunar|filipino|vietnam|thai|anime|k-pop|chinatown|diwali|indian/i.test(x.title), q => ASIAN.test(cuis(q))],
  soul: ["Soul food", x => /soul|black|african|kwanzaa|juneteenth|gospel|mlk/i.test(x.title), q => /soul_food|southern|cajun|creole|caribbean|jamaican|african|ethiopian/.test(cuis(q))],
  vegan: ["Vegan", x => /vegan|plant.based/i.test(x.title), q => q.d.includes("vegan") || /vegan/.test(cuis(q))],
  dairy: ["Dairy-free", x => /dairy.free|vegan/i.test(x.title), q => q.d.includes("lactose_free") || q.d.includes("vegan") || /vegan/.test(cuis(q))],
  protein: ["High protein", x => /protein|steak|bbq|fitness|workout|yoga|walk|hike/i.test(x.title), q => /steak_house|bbq|barbecue|chicken|seafood|poke|brazilian|kebab|greek|korean/.test(cuis(q))],
  u40: ["Under 40", x => /trivia|open mic|karaoke|game|anime|dj|night/i.test(x.title) || (["Music", "Sports", "Comedy"].includes(x.cat) && hour(new Date(x.when)) >= 17),
        q => q.k === "cafe" || /coffee|bubble_tea|ramen|poke|taco|tapas|burger|wings/.test(cuis(q))],
  o40: ["40 and over", x => x.senior || /book|garden|history|lecture|museum|craft|knit/i.test(x.title),
        q => q.k === "restaurant" && /breakfast|diner|steak_house|italian|american|seafood|french|greek/.test(cuis(q))],
};''')
rep("    && (skip === \"for\" || [...st.for].every(k => FOR[k][1](x))) && (skip === \"cats\" || !st.cats.size || st.cats.has(x.cat));",
    "    && (skip === \"for\" || [...st.for].every(k => FOR[k][1](x))) && (skip === \"cats\" || !st.cats.size || st.cats.has(x.cat))\n"
    "    && (skip === \"scene\" || SCENES[st.scene][1](x));")
rep('''    pill(c, `<span class="dot" style="background:${T.colors[c]}"></span>${c}`, st.cats.has(c), cats[c] || 0)).join("");''',
    '''    pill(c, `<span class="dot" style="background:${T.colors[c]}"></span>${c}`, st.cats.has(c), cats[c] || 0)).join("");
  const ps = pool("scene");
  $("f-scene").innerHTML = Object.entries(SCENES).map(([k, [l, f]]) => pill(k, l, st.scene === k, ps.filter(f).length)).join("");''')
rep('const n = (st.days !== "any") + (st.times !== "any") + st.for.size', 'const n = (st.days !== "any") + (st.times !== "any") + (st.scene !== "any") + st.for.size')
rep('tap("f-cat", k => { st.cats.has(k) ? st.cats.delete(k) : st.cats.add(k); });',
    'tap("f-cat", k => { st.cats.has(k) ? st.cats.delete(k) : st.cats.add(k); });\ntap("f-scene", k => { st.scene = k; });')
rep('st.days = "any"; st.times = "any"; st.for.clear();', 'st.days = "any"; st.times = "any"; st.scene = "any"; st.for.clear();')

EAT = r'''
// ---------- places to eat (OpenStreetMap list; price + rating fields fill in later from Google Places) ----------
const PL = DATA.places || [];
const FOOD = {any: ["Any food", () => true], asian: ["Asian", q => ASIAN.test(cuis(q))],
  mex: ["Mexican and Latin", q => /mexican|taco|latin|salvador|peruvian|cuban|tex-mex|burrito/.test(cuis(q))],
  amer: ["American", q => /american|burger|diner|breakfast|sandwich|hot_dog|wings/.test(cuis(q))],
  ital: ["Pizza and Italian", q => /pizza|italian/.test(cuis(q))],
  south: ["BBQ and Southern", q => /bbq|barbecue|soul_food|southern|cajun|creole|chicken/.test(cuis(q))],
  sea: ["Seafood", q => /seafood|fish|oyster|crab/.test(cuis(q))],
  sweet: ["Coffee and sweets", q => q.k === "cafe" || q.k === "ice_cream" || /coffee|donut|ice_cream|dessert|bakery|cake/.test(cuis(q))]};
const PRICE = {1: "$", 2: "$$", 3: "$$$"};
const es = {q: "", scene: "any", food: "any", price: new Set(), chains: false, shown: 10};
function ematch(q, skip) {
  const t = es.q.trim().toLowerCase();
  return (!t || (q.n + " " + cuis(q) + " " + q.a).toLowerCase().replace(/_/g, " ").includes(t))
    && (skip === "scene" || SCENES[es.scene][2](q)) && (skip === "food" || FOOD[es.food][1](q))
    && (skip === "price" || !es.price.size || es.price.has(String(q.p))) && (skip === "chains" || es.chains || !q.chain);
}
function eplace(q) {
  const link = q.w || `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(q.n + " " + q.lat + "," + q.lon)}`;
  const food = q.c.map(c => c.replace(/_/g, " ")).join(", ") || {cafe: "cafe", fast_food: "quick food", ice_cream: "ice cream"}[q.k] || "restaurant";
  const diet = q.d.map(d => ({vegan: "Vegan options", vegetarian: "Vegetarian", lactose_free: "Dairy-free", gluten_free: "Gluten-free", halal: "Halal", kosher: "Kosher"}[d])).filter(Boolean);
  const price = q.p ? `<span class="price">${"$".repeat(q.p)}<span class="off">${"$".repeat(3 - Math.min(q.p, 3))}</span></span>` : "";
  const stars = q.r ? ` ${q.r.toFixed(1)} stars (${q.rc} reviews)` : "";
  return `<div class="ev">${diet.map(d => `<span class="flag">${esc(d)}</span>`).join("")}${q.chain ? '<span class="flag">Chain</span>' : ""}
    <div><b><a href="${esc(link)}" target="_blank" rel="noopener">${esc(q.n)}</a></b> ${price}</div>
    <div class="meta">${esc(food[0].toUpperCase() + food.slice(1))}, ${esc(q.a)}</div>
    <div class="src">${q.p || q.r ? esc(stars.trim()) : "Price and rating: coming soon"}</div></div>`;
}
function eat() {
  const pool = row => PL.filter(q => ematch(q, row));
  const one = (set, row, cur) => { const p0 = pool(row); return Object.entries(set).map(([k, v]) => pill(k, v[0], cur === k, p0.filter(v[v.length === 3 ? 2 : 1]).length)).join(""); };
  $("e-scene").innerHTML = one(SCENES, "scene", es.scene);
  $("e-food").innerHTML = one(FOOD, "food", es.food);
  const pp = pool("price");
  $("e-price").innerHTML = Object.entries(PRICE).map(([k, l]) => pill(k, l, es.price.has(k), pp.filter(q => String(q.p) === k).length)).join("");
  const pc = pool("chains");
  $("e-more").innerHTML = pill("chains", "Include chains", es.chains, pc.filter(q => q.chain).length);
  const xs = PL.filter(q => ematch(q));
  const n = (es.scene !== "any") + (es.food !== "any") + es.price.size + !!es.q.trim();
  $("ecount").innerHTML = n ? `<b>${xs.length}</b> places match` : `<b>${xs.length}</b> places${es.chains ? "" : " (no chains)"}`;
  $("eclear").hidden = !n;
  $("elist").innerHTML = xs.slice(0, es.shown).map(eplace).join("")
    + (xs.length > es.shown ? `<button class="more" type="button" id="emore">Show 10 more of ${xs.length - es.shown}</button>` : "")
    || "<p>Nothing matches. Tap \"Clear\" or try another word.</p>";
}
const etap = (id, fn) => $(id).addEventListener("click", x => { const b = x.target.closest("button"); if (b && !b.disabled) { fn(b.dataset.k); es.shown = 10; eat(); } });
etap("e-scene", k => { es.scene = k; });
etap("e-food", k => { es.food = k; });
etap("e-price", k => { es.price.has(k) ? es.price.delete(k) : es.price.add(k); });
etap("e-more", () => { es.chains = !es.chains; });
$("elist").addEventListener("click", x => { if (x.target.id === "emore") { es.shown += 10; eat(); } });
$("eq").addEventListener("input", x => { es.q = x.target.value; es.shown = 10; eat(); });
$("eclear").addEventListener("click", () => { Object.assign(es, {q: "", scene: "any", food: "any", shown: 10}); es.price.clear(); $("eq").value = ""; eat(); });
$("esee").addEventListener("click", () => { $("elist").scrollIntoView({behavior: reduce ? "auto" : "smooth"}); $("elist").focus({preventScroll: true}); });
$("eat-lede").textContent = `${PL.length.toLocaleString()} restaurants, cafes and sweet shops around ${T.place}. Pick a scene or a kind of food.`;
eat();
'''
rep('$("near").addEventListener("click", x => { x.target.textContent = "Near me works on the live page"; });\nlist();',
    '$("near").addEventListener("click", x => { x.target.textContent = "Near me works on the live page"; });\nlist();\n' + EAT)
p.write_text(s, encoding="utf-8")
print("patched")
