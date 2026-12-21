"""12-17: falling animation for tipped items, and the time block goes from 3 to 4 hours (Jason: resets every 4 h)."""
import pathlib, sys
w = pathlib.Path(sys.argv[1]); css = w / "themes/garden.css"; js = w / "garden.js"
css.write_text(css.read_text() + "\n/* 12-17 a light item tipping over in the rain (garden.js groundLayout) */\n"
               ".gaddon.gg.gfall { transition: transform 1.1s cubic-bezier(.55, 0, .85, .55); }\n")
s = js.read_text(); o = "  const BLOCK = 3 * 3600 * 1000;"; assert s.count(o) == 1
js.write_text(s.replace(o, "  const BLOCK = 4 * 3600 * 1000;   // 12-17 Jason: the garden changes every 4 hours")); print("ok")
