"""Part 6/8 (12-08): add an "Asked Hermes" card to closed_pdf.trophy_md (newest 3 answered asks) and keep raw
Ask:/Hermes: lines out of the PDF work log. Run on the NUC in ~/learning-src. PDF_VERSION is NOT bumped: tickets
without asks render the same, and a ticket that gets an ask already has a new fingerprint (its text changed), so
only those PDFs are re-made and re-filed to Paperless."""
from pathlib import Path

p = Path("closed_pdf.py")
s = p.read_text(encoding="utf-8")
old = """        out.append(":::")
    return out
SNAPDIR"""
new = """        out.append(":::")
    qa = [a for a in tl.asks(t) if a.get("answer")][-3:]   # 12-08 part 6/8: newest 3 answered asks, not raw lines
    if qa:
        out += ["", "::: {.card .plan}", "## Asked Hermes", "",
                "Questions Jason asked about this ticket and the house AI's answers (local AI, may be wrong).", ""]
        for a in qa:
            out.append(f"- **{one_line(a['q'], 400)}** {one_line(a['answer'], 900)}")
        out.append(":::")
    return out
SNAPDIR"""
assert s.count(old) == 1, "trophy_md end not found"
s = s.replace(old, new)
o2 = 'startswith(("Closed:", "Result:", "Judge:"))'
assert s.count(o2) == 1, "work log filter not found"
s = s.replace(o2, 'startswith(("Closed:", "Result:", "Judge:", "Ask:", "Hermes:"))')
p.write_bytes(s.encode("utf-8"))
print("patched")
