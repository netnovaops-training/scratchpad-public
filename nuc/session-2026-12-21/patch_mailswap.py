"""patch_mailswap.py (2026-12-21, Jason: "the pi is far cheaper to power"): msdee sends Print Dammit mail first;
the NUC is the backup and only sends emails that waited PD_MIN_AGE seconds (cron sets 600). Default 0 = unchanged."""
import pathlib
p = pathlib.Path("pd_mailq.py")
s = p.read_text()
a = '''    todo = json.loads(call("/api/mailq"))\n'''
b = '''    age = int(__import__("os").environ.get("PD_MIN_AGE", "0"))   # 12-21: NUC = backup (600), msdee = first (0)
    todo = [x for x in json.loads(call("/api/mailq")) if x.get("at", 0) < __import__("time").time() - age]\n'''
assert s.count(a) == 1
p.write_text(s.replace(a, b))
print("ok")
