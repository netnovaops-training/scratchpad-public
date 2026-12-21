#!/usr/bin/env python3
"""pr_queue.py - ticket system v2 part 5 (2026-12-07): review wait, pull request per ticket branch, merge on the hour.

Jason's rules (12-07, written on P2-OPS-ticket-system-v2-parts-1-n):
  - A change gets a review wait that grows with its size: 1h + 1h per 200 changed lines, at most 24h, counted from
    its last push. More pushes are never refused: they queue up while he works on another ticket.
  - When the wait is over, a pull request opens (title = the ticket, body = its memo link and size).
  - Merges happen only on the hour, and only when: the checks on the head commit passed (or there are none to run),
    Gitea says it can merge cleanly, and the page the ticket affects has Lighthouse metrics (tickets_perf).
  - Anything that blocks a merge goes on ONE ticket that sits at the top (P1-OPS-code-waiting-for-jason), with what to
    fix, merge and push again; the remaining wait of every queued change is written there too.
  - After a merge, the NUC's working copy of that repo is fast-forwarded so the next session starts current.

    pr_queue.py [--dry-run]        cron: 0 * * * *  (the hourly run IS the "on the hour" rule)
Gitea token: Jason's admin token, Pass "API keys/ai-stack HOUSE_GITEA_TOKEN" (field password), read at run time
through ~/bin/pass run (env GITEA_TOKEN); never printed or stored. Branches named t<ID>-..., or naming a ticket,
or with a ticket name in a commit message, belong to that ticket; other branches are listed but never merged.
"""
import datetime as dt
import json
import math
import os
import shutil
import tempfile
import pathlib
import re
import subprocess
import sys
import urllib.error
import urllib.request

HOME = pathlib.Path.home()
sys.path.insert(0, str(HOME / "nuc-homelab" / "bin"))
import tickets_lib as tl  # noqa: E402
import tickets_v2 as tv  # noqa: E402
try:
    import tickets_perf as tp  # noqa: E402
except Exception:  # noqa: BLE001
    tp = None

API = "http://127.0.0.1:3000/api/v1"
OWNER = "jason"
TOP = "code-waiting-for-jason"          # slug of the one top ticket
LOCAL = {"nuc-homelab": HOME / "nuc-homelab", "homelab-site": HOME / "homelab-site"}   # working copies to fast-forward
DRY = "--dry-run" in sys.argv
TOKEN = "".join(c for c in os.environ.get("GITEA_TOKEN", "") if c.isalnum())
NOW = dt.datetime.now(dt.timezone.utc)
# First dry run (12-07): 60 branches ahead, most old with no ticket, and "t0965" in an old branch is an old T-number,
# not ticket ID 965. v1 left everything before START alone. v2 (Jason 12-07: "I don't want a huge pile of code not
# completed and outdated", run without him): old branches go through the same flow (a ticket made when none is named,
# PR, scans, merge); only START still decides whether a t<ID> in the branch name is a new ID. Mirror refs
# (github/..., apple-clone/...) are copies of branches that exist under their own name: still skipped.
START = dt.datetime(2026, 12, 7, 10, 0, tzinfo=dt.timezone.utc)   # 05:00 NUC time, 12-07
MIRROR = ("github/", "apple-clone/")
# Repos mirror_to_gitea.sh pushes from GitHub with --mirror --prune: a merge made in Gitea is wiped by the next mirror,
# so their branches are handled on GitHub (fix-github-alerts). 12-07: pr_queue opened 24 PRs on these; closed again.
GITHUB_MIRRORS = {"projects", "garden-for-all", "sprout-pals", "toolbox", "portfolio", "robin-photo-backup"}
TID = re.compile(r"(?:^|[/_-])t(\d{1,5})(?:[/_-]|$)", re.I)


def api(method, path, body=None):
    req = urllib.request.Request(API + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Authorization": "token " + TOKEN, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            raw = r.read()
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        return {"_error": e.code, "_msg": e.read()[:200].decode("utf-8", "replace")}


def wait_hours(lines):
    """Review wait for one change, in hours: 1h + 30 min for every doubling past 200 lines, at most 8h.
    200 lines 1.5h, 1000 2.3h, 5000 3.4h, 20000 4.3h. WAS (12-07 first cut) 1h + 1h per 200 lines, max 24h: Jason
    asked whether 200 is too few for a heavy session; linear hit the 24h cap at 4600 lines. The flex with heavy
    sessions comes from the clock (see main): it starts at the LAST push to the repo, so a busy session keeps
    pushing the merge back, and a quiet one lets it through after the short wait."""
    return min(8.0, 1.0 + 0.5 * math.log2(1 + lines / 200.0))


def ticket_for(branch, messages, old=False):
    m = TID.search(branch)
    if m and not old:   # an old branch's t0965 is an old T-number, not ticket ID 965
        name = _by_id().get(int(m.group(1)))
        if name:
            return name
    for text in [branch] + messages:
        hit = re.search(r"\bP[0-3]-[A-Z]+-[a-z0-9-]{4,}\b", text)
        if hit:
            try:
                tl.path_of(hit.group(0))
                return hit.group(0)
            except tl.TicketError:
                pass
    return None


def new_ticket(repo, branch, lines, commits):
    """A branch with no ticket gets one (Jason 12-07: it must run without him), so it can go through PR and merge."""
    slug = tl.slugify(f"merge {repo} {branch}")   # tickets.py shortens --slug the same way (first run 12-07 missed it)
    for d in (HOME / "nuc-homelab" / "tickets", HOME / "nuc-homelab" / "tickets" / "closed"):
        hits = sorted(d.glob(f"P?-*-{slug}.md"))
        if hits:
            return hits[0].stem
    if DRY:
        return f"(new ticket {slug})"
    subprocess.run([sys.executable, str(HOME / "nuc-homelab" / "bin" / "tickets.py"), "new", "P2", "OPS",
                    f"Merge {repo} branch {branch} ({lines} lines, {commits} commits)", "--issue",
                    f"Branch {branch} in {repo} is ahead of the default branch and named no ticket (pr_queue.py)",
                    "--accept", "Merged by pr_queue.py, or closed with the reason it should not be",
                    "--plan", "Review wait, PR, scans, merge on the hour (pr_queue.py)", "--env", "NUC (Gitea)",
                    "--effort", "15m", "--slug", slug], capture_output=True, check=False)
    hits = sorted((HOME / "nuc-homelab" / "tickets").glob(f"P?-*-{slug}.md"))
    return hits[0].stem if hits else None


def secrets_scan(repo, branch, base):
    """gitleaks over the commits the branch adds. (ok, message). Clone uses the token in an env-only git header."""
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="prq-"))
    env = {**os.environ, "GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "http.extraHeader",
           "GIT_CONFIG_VALUE_0": "Authorization: token " + TOKEN, "GIT_TERMINAL_PROMPT": "0"}
    try:
        url = f"http://127.0.0.1:3000/{OWNER}/{repo}.git"
        r = subprocess.run(["git", "clone", "-q", "--no-tags", "--branch", branch, url, str(tmp / "r")], env=env,
                           capture_output=True, text=True, timeout=600)
        if r.returncode:
            return False, "could not clone for the scan"
        subprocess.run(["git", "-C", str(tmp / "r"), "fetch", "-q", "origin", base], env=env, capture_output=True, timeout=600)
        g = subprocess.run(["docker", "run", "--rm", "-v", f"{tmp / 'r'}:/repo:ro", "zricethezav/gitleaks:latest", "git",
                            "/repo", "--no-banner", "--redact", "--exit-code", "3", "-l", "error",
                            "--log-opts", f"origin/{base}..HEAD"], capture_output=True, text=True, timeout=900)
        if g.returncode == 3:
            return False, "gitleaks found a secret in the new commits (fix it before it can merge)"
        return (g.returncode == 0), ("gitleaks clean" if g.returncode == 0 else f"gitleaks did not run ({g.returncode})")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def is_web(name):
    a = tv.address(tl.read(name)) if name and not name.startswith("(") else []
    return bool(a) and a[0] == "example.com"


_IDS = {}


def _by_id():
    if not _IDS:
        for t in tl.all_tickets(closed=True):
            i = t["fields"].get("ID", "")
            if i.isdigit():
                _IDS[int(i)] = t["name"]
    return _IDS


def lighthouse_ok(name):
    if not (tp and name):
        return False, "no ticket"
    try:
        p = tp.perf(tl.read(name))
    except Exception as e:  # noqa: BLE001
        return False, f"Lighthouse lookup failed ({type(e).__name__})"
    return (True, f"Lighthouse {p.get('perf')}") if p else (False, "its page has no Lighthouse metrics")


def checks_ok(repo, sha):
    s = api("GET", f"/repos/{OWNER}/{repo}/commits/{sha}/status")
    state = s.get("state", "")
    if not s.get("statuses"):
        return True, "no checks set up"
    return state == "success", f"checks {state or 'unknown'}"


OLD = []


def scan():
    """[{repo, branch, sha, pushed, lines, ticket, pr, ...}] for every branch ahead of its repo's default branch."""
    out = []
    repos = api("GET", f"/users/{OWNER}/repos?limit=50")
    if isinstance(repos, dict):
        sys.exit(f"Gitea refused the token ({repos.get('_error')})")
    for r in repos:
        name, base = r["name"], r.get("default_branch") or "master"
        if r.get("archived") or r.get("empty") or name.lower() in GITHUB_MIRRORS:
            continue
        prs = {p["head"]["ref"]: p for p in (api("GET", f"/repos/{OWNER}/{name}/pulls?state=open&limit=50") or []) if isinstance(p, dict)}
        for b in api("GET", f"/repos/{OWNER}/{name}/branches?limit=50") or []:
            if not isinstance(b, dict) or b["name"] == base:
                continue
            cmp_ = api("GET", f"/repos/{OWNER}/{name}/compare/{base}...{b['name']}")
            commits = cmp_.get("commits") or []
            if not commits:
                continue    # nothing ahead of the default branch
            # Gitea's compare has no top-level file list: size = the commits' own stats (12-07: v1 read 0 lines)
            files = {f.get("filename") for c in commits for f in (c.get("files") or [])}
            lines = sum((c.get("stats") or {}).get("total", 0) for c in commits)
            msgs = [c.get("commit", {}).get("message", "") for c in commits]
            pushed = dt.datetime.fromisoformat(b["commit"]["timestamp"].replace("Z", "+00:00"))
            if b["name"].startswith(MIRROR) or "backup" in b["name"]:   # a backup branch is kept, never merged
                OLD.append(f"{name}:{b['name']}")
                continue
            old = pushed < START
            tk = ticket_for(b["name"], msgs, old) or new_ticket(name, b["name"], lines, len(commits))
            out.append({"repo": name, "base": base, "branch": b["name"], "sha": b["commit"]["id"], "pushed": pushed,
                        "lines": lines, "files": len(files), "commits": len(commits), "old": old,
                        "ticket": tk, "pr": prs.get(b["name"])})
    return out


def fmt_h(h):
    return f"{int(h)}h {int(round((h % 1) * 60)):02d}m"


def main():
    if not TOKEN:
        sys.exit("no GITEA_TOKEN (run through ~/bin/pass run --env-file ~/nuc-homelab/bin/pr_queue.refs)")
    items = scan()
    report, problems = [], []
    last = {}   # newest push per repo: the review clock runs from the last push to ANY branch of the repo
    for it in items:
        last[it["repo"]] = max(last.get(it["repo"], it["pushed"]), it["pushed"])
    for it in items:
        tag = f"{it['repo']}:{it['branch']}"
        tk = it["ticket"] or "(no ticket)"
        wait = wait_hours(it["lines"])
        left = wait - (NOW - last[it["repo"]]).total_seconds() / 3600
        if it["pr"] is None:
            if left > 0:
                report.append(f"waiting {fmt_h(left)} more: {tag} ({it['lines']} lines, {it['commits']} commits) - {tk}")
                continue
            if not it["ticket"] or it["ticket"].startswith("("):
                report.append(f"DRY would make a ticket and open a PR: {tag} ({it['lines']} lines)" if DRY else "")
                if not DRY:
                    problems.append(f"{tag}: could not make its ticket")
                continue
            title = tl.read(it["ticket"])["fields"].get("Title", it["ticket"])
            tid = tl.read(it["ticket"])["fields"].get("ID", "")
            body = (f"Ticket {it['ticket']}: https://example.com/tickets/t/{tid}\n\n{it['lines']} changed lines, "
                    f"{it['files']} files, {it['commits']} commits. Review wait {fmt_h(wait)} (1h + 30m per doubling past 200 lines, max 8h, "
                    f"from the repo's last push) ended {(NOW - last[it['repo']]).total_seconds() / 3600 - wait:.1f}h ago.\nOpened by pr_queue.py.")
            if DRY:
                report.append(f"DRY would open PR: {tag} -> {it['base']} \"{title[:70]}\"")
            else:
                pr = api("POST", f"/repos/{OWNER}/{it['repo']}/pulls",
                         {"title": f"#{tid} {title}"[:200], "head": it["branch"], "base": it["base"], "body": body})
                if pr.get("_error"):
                    problems.append(f"{tag}: could not open the PR ({pr['_error']} {pr['_msg'][:80]})")
                    continue
                it["pr"] = pr
                report.append(f"opened PR #{pr['number']}: {tag}")
                tl.note(it["ticket"], f"Pull request #{pr['number']} opened in {it['repo']} ({it['lines']} lines); merges on the hour once checks pass.")
        pr = it["pr"]
        if pr is None:
            continue
        if it["old"]:
            # pushed before this system: big, stale branches (garden-for-all 16k lines, sprout-pals apple) can merge
            # cleanly and still be wrong. Jason 12-07: "if you have to be used to merge all the issues let's do that":
            # the PR stays open for a Claude review (merge, or close with the reason), never merged blind.
            report.append(f"PR #{pr['number']} open, waits for a Claude review (old branch): {tag}")
            continue
        why = []
        ok_c, msg_c = checks_ok(it["repo"], it["sha"])
        if not ok_c:
            why.append(msg_c)
        full = api("GET", f"/repos/{OWNER}/{it['repo']}/pulls/{pr['number']}")
        if not full.get("mergeable", False):
            why.append("cannot merge cleanly (conflict with " + it["base"] + ")")
        # Lighthouse is required for a change to a web page (Jason 12-07); code with no page passes on checks + scan
        if is_web(it["ticket"]):
            ok_l, msg_l = lighthouse_ok(it["ticket"])
            if not ok_l:
                why.append(msg_l)
        else:
            msg_l = "not a web page"
        if not why:
            ok_s, msg_s = secrets_scan(it["repo"], it["branch"], it["base"])
            msg_c += ", " + msg_s
            if not ok_s:
                why.append(msg_s)
        if why:
            problems.append(f"{tag} PR #{pr['number']} not merged: " + "; ".join(why))
            continue
        if DRY:
            report.append(f"DRY would merge PR #{pr['number']}: {tag} ({msg_c}, {msg_l})")
            continue
        res = api("POST", f"/repos/{OWNER}/{it['repo']}/pulls/{pr['number']}/merge", {"Do": "merge"})
        if res.get("_error"):
            problems.append(f"{tag} PR #{pr['number']}: merge refused ({res['_error']} {res['_msg'][:80]})")
            continue
        report.append(f"merged PR #{pr['number']}: {tag}")
        if it["ticket"]:
            tl.note(it["ticket"], f"Pull request #{pr['number']} merged on the hour ({msg_c}, {msg_l}).")
        wc = LOCAL.get(it["repo"])
        if wc and (wc / ".git").exists():
            r = subprocess.run(["git", "-C", str(wc), "pull", "--ff-only", "-q"], capture_output=True, text=True)
            report.append(f"  working copy {wc}: " + ("up to date" if r.returncode == 0 else "NOT fast-forwarded: " + r.stderr.strip()[:120]))
    stamp = NOW.astimezone().strftime("%Y-%m-%d %H:%M")
    print(f"[{stamp}] pr_queue{' DRY' if DRY else ''}: {len(items)} branches ahead, {len(problems)} problems, "
          f"{len(OLD)} mirror refs and backup branches skipped")
    for line in [r for r in report if r] + ["PROBLEM " + p for p in problems]:
        print("  " + line)
    if not DRY:
        top_ticket(report, problems, stamp)


def top_ticket(report, problems, stamp):
    """Keep ONE P1 ticket that says what is waiting and what Jason must fix; closed again when nothing is left."""
    hits = sorted((HOME / "nuc-homelab" / "tickets").glob(f"P1-OPS-{TOP}.md"))
    name = hits[0].stem if hits else None
    waiting = [r for r in report if r.startswith("waiting")]
    if not problems and not waiting:
        if name:
            tl.close(name, f"{stamp}: nothing waiting, no problems (pr_queue.py)")
        return
    text = f"{stamp}: " + (" | ".join(["FIX: " + p for p in problems] + waiting))[:1400]
    if name is None:
        subprocess.run([sys.executable, str(HOME / "nuc-homelab" / "bin" / "tickets.py"), "new", "P1", "OPS",
                        "Code waiting for Jason: review waits and merge problems", "--issue", text,
                        "--accept", "No branch waiting and no merge problem", "--plan",
                        "Fix what each FIX line says, merge and push again; pr_queue.py retries on the hour",
                        "--env", "NUC (Gitea, pr_queue.py)", "--effort", "15m", "--slug", TOP], check=False,
                       capture_output=True)
    else:
        tl.note(name, text)


if __name__ == "__main__":
    main()
