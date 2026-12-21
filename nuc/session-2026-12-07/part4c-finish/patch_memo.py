"""patch_memo.py - 2026-12-07: human memo + linked tickets in the table popup and the case page. Run in ~/learning-src."""
import pathlib

def sub(path, pairs):
    p = pathlib.Path(path)
    s = p.read_text("utf-8")
    for a, b in pairs:
        assert s.count(a) == 1, (path, a[:60])
        s = s.replace(a, b)
    p.write_text(s, "utf-8")

sub("case_page.py", [
    ("def handle_get(path):",
     "try:   # 2026-12-07 memo + spider web (Jason: a human version of the ticket, linked to the others)\n"
     "    import ticket_web as tw\n    import memo_js\nexcept Exception:  # noqa: BLE001  the case page still works without them\n"
     "    tw = memo_js = None\n\n\ndef handle_get(path):"),
    ('    if path == "/case.js":\n        return 200, JS, "text/javascript"\n',
     '    if path == "/case.js":\n        return 200, JS, "text/javascript"\n'
     '    if path == "/memo.js" and memo_js:\n        return 200, memo_js.JS, "text/javascript"\n'
     '    if path == "/memo.css" and memo_js:\n        return 200, memo_js.CSS, "text/css"\n'),
    ('"sources": urls, "sources_used": used,',
     '"affects": tw.affects_of(name) if tw else None, "related": tw.related(t) if tw else [],\n'
     '        "prompt": tl.prompt(name),\n        "sources": urls, "sources_used": used,'),
    ('<script src="/tickets/work.js"></script><script src="/tickets/case.js"></script>',
     '<script src="/tickets/work.js"></script><script src="/tickets/memo.js"></script><script src="/tickets/case.js"></script>'),
    ('<title>Case</title>\n', '<title>Case</title>\n<link rel="stylesheet" href="/tickets/memo.css">\n'),
    # Overview = the memo (it carries Work so far, what it touches, progress, plan, linked tickets, Copy AI prompt)
    ('  if(c.work&&typeof workStrip==="function"){ov.append(',
     '  if(typeof ticketMemo==="function"){ov.append(ticketMemo(c,{raw:true}))}\n'
     '  else{if(c.work&&typeof workStrip==="function"){ov.append('),
    ('["Tags",c.tags.join(" ")],["Created",c.created],["Started",c.started||"not started"]]));',
     '["Tags",c.tags.join(" ")],["Created",c.created],["Started",c.started||"not started"]]))}'),
])

sub("progress_page.py", [
    ('<pre id="dbody"></pre></dialog>', '<div id="dbody"></div></dialog>'),
    ('<script src="/tickets/progress.js" defer></script>',
     '<link rel="stylesheet" href="/tickets/memo.css"><script src="/tickets/work.js" defer></script>'
     '<script src="/tickets/memo.js" defer></script><script src="/tickets/progress.js" defer></script>'),
    ('#dbody{white-space:pre-wrap;font:13px/1.5 ui-monospace,Consolas,monospace;padding:14px 16px;margin:0;overflow:auto;max-height:70vh}',
     '#dbody{padding:14px 16px;margin:0;overflow:auto;max-height:78vh}  /* 12-07: memo, WAS raw Markdown in a pre */'),
    ('''async function openT(r,btn){lastBtn=btn;$("dtitle").textContent=r.title;$("dbody").textContent="Loading\\u2026";$("dlg").showModal();
 try{const x=await fetch("/tickets/api/ticket/"+encodeURIComponent(r.name));$("dbody").textContent=x.ok?await x.text():"Could not load."}
 catch(e){$("dbody").textContent="Could not load."}}''',
     '''async function openT(r,btn){lastBtn=btn;$("dtitle").textContent=r.title;$("dbody").textContent="Loading\\u2026";$("dlg").showModal();
 // 12-07 (Jason): a human memo, not the AI Markdown. The Markdown is still there under "Show AI text".
 try{if(r.id&&typeof ticketMemo==="function"){const x=await fetch("/tickets/api/case/"+r.id);
    if(x.ok){$("dbody").replaceChildren(ticketMemo(await x.json(),{compact:true,raw:true}));return}}
   const x=await fetch("/tickets/api/ticket/"+encodeURIComponent(r.name));const pre=el("pre","mraw");pre.textContent=x.ok?await x.text():"Could not load.";$("dbody").replaceChildren(pre)}
 catch(e){$("dbody").textContent="Could not load."}}'''),
])
print("patched")
