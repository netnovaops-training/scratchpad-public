"""12-21 Jason: "can PC have adjusted resolution and sizes for fonts and everything". PC widths only (phones
unchanged): everything in <main> scales together with CSS zoom, small grey help text gets bigger, home column wider."""
from pathlib import Path
CSS = {
 "static/index.html": "\n/* PC-SIZE-12-21 */@media (min-width:1000px){main{zoom:1.2;max-width:860px}.meta{font-size:16px}}"
                      "@media (min-width:1600px){main{zoom:1.35;max-width:900px}}",
 "static/find.html": "\n/* PC-SIZE-12-21 */@media (min-width:1000px){main{zoom:1.12;max-width:1180px}}"
                     "@media (min-width:1600px){main{zoom:1.25;max-width:1200px}}",
}
for f, add in CSS.items():
    p = Path(f); s = p.read_text()
    assert "PC-SIZE-12-21" not in s
    i = s.index("</style>")
    p.write_text(s[:i] + add + "\n" + s[i:]); print("patched", f)
