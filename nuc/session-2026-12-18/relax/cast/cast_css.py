"""12-18 always-visible Cast button styles (replaces the google-cast-launcher rules) in screen-tv.css, in place."""
import sys
p = sys.argv[1]; s = open(p, encoding="utf-8").read()
old = [l for l in s.splitlines(True) if l.startswith(".castBtn")]
assert len(old) == 3, old
new = """.castBtn { display: inline-flex; align-items: center; gap: .35rem; min-width: 44px; min-height: 44px; padding: 0 .7rem;
  border: 1px solid currentColor; border-radius: 22px; background: transparent; color: inherit; font: inherit; cursor: pointer; }
.castBtn svg { width: 22px; height: 22px; }
.castBtn.on { color: #9fd27a; }
.castBtn:focus-visible { outline: 3px solid #9fd27a; outline-offset: 2px; }
.castNote { font-size: .85rem; opacity: .85; max-width: 22rem; }
.castNote:empty { display: none; }
"""
s = s.replace("".join(old), new) if "".join(old) in s else None
assert s, "not contiguous"
with open(p, "r+", encoding="utf-8", newline="") as f:
    f.seek(0); f.write(s); f.truncate()
print("ok")
