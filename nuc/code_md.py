"""code_md.py: Markdown -> safe HTML for the ticket analysis pages (/tickets/code/<NAME>).

Ticket P2-DB-show-analysis-file-formatted-page-tables (2026-12-11, autopilot, step 1 of the plan).
WAS: todo_api.code_page() sent the ticket file + todo-code/<NAME>.md as text/plain, so tables, code
blocks and mermaid flowcharts (todo-code/TEMPLATE.md) showed as raw Markdown on a phone.

Rules this module keeps (checked by test_code_md.py):
- Every piece of input text is HTML-escaped BEFORE any tag is added; the only tags in the output are
  the fixed ones written here. A "<script>" in a ticket comes out as "&lt;script&gt;".
- Links become <a> only for https:// URLs (no javascript:, data:, or http:).
- ```mermaid blocks become <pre class="mermaid"> with escaped text; mermaid.js reads textContent, so the
  escaping does not change the diagram. Whether mermaid.js is loaded is the page's choice (step 3),
  without it the block still reads as plain text.
- No third-party Markdown library: python3-markdown is not installed on the NUC (checked 2026-12-11,
  ModuleNotFoundError), and the existing md_html() copies in cards.py / explained.py have no tables or
  code fences, so this is a small standalone renderer instead of a pip install.
"""
import html
import re

_SEP = re.compile(r"^\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?$")   # | --- | :---: | table separator row
_LINK = re.compile(r"\[([^\]]+)\]\((https://[^)\s]+)\)")


def _inline(s: str) -> str:
    """Escape one line of text, then add inline code, bold and https links.

    Inline code is cut out first so ** or [ ] inside backticks stay literal."""
    parts = re.split(r"(`[^`]+`)", s)
    out = []
    for p in parts:
        if len(p) > 1 and p.startswith("`") and p.endswith("`"):
            out.append("<code>" + html.escape(p[1:-1]) + "</code>")
            continue
        t = html.escape(p, quote=True)
        # escape() already turned the URL's & into &amp;, which is correct inside href too.
        t = _LINK.sub(lambda m: '<a href="' + m.group(2) + '" rel="noopener noreferrer">' + m.group(1) + "</a>", t)
        t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
        out.append(t)
    return "".join(out)


def _cells(row: str) -> list:
    """Split a Markdown table row into cell texts (outer pipes optional)."""
    row = row.strip()
    if row.startswith("|"):
        row = row[1:]
    if row.endswith("|"):
        row = row[:-1]
    return [c.strip() for c in row.split("|")]


def render(md: str) -> str:
    """Turn Markdown text into an HTML fragment (no <html>/<body>), escaping all input.

    Handles: # headings, - / * / 1. lists (with [ ] / [x] boxes), > quotes, --- rules,
    ``` fenced code (``` mermaid -> <pre class="mermaid">), | tables |, paragraphs."""
    lines = md.replace("\r\n", "\n").split("\n")
    out, para, lst = [], [], None
    i = 0

    def flush_para():
        if para:
            out.append("<p>" + _inline(" ".join(para)) + "</p>")
            para.clear()

    def close_list():
        nonlocal lst
        if lst:
            out.append("</" + lst + ">")
            lst = None

    while i < len(lines):
        raw = lines[i]
        s = raw.strip()
        fence = re.match(r"^(`{3,}|~{3,})\s*([\w-]*)", s)
        if fence:
            flush_para()
            close_list()
            mark, lang = fence.group(1), fence.group(2).lower()
            body = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith(mark):
                body.append(lines[i])
                i += 1
            i += 1                                      # skip the closing fence (or run off the end: unclosed = rest)
            text = html.escape("\n".join(body))
            if lang == "mermaid":
                out.append('<pre class="mermaid">' + text + "</pre>")
            else:
                cls = ' class="lang-' + lang + '"' if lang else ""
                out.append("<pre><code" + cls + ">" + text + "</code></pre>")
            continue
        # The separator must hold a pipe: a bare "---" under a table row is a rule, not a table (_SEP alone
        # matches "---" since 1-dash cells like ":-:" were allowed; the first 3-dash version failed the test).
        nxt = lines[i + 1].strip() if i + 1 < len(lines) else ""
        if s.startswith("|") and "|" in nxt and _SEP.match(nxt):
            flush_para()
            close_list()
            head = _cells(s)
            rows = []
            i += 2
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append(_cells(lines[i]))
                i += 1
            t = ['<div class="tw"><table><thead><tr>' + "".join("<th>" + _inline(c) + "</th>" for c in head)
                 + "</tr></thead><tbody>"]
            for r in rows:
                t.append("<tr>" + "".join("<td>" + _inline(c) + "</td>" for c in r) + "</tr>")
            out.append("".join(t) + "</tbody></table></div>")
            continue
        m_ul = re.match(r"^\s*[-*]\s+(.*)", raw)
        m_ol = re.match(r"^\s*\d+[.)]\s+(.*)", raw)
        if not s:
            flush_para()
            close_list()
        elif s.startswith("#"):
            flush_para()
            close_list()
            lvl = min(len(s) - len(s.lstrip("#")), 4)
            lvl = max(lvl, 1)
            out.append("<h%d>%s</h%d>" % (lvl + 1, _inline(s.lstrip("#").strip()), lvl + 1))  # h1 is the page title
        elif re.fullmatch(r"(-{3,}|\*{3,}|_{3,})", s):
            flush_para()
            close_list()
            out.append("<hr>")
        elif s.startswith(">"):
            flush_para()
            close_list()
            out.append("<blockquote>" + _inline(s.lstrip(">").strip()) + "</blockquote>")
        elif m_ul or m_ol:
            flush_para()
            tag = "ul" if m_ul else "ol"
            if lst != tag:
                close_list()
                out.append("<" + tag + ">")
                lst = tag
            item = (m_ul or m_ol).group(1)
            box = re.match(r"^\[([ xX])\]\s+(.*)", item)
            if box:
                mark = "&#9745; " if box.group(1).lower() == "x" else "&#9744; "
                out.append("<li>" + mark + _inline(box.group(2)) + "</li>")
            else:
                out.append("<li>" + _inline(item) + "</li>")
        else:
            close_list()
            para.append(s)
        i += 1
    flush_para()
    close_list()
    return "\n".join(out)
