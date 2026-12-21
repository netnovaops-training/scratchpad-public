#!/usr/bin/env python3
"""ticket_code_scan.py - scan the exact files a ticket names, so its Code faults score is measured, not assumed
(2026-12-08, Jason: "Are code faults really 100 or should there be a better way of measuring it").

The nightly scan (scan_all.sh) runs semgrep over 5 NUC repos only. Most tickets name files in OTHER repos (ai-stack,
garden-for-all, toolbox...). This finds those files in the NUC's Gitea (read through `docker exec -u git`, read-only)
and ~/repos/jasons-site.git, copies just them to a temp folder, and runs the same semgrep image and rules
(p/default + p/owasp-top-ten) over them.
  - results  -> tickets.db findings (source "semgrep-ticket", corner code; first_seen / fixed_at kept day to day)
  - coverage -> tickets.db code_cover (how "ticket scan"), which sec_findings.code_check() reads
Rules: a name found in more than 3 places is skipped as too common (e.g. main.py); at most MAXF files a run; a file
already covered today is not scanned again; one run at a time (flock). Never writes to a repo.
    python3 ticket_code_scan.py              nightly (cron 04:40): open tickets + tickets closed in the last 30 days
    python3 ticket_code_scan.py --ticket N   one ticket now (prints what it did)
OUTCOME 2026-12-08: see D:\\scratchpad\\nuc\\session-2026-12-08\\codefaults\\README.md."""
import datetime as dt
import fcntl
import io
import json
import pathlib
import subprocess
import sys
import tarfile
import tempfile

H = pathlib.Path.home()
sys.path.insert(0, str(H / "nuc-homelab/bin"))
sys.path.insert(0, str(H / "learning-src"))
import sec_findings as sf  # noqa: E402
import tickets_lib as tl  # noqa: E402

GITEA = "nuc-homelab-gitea-1"
GROOT = "/data/git/repositories"
LOCAL = {"jasons-site": H / "repos/jasons-site.git"}
SEMGREP = "semgrep/semgrep:latest"
MAXF, COMMON, DIRMAX = 120, 3, 40   # files a run, max repos/places for one name, files per folder
CODE = {".py", ".js", ".ts", ".tsx", ".jsx", ".go", ".rs", ".sh", ".php", ".rb", ".java", ".kt", ".cs", ".html",
        ".yml", ".yaml", ".json", ".toml", ".conf", ".mjs", ".cjs", ".vue", ".svelte", ".sql", ".c", ".cpp", ".h"}


def git(repo, *args, raw=False):
    """git in a Gitea repo (docker exec as git, read-only commands only) or a local bare repo."""
    if repo in LOCAL:
        cmd = ["git", f"--git-dir={LOCAL[repo]}", *args]
    else:
        cmd = ["docker", "exec", "-u", "git", GITEA, "git", f"--git-dir={GROOT}/{repo}.git", *args]
    r = subprocess.run(cmd, capture_output=True, timeout=120)
    return r.stdout if raw else r.stdout.decode(errors="replace")


def repos():
    out = subprocess.run(["docker", "exec", "-u", "git", GITEA, "sh", "-c", f"cd {GROOT} && ls -d */*.git"],
                         capture_output=True, text=True, timeout=60).stdout.split()
    return [r[:-4] for r in out] + list(LOCAL)


def index():
    """basename (lower) -> [(repo, path)] over every repo's HEAD; key "" holds every (repo, path) for folder lookups."""
    idx = {"": []}
    for r in repos():
        for path in git(r, "ls-tree", "-r", "--name-only", "HEAD").splitlines():
            idx.setdefault(pathlib.PurePath(path).name.lower(), []).append((r, path))
            idx[""].append((r, path))
    return idx


def scan(repo, paths, today, c):
    """Copy paths out of repo HEAD, semgrep them, store findings + coverage. -> (findings, scanned)."""
    with tempfile.TemporaryDirectory(prefix="tscan-") as tmp:
        data = git(repo, "archive", "--format=tar", "HEAD", "--", *paths, raw=True)
        if not data:
            return 0, 0
        with tarfile.open(fileobj=io.BytesIO(data)) as tf:
            tf.extractall(tmp, filter="data")
        r = subprocess.run(["docker", "run", "--rm", "-v", f"{tmp}:/src:ro", "-w", "/src", SEMGREP, "semgrep", "scan",
                            "--config", "p/default", "--config", "p/owasp-top-ten", "--json", "--quiet", "--metrics=off"],
                           capture_output=True, timeout=900)
    out = json.loads(r.stdout or b"{}")
    scanned = [sf.clean_path(p) for p in (out.get("paths") or {}).get("scanned") or []]
    if not scanned:
        return 0, 0
    keys = set()
    for f in out.get("results") or []:
        path, rule = sf.clean_path(f.get("path")), f.get("check_id", "")
        k = f"semgrep-ticket|{repo}|{rule}|{path}"
        keys.add(k)
        ex = f.get("extra", {})
        c.execute("""INSERT INTO findings (key, source, machine, target, rule, severity, corner, file, pkg, version,
                     fixed_version, page, title, link, first_seen, last_seen, fixed_at, cves)
                     VALUES (?, 'semgrep-ticket', 'Gitea', ?, ?, ?, 'code', ?, '', '', '', '', ?, ?, ?, ?, NULL, '')
                     ON CONFLICT(key) DO UPDATE SET last_seen=excluded.last_seen, fixed_at=NULL""",
                  (k, repo, rule.split(".")[-1], sf.sev(ex.get("severity")) or "LOW", path,
                   (ex.get("message") or "")[:200], (ex.get("metadata") or {}).get("source", ""), today, today))
    # earlier open findings in the files scanned now that did not come back = fixed today
    for row in c.execute("SELECT key, file FROM findings WHERE source='semgrep-ticket' AND target=? AND fixed_at IS NULL",
                         (repo,)).fetchall():
        if row["file"] in scanned and row["key"] not in keys:
            c.execute("UPDATE findings SET fixed_at=? WHERE key=?", (today, row["key"]))
    c.executemany("INSERT OR REPLACE INTO code_cover VALUES (?,?,?,?,'ticket scan')",
                  [(pathlib.PurePath(p).name.lower(), p, repo, today) for p in scanned])
    c.commit()
    return len(keys), len(scanned)


def plan(tickets, idx, c, today):
    """-> {repo: set(paths)} for the named code files not yet covered today, plus notes per ticket."""
    todo, notes = {}, {}
    for t in tickets:
        files, _text, _kws, _host = sf._ticket_terms(t, {}, None)
        for n in sorted(files):
            if pathlib.PurePath(n).suffix not in CODE:
                continue
            if c.execute("SELECT 1 FROM code_cover WHERE name=? AND scanned_on=?", (n, today)).fetchone():
                continue
            hits = idx.get(n, [])
            if not hits:
                notes.setdefault(t["name"], []).append(f"{n}: not in any repo")
            elif len(hits) > COMMON:
                notes.setdefault(t["name"], []).append(f"{n}: in {len(hits)} places, too common")
            else:
                for repo, path in hits:
                    todo.setdefault(repo, set()).add(path)
        for d in sorted(sf.ticket_dirs(t)):   # 12-08: folders too ("ai-stack/rust/auth")
            hits = [(r, p) for r, p in idx[""] if sf.in_dir(p, d) and pathlib.PurePath(p).suffix in CODE]
            where = {r for r, _ in hits}
            if not hits:
                notes.setdefault(t["name"], []).append(f"{d}/: not in any repo")
            elif len(where) > COMMON:
                notes.setdefault(t["name"], []).append(f"{d}/: in {len(where)} repos, too common")
            elif c.execute("SELECT 1 FROM code_cover WHERE scanned_on=? AND ('/' || lower(path) || '/') LIKE ?",
                           (today, f"%/{d}/%")).fetchone():
                continue
            else:
                for repo, path in hits[:DIRMAX]:
                    todo.setdefault(repo, set()).add(path)
    return todo, notes


def main(a):
    lock = open(H / ".ticket-code-scan.lock", "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        print("another scan is running")
        return 0
    c, today = sf.db(), dt.date.today().isoformat()
    if a[:1] == ["--ticket"] and len(a) == 2:
        import case_page
        tickets = [tl.read(case_page.name_for(int(a[1])))]
    else:
        cut = dt.datetime.now().timestamp() - 30 * 86400   # closed ones: touched in the last 30 days
        tickets = [t for t in tl.all_tickets(closed=True)
                   if not t.get("closed") or pathlib.Path(t["path"]).stat().st_mtime >= cut]
    idx = index()
    todo, notes = plan(tickets, idx, c, today)
    nf = ns = done = 0
    for repo, paths in sorted(todo.items()):
        take = sorted(paths)[:max(0, MAXF - done)]
        if not take:
            break
        f, s = scan(repo, take, today, c)
        nf, ns, done = nf + f, ns + s, done + len(take)
    msg = f"ticket code scan: {len(tickets)} tickets, {done} files asked, {ns} scanned, {nf} findings"
    sf.log(msg)
    print(msg)
    if len(tickets) == 1:
        for n in notes.get(tickets[0]["name"], []):
            print("  " + n)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
