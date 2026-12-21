#!/usr/bin/env python3
"""patch_t0953.py - T0953 in a COPY of github_pull.py: a failed gh call no longer looks like "no findings".

    python3 patch_t0953.py ~/sandbox/t0953/github_pull.py

Before: gh() returned [] for EVERY non-zero exit, so an expired login, a rate limit or a network error wrote an
empty <repo>.json over yesterday's results, and the to-do analysis showed "no GitHub findings".
After:
  - gh() keeps [] only for the EXPECTED answers of a repo without that feature (FEATURE_OFF: HTTP 404, "no
    analysis found", "not enabled", "are disabled", "Advanced Security must be enabled"); anything else raises
    GhError with gh's first error line (gh prints no token in its errors).
  - main(): a repo whose fetch failed keeps its previous <repo>.json (not overwritten) and gets a FAIL line; a
    failed repo list stops the run. Any failure -> ~/github-pull.alert (mailed by nuc_alert_mail.py, which mails
    every ~/*.alert) and exit 1. A clean run writes ~/github-pull.last-ok (UTC time) and one summary line.
Refuses a live path, an already patched file, or old text not found exactly once.
Variables: path / s (the file being patched), swap() (exact-once replace).
"""
import sys
from pathlib import Path

path = Path(sys.argv[1]).expanduser() if len(sys.argv) == 2 else None
if path is None or not path.is_file():
    raise SystemExit("usage: patch_t0953.py <copy of github_pull.py>")
if path.resolve() == (Path.home() / "learning-src" / "github_pull.py").resolve():
    raise SystemExit("refusing to patch the LIVE github_pull.py")
s = path.read_text(encoding="utf-8")
if "GhError" in s:
    raise SystemExit("already patched")


def swap(old: str, new: str) -> None:
    global s
    if s.count(old) != 1:
        raise SystemExit(f"expected exactly one copy of {old[:60]!r}, found {s.count(old)}")
    s = s.replace(old, new)


swap('''MAX_ANN = 300  # annotations kept per repo; a lint run can emit thousands
''', '''MAX_ANN = 300  # annotations kept per repo; a lint run can emit thousands
ALERT = Path.home() / "github-pull.alert"      # T0953: mailed at 05:20 UTC by nuc_alert_mail.py
LAST_OK = Path.home() / "github-pull.last-ok"  # T0953: UTC time of the last run with no failure
# T0953: what gh prints when a repo simply does not have that feature: that really is "no findings".
FEATURE_OFF = ("HTTP 404", "no analysis found", "not enabled", "are disabled", "not available",
               "Advanced Security must be enabled")   # "not available": archived repos (found in the first real run)


class GhError(RuntimeError):
    """A gh call failed for a reason that is NOT "this repo has no such feature" (login, rate limit, network)."""
''')
swap('''    """GET one GitHub API path with paging; returns a list ([] when the feature is off for the repo)."""
    r = subprocess.run(["gh", "api", "--paginate", path], capture_output=True, text=True)
    if r.returncode != 0:
        return []
''', '''    """GET one GitHub API path with paging; returns a list ([] when the feature is off for the repo).

    T0953: any other failure raises GhError, so the caller keeps the previous results instead of writing an empty
    file that reads as "no findings"."""
    r = subprocess.run(["gh", "api", "--paginate", path], capture_output=True, text=True)
    if r.returncode != 0:
        if any(t in r.stderr for t in FEATURE_OFF):
            return []
        first = (r.stderr.strip().splitlines() or ["no error text"])[0][:200]
        raise GhError(f"{path}: {first}")
''')
swap('''def main(dry):
    repos = subprocess.run(["gh", "repo", "list", OWNER, "--limit", "100", "--json", "name", "-q", ".[].name"],
                           capture_output=True, text=True, check=True).stdout.split()
    OUT.mkdir(parents=True, exist_ok=True)
    for repo in repos:
        if repo in SKIP:
            continue
        res = repo_results(repo)
''', '''def main(dry):
    """Fetch every repo. T0953: one failing repo keeps its old file and the run goes on; any failure -> alert, exit 1."""
    started = time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime())
    r = subprocess.run(["gh", "repo", "list", OWNER, "--limit", "100", "--json", "name", "-q", ".[].name"],
                       capture_output=True, text=True)
    if r.returncode != 0:
        why = (r.stderr.strip().splitlines() or ["no error text"])[0][:200]
        print(f"FAIL repo list: {why}")
        if not dry:
            ALERT.write_text(f"github_pull.py {started}: could not list the repos ({why}). "
                             f"Yesterday's results in {OUT} were kept.\\n")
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
''')
swap('''            tmp.replace(OUT / f"{repo}.json")


if __name__ == "__main__":
    main("--dry" in sys.argv)
''', '''            tmp.replace(OUT / f"{repo}.json")
    print(f"github_pull {started}: {len(repos)} repos, {len(failed)} failed")
    if dry:
        return 1 if failed else 0
    if failed:
        ALERT.write_text(f"github_pull.py {started}: {len(failed)} repo(s) could not be fetched; their previous "
                         f"results were kept:\\n" + "\\n".join(f"  {f}" for f in failed) + "\\n")
        return 1
    LAST_OK.write_text(started + "\\n")
    return 0


if __name__ == "__main__":
    sys.exit(main("--dry" in sys.argv))
''')
s = s.replace('''lines and short messages only: no code, no secret values (secret-scanning alerts are NOT fetched on purpose).
''', '''lines and short messages only: no code, no secret values (secret-scanning alerts are NOT fetched on purpose).
T0953 (2026-11-22): a failed gh call (login, rate limit, network) is no longer read as "no findings": that repo
keeps its previous file, ~/github-pull.alert is written (mailed), the run exits 1; a clean run writes
~/github-pull.last-ok. Variables: OWNER, OUT, SKIP, MAX_ANN, ALERT, LAST_OK, FEATURE_OFF.
''', 1)
compile(s, str(path), "exec")
path.write_text(s, encoding="utf-8")
print("patched", path)
