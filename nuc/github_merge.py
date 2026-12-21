#!/usr/bin/env python3
"""github_merge.py - merge the SAFE Dependabot pull requests on GitHub at noon and midnight New York time.

    python3 github_merge.py           dry run: print what would merge and why the rest stay, change nothing
    python3 github_merge.py --write   merge the safe ones; log to ~/github-merge.log

Why: Jason 2026-11-19: pull GitHub results at 6 a.m. / 6 p.m. (github_pull.py), merge the PRs at 12 noon and
midnight. Cron (NUC clock is UTC): 0 5,17 * * * = midnight + noon EST (1 a.m. / 1 p.m. while on summer time).
The safety rule is the SAME as each repo's .github/workflows/dependabot-nightly-merge.yml (3 a.m.), copied
here so both agree. A PR merges only when ALL hold:
  - opened by Dependabot, not a draft
  - at least one check ran, every check ended SUCCESS, NEUTRAL or SKIPPED, and at least one SUCCESS
  - a digest-only bump (`abc` to `def`) or a grouped "minor-and-patch" update, or (T0870, 2026-11-21) a
    grouped update whose body lists only digest / patch / minor bumps (0.x minor = breaking = waits)
  - NOT a language runtime or database version change (python, node, postgres, ...): those can change
    behaviour while every check stays green (e.g. Projects #25 postgres 16 -> 18 needs a data migration)
Everything else stays open for Jason. Skipped repos: forks, archived, and scratchpad-public (HANDOFF.md:
its PRs merge only after the same change works on the real machine; the public copy is not what runs).
Failures only: a failed merge or gh call writes ~/github-merge.alert, which nuc_alert_mail.py emails.
Auth: the NUC's gh login (netnovaops-training). Never prints tokens.
"""
import json
import re
import subprocess
import sys
import time
from pathlib import Path

ORG = "netnovaops-training"
SKIP_REPOS = {"scratchpad-public"}
LOG = Path.home() / "github-merge.log"
ALERT = Path.home() / "github-merge.alert"
RUNTIME = re.compile(r"\b(python|node|postgres|mysql|mariadb|ruby|golang|rust|openjdk)\b from [0-9]", re.I)
GREEN = ("SUCCESS", "NEUTRAL", "SKIPPED")
OWNER_BRANCHES = r"^(cloud/fixes$|fix/|sync/|chore/)"


def gh(*args: str) -> str:
    """Run gh and return stdout; raise with gh's short error on failure."""
    p = subprocess.run(["gh", *args], capture_output=True, text=True, timeout=120)
    if p.returncode:
        raise RuntimeError(f"gh {' '.join(args[:3])}: {p.stderr.strip()[:300]}")
    return p.stdout


def verdict(pr: dict) -> str:
    """Return 'MERGE' or the reason the PR stays open (same order of checks as the CI workflow)."""
    t = pr["title"]
    if pr.get("isDraft"):
        return "draft"
    states = [c.get("conclusion") or c.get("state") or "PENDING" for c in pr.get("statusCheckRollup") or []]
    if not states:
        return "no checks ran"
    if any(s not in GREEN for s in states):
        return "checks not all green"
    if "SUCCESS" not in states:
        return "no check succeeded"
    if RUNTIME.search(t):
        return "runtime/database version change - for Jason"
    # 2026-11-19 (Jason: "automatically approve the PRs before pulling"): the owner's own fix/sync
    # branches (cloud/fixes from the cloud job, fix/*, sync/*, chore/*) merge too once every check is
    # green. A bad merge is undone from the 'stable' branch or a stable-* tag (github_stable.py).
    if pr.get("author", {}).get("login") == ORG and re.match(OWNER_BRANCHES, pr.get("headRefName", "")):
        return "MERGE"
    if re.search(r"from `[0-9a-f]+` to `[0-9a-f]+`", t) or "minor-and-patch" in t:
        return "MERGE"
    # T0870 (Jason 2026-11-21, answer a: "patch + minor auto-merge when green, majors wait"): a grouped PR
    # ("Bump the X group with N updates ...") lists every update in its body. BEFORE: its title says nothing
    # about semver, so it always waited (scratchpad-public #22 on 11-20). NOW each "Updates `x` from A to B"
    # line is judged; the PR merges only when EVERY line is a digest, patch or minor bump.
    ups = UPDATE_LINE.findall(pr.get("body") or "")
    if ups:
        # digest refreshes of a runtime image (same version, new build) are fine; only version changes wait.
        # OUTCOME 2026-11-21 test: without the digest exception, "python from `533b0b2`" looked like a version.
        if any(RUNTIME.search(f"{name} from {a}") and bump(a, b) != "digest" for name, a, b in ups):
            return "runtime/database version change inside the group - for Jason"
        bad = [f"{name} {a}->{b}" for name, a, b in ups if bump(a, b) not in ("digest", "patch", "minor")]
        return "MERGE" if not bad else "group holds a major bump (" + ", ".join(bad[:3]) + ") - for Jason"
    return "not a digest or minor/patch group - for Jason"


UPDATE_LINE = re.compile(r"Updates `([^`]+)` from `?([\w.+-]+)`? to `?([\w.+-]+)`?")


def bump(a: str, b: str) -> str:
    """'digest', 'patch', 'minor' or 'major' for version a -> b.

    0.x versions follow Cargo/npm caret rules: 0.5.5 -> 0.6.2 is a breaking (major) change, and so is any
    0.0.x change. Anything not a plain dotted number (and not a digest) counts as major, to stay safe.
    """
    if re.fullmatch(r"[0-9a-f]{7,64}", a) and re.fullmatch(r"[0-9a-f]{7,64}", b) and not a.isdigit():
        return "digest"
    pa, pb = re.match(r"v?(\d+)(?:\.(\d+))?(?:\.(\d+))?", a), re.match(r"v?(\d+)(?:\.(\d+))?(?:\.(\d+))?", b)
    if not (pa and pb):
        return "major"
    x = [int(v or 0) for v in pa.groups()]
    y = [int(v or 0) for v in pb.groups()]
    if x[0] != y[0] or (x[0] == 0 and x[1] != y[1]) or (x[0] == 0 and x[1] == 0 and x[2] != y[2]):
        return "major"
    return "minor" if x[1] != y[1] else "patch"


def main(write: bool) -> int:
    """Check every repo's open Dependabot PRs; merge the safe ones when write is True."""
    stamp = time.strftime("%F %T")
    lines, errors = [], []
    repos = json.loads(gh("repo", "list", ORG, "--no-archived", "--limit", "100", "--json", "name,isFork"))
    for repo in sorted(r["name"] for r in repos if not r["isFork"] and r["name"] not in SKIP_REPOS):
        full = f"{ORG}/{repo}"
        try:
            fields = "number,title,body,isDraft,statusCheckRollup,author,headRefName"   # body: T0870 groups
            prs = json.loads(gh("pr", "list", "-R", full, "--author", "app/dependabot", "--state", "open",
                                "--limit", "50", "--json", fields))
            prs += json.loads(gh("pr", "list", "-R", full, "--author", ORG, "--state", "open",
                                 "--limit", "50", "--json", fields))
        except RuntimeError as e:
            errors.append(str(e))
            continue
        for pr in prs:
            why = verdict(pr)
            tag = f"{repo} #{pr['number']}: {pr['title']}"
            if why != "MERGE":
                lines.append(f"left   {tag} ({why})")
            elif not write:
                lines.append(f"WOULD  {tag}")
            else:
                try:
                    try:
                        gh("pr", "merge", str(pr["number"]), "-R", full, "--squash", "--delete-branch")
                    except RuntimeError as e:
                        # Scratchpad allows merge commits only. OUTCOME 2026-11-20: squash on
                        # Scratchpad #2 failed with "Squash merges are not allowed on this
                        # repository", so those PRs are retried with a plain merge commit.
                        if "Squash merges are not allowed" not in str(e):
                            raise
                        gh("pr", "merge", str(pr["number"]), "-R", full, "--merge", "--delete-branch")
                    lines.append(f"merged {tag}")
                except RuntimeError as e:
                    lines.append(f"FAILED {tag}")
                    errors.append(f"{tag}: {e}")
    out = [f"[{stamp}] github_merge {'write' if write else 'dry run'}"] + ["  " + l for l in lines]
    out += ["  ERROR " + e for e in errors]
    print("\n".join(out))
    if write:
        with LOG.open("a", encoding="utf-8") as f:
            f.write("\n".join(out) + "\n")
        if errors:
            with ALERT.open("a", encoding="utf-8") as f:
                f.write(f"[{stamp}] github_merge.py: {len(errors)} error(s). See {LOG}.\n")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main("--write" in sys.argv[1:]))
