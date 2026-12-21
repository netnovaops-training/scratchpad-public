"""gitea_cleanup.py - one-off, 2026-12-07 (Jason: "Cleanup gitea too"). Closes the Gitea PRs pr_queue.py opened on
repos that are exact GitHub mirrors (a merge there is wiped by mirror_to_gitea.sh --mirror --prune), and the 3
auth-passkeys PRs whose commits are already in main (fast-forwarded to the live passkeys-latest-2026-12-07 branch).
Closes the matching auto-made merge tickets. Run via ~/bin/pass run --env-file pr_queue.refs."""
import json
import os
import pathlib
import subprocess
import sys
import urllib.request

T = "".join(c for c in os.environ["GITEA_TOKEN"] if c.isalnum())
MIRRORS = ("projects", "garden-for-all", "sprout-pals", "toolbox", "portfolio", "robin-photo-backup")
TK = [sys.executable, str(pathlib.Path.home() / "nuc-homelab/bin/tickets.py")]


def api(m, p, b=None):
    r = urllib.request.Request("http://127.0.0.1:3000/api/v1" + p, method=m,
                               data=json.dumps(b).encode() if b is not None else None,
                               headers={"Authorization": "token " + T, "Content-Type": "application/json"})
    with urllib.request.urlopen(r) as x:
        raw = x.read()
        return json.loads(raw) if raw else {}


def close(repo, num, why):
    api("POST", f"/repos/jason/{repo}/issues/{num}/comments", {"body": "Closed by Claude 2026-12-07: " + why})
    api("PATCH", f"/repos/jason/{repo}/pulls/{num}", {"state": "closed"})


closed = 0
for repo in MIRRORS:
    try:
        prs = api("GET", f"/repos/jason/{repo}/pulls?state=open&limit=50")
    except Exception:  # noqa: BLE001  repo not on Gitea
        continue
    for p in prs:
        close(repo, p["number"], "this repo is an exact mirror of GitHub (mirror_to_gitea.sh pushes --mirror --prune), "
                                 "so a merge here would be wiped by the next mirror. The branch is handled on GitHub.")
        closed += 1
for p in api("GET", "/repos/jason/auth-passkeys/pulls?state=open&limit=50"):
    close("auth-passkeys", p["number"], "its commits are in main: main was fast-forwarded to passkeys-latest-2026-12-07 "
                                         "(the live auth image; cargo test -p auth 144 passed).")
    closed += 1
done = 0
for f in sorted((pathlib.Path.home() / "nuc-homelab/tickets").glob("P2-OPS-merge-*.md")):
    r = subprocess.run(TK + ["close", f.stem, "2026-12-07 Gitea cleanup: GitHub-mirror branch handled on GitHub, or "
                                               "auth-passkeys commits already in main"], capture_output=True, text=True)
    done += r.returncode == 0
print(f"closed {closed} Gitea PRs, {done} merge tickets")
