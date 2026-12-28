"""patch_icon.py - Abyss gets the new Novashare icon (purple black-hole video frame, 2026-12-21).
Run on the NUC from ~/nuc-homelab. Backs up every touched file to ~/archive/2026-12-21/<name>.before-abyss-icon.
Writes abyss/static/icon-{32,192,512}.png from intake/icons_png_horizon.py, makes album.py serve them, replaces
the CSS-drawn orange-ring .hole with the picture, and adds <link rel=icon> to every Abyss page."""
import importlib.util, os, pathlib, re, shutil

ROOT = pathlib.Path.home() / "nuc-homelab"
ARC = pathlib.Path.home() / "archive" / "2026-12-21"
ARC.mkdir(parents=True, exist_ok=True)

def backup(p):
    dst = ARC / (p.name + ".before-abyss-icon")
    if not dst.exists():
        shutil.copy2(p, dst)

spec = importlib.util.spec_from_file_location("hz", ROOT / "intake" / "icons_png_horizon.py")
hz = importlib.util.module_from_spec(spec); spec.loader.exec_module(hz)
st = ROOT / "abyss" / "static"
for px in (32, 192, 512):
    data = getattr(hz, f"ICON_{px}")
    if isinstance(data, str):
        import base64; data = base64.b64decode(data)
    assert data[:8] == b"\x89PNG\r\n\x1a\n", px
    (st / f"icon-{px}.png").write_bytes(data)

# album.py: serve the files instead of drawing the old hole.
ap = ROOT / "abyss" / "album.py"; backup(ap)
s = ap.read_text()
start = s.index("_icons: dict = {}")
end = s.index('@router.get("/album/icon-{px}.png")')
new = '''_icons: dict = {}


def _icon(px: int) -> bytes:
    """The Abyss app icon = the Novashare icon (one purple frame of the black-hole video, 2026-12-21; Jason: "the
    old red black hole needs the new icon"). PNGs copied from intake/icons_png_horizon.py into static/ by
    patch_icon.py; read once per size and kept in memory."""
    if px not in _icons:
        with open(os.path.join(core.STATIC, f"icon-{px}.png"), "rb") as f:
            _icons[px] = f.read()
    return _icons[px]


'''
s = s[:start] + new + s[end:]
s = s.replace("if px not in (192, 512):", "if px not in (32, 192, 512):")
ap.write_text(s)

# app.py open list: allow icon-32 too (public like the others).
pp = ROOT / "abyss" / "app.py"; backup(pp)
s = pp.read_text()
old = r'icon-(192|512)\.png)$")'
assert old in s
pp.write_text(s.replace(old, r'icon-(32|192|512)\.png)$")'))

# abyss.css: the hole becomes the picture.
cp = st / "abyss.css"; backup(cp)
s = cp.read_text()
s2 = re.sub(r"\.hole\{[^}]*\}\n\.hole::before\{[^}]*\}\n\.hole::after\{[^}]*\}\n",
            ".hole{width:72px;height:72px;margin:0 0 18px;border-radius:18px;background:#07050d url(/album/icon-192.png) center/cover no-repeat;\n"
            "  box-shadow:0 0 28px 4px rgba(179,136,255,.28)}\n", s, count=1)
assert s2 != s, "hole css not found"
cp.write_text(s2)

# Icon links on every page that lacks one.
LINK = '<link rel="icon" href="/album/icon-32.png" sizes="32x32">\n<link rel="icon" href="/album/icon-192.png" sizes="192x192">\n<link rel="apple-touch-icon" href="/album/icon-192.png">\n'
pages = [st / n for n in ("send.html", "view.html", "sview.html", "aview.html", "album.html", "shares.html")]
pages.append(ROOT / "abyss" / "direct" / "static" / "d.html")
for p in pages:
    backup(p); s = p.read_text()
    s = re.sub(r'<link rel="icon" href="/album/icon-192.png">\n', "", s)
    if 'rel="icon"' not in s:
        i = s.index("<title>")
        s = s[:i] + LINK + s[i:]
    p.write_text(s)
print("patched", len(pages), "pages")
