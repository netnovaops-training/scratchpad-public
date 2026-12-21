"""2026-12-17: wire clip_auto (Auto + Options) into the Drop page (portal.page)."""
import pathlib
p = pathlib.Path("portal.py"); s = p.read_text()
assert "clip.js" not in s
a = '<form id="f3" action="share" method="post" enctype="multipart/form-data">'
assert s.count(a) == 1
s = s.replace(a, '<form id="f3" action="share" method="post" enctype="multipart/form-data" data-private="{\'1\' if email in PRIVATE_OK else \'0\'}">', 1)
b = '{site_assets.css_tag("portal.css")}'
assert s.count(b) == 1
s = s.replace(b, b + '\n{site_assets.css_tag("clip.css")}', 1)
c = '{site_assets.js_tag("magnet.js")}"""'
assert s.count(c) == 1
s = s.replace(c, '{site_assets.js_tag("magnet.js")}\n{site_assets.js_tag("clip.js")}"""', 1)
s = s.replace("import site_assets\n", "import site_assets\nimport clip_auto  # noqa: E402,F401  2026-12-17 registers clip.js / clip.css\n", 1)
p.write_text(s); print("ok")
