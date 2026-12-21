"""12-19: /home (garden.js) and relax (living-screen.js) load add-ons through Living.addons (needs-matched) instead
of hang-for-ivy-pond only; version bumps so browsers fetch the new engine. In place (r+/truncate)."""
import re

W = "/home/user/nuc-homelab/web/public/wall"
R = "/mnt/vault/media/screensaver/app"


def edit(p, pairs, regex=()):
    s = open(p, encoding="utf-8").read()
    for old, new in pairs:
        assert s.count(old) == 1, (p, old[:60], s.count(old)); s = s.replace(old, new)
    for pat, rep in regex:
        s, n = re.subn(pat, rep, s); assert n, (p, pat)
    with open(p, "r+", encoding="utf-8") as f:
        f.write(s); f.truncate()
    print("ok", p)


edit(W + "/garden.js", [
    ('const V = "?v=20261219w31"', 'const V = "?v=20261219w32"'),
    ('if (L.scene.id === "ivy-pond") js("addons/hang/addon.js").catch(() => {}); });   // 12-19 approved beta add-on: branches + fruit',
     'window.Living.addons(LD, V.split("=")[1]).catch(() => {}); });   // 12-19 approved add-ons the scene can carry (living/addons/live.json + needs)')])
edit(W + "/index.html", [], [(r"garden\.js\?v=20261219w\d+", "garden.js?v=20261219w32")])
edit(R + "/living-screen.js", [(
    'if (L.scene.id === "ivy-pond") { const h = document.createElement("script");   // 12-19 approved beta add-on: branches + fruit\n'
    '        h.src = "living/addons/hang/addon.js?v=20261219w31"; document.head.append(h); }',
    'window.Living.addons("living/", "20261219w32").catch(() => {});   // 12-19 approved add-ons the scene can carry (needs-matched)')])
edit(R + "/living.html", [], [(r'(living/living(?:-sky|-lens)?\.js)\?v=20261219w\d+', r"\1?v=20261219w32"),
                              (r"living-screen\.js\?v=20261219w\d+", "living-screen.js?v=20261219w32")])
