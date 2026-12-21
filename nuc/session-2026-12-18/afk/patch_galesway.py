# 12-18 Jason "the hurricane looks like it just pulls and tugs the background": big slow sway waves moved whole areas of the
# photo together. In strong wind the energy now goes to small fast leaf flutter plus a slight steady downwind lean, and the
# top-end travel is lower (8*W^2 -> 3*W^2). Keeps the CRLF line endings of living-shader.js.
import sys
p = sys.argv[1]; s = open(p, encoding="utf-8", newline="").read()
a = "float amp=SWAY*(1.6+5.5*WIND+8.*WIND*WIND)"
b = "float amp=SWAY*(1.6+5.5*WIND+3.*WIND*WIND)"
c = "  vec2 so=(vec2(sin(ph),cos(ph*1.3)*.3)*.75+vec2(sin(fl),cos(fl*1.7))*.35)*amp*g,"
d = "  float hw=smoothstep(.5,1.,WIND);   // 12-18 gale: flutter + lean, not big slow pulls\n  vec2 so=(vec2(sin(ph),cos(ph*1.3)*.3)*.75*(1.-.65*hw)+vec2(sin(fl),cos(fl*1.7))*(.35+.45*hw)+vec2(.3*hw,0.))*amp*g,"
nl = "\r\n" if "\r\n" in s else "\n"
d = d.replace("\n", nl)
assert s.count(a) == 1 and s.count(c) == 1
s = s.replace(a, b).replace(c, d)
open(p, "w", encoding="utf-8", newline="").write(s); print("ok", repr(nl))
