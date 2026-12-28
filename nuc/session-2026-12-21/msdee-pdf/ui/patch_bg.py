"""12-21 Jason: "make casey's background Japanese cats and dogs and mine cyber artifacts so we know which is which".
Faint SVG tiles (like Mom's flowers) on index.html + find.html, picked by html[data-who]."""
import urllib.parse
from pathlib import Path
z = urllib.parse.quote(Path("bg_zee.svg").read_text(), safe="/:=' ")
j = urllib.parse.quote(Path("bg_jason.svg").read_text(), safe="/:=' ")
for f in ("static/index.html", "static/find.html"):
    p = Path(f); s = p.read_text()
    a = "html[data-who=Jason] body{background-image:none}"
    assert s.count(a) == 1, f
    s = s.replace(a, f"html[data-who=Jason] body{{background-image:url(\"data:image/svg+xml,{j}\")}}\n"
                     f"html[data-who=Zanetta] body{{background-image:url(\"data:image/svg+xml,{z}\")}}   /* BG-12-21 cats+dogs / cyber */")
    p.write_text(s); print("patched", f)
