"""12-20 Jason: windy water "looks streaky" (reflection broken into horizontal bricks). Cause: wv()'s ripple noise is
one value-noise grid stretched 3:1 (cells line up in rows), its slope pushes the reflection, and inside cat's paws the
vertical push was x(1+4cp) (up to 5x more). Fix: the noise is the mean of two grids, the second rotated ~37 deg and
scaled, so no cell edges line up in rows; the paw boost on the vertical push is halved (1+2cp). Motion and strength
otherwise the same. Usage: python3 patch_water_streaks.py <living dir>   (in place, r+ / truncate)"""
import sys, pathlib
p = pathlib.Path(sys.argv[1]) / "living-shader.js"
s = p.read_text(encoding="utf-8")
if "float n2(vec2 p)" in s: print("already", p); sys.exit()
PAIRS = [
    ("float wv(vec2 p){",
     "// 12-20 streaks: two value-noise grids, one rotated + scaled, so cell edges never line up in rows (bricks)\n"
     "float n2(vec2 p){return .5*(n(p)+n(mat2(.8,-.6,.6,.8)*p*1.37+vec2(17.3,5.1)));}\n"
     "float wv(vec2 p){"),
    ("+(n(q*vec2(30.,90.)-vec2(T*(.3+WIND),0.))-.5)*(.4+WIND))",
     "+(n2(q*vec2(30.,90.)-vec2(T*(.3+WIND),0.))-.5)*(.4+WIND)*1.3)"),   # x1.3: the mean of two is flatter
    ("MIR.y+(ym+wo.y*3.*(1.+4.*cp))*MIR.z", "MIR.y+(ym+wo.y*3.*(1.+2.*cp))*MIR.z"),
]
for o, n in PAIRS:
    assert s.count(o) == 1, (p, o[:60], s.count(o)); s = s.replace(o, n)
with open(p, "r+", encoding="utf-8") as f: f.write(s); f.truncate()
print("patched", p)
