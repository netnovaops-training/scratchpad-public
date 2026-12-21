"""One-time patch, step 3 of P2-DB-show-analysis-file-formatted-page-tables (2026-12-11 autopilot).

Applies on top of patch_code_page.py (step 2) to the sandbox copy of todo_api.py: pages whose analysis file
holds a ```mermaid block get ONE extra <script>, the pinned cdnjs mermaid.min.js with SRI, and only those
pages get a CSP that allows that one script URL. Every other /tickets/code/ page keeps CODE_CSP (no script).

Usage: python3 patch_code_page_mermaid.py ~/sandbox/code-md/todo_api.py
"""
import sys
from pathlib import Path

p = Path(sys.argv[1])
s = p.read_text(encoding="utf-8")

# 1) constants next to CODE_CSP
old_csp = '''CODE_CSP = "default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
'''
new_csp = old_csp + '''
# Mermaid (2026-12-11, step 3): pinned cdnjs 12.4.1. SRI from the cdnjs API, re-checked by hashing the
# downloaded file on the NUC (openssl dgst -sha512 gave the same value). The file is 5.7 MB, so it is sent
# only on pages that hold a ```mermaid block (1 of 121 todo-code files on 12-11). grep of the file found no
# eval( / new Function, so no 'unsafe-eval'. Mermaid auto-runs on load (startOnLoad defaults to true) with
# securityLevel "strict" by default, so no inline config script is needed and script-src stays one URL.
MERMAID_JS = "https://cdnjs.cloudflare.com/ajax/libs/mermaid/12.4.1/mermaid.min.js"
MERMAID_SRI = "sha512-emFFPYePijlf582lkUxroFFhHkTnsz9HvemlDA4i1TS2G+LX12HVNMoCOnEP2x/Quu8rtcXXKNOnFLWoyI2Uyw=="
MERMAID_MARK = '<pre class="mermaid">'  # only code_md.render() can emit this: input quotes are escaped
CODE_CSP_MERMAID = CODE_CSP + "; script-src " + MERMAID_JS
'''
assert s.count(old_csp) == 1, "CODE_CSP not found"
s = s.replace(old_csp, new_csp)

# 2) dark mode: mermaid's default theme draws dark lines; give a drawn diagram a white card
old_css = "pre.mermaid{font:13px/1.45 ui-monospace,Consolas,monospace;white-space:pre}\n"
new_css = old_css + "pre.mermaid[data-processed]{background:#fff;white-space:normal;text-align:center}\n"
assert s.count(old_css) == 1, "mermaid css not found"
s = s.replace(old_css, new_css)

# 3) the script tag, only when a diagram is on the page
old_end = '''                 "<a href='?raw=1'>Plain text</a></p><h1>" + e(tid) + "</h1>" + body
                 + "</main></body></html>"), "text/html"
'''
new_end = '''                 "<a href='?raw=1'>Plain text</a></p><h1>" + e(tid) + "</h1>" + body
                 + "</main>" + (('<script src="' + MERMAID_JS + '" integrity="' + MERMAID_SRI
                                 + '" crossorigin="anonymous" referrerpolicy="no-referrer"></script>')
                                if MERMAID_MARK in body else "")
                 + "</body></html>"), "text/html"
'''
assert s.count(old_end) == 1, "code_page end not found"
s = s.replace(old_end, new_end)

# 4) the route picks the CSP that matches the page
old_rt = '            self.send(*res, csp=CODE_CSP if res[2] == "text/html" else None)\n'
new_rt = ('            self.send(*res, csp=None if res[2] != "text/html" else\n'
          '                      CODE_CSP_MERMAID if MERMAID_MARK in res[1] else CODE_CSP)\n')
assert s.count(old_rt) == 1, "route not found"
s = s.replace(old_rt, new_rt)

p.write_text(s, encoding="utf-8")
print("patched (mermaid)")
