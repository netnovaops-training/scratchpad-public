"""Swap garden.js's grounding block (from '// ---------- 12-17 grounding' to the sky-layers block) for ground_v2.js."""
import pathlib, sys
js = pathlib.Path(sys.argv[1]); s = js.read_text(); new = pathlib.Path(sys.argv[2]).read_text()
a = s.index("  // ---------- 12-17 grounding"); b = s.index("  // ---------- 12-17 time-of-day light")
js.write_text(s[:a] + new + s[b:]); print("ok")
