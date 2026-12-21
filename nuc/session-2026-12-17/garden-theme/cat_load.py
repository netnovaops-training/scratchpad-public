"""12-17: load garden/items.json (the hand-edited item catalogue) next to the manifest."""
import pathlib, sys
js = pathlib.Path(sys.argv[1]); s = js.read_text()
o = "      if (r.ok) g.man = await r.json();\n"; assert s.count(o) == 1
s = s.replace(o, o + '      try { const c = await fetch(BASE + "items.json", { cache: "no-cache", credentials: "same-origin" }); if (c.ok) g.cat = await c.json(); }\n'
                     '      catch (e) { /* no catalogue: the manifest list is used */ }\n')
js.write_text(s); print("ok")
