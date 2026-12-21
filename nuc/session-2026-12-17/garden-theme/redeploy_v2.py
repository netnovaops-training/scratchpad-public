"""12-17 second pass: swap in the newer ground_v2.js block (colour variations, light and saturation on drift copies),
put Stitched back as a choice labelled "(test)" (Jason: keep it, still building it, animate it with weather), and add
--sat/--bri to the item filter."""
import pathlib, sys
w = pathlib.Path(sys.argv[1]); js = w / "garden.js"; css = w / "themes/garden.css"
s = js.read_text(); new = pathlib.Path(sys.argv[2]).read_text()
a = s.index("  // ---------- 12-17 grounding"); b = s.index("  function scene() {"); s = s[:a] + new + s[b:]
for o, n in (('    return "scene";   // 12-17: Stitched hidden (no ground in it); the old saved choice is ignored\n',
              '    let v = null; try { v = localStorage.getItem(STYLE_KEY); } catch (e) { /* private mode */ }\n'
              '    return v === "layers" ? v : "scene";   // 12-17: Pre-rendered by default; Stitched is a test choice\n'),
             ('      box.hidden = true;   // 12-17: chooser hidden with Stitched; kept so the place box has its anchor\n', ''),
             ('["layers", "Stitched"]', '["layers", "Stitched (test)"]')):
    assert s.count(o) == 1, o[:40]; s = s.replace(o, n)
js.write_text(s)
c = css.read_text(); o = "filter: hue-rotate(var(--hue, 0deg)) drop-shadow"
assert c.count(o) == 1; c = c.replace(o, "filter: hue-rotate(var(--hue, 0deg)) saturate(var(--sat, 1)) brightness(var(--bri, 1)) drop-shadow")
css.write_text(c); print("ok")
