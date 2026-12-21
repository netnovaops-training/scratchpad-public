"""12-19 Jason: "adding smaller ripples to the pond more with the tide and the highest the wind that can blow across
the pond" + "I'll need the mechanics that work across other backgrounds". Shader only, any scene with a water mask:

- cat's paws: patches of fine ripples that the wind pushes across the water (perspective: small + slow far away,
  bigger + faster near), few and faint in a breeze, many and strong in a gale; inside a patch the mirror breaks up
  and the water greys toward the sky colour, with fine glinting ripple lines.
- swell: long, slow, very faint bands rolling toward you all the time (the "tide").
- ivy pads and flowers are left alone (same green / bright guard as the mirror).

Usage on the NUC: python3 patch_catpaws.py <living dir>   (edits in place, r+ / truncate)
"""
import sys, pathlib

d = pathlib.Path(sys.argv[1])
p = d / "living-shader.js"
PAW = ("float fbm(vec2 p){return n(p)*.5+n(p*2.03)*.25+n(p*4.1)*.125+.0625;}\n"
       "// 12-19 cat's paws: wind-ruffled patches drifting across the water, in water-plane (perspective) coordinates\n"
       "float paw(vec2 p){if(p.y<WTOP)return 0.;float z=1./(p.y-WTOP+.06);\n"
       " vec2 q=vec2((p.x*ASP-T*(.02+.2*WIND))*z*.35,z*.9+T*.012);\n"
       " return smoothstep(.62-.2*WIND,.78-.18*WIND,fbm(q*vec2(1.,.6)))*(.1+.9*WIND);}\n")
PAIRS = [
    ("float fbm(vec2 p){return n(p)*.5+n(p*2.03)*.25+n(p*4.1)*.125+.0625;}\n", PAW),
    ("if(MIR.w>.5&&wa>.01){float ym=2.*MIR.x-p.y;vec2 mq=vec2(p.x+wo.x*1.5,MIR.y+(ym+wo.y*3.)*MIR.z);",
     "if(MIR.w>.5&&wa>.01){float ym=2.*MIR.x-p.y,cp=paw(p);vec2 mq=vec2(p.x+wo.x*1.5*(1.+4.*cp),MIR.y+(ym+wo.y*3.*(1.+4.*cp))*MIR.z);"),
    ("  // 12-19 the rainbow mirrored in the back of the pond",
     "  // 12-19 cat's paws + swell on the open water (pads / flowers kept)\n"
     "  if(wa>.01){float pd2=clamp(smoothstep(.16,.3,satw)*step(max(c.r,c.b),c.g)+smoothstep(.7,.85,lumw),0.,1.),k=paw(p)*wa*(1.-pd2);\n"
     "   float fz=n(vec2(p.x*ASP*420.,p.y*1300.)+vec2(T*6.,T*1.5));vec3 sk2=mix(SKYHOR,SKYTOP,.35)*(1.-.6*NIGHT);\n"
     "   c=mix(c,mix(c,sk2,.3),k*.7)+(fz-.5)*.07*k;\n"
     "   float z2=1./(max(p.y-WTOP,0.)+.06);c*=1.+wa*(1.-pd2)*(.018+.02*WIND)*sin(z2*1.6-T*(.45+.4*WIND)+p.x*1.5);}\n"
     "  // 12-19 the rainbow mirrored in the back of the pond"),
]
with open(p, "r+", encoding="utf-8") as f:
    s = f.read()
    for old, new in PAIRS:
        if new in s:
            continue
        assert s.count(old) == 1, (old[:70], s.count(old))
        s = s.replace(old, new)
    f.seek(0); f.write(s); f.truncate()
print("patched", p)
