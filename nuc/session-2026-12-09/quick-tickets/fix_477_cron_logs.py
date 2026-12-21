"""477 P2-SEC-nine-cron-lines-send-output-dev (2026-12-09). Run on the NUC as server.
Every live crontab line that threw its output away (>/dev/null 2>&1) or had no redirect at all now appends to
~/logs/cron-<job>.log. The every-minute enginestats keeps stdout off and logs only errors. Adds a weekly
cron_log_check.py (Sunday 08:41) that mails Jason the error lines and trims big logs.
Saves the old crontab to ~/crontab.bak-477-20261209 first."""
import pathlib, re, subprocess
H = pathlib.Path.home()
old = subprocess.run(["crontab", "-l"], capture_output=True, text=True, check=True).stdout
(H / "crontab.bak-477-20261209").write_text(old)
NOLOG = ("_ensure.sh", "pass-relogin.sh", "crowdsec_home_wan.sh", "github_mirror")   # have their own logs / quiet keepers
out, changed = [], []
for line in old.splitlines():
    s = line.strip()
    if not s or s.startswith("#") or "cron-" in s and "/logs/" in s:
        out.append(line); continue
    m = re.search(r"([\w.-]+)\.(sh|py)\b", s) or re.search(r"docker restart (\w+)", s)
    name = (m.group(1) if m else "misc").replace("_", "-")
    log = f"$HOME/logs/cron-{name}.log"
    if s.endswith(">/dev/null 2>&1") and "&& git" not in s:
        body = s[: -len(">/dev/null 2>&1")].rstrip()
        new = f"{body} >/dev/null 2>>{log}" if s.startswith("* * * * *") else f"{body} >> {log} 2>&1"
        out.append(new); changed.append(name)
    elif ">" not in s and not any(k in s for k in NOLOG):
        out.append(f"{s} >> {log} 2>&1"); changed.append(name)
    else:
        out.append(line)
out.append("# 477 (2026-12-09): weekly scan of ~/logs/cron-*.log for errors; mails Jason only when it finds some")
out.append("41 8 * * 0 /usr/bin/python3 $HOME/bin/cron_log_check.py >> $HOME/logs/cron-log-check.log 2>&1")
subprocess.run(["crontab", "-"], input="\n".join(out) + "\n", text=True, check=True)
print("logged now:", ", ".join(changed))
