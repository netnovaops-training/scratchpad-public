"""12-20 Jason: "the water ... is going against the wind instead of towards the wind". Clouds (living-clouds.js
c.x += v) and cloud shadows drift +x (left to right); these water terms drifted -x: the wind-scaled ripple noise in
wv(), the sun/moon glints, the pad-edge shimmer, and the storm deck. Flipped so all drift with the wind (+x).
Usage: python3 patch_water_wind_dir.py <living dir>   (in place, r+ / truncate)"""
import sys, pathlib
p = pathlib.Path(sys.argv[1]) / "living-shader.js"
s = p.read_text(encoding="utf-8")
if "12-20 with the wind" in s: print("already", p); sys.exit()
PAIRS = [
    ("+(n(q*vec2(30.,90.)+vec2(T*(.3+WIND),0.))-.5)*(.4+WIND))",
     "+(n(q*vec2(30.,90.)-vec2(T*(.3+WIND),0.))-.5)*(.4+WIND))"),
    ("float sp=pow(n(q+vec2(T*SPARK*(.25+.6*WIND),T*.07)+nr(p)*4.)",
     "float sp=pow(n(q+vec2(-T*SPARK*(.25+.6*WIND),T*.07)+nr(p)*4.)"),
    ("+T*vec2(.15,.05)*(1.+2.*WIND));", "+T*vec2(-.15,.05)*(1.+2.*WIND));"),
    ("float f=fbm(vec2(p.x*ASP*2.5+T*.012*(1.+3.*WIND),p.y*7.));",
     "float f=fbm(vec2(p.x*ASP*2.5-T*.012*(1.+3.*WIND),p.y*7.));"),
]
for o, n in PAIRS:
    assert s.count(o) == 1, (p, o[:60], s.count(o)); s = s.replace(o, n)
s = s.replace("float wv(vec2 p){", "// 12-20 with the wind: every water drift runs +x like the clouds (ripple noise, glints, shimmer, storm deck were -x)\nfloat wv(vec2 p){", 1)
with open(p, "r+", encoding="utf-8") as f: f.write(s); f.truncate()
print("patched", p)
