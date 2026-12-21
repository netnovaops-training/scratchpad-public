"""12-08: ticket_judge.py --one TICKET_NO N (judge one badge now and save it; started by the page's Re-judge POST),
and Prev lines kept out of the judge's prompt (a new score must not lean on the old one). closed_pdf's work log
also skips Prev lines. Run on the NUC: python3 patch_judge_one.py"""
from pathlib import Path

H = Path.home()


def sub(p, old, new):
    s = p.read_text(encoding="utf-8")
    assert s.count(old) == 1, (p.name, old[:70])
    p.write_text(s.replace(old, new, 1), encoding="utf-8")


J = H / "nuc-homelab/bin/ticket_judge.py"
sub(J, '''    hist = [h for h in t["history"] if not h.startswith(("Judge:", "Review"))]''',
    '''    hist = [h for h in t["history"] if not h.startswith(("Judge:", "Review", "Prev:"))]   # 12-08: no old scores''')
sub(J, '''def main(a):
    """--dry / --prompt NAME N, or --backfill [--max N]."""
''', '''def one(tid, n):
    """12-08 Re-judge button: judge badge n of ticket No. tid now (only if it has no score). One run per ticket at a
    time (lock /tmp/ticket-judge-<No.>.lock, non-blocking: a second click while one runs just returns). A failure
    is left to the 10-min job (the badge stays unscored; Restore still brings the old score back)."""
    import fcntl
    with open(f"/tmp/ticket-judge-{int(tid)}.lock", "a") as fh:
        try:
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            return 0
        t = tb.by_id().get(str(int(tid)))
        if not t:
            return 1
        rs = tl.results(t)
        if not 1 <= n <= len(rs) or rs[n - 1]["score"] is not None:
            return 0
        key = tb.gw_key()
        if not key:
            return 1
        try:
            sc, why, _ = ai(t, rs[n - 1], key)
            tl.set_judged(t["name"], n, sc, why)
            tb.log(f"#{tid} badge {n} re-judged: {sc}")
        except Exception as e:  # noqa: BLE001
            tb.log(f"#{tid} badge {n} re-judge failed: {type(e).__name__}: {str(e)[:150]}")
            return 1
    return 0


def main(a):
    """--dry / --prompt NAME N, --one TICKET_NO N, or --backfill [--max N]."""
    if len(a) == 3 and a[0] == "--one" and a[1].isdigit() and a[2].isdigit():
        return one(int(a[1]), int(a[2]))
''')

P = H / "learning-src/closed_pdf.py"
sub(P, '''startswith(("Closed:", "Result:", "Judge:", "Ask:", "Hermes:"))''',
    '''startswith(("Closed:", "Result:", "Judge:", "Ask:", "Hermes:", "Prev:"))''')
print("patched")
