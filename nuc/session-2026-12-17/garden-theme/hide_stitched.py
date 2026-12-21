"""12-17 (Jason's phone screens: bushes in the sky): Stitched mode puts cut-outs on a sky photo with no ground, so it
can't place anything right. Hidden: Pre-rendered always, Stitched only with ?g-mode=layers (for testing)."""
import pathlib, sys
p = pathlib.Path(sys.argv[1]); s = p.read_text()
a = '    let v = null; try { v = localStorage.getItem(STYLE_KEY); } catch (e) { /* private mode */ }\n    return v === "scene" || v === "layers" ? v : (g.man && g.man.mode) || "scene";\n'
b = '    return "scene";   // 12-17: Stitched hidden (no ground in it); the old saved choice is ignored\n'
c = '      themes.after(box);\n'
d = '      box.hidden = true;   // 12-17: chooser hidden with Stitched; kept so the place box has its anchor\n      themes.after(box);\n'
for o, n in ((a, b), (c, d)):
    assert s.count(o) == 1, o[:40]; s = s.replace(o, n)
p.write_text(s); print("ok")
