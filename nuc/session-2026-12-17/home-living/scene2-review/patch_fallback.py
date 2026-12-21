"""12-18: after the wrong-perspective drop, west has no scenes; fall back to the same season+mood elsewhere."""
import shutil
P = "garden.js"
old = '      return g.man.scene.includes(want) ? want : pick(g.man.scene.filter((n) => n.startsWith(rr + "-" + s + "-")), "s" + blk);'
new = ('      if (g.man.scene.includes(want)) return want;\n'
       '      // 12-18: sloped / high-overlook scenes were dropped (all of west): same season+mood from another region first\n'
       '      const near = (f) => g.man.scene.filter(f);\n'
       '      const l1 = near((n) => n.startsWith(rr + "-" + s + "-")), l2 = near((n) => n.endsWith("-" + s + "-" + MOOD[sky]) && !n.startsWith("british-")),\n'
       '        l3 = near((n) => n.includes("-" + s + "-"));\n'
       '      return pick(l1.length ? l1 : l2.length ? l2 : l3, "s" + blk);')
src = open(P).read()
assert src.count(old) == 1, "anchor"
shutil.copy2(P, P + ".before-persp-1218")
with open(P, "r+") as f:
    f.seek(0); f.write(src.replace(old, new)); f.truncate()
print("ok")
