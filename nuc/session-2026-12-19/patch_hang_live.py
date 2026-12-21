"""12-19 Jason ticked the ivy beta "Branches with hanging fruit, nuts, hives and Christmas bulbs" add-on: go live on
the ivy-pond scene in /home (garden.js) and the relax screensaver (living-screen.js). The add-on folder was copied
to <engine>/addons/hang/ (self-contained). In-place edits (keep inodes); version bumps so browsers fetch the change."""
from pathlib import Path


def edit(p, pairs):
    p = Path(p).expanduser()
    with open(p, "r+", encoding="utf-8") as f:
        s = f.read()
        for old, new in pairs:
            if new in s:
                continue
            assert s.count(old) == 1, f"{p}: {old[:70]}"
            s = s.replace(old, new)
        f.seek(0); f.write(s); f.truncate()
    print("patched", p)


W = "~/nuc-homelab/web/public/wall/"
A = "/mnt/vault/media/screensaver/app/"
edit(W + "garden.js", [
    ('box.classList.add("on"); });',
     'box.classList.add("on");\n'
     '            if (L.scene.id === "ivy-pond") js("addons/hang/addon.js").catch(() => {}); });   // 12-19 approved beta add-on: branches + fruit'),
])
edit(W + "index.html", [('<meta name="garden-src" content="garden.js?v=20261219w24">',
                         '<meta name="garden-src" content="garden.js?v=20261219w25">')])
edit(A + "living-screen.js", [
    ('document.documentElement.classList.add("scene-on");',
     'document.documentElement.classList.add("scene-on");\n'
     '      if (L.scene.id === "ivy-pond") { const h = document.createElement("script");   // 12-19 approved beta add-on: branches + fruit\n'
     '        h.src = "living/addons/hang/addon.js?v=20261219w26"; document.head.append(h); }'),
])
edit(A + "living.html", [('living-screen.js?v=20261219w25', 'living-screen.js?v=20261219w26')])
