"""12-19: harden merge_livetv.py after the commit security review.
1. Only http/https URLs whose host resolves to public addresses are fetched, followed on redirect,
   or written into channels.m3u (third-party playlists must not point Jellyfin/NUC at the LAN).
2. Source downloads are capped (60 MB raw, 300 MB after gunzip) instead of unbounded.
Run on the NUC: python3 patch_livetv_safety.py ~/nuc-homelab/livetv/merge_livetv.py
"""
import sys
from pathlib import Path

p = Path(sys.argv[1])
s = p.read_text()
assert "def safe_url" not in s, "already patched"

old_fetch = '''def fetch(url):
    """Bytes of url (gunzipped when it is gzip); raises on HTTP errors and timeouts."""
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=120) as r:
        data = r.read()
    return gzip.decompress(data) if data[:2] == b"\\x1f\\x8b" else data
'''
new_fetch = '''MAX_RAW = 60_000_000      # 12-19 security review: no unbounded downloads
MAX_UNZIPPED = 300_000_000


def safe_url(u):
    """True only for http(s) URLs whose host resolves to public addresses (no LAN, loopback, Tailscale)."""
    try:
        parts = urllib.parse.urlsplit(u)
        if parts.scheme not in ("http", "https") or not parts.hostname:
            return False
        infos = socket.getaddrinfo(parts.hostname, parts.port or (443 if parts.scheme == "https" else 80))
        return bool(infos) and all(ipaddress.ip_address(i[4][0].split("%")[0]).is_global for i in infos)
    except (ValueError, OSError):
        return False


class _SafeRedirect(urllib.request.HTTPRedirectHandler):
    """Refuse redirects to non-public or non-http targets."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not safe_url(newurl):
            raise urllib.error.URLError(f"unsafe redirect refused: {newurl[:80]}")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


OPENER = urllib.request.build_opener(_SafeRedirect)


def open_safe(req, timeout):
    """urlopen through OPENER after checking the first URL too."""
    if not safe_url(req.full_url):
        raise urllib.error.URLError(f"unsafe url refused: {req.full_url[:80]}")
    return OPENER.open(req, timeout=timeout)


def fetch(url):
    """Bytes of url (gunzipped when it is gzip), size-capped; raises on HTTP errors, timeouts, unsafe URLs."""
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with open_safe(req, 120) as r:
        data = r.read(MAX_RAW + 1)
    if len(data) > MAX_RAW:
        raise ValueError(f"download over {MAX_RAW} bytes")
    if data[:2] != b"\\x1f\\x8b":
        return data
    d = zlib.decompressobj(16 + zlib.MAX_WBITS)
    out = d.decompress(data, MAX_UNZIPPED + 1)
    if len(out) > MAX_UNZIPPED or d.unconsumed_tail:
        raise ValueError(f"gunzipped size over {MAX_UNZIPPED} bytes")
    return out
'''
assert old_fetch in s, "fetch() not found as expected"
s = s.replace(old_fetch, new_fetch)

old_get = "        with urllib.request.urlopen(urllib.request.Request(u, headers=h), timeout=12) as r:"
assert old_get in s
s = s.replace(old_get, "        with open_safe(urllib.request.Request(u, headers=h), 12) as r:")

s = s.replace("import urllib.parse\n", "import ipaddress\nimport socket\nimport urllib.error\nimport urllib.parse\n", 1)
s = s.replace("import sys\n", "import sys\nimport zlib\n", 1)

old_row = '        rows.append(c["url"])'
assert s.count(old_row) == 1
# belt and braces: never write an unsafe URL even if it skipped the test-play
old_loop = "    for c in chans:\n        rows.append(f'#EXTINF"
assert s.count(old_loop) == 1
s = s.replace(old_loop, "    for c in chans:\n        if not safe_url(c[\"url\"]):   # never hand Jellyfin a LAN/odd URL\n            continue\n        rows.append(f'#EXTINF")
p.write_text(s)
print("patched")
