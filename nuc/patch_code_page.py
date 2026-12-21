"""One-time patch for the sandbox copy of todo_api.py (P2-DB-show-analysis-file-formatted-page-tables step 2)."""
import sys
from pathlib import Path

p = Path(sys.argv[1])
s = p.read_text(encoding="utf-8")

old_fn = '''def code_page(tid):
    """The ticket file itself, plus todo-code/<NAME>.md when there is one. Plain text."""
    try:
        md = tl.read(tid)["text"]
    except tl.TicketError:
        return 404, '{"error":"no such ticket"}', "application/json"
    f = CODE_DIR / (tid + ".md")
    if f.is_file():
        md += "\\n---\\n# Suggested code: todo-code/" + f.name + "\\n\\n" + f.read_text(encoding="utf-8", errors="replace")
    return 200, md, "text/plain"
'''
new_fn = '''CODE_CSP = "default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"

CODE_CSS = """:root{--ink:#1F2430;--soft:#5D6475;--line:#E3E6EC;--accent:#6A4FB0;--bg:#fff;--box:#F5F6F9}
@media (prefers-color-scheme:dark){:root{--ink:#E8EAF0;--soft:#A3A9B7;--line:#2C303A;--accent:#B49BE6;--bg:#16181D;--box:#1E2128}}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 system-ui,sans-serif}
main{max-width:860px;margin:0 auto;padding:16px 14px 60px}h1{font-size:21px;line-height:1.3;margin:4px 0 10px;overflow-wrap:anywhere}
h2{font-size:18px;color:var(--accent);margin:26px 0 6px}h3,h4,h5{font-size:16px;margin:18px 0 4px}
a{color:var(--accent)}p,li{overflow-wrap:anywhere}ul,ol{padding-left:22px}hr{border:0;border-top:1px solid var(--line);margin:22px 0}
blockquote{margin:8px 0;border-left:3px solid var(--accent);padding:2px 10px;color:var(--soft)}
code{font:13px/1.45 ui-monospace,Consolas,monospace;background:var(--box);border-radius:4px;padding:1px 4px}
pre{background:var(--box);border:1px solid var(--line);border-radius:8px;padding:10px;overflow-x:auto}pre code{background:none;padding:0}
pre.mermaid{font:13px/1.45 ui-monospace,Consolas,monospace;white-space:pre}
.tw{overflow-x:auto;margin:8px 0}table{border-collapse:collapse;font-size:14px;min-width:100%}
th,td{border:1px solid var(--line);padding:6px 8px;text-align:left;vertical-align:top}th{background:var(--box)}
.bar{font-size:14px;color:var(--soft);display:flex;gap:14px;flex-wrap:wrap}"""


def code_page(tid, raw=False):
    """The ticket file itself, plus todo-code/<NAME>.md when there is one.

    2026-12-11 (P2-DB-show-analysis-file-formatted-page-tables): WAS text/plain only, so tables, code and
    mermaid blocks showed as raw Markdown on a phone. Now a formatted HTML page by default (code_md.render
    escapes every input character first; tested 17/17 + 121 real todo-code files, 0 unexpected tags);
    ?raw=1 returns the old plain text (the old list's codeBox() asks for that). Returns (code, body, type)."""
    try:
        md = tl.read(tid)["text"]
    except tl.TicketError:
        return 404, '{"error":"no such ticket"}', "application/json"
    f = CODE_DIR / (tid + ".md")
    if f.is_file():
        md += "\\n---\\n# Suggested code: todo-code/" + f.name + "\\n\\n" + f.read_text(encoding="utf-8", errors="replace")
    if raw or code_md is None:
        return 200, md, "text/plain"
    from html import escape as e
    body = code_md.render(md)
    # The ticket file starts with "# NAME"; render() shifts it to <h2>, so the page <h1> is the name alone.
    return 200, ("<!doctype html><html lang=en><head><meta charset=utf-8>"
                 "<meta name=viewport content='width=device-width,initial-scale=1'>"
                 "<meta name=referrer content=no-referrer><title>" + e(tid) + "</title><style>" + CODE_CSS
                 + "</style></head><body><main><p class=bar><a href='./'>All suggested code</a>"
                 "<a href='?raw=1'>Plain text</a></p><h1>" + e(tid) + "</h1>" + body
                 + "</main></body></html>"), "text/html"
'''
assert s.count(old_fn) == 1, "code_page not found"
s = s.replace(old_fn, new_fn)

old_imp = "import tickets_lib as tl  # noqa: E402\n"
new_imp = old_imp + ("try:\n    import code_md            # 2026-12-11: formatted /code pages; broken = plain text as before\n"
                     "except Exception:\n    code_md = None\n")
assert s.count(old_imp) == 1
s = s.replace(old_imp, new_imp)

old_rt = "            self.send(*code_page(path[6:]))\n"
new_rt = ("            # 2026-12-11: HTML by default, ?raw=1 = the plain text as before (CODE_CSP: no script at all)\n"
          "            res = code_page(path[6:], raw=\"raw=1\" in (self.path.split(\"?\", 1)[1:] or [\"\"])[0].split(\"&\"))\n"
          "            self.send(*res, csp=CODE_CSP if res[2] == \"text/html\" else None)\n")
assert s.count(old_rt) == 1
s = s.replace(old_rt, new_rt)

old_js = 'fetch("code/"+id,{credentials:"same-origin"})'
assert s.count(old_js) == 1
s = s.replace(old_js, 'fetch("code/"+id+"?raw=1",{credentials:"same-origin"})')

p.write_text(s, encoding="utf-8")
print("patched")
