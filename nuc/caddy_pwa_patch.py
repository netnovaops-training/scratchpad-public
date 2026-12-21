"""caddy_pwa_patch.py - drop. site: serve the app manifest and icons WITHOUT sign-in (2026-11-18).

Found 11-18: /manifest.webmanifest and the icons answered 303 -> /auth to anyone not signed in. Chrome fetches
the manifest WITHOUT cookies (no crossorigin="use-credentials"), and Android's installer fetches the icons
from Google's servers, so the phone never saw the app and "Atomic Share" never reached the share sheet.
These four paths are public: no personal data, only name, colours, icons and the share form's field names.
Everything else (the page, /share, /upload) stays behind forward_auth. Writes Caddyfile.nuc.new; the caller
validates it and copies it over the live file with `cat >` (bind-mounted: keep the inode). Idempotent.
"""
import pathlib
import sys

live = pathlib.Path("/home/user/nuc-homelab/web/Caddyfile.nuc")
s = live.read_text()
if "@pwa_public" in s:
    sys.exit("already patched")
start = s.index("drop.home.example.net:8543 {")
anchor = "\thandle /__sso* {"
i = s.index(anchor, start)
block = ('\t# App manifest + icons are public (caddy_pwa_patch.py 11-18): Chrome fetches the manifest without\n'
         '\t# cookies and Android fetches icons from Google, so behind sign-in the phone could not install it.\n'
         '\t@pwa_public path /manifest.webmanifest /icon.svg /icon-192.png /icon-512.png\n'
         '\thandle @pwa_public {\n'
         '\t\treverse_proxy 192.168.1.86:8100 {\n'
         '\t\t\timport appproxy\n'
         '\t\t}\n'
         '\t}\n\n')
s = s[:i] + block + s[i:]
pathlib.Path("/home/user/nuc-homelab/web/Caddyfile.nuc.new").write_text(s)
print("wrote Caddyfile.nuc.new")
