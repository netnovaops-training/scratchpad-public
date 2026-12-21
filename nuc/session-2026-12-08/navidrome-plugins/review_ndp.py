"""review_ndp.py (2026-12-08): download each repo's newest .ndp into a temp folder (never run), print its manifest
permissions, delete the folder. Usage: py -3 -I review_ndp.py owner/repo [owner/repo ...]"""
import json, os, shutil, subprocess, sys, tempfile, zipfile

for repo in sys.argv[1:]:
    d = tempfile.mkdtemp(prefix="ndp-review-")
    try:
        subprocess.run(["gh", "release", "download", "-R", repo, "--pattern", "*.ndp", "-D", d], capture_output=True)
        for f in os.listdir(d):
            m = json.loads(zipfile.ZipFile(os.path.join(d, f)).read("manifest.json"))
            print("==", repo, "|", f, "|", m.get("name"), m.get("version"), "| by", m.get("author"))
            for k, v in (m.get("permissions") or {}).items():
                v = {x: y for x, y in (v or {}).items() if x != "reason"} if isinstance(v, dict) else v
                print("   ", k, json.dumps(v)[:200])
    finally:
        shutil.rmtree(d, ignore_errors=True)
