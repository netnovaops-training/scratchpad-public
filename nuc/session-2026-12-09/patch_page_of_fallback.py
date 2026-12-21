"""12-09 (Jason: "the speed results are not in PDFs"): tickets without an Address got no page, so no captures and no
speed table in their closed-ticket PDF. 16 of the last 40 closed tickets had no Address (e.g. #1201 tickets lean build,
#1178 kitchen Tandoor sign-in). page_snap.page_of now falls back to the Area field, then (Interface tickets only) to a
page named in the ticket's file name. closed_pdf.py says in the PDF when a ticket has no page to measure.

Run on the NUC: python3 patch_page_of_fallback.py   (backups: page_snap.py.bak-pageof-20261209, closed_pdf.py.bak-pageof-20261209)
"""
import shutil
from pathlib import Path

H = Path.home()


def patch(p, pairs):
    s = p.read_text()
    for a, b in pairs:
        assert s.count(a) == 1, (p.name, a[:60])
        s = s.replace(a, b)
    shutil.copy2(p, p.with_name(p.name + ".bak-pageof-20261209"))
    with open(p, "r+") as f:   # in place (same inode)
        f.seek(0)
        f.write(s)
        f.truncate()
    print("patched", p)


patch(H / "nuc-homelab/bin/page_snap.py", [(
'''def page_of(t):
    """(key, url) of the page a ticket's Address points at, or (None, None)."""
    key = tp.page_key(t["fields"].get("Address", ""))
    return key, PAGES.get(key)
''',
'''# 12-09 (Jason: "the speed results are not in PDFs"): 16 of the last 40 closed tickets had no Address, so no page,
# no captures, no speed table. Fallbacks: the Area field (some hold "example.com > todo (tickets)"), then, for
# Interface tickets only, a page word in the file name. Word -> page key; first match in name order wins.
NAME_PAGE = {"tickets": "todo", "ticket": "todo", "todo": "todo", "home": "home", "start": "home", "wall": "home",
             "signin": "signin", "sign": "signin", "passkey": "signin", "login": "signin", "abyss": "abyss",
             "novashare": "drop", "drop": "drop", "tandoor": "tandoor", "kitchen": "tandoor", "recipe": "tandoor",
             "homebox": "homebox", "jellyfin": "media", "media": "media", "msdee": "msdee", "mom": "mom",
             "studio": "studio", "dj": "dj", "cloud": "cloud"}


def page_of(t):
    """(key, url) of the page a ticket is about, or (None, None): its Address, else its Area, else (Interface
    tickets) a page word in its file name."""
    f = t["fields"]
    key = tp.page_key(f.get("Address", ""))
    if not key and not f.get("Address", "").strip():
        area = f.get("Area", "")
        key = tp.page_key(area) or ("todo" if area.strip() == "Tickets" else None)
        parts = (t.get("name") or "").lower().split("-")
        if not key and len(parts) > 2 and parts[1] == "ui":
            key = next((NAME_PAGE[w] for w in parts[2:] if w in NAME_PAGE), None)
    return key, PAGES.get(key)
''')])

patch(H / "learning-src/closed_pdf.py", [(
'''    if not caps and not pics:
        return [], {}
''',
'''    if not caps and not pics:
        # 12-09: say why there is no speed table instead of leaving it out silently.
        if not page_snap.page_of(page_snap.ticket(c["name"]))[1]:
            return ["", "::: ba", "## Before and after", "",
                    "[No speed test: this ticket is not about one web page (no page in its Address, Area or name).]{.sub}",
                    ":::"], {}
        return [], {}
''')])
