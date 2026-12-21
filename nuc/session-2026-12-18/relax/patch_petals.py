"""12-18: petals only on a real spring day; the screensaver's time pin is honoured.

Found: living.js turns December "winter" into "spring" (no winter art), so petals fell in December; petals had no
day check; living-screen passed time= but nothing read it (autoTime set night from the real sun).
Runs on the NUC for both copies (screensaver app + wall). Edits in place, keeps a .pre-petals copy.
"""
import shutil, sys

APP = "/mnt/vault/media/screensaver/app/"
WALL = "/home/user/nuc-homelab/web/public/wall/living/"

def patch(path, pairs):
    s = open(path, encoding="utf-8").read()
    for old, new in pairs:
        if new in s:
            continue
        if s.count(old) != 1:
            sys.exit(f"{path}: pattern count {s.count(old)}: {old[:60]}")
        s = s.replace(old, new)
    shutil.copy2(path, path + ".pre-petals")
    with open(path, "r+", encoding="utf-8") as f:   # in place: keep the inode
        f.write(s); f.truncate()
    print("patched", path)

LIV = [
    ('petals: st.season === "spring" && !!sc.blossom',
     'petals: st.season === "spring" && !st.realSeason && day() && !!sc.blossom'),   # 12-18: real spring, daytime
    ('if (st.season === "winter") st.season = "spring";',
     'if (st.season === "winter") { st.season = "spring"; st.realSeason = "winter"; }   // look only: no petals'),
    ('if (!user && st[k] === v) return;',
     'if (!user && st[k] === v) return;\n      if (k === "season") delete st.realSeason;'),
]
SKY = [
    ('  function press() {',
     '  sky.pinTime = t => { if (!(t in HOUR)) return; sky.hour = hourFor(t); LV.set("time", t); };   // 12-18 /screen pin\n  function press() {'),
]
for d in (APP + "living/", WALL):
    patch(d + "living.js", LIV)
    patch(d + "living-sky.js", SKY)
patch(APP + "living-screen.js", [
    ('k.quick = 30; } })',
     'k.quick = 30; }\n      if (k && k.pinTime && q.get("time")) k.pinTime(q.get("time")); })'),
])
