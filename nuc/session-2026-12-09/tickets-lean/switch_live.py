"""switch_live.py (12-09, P2-UI-tickets-lean-optimize C7; Jason: switch). Live /tickets serves the lean files:
todo_api _APP_GET also lets img/*.webp and fonts/*.woff2 through; tickets_app's /beta/ branch serves them from ROOT.
The folder swap itself is done by the caller (preview -> preview-before-lean-20261209, lean copied to preview)."""
import pathlib, sys
L = pathlib.Path.home() / "learning-src"

def sub(path, old, new):
    s = path.read_text()
    if s.count(old) != 1:
        sys.exit(f"REFUSED: {path.name}: target not found once: {old[:70]!r}")
    path.write_text(s.replace(old, new, 1))

sub(L / "todo_api.py", r'|img/[^/]+\.jpg)")', r'|img/[^/]+\.(?:jpg|webp)|fonts/[^/]+\.woff2)")   # 12-09 lean live: + webp, woff2')
sub(L / "tickets_app.py", '''    elif _IMG.fullmatch(name):
        p, ctype = ROOT / name, "image/jpeg"
    else:''', '''    elif _IMG.fullmatch(name):
        p, ctype = ROOT / name, "image/jpeg"
    elif _IMGW.fullmatch(name):   # 12-09 lean build went live (Jason): WebP cards + self-hosted fonts
        p, ctype = ROOT / name, "image/webp"
    elif _FONT.fullmatch(name):
        p, ctype = ROOT / name, "font/woff2"
    else:''')
c = pathlib.Path.home() / "nuc-homelab/web/Caddyfile.nuc"
s = c.read_text(); old = r"^/lean/(img|fonts)/[a-z0-9-]+\.(webp|woff2)$"
if s.count(old) != 2:
    sys.exit("REFUSED: Caddy regex not found twice")
with open(c, "w") as f:   # same inode (caddy-nuc bind mount)
    f.write(s.replace(old, r"^/(lean/)?(img|fonts)/[a-z0-9-]+\.(webp|woff2)$"))
print("ok")
