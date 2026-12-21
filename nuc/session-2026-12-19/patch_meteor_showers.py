"""12-19 AFK idea: meteor-shower nights. The engine draws one shooting star every 40-90 s on clear nights; on the
peak nights of the yearly showers they now come 3-6x as often and all from one side (the radiant), like a real
shower. ?meteors=shower forces it (checks). Sets stage._shower = name (read by checks).
Usage: python3 patch_meteor_showers.py <living.js> [...]"""
import sys

OLD_LET = "    let meteor = null, nextMeteor = 8000;                 // 12-18 shooting stars (clear nights)"
NEW_LET = OLD_LET + """
    // 12-19 meteor-shower nights: [month, day, +-days, rate x]; peak night (local date, evening before counts) = more
    // shooting stars, all from one side. ?meteors=shower forces the Geminids for checks.
    const SHOWERS = [["Quadrantids", 1, 3, 1, 5], ["Lyrids", 4, 22, 1, 3], ["Eta Aquariids", 5, 6, 2, 3], ["Perseids", 8, 12, 2, 6],
      ["Orionids", 10, 21, 2, 3], ["Leonids", 11, 17, 1, 3], ["Geminids", 12, 14, 2, 6], ["Ursids", 12, 22, 1, 2]];
    const shower = (() => { if (/[?&]meteors=shower\\b/.test(location.search)) return SHOWERS[6];
      const d = new Date(Date.now() + 6 * 36e5), y = d.getFullYear();   // after 6 PM counts as the next morning's peak
      return SHOWERS.find(s => Math.abs((d - new Date(y, s[1] - 1, s[2])) / 864e5) <= s[3] + .5) || null; })();
    const meteorSide = Math.random() < .5 ? -1 : 1; stage._shower = shower ? shower[0] : null;"""
OLD_SPAWN = "dx: R(.14, .26) * (Math.random() < .5 ? -1 : 1)"
NEW_SPAWN = "dx: R(.14, .26) * (shower ? meteorSide : Math.random() < .5 ? -1 : 1)"
OLD_NEXT = "nextMeteor = ts + R(40e3, 90e3); }"
NEW_NEXT = "nextMeteor = ts + R(40e3, 90e3) / (shower ? shower[4] : 1); }"

for p in sys.argv[1:]:
    s = open(p, encoding="utf-8").read()
    if "const SHOWERS = " in s:
        print("skip (patched)", p); continue
    for old in (OLD_LET, OLD_SPAWN, OLD_NEXT):
        assert s.count(old) == 1, (p, old[:40], s.count(old))
    s = s.replace(OLD_LET, NEW_LET).replace(OLD_SPAWN, NEW_SPAWN).replace(OLD_NEXT, NEW_NEXT)
    with open(p, "r+", encoding="utf-8") as f:
        f.write(s); f.truncate()
    print("patched", p)
