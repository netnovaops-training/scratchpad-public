"""12-21 Jason: "get rid of print settings ... let [me] handle admin features so the others don't worry about it".
The settings group shows only on /jason, renamed Admin; its cards were already Jason-only on the server."""
from pathlib import Path
p = Path("static/index.html"); s = p.read_text()
a = '<details class="group setup" id="g-setup"><summary>⚙️ Printer settings</summary>'
assert s.count(a) == 1
s = s.replace(a, '<details class="group setup" id="g-setup"><summary>⚙️ Admin (Jason)</summary>')
b = "html[data-dev=android] .only-pc,html[data-dev=pc] .only-android{display:none}"
assert s.count(b) == 1
s = s.replace(b, b + "\n#g-setup{display:none}html[data-who=Jason] #g-setup{display:block}   /* ADMIN-ONLY-12-21 */")
p.write_text(s); print("ok")
