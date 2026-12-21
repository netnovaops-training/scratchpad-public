#!/usr/bin/env python3
"""github_stable.py - keep a 'stable' branch (last known-good) next to 'main' (beta) in every GitHub repo.

    python3 github_stable.py                 dry run: say what would move
    python3 github_stable.py --write         promote: move stable up to main where main is green
    python3 github_stable.py --write --init  first run: create stable at main's head even if checks are red

Why: Jason 2026-11-19: "a code review branch ... so if I have to revert code is not lost; a stable version
and a beta version". main stays where PRs and the noon/midnight merges land (beta). stable only moves
FORWARD (fast-forward, never force) and only to a main commit whose checks all ended SUCCESS, NEUTRAL or
SKIPPED, none pending. Every promotion also tags the commit stable-YYYY-MM-DD-HHMM, so each good version
stays findable even after stable moves on. A ruleset on stable blocks deletion and force pushes.
Revert = open a PR from stable (or a stable-* tag) into main, or check the tag out.
Cron (NUC, UTC): 30 5,17 * * * = 30 minutes after github_merge.py, so checks on merged commits can finish.
Failures only -> ~/github-stable.alert (mailed by nuc_alert_mail.py). Auth: the NUC's gh login.
"""
import json
import re
import subprocess
import sys
import time
from pathlib import Path

ORG = "netnovaops-training"
REPOS = ["Toolbox", "Projects", "garden-for-all", "sprout-pals", "portfolio", "robin-photo-backup",
         "scratchpad-private", "scratchpad-public"]   # renamed from Scratchpad 2026-11-23
GREEN = {"SUCCESS", "NEUTRAL", "SKIPPED"}
LOG = Path.home() / "github-stable.log"
ALERT = Path.home() / "github-stable.alert"
# T0954 (Jason 2026-11-21: keep 5): each promotion adds a stable-* tag and nothing removed old ones (about 60 a
# month per repo). Only tags that match TAG_RE exactly are ever pruned; the newest KEEP_TAGS stay.
KEEP_TAGS = 5
TAG_RE = re.compile(r"^stable-\d{4}-\d{2}-\d{2}-\d{4}$")


def prune_tags(repo: str, write: bool) -> list[str]:
    """Delete all but the newest KEEP_TAGS stable-* tags of one repo (names sort by date). Lines for the log."""
    refs = json.loads(gh("api", f"repos/{ORG}/{repo}/git/matching-refs/tags/stable-") or "[]")
    tags = sorted(r["ref"].removeprefix("refs/tags/") for r in refs if TAG_RE.match(r["ref"].removeprefix("refs/tags/")))
    old = tags[:-KEEP_TAGS] if len(tags) > KEEP_TAGS else []
    if not old:
        return []
    if not write:
        return [f"{repo}: WOULD delete {len(old)} old stable tag(s), keep {tags[-KEEP_TAGS:][0]} .. {tags[-1]}"]
    for t in old:
        gh("api", "-X", "DELETE", f"repos/{ORG}/{repo}/git/refs/tags/{t}")
    return [f"{repo}: deleted {len(old)} old stable tag(s) ({old[0]} .. {old[-1]}), kept {KEEP_TAGS}"]


def gh(*args: str, inp: str | None = None) -> str:
    """Run gh; return stdout or raise RuntimeError with gh's short error."""
    p = subprocess.run(["gh", *args], capture_output=True, text=True, timeout=120, input=inp)
    if p.returncode:
        raise RuntimeError(p.stderr.strip()[:300])
    return p.stdout


def checks_green(repo: str, sha: str) -> tuple[bool, str]:
    """True when every check run on sha finished green; else False and a short reason."""
    runs = json.loads(gh("api", f"repos/{ORG}/{repo}/commits/{sha}/check-runs?per_page=100",
                         "--jq", "[.check_runs[]|{n:.name,s:.status,c:(.conclusion//\"\")}]"))
    if not runs:
        return False, "no checks on main head"
    pending = [r["n"] for r in runs if r["s"] != "completed"]
    bad = [r["n"] for r in runs if r["s"] == "completed" and r["c"].upper() not in GREEN]
    if pending:
        return False, f"{len(pending)} checks still running"
    if bad:
        return False, "red: " + ", ".join(sorted(set(bad))[:4])
    return True, f"{len(runs)} checks green"


def protect(repo: str) -> None:
    """Add the 'stable' ruleset (no deletion, no force push) once; skip if it exists."""
    try:
        names = gh("api", f"repos/{ORG}/{repo}/rulesets", "--jq", ".[].name").split()
    except RuntimeError as e:
        # OUTCOME 2026-11-20: on the free plan the LIST call also answers 403 "Upgrade to GitHub Pro" for
        # private repos (Scratchpad errored every run, after its stable branch and tag were already made).
        # Free choice (Jason 11-20): no guard on private repos; Gitea and the D: code-version zips are the backup.
        if "Upgrade to GitHub Pro" in str(e):
            return
        raise
    if "stable-protect" in names:
        return
    body = {"name": "stable-protect", "target": "branch", "enforcement": "active",
            "conditions": {"ref_name": {"include": ["refs/heads/stable"], "exclude": []}},
            "rules": [{"type": "deletion"}, {"type": "non_fast_forward"}]}
    try:
        gh("api", "-X", "POST", f"repos/{ORG}/{repo}/rulesets", "--input", "-", inp=json.dumps(body))
    except RuntimeError as e:
        # OUTCOME 2026-11-19: private repos on the free plan answer 403 "Upgrade to GitHub Pro" (Projects,
        # robin-photo-backup, Scratchpad). Their stable branch still exists; only the guard is missing.
        if "Upgrade to GitHub Pro" not in str(e):
            raise


def main(write: bool, init: bool) -> int:
    """Promote stable to main's head in each repo where allowed; log and alert on errors."""
    stamp, tag = time.strftime("%F %T"), time.strftime("stable-%Y-%m-%d-%H%M")
    out, errors = [], []
    for repo in REPOS:
        try:
            main_sha = gh("api", f"repos/{ORG}/{repo}/commits/main", "--jq", ".sha").strip()
            try:
                stable_sha = gh("api", f"repos/{ORG}/{repo}/git/ref/heads/stable", "--jq", ".object.sha").strip()
            except RuntimeError:
                stable_sha = ""
            if stable_sha == main_sha:
                out.append(f"{repo}: stable = main {main_sha[:7]}")
                continue
            ok, why = checks_green(repo, main_sha)
            if not ok and not (init and not stable_sha):
                out.append(f"{repo}: stable stays {stable_sha[:7] or 'none'} ({why})")
                continue
            if not write:
                out.append(f"{repo}: WOULD move stable {stable_sha[:7] or 'none'} -> {main_sha[:7]} ({why})")
                continue
            if stable_sha:  # fast-forward only: force=false makes GitHub refuse anything else
                gh("api", "-X", "PATCH", f"repos/{ORG}/{repo}/git/refs/heads/stable",
                   "-f", f"sha={main_sha}", "-F", "force=false")
            else:
                gh("api", "-X", "POST", f"repos/{ORG}/{repo}/git/refs",
                   "-f", "ref=refs/heads/stable", "-f", f"sha={main_sha}")
            gh("api", "-X", "POST", f"repos/{ORG}/{repo}/git/refs", "-f", f"ref=refs/tags/{tag}", "-f", f"sha={main_sha}")
            protect(repo)
            out.append(f"{repo}: stable {stable_sha[:7] or 'created'} -> {main_sha[:7]}, tag {tag} ({why})")
        except RuntimeError as e:
            errors.append(f"{repo}: {e}")
    for repo in REPOS:   # T0954: tag retention, after every promotion is done
        try:
            out += prune_tags(repo, write)
        except RuntimeError as e:
            errors.append(f"{repo} (tag prune): {e}")
    text = "\n".join([f"[{stamp}] github_stable {'write' if write else 'dry run'}"] + ["  " + l for l in out]
                     + ["  ERROR " + e for e in errors])
    print(text)
    if write:
        with LOG.open("a", encoding="utf-8") as f:
            f.write(text + "\n")
        if errors:
            with ALERT.open("a", encoding="utf-8") as f:
                f.write(f"[{stamp}] github_stable.py: {len(errors)} error(s). See {LOG}.\n")
    return 1 if errors else 0


if __name__ == "__main__":
    a = sys.argv[1:]
    sys.exit(main("--write" in a, "--init" in a))
