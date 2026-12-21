"""test_send.py - proof for the "To Novashare" step of download_scan.py, against a real clamd and a FAKE intake.

    docker run --rm --network <net with clamd> -e CLAMD_HOST=<clamd> -v <this folder>:/app:ro -w /app python:3.12-slim python test_send.py

A fake /upload on 127.0.0.1 records what arrives (headers, file name, bytes) and answers 200 or 500 on demand.
Checks: a clean file in To Novashare/ is sent with the key + sender and moves to sent/ with result.json; a file
outside To Novashare/ is not sent; EICAR in To Novashare/ is quarantined, never sent; a failing intake leaves
the file with .error.json and retries; after SEND_TRIES failures it lands in failed/; the multipart body arrives
whole. Variables: root, got (requests seen by the fake), mode (fake answer), fails, check().
"""
import http.server
import json
import os
import pathlib
import sys
import tempfile
import threading
import time

root = pathlib.Path(tempfile.mkdtemp())
got, mode = [], {"status": 200}


class Fake(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        n = int(self.headers["Content-Length"])
        body = self.rfile.read(n)
        got.append({"key": self.headers.get("X-Drop-Key"), "as": self.headers.get("X-Auth-Email"), "len": n,
                    "body": body})
        self.send_response(mode["status"])
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps({"status": "filed", "kind": "document"} if mode["status"] == 200 else {"detail": "boom"}).encode())

    def log_message(self, *a):
        pass


srv = http.server.HTTPServer(("127.0.0.1", 0), Fake)
threading.Thread(target=srv.serve_forever, daemon=True).start()
os.environ.update({"DL_ROOT": str(root), "STATE": str(root.parent / "send-test.db"), "ALERT": str(root.parent / "s.alert"),
                   "SETTLE": "2", "INTAKE_URL": f"http://127.0.0.1:{srv.server_port}/upload",
                   "INTAKE_KEY": "k-test", "SEND_AS": "jason@example.invalid", "SEND_TRIES": "2"})
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import download_scan as ds  # noqa: E402

fails = 0


def check(label, ok):
    global fails
    print(("PASS " if ok else "FAIL ") + label)
    fails += not ok


def age(*paths):
    old = time.time() - 10
    for p in paths:
        os.utime(p, (old, old))


send = root / "To Novashare"
send.mkdir()
(send / "paper.pdf").write_bytes(b"%PDF-1.4 hello")
(root / "keep.txt").write_text("not for novashare")
(send / "evil.com").write_text("X5O!P%@AP[4\\PZX54(P^)7CC)7}$EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*")
age(send / "paper.pdf", root / "keep.txt", send / "evil.com")
db = ds.open_db()
c = ds.one_pass(db)
check(f"one sent, one quarantined ({c})", c["sent"] == 1 and c["infected"] == 1)
check("only paper.pdf reached intake", len(got) == 1 and b"%PDF-1.4 hello" in got[0]["body"] and b"paper.pdf" in got[0]["body"])
check("key and sender sent", got and got[0]["key"] == "k-test" and got[0]["as"] == "jason@example.invalid")
check("multipart body complete (Content-Length matches)", got and got[0]["len"] == len(got[0]["body"]) and got[0]["body"].rstrip().endswith(b"--"))
check("moved to sent/ with result.json", (send / "sent" / "paper.pdf").exists()
      and json.loads((send / "sent" / "paper.pdf.result.json").read_text())["status"] == "filed")
check("file outside To Novashare stays and is not sent", (root / "keep.txt").exists())
check("EICAR never sent", not any(b"EICAR" in g["body"] for g in got))

mode["status"] = 500
(send / "report.pdf").write_bytes(b"%PDF report")
age(send / "report.pdf")
c1 = ds.one_pass(db)
check(f"intake 500 -> retry, file stays with .error.json ({c1})", c1["send-retry"] == 1 and (send / "report.pdf").exists()
      and (send / "report.pdf.error.json").exists())
c2 = ds.one_pass(db)
check(f"second failure -> failed/ ({c2})", c2["send-failed"] == 1 and (send / "failed" / "report.pdf").exists()
      and not (send / "report.pdf.error.json").exists())
c3 = ds.one_pass(db)
check(f"nothing more happens ({c3})", sum(c3[k] for k in ("sent", "send-failed", "send-retry")) == 0)
print("ALL PASS" if not fails else f"{fails} FAILED")
sys.exit(1 if fails else 0)
