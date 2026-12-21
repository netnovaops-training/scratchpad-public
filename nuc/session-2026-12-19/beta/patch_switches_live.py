"""12-20 Jason "Make them live": the feature switches go into the live engine (/home, relax, afk branch).
Same hooks as beta/patch_switches.py (engine part only, no measuring code): ?off=a,b turns named features off,
window.Living.off is the shared set. With no ?off= nothing changes (PAWK uniform = 1 every frame).
Usage on the NUC: python3 patch_switches_live.py <living dir>   (edits in place, r+ / truncate)"""
import sys, pathlib
LV = pathlib.Path(sys.argv[1])


def patch(p, pairs):
    with open(p, "r+", encoding="utf-8") as f:
        s = f.read()
        for old, new in pairs:
            if new in s:
                continue
            assert s.count(old) == 1, (p.name, old[:70], s.count(old))
            s = s.replace(old, new)
        f.seek(0); f.write(s); f.truncate()
    print("patched", p)


def write(p, text):
    p.write_text(text, encoding="utf-8"); print("wrote", p)


OFFJS = 'const OFF = (window.Living && window.Living.off) || new Set();   // 12-20 switches (?off=)\n'

patch(LV / "living.js", [
    ("  const parts = {}, started = new Set();\n",
     "  const parts = {}, started = new Set();\n"
     "  // 12-20 switches: ?off=a,b turns named features off (parts read Living.off); captions = the notes part\n"
     "  const OFF = new Set((new URLSearchParams(location.search).get(\"off\") || \"\").split(\",\").filter(Boolean)), PART_OFF = { notes: \"captions\" };\n"),
    ("    if (!L || started.has(n)) return; started.add(n);",
     "    if (!L || started.has(n) || OFF.has(PART_OFF[n])) return; started.add(n);"),
    ("  window.Living = { part(n, fn) { parts[n] = fn; run(n); }, mount, get ctx() { return L; } };",
     "  window.Living = { part(n, fn) { parts[n] = fn; run(n); }, mount, get ctx() { return L; }, off: OFF };"),
    ("    const shower = (() => { if (/[?&]meteors=shower\\b/.test(location.search)) return SHOWERS[6];",
     "    const shower = (() => { if (OFF.has(\"meteors\")) return null; if (/[?&]meteors=shower\\b/.test(location.search)) return SHOWERS[6];"),
    ("const WT = sc.water_top ?? .26, depthS = gy =>",
     "const WT = sc.water_top ?? .26, depthS = OFF.has(\"dragonfly-depth\") ? () => 1 : gy =>"),
])

patch(LV / "living-sky.js", [
    ('Living.part("sky", LV => {\n', 'Living.part("sky", LV => {\n  ' + OFFJS),
    ("    let kind = Math.random();\n    if (kind >= .35 && flocks.some(f => f.raven))",
     "    let kind = OFF.has(\"ravens\") ? Math.random() * .35 : Math.random();\n    if (kind >= .35 && flocks.some(f => f.raven))"),
    ("  function sunCover(tr, L, H) {\n", "  function sunCover(tr, L, H) {\n    if (OFF.has(\"sun-cover\")) { sky.sunCover = 0; return 0; }\n"),
    ("  function eclipse(kind, L) {\n    let k = 0;\n", "  function eclipse(kind, L) {\n    let k = 0;\n    if (OFF.has(\"moon\")) return { k: 0, dir: 1 };\n"),
    ("const MIRROR = !/[?&]mirror=0\\b/.test(location.search),", "const MIRROR = !/[?&]mirror=0\\b/.test(location.search) && !OFF.has(\"mirror-live\"),"),
    ("    if (!calm && L.STORM < .5 && sky.rain < .6) { nextJet -= dt;", "    if (!calm && !OFF.has(\"jet\") && L.STORM < .5 && sky.rain < .6) { nextJet -= dt;"),
    ('"RB", "LUN", "MIR", "JET"])', '"RB", "LUN", "MIR", "JET", "PAWK"])'),
    ("gl.uniform4fv(U.RB, sky.bowG || [0, 0, 0, 1]); gl.uniform1f(U.LUN, sky.lunar || 0);",
     "gl.uniform4fv(U.RB, !OFF.has(\"reflect-sky\") && sky.bowG || [0, 0, 0, 1]); gl.uniform1f(U.LUN, OFF.has(\"reflect-sky\") ? 0 : sky.lunar || 0); gl.uniform1f(U.PAWK, OFF.has(\"catpaws\") ? 0 : 1);"),
])

patch(LV / "living-shader.js", [
    ("uniform vec4 MIR;", "uniform vec4 MIR;uniform float PAWK;   // 12-20 PAWK: cat's paws + swell on (1) / off (0, beta switch)\n"),
    (" return smoothstep(.62-.2*WIND,.78-.18*WIND,fbm(q*vec2(1.,.6)))*(.1+.9*WIND);}",
     " return smoothstep(.62-.2*WIND,.78-.18*WIND,fbm(q*vec2(1.,.6)))*(.1+.9*WIND)*PAWK;}"),
    ("c*=1.+wa*(1.-pd2)*(.018+.02*WIND)*sin(", "c*=1.+wa*(1.-pd2)*(.018+.02*WIND)*PAWK*sin("),
])

patch(LV / "addons" / "hang" / "addon.js", [
    ('        if (im._kind === "fruit") ripen(im);\n',
     '        if (im._kind === "fruit" && !(window.Living.off || new Set()).has("fruit-storm")) ripen(im);   // 12-20 switch\n'),
    ("    storm(stage, box);\n", "    if (!(window.Living.off || new Set()).has(\"fruit-storm\")) storm(stage, box);\n"),
])

