"""Retire Horizon/Aurora/Grove from the /home theme picker (Jason 12-17: plain colour themes). Saved or server choice of
any of them now shows Deep Space. Run in ~/nuc-homelab/web/public/wall on the NUC; backup home.js.before-3themes-1217."""
p = "home.js"; s = open(p).read()
R = [
 ('const LIST = [["deep-space", "Deep Space"], ["horizon", "Horizon"], ["aurora", "Aurora"], ["grove", "Grove"], ["garden", "Garden"]];',
  'const LIST = [["deep-space", "Deep Space"], ["garden", "Garden"]];   // 12-17 Horizon/Aurora/Grove retired (Jason)'),
 ('const ALIAS = { harbor: "horizon", ember: "horizon" };',
  'const ALIAS = { harbor: "deep-space", ember: "deep-space", horizon: "deep-space", aurora: "deep-space", grove: "deep-space" };'),
 ('const s = saved(); if (ok(s)) return s;',
  'const s = ALIAS[saved()] || saved(); if (ok(s)) return s;'),
]
for a, b in R:
    assert s.count(a) == 1, a[:40]
    s = s.replace(a, b)
open(p, "w").write(s); print("patched")
