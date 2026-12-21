# Load winter sky strips (trees, mask, rim) only when the scene is snowy; summer strip shows until loaded.
import sys, shutil, os
A = "rimW = bandImg(sc.sky_rim_winter) || rimS;"
B = "rimW = lazyW(sc.sky_rim_winter, rimS);"
C = "tW = bandImg(sc.sky_trees_winter) || tS, sMaskS = bandImg(sc.sky_mask), sMaskW = bandImg(sc.sky_mask_winter) || sMaskS;"
D = "tW = lazyW(sc.sky_trees_winter, tS), sMaskS = bandImg(sc.sky_mask), sMaskW = lazyW(sc.sky_mask_winter, sMaskS);"
H = "  const bandImg = n => { if (!n) return null; const i = new Image(); i.src = n; return i; };"
H2 = H + "\n  const lazyW = (n, fb) => { if (!n) return () => fb; let i = null; return () => { if (!i) i = bandImg(n); return i.complete && i.naturalWidth ? i : fb; }; };"
R = [("const sMask = snowy ? sMaskW : sMaskS, rimImg = snowy ? rimW : rimS;", "const sMask = snowy ? sMaskW() : sMaskS, rimImg = snowy ? rimW() : rimS;"),
     ("const tr0 = snowy ? tW : tS,", "const tr0 = snowy ? tW() : tS,")]
for p in sys.argv[1:]:
    s = open(p, encoding="utf-8").read()
    if "lazyW" in s: print("skip", p); continue
    for a, b in [(H, H2), (A, B), (C, D)] + R:
        assert s.count(a) == 1, (p, a[:40])
        s = s.replace(a, b)
    shutil.copy2(p, p + ".before-lazywinter")
    with open(p, "r+", encoding="utf-8", newline="\n") as f:
        f.write(s); f.truncate()
    print("ok", p)
