"""patch_code_dirs.py - 2026-12-08 follow-up to patch_code_cover.py: 155 of 1173 tickets name only FOLDERS in
Affected Files (e.g. "ai-stack/rust/auth"), so they could never be checked. Adds ticket_dirs(t) (last 1-3 parts of
each folder path), and:
  - code_check(c, files, dirs): a folder counts as covered when a scanned file sits inside it
  - for_ticket: a finding whose file sits inside one of the ticket's folders matches ("same folder: x")
Edits ~/nuc-homelab/bin/sec_findings.py in place (patch_code_cover.py first). Refuses to run twice."""
import pathlib
import sys

P = pathlib.Path.home() / "nuc-homelab/bin/sec_findings.py"
s = P.read_text()
if "def ticket_dirs" in s:
    sys.exit("already patched")


def sub(old, new):
    global s
    if s.count(old) != 1:
        sys.exit(f"anchor not found once: {old[:70]!r}")
    s = s.replace(old, new)


sub('''def code_check(c, files):''', '''def ticket_dirs(t):
    """12-08: folder paths named in Affected Files (no file extension), as their last 1-3 parts, lower case:
    "PC ai-stack/rust/auth (no invite code)" -> {"ai-stack/rust/auth"}. A single bare word never counts."""
    out = set()
    for x in re.split(r"[;,\\s()]+", t["fields"].get("Affected Files", "")):
        x = x.strip("`~'\\".:").replace("\\\\", "/").rstrip("/")
        if "/" not in x or x.startswith("http") or re.search(r"\\.[A-Za-z0-9]{1,6}$", x) or "*" in x:
            continue
        parts = [p for p in x.split("/") if p and p not in (".", "..")]
        if len(parts) >= 2:
            out.add("/".join(parts[-3:]).lower())
    return out


def in_dir(path, d):
    """Is file `path` inside folder `d` (d given as its last parts)?"""
    return ("/" + str(path).lower() + "/").find("/" + d + "/") >= 0


def code_check(c, files, dirs=()):''')

sub('''    rows = c.execute(f"SELECT * FROM code_cover WHERE name IN ({','.join('?' * len(names))})", names).fetchall() \\
        if names else []
    cov = sorted({r["name"] for r in rows})
    return {"files": names, "covered": cov, "missing": [n for n in names if n not in cov],''', '''    rows = c.execute(f"SELECT * FROM code_cover WHERE name IN ({','.join('?' * len(names))})", names).fetchall() \\
        if names else []
    for d in sorted(dirs):
        rows += c.execute("SELECT * FROM code_cover WHERE ('/' || lower(path) || '/') LIKE ?", (f"%/{d}/%",)).fetchall()
    cov = sorted({r["name"] for r in rows if r["name"] in names} | {d for d in dirs if any(in_dir(r["path"], d) for r in rows)})
    names = names + sorted(dirs)
    return {"files": names, "covered": cov, "missing": [n for n in names if n not in cov],''')

sub('''    for r in c.execute("SELECT * FROM findings WHERE first_seen <= ?", (d1,)):
        why = _match(r, files, conts, kws, page, host)''', '''    dirs = ticket_dirs(t)
    for r in c.execute("SELECT * FROM findings WHERE first_seen <= ?", (d1,)):
        why = _match(r, files, conts, kws, page, host) or next(
            (f"same folder: {d}" for d in dirs if r["file"] and r["corner"] == "code" and in_dir(r["file"], d)), "")''')

sub('''    cc = code_check(c, files)''', '''    cc = code_check(c, files, dirs)''')
P.write_text(s)
print("patched")
