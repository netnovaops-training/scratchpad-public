#!/usr/bin/env python3
"""ticket_retest.py - when a ticket closes, give its connected tickets a NEW security + speed test (2026-12-09).

Jason 2026-12-09: "Make the connected tickets when working on tickets undergo a new security and speed test when
closing old tickets". His answers (ticket P2-OPS-ticket-close-re-run-security-speed):
  connected = named in either ticket, or the same page (ticket_web.related reasons "named in the ticket" /
              "same page"); same container/file/domain alone does not count
  which     = open AND closed ones; a closed one that got worse gets a "check, maybe reopen" note (never auto-reopen)
  when      = the next 10-minute batch (cron), one at a time; `close` itself stays instant

    ticket_retest.py enqueue NAME   add a just-closed ticket to the queue (tickets_lib.finish_closing calls this path)
    ticket_retest.py run            cron */10: take the oldest queued close, re-test its connected tickets, note each
    ticket_retest.py show NAME      dry run: list the connected tickets that WOULD be re-tested, test nothing

Per connected ticket:
  speed     page_snap: ONE Lighthouse run per page per batch (a page shared by 5 tickets is measured once), saved as
            a "now" capture for each ticket, compared with that ticket's previous capture (perf score + LCP).
  security  ticket_code_scan.py --ticket ID (semgrep on the files it names; skips files already scanned today), then
            sec_findings.for_ticket(...)["now"]["open"] = open findings matched to the ticket, compared with the last
            retest of that ticket (~/ticket-stats/retest-state.json); first time = "first measure".
  note      one History line on the connected ticket: "Retest after <closed> closed: speed ..., security ...".
Limits: MAX_CONN connected tickets per close (strongest links first), one close per run, flock so runs never overlap.
Files: queue ~/ticket-stats/retest-queue.jsonl, state ~/ticket-stats/retest-state.json, log ~/ticket-stats/retest.log.
"""
import datetime as dt
import fcntl
import json
import pathlib
import subprocess
import sys

H = pathlib.Path.home()
sys.path.insert(0, str(H / "nuc-homelab/bin"))
sys.path.insert(0, str(H / "learning-src"))
import tickets_lib as tl  # noqa: E402

STATS = H / "ticket-stats"
QUEUE = STATS / "retest-queue.jsonl"
STATE = STATS / "retest-state.json"
LOG = STATS / "retest.log"
LOCK = pathlib.Path("/tmp/ticket_retest.lock")
MAX_CONN = 8
KEEP_WHY = ("named in the ticket", "same page")


def log(msg):
    STATS.mkdir(parents=True, exist_ok=True)
    with open(LOG, "a", encoding="utf-8") as fh:
        fh.write(f"[{dt.datetime.now():%F %T}] {msg}\n")


def enqueue(name):
    """Append one close to the queue (a ticket closed twice is queued twice; run() skips a repeat in one batch)."""
    STATS.mkdir(parents=True, exist_ok=True)
    with open(QUEUE, "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"name": name, "closed": dt.datetime.now().strftime("%F %H:%M")}) + "\n")


def connected(name):
    """[{name, id, closed, why}] the tickets Jason counts as connected, strongest first, at most MAX_CONN."""
    import ticket_web
    rows = ticket_web.related(tl.read(name), limit=40)
    keep = [r for r in rows if any(w.startswith(KEEP_WHY) for w in r["why"])]
    return keep[:MAX_CONN]


def _prev_capture(tid, before_stamp):
    """Newest capture row of a ticket taken before before_stamp (YYYYmmdd-HHMM), or None."""
    import page_snap
    rows = [(s, p) for _, s, p in page_snap.captures(tid) if s < before_stamp]
    return json.loads(rows[-1][1].read_text()) if rows else None


def speed(t, cache):
    """'perf A->B (better)' text for one ticket, or '' when its Address has no measured page."""
    import page_snap
    key, url = page_snap.page_of(t)
    if not url:
        return "", None
    tid = t["fields"]["ID"]
    if key not in cache:   # one Lighthouse run per page per batch
        try:
            cache[key] = page_snap.trim(page_snap.lighthouse(url))
        except Exception as e:  # noqa: BLE001  12-09 test: media.example.com answered 500 -> RuntimeError
            cache[key] = str(e)
    if isinstance(cache[key], str):   # the page did not load: say so, compare nothing, save nothing
        return f"speed test failed: {key} did not load ({cache[key][-80:]})", None
    row, img = cache[key]
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M")
    prev = _prev_capture(tid, stamp)
    new = page_snap.save(tid, "now", row, img, key)
    if new.get("error"):
        return f"speed test failed ({str(new['error'])[:60]})", None
    if not prev or prev.get("perf") is None:
        return f"speed perf {new['perf']} (first measure)", None
    d, way = page_snap.delta("perf", prev["perf"], new["perf"])
    worse = way == "down"
    word = {"up": "better", "down": "worse", "same": "same"}[way]
    return f"speed perf {prev['perf']} -> {new['perf']} ({word}), LCP {prev.get('lcp_ms')} -> {new.get('lcp_ms')} ms", worse


def security(t, state):
    """'security open findings A -> B' text for one ticket; also runs the ticket code scan first."""
    tid = t["fields"]["ID"]
    scan = subprocess.run(["/usr/bin/python3", str(H / "nuc-homelab/bin/ticket_code_scan.py"), "--ticket", tid],
                          capture_output=True, text=True, timeout=900)
    if scan.returncode != 0:
        log(f"  code scan #{tid} exit {scan.returncode}: {(scan.stderr or scan.stdout)[-200:]}")
    import page_snap
    import sec_findings
    page = page_snap.page_of(t)[0]
    now = sec_findings.for_ticket(t, None, page, None, None)["now"]["open"]
    prev = state.get(t["name"], {}).get("open")
    state.setdefault(t["name"], {})["open"] = now
    if prev is None:
        return f"security {now} open findings (first measure)", None
    word = "better" if now < prev else "worse" if now > prev else "same"
    return f"security open findings {prev} -> {now} ({word})", now > prev


def retest(closed_name):
    """Re-test every connected ticket of one closed ticket. Returns the number noted."""
    rows = connected(closed_name)
    log(f"{closed_name}: {len(rows)} connected: {', '.join(r['name'] for r in rows) or '-'}")
    state = json.loads(STATE.read_text()) if STATE.exists() else {}
    cache, n = {}, 0
    for r in rows:
        try:
            t = tl.read(r["name"])
            sp, sp_worse = speed(t, cache)
            se, se_worse = security(t, state)
            parts = [x for x in (sp, se) if x]
            why = "; ".join(r["why"][:2])
            line = f"Retest after {closed_name} closed ({why}): " + ", ".join(parts)
            if t["closed"] and (sp_worse or se_worse):
                line += ". WORSE since this ticket closed: check it, maybe reopen"
            tl.note(r["name"], line[:600])
            n += 1
            log(f"  {r['name']}: {', '.join(parts)}")
        except Exception as e:  # noqa: BLE001  one bad ticket must not stop the rest of the batch
            log(f"  {r['name']}: FAILED {type(e).__name__}: {str(e)[:160]}")
    STATE.write_text(json.dumps(state, indent=1))
    return n


def run():
    lock = open(LOCK, "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        return 0
    if not QUEUE.exists():
        return 0
    lines = [ln for ln in QUEUE.read_text(encoding="utf-8").splitlines() if ln.strip()]
    if not lines:
        return 0
    first = json.loads(lines[0])
    rest = [ln for ln in lines[1:] if json.loads(ln)["name"] != first["name"]]   # a repeat of the same close: once
    QUEUE.write_text("".join(ln + "\n" for ln in rest), encoding="utf-8")   # taken off before the slow part
    try:
        retest(first["name"])
    except tl.TicketError as e:
        log(f"{first['name']}: skipped: {e}")
    return 0


def main(a):
    if a[:1] == ["enqueue"] and len(a) == 2:
        enqueue(a[1]); return 0
    if a[:1] == ["run"]:
        return run()
    if a[:1] == ["show"] and len(a) == 2:
        for r in connected(a[1]):
            print(f"{r['name']}  ({'closed' if r['closed'] else 'open'})  {'; '.join(r['why'][:3])}")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
