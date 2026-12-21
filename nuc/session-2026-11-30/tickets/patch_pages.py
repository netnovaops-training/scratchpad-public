#!/usr/bin/env python3
"""patch_pages.py BLOCK - switch the /todo and /done pages to the ticket system (2026-12-01). Run on the NUC.

todo_api.py: the TODO-ALL.md data layer (from `TODO = Path(` up to the PAGE string) is replaced by BLOCK
(page_block.py), keeping MAX_BODY and TZ; the /next/ and /code/ routes accept ticket names (P1-SEC-slug).
done_page.py: closed tickets (tickets/closed/*.md, date = the Closed: history line) count as finished items, next
to the old TODO-DONE.md history. Refuses if an anchor is missing. Caller backs both files up first.
OUTCOME: see the session README, "Ticket system".
"""
import pathlib
import sys

SRC = pathlib.Path(__import__("os").environ.get("PATCH_SRC", str(pathlib.Path.home() / "learning-src")))
api = (SRC / "todo_api.py").read_text(encoding="utf-8")
block = pathlib.Path(sys.argv[1]).read_text(encoding="utf-8")
a = api.index('TODO = Path(os.environ.get("TODO_FILE"')
b = api.index('PAGE = r"""')
keep = 'MAX_BODY = 8 * 1024\nTZ = ZoneInfo(os.environ.get("TODO_TZ", "America/New_York"))\n\n'
api = api[:a] + keep + block + "\n\n" + api[b:]
for old, new in ((r'r"/next/T\d{4,}"', r'r"/next/P[0-3]-[A-Z]+-[a-z0-9-]+"'),
                 (r'r"/code/T\d{4,}"', r'r"/code/P[0-3]-[A-Z]+-[a-z0-9-]+"')):
    if api.count(old) != 1:
        sys.exit(f"route {old} not found once; nothing written")
    api = api.replace(old, new)
(SRC / "todo_api.py").write_text(api, encoding="utf-8")

dp = (SRC / "done_page.py").read_text(encoding="utf-8")
old = '    for it in _items(ALL, "TODO-ALL.md") + _items(DONE, "TODO-DONE.md"):\n'
if dp.count(old) != 1:
    sys.exit("done_page anchor not found; todo_api.py was written, done_page.py was not")
dp = dp.replace(old, '    for it in _tickets() + _items(ALL, "TODO-ALL.md") + _items(DONE, "TODO-DONE.md"):\n')
fn = '''

def _tickets() -> list:
    """2026-12-01 ticket system: every Verified ticket in ~/nuc-homelab/tickets/closed/ (date = its Closed: line)."""
    out = []
    for p in sorted((HOME / "tickets" / "closed").glob("P*.md")):
        text = p.read_text(encoding="utf-8")
        title = re.search(r"^- \\*\\*Title:\\*\\* (.*)$", text, re.M)
        closed = re.findall(r"^- Closed: \\((20\\d\\d-\\d\\d-\\d\\d)", text, re.M)
        out.append({"kind": "item", "id": p.stem, "tags": [p.stem[:2], p.stem.split("-")[1]],
                    "title": title.group(1) if title else p.stem, "date": closed[-1] if closed else "",
                    "src": "tickets/closed"})
    return out


def entries('''
dp = dp.replace("\n\ndef entries(", fn, 1)
(SRC / "done_page.py").write_text(dp, encoding="utf-8")
print("todo_api.py and done_page.py patched")
