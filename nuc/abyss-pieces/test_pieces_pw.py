#!/usr/bin/env python3
"""test_pieces_pw.py - T1084 step 3 (autopilot 2026-11-29): big Abyss uploads in pieces, in real Chrome (Playwright).

Runs on the PC against the PIECES sandbox, whose Caddy refuses any request body over 100 MB like Cloudflare Free:

    ssh server@100.64.0.10 bash ~/sandbox/abyss-pieces-sb/sb.sh up
    python test_pieces_pw.py              (opens its own ssh tunnel for 18342)

WHY a sandbox cap and not the real tunnel name: the sandbox has no public name, and giving it one would be a new
public door (house rule: no new exposure). The 100 MB Caddy cap gives the same refusal the .com gives (proved by
check 1); the real .com check is one upload after the swap (step 4).

Checks: 1) a one-request 150 MB POST is refused (413) by the sandbox cap = the problem reproduced; 2) a 190 MB video
from /new makes a one-time link through /api/up in 32 MB pieces, never POST /api/items, even with one piece cut off
mid-way (resume via GET offset); 3) the stored blob decrypts (AES-GCM, key from the link) to the original bytes;
4) a 1 MB photo still uses the one-request POST; 5) a 250 MB pick is refused on the page ("over 200 MB"), nothing sent;
6) (T1084 step 3, 2026-11-29) a 190 MB SHAREABLE link goes through /api/up with target share (pieces.js), never one
POST /api/share/<sid>/item, and the stored ciphertext has the exact expected size; 7) no page errors.
"""
import hashlib
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import time

from playwright.sync_api import sync_playwright

NUC = "server@100.64.0.10"
AB = "http://127.0.0.1:18342"
ADMIN = "pw@example.test"
MB = 1048576
fails = 0


def check(name, cond, extra=""):
    """Print one PASS/FAIL line and count failures."""
    global fails
    fails += not cond
    print(("PASS " if cond else "FAIL ") + name + (("  [" + str(extra) + "]") if extra else ""), flush=True)


def nuc(cmd, stdin=None):
    """Run cmd on the NUC over ssh and return its stdout."""
    return subprocess.run(["ssh", "-o", "BatchMode=yes", NUC, cmd], input=stdin, capture_output=True, text=True, check=False,
                          timeout=600).stdout


# Decrypts the stored blob INSIDE the sandbox test image (it has cryptography); prints only the plaintext sha256.
# Format (send.js): blob = iv(12) + AES-GCM ct, AAD "abyss:0/1"; plain = u16 mime length + mime + the file.
DECRYPT = r'''
import base64, hashlib, os, struct, sys
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
oid, k = sys.argv[1], sys.argv[2]
key = base64.urlsafe_b64decode(k + "=" * (-len(k) % 4))
b = open(os.path.join("/data", oid, "blob"), "rb").read()
p = AESGCM(key).decrypt(b[:12], b[12:], b"abyss:0/1")
n = struct.unpack(">H", p[:2])[0]
print("SHA", hashlib.sha256(p[2 + n:]).hexdigest(), len(b))
'''


def main() -> int:
    """Run every check; exit 1 when any failed."""
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="abyss-pieces-"))
    big, huge, small = tmp / "big.mp4", tmp / "huge.mp4", tmp / "small.mp4"
    big.write_bytes(os.urandom(190 * MB))
    with open(huge, "wb") as f:
        f.truncate(250 * MB)                            # sparse: the page refuses it on size before reading a byte
    small.write_bytes(os.urandom(1 * MB))
    big_sha = hashlib.sha256(big.read_bytes()).hexdigest()

    tunnel = subprocess.Popen(["ssh", "-N", "-o", "ExitOnForwardFailure=yes", "-L", "18342:127.0.0.1:18342", NUC])
    time.sleep(3)
    errors, reqs = [], []
    try:
        with sync_playwright() as pw:
            b = pw.chromium.launch(channel="chrome", headless=True, args=["--disable-gpu"])
            c = b.new_context(viewport={"width": 1000, "height": 900}, extra_http_headers={"X-Auth-Email": ADMIN})
            p = c.new_page()
            p.on("pageerror", lambda e: errors.append(str(e)))
            p.on("request", lambda r: reqs.append((r.method, r.url.replace(AB, ""))))

            # 1) the cap is real: one 150 MB request from the page (as the old send.js sent it) is refused.
            # (First try used c.request.post: Abyss said 403 "Only Jason" before reading a byte, so it proved nothing.)
            p.goto(AB + "/new")
            st = p.evaluate("""async () => {
                const n = 150 * 1048576, meta = {type: "video", expiry_hours: 24, view_seconds: "full",
                    recipient: "Cap test", parts: [{type: "video", size: n}]};
                const r = await fetch("/api/items", {method: "POST", body: new Blob([new Uint8Array(n)]),
                    headers: {"Content-Type": "application/octet-stream", "X-Abyss-Meta": JSON.stringify(meta)}})
                    .catch(() => null);
                return r ? [r.status, (await r.text()).slice(0, 80)] : [0, "network error"]; }""")
            check("one 150 MB request is refused by the 100 MB cap (like Cloudflare Free)",
                  st[0] in (0, 400, 413) and "link" not in st[1], st)

            # 2) 190 MB video through /new, with the 2nd piece cut off once mid-way
            cut = {"done": False}

            def maybe_cut(route):
                if not cut["done"] and "offset=0" not in route.request.url:
                    cut["done"] = True
                    return route.abort("connectionreset")
                return route.continue_()
            up_put = re.compile(r"/api/up/[^/?]+\?offset=")   # a regex: "?" in a glob is not literal (first try: a lambda never fired)
            p.route(up_put, maybe_cut)
            p.goto(AB + "/new")
            p.set_input_files("#file", str(big))
            p.fill("#to", "Pieces test")
            del reqs[:]
            p.click("#go")
            p.wait_for_selector("#done:not(.hidden)", timeout=900000)
            link = p.input_value("#out")
            puts = [u for m, u in reqs if m == "PUT" and u.startswith("/api/up/")]
            check("190 MB video makes a one-time link", "/v/" in link and "#k=" in link)
            offs = [int(u.split("offset=")[1]) for u in puts]
            want = -(-(190 * MB + 12 + 16 + 2 + len("video/mp4")) // (32 * MB))   # pieces for the ciphertext body
            check("it went in pieces: start + one PUT per 32 MB piece + finish",
                  ("POST", "/api/up/start") in reqs and len(set(offs)) == want and any(u.endswith("/finish") for m, u in reqs),
                  "%d pieces, want %d" % (len(set(offs)), want))
            # (first run expected 7+ pieces: 190 MB is 6 pieces of 32 MB; the 7th PUT is the retry)
            check("the cut-off piece was retried at the same offset and the upload carried on",
                  cut["done"] and len(puts) == want + 1 and len(offs) - len(set(offs)) == 1, offs)
            check("no one-request POST /api/items for the big file", ("POST", "/api/items") not in reqs)

            # 3) the stored blob is the original, byte for byte, once decrypted with the link's key
            oid, k = link.split("/v/")[1].split("#k=")
            out = nuc("docker run --rm -i -v ~/sandbox/abyss-pieces-sb/run/data:/data:ro abysspieces-sb-test "
                      "python - %s %s" % (oid, k), stdin=DECRYPT)
            check("stored blob decrypts to the original 190 MB (sha256 equal)", ("SHA " + big_sha) in out,
                  out.strip()[:30])

            # 4) a small file keeps the proven one-request path
            p.unroute(up_put)
            p.goto(AB + "/new")
            p.set_input_files("#file", str(small))
            p.fill("#to", "Small test")
            del reqs[:]
            p.click("#go")
            p.wait_for_selector("#done:not(.hidden)", timeout=120000)
            check("1 MB video still uses one POST /api/items, no /api/up",
                  ("POST", "/api/items") in reqs and not any(u.startswith("/api/up") for m, u in reqs))

            # 5) 250 MB: refused on the page, nothing sent
            p.goto(AB + "/new")
            del reqs[:]
            p.set_input_files("#file", str(huge))
            # (wait_for_function is blocked by Abyss's strict CSP, no unsafe-eval: poll text_content instead)
            msg = ""
            for _ in range(40):
                msg = (p.text_content("#msg") or "") + " " + (p.text_content("body") or "")[:0]
                if msg.strip():
                    break
                time.sleep(0.25)
            check("250 MB pick is refused on the page (over 200 MB)", "200 MB" in msg, msg)
            check("nothing was uploaded for the 250 MB pick",
                  not any(m in ("POST", "PUT") and (u.startswith("/api/up") or u == "/api/items") for m, u in reqs))

            # 6) T1084 step 3: a 190 MB shareable link (send.js makeShare -> pieces.js, target share)
            p.goto(AB + "/new")
            p.click("#linkType button:has-text('Shareable')")
            p.set_input_files("#file", str(big))
            p.fill("#to", "Share pieces test")
            del reqs[:]
            p.click("#go")
            p.wait_for_selector("#done:not(.hidden)", timeout=900000)
            slink = p.input_value("#out")
            check("190 MB shareable link is made", "/a/" in slink and "#k=" in slink, slink[:40])
            sids = [u.split("/")[3] for m, u in reqs if m == "POST" and re.match(r"^/api/share/[^/]+/grants$", u)]
            check("share went in pieces: /api/up/start + PUTs + finish, no one-request /item",
                  ("POST", "/api/up/start") in reqs and any(u.endswith("/finish") for m, u in reqs)
                  and len([u for m, u in reqs if m == "PUT" and u.startswith("/api/up/")]) == 6
                  and not any(re.match(r"^/api/share/[^/]+/item$", u) for m, u in reqs), sids)
            want_size = 12 + 2 + len("video/mp4") + 190 * MB + 16
            got = nuc("stat -c %%s ~/sandbox/abyss-pieces-sb/run/data/albums/%s/i-* 2>&1" % (sids[0] if sids else "none"))
            check("stored share ciphertext has the exact size (iv + mime head + 190 MB + tag)",
                  got.strip() == str(want_size), got.strip()[:60])

            check("no page errors", not errors, errors[:3])
            b.close()
    finally:
        tunnel.terminate()
        for f in (big, huge, small):
            f.unlink(missing_ok=True)                   # test files made above in a fresh temp dir, not user data
        tmp.rmdir()
    print("ALL PASS" if not fails else "%d FAIL" % fails)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
