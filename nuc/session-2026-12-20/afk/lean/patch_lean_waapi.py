"""12-20 perf: hang add-on wind lean moved to compositor Web Animations (see the comment in new_wind_block.js).
Replaces the w42 per-frame style.transform block (from "// 12-20 tug (Jason" to the end) with new_wind_block.js.
Usage: python3 patch_lean_waapi.py <new block file> <addon.js> [...]   (in place, r+ / truncate)"""
import sys
new = open(sys.argv[1], encoding="utf-8").read()
for p in sys.argv[2:]:
    s = open(p, encoding="utf-8").read()
    if "12-20 perf rewrite (same motion)" in s: print("already", p); continue
    i = s.index("  // 12-20 tug (Jason"); old = s[i:]
    assert old.count("(function wind()") == 1 and "e.style.transform = `rotate(${a.toFixed(2)}deg)`;" in old, p
    with open(p, "r+", encoding="utf-8") as f: f.write(s[:i] + new); f.truncate()
    print("patched", p)
