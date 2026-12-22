"""12-21 AFK: pd_mailq.py claims each email before sending (NUC + Pi backup sender never both send). In place (r+)."""
from pathlib import Path
p = Path.home() / "nuc-homelab/bin/pd_mailq.py"
f = open(p, "r+"); s = f.read()
a = "    for x in todo:\n"
b = '''    for x in todo:
        if not dry:   # 12-21: the other sender (NUC or Mom's Pi) may have it already
            try:
                call("/api/mailq/claim", {"id": x["id"], "to": x["to"]})
            except Exception:  # noqa: BLE001  409 = taken, or busy: next run
                continue
'''
if "/api/mailq/claim" not in s:
    assert s.count(a) == 1
    s = s.replace(a, b, 1); f.seek(0); f.write(s); f.truncate()
f.close()
print("ok")
