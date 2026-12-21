"""12-08 batch 4d (Jason: "What about the tickets going in and closed", then "Today only"): the /home Tickets card
shows "Today: N in, M closed" from the ticket files' History lines ("- Created: YYYY-MM-DD", "- Closed: (YYYY-MM-DD").
Cached 120 s (about 1200 small files). Run on the NUC; the anchor is checked once."""
from pathlib import Path

v2 = Path.home() / "learning-src/home_v2.py"
s = v2.read_text()
old = '''    if shelf and shelf.get("shared"):
        out["Reader"] = "Newest: " + shelf["shared"][0]["title"]
    return out
'''
new = '''    if shelf and shelf.get("shared"):
        out["Reader"] = "Newest: " + shelf["shared"][0]["title"]
    t = cached("tickets-today", 120, tickets_today)   # 12-08: Jason, "the tickets going in and closed", today only
    if t:
        out["Tickets"] = t
    return out


def tickets_today():
    """'Today: N in, M closed' from every ticket's History ("- Created: <day>", "- Closed: (<day> ..."), or None."""
    day = time.strftime("%Y-%m-%d")
    root = Path.home() / "nuc-homelab/tickets"
    made = shut = 0
    for f in list(root.glob("P*.md")) + list((root / "closed").glob("P*.md")):
        try:
            text = f.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        made += f"- Created: {day}" in text
        shut += f"- Closed: ({day}" in text or f"- Closed: {day}" in text
    return f"Today: {made} in, {shut} closed"
'''
assert s.count(old) == 1, s.count(old)
v2.write_text(s.replace(old, new))
print("tickets today wired")
