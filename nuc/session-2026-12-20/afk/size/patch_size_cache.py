"""12-20 perf: living-sky.js read cv/skyw/band/skyp .clientWidth/.clientHeight every frame (forced layout, ~3% of the
main thread on relax after the w45 fixes). Now sizes come from a ResizeObserver cache (read once, refreshed only when
an element's size changes); the canvases still resize exactly as before. Usage: patch_size_cache.py <living dir> [...]"""
import sys, re, pathlib
HELP = """  if (!sc || !glb || !gll) return;
  // 12-20 perf: element sizes from a ResizeObserver cache instead of clientWidth/clientHeight each frame (forced layout)
  const SZC = new WeakMap(), SZO = new ResizeObserver(es => { for (const e of es) SZC.set(e.target, [e.target.clientWidth, e.target.clientHeight]); });
  const SZ = el => { let s = SZC.get(el); if (!s) { s = [el.clientWidth, el.clientHeight]; SZC.set(el, s); SZO.observe(el); } return s; };
"""
for d in sys.argv[1:]:
    p = pathlib.Path(d) / "living-sky.js"; s = p.read_text(encoding="utf-8")
    if "const SZC = new WeakMap()" in s: print("already", p); continue
    a = "  if (!sc || !glb || !gll) return;\n"; assert s.count(a) == 1, p
    s = s.replace(a, HELP, 1)
    s, n = re.subn(r"\b(cv|skyw|band|skyp)\.client(Width|Height)\b", lambda m: f"SZ({m[1]})[{0 if m[2] == 'Width' else 1}]", s)
    assert n == 8, (p, n)
    with open(p, "r+", encoding="utf-8") as f: f.write(s); f.truncate()
    print("patched", p, n)
