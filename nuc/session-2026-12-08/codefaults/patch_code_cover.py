"""patch_code_cover.py - 2026-12-08 (Jason: "Are code faults really 100 or should there be a better way of measuring
it"). Before: the Code faults corner was 100 whenever no semgrep finding matched the ticket's file names, even when
no scan had ever looked at those files. After: a ticket's code corner has a score only if a scan COVERED at least one
of its files; otherwise it is None ("Not checked") and the page says which files were never scanned.
Coverage comes from table code_cover (name, path, repo, scanned_on, how):
  - "daily semgrep": every file semgrep scanned in the nightly scan folders (semgrep.json paths.scanned)
  - "ticket scan":   files ticket_code_scan.py found in Gitea / ~/repos and scanned for that ticket
Edits ~/nuc-homelab/bin/sec_findings.py in place (backup first). Refuses to run twice."""
import pathlib
import sys

P = pathlib.Path.home() / "nuc-homelab/bin/sec_findings.py"
s = P.read_text()
if "code_cover" in s:
    sys.exit("already patched")


def sub(old, new):
    global s
    if s.count(old) != 1:
        sys.exit(f"anchor not found once: {old[:70]!r}")
    s = s.replace(old, new)


sub('''CREATE TABLE IF NOT EXISTS page_grade''', '''CREATE TABLE IF NOT EXISTS code_cover (name TEXT, path TEXT, repo TEXT, scanned_on TEXT, how TEXT,
  PRIMARY KEY (name, path, repo, how));
CREATE TABLE IF NOT EXISTS page_grade''')

sub('''# ------------------------------------------------------------------ network sources''', '''def daily_cover(c):
    """12-08: which files the nightly semgrep runs actually scanned (semgrep.json paths.scanned), newest day per file.
    Rebuilt each run; the "ticket scan" rows (ticket_code_scan.py) are left alone."""
    best = {}
    for d, _machine, day in folders():
        for sj in d.glob("*_/semgrep.json"):
            for p in ((load(sj) or {}).get("paths") or {}).get("scanned") or []:
                path = clean_path(p)
                best[(pathlib.PurePath(path).name.lower(), path, sj.parent.name.rstrip("_"))] = day
    c.execute("DELETE FROM code_cover WHERE how='daily semgrep'")
    c.executemany("INSERT OR REPLACE INTO code_cover VALUES (?,?,?,?,'daily semgrep')",
                  [(n, p, r, day) for (n, p, r), day in best.items()])
    return f"code cover {len(best)} files"


def code_check(c, files):
    """12-08: did any scan cover this ticket's files? -> {files, covered, missing, repos, how, last}.
    No files named, or none of them in any scan = not checked (the Code faults corner shows no score)."""
    names = sorted(files)
    rows = c.execute(f"SELECT * FROM code_cover WHERE name IN ({','.join('?' * len(names))})", names).fetchall() \\
        if names else []
    cov = sorted({r["name"] for r in rows})
    return {"files": names, "covered": cov, "missing": [n for n in names if n not in cov],
            "repos": sorted({r["repo"] for r in rows})[:6], "how": sorted({r["how"] for r in rows}),
            "last": max((r["scanned_on"] for r in rows), default=None)}


# ------------------------------------------------------------------ network sources''')

sub('''    items = list(groups.values())
    for g in items:''', '''    items = list(groups.values())
    cc = code_check(c, files)   # 12-08: no coverage -> Code faults "Not checked" (WAS 100)
    for g in items:''')

sub('''        if g:
            corners["page"] = min(corners["page"], max(0, min(100, g["score"])))''', '''        if g:
            corners["page"] = min(corners["page"], max(0, min(100, g["score"])))
        if not cc["covered"]:
            corners["code"] = None''')

sub('''"corners": CORNERS, "severities": SEVS,''', '''"corners": CORNERS, "severities": SEVS, "code_check": cc,''')
sub('''Page is also capped by the Mozilla Observatory score. 100 = nothing found."''',
    '''Page is also capped by the Mozilla Observatory score. 100 = nothing found. Code faults has a score only when a semgrep scan covered at least one of the ticket's files; otherwise it says Not checked."''')

sub('''    n, runs = rebuild_scans(c)
    c.commit()
    msg = [f"scans {runs} folders, {n} findings"]''', '''    n, runs = rebuild_scans(c)
    c.commit()
    msg = [f"scans {runs} folders, {n} findings", daily_cover(c)]
    c.commit()''')
P.write_text(s)
print("patched")
