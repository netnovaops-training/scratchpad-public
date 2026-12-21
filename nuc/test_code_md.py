"""test_code_md.py: checks for code_md.render() (ticket P2-DB-show-analysis-file-formatted-page-tables).

Run: python3 test_code_md.py [todo-code-dir]. With a folder, every *.md in it is also rendered and
checked for leaked raw tags (the real analysis files, read-only)."""
import re
import sys
from pathlib import Path

import code_md

ALLOWED = {"p", "h2", "h3", "h4", "h5", "ul", "ol", "li", "pre", "code", "b", "a", "hr", "blockquote",
           "div", "table", "thead", "tbody", "tr", "th", "td"}
fails = 0


def check(name, cond):
    """Print PASS/FAIL for one named condition and count failures."""
    global fails
    print(("PASS " if cond else "FAIL ") + name)
    fails += 0 if cond else 1


def tags_ok(h):
    """True when every tag in the output is one this renderer writes itself."""
    return all(t.lower() in ALLOWED for t in re.findall(r"</?([a-zA-Z0-9]+)", h))


h = code_md.render("# Title\n\nHello <script>alert(1)</script> **bold**\n")
check("script escaped", "&lt;script&gt;" in h and "<script" not in h)
check("bold", "<b>bold</b>" in h)
check("heading shifted to h2", "<h2>Title</h2>" in h)

h = code_md.render("[ok](https://x.example/a?b=1&c=2) [bad](javascript:alert(1)) [http](http://x)")
check("https link kept", 'href="https://x.example/a?b=1&amp;c=2"' in h)
check("javascript link not a tag", "href=\"javascript" not in h)
check("http link not a tag", 'href="http://' not in h)

h = code_md.render("| a | b |\n|---|:-:|\n| 1 | <i>2</i> |\n| 3 | `x|` |\n\nafter")
check("table built", "<table>" in h and "<th>a</th>" in h and "<td>1</td>" in h)
check("cell escaped", "&lt;i&gt;2&lt;/i&gt;" in h)
check("text after table", "<p>after</p>" in h)

h = code_md.render("| only row |\n---\ntext")
check("row then --- is a rule, not a table", "<table>" not in h and "<hr>" in h)

h = code_md.render("```mermaid\nflowchart TD\n  A-->B[\"<b>x</b>\"]\n```\n```python\nprint('<hi>')\n```")
check("mermaid pre", '<pre class="mermaid">flowchart TD' in h and "A--&gt;B" in h)
check("code block escaped", '<code class="lang-python">print(&#x27;&lt;hi&gt;&#x27;)</code>' in h)

h = code_md.render("- [ ] todo\n- [x] done\n1. one\n2. two")
check("checkbox list", "&#9744; todo" in h and "&#9745; done" in h)
check("ul then ol", h.index("<ul>") < h.index("</ul>") < h.index("<ol>"))

h = code_md.render("```\nunclosed <b>\nstill code")
check("unclosed fence stays code", "<pre><code>unclosed &lt;b&gt;\nstill code</code></pre>" == h)

h = code_md.render("`**not bold**` and `<x>`")
check("inline code literal", "<code>**not bold**</code>" in h and "<code>&lt;x&gt;</code>" in h)

if len(sys.argv) > 1:
    files = sorted(Path(sys.argv[1]).glob("*.md"))
    bad = [f.name for f in files if not tags_ok(code_md.render(f.read_text(encoding="utf-8", errors="replace")))]
    check("real files: %d rendered, %d with unexpected tags %s" % (len(files), len(bad), bad[:5]), not bad)

print("FAILS:", fails)
sys.exit(1 if fails else 0)
