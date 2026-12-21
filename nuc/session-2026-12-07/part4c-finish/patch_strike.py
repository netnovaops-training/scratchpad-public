"""patch_strike.py - 2026-12-07 (Jason: "Work that is confirmed done strike through it so I know where I am in the list
including questions. If I have answered it, put my response into the ticket and cross it off and don't count it under
open"). Done/skipped parts and answered questions are struck through (memo + case Steps tab); the answer shows under
its question; saving an answer crosses it off at once and the open count drops. Answers were already written into the
ticket file (tickets_lib.answer, "    A: ..." under the Q line). Run in ~/learning-src."""
import pathlib


def sub(path, pairs):
    p = pathlib.Path(path)
    s = p.read_text("utf-8")
    for a, b in pairs:
        assert s.count(a) == 1, (path, a[:70])
        s = s.replace(a, b)
    p.write_text(s, "utf-8")


sub("memo_js.py", [
    ('const li=el("li","m-"+(x.mark==="x"?"done":',
     'const li=el("li","m-"+(x.mark==="x"||x.mark==="-"?"done":'),
    ('''  const qs=c.questions||[];if(qs.length){const open=qs.filter(q=>!q.a).length;
    m.append(el("h3",null,"Questions for you ("+open+" open of "+qs.length+")"));const ol=el("ol","mqs");
    qs.forEach((q,i)=>{const li=el("li");li.append(el("div",null,q.q));''',
     '''  const qs=c.questions||[];if(qs.length){const ans=qs.map(q=>!!q.a);const qh=el("h3");
    const count=()=>{const open=ans.filter(a=>!a).length;qh.textContent="Questions for you ("+open+" open of "+qs.length+")"};count();
    m.append(qh);const ol=el("ol","mqs");
    qs.forEach((q,i)=>{const li=el("li",q.a?"answered":null);li.append(el("div","qq",q.q));
      const yours=el("div","qa",q.a?"Your answer: "+q.a:"");yours.hidden=!q.a;li.append(yours);'''),
    ('st.textContent=x.ok?(ta.value.trim()?"Saved":"Cleared"):"Not saved ("+x.status+")"}',
     'st.textContent=x.ok?(ta.value.trim()?"Saved":"Cleared"):"Not saved ("+x.status+")";\n'
     '          if(x.ok){const v=ta.value.trim();ans[i]=!!v;li.classList.toggle("answered",!!v);yours.textContent=v?"Your answer: "+v:"";yours.hidden=!v;count()}}'),
    ('.m-done{color:var(--dim)}',
     '.m-done{color:var(--dim);text-decoration:line-through}\n'
     '.mqs li.answered .qq{text-decoration:line-through;color:var(--dim)}.qa{font-size:.88rem;margin-top:2px;color:var(--ink)}\n'
     'ol.steps li.done>div:not(.small){text-decoration:line-through;color:var(--dim)}'),
])

sub("case_page.py", [
    ('if(c.parts.length){const o=el("ol","steps");c.parts.forEach(p=>{const li=el("li");',
     'if(c.parts.length){const o=el("ol","steps");c.parts.forEach(p=>{const li=el("li",p.mark==="x"||p.mark==="-"?"done":null);'),
])
print("patched")
