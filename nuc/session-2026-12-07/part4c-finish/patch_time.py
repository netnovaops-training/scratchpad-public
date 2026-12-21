"""patch_time.py - 2026-12-07 (Jason): sort by time to complete, budget start-to-end shown, filter by time blocks
(quick / break / planned / project), answer questions ahead of time in the memo, one ticket system (old list retired).
Run in ~/learning-src."""
import pathlib


def sub(path, pairs):
    p = pathlib.Path(path)
    s = p.read_text("utf-8")
    for a, b in pairs:
        assert s.count(a) == 1, (path, a[:70])
        s = s.replace(a, b)
    p.write_text(s, "utf-8")


PY_HELPERS = '''

# 2026-12-07 (Jason: "sort by time to complete ... how long between the end and beginning is budgeted ... filter by
# time blocks quick, break, planned, project"). Budget = the parts' efforts added up (the ticket's Effort when it has no
# parts); left = the parts not finished or skipped. Blocks by time LEFT: quick <= 15m, break <= 30m, planned <= 2h,
# project > 2h. Effort values seen 12-07: 15m 30m 45m 1h 2h 3h 4h 12h and "?" (= unknown, no block).
EFF_RE = re.compile(r"(\\d+(?:\\.\\d+)?)\\s*([mh])")


def _mins(s):
    m = EFF_RE.search(s or "")
    return round(float(m.group(1)) * (60 if m.group(2) == "h" else 1)) if m else 0


def budget(t):
    """(budget_min, left_min) for one ticket; (0, 0) when no effort is written."""
    whole = _mins(t["fields"].get("Effort / Need / Difficulty", "").split(" / ")[0])
    plist = tv.parts(t)
    if not plist:
        return whole, (0 if t["closed"] else whole)
    total = sum(_mins(p["effort"]) for p in plist) or whole
    left = sum(_mins(p["effort"]) for p in plist if p["mark"] not in "x-")
    return total, left


def block(left):
    if not left:
        return ""
    return "quick" if left <= 15 else "break" if left <= 30 else "planned" if left <= 120 else "project"
'''

sub("progress_page.py", [
    ("import json\n", "import json\nimport re\n"),
    ('def rows():', PY_HELPERS.lstrip("\n") + "\n\ndef rows():"),
    ('        f, g = t["fields"], tv.tag_groups(t)\n',
     '        f, g = t["fields"], tv.tag_groups(t)\n        bud, left = budget(t)\n'),
    ('"time": tt.timing(t), "grow": tt.growth(t)})',
     '"time": tt.timing(t), "grow": tt.growth(t),\n'
     '                    "budget": bud, "left": left, "block": block(left),\n'
     '                    "qopen": sum(1 for q in t["questions"] if not q.get("a"))})'),
    # CSS: the Time column
    ('table{border-collapse:collapse;width:100%;min-width:1060px;table-layout:fixed}',
     'table{border-collapse:collapse;width:100%;min-width:1170px;table-layout:fixed}'),
    ('col.c-area{width:11rem}', 'col.c-time{width:7rem}col.c-area{width:11rem}'),
    ('.sw{display:block;', '.tl{font-size:.82rem;font-variant-numeric:tabular-nums}.tl small{display:block;color:var(--dim);font-size:.72rem}\n'
     '.tl .over{color:var(--red);font-weight:700}.blk{display:inline-block;border:1px solid var(--line);border-radius:999px;padding:0 7px;font-size:.72rem;margin-top:2px}\n'
     '.blocks{display:flex;flex-wrap:wrap;gap:6px;margin:0 2px 10px}.blocks button{font:inherit;font-size:.8rem;padding:4px 11px;border-radius:999px;'
     'border:1px solid var(--line);background:var(--card);color:var(--ink);cursor:pointer}.blocks button[aria-pressed=true]{background:var(--accent);color:var(--on);border-color:var(--accent)}\n'
     '.sw{display:block;'),
    ('"num sec pri . dom"', '"num sec pri tim dom"'),
    (' td.c-sec{grid-area:sec}td.c-pri{grid-area:pri}', ' td.c-sec{grid-area:sec}td.c-pri{grid-area:pri}td.c-time{grid-area:tim;justify-self:end}td.c-time small{display:none}'),
    # HTML
    ('<col class="c-prog"><col class="c-area">', '<col class="c-prog"><col class="c-time"><col class="c-area">'),
    (' <a href="/tickets/list">Old list</a>', ''),
    ('<option value="prog">Progress</option>', '<option value="prog">Progress</option><option value="time">Time left (shortest first)</option>'),
    ('<p class="hint" id="shown"',
     '<div class="blocks" role="group" aria-label="Time blocks">'
     '<button type="button" data-q="#quick" aria-pressed="false">Quick ≤ 15m</button>'
     '<button type="button" data-q="#break" aria-pressed="false">Break ≤ 30m</button>'
     '<button type="button" data-q="#planned" aria-pressed="false">Planned ≤ 2h</button>'
     '<button type="button" data-q="#project" aria-pressed="false">Project &gt; 2h</button>'
     '<button type="button" data-q="#questions" aria-pressed="false">Has questions</button></div>\n'
     '<p class="hint" id="shown"'),
    # JS: columns (speed is a sort key without its own column: its badge sits in the Priority cell; it was in the
    # header as a 9th cell over 8 columns, which shifted every header after Priority one place right)
    (' {k:"speed",label:"Speed",dflt:1,get:r=>r.speed==null?999:r.speed},',
     ' {k:"speed",label:"Speed",dflt:1,hidden:true,get:r=>r.speed==null?999:r.speed},'),
    (' {k:"prog",label:"Progress",dflt:-1,get:r=>r.progress.pct},',
     ' {k:"prog",label:"Progress",dflt:-1,get:r=>r.progress.pct},\n {k:"time",label:"Time left",dflt:1,get:r=>r.left||99999},'),
    ('function head(){const h=$("hdr");h.replaceChildren();COLS.forEach(c=>{',
     'const SHOWN=()=>COLS.filter(c=>!c.hidden);\nfunction head(){const h=$("hdr");h.replaceChildren();SHOWN().forEach(c=>{'),
    ('function focusHead(k){const i=COLS.findIndex(c=>c.k===k);',
     'function focusHead(k){const i=SHOWN().findIndex(c=>c.k===k);'),
    ('td.colSpan=COLS.length;', 'td.colSpan=SHOWN().length;'),
    ('if(k==="area")return r._dn',
     'if(k==="time")return r.block?BLK[r.block]:"No time written";if(k==="area")return r._dn'),
    ('return DATA.filter(r=>ws.every(w=>w.startsWith("#")?r.tags.includes(w)',
     'return DATA.filter(r=>ws.every(w=>w==="#questions"?r.qopen>0:(w.startsWith("#")&&BLK[w.slice(1)])?r.block===w.slice(1):w.startsWith("#")?r.tags.includes(w)'),
    ('  const p=el("td","c-prg");p.append(bar(r.progress),stopwatch(r));',
     '  const p=el("td","c-prg");p.append(bar(r.progress),stopwatch(r));const tm=timeCell(r);'),
    ('tr.append(n,a,b,t,p,ar,tg,m);', 'tr.append(n,a,b,t,p,tm,ar,tg,m);'),
    ('function setQ(q){$("q").value=q;',
     '''const BLK={quick:"Quick (15m or less)",break:"Break (30m or less)",planned:"Planned (2h or less)",project:"Project (over 2h)"};
// Time left, the budget start to end, and over-budget when the stopwatch's working time passed it.
function timeCell(r){const td=el("td","c-time tl");if(!r.budget){td.append(el("span",null,"\\u2014"));td.title="No effort written";return td}
 const w=r.time&&r.time.work_min||0,over=w>r.budget;td.append(el("b",over?"over":null,(r.left?fmt(r.left):"0m")+" left"));
 td.append(el("small",null,"budget "+fmt(r.budget)+(w?" \\u00B7 "+fmt(w)+" used":"")));
 if(r.block)td.append(el("span","blk",r.block));
 td.title="Budget start to end: "+fmt(r.budget)+" (all parts). Left: "+fmt(r.left)+"."+(w?" Worked so far: "+fmt(w)+(over?", over budget.":"."):" Not started.");return td}
function syncBlocks(){const q=$("q").value.toLowerCase().split(/\\s+/);document.querySelectorAll(".blocks button").forEach(b=>b.setAttribute("aria-pressed",String(q.includes(b.dataset.q))))}
function setQ(q){$("q").value=q;'''),
    ('$("more").onclick=()=>{LIMIT+=300;draw()};',
     '$("more").onclick=()=>{LIMIT+=300;draw()};\n'
     'document.querySelectorAll(".blocks button").forEach(b=>b.onclick=()=>{const on=b.getAttribute("aria-pressed")==="true";'
     'const rest=$("q").value.split(/\\s+/).filter(w=>w&&!/^#(quick|break|planned|project|questions)$/i.test(w));'
     'setQ((on?rest:[...rest,b.dataset.q]).join(" "));if(!on&&b.dataset.q!=="#questions"){SORT=[["time",1]];$("msort").value="time";draw()}});'),
    ('function draw(){head();', 'function draw(){head();syncBlocks();'),
])

sub("memo_js.py", [
    ('  // the web\n',
     '''  // questions: answer ahead of time (Jason 12-07: "respond ahead of time ... have the pre planned responses done")
  const qs=c.questions||[];if(qs.length){const open=qs.filter(q=>!q.a).length;
    m.append(el("h3",null,"Questions for you ("+open+" open of "+qs.length+")"));const ol=el("ol","mqs");
    qs.forEach((q,i)=>{const li=el("li");li.append(el("div",null,q.q));const ta=el("textarea","mans");ta.rows=2;ta.maxLength=1500;
      ta.value=q.a||"";ta.setAttribute("aria-label","Answer to question "+(i+1));const sv=el("button","mbtn ghost","Save answer");sv.type="button";
      const st=el("span","small",q.a?"Answered":"Not answered");
      sv.onclick=async()=>{sv.disabled=true;try{const x=await fetch("/tickets/api/answer",{method:"POST",headers:{"Content-Type":"application/json"},
          body:JSON.stringify({id:c.name,q:i,text:ta.value})});st.textContent=x.ok?(ta.value.trim()?"Saved":"Cleared"):"Not saved ("+x.status+")"}
        catch(e){st.textContent="Not saved (offline?)"}sv.disabled=false};
      const r2=el("div","mqrow");r2.append(sv,st);li.append(ta,r2);ol.append(li)});m.append(ol)}
  // the web
'''),
    ('.mact{', '.mqs{padding-left:1.4rem;margin:6px 0}.mqs li{margin:10px 0}.mans{width:100%;font:inherit;margin-top:4px;padding:6px 8px;'
     'border:1px solid var(--line);border-radius:8px;background:var(--bg);color:var(--ink)}.mqrow{display:flex;gap:10px;align-items:center;margin-top:4px}\n.mact{'),
])

sub("case_page.py", [
    # the memo carries the questions now (with answer boxes); the old read-only list only when memo.js is missing
    ('  if(c.questions.length){ov.append(el("h2",null,"Questions for Jason"));',
     '  if(typeof ticketMemo!=="function"&&c.questions.length){ov.append(el("h2",null,"Questions for Jason"));'),
])

sub("todo_api.py", [
    # one ticket system (Jason 12-07: "I am not going to need two ticket systems"): /list opens the table too.
    # The old list's code stays (PAGE) as a fallback when progress_page fails to import. WAS: /list = old list.
    ('if path in ("/", "/index.html") and progress_page:',
     'if path in ("/", "/index.html", "/list", "/list/") and progress_page:'),
])
print("patched")
