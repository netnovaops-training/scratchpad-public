"""12-17: (1) garden icons on a FRESH Garden load: home.js loads each tile picture detached (new Image) and attaches it
on load, so garden.js's capture 'load' listener never saw it and the Space icon stayed (a theme click worked: by then the
pictures were attached). A MutationObserver now swaps each picture the moment it is attached.
(2) the mood tags (Calm, Action ...) take garden colours (sage, teal, berry, sunflower, terracotta, poppy) in Garden.
Edits the LIVE files (another chat edits garden.js too), in place."""
W = "/home/user/nuc-homelab/web/public/wall/"
p = W + "garden.js"; s = open(p, encoding="utf-8").read()
a = '  document.addEventListener("load", (e) => { if (e.target && e.target.tagName === "IMG") gicon(e.target); }, true);\n'
assert s.count(a) == 1
s = s.replace(a, a + '''  // 12-17 fix: tile pictures load detached and are attached afterwards (home.js), so 'load' never reached us on a
  // fresh Garden load. Swap each one as it is attached; re-attaching after the swap is a no-op (gorig is set).
  new MutationObserver((ms) => { if (!g.on) return;
    for (const m of ms) for (const n of m.addedNodes) if (n.tagName === "IMG") gicon(n); })
    .observe(document.querySelector("main") || document.body, { childList: true, subtree: true });
''')
with open(p, "r+", encoding="utf-8") as f: f.seek(0); f.write(s); f.truncate()
p = W + "themes/garden.css"; s = open(p, encoding="utf-8").read()
if "garden mood tags" not in s:
    s += '''
/* 12-17 garden mood tags: the Calm / Action ... pills in garden colours instead of the Space blues */
[data-theme=garden] .app .s .mood[data-m=calm] { --m: #4f8a4a; } [data-theme=garden] .app .s .mood[data-m=action] { --m: #2f8f83; }
[data-theme=garden] .app .s .mood[data-m=drama] { --m: #b8435a; } [data-theme=garden] .app .s .mood[data-m=celebration] { --m: #c9921a; }
[data-theme=garden] .app .s .mood[data-m=busy] { --m: #c46a2c; } [data-theme=garden] .app .s .mood[data-m=frantic] { --m: #d23c3c; }
'''
    with open(p, "r+", encoding="utf-8") as f: f.seek(0); f.write(s); f.truncate()
i = W + "index.html"; s = open(i, encoding="utf-8").read()
import re
s = re.sub(r"garden\.js\?v=\w+", "garden.js?v=20261217i", s); s = re.sub(r"themes/garden\.css\?v=\w+", "themes/garden.css?v=20261217i", s)
with open(i, "r+", encoding="utf-8") as f: f.seek(0); f.write(s); f.truncate()
print("ok")
