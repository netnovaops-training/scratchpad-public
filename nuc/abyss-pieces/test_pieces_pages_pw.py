#!/usr/bin/env python3
"""test_pieces_pages_pw.py - T1084 step 3 (autopilot 2026-11-29): the /album and /shares pages' upload() in real
Chrome against the PIECES sandbox (Caddy caps request bodies at 100 MB, like Cloudflare Free on the .com).

    ssh server@100.64.0.10 bash ~/sandbox/abyss-pieces-sb/sb.sh up
    python test_pieces_pages_pw.py          (opens its own ssh tunnel for 18342)

WHY this and not test_album_pw.py / test_shares_pw.py: those drive the full album and named-item flows in their own
sandboxes (18331 + Novashare, 18347). This one loads the REAL album.js / shares.js on their pages and calls their
upload() (the function addFiles and the version picker call) with a record made through the API, so it proves the
wrapper: 1 MB keeps one POST, 95 MB goes through /api/up with target album / managed, both land with the exact
size. The page-level crypto is unchanged and covered by those suites. Checks also: pieces.js loads, no page errors.
"""
import os
import re
import subprocess
import sys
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


def nuc(cmd):
    """Run cmd on the NUC over ssh and return its stdout."""
    return subprocess.run(["ssh", "-o", "BatchMode=yes", NUC, cmd], capture_output=True, text=True, check=False,
                          timeout=120).stdout


# Makes a record through the API (random bytes stand in for the browser's sealed name / wraps: the server never
# opens them), then calls the page's own upload() for 1 MB and 95 MB of stand-in ciphertext.
RUN = """async ([kind, n]) => {
  const b64u = b => btoa(String.fromCharCode(...b)).replace(/\\+/g, "-").replace(/\\//g, "_").replace(/=+$/, "");
  const rnd = k => crypto.getRandomValues(new Uint8Array(k));
  const id = b64u(rnd(16));
  const body = kind === "album" ? {id, name_ct: b64u(rnd(40)), wraps: [], rwrap: b64u(rnd(60)), stream: false}
                                : {id, name: "pw-" + id.slice(0, 6).toLowerCase().replace(/[^a-z0-9]/g, "a"), wraps: [], rwrap: b64u(rnd(60))};
  const r = await fetch("/api/" + kind + "/new", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)});
  if (r.status !== 201) return {err: "new " + r.status + " " + (await r.text()).slice(0, 80)};
  const out = {id, pieces: typeof AbyssPieces === "object", items: []};
  for (const size of n) {
    const iid = b64u(rnd(16)), meta = {id: iid, type: "video", size, wrap: b64u(rnd(60))};
    if (kind === "managed") meta.name_ct = b64u(rnd(40));
    try { await upload(id, meta, new Uint8Array(size)); out.items.push([iid, size, "ok"]); }
    catch (e) { out.items.push([iid, size, String(e.message || e)]); }
  }
  return out;
}"""


def main() -> int:
    """Run every check; exit 1 when any failed."""
    tunnel = subprocess.Popen(["ssh", "-N", "-o", "ExitOnForwardFailure=yes", "-L", "18342:127.0.0.1:18342", NUC])
    time.sleep(3)
    errors, reqs = [], []
    try:
        with sync_playwright() as pw:
            b = pw.chromium.launch(channel="chrome", headless=True, args=["--disable-gpu"])
            c = b.new_context(viewport={"width": 400, "height": 850}, extra_http_headers={"X-Auth-Email": ADMIN})
            p = c.new_page()
            p.on("pageerror", lambda e: errors.append(str(e)))
            p.on("request", lambda r: reqs.append((r.method, r.url.replace(AB, ""))))
            for page, kind, door in (("/album/", "album", r"^/api/album/[^/]+/items$"),
                                     ("/shares", "managed", r"^/api/managed/[^/]+/versions$")):
                p.goto(AB + page)
                del reqs[:]
                out = p.evaluate(RUN, [kind, [1 * MB, 95 * MB]])
                if "err" in out:
                    check("%s: record made through the API" % page, False, out["err"])
                    continue
                check("%s: pieces.js loaded (AbyssPieces)" % page, out["pieces"])
                res = {size: (iid, st) for iid, size, st in out["items"]}
                check("%s: 1 MB and 95 MB both added" % page, all(st == "ok" for _, st in res.values()), out["items"])
                one = [u for m, u in reqs if m == "POST" and re.match(door, u)]
                ups = [u for m, u in reqs if u.startswith("/api/up")]
                check("%s: 1 MB = one POST to its own door, 95 MB = /api/up (start, 3 PUTs, finish)" % page,
                      len(one) == 1 and ("/api/up/start" in ups) and sum(1 for m, u in reqs if m == "PUT") == 3
                      and any(u.endswith("/finish") for u in ups), (len(one), ups[:2]))
                for size, (iid, _) in res.items():
                    got = nuc("stat -c %%s ~/sandbox/abyss-pieces-sb/run/data/albums/%s/i-%s 2>&1" % (out["id"], iid)).strip()
                    check("%s: %d MB stored with the exact size" % (page, size // MB), got == str(size), got[:50])
            check("no page errors", not errors, errors[:3])
            b.close()
    finally:
        tunnel.terminate()
    print("ALL PASS" if not fails else "%d FAIL" % fails)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
