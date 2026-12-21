"""screen.css: corner clock + weather line get a tighter dark edge and a wider dark glow (read 1:1 on bright day sky
in the Settings preview, 12-20 audit). screen.js: sound URLs carry ?v so browsers fetch the re-encoded files."""
import sys
css, js = sys.argv[1], sys.argv[2]
s = open(css).read(); a = "text-shadow: 0 1px 8px rgba(0,0,0,.7); pointer-events: none; }"
assert s.count(a) == 1
s = s.replace(a, "text-shadow: 0 1px 2px rgba(0,0,0,.85), 0 0 10px rgba(0,0,0,.7), 0 0 24px rgba(0,0,0,.45); pointer-events: none; }   /* 12-20 readable on bright sky */")
open(css, "w").write(s)
s = open(js).read(); a = 'a.src = MEDIA + "sounds-st/" + name + ".opus";'
assert s.count(a) == 1
s = s.replace(a, 'a.src = MEDIA + "sounds-st/" + name + ".opus?v=20261220";   // 12-20 re-encoded 48/64 kbps')
open(js, "w").write(s); print("ok")
