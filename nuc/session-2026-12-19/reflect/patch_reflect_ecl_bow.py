"""12-19 reflection gaps 1 + 3 (ticket P2-UI-living-scenes-water-reflects-every-sky), beta engine first.

1. Lunar eclipse: the moon's reflection (glint + disc) turns copper and dims with sky.lunar, like the sky moon.
3. Rainbow: the bow is mirrored faintly in the back of the pond (same mirror line as the clouds),
   drawn analytically in the shader (no extra texture unit: all 9 are in use).
   ?bow=1 forces a rainbow for checks.
(2. solar eclipse in the glitter is already there: SUN.z * (1 - .9 * sky.solar).)

Usage on the NUC: python3 patch_reflect_ecl_bow.py <living dir>   (edits in place, r+ / truncate)
"""
import sys, pathlib

d = pathlib.Path(sys.argv[1])


def patch(name, pairs):
    p = d / name
    with open(p, "r+", encoding="utf-8") as f:
        s = f.read()
        for old, new in pairs:
            if new in s:
                continue
            assert s.count(old) == 1, (name, old[:60], s.count(old))
            s = s.replace(old, new)
        f.seek(0); f.write(s); f.truncate()
    print("patched", p)


SH_DECL_OLD = "varying vec2 v;\n"
SH_DECL_NEW = "varying vec2 v;\nuniform vec4 RB;uniform float LUN;   // 12-19 rainbow (k*side, cx, cy, R) + lunar eclipse 0..1\n"

GLINT_OLD = "L+=vec3(.8,.86,1.)*MOON.z*surf*mc*sp*1.4;"
GLINT_NEW = ("vec3 mcol=mix(vec3(.8,.86,1.),vec3(.78,.36,.2),smoothstep(.55,1.,LUN));float mdim=1.-.8*LUN;   // 12-19 copper in an eclipse\n"
             "  L+=mcol*MOON.z*mdim*surf*mc*sp*1.4;")
DISC_OLD = "L+=vec3(.86,.89,.96)*lit*MOON.z*wa*(1.-smoothstep(.8,1.,r))*.9;}"
DISC_NEW = "L+=mix(vec3(.86,.89,.96),vec3(.74,.3,.15),smoothstep(.55,1.,LUN))*max(lit,smoothstep(.5,1.,LUN))*MOON.z*mdim*wa*(1.-smoothstep(.8,1.,r))*.9;}"

GAL_OLD = "  // 12-18 the Milky Way mirrored in the back of the pond"
GAL_NEW = ("  // 12-19 the rainbow mirrored in the back of the pond (same mirror line as the clouds), red outside like the sky one\n"
           "  if(abs(RB.x)>.01){float ry=clamp(HZ*(1.-clamp((p.y-WTOP)/(.3*(1.-WTOP)),0.,1.)),0.,HZ);vec2 rq=vec2(p.x,ry)+wo*vec2(1.,3.);\n"
           "   float rd=length(vec2((rq.x-RB.y)*ASP,rq.y-RB.z)),rt=(RB.w-rd)/(RB.w*.11);\n"
           "   if(rt>0.&&rt<1.){float u=clamp(((rq.x-RB.y)*ASP/RB.w+1.)*.5,0.,1.),fa=RB.x>0.?1.-u*.9:.1+u*.9;\n"
           "    vec3 rc=clamp(abs(fract(rt*.78+vec3(0.,2./3.,1./3.))*6.-3.)-1.,0.,1.);\n"
           "    c+=rc*(1.-c)*sin(rt*3.1416)*abs(RB.x)*fa*.6*wa*bk*smoothstep(.35,.6,lumw);}}   // trees in front hide it\n"
           + GAL_OLD)

patch("living-shader.js", [(SH_DECL_OLD, SH_DECL_NEW), (GLINT_OLD, GLINT_NEW), (DISC_OLD, DISC_NEW), (GAL_OLD, GAL_NEW)])

SKY_PAIRS = [
    ('"GAL", "FLASH"])', '"GAL", "FLASH", "RB", "LUN"])'),
    ("    const want = (fresh || light) && alt > .02",
     "    sky.bowG = null;   // 12-19 geometry for the pond reflection, set below when a bow shows\n"
     "    const want = (/[?&]bow=1\\b/.test(location.search) && alt > .02) || (fresh || light) && alt > .02"),
    ("    sky.bow = k;   // read by the check scripts",
     "    sky.bow = k;   // read by the check scripts\n"
     "    sky.bowG = [k * bowSide, cx / w, (cy / H * ROWS() - EXR()) / sc.h, R / H * ROWS() / sc.h];   // strip px -> photo fractions"),
    ("gl.uniform4fv(U.MOON, L.MOON);",
     "gl.uniform4fv(U.MOON, L.MOON); gl.uniform4fv(U.RB, sky.bowG || [0, 0, 0, 1]); gl.uniform1f(U.LUN, sky.lunar || 0);"),
]
patch("living-sky.js", SKY_PAIRS)
