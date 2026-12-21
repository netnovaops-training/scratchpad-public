"""test_no_web_pages.py - proof that route_file() refuses saved web pages and keeps nothing (2026-12-20, Jason:
"saved web pages are never kept"). Run with the intake source mounted (scanner off, model unreachable):
    docker run --rm -v "$PWD":/app -w /app --entrypoint python3 nuc-homelab-intake test_no_web_pages.py
Checks: .html/.mht/.MHTML are refused with 415 and their bytes are deleted; a .txt next to it is still filed.
Variables: ROOT (throw-away folder), fails (FAIL count).
"""
import os
import pathlib
import sys
import tempfile

ROOT = pathlib.Path(tempfile.mkdtemp())
for d in ("unsorted", "stage", "tmp", "quarantine", "media/general", "jobs"):
    (ROOT / d).mkdir(parents=True)
os.environ.update({
    "INTAKE_KEY": "k-test", "INTAKE_TOKEN": "t-test", "INTAKE_UNSORTED": str(ROOT / "unsorted"),
    "INTAKE_LOG": str(ROOT / "unsorted" / "log"), "INTAKE_STAGE": str(ROOT / "stage"), "TMPDIR": str(ROOT / "tmp"),
    "INTAKE_QUARANTINE": str(ROOT / "quarantine"), "CLAMD_HOST": "", "LLM_BASE": "http://10.255.255.1",
    "INTAKE_LLM_TIMEOUT": "1", "AUTH_LEVELS_URL": "http://10.255.255.1/a", "GOTENBERG_URL": "http://10.255.255.1:3000",
    "INTAKE_RESERVE_MB": "1", "INTAKE_JOBS": str(ROOT / "jobs"),
})
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import app  # noqa: E402
from fastapi import HTTPException  # noqa: E402

fails = 0


def check(name, ok):
    global fails
    fails += not ok
    print(("PASS " if ok else "FAIL ") + name, flush=True)


for name in ("saved.html", "is acorns worth it - Google Search.mht", "PAGE.MHTML"):
    tmp = ROOT / "tmp" / name
    tmp.write_bytes(b"<html><body>a page</body></html>")
    try:
        app.route_file(tmp, name, tmp.stat().st_size, "jason@example.invalid")
        check(f"{name}: refused", False)
    except HTTPException as e:
        check(f"{name}: refused with 415", e.status_code == 415)
    check(f"{name}: bytes deleted", not tmp.exists())
kept = [p for p in (ROOT / "unsorted").rglob("*") if p.is_file() and p.suffix.lower() in (".html", ".mht", ".mhtml")]
check("no web page anywhere in unsorted", not kept)

tmp = ROOT / "tmp" / "note.txt"
tmp.write_text("a plain note")
try:
    app.route_file(tmp, "note.txt", tmp.stat().st_size, "jason@example.invalid")
    check("a .txt is still filed", True)
except HTTPException as e:
    check(f"a .txt is still filed (got {e.status_code})", e.status_code != 415)

print("ALL PASS" if not fails else "SOME FAILED")
sys.exit(1 if fails else 0)
