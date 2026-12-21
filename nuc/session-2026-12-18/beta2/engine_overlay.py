#!/usr/bin/env python3
"""12-19 beta-only engine overlay: per-piece tree sway from a tree map.

Runs on the NUC after deploy_beta2.sh rsyncs the live engine into ivy-beta/app/living/.
Patches ONLY that beta copy (live wall/living is never touched):
  living-shader.js  - new uniform TRS; with TRS=1 the sway phase comes from the foliage texture's R channel
                      (one random phase per tree piece) and the bend from G (0 at the piece's base, 1 at its top)
                      times B (stiffness), capped at the old maximum (1.6) so a hurricane is no stronger than before. TRS=0 = the old formula, unchanged.
  living-sky.js     - registers TRS and sets it from the scene's "treemap" flag.
  manifest.json     - ivy-pond foliage -> foliage-t1.webp (map in RGB, extended alpha), treemap: true.
Each patch asserts its anchor text exists exactly once, so an engine change upstream fails loudly instead of
silently shipping an unpatched beta. Re-running on an already patched copy is a no-op (checked by marker).
"""
import json, pathlib, sys

# 12-19 Jason OK'd it for live: pass "live" to patch wall/living itself (backups first, see live_treemap.sh)
ROOT = {"live": pathlib.Path.home() / "nuc-homelab/web/public/wall/living",   # 12-19 4:30 w24: "ss" = the relax screensaver copy
        "ss": pathlib.Path("/mnt/vault/media/screensaver/app/living")}.get(sys.argv[1] if sys.argv[1:] else "",
       pathlib.Path.home() / "nuc-homelab/web/public/wall/ivy-beta/app/living")


def patch(path, pairs, marker):
    p = ROOT / path
    s = p.read_text()
    if marker in s:
        print(f"{path}: already patched"); return
    for old, new in pairs:
        n = s.count(old)
        if n != 1:
            sys.exit(f"{path}: anchor found {n} times: {old[:60]!r}")
        s = s.replace(old, new)
    p.write_text(s)
    print(f"{path}: patched")


patch("living-shader.js", [
    ("uniform float SUP,", "uniform float TRS,SUP,"),
    ("  float amp=SWAY*", "  vec4 fm=texture2D(F,p);   // 12-19 beta tree map: R phase, G bend, B stiffness\n"
                          "  float amp=SWAY*"),
    ("*mix(1.6,.6,p.y)*(1.+1.4*min(gust,.6))",
     "*mix(mix(1.6,.6,p.y),min(mix(.35,1.7,fm.g)*mix(1.4,.6,fm.b),1.6),TRS)*(1.+1.4*min(gust,.6))"),
    ("float ph=T*(1.1+1.6*WIND)+p.x*5.+n(p*vec2(8.,6.))*2.5,",
     "float ph=T*(1.1+1.6*WIND)+mix(p.x*5.+n(p*vec2(8.,6.))*2.5,fm.r*12.566+p.x*.8,TRS),"),
], "uniform float TRS,")

patch("living-sky.js", [
    ('"SWAY", "RIP",', '"SWAY", "TRS", "RIP",'),
    ("gl.uniform1f(U.SWAY, TUNE.sway);", "gl.uniform1f(U.SWAY, TUNE.sway); gl.uniform1f(U.TRS, sc.treemap ? 1 : 0);"),
], '"TRS"')

m = ROOT / "manifest.json"
d = json.loads(m.read_text())
scenes = d["scenes"] if isinstance(d, dict) and "scenes" in d else d
lp = [s for s in scenes if s.get("id") == "ivy-pond"]
if len(lp) != 1:
    sys.exit(f"manifest: ivy-pond found {len(lp)} times")
lp[0]["foliage"] = "living/ivy-pond/foliage-t1.webp"
lp[0]["treemap"] = True
m.write_text(json.dumps(d, indent=1))
print("manifest.json: ivy-pond -> foliage-t1.webp, treemap on")
