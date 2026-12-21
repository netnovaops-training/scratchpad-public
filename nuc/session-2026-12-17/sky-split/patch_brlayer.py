"""12-18 Jason "I don't feel the foreground reflection is just the branches at the top": reflect the branches-only
master (manifest sky_branches = branches-sky-trees2.png as webp) over its full height (branches reach row ~280;
the old cut at 205 lost their lower parts). Falls back to the tree layer's top 205 rows. Idempotent."""
import pathlib
D = pathlib.Path(__file__).parent
for p in ("s", "w"):
    f = D / f"{p}-living-sky.js"; t = f.read_text(encoding="utf-8")
    if "sky_branches" in t: continue
    def sub(a, b):
        global t; assert t.count(a) == 1, a[:60]; t = t.replace(a, b)
    sub("const BR_ROWS = 205, REF_TOP = 411,", "const brImg = bandImg(sc.sky_branches);   // 12-18 branches only (no far tree tops)\n  let BR_ROWS = 205; const REF_TOP = 411,")
    sub("    if (!wcx || !tr || !ok(wMask)) return;\n", "    if (!wcx || !tr || !ok(wMask)) return;\n    BR_ROWS = tr === brImg ? 300 : 205;   // the branch layer: all of each branch\n")
    sub("branchReflect(ok(tr0) ? tr0 : null, T);", "branchReflect(ok(brImg) ? brImg : ok(tr0) ? tr0 : null, T);")
    f.write_text(t, encoding="utf-8")
print("ok")
