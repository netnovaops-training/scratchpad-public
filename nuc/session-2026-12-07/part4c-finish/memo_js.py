"""memo_js.py - /tickets/memo.js: one ticket as a human memo (2026-12-07), used by the table's popup and the case page.

Jason 12-07, on the popup that showed the raw Markdown: "This is meant for AI to use. I need a human version for me to
review ... formatted like a nice office memo or actual ticket", with what it affects (domain, page, container, code,
dependency), how far along it is, and the other tickets it is linked to ("like a spider web ... find other issues
buried in the pile"). The AI text is still one press away: "Copy AI prompt" (the old list's button Jason likes) and
"Show AI text" (the Markdown).

memo(c, opts) -> a DOM node, from /tickets/api/case/<id> JSON (case_page.case: fields, progress, parts, affects,
related, prompt, work). Text only via textContent: ticket text is never parsed as HTML. opts.compact = popup size.
"""
JS = r"""
"use strict";
(function(){
function el(tag,cls,text){const e=document.createElement(tag);if(cls)e.className=cls;if(text!=null)e.textContent=text;return e}
function row(dl,k,v){if(!v)return;dl.append(el("dt",null,k),el("dd",null,v))}
function chips(label,list,cls){if(!list||!list.length)return null;const d=el("div","mrow");d.append(el("span","mlab",label));
  list.forEach(x=>d.append(el("span","mchip "+(cls||""),x)));return d}
function copy(text,btn){const ok=()=>{const o=btn.textContent;btn.textContent="Copied";setTimeout(()=>btn.textContent=o,1500)};
  if(navigator.clipboard&&navigator.clipboard.writeText)navigator.clipboard.writeText(text).then(ok).catch(()=>window.prompt("Copy this:",text));
  else window.prompt("Copy this:",text)}
function memo(c,opts){opts=opts||{};const f=c.fields||{};const m=el("article","memo");
  // letterhead
  const h=el("header","mhead");h.append(el("div","mkind",(c.closed?"CLOSED TICKET":"TICKET")+" #"+c.id));
  const dl=el("dl","mto");row(dl,"To","Jason");if(!opts.compact)row(dl,"Re",c.title);   // the popup already shows the title on top
  row(dl,"Status",f["Status"]+(c.closed?" (closed)":""));
  row(dl,"Priority",f["Priority / Category"]);row(dl,"Size",f["Effort / Need / Difficulty"]);
  row(dl,"Opened",c.created);row(dl,"Started",c.started||"not started");h.append(dl);m.append(h);
  // what is wrong
  m.append(el("h3",null,"What is wrong"));m.append(el("p",null,f["Issue"]&&f["Issue"]!=="Not recorded"?f["Issue"]:c.title));
  if(f["Reproduction Steps"]&&f["Reproduction Steps"]!=="Not recorded")m.append(el("p","small","How to see it: "+f["Reproduction Steps"]));
  // where it hits
  const a=c.affects||{};const hits=[chips("Domain",a.domain?[a.domain]:[],"d"),chips("Page",a.page?[a.page]:[],"p"),
    chips("Container",a.containers,"c"),chips("Code",a.files,"f"),chips("Dependency",a.deps,"x"),
    chips("Machine",f["Target Device / Env"]?[f["Target Device / Env"]]:[],"")].filter(Boolean);
  m.append(el("h3",null,"What it touches"));
  if(hits.length)hits.forEach(x=>m.append(x));else m.append(el("p","small","Nothing named in the ticket yet."));
  // how far along
  const p=c.progress||{done:0,total:1,pct:0};m.append(el("h3",null,"How far along: "+p.done+" of "+p.total+" parts ("+p.pct+"%)"));
  const bar=el("div","mbar");const fill=el("span","mfill "+(p.color||""));fill.style.width=p.pct+"%";bar.append(fill);m.append(bar);
  if(c.parts&&c.parts.length){const ol=el("ol","mparts");c.parts.forEach(x=>{const word={" ":"to do","~":"working","x":"done","-":"skipped","!":"problem"}[x.mark]||x.mark;
      const li=el("li","m-"+(x.mark==="x"?"done":x.mark==="!"?"err":x.mark==="~"?"wip":"todo"));li.append(el("b",null,word+": "),x.text);ol.append(li)});m.append(ol)}
  if(c.work&&typeof workStrip==="function"){m.append(el("h3",null,"Work so far"),workStrip(c.work))}
  // the plan
  const pl=el("dl","mplan");row(pl,"Done when",f["Acceptance Criteria"]);row(pl,"Plan",f["Plan"]);row(pl,"Checked by",f["Verification Gate"]);
  if(pl.childNodes.length){m.append(el("h3",null,"Plan"),pl)}
  // questions: answer ahead of time (Jason 12-07: "respond ahead of time ... have the pre planned responses done")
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
  const r=c.related||[];m.append(el("h3",null,"Linked tickets ("+r.length+")"));
  if(r.length){const u=el("ul","mweb");r.forEach(x=>{const li=el("li",x.closed?"closed":"");const l=el("a",null,"#"+x.id+" "+x.title);
      l.href="/tickets/t/"+x.id;li.append(l,el("div","small",(x.closed?"closed · ":(x.status?x.status+" · ":""))+x.why.join(" · ")));u.append(li)});m.append(u)}
  else m.append(el("p","small","No other ticket shares a container, file, page or dependency with this one."));
  // actions
  const act=el("div","mact");
  if(c.prompt){const b=el("button","mbtn","Copy AI prompt");b.type="button";b.onclick=()=>copy(c.prompt,b);act.append(b)}
  if(opts.compact){const o=el("a","mbtn ghost","Open full ticket");o.href="/tickets/t/"+c.id;act.append(o)}
  if(opts.raw){const b=el("button","mbtn ghost","Show AI text");b.type="button";const pre=el("pre","mraw");pre.hidden=true;
    b.onclick=async()=>{if(pre.hidden&&!pre.textContent){try{const x=await fetch("/tickets/api/ticket/"+encodeURIComponent(c.name));pre.textContent=x.ok?await x.text():"Could not load."}catch(e){pre.textContent="Could not load."}}
      pre.hidden=!pre.hidden;b.textContent=pre.hidden?"Show AI text":"Hide AI text"};act.append(b);m.append(act,pre)}
  else m.append(act);
  return m}
window.ticketMemo=memo;
})();
"""

CSS = """
.memo{font:15px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
.memo h3{font-size:.82rem;letter-spacing:.06em;text-transform:uppercase;color:var(--dim);margin:18px 0 6px;border-top:1px solid var(--line);padding-top:12px}
.mhead .mkind{font-weight:700;letter-spacing:.12em;font-size:.8rem;color:var(--accent)}
.memo dl{display:grid;grid-template-columns:7.5rem 1fr;gap:2px 12px;margin:6px 0}
.memo dt{color:var(--dim)}.memo dd{margin:0;overflow-wrap:anywhere}
.mrow{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin:4px 0}
.mlab{color:var(--dim);font-size:.82rem;min-width:6.5rem}
.mchip{border:1px solid var(--line);border-radius:999px;padding:1px 9px;font-size:.82rem;overflow-wrap:anywhere;max-width:100%}
.mchip.c{border-color:#2e7d6b}.mchip.f{font-family:ui-monospace,Consolas,monospace}.mchip.x{border-color:#b71c1c}
.mbar{height:8px;border-radius:99px;background:var(--line);overflow:hidden}.mfill{display:block;height:100%;background:#e53935}
.mfill.yellow{background:#f9a825}.mfill.green{background:#43a047}
.mparts{margin:8px 0;padding-left:1.4rem}.mparts li{margin:3px 0}.m-done{color:var(--dim)}.m-err b{color:#e53935}.m-wip b{color:#f9a825}
.mweb{list-style:none;padding:0;margin:0}.mweb li{padding:6px 0;border-bottom:1px solid var(--line)}.mweb li.closed a{opacity:.7}
.mqs{padding-left:1.4rem;margin:6px 0}.mqs li{margin:10px 0}.mans{width:100%;font:inherit;margin-top:4px;padding:6px 8px;border:1px solid var(--line);border-radius:8px;background:var(--bg);color:var(--ink)}.mqrow{display:flex;gap:10px;align-items:center;margin-top:4px}
.mact{display:flex;flex-wrap:wrap;gap:8px;margin-top:16px}
.mbtn{font:inherit;padding:7px 14px;border-radius:10px;border:1px solid var(--accent);background:var(--accent);color:#fff;cursor:pointer;text-decoration:none}
.mbtn.ghost{background:transparent;color:var(--accent)}
.mraw{white-space:pre-wrap;font:12px/1.5 ui-monospace,Consolas,monospace;border:1px solid var(--line);border-radius:10px;padding:10px;margin-top:10px}
@media (max-width:560px){.memo dl{grid-template-columns:5.2rem 1fr;gap:2px 8px}.mlab{min-width:100%}}  /* 12-07: one column made the header a full phone screen */
"""
