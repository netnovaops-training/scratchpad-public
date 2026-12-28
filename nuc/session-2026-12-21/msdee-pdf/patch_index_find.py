"""patch_index_find.py (2026-12-21, ticket 1413): regroup Print Dammit's home page by job and add Find.

Order after the patch: printer banner (stays on top: it is the warning) -> Find (search box, usual searches,
"Search everything" = /find) -> Print & scan (+ Add, the queue) -> Make something (the chips, skills, compose)
-> Phone setup (install + alerts, folded in <details>, one-time things). Ids are unchanged, so the page's own
script keeps working. Run on a copy, check, then swap. Refuses to run twice."""
import sys

p = sys.argv[1]
s = open(p, encoding="utf-8").read()
assert 'id="find"' not in s, "already patched"

# 1. find.css after the inline styles
s = s.replace("</style>\n</head>", "</style>\n<link rel=\"stylesheet\" href=\"/find.css\">\n</head>", 1)

# 2. cut install + alerts banners out; they go into Phone setup at the end
i0 = s.index('<div id="install" class="banner" hidden>')
i1 = s.index('<button class="add" id="addbtn">')
setup = s[i0:i1]
s = s[:i0] + s[i1:]

find = """<section class="find group" id="find">
  <h2>Find my papers</h2>
  <div class="sbox"><button class="x" id="findx" aria-label="Clear the search">✕</button>
    <input id="findq" type="search" enterkeyhint="search" autocomplete="off" placeholder="A name, a place, a word…" aria-label="Search my papers">
  </div>
  <div class="usual" id="usual" aria-label="My usual searches"></div>
  <div class="status" id="fstatus" role="status" aria-live="polite"></div>
  <div class="results" id="results"></div>
  <div id="flike"></div>
  <p style="margin:10px 2px 0"><a href="/find" class="chip" style="text-decoration:none;display:inline-block">🔎 Search everything (full page)</a></p>
</section>
<section class="group" id="g-print"><h2>Print &amp; scan</h2>
"""
s = s.replace('<button class="add" id="addbtn">', find + '<button class="add" id="addbtn">', 1)

# 3. "Make something" heading before the chips; close the print group there
s = s.replace('<div class="chips" id="chips">',
              '</section>\n<section class="group" id="g-make"><h2>Make something</h2>\n<div class="chips" id="chips">', 1)

# 4. close Make before the queue? The queue lives in #queue; move nothing, just end Make after #compose.
j = s.index('<div id="queue"') if '<div id="queue"' in s else s.index('id="queue"')
j = s.rfind("<", 0, j + 1)
s = s[:j] + "</section>\n<section class=\"group\" id=\"g-queue\"><h2>Waiting to print</h2>\n" + s[j:]

# 5. Phone setup at the end of <main>
k = s.rindex("</main>")
s = s[:k] + "</section>\n<details class=\"group setup\" id=\"g-setup\"><summary>⚙️ Phone setup</summary>\n" + setup + "</details>\n" + s[k:]

# 6. find.js after the page's own script
k = s.rindex("</body>")
s = s[:k] + '<script src="/find.js"></script>\n' + s[k:]

open(p, "w", encoding="utf-8").write(s)
print("patched")
