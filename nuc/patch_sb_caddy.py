#!/usr/bin/env python3
"""patch_sb_caddy.py - T1023 step 4 (2026-11-26 autopilot): make the Abyss sandbox Caddyfiles strip
X-Auth-Email / X-Auth-Level on every path EXCEPT the live @create path list, like live does.

Why: live strips the identity headers (Caddyfile.nuc request_header -X-Auth-Email) and only the @create
handle gets them back from forward_auth. The sandboxes passed the header on every path, so a route
missing from @create (B1: /api/owner-pin) still worked in tests but was 403 live.

Reads the @create line from the LIVE Caddyfile (read-only) so both lists start identical.
Usage: python3 patch_sb_caddy.py <live Caddyfile> <sandbox Caddyfile> [...]
Writes each sandbox file in place (caller backs up first). Idempotent: skips a file already patched.
"""
import re
import sys

MARK = "# T1023 step 4"


def live_paths(live):
    """Return the path list of the abyss @create matcher in the live Caddyfile (exactly one expected)."""
    hits = re.findall(r"^\s*@create path (.+)$", open(live).read(), re.M)
    hits = [h for h in hits if "/api/owner-pin" in h]
    if len(hits) != 1:
        sys.exit(f"expected 1 abyss @create line in {live}, found {len(hits)}")
    return hits[0].strip()


def patch(path, paths):
    """Insert the matcher + request_header strips at the top of the sandbox :80 site block."""
    text = open(path).read()
    if MARK in text:
        print(f"{path}: already patched")
        return
    block = (
        f"\t{MARK} (2026-11-26): strip the identity headers outside the live @create paths, like live.\n"
        "\t# Live strips X-Auth-Email/Level on every path; only @create gets them back from forward_auth.\n"
        "\t# Keep this list identical to the live @create line (sb.sh warns when they drift).\n"
        "\t@not_create not path " + paths + "\n"
        "\trequest_header @not_create -X-Auth-Email\n"
        "\trequest_header @not_create -X-Auth-Level\n"
    )
    new, n = re.subn(r"^:80 \{\n", lambda m: m.group(0) + block, text, count=1, flags=re.M)
    if n != 1:
        sys.exit(f"{path}: no ':80 {{' block found")
    new = new.replace("# does NOT strip X-Auth-Email: no sign-in here, the Playwright admin context sends it).",
                      "# strips X-Auth-Email outside the live @create paths since 2026-11-26 (T1023); no sign-in here,\n"
                      "# the Playwright admin context sends the header and it survives only on @create paths).")
    open(path, "w").write(new)
    print(f"{path}: patched")


if __name__ == "__main__":
    p = live_paths(sys.argv[1])
    for f in sys.argv[2:]:
        patch(f, p)
