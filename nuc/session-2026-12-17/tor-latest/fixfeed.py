"""Tor's downloads.json is deprecated (no version field); use download-linux-x86_64.json, which has "version" : "x"."""
import pathlib, re
FEED = "https://aus1.torproject.org/torbrowser/update_3/release/download-linux-x86_64.json"
EXPR = r"""sed -n 's/.*"version" *: *"\([0-9.]*\)".*/\1/p'"""
for f in ["/home/user/bin/tor-browser-update.sh", "/home/user/nuc-homelab/tor-browser/Dockerfile"]:
    p = pathlib.Path(f); s = p.read_text()
    s2 = re.sub(r"https://aus1\.torproject\.org/torbrowser/update_3/release/downloads\.json \| sed -n '[^']*'",
                lambda m: FEED + " | " + EXPR, s)
    assert s2 != s, f
    p.write_text(s2)
print("ok")
