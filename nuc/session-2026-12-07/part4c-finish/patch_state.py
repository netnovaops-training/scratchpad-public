"""patch_state.py - 2026-12-07 (Jason: "I need to filter closed tickets too from open and pending tickets").
The table now carries closed tickets as well; a state switch picks Open (default) / Pending / Blocked / Closed / All.
The header counts stay open-only. Run in ~/learning-src."""
import pathlib


def sub(path, pairs):
    p = pathlib.Path(path)
    s = p.read_text("utf-8")
    for a, b in pairs:
        assert s.count(a) == 1, (path, a[:70])
        s = s.replace(a, b)
    p.write_text(s, "utf-8")


sub("progress_page.py", [
    ('    """One dict per open ticket. Default order (security, then priority) is applied on the page."""\n    out = []\n    for t in tl.all_tickets():',
     '    """One dict per ticket, open AND closed (12-07; WAS open only). Default order is applied on the page."""\n    out = []\n    for t in tl.all_tickets(closed=True):'),
    ('"budget": bud, "left": left, "block": block(left),',
     '"budget": bud, "left": left, "block": block(left), "closed": t["closed"],'),
    ('<div class="blocks" role="group" aria-label="Time blocks">',
     '<div class="blocks" role="group" aria-label="Ticket state">'
     '<button type="button" data-st="open" aria-pressed="true">Open</button>'
     '<button type="button" data-st="pending" aria-pressed="false">Pending</button>'
     '<button type="button" data-st="blocked" aria-pressed="false">Blocked</button>'
     '<button type="button" data-st="closed" aria-pressed="false">Closed</button>'
     '<button type="button" data-st="all" aria-pressed="false">All</button></div>\n'
     '<div class="blocks" role="group" aria-label="Time blocks">'),
    ('let DATA=[],SORT=', 'let STATE="open";   // 12-07: open (default) / pending / blocked / closed / all\nlet DATA=[],SORT='),
    ('function filt(){const q=$("q").value.trim().toLowerCase();if(!q)return DATA;',
     'function inState(r){return STATE==="all"?true:STATE==="closed"?r.closed:r.closed?false:STATE==="open"?true:'
     'STATE==="pending"?(r.tags.includes("#pending")||r.tags.includes("#unfinished")):r.tags.includes("#blocked")}\n'
     'function filt(){const q=$("q").value.trim().toLowerCase();const base=DATA.filter(inState);if(!q)return base;'),
    ('return DATA.filter(r=>ws.every(w=>w==="#questions"', 'return base.filter(r=>ws.every(w=>w==="#questions"'),
    ('$("shown").textContent=rows.length+" of "+DATA.length+" tickets"',
     '$("shown").textContent=rows.length+" of "+DATA.filter(inState).length+" "+(STATE==="all"?"":STATE+" ")+"tickets"'),
    ('document.querySelectorAll(".blocks button").forEach(b=>b.onclick=',
     'document.querySelectorAll(".blocks button[data-st]").forEach(b=>b.onclick=()=>{STATE=b.dataset.st;LIMIT=200;'
     'document.querySelectorAll(".blocks button[data-st]").forEach(x=>x.setAttribute("aria-pressed",String(x===b)));draw()});\n'
     'document.querySelectorAll(".blocks button[data-q]").forEach(b=>b.onclick='),
    ('document.querySelectorAll(".blocks button").forEach(b=>b.setAttribute("aria-pressed",String(q.includes(b.dataset.q))))',
     'document.querySelectorAll(".blocks button[data-q]").forEach(b=>b.setAttribute("aria-pressed",String(q.includes(b.dataset.q))))'),
    # header counts: open tickets only, as before
    ('fetch("/tickets/api/progress").then(r=>r.json()).then(j=>{const d=j.rows;',
     'fetch("/tickets/api/progress").then(r=>r.json()).then(j=>{const d=j.rows.filter(r=>!r.closed);'),
    ('DATA=d;numberDomains();', 'DATA=j.rows;numberDomains();'),
    # a closed row reads as closed
    ('  const tr=el("tr");const n=el("td","num",String(r.id||"\\u2014"));',
     '  const tr=el("tr",r.closed?"closed":null);const n=el("td","num",String(r.id||"\\u2014")+(r.closed?" \\u2713":""));'),
    ('.tl{font-size:.82rem;', 'tr.closed .t1{text-decoration:line-through;text-decoration-color:var(--dim)}tr.closed{opacity:.75}\n.tl{font-size:.82rem;'),
])
print("patched")
