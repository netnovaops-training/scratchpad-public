"""12-19 fix: sky.life referenced `jets` before its const line (TDZ error, the whole sky part failed). Moves the
sky.life line below the jet code. Usage: python3 fix_jet_order.py <living dir>"""
import sys, pathlib
p = pathlib.Path(sys.argv[1]) / "living-sky.js"
f = open(p, "r+", encoding="utf-8"); s = f.read()
line = "  sky.life = { flocks, planes, flock: () => newFlock(), plane: () => { nextPlane = 0; }, jets, jet: () => { nextJet = 0; } };\n"
end = "  function skyLife(c, L, w, H, T) {\n"
assert s.count(line) == 1 and s.count(end) == 1
s = s.replace(line, "", 1).replace(end, line + end, 1)
f.seek(0); f.write(s); f.truncate(); f.close(); print("fixed", p)
