"""env_survey.py - names-only survey of .env files: duplicates and plain secrets (2026-12-07).

    py -3.14 -I D:\\scratchpad\\tools\\env_survey.py FILE [FILE ...]
    ssh nuc "python3 - FILE ..." < env_survey.py        (same script on the NUC, read from stdin)

Never prints a value. For each file it reports:
  - DUP-NAME: a NAME set on more than one line (compose/pass-cli use the LAST one; earlier lines are dead).
  - DUP-VALUE: two or more NAMES holding the same plain value (sha256 prefix match), e.g. one password copied
    under two names; candidates for one Pass item referenced twice.
  - PLAIN-SECRET: a plain (non pass://) value whose NAME looks like a secret (KEY, TOKEN, SECRET, PASSWORD, ...)
    or whose value looks like one (long random string). These should become pass:// references.
  - counts: lines, refs, plain secrets, plain settings.
A NAME that is also set in another listed file is reported as CROSS-FILE (with whether the fingerprints match).
Fingerprints are the first 8 hex chars of sha256 and are only printed to pair duplicates, never the value.
Verified 2026-12-07 on PC ai-stack .env and NUC nuc-homelab .env + secrets.refs.
"""
import collections
import hashlib
import re
import sys

SECRET_NAME = re.compile(r"(KEY|TOKEN|SECRET|PASSWORD|PASSWD|PASS$|PWD|_SID$|AUTH|PRIVATE|CREDENTIAL|DSN|SALT|"
                         r"COOKIE|SIGNING|WEBHOOK|BEARER|API_?ID|CLIENT_ID|HASH)", re.I)
NOT_SECRET_NAME = re.compile(r"(_FILE$|_PATH$|_DIR$|_URL$|_HOST$|_PORT$|_USER(NAME)?$|_ENABLED$|_VAULT$)", re.I)


def fp(v: str) -> str:
    """First 8 hex chars of sha256(value): pairs duplicates without revealing the value."""
    return hashlib.sha256(v.encode()).hexdigest()[:8]


def looks_random(v: str) -> bool:
    """True for long token-shaped values (20+ chars, mixed letters+digits, no spaces or slashes)."""
    return (len(v) >= 20 and " " not in v and "/" not in v
            and bool(re.search(r"[A-Za-z]", v)) and bool(re.search(r"\d", v)))


def parse(path: str):
    """Yield (lineno, name, value) for every NAME=value line; quotes and CR stripped."""
    with open(path, encoding="utf-8", errors="replace") as f:
        for n, line in enumerate(f, 1):
            m = re.match(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)=(.*)$", line.rstrip("\r\n"))
            if m:
                v = m.group(2).strip()
                if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
                    v = v[1:-1]
                yield n, m.group(1), v


def main(paths):
    seen = {}  # name -> list of (path, fp, is_ref)
    for path in paths:
        rows = list(parse(path))
        by_name = collections.defaultdict(list)
        by_val = collections.defaultdict(list)
        refs = plain_secret = plain_setting = 0
        print(f"=== {path}")
        for n, name, v in rows:
            by_name[name].append(n)
            is_ref = v.startswith("pass://")
            seen.setdefault(name, []).append((path, fp(v), is_ref))
            if is_ref:
                refs += 1
                continue
            if v and len(v) >= 8 and not v.isdigit() and v.lower() not in ("true", "false"):
                by_val[fp(v)].append(name)
            secretish = (SECRET_NAME.search(name) and not NOT_SECRET_NAME.search(name)) or looks_random(v)
            if v and secretish:
                plain_secret += 1
                print(f"PLAIN-SECRET  line {n:4}  {name}  (len {len(v)})")
            else:
                plain_setting += 1
        for name, lines in by_name.items():
            if len(lines) > 1:
                print(f"DUP-NAME      {name}  lines {lines}  (last one wins)")
        for f_, names in by_val.items():
            if len(set(names)) > 1:
                print(f"DUP-VALUE     fp {f_}  {sorted(set(names))}")
        print(f"counts: lines {len(rows)}, refs {refs}, plain secrets {plain_secret}, plain settings {plain_setting}")
    for name, hits in seen.items():
        files = {h[0] for h in hits}
        if len(files) > 1:
            same = len({h[1] for h in hits}) == 1
            print(f"CROSS-FILE    {name}  in {sorted(files)}  {'same value' if same else 'DIFFERENT values/refs'}")


if __name__ == "__main__":
    main(sys.argv[1:])
