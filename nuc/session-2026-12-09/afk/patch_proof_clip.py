# 12-09 afk #9: evidence card proof was cut mid-word at 319 chars; cut at the last space before 320 instead.
import pathlib
p = pathlib.Path.home() / "nuc-homelab/tickets-app/preview/graphs.js"
s = p.read_text()
old = 'esc(proof[2].length > 320 ? proof[2].slice(0, 319) + "…" : proof[2])'
new = 'esc(proof[2].length > 320 ? proof[2].slice(0, proof[2].lastIndexOf(" ", 319) > 200 ? proof[2].lastIndexOf(" ", 319) : 319) + "…" : proof[2])'
assert s.count(old) == 1, "pattern not found once"
(p.parent / "graphs.js.bak-proofclip-20261209").write_text(s)
p.write_text(s.replace(old, new))
print("patched")
