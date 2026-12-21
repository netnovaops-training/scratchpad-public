"""12-08 Jason: delete the beta write-test tickets #1163 and #1164 (both "Beta write test (safe to close)").
Run on the NUC under the Paperless job's lock:
    flock /tmp/closed-paperless.lock python3 delete_beta_test_tickets.py
Ticket files and report data go to the NUC trash (trash-put, restorable). Their Paperless copies go to the Paperless
trash (restorable). Both are dropped from closed-paperless.json, and the ticket index is rebuilt."""
import json
import subprocess
import sys
from pathlib import Path

H = Path.home()
sys.path.insert(0, str(H / "learning-src"))
sys.path.insert(0, str(H))   # paperless_load.py lives in ~ (as closed_to_paperless.py imports it)
sys.path.insert(0, str(H / "nuc-homelab/bin"))
import paperless_load as pl  # noqa: E402
import tickets_lib as tl  # noqa: E402

NAMES = {"P3-DOC-beta-write-test-safe-close": 1163, "P3-DOC-beta-write-test-safe-close-2": 1164}
TD = H / "nuc-homelab/tickets"
files = [TD / "closed" / f"{n}.md" for n in NAMES] + [TD / "report-data" / f"{n}.json" for n in NAMES]
for f in files:   # check each is really the test ticket before moving it
    if f.suffix == ".md":
        assert "**Title:** Beta write test (safe to close)" in f.read_text(encoding="utf-8"), f
subprocess.run(["trash-put", *[str(f) for f in files if f.exists()]], check=True)
tok = pl.token()
for n, tid in NAMES.items():
    title = f"Ticket #{tid}: Beta write test (safe to close)"
    old = pl.api(tok, "/api/documents/?page_size=10&fields=id&title__iexact=" + pl.urllib.parse.quote(title))
    for d in old.get("results", []):
        pl.api(tok, f"/api/documents/{int(d['id'])}/", method="DELETE")
        print("paperless trashed", d["id"], title)
st = H / "ticket-stats/closed-paperless.json"
done = json.loads(st.read_text())
for n in NAMES:
    done.pop(n, None)
st.write_text(json.dumps(done, indent=1))
tl.build_index()
print("done: trashed", len(files), "files; index rebuilt")
