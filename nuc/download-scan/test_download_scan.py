"""test_download_scan.py - proof for download_scan.py against a REAL clamd (sandbox network), with the EICAR test string.

    docker run --rm --network <net with clamd> -e CLAMD_HOST=<clamd> -v <this folder>:/app -w /app python:3.12-slim python test_download_scan.py

Checks: a clean file stays and is remembered; the EICAR file moves to .quarantine with a .why.json and an alert line;
a partial (.part) file and a just-written file are left for later; a file over the limit is listed as unscanned;
a second pass rescans nothing. Variables: root (throw-away Downloads), fails, check().
"""
import json
import os
import pathlib
import sys
import tempfile
import time

root = pathlib.Path(tempfile.mkdtemp())
os.environ.update({"DL_ROOT": str(root), "STATE": str(root.parent / "scan-test.db"), "ALERT": str(root.parent / "dl.alert"),
                   "SETTLE": "2", "CLAMD_MAX_MB": "1"})
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import download_scan as ds  # noqa: E402

fails = 0


def check(label, ok):
    global fails
    print(("PASS " if ok else "FAIL ") + label)
    fails += not ok


eicar = "X5O!P%@AP[4\\PZX54(P^)7CC)7}$EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*"
(root / "movies").mkdir()
(root / "clean.txt").write_text("hello")
(root / "movies" / "evil.com").write_text(eicar)
(root / "half.iso.part").write_text("partial")
(root / "big.bin").write_bytes(b"\0" * (2 * 1048576))
old = time.time() - 10
for p in root.rglob("*"):
    if p.is_file():
        os.utime(p, (old, old))
(root / "fresh.txt").write_text("just now")          # not settled yet
db = ds.open_db()
c = ds.one_pass(db)
q = list((root / ".quarantine").glob("*evil.com"))
check(f"counts {c}", c["clean"] == 1 and c["infected"] == 1 and c["unscanned"] == 1 and c["waiting"] >= 2)
check("EICAR moved to .quarantine", q and not (root / "movies" / "evil.com").exists())
check("why.json names the signature", q and "Eicar" in json.loads(q[0].with_name(q[0].name + ".why.json").read_text())["signature"])
check("alert line written", "QUARANTINED movies/evil.com" in (root.parent / "dl.alert").read_text())
check("clean file left in place", (root / "clean.txt").exists())
check("big file listed as unscanned", "big.bin" in (root / ".scan-report.txt").read_text())
c2 = ds.one_pass(db)
check(f"second pass rescans nothing ({c2})", c2["clean"] == 0 and c2["infected"] == 0 and c2["unscanned"] == 0)
print("ALL PASS" if not fails else f"{fails} FAILED")
sys.exit(1 if fails else 0)
