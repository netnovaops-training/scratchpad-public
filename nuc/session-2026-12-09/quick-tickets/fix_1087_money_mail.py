"""1087 P2-OPS-money-mail-resends-old-messages-node (2026-12-09). Run on the NUC.
money_daily.sh: stop before mailing when node money_daily.mjs failed (PIPESTATUS, the pipe hid it).
money_mail.py: mail nothing when messages.json is not from today (New York); log one line."""
import pathlib, shutil
H = pathlib.Path.home() / "money-autopilot"
sh, py = H / "money_daily.sh", H / "money_mail.py"
for p in (sh, py):
    shutil.copy2(p, p.with_name(p.name + ".bak-1087-20261209"))
s = sh.read_text()
old = 'node money_daily.mjs 2>&1 | grep -E "^20[0-9]{2}-|Error" | tail -3\n[ "$1" = "test" ] && exit 0\n'
assert s.count(old) == 1
s = s.replace(old, old.replace('| tail -3\n', '| tail -3\nrc=${PIPESTATUS[0]}   # 1087 (12-09): the pipe hid a failed run, so an old messages.json was mailed again\n', 1)
              + 'if [ "$rc" -ne 0 ]; then echo "$(date +%F) money_daily.mjs FAILED rc $rc: nothing mailed"; exit 1; fi\n')
sh.write_text(s)
q = py.read_text()
old = 'msgs = data["messages"]\n'
assert q.count(old) == 1
q = q.replace(old, '''# 1087 (12-09): never re-mail an old run. The job writes data["date"] as the New York date of the run.
import datetime as _dt, zoneinfo as _zi
_today = _dt.datetime.now(_zi.ZoneInfo("America/New_York")).date().isoformat()
if data.get("date") != _today:
    print(_today, f"messages.json is from {data.get('date')}, not today: nothing mailed")
    sys.exit(0)
''' + old)
py.write_text(q)
print("patched")
