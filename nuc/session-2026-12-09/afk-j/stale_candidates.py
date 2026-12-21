"""Ticket 1215 (stale sweep), afk run j 2026-12-09: list open tickets with evidence they may be stale.

Read-only. Runs on the NUC. Writes a TSV to stdout, one row per open ticket that has at least one signal:
  dupclosed  title words overlap a CLOSED ticket's title (Jaccard >= 0.6), with that ticket's name
  dupopen    title words overlap another OPEN ticket's title (Jaccard >= 0.75)
  donelog    the ticket name appears in DONE-LOG.md
  histdone   a history/review line after creation says fixed/done/live/resolved (not "not fixed")
  deadname   text mentions zapto or duckdns (names gone since 2026-11/12)
  idle       days since the newest dated history line
Signals are leads, not proof: every close still needs a reason checked by hand.
"""
import re
import sys
import datetime as dt

sys.path.insert(0, "/home/user/nuc-homelab/bin")
import tickets_lib as L

STOP = set("the a an and or to of for in on is it at by with from as be this that not no its into after".split())
WORD = re.compile(r"[a-z0-9]+")
DONE = re.compile(r"\b(fixed|done|resolved|works now|now works|is live|now live|shipped|deployed|closed by)\b", re.I)
NEG = re.compile(r"\b(not|never|still not|isn't|wasn't)\s+(fixed|done|live|resolved)\b", re.I)
STAMP = re.compile(r"\((\d{4}-\d{2}-\d{2}) \d{2}:\d{2}\)")
TODAY = dt.date(2026, 12, 9)


def words(t):
    return {w for w in WORD.findall(t.lower()) if w not in STOP and len(w) > 2}


def jac(a, b):
    return len(a & b) / len(a | b) if a and b else 0.0


every = L.all_tickets(closed=True)
open_t = [t for t in every if not t["closed"]]
closed_t = [t for t in every if t["closed"]]
done_log = (L.REPO / "DONE-LOG.md").read_text(encoding="utf-8")
cw = [(t["name"], words(t["fields"].get("Title", ""))) for t in closed_t]
ow = [(t["name"], words(t["fields"].get("Title", ""))) for t in open_t]

print("name\tid\tstatus\tidle\tsignals\ttitle")
for t in open_t:
    f, sig = t["fields"], []
    tw = words(f.get("Title", ""))
    best = max(((jac(tw, w), n) for n, w in cw), default=(0, ""))
    if best[0] >= 0.6:
        sig.append(f"dupclosed:{best[1]}:{best[0]:.2f}")
    bo = max(((jac(tw, w), n) for n, w in ow if n != t["name"]), default=(0, ""))
    if bo[0] >= 0.75:
        sig.append(f"dupopen:{bo[1]}:{bo[0]:.2f}")
    if t["name"] in done_log:
        sig.append("donelog")
    later = [h for h in t["history"] if not h.startswith("Created")]
    if any(DONE.search(h) and not NEG.search(h) for h in later):
        sig.append("histdone")
    if re.search(r"zapto|duckdns", t["text"], re.I):
        sig.append("deadname")
    dates = [dt.date.fromisoformat(m) for h in t["history"] for m in STAMP.findall(h)]
    created = re.search(r"Created: (\d{4}-\d{2}-\d{2})", "\n".join(t["history"]))
    if created:
        dates.append(dt.date.fromisoformat(created.group(1)))
    idle = (TODAY - max(dates)).days if dates else -1
    if sig:
        print("\t".join([t["name"], f.get("ID", ""), f.get("Status", ""), str(idle), ",".join(sig),
                         f.get("Title", "")[:110]]))
