"""12-19 Jason OK'd all four beta items for live + "let the future scenes have the items that need them. But some
places don't have water or other items". Per engine dir (living/): lens bloom dims with sky.sunCover, Living.addons()
loader (addons/live.json + each addon.json "needs" vs the scene's features), manifest ivy-pond gets "path".
Run patch_sun_cover.py and patch_meteor_showers.py on the same files first.
Usage: python3 patch_addons_live.py <engine-dir> [...]"""
import json, sys

LENS_OLD = "(sky.sunUp == null ? 1 : Math.min(1, Math.max(sky.sunUp, .5 * thru) * 2));"
LENS_NEW = LENS_OLD[:-1] + " * (1 - .85 * (sky.sunCover || 0));   // 12-19 leaves over the sun (living-sky.js sunCover)"
LIV_AT = "  window.Living = { part(n, fn) { parts[n] = fn; run(n); }, mount, get ctx() { return L; } };"
LIV_NEW = LIV_AT + """
  // 12-19 Jason "let the future scenes have the items that need them. But some places don't have water or other
  // items": a page calls Living.addons(base, v) after mount; it reads base + addons/live.json (the approved add-ons)
  // and loads each one whose addon.json "needs" (water, trees, path) the scene has, so a new scene gets every add-on
  // it can carry and none it cannot. Resolves to the names loaded.
  window.Living.features = sc => ({ water: !!sc.water, trees: !!sc.sky_trees, path: !!sc.path });
  window.Living.addons = (base, v) => { const sc = L && L.scene; if (!sc) return Promise.resolve([]);
    const has = window.Living.features(sc), q = "?v=" + v;
    return fetch(base + "addons/live.json" + q).then(r => r.json()).then(names => Promise.all(names.map(n =>
      fetch(base + "addons/" + n + "/addon.json" + q).then(r => r.json()).then(c => {
        if (!(c.needs || []).every(f => has[f])) return null;
        const s = document.createElement("script"); s.src = base + "addons/" + n + "/addon.js" + q; document.head.append(s); return n; })
      .catch(() => null)))).then(r => r.filter(Boolean)); };"""
PATH = [[0.083, 0.62, 0.05], [0.1, 0.78, 0.08], [0.135, 0.98, 0.11]]


def edit(p, pairs):
    s = open(p, encoding="utf-8").read()
    for old, new in pairs:
        if new in s:
            continue
        assert s.count(old) == 1, (p, old[:50], s.count(old))
        s = s.replace(old, new)
    with open(p, "r+", encoding="utf-8") as f:
        f.write(s); f.truncate()


for d in sys.argv[1:]:
    edit(d + "/living-lens.js", [(LENS_OLD, LENS_NEW)])
    edit(d + "/living.js", [(LIV_AT, LIV_NEW)])
    mp = d + "/manifest.json"; m = json.load(open(mp))
    for sc in m["scenes"]:
        if sc["id"] == "ivy-pond":
            sc["path"] = PATH
    with open(mp, "r+") as f:
        json.dump(m, f, indent=1); f.write("\n"); f.truncate()
    print("patched", d)
