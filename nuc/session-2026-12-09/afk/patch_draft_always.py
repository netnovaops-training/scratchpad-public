# 12-09 Jason: "Use badges please": a declined or duplicate ticket gets a badge too. The model kept returning
# {"badges": []} for #929 (declined) and #480 (duplicate) even after the prompt asked for a 'left' badge, so an empty
# answer now becomes one 'left' badge built from the ticket's own Resolved note (first sentence) and its category.
# (Part 1, the prompt line, was applied with sed on the NUC: "Never an empty list: ...".)
import pathlib
p = pathlib.Path.home() / "nuc-homelab/bin/ticket_draft_badges.py"
s = p.read_text()

def sub(old, new):
    global s
    assert s.count(old) == 1, old[:60]
    s = s.replace(old, new)

sub('''def ai(t, key):''', '''KIND_OF = {"Security": "security", "Interface": "ux", "Backups": "data", "Docs": "ux"}   # else reliability


def fallback(t):
    """One 'left' badge for a ticket the model gave no badge (declined, duplicate): the first sentence of its Resolved
    note, kind from its category. [] when there is no Resolved note to say it with."""
    import ticket_resolved as tr
    f = t["fields"]
    fixed = re.sub(r"\\s+", " ", str((tr.get(f.get("ID", ""), t) or {}).get("fixed") or "")).strip()
    first = re.split(r"(?<=[.!?])\\s", fixed, maxsplit=1)[0]
    if len(first) < 12:
        return []
    if len(first) > 160:
        first = first[:157].rsplit(" ", 1)[0].rstrip(",;:") + "..."
    cat = (f.get("Priority / Category") or "").split("—")[-1].strip()
    return [("left", KIND_OF.get(cat, "reliability"), first)]


def ai(t, key):''')
sub('''    m = re.search(r"(?s)\\{.*\\}", out)
    return check(json.loads(m.group(0)) if m else {})''', '''    m = re.search(r"(?s)\\{.*\\}", out)
    j = json.loads(m.group(0)) if m else {}
    if isinstance(j, dict) and j.get("badges") == [] and fallback(t):   # 12-09: never no badge on a closed ticket
        return fallback(t)
    return check(j)''')
p.write_text(s)
print("patched")
