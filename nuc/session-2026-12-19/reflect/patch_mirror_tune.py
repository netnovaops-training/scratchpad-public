"""12-19 mirror tune: keep it off ivy pads / flowers (green-saturated or very bright photo pixels) and fade it out
toward the near water; ?mirror_y= overrides the mirror line for tuning. Usage: python3 patch_mirror_tune.py <living dir>"""
import sys, pathlib
d = pathlib.Path(sys.argv[1])
def patch(name, pairs):
    p = d / name
    with open(p, "r+", encoding="utf-8") as f:
        s = f.read()
        for old, new in pairs:
            if new in s: continue
            assert s.count(old) == 1, (name, old[:70], s.count(old)); s = s.replace(old, new)
        f.seek(0); f.write(s); f.truncate()
    print("patched", p)
patch("living-shader.js", [
    ("float dn=clamp((p.y-MIR.x)/(1.-MIR.x),0.,1.),fr=mix(.9,.45,smoothstep(0.,.7,dn));\n   c=mix(c,mr.rgb*vec3(.84,.88,.9),wa*fr*mr.a);}",
     "float dn=clamp((p.y-MIR.x)/(1.-MIR.x),0.,1.),fr=mix(.92,0.,smoothstep(.05,.6,dn));\n"
     "   float pad=smoothstep(.16,.3,satw)*step(max(c.r,c.b),c.g)+smoothstep(.7,.85,lumw);   // keep pads + flowers\n"
     "   c=mix(c,mr.rgb*vec3(.84,.88,.9),wa*fr*mr.a*(1.-clamp(pad,0.,1.)));}"),
])
patch("living-sky.js", [
    ("sky.mirror = [sc.mirror_y ?? WTOP,",
     "sky.mirror = [+(location.search.match(/[?&]mirror_y=([\\d.]+)/) || [])[1] || (sc.mirror_y ?? WTOP),"),
])
