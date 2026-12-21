"""AFK h 2026-12-09: quiet_failures.py --alert FILE (write the list to FILE only when something is listed).
Run in the nuc-homelab checkout's bin/ (worktree ~/afk-wt-h/bin)."""
from pathlib import Path

p = Path("quiet_failures.py")
s = p.read_text()


def sub(a, b):
    global s
    assert s.count(a) == 1, a[:60]
    s = s.replace(a, b)


sub("Run: ~/nuc-homelab/bin/quiet_failures.py [HOURS=24] [--min N=20]\n",
    "Run: ~/nuc-homelab/bin/quiet_failures.py [HOURS=24] [--min N=20] [--alert FILE]\n"
    "--alert FILE (12-09): also write the list to FILE, only when something is listed, for nuc_alert_mail.py (mails\n"
    "and removes the ~/*.alert notes it knows). Nothing listed = FILE untouched. The only write this script makes.\n")
sub('    low = int(argv.pop(argv.index("--min") + 1)) if "--min" in argv else 20\n',
    '    low = int(argv.pop(argv.index("--min") + 1)) if "--min" in argv else 20\n'
    '    alert = Path(argv.pop(argv.index("--alert") + 1)) if "--alert" in argv else None\n')
old_loop = [l for l in s.splitlines(keepends=True) if "for n, kb, last, p, top in sorted(rows" in l]
assert len(old_loop) == 1
i = s.index(old_loop[0])
j = s.index("\n", s.index("print(", i)) + 1
body = s[i:j]
new = ("    out = [f\"{n:6}  {kb:6}K  last {last:11}  {p}\\n        {top}\" for n, kb, last, p, top in sorted(rows, reverse=True)]\n"
       "    for line in out:\n"
       "        print(line)\n"
       "    if out and alert:\n"
       "        alert.write_text(f\"Logs with {low}+ error lines in the last {hours} h (quiet_failures.py):\\n\\n\" + \"\\n\".join(out) + \"\\n\")\n")
s = s[:i] + new + s[j:]
p.write_text(s)
print("patched; replaced:\n" + body)
