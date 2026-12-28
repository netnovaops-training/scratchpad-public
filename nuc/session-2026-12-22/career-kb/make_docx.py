"""make_docx.py OUT.docx < pack.md (12-22): the same words as the PDF in a plain one-column Word file. No tables, text
boxes, headers or footers, so applicant systems read it top to bottom."""
import re, sys
from docx import Document
from docx.enum.text import WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
BLUE = RGBColor(0x1F, 0x3A, 0x5F); d = Document(); s = d.sections[0]; md = sys.stdin.buffer.read().decode("utf-8"); letter = "Dear " in md
s.page_width, s.page_height = Inches(8.5), Inches(11); s.left_margin = s.right_margin = Inches(1 if letter else .75)
s.top_margin = s.bottom_margin = Inches(.8 if letter else .5); W = s.page_width - s.left_margin - s.right_margin
def style(n, size, bold=False, color=None, before=0, after=0):
    x = d.styles[n]; x.font.name = "Times New Roman"; f = x.element.get_or_add_rPr().get_or_add_rFonts(); f.set(qn("w:eastAsia"), "Times New Roman")
    for a in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"): f.attrib.pop(qn(a), None)
    x.font.size = Pt(size); x.font.bold = bold; x.font.color.rgb = color or RGBColor(0, 0, 0)
    q = x.paragraph_format; q.space_before = Pt(before); q.space_after = Pt(after); q.line_spacing = 1.0
style("Normal", 11.5 if letter else 10.5, after=7 if letter else 1); style("Title", 24, True, BLUE); style("Heading 1", 12.5, True, BLUE, 7, 2)
style("Heading 2", 10.5, True, None, 4); style("List Bullet", 10.5)
def rule(p):
    pr = p._p.get_or_add_pPr(); b = OxmlElement("w:pBdr"); e = OxmlElement("w:bottom")
    for k, v in (("val", "single"), ("sz", "6"), ("space", "1"), ("color", "1F3A5F")): e.set(qn("w:" + k), v)
    b.append(e); pr.append(b)
def runs(p, t):
    for i, x in enumerate(re.split(r"\*\*(.+?)\*\*", t)):
        if x: p.add_run(x).bold = True if i % 2 else None
for x in d.styles["Title"].element.findall(".//" + qn("w:pBdr")): x.getparent().remove(x)
n = 0
for l in re.sub(r"\s*<!--.*?-->", "", md).splitlines():
    l = re.sub(r"(?<=\d) - (?=\d|[Pp]resent|[A-Z][a-z]{2} \d)", " \u2013 ", l.strip())
    if not l: continue
    n += 1
    if m := re.match(r"### (.+?)(?:, (.+?))? \(([^;)]+)(?:; (.+))?\)$", l):
        p = d.add_paragraph(style="Heading 2"); p.paragraph_format.tab_stops.add_tab_stop(W, WD_TAB_ALIGNMENT.RIGHT); p.add_run(m[1])
        if m[2]: p.add_run(", " + m[2]).bold = False
        p.add_run("\t" + m[3]).bold = False
        if m[4]: d.add_paragraph().add_run(m[4][0].upper() + m[4][1:]).italic = True
    elif l.startswith("## "): rule(d.add_paragraph(l[3:], style="Heading 1"))
    elif l.startswith("# "): d.add_paragraph(l[2:], style="Title")
    elif l.startswith("- "): runs(d.add_paragraph(style="List Bullet"), l[2:])
    elif l.startswith("Contact: "): p = d.add_paragraph(l); p.alignment = 1; p.paragraph_format.space_before = Pt(5)
    elif n == 2 and not letter: r = d.add_paragraph().add_run(l); r.bold = True; r.font.size = Pt(12.5); r.font.color.rgb = BLUE
    else:
        p = d.add_paragraph(); runs(p, l)
        if n == 2: rule(p)
c = d.core_properties; c.author = c.title = re.search(r"# (.+)", md)[1]; c.comments = ""; d.save(sys.argv[1])
