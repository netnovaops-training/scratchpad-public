"""ed4b.py - part 4b on progress_page.py: stopwatch + growth per row, master sub-step counter in the header."""
p = 'progress_page.py'
s = open(p, encoding='utf-8').read()
R = [
    ('import tickets_v2 as tv  # noqa: E402\n',
     'import tickets_v2 as tv  # noqa: E402\nimport tickets_time as tt  # noqa: E402  (4b: stopwatch + growth)\n'),
    ('''def rows():
    """One dict per open ticket. Default order (security, then priority) is applied on the page."""
    out = []''',
     '''def master():
    """4b master sub-step counter: scope added after start, over open AND closed tickets (cached with the rows)."""
    return tt.master(tl.all_tickets(closed=True))


def rows():
    """One dict per open ticket. Default order (security, then priority) is applied on the page."""
    out = []'''),
    ('''                    "status": f.get("Status", ""), "effort": f.get("Effort / Need / Difficulty", "").split(" / ")[0]})''',
     '''                    "status": f.get("Status", ""), "effort": f.get("Effort / Need / Difficulty", "").split(" / ")[0],
                    "time": tt.timing(t), "grow": tt.growth(t)})'''),
    ('''        _CACHE["json"], _CACHE["key"] = json.dumps(rows(), ensure_ascii=False, separators=(",", ":")), k''',
     '''        _CACHE["json"], _CACHE["key"] = json.dumps({"rows": rows(), "master": master()}, ensure_ascii=False,
                                                   separators=(",", ":")), k'''),
    # CSS
    ('''.more{text-align:center;padding:12px}''',
     '''.more{text-align:center;padding:12px}
/* 4b stopwatch line under the progress bar: total, working, +added after start */
.sw{display:block;font-size:.74rem;color:var(--dim);font-variant-numeric:tabular-nums;margin-top:3px;white-space:nowrap;
overflow:hidden;text-overflow:ellipsis}
.sw b{color:var(--ink);font-weight:600}.sw .up{color:var(--yellow);font-weight:700}
.sw .live{display:inline-block;width:6px;height:6px;border-radius:50%;background:var(--green);margin-right:3px;vertical-align:middle}'''),
    ('''col.c-prog{width:9rem}''', '''col.c-prog{width:11rem}'''),
    # JS: data shape + KPI + row
    ('''fetch("/todo/api/progress").then(r=>r.json()).then(d=>{DATA=d;''',
     '''fetch("/todo/api/progress").then(r=>r.json()).then(j=>{const d=j.rows;DATA=d;'''),
    ('''[["open",d.length],["security 8+",hi],["unfinished",un],["parts done",pd+"/"+pt]]''',
     '''[["open",d.length],["security 8+",hi],["unfinished",un],["parts done",pd+"/"+pt],["sub-steps added",j.master]]'''),
    ('''const p=el("td","c-prg");p.append(bar(r.progress));''',
     '''const p=el("td","c-prg");p.append(bar(r.progress),stopwatch(r));'''),
    ('''function hay(r){''',
     '''// 4b: "8h 37m total · 2h 10m working · +8 added" (only once work started). Dot = clock running.
function fmt(m){if(m<60)return m+"m";const h=Math.floor(m/60),mm=m%60;if(h<24)return h+"h "+String(mm).padStart(2,"0")+"m";
 return Math.floor(h/24)+"d "+(h%24)+"h"}
function stopwatch(r){const s=el("span","sw");const tm=r.time;if(!tm||!tm.started){s.textContent="not started";return s}
 if(tm.running){const d=el("span","live");d.setAttribute("aria-hidden","true");s.append(d)}
 s.append(el("b",null,"\\u23F1\\uFE0E "+fmt(tm.work_min)),(" work \\u00B7 "+fmt(tm.total_min)+" total"));
 const g=r.grow;if(g&&g.total){s.append(" \\u00B7 ",el("span","up","+"+g.total))}
 const k=g?Object.entries(g).filter(([a,v])=>v&&a!=="total").map(([a,v])=>a+" "+v).join(", "):"";
 s.title="Started "+tm.started+(tm.running?" (running)":"")+". Working time pauses while Blocked or waiting."+(k?" Added after start: "+k:"");
 return s}
function hay(r){'''),
]
for a, b in R:
    n = s.count(a)
    assert n == 1, (n, a[:70])
    s = s.replace(a, b)
a, rest = s.split('JS = r"""', 1)
js, tail = rest.split('"""', 1)
js = ''.join(c if ord(c) < 128 else (chr(92) + 'u%04X' % ord(c)) for c in js)
s = a + 'JS = r"""' + js + '"""' + tail
open(p, 'w', encoding='utf-8', newline='\n').write(s)
open('p.js', 'w', encoding='utf-8').write(js)
open('h/todo/progress.js', 'w', encoding='utf-8').write(js)
open('h/todo/progress.html', 'w', encoding='utf-8').write(s.split('PAGE = r"""')[1].split('"""')[0])
print('ok')
