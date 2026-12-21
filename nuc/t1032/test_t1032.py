"""test_t1032.py - T1032 (2026-11-26 autopilot): /healthz checks the Novashare E2E relay and its workers.

Self-contained: run INSIDE the patched image:   docker run --rm --entrypoint python IMAGE test_t1032.py
Temp folders and fake people (example.invalid); no network. Checks, in order:
  1 under the app lifespan: 200, relay block db/dir ok, sweep + push started and alive, leftovers ok;
  2 garbage devices.db (not a database) -> 503 "device database not answering";
  3 relay folder unwritable (a FILE where the folder should be) -> 503 "relay folder not writable";
  4 sweep last good run older than 3 x EVERY_S -> 503; a dead sweep thread -> 503 "relay sweep stopped";
  5 push start refused by the database -> 503; push thread died -> 503; push off (no key) alone stays 200;
  6 workers never started (no lifespan) -> information only, 200;
  7 a missing devices.db in a read-only folder -> 503 (the T1032 Do line's "broken db path" test).
Last line: ALL PASS / SOME FAILED.
Variables: fails, check(), T (temp dir), H() (GET /healthz -> (status, json)).
"""
import os
import pathlib
import sys
import tempfile
import threading
import time

T = pathlib.Path(tempfile.mkdtemp(prefix="t1032-"))
(T / "drop.toml").write_text('[brand]\nname = "Novashare"\ntheme = "horizon"\n[[person]]\nid = "jason"\n'
                             'name = "Jason"\nemails = ["j@example.invalid"]\n')
os.environ.update(dict(
    DROP_CONFIG=str(T / "drop.toml"), INTAKE_KEY="k-test", INTAKE_TOKEN="t-test", INTAKE_ALLOWED_PEERS="127.0.0.1",
    INTAKE_STAGE=str(T / "stage"), INTAKE_UNSORTED=str(T / "unsorted"), INTAKE_LOG=str(T / "intake.log"),
    INTAKE_DEVICES_DB=str(T / "devices.db"), INTAKE_RELAY_DIR=str(T / "relay"),
    INTAKE_RELAY_AUDIT_DIR=str(T / "audit"), INTAKE_MAX_MB="64", INTAKE_RESERVE_MB="1",
    INTAKE_RELAY_SWEEP_FIRST_S="1", INTAKE_RELAY_SWEEP_S="3600",
    LLM_BASE="http://10.255.255.1", AUTH_LEVELS_URL="http://10.255.255.1", GOTENBERG_URL="http://10.255.255.1"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import app  # noqa: E402
import devices  # noqa: E402
import push  # noqa: E402
import scan  # noqa: E402
import sweep  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

scan.ENABLED = False          # no clamd in the test image: only the relay part is under test here
fails = 0


def check(label, ok):
    global fails
    print(("PASS " if ok else "FAIL ") + label, flush=True)
    fails += not ok


def H(c):
    r = c.get("/healthz")
    return r.status_code, r.json()


def has(body, words):
    return any(words in p for p in body.get("problems", []))


# 1 ------------------------------------------------------------------ healthy, under the lifespan
with TestClient(app.app, client=("127.0.0.1", 50000)) as C:
    for _ in range(30):
        if sweep.WORKER.last_ok and push.WORKER.started:
            break
        time.sleep(0.1)
    st, b = H(C)
    r = b.get("relay", {})
    check(f"healthy: 200 (got {st}, problems {b.get('problems')})", st == 200)
    check("healthy: db ok, dir ok", r.get("db") == "ok" and r.get("dir") == "ok")
    check("healthy: sweep started + alive, age small",
          r.get("sweep", {}).get("alive") is True and (r["sweep"].get("age_s") or 0) < 60)
    check("healthy: push started + alive, not refused",
          r.get("push", {}).get("alive") is True and r["push"].get("refused") is False)
    check("healthy: push off (no VAPID key in the test) is not a problem", r["push"].get("key_on") is False)
    check("healthy: leftovers task ok", r.get("leftovers") == "ok")
    check("healthy: no probe file left in the relay folder", not list((T / "relay").glob(".healthz-*")))

    # 2 -------------------------------------------------------------- garbage db file
    db = T / "devices.db"
    for side in ("devices.db-wal", "devices.db-shm"):
        (T / side).unlink(missing_ok=True)
    keep = db.read_bytes()
    db.write_bytes(b"this is not a database" * 100)
    st, b = H(C)
    check(f"garbage db: 503 + 'device database not answering' (got {st})",
          st == 503 and has(b, "device database not answering") and b["relay"]["db"] == "down")
    db.write_bytes(keep)
    st, b = H(C)
    check(f"db restored: 200 again (got {st}, {b.get('problems')})", st == 200)

    # 3 -------------------------------------------------------------- relay folder unwritable
    rel = T / "relay"
    rel.rename(T / "relay.away")
    rel.write_text("a file, not a folder")
    st, b = H(C)
    check(f"relay folder not writable: 503 (got {st})", st == 503 and has(b, "relay folder not writable"))
    rel.unlink()
    (T / "relay.away").rename(rel)

    # 4 -------------------------------------------------------------- stale sweep, dead sweep thread
    real = sweep.WORKER.last_ok
    sweep.WORKER.last_ok = time.time() - 3 * sweep.EVERY_S - 5
    st, b = H(C)
    check(f"sweep older than 3 x EVERY_S: 503 (got {st})", st == 503 and has(b, "relay sweep has not worked"))
    sweep.WORKER.last_ok = real
    th = sweep.WORKER._thread
    sweep.WORKER._thread = threading.Thread(target=lambda: None)     # a thread that is not alive
    st, b = H(C)
    check(f"dead sweep thread: 503 'relay sweep stopped' (got {st})", st == 503 and has(b, "relay sweep stopped"))
    sweep.WORKER._thread = th

    # 5 -------------------------------------------------------------- push refused / died
    pth = push.WORKER._thread
    push.WORKER.refused = True
    st, b = H(C)
    check(f"push start refused: 503 (got {st})", st == 503 and has(b, "push worker not started"))
    push.WORKER.refused = False
    push.WORKER._thread = threading.Thread(target=lambda: None)
    st, b = H(C)
    check(f"push thread died: 503 (got {st})", st == 503 and has(b, "push worker stopped"))
    push.WORKER._thread = pth
    st, b = H(C)
    check(f"all restored: 200 (got {st}, {b.get('problems')})", st == 200)

    # real refusal path: start() on a broken db must set refused (it only logged before T1032)
    w = push._Worker()
    old_db = push._db

    def _refuse():
        raise devices.Refuse(503, "devices_unavailable", "x")
    push._db = _refuse
    try:
        w.start()
    finally:
        push._db = old_db
    check("push._Worker.start() on a refusing db: refused True, not started",
          w.health()["refused"] is True and w.health()["started"] is False)

# after the lifespan: sweep thread stopped; healthz outside a lifespan must not cry about it forever? It does
# (started stays True, alive False) - that is right for a stopped server; reset to the "never started" state:
# 6 ------------------------------------------------------------------ never started = information only
sweep.WORKER.started = False
push.WORKER.started = False
C2 = TestClient(app.app, client=("127.0.0.1", 50000))
st, b = H(C2)
check(f"workers never started (no lifespan): 200, information only (got {st}, {b.get('problems')})", st == 200)

# 7 ------------------------------------------------------------------ missing db in a read-only folder
ro = T / "ro"
ro.mkdir()
ro.chmod(0o500)
os.environ["INTAKE_DEVICES_DB"] = str(ro / "devices.db")
st, b = H(C2)
if os.geteuid() == 0:
    print("SKIP read-only folder test: running as root (root writes anyway)")
else:
    check(f"missing db in a read-only folder: 503 (got {st})", st == 503 and has(b, "device database not answering"))
os.environ["INTAKE_DEVICES_DB"] = str(T / "devices.db")

print("ALL PASS" if fails == 0 else f"SOME FAILED ({fails})")
