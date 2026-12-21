#!/usr/bin/env python3
"""badge_score.py - the measured 0-100 score for a result badge, read when the badge is written (2026-12-08).

Jason 12-08: badges like trophies: 90-100 gold, 80-89 silver, 70-79 bronze, 50-69 plain yellow, under 50 red.
Score source (his choice "measured, else written"): a real measurement where one exists, frozen into the Result line
when the badge is written (`#speed:92m`, m = measured), else the score typed with the badge (`#data:85`), else none.
  speed     Lighthouse performance of the ticket's page (page_snap: at close for a closed ticket, else latest)
  ux        Lighthouse accessibility of the same page
  security  mean of the five security corners now (sec_findings: known vulns, code faults, secrets, page defenses,
            up to date; each 0-100, 100 = nothing found)
  others    none (reliability, money, data: no measurement exists)
Never raises: anything missing or broken -> None (the caller then uses the typed score or none).
    python3 badge_score.py NAME KIND     print the measured score (or "none")
"""
import re
import sys
import pathlib

H = pathlib.Path.home()
sys.path.insert(0, str(H / "nuc-homelab/bin"))
sys.path.insert(1, str(H / "learning-src"))
import tickets_lib as tl  # noqa: E402

TIERS = ((90, "gold"), (80, "silver"), (70, "bronze"), (50, "yellow"), (0, "red"))


def tier(score):
    """'gold' | 'silver' | 'bronze' | 'yellow' | 'red' for 0-100, None for no score."""
    return None if score is None else next(name for low, name in TIERS if score >= low)


def _closed_on(t):
    """'YYYY-MM-DD' of the Closed: history line, or None (same rule as beta_preview)."""
    for h in reversed(t["history"]):
        if h.startswith("Closed:"):
            m = re.search(r"\d{4}-\d{2}-\d{2}", h)
            return m.group(0) if m else None
    return None


def _lighthouse(t, field):
    """perf / a11y of the ticket's page: at close when closed (else the latest), None when no page or no data."""
    import page_snap
    key = page_snap.page_of(t)[0]
    if not key:
        return None
    s = page_snap.snap_for(t["fields"].get("ID", ""), key, None, _closed_on(t)) or {}
    for side in ("close", "open"):
        v = ((s.get(side) or {}).get("row") or {}).get(field)
        if isinstance(v, (int, float)):
            return round(v)
    return None


def _security(t):
    """Mean of the five security corners now (0-100), None when the ticket matched nothing."""
    import case_page
    import page_snap
    import sec_findings
    import ticket_brief
    tid = t["fields"].get("ID", "")
    c = case_page.case(int(tid)) if str(tid).isdigit() else {}   # case() wants an int: "1094" finds nothing
    c = c or {}
    # same inputs as the ticket page (beta_preview.ticket_json): the brief's keywords and the page pick the findings
    f = sec_findings.for_ticket(t, ticket_brief.get(str(tid), t), page_snap.page_of(t)[0], c.get("created"),
                                _closed_on(t), case=c) or {}
    if not f.get("total"):
        return None
    corners = [v for v in ((f.get("now") or {}).get("corners") or {}).values() if isinstance(v, (int, float))]
    return round(sum(corners) / len(corners)) if corners else None


def measured(t, kind):
    """The measured score for one badge kind of ticket t, or None (never raises)."""
    try:
        if kind == "speed":
            return _lighthouse(t, "perf")
        if kind == "ux":
            return _lighthouse(t, "a11y")
        if kind == "security":
            return _security(t)
    except Exception:  # noqa: BLE001  a missing snapshot / db must not block writing a badge
        return None
    return None


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__.strip().splitlines()[-1].strip())
    v = measured(tl.read(sys.argv[1]), sys.argv[2])
    print("none" if v is None else f"{v} ({tier(v)})")
