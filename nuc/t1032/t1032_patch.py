"""t1032_patch.py - T1032 (2026-11-26 autopilot): Novashare /healthz also checks the E2E relay and its workers.

    python3 t1032_patch.py <intake folder>      patches sweep.py, push.py, app.py in place (run on a COPY first)

Before: /healthz (app.py) stayed 200 when devices.db failed, the relay folder was unwritable, the relay sweep kept
failing, or the push worker never started (push.py start() returned early on a database refusal and nobody knew).
After: both workers keep a small health record (started / alive / last good sweep / last error type), and /healthz
adds a "relay" block: db (a real read of sqlite_master, 1 s timeout), dir (write+delete a probe file), sweep
(503 if stopped or the last good sweep is older than 3 x EVERY_S), push (503 if start was refused or the thread
died; "push off, no key" is information only), leftovers (the hourly resumable task; information only).
Idempotent: a file that already holds the new text is left alone ("new in s" = done; the T1027 lesson).
Variables: W (folder), EDITS (file -> list of (old, new)).
"""
import pathlib
import sys

W = pathlib.Path(sys.argv[1])

SWEEP_OLD1 = '''        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, name="novashare-sweep", daemon=True)'''
SWEEP_NEW1 = '''        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        # T1032 (2026-11-26): health record for /healthz. last_ok is seeded at start, so the first FIRST_S seconds
        # do not read as "never swept"; last_err holds the exception TYPE only (never its text: no paths or names).
        self.started = False
        self.last_ok = 0.0
        self.last_err: str | None = None

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop.clear()
        self.started, self.last_ok, self.last_err = True, time.time(), None
        self._thread = threading.Thread(target=self._loop, name="novashare-sweep", daemon=True)'''

SWEEP_OLD2 = '''            try:
                sweep_once()
            except Exception as e:  # noqa: BLE001  (the loop must survive anything; logged without detail)
                _say(f"ERROR relay sweep: {type(e).__name__}")
            wait = EVERY_S'''
SWEEP_NEW2 = '''            try:
                res = sweep_once()
                # T1032: a lease skip is NOT a good sweep (another holder is sweeping, or a stuck lease); if it
                # lasts past 3 x EVERY_S, /healthz says so instead of staying green.
                if "skipped" not in res:
                    self.last_ok, self.last_err = time.time(), None
            except Exception as e:  # noqa: BLE001  (the loop must survive anything; logged without detail)
                self.last_err = type(e).__name__
                _say(f"ERROR relay sweep: {type(e).__name__}")
            wait = EVERY_S

    def health(self) -> dict:
        """T1032: started / alive / seconds since the last good sweep / last error type, for app.healthz."""
        alive = self._thread is not None and self._thread.is_alive()
        age = int(time.time() - self.last_ok) if self.started else None
        return {"started": self.started, "alive": alive, "age_s": age, "last_err": self.last_err}'''

PUSH_OLD1 = '''        self._wake = threading.Event()
        self._thread: threading.Thread | None = None
'''
PUSH_NEW1 = '''        self._wake = threading.Event()
        self._thread: threading.Thread | None = None
        # T1032 (2026-11-26): health record for /healthz. refused = start() gave up because the database refused
        # (before T1032 that was only a log line and /healthz stayed 200); key_on False = push off, information only.
        self.started = False
        self.refused = False
        self.key_on = False
'''
PUSH_OLD2 = '''            _say("ERROR push: the database is not available; push worker not started")
            return'''
PUSH_NEW2 = '''            _say("ERROR push: the database is not available; push worker not started")
            self.refused = True
            return'''
PUSH_OLD3 = '''        self._thread = threading.Thread(target=self._loop, name="novashare-push", daemon=True)
        self._thread.start()
'''
PUSH_NEW3 = '''        self._thread = threading.Thread(target=self._loop, name="novashare-push", daemon=True)
        self._thread.start()
        self.started, self.refused, self.key_on = True, False, bool(on)

    def health(self) -> dict:
        """T1032: started / refused / alive / key_on, for app.healthz."""
        alive = self._thread is not None and self._thread.is_alive()
        return {"started": self.started, "refused": self.refused, "alive": alive, "key_on": self.key_on}
'''

APP_OLD1 = '''@contextlib.asynccontextmanager
async def _lifespan(_app):'''
APP_NEW1 = '''# T1032 (2026-11-26): the hourly leftovers task, kept so /healthz can see if it died (information only).
_LEFTOVER_TASK = None


@contextlib.asynccontextmanager
async def _lifespan(_app):'''
APP_OLD2 = '''    task = asyncio.create_task(resumable.sweep_loop())
'''
APP_NEW2 = '''    task = asyncio.create_task(resumable.sweep_loop())
    global _LEFTOVER_TASK
    _LEFTOVER_TASK = task
'''
APP_OLD3 = '''@app.get("/healthz")
def healthz():'''
APP_NEW3 = '''def _relay_health(problems: list) -> dict:
    """T1032 (2026-11-26): the E2E relay part of /healthz. Appends plain-words failures to `problems`.

    Before T1032 healthz stayed 200 with a dead devices.db, an unwritable relay folder, a failing sweep or a
    push worker that never started. Checks: db = a real read of sqlite_master with a 1 s timeout (SELECT 1 alone
    never touches the file, so a garbage file would pass); a missing db file goes through devices._db(), which
    creates it the way the first real request would (a read-only folder then fails here). dir = write + delete
    a probe file in the relay root (the sweep leaves non-id names alone). sweep / push from their workers'
    health(); a worker that was never started (tests without the lifespan) is information, not a failure.
    """
    import sqlite3

    import devices
    import push
    import relay
    import sweep as _sw
    out: dict = {}
    path = devices.db_path()
    try:
        if path.exists():
            c = sqlite3.connect(path.resolve().as_uri() + "?mode=rw", uri=True, timeout=1)
        else:
            c = devices._db()
        try:
            c.execute("SELECT count(*) FROM sqlite_master").fetchone()
        finally:
            c.close()
        out["db"] = "ok"
    except (sqlite3.Error, OSError, devices.Refuse) as e:
        out["db"] = "down"
        problems.append(f"device database not answering ({type(e).__name__})")
    try:
        import secrets as _secrets
        root = relay.relay_dir()
        root.mkdir(mode=0o700, parents=True, exist_ok=True)
        probe = root / f".healthz-{_secrets.token_hex(4)}"
        probe.write_text("ok")
        probe.unlink()
        out["dir"] = "ok"
    except OSError as e:
        out["dir"] = "not writable"
        problems.append(f"relay folder not writable: {e.strerror or 'error'}")
    s = _sw.WORKER.health()
    out["sweep"] = s
    if s["started"]:
        if not s["alive"]:
            problems.append("relay sweep stopped")
        elif s["age_s"] is not None and s["age_s"] > 3 * _sw.EVERY_S:
            problems.append(f"relay sweep has not worked for {s['age_s'] // 60} min")
    p = push.WORKER.health()
    out["push"] = p
    if p["refused"]:
        problems.append("push worker not started (database refused)")
    elif p["started"] and not p["alive"]:
        problems.append("push worker stopped")
    t = _LEFTOVER_TASK
    out["leftovers"] = "off" if t is None else ("stopped" if t.done() else "ok")
    return out


@app.get("/healthz")
def healthz():'''
APP_OLD4 = '''    body = {"ok": not problems, "free_mb": free_mb, "problems": problems, "failed": failed,'''
APP_NEW4 = '''    relay_h = _relay_health(problems)          # T1032: may add problems, so it runs before "ok" is decided
    body = {"ok": not problems, "free_mb": free_mb, "problems": problems, "failed": failed, "relay": relay_h,'''

# test_relay.py:437 (step 2, 2026-11-24) asserted the OLD design ("relay" not in /healthz). T1032 adds the block
# on purpose, so the check now asserts it is there. Found by harden_sbx.sh test: the only patched-vs-live regression.
RELAY_OLD = '''check("healthz untouched by the relay", C.get("/healthz").status_code in (200, 503) and "relay" not in C.get("/healthz").text)'''
RELAY_NEW = '''_hz = C.get("/healthz")   # T1032 (2026-11-26): healthz now reports the relay on purpose (was: "relay" not in it)
check("healthz has the T1032 relay block", _hz.status_code in (200, 503) and {"db", "dir", "sweep", "push"} <= set(_hz.json().get("relay", {})))'''

EDITS = {
    "test_relay.py": [(RELAY_OLD, RELAY_NEW)],
    "sweep.py": [(SWEEP_OLD1, SWEEP_NEW1), (SWEEP_OLD2, SWEEP_NEW2)],
    "push.py": [(PUSH_OLD1, PUSH_NEW1), (PUSH_OLD2, PUSH_NEW2), (PUSH_OLD3, PUSH_NEW3)],
    "app.py": [(APP_OLD1, APP_NEW1), (APP_OLD2, APP_NEW2), (APP_OLD3, APP_NEW3), (APP_OLD4, APP_NEW4)],
}

for name, pairs in EDITS.items():
    f = W / name
    s = f.read_text()
    for old, new in pairs:
        if new in s:
            continue
        n = s.count(old)
        if n != 1:
            sys.exit(f"{name}: expected 1 match, found {n}: {old[:60]!r}")
        s = s.replace(old, new)
    f.write_text(s)
    print(f"patched {name}")
