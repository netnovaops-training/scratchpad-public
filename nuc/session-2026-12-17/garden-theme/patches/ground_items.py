"""12-17 grounding (Jason: items "have a hard time determining where ... the ground" is; "places that can allow items
to appear ... a random assortment of pre-rendered sprites ... in a given spot"). The bed and 3-5 cut-out items stand on
the ground spots found per scene (index-v2.json "spots", tools/ground_spots.py), base on the spot, height = metres x
distance size x 0.31 x picture height, far ones drawn first. Rules: big (>= 2 m) only far back, small (< .5 m) only
near enough to see, at most one person and one animal, season and place from the item list. Japan joins the places.
Edits the LIVE files in place."""
W = "/home/user/nuc-homelab/web/public/wall/"
def rw(p, f):
    s = open(W + p, encoding="utf-8").read(); n = f(s); assert n != s, p
    with open(W + p, "r+", encoding="utf-8") as h: h.seek(0); h.write(n); h.truncate()
def one(s, a, b):
    assert s.count(a) == 1, a[:80]; return s.replace(a, b)

def g(s):
    s = one(s, '''    if (whole) {
      const place = whole.split("-")[0];
      if (have("addon", "bed-" + place)) box.append(img("gaddon bed", "addon/bed-" + place + ".webp"));
    }''', '''    if (whole) ground(box, whole, s, blk);   // 12-17: the bed and items stand on the scene's own ground''')
    s = one(s, '''  function scene() {
''', '''  // ---------- 12-17 grounding: items on the scene's ground spots ----------
  const MPX = 0.31, IMG_W = 1344, IMG_H = 768;            // 1 m at the bottom edge ~ 31% of the picture; plate shape
  const SEAS = { winter: "w", spring: "s", summer: "u", autumn: "a" };
  const PEOPLE = /person-|neighbor-/, ANIMAL = /\\/(cat|dog-|deer|rabbit|squirrel)/;
  function cover() {                                       // where the picture lands: background cover, centre 62%
    const el = g.scene, W = el ? el.clientWidth : innerWidth, H = el ? el.clientHeight : innerHeight;
    const k = Math.max(W / IMG_W, H / IMG_H), w = IMG_W * k, h = IMG_H * k;
    return { W, x: (W - w) / 2, y: (H - h) * 0.62, w, h };
  }
  function groundLayout() {
    const layer = g.scene && g.scene.querySelector(".gground"); if (!layer) return;
    const c = cover();
    for (const im of layer.children) {
      const x = c.x + +im.dataset.x * c.w, y = c.y + +im.dataset.y * c.h, hgt = +im.dataset.m * +im.dataset.s * MPX * c.h;
      im.style.left = x + "px"; im.style.top = y + "px"; im.style.height = Math.max(6, hgt) + "px";
      im.hidden = x < -40 || x > c.W + 40;
    }
  }
  addEventListener("resize", () => { clearTimeout(groundLayout.t); groundLayout.t = setTimeout(groundLayout, 150); });
  function ground(box, name, season, blk) {
    const sp = g.man.spots && g.man.spots[name]; if (!sp || !sp.p || !sp.p.length) return;
    const place = name.split("-")[0], se = SEAS[season] || "", c0 = cover();
    const vis = sp.p.filter(([x]) => { const px = c0.x + x * c0.w; return px > 30 && px < c0.W - 30; });
    if (!vis.length) return;
    const layer = document.createElement("div"); layer.className = "gground"; const put = [];
    // the bed: the nearest spot to the middle among the near ones
    const near = vis.filter(([, , s]) => s >= .5).sort((a, b) => Math.abs(a[0] - .4) - Math.abs(b[0] - .4));
    const bedSpot = near[0] || vis[0];
    if (have("addon", "bed-" + place)) put.push(["addon/bed-" + place + ".webp", 1.0, bedSpot]);
    const ok = (g.man.items || []).filter(([, , ss, pl]) => (!ss || ss.includes(se)) && (!pl || pl.split(" ").includes(place)));
    const pool = shuffled(ok, "i" + name + blk), free = shuffled(vis.filter((p) => p !== bedSpot), "p" + name + blk);
    const want = 3 + (blk % 3); let people = 0, animals = 0;
    for (const spot of free) {
      if (put.length > want) break;
      const s = spot[2];
      const i = pool.findIndex(([f, m]) => (m < 2 || s < .45) && (m >= .5 || s > .35) &&
        !(PEOPLE.test(f) && people) && !(ANIMAL.test(f) && animals) && !put.some((p) => p[0].split("~")[0] === f.split("~")[0]));
      if (i < 0) continue;
      const [f, m] = pool.splice(i, 1)[0]; if (PEOPLE.test(f)) people++; if (ANIMAL.test(f)) animals++;
      put.push([f, m, spot]);
    }
    put.sort((a, b) => a[2][1] - b[2][1]);                 // far first, so near things overlap them
    for (const [f, m, [x, y, s]] of put) {
      const im = img("gaddon gg", f); im.dataset.x = x; im.dataset.y = y; im.dataset.s = s; im.dataset.m = m; layer.append(im);
    }
    box.append(layer);
    requestAnimationFrame(groundLayout);
  }
  function scene() {
''')
    s = one(s, '''      g.scene = box;''', '''      g.scene = box; groundLayout();''') if s.count('''      g.scene = box;''') == 1 else one(s, '''    g.scene = box;
''', '''    g.scene = box; groundLayout();
''')
    s = one(s, '''                               ["rockies", "Rockies: Colorado"], ["alaska", "Alaska: Anchorage"]]) {''',
               '''                               ["rockies", "Rockies: Colorado"], ["alaska", "Alaska: Anchorage"], ["japan", "Japan: a temple garden"]]) {''')
    s = one(s, '''    return ZONES[v] || v === "alaska" ? v : null; }''', '''    return ZONES[v] || v === "alaska" || v === "japan" ? v : null; }''')
    s = one(s, '''  const PIN_ONLY = ["alaska", "british"]''', '''  const PIN_ONLY = ["alaska", "british", "japan"]''')
    s = one(s, '''      const trees = shuffled((TREES[r][s] || [])''', '''      const trees = shuffled(((TREES[r] || TREES.east)[s] || [])''')
    return s
rw("garden.js", g)
def css(s):
    return s + '''
/* 12-17 grounding: items stand on the scene's ground spots (garden.js ground/groundLayout sets left/top/height) */
.gground { position: absolute; inset: 0; pointer-events: none; }
.gaddon.gg { left: 0; top: 0; width: auto; transform: translate(-50%, -100%); filter: drop-shadow(0 4px 3px rgb(0 0 0 / .28)); }
.night .gaddon.gg { filter: brightness(.45) saturate(.7) drop-shadow(0 4px 3px rgb(0 0 0 / .28)); }
'''
rw("themes/garden.css", css)
print("ok")
