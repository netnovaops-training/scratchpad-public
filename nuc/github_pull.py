#!/usr/bin/env python3
"""github_pull.py - copy GitHub's own code review, lint and analysis results to the NUC, twice a day (2026-11-17).

    python3 github_pull.py            fetch every repo, write ~/nuc-homelab/audit/github/<repo>.json
    python3 github_pull.py --dry      fetch and print counts, write nothing

Why: Jason, 11-17: GitHub gets commits only twice a day, and its results (CodeQL / code scanning, Dependabot,
lint annotations from the workflow runs, PR review comments) come back into the to-do analysis, so no skill
has to re-run what GitHub already checked. todo_analysis.py reads these files and puts each finding on the
items whose Where/Found lines name the same file.
Cron: 0 11,23 * * * = 6 AM + 6 PM EST (Jason 2026-11-19; was 30 4,16 two hours after the 2:30/14:30 UTC push,
which is paused since 11-18). github_merge.py merges the safe Dependabot PRs at 05:00 + 17:00 UTC.
Auth: the NUC's gh login (netnovaops-training, read only here). Stores rule names, severities, file paths,
lines and short messages only: no code, no secret values (secret-scanning alerts are NOT fetched on purpose).
T0953 (2026-11-22): a failed gh call (login, rate limit, network) is no longer read as "no findings": that repo
keeps its previous file, ~/github-pull.alert is written (mailed), the run exits 1; a clean run writes
~/github-pull.last-ok. Variables: OWNER, OUT, SKIP, MAX_ANN, ALERT, LAST_OK, FEATURE_OFF.
OUTCOME 2026-11-17: first run took about 45 s for 9 repos (the fork skipped): code scanning 273, Dependabot 29,
lint annotations 88, PR review comments 59. A grep for token patterns in the output found none. The first
version split pages on "][" and broke on a message holding that text; raw_decode per page fixed it.
"""
import io
import json
import subprocess
import zipfile
import sys
import time
from pathlib import Path

OWNER = "netnovaops-training"
OUT = Path.home() / "nuc-homelab/audit/github"
SKIP = {"the-book-of-secret-knowledge"}  # a fork of someone else's repo, not Jason's code
MAX_ANN = 300  # annotations kept per repo; a lint run can emit thousands
ALERT = Path.home() / "github-pull.alert"      # T0953: mailed at 05:20 UTC by nuc_alert_mail.py
LAST_OK = Path.home() / "github-pull.last-ok"  # T0953: UTC time of the last run with no failure
# T0953: what gh prints when a repo simply does not have that feature: that really is "no findings".
FEATURE_OFF = ("HTTP 404", "no analysis found", "not enabled", "are disabled", "not available",
               "Advanced Security must be enabled")   # "not available": archived repos (found in the first real run)


class GhError(RuntimeError):
    """A gh call failed for a reason that is NOT "this repo has no such feature" (login, rate limit, network)."""


def gh(path):
    """GET one GitHub API path with paging; returns a list ([] when the feature is off for the repo).

    T0953: any other failure raises GhError, so the caller keeps the previous results instead of writing an empty
    file that reads as "no findings"."""
    r = subprocess.run(["gh", "api", "--paginate", path], capture_output=True, text=True)
    if r.returncode != 0:
        if any(t in r.stderr for t in FEATURE_OFF):
            return []
        first = (r.stderr.strip().splitlines() or ["no error text"])[0][:200]
        raise GhError(f"{path}: {first}")
    # --paginate prints one JSON document per page back to back; decode them one at a time
    out, dec, s, i = [], json.JSONDecoder(), r.stdout, 0
    while True:
        while i < len(s) and s[i].isspace():
            i += 1
        if i >= len(s):
            return out
        data, i = dec.raw_decode(s, i)
        out.extend(data if isinstance(data, list) else data.get("check_runs", []))


def short(s, n=200):
    return " ".join((s or "").split())[:n]


def repo_results(repo):
    """One repo -> {code_scanning, dependabot, lint, review_comments, fetched}."""
    base = f"repos/{OWNER}/{repo}"
    cs = [{"rule": a["rule"].get("id"), "severity": a["rule"].get("security_severity_level") or a["rule"].get("severity"),
           "tool": a["tool"]["name"], "path": a["most_recent_instance"]["location"].get("path"),
           "line": a["most_recent_instance"]["location"].get("start_line"),
           "message": short(a["most_recent_instance"].get("message", {}).get("text")), "url": a["html_url"]}
          for a in gh(f"{base}/code-scanning/alerts?state=open&per_page=100")]
    db = [{"package": a["dependency"]["package"]["name"], "severity": a["security_advisory"]["severity"],
           "path": a["dependency"].get("manifest_path"), "summary": short(a["security_advisory"]["summary"]),
           "fix": (a.get("security_vulnerability") or {}).get("first_patched_version", {}) and
                  a["security_vulnerability"]["first_patched_version"].get("identifier"), "url": a["html_url"]}
          for a in gh(f"{base}/dependabot/alerts?state=open&per_page=100")]
    lint = []
    head = subprocess.run(["gh", "api", base, "-q", ".default_branch"], capture_output=True, text=True).stdout.strip()
    if head:
        for run in gh(f"{base}/commits/{head}/check-runs?per_page=100"):
            if len(lint) >= MAX_ANN or not run.get("output", {}).get("annotations_count"):
                continue
            for a in gh(f"{base}/check-runs/{run['id']}/annotations?per_page=100")[: MAX_ANN - len(lint)]:
                lint.append({"check": run["name"], "level": a.get("annotation_level"), "path": a.get("path"),
                             "line": a.get("start_line"), "message": short(a.get("message")), "url": run["html_url"]})
    rc = [{"path": c.get("path"), "line": c.get("line") or c.get("original_line"), "by": c["user"]["login"],
           "message": short(c.get("body")), "url": c["html_url"]}
          for c in gh(f"{base}/pulls/comments?sort=updated&direction=desc&per_page=100")[:100]]
    return {"repo": repo, "fetched": time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()),
            "code_scanning": cs, "dependabot": db, "lint": lint, "review_comments": rc,
            "ci_findings": ci_findings(base)}


def ci_findings(base):
    """Newest findings-<tool> artifact per tool on main (private repos: rust.yml, mobile.yml write them with
    tools/ci/findings.py, because the Security tab takes no uploads there). Rows pass through as they are."""
    newest = {}
    for a in gh(f"{base}/actions/artifacts?per_page=100"):
        if a["name"].startswith("findings-") and not a["expired"] and \
                (a.get("workflow_run") or {}).get("head_branch") in ("main", None) and a["name"] not in newest:
            newest[a["name"]] = a  # the API lists newest first
    rows = []
    for name, a in newest.items():
        r = subprocess.run(["gh", "api", f"{base}/actions/artifacts/{a['id']}/zip"], capture_output=True)
        if r.returncode != 0:
            continue
        with zipfile.ZipFile(io.BytesIO(r.stdout)) as z:
            for member in z.namelist():
                if member.endswith(".json"):
                    for x in json.loads(z.read(member))[:2000]:
                        x["url"] = f"https://github.com/{base[6:]}/actions/runs/{a['workflow_run']['id']}"
                        rows.append(x)
    return rows


def main(dry):
    """Fetch every repo. T0953: one failing repo keeps its old file and the run goes on; any failure -> alert, exit 1."""
    started = time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime())
    r = subprocess.run(["gh", "repo", "list", OWNER, "--limit", "100", "--json", "name", "-q", ".[].name"],
                       capture_output=True, text=True)
    if r.returncode != 0:
        why = (r.stderr.strip().splitlines() or ["no error text"])[0][:200]
        print(f"FAIL repo list: {why}")
        if not dry:
            ALERT.write_text(f"github_pull.py {started}: could not list the repos ({why}). "
                             f"Yesterday's results in {OUT} were kept.\n")
        return 1
    repos = r.stdout.split()
    OUT.mkdir(parents=True, exist_ok=True)
    failed = []
    for repo in repos:
        if repo in SKIP:
            continue
        try:
            res = repo_results(repo)
        except GhError as e:
            failed.append(f"{repo}: {e}")
            print(f"FAIL {repo}: {e} (previous {repo}.json kept)")
            continue
        print(f"{repo}: code scanning {len(res['code_scanning'])}, dependabot {len(res['dependabot'])}, "
              f"lint {len(res['lint'])}, review comments {len(res['review_comments'])}, "
              f"CI findings files {len(res['ci_findings'])}")
        if not dry:
            tmp = OUT / f".{repo}.json.tmp"
            tmp.write_text(json.dumps(res, indent=1))
            tmp.replace(OUT / f"{repo}.json")
    print(f"github_pull {started}: {len(repos)} repos, {len(failed)} failed")
    if dry:
        return 1 if failed else 0
    if failed:
        ALERT.write_text(f"github_pull.py {started}: {len(failed)} repo(s) could not be fetched; their previous "
                         f"results were kept:\n" + "\n".join(f"  {f}" for f in failed) + "\n")
        return 1
    LAST_OK.write_text(started + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main("--dry" in sys.argv))
