"""12-17: swaps garden.js's grounding block for ground_v2.js (slot maps, size guards, drifts, night lights, stress),
adds ?g-scene=<name> and ?g-seed=<n> (pick a scene and a draw, for screenshots and the gallery), and the CSS for
colour turns and lit lights at night."""
import pathlib, sys
w = pathlib.Path(sys.argv[1]); js = w / "garden.js"; css = w / "themes/garden.css"
s = js.read_text(); new = pathlib.Path(sys.argv[2]).read_text()
a = s.index("  // ---------- 12-17 grounding"); b = s.index("  function scene() {")
s = s[:a] + new + s[b:]
o = "    const now = NOW(), h = now.getHours(), r = region(), s = season(now), blk = BLOCKNOW();\n"
assert s.count(o) == 1; s = s.replace(o, o.replace("blk = BLOCKNOW();", "blk = BLOCKNOW() + (+Q.get(\"g-seed\") || 0);"))
o = "    const whole = !xm && mode === \"scene\" && Array.isArray(g.man.scene) ? (() => {\n"
assert s.count(o) == 1
s = s.replace(o, o + "      const pin = Q.get(\"g-scene\"); if (pin && g.man.scene.includes(pin)) return pin;   // screenshots / gallery\n")
js.write_text(s)
c = css.read_text()
o1 = ".gaddon.gg { left: 0; top: 0; width: auto; transform: translate(-50%, -100%); filter: drop-shadow(0 4px 3px rgb(0 0 0 / .28)); }\n"
o2 = ".night .gaddon.gg { filter: brightness(.45) saturate(.7) drop-shadow(0 4px 3px rgb(0 0 0 / .28)); }\n"
assert c.count(o1) == 1 and c.count(o2) == 1
c = c.replace(o1, ".gaddon.gg { left: 0; top: 0; width: auto; transform: translate(-50%, -100%); filter: hue-rotate(var(--hue, 0deg)) drop-shadow(0 4px 3px rgb(0 0 0 / .28)); }\n")
c = c.replace(o2, ".night .gaddon.gg { filter: hue-rotate(var(--hue, 0deg)) brightness(.45) saturate(.7) drop-shadow(0 4px 3px rgb(0 0 0 / .28)); }\n"
  "/* 12-17 lanterns and fires stay bright after dark and glow */\n"
  ".gaddon.gg.lit { filter: drop-shadow(0 0 10px rgb(255 170 60 / .85)) drop-shadow(0 0 28px rgb(255 120 30 / .5)); }\n"
  ".night .gaddon.gg.lit { filter: brightness(1.05) drop-shadow(0 0 12px rgb(255 170 60 / .95)) drop-shadow(0 0 40px rgb(255 120 30 / .6)); }\n")
css.write_text(c); print("ok")
