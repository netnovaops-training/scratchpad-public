"""12-19 Jason: "the birds dont make a reflection" + plane "that leaves a reflection in the pond" + "I'll need the
mechanics that work across other backgrounds" + ticket item 0 (live treeline instead of the photo's baked one).

One mechanism for every water scene: the sky engine already paints one hidden canvas V (strip + the photo's sky rows)
holding sky colour, sun, moon, rainbow, clouds, Milky Way, stars, birds, planes and the drawn treeline, tinted. A small
copy of it goes to texture unit 8 (was the Milky Way picture, which V already carries) ~15 times a second, and the
water mirrors it about the far shore (scene.json "mirror_y", default water_top), rippled, strongest at the back
(grazing angle). Replaces: the cloud-only sky band, the separate Milky Way + rainbow + moon-disc reflections.
GPUs with 8 texture units keep the old reflection (unit 8 is not there).
?mirror=0 turns it off for comparisons.

Usage on the NUC: python3 patch_mirror_sky.py <living dir>   (edits in place, r+ / truncate)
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
            assert s.count(old) == 1, (name, old[:70], s.count(old))
            s = s.replace(old, new)
        f.seek(0); f.write(s); f.truncate()
    print("patched", p)


SH = [
    ("uniform vec4 RB;uniform float LUN;",
     "uniform vec4 RB;uniform float LUN;uniform vec4 MIR;   // MIR = mirror line y, V row of photo y 0, V rows per photo height, on"),
    # old cloud band only when the live mirror is off
    ("  if(skyw>.01){", "  if(skyw>.01&&MIR.w<.5){"),
    # the live mirror, right after the old band
    ("  // 12-19 the rainbow mirrored in the back of the pond",
     "  // 12-19 live mirror of the whole drawn sky + treeline (G = small copy of the sky canvas): birds, planes, rainbow,\n"
     "  // moon, clouds and the far trees all reflect, rippled. Far water mirrors almost fully, near water less (fresnel).\n"
     "  if(MIR.w>.5&&wa>.01){float ym=2.*MIR.x-p.y;vec2 mq=vec2(p.x+wo.x*1.5,MIR.y+(ym+wo.y*3.)*MIR.z);\n"
     "   mq.y=clamp(mq.y,.002,.998);vec4 mr=(texture2D(G,mq)*2.+texture2D(G,mq+vec2(.004,0.))+texture2D(G,mq-vec2(.004,0.)))*.25;\n"
     "   float dn=clamp((p.y-MIR.x)/(1.-MIR.x),0.,1.),fr=mix(.9,.45,smoothstep(0.,.7,dn));\n"
     "   c=mix(c,mr.rgb*vec3(.84,.88,.9),wa*fr*mr.a);}\n"
     "  // 12-19 the rainbow mirrored in the back of the pond"),
    ("  if(abs(RB.x)>.01){", "  if(abs(RB.x)>.01&&MIR.w<.5){"),
    ("  if(GAL>.01){float gy=", "  if(GAL>.01&&MIR.w<.5){float gy="),
    # moon disc: the mirror carries the moon itself
    ("  if(r<1.){float f=abs(MOON.w)", "  if(r<1.&&MIR.w<.5){float f=abs(MOON.w)"),
]
patch("living-shader.js", SH)

SK = [
    ('"GAL", "FLASH", "RB", "LUN"])', '"GAL", "FLASH", "RB", "LUN", "MIR"])'),
    # build + upload the mirror copy after each band draw (max ~15 per second)
    ("    if (band && (!band.drawn || ts - band.drawn > (calm ? 3000 : 33))) { drawBand(L, ts / 1000); band.drawn = ts; }",
     "    if (band && (!band.drawn || ts - band.drawn > (calm ? 3000 : 33))) { drawBand(L, ts / 1000); band.drawn = ts;\n"
     "      if (MIRROR && (!mirT || ts - mirT > 66)) { mirT = ts; mirrorPut(); } }"),
    ("  function drawBand(L, T) {",
     "  // 12-19 live pond mirror: a small copy of the drawn sky (V) on texture unit 8, mirrored by the water shader\n"
     "  const MIRROR = !/[?&]mirror=0\\b/.test(location.search), MR = document.createElement(\"canvas\"); let mirT = 0, mirG = null;\n"
     "  function mirrorPut() {\n"
     "    const V = E[2]; if (!mirG || !mirG.ph || !V.width || !V.height || !G.length || !G.every(g => g.nine)) return;\n"
     "    const mw = Math.min(384, V.width), mh = Math.max(2, Math.round(V.height * mw / V.width));\n"
     "    if (MR.width !== mw || MR.height !== mh) { MR.width = mw; MR.height = mh; }\n"
     "    const m = MR.getContext(\"2d\"); m.globalCompositeOperation = \"copy\"; m.drawImage(V, 0, 0, mw, mh);\n"
     "    for (const g of G) g.put(8, MR);\n"
     "    const bt = V.height - mirG.ph;   // V rows: strip (bt) then the photo's sky rows (ph = sky_photo_rows)\n"
     "    sky.mirror = [sc.mirror_y ?? WTOP, bt / V.height, mirG.ph * sc.h / ((sc.sky_photo_rows || 1) * V.height), 1];\n"
     "  }\n"
     "  function drawBand(L, T) {"),
    ("    const ph = px ? Math.max(1, Math.round(bt * PR)) : 0, H = bt + ph;",
     "    const ph = px ? Math.max(1, Math.round(bt * PR)) : 0, H = bt + ph; mirG = { ph };"),
    ("gl.uniform1f(U.LUN, sky.lunar || 0);",
     "gl.uniform1f(U.LUN, sky.lunar || 0); gl.uniform4fv(U.MIR, sky.mirror || [0, 0, 1, 0]);"),
    # unit 8 now holds the mirror: the separate Milky Way reflection is off while it runs
    ("gl.uniform1f(U.GAL, hasGx ?", "gl.uniform1f(U.GAL, hasGx && !sky.mirror ?"),
]
patch("living-sky.js", SK)
