"""patch_resume.py (2026-12-03): fixes from the action test.
1. "big"/"glance" CSS had doubled braces inside an f-string expression (literal "{{" = ignored CSS): single braces.
2. Tailored resume: it is handed to an employer, so no band, callout, pay "Total" or to-do on it; those go on a
   second page "Notes for you (don't hand this in)". Prompt also forbids job types she has not done
   (test said "front desk operations" for a cashier/receptionist)."""
from pathlib import Path
D = Path(__file__).resolve().parent.parent
p = D / "skills.py"; s = p.read_text(encoding="utf-8")
def rep(a, b):
    global s
    assert s.count(a) == 1, a[:70]; s = s.replace(a, b)
rep("{'body{{font-size:17pt}} h1{{font-size:28pt}} .facts td,.facts th,.todo li,.grid td{{font-size:16pt}} .box h2{{font-size:17pt}}' if big else ''}",
    "{'body{font-size:17pt} h1{font-size:28pt} .facts td,.facts th,.todo li,.grid td{font-size:16pt} .box h2{font-size:17pt}' if big else ''}")
rep("{'body{{font-size:10.5pt;line-height:1.3}} h1{{font-size:17pt;margin-top:8px}} .box{{margin:6px 18px}} .facts td,.facts th{{padding:4px 8px}}' if glance else ''}",
    "{'body{font-size:10.5pt;line-height:1.3} h1{font-size:17pt;margin-top:8px} .box{margin:6px 18px} .facts td,.facts th{padding:4px 8px}' if glance else ''}")
rep("""    big, glance = action == "big", action == "glance"
    parts = [f'<div class="band">{e(LABEL[d["kind"]])}</div>' if LABEL[d["kind"]] else "",""",
    """    big, glance, resume = action == "big", action == "glance", action == "tailor"
    notes = []   # resume only: things for her, printed on a separate page, never on the resume itself
    if resume:
        notes = ([d["callout"]] if d["callout"] else []) + d["todo"]
        d = {**d, "callout": "", "todo": [], "total": "", "table": None,
             "facts": [(k, v) for k, v in d["facts"] if not re.search(r"deadline|apply|pay|salary|wage", k, re.I)]}
    parts = [f'<div class="band">{e(LABEL[d["kind"]])}</div>' if LABEL[d["kind"]] and not resume else "",""")
rep("""            f'<div class="page">{"".join(parts)}</div><div class="foot">{e(note)} '
            f'{time.strftime("%b %d, %Y")}</div></body></html>').encode()""",
    """            f'<div class="page">{"".join(parts)}</div>'
            + ("" if resume else f'<div class="foot">{e(note)} {time.strftime("%b %d, %Y")}</div>')
            + (f'<div class="page" style="break-before:page;margin-top:0"><div class="band">NOTES FOR YOU (DON\'T '
               f'HAND THIS PAGE IN)</div><div class="box todo"><ul>'
               + "".join(f"<li>&#9744; {e(x)}</li>" for x in notes) + "</ul></div></div>" if notes else "")
            + '</body></html>').encode()""")
rep("""her resume; reword and reorder, never add anything she has not done. \"""",
    """her resume; reword and reorder, never add anything she has not done. The summary may only name job types \"
                                         "and skills her resume shows (a cashier is not 'front desk'). \"""")
p.write_text(s, encoding="utf-8", newline="\n")
print("patched")
