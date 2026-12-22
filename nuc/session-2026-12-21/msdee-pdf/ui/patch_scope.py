"""patch_scope.py (2026-12-21, Jason): search shows only YOUR papers; tick "Also search" boxes to add Mom's /
Jason's / Zanetta's. Everyone may tick anyone; nothing is ticked by default. Ask uses the same choice.
Run on msdee in ~/print-dammit after backing up find.py, bridge.py, static/find.js, static/find.css."""
import pathlib


def edit(fn, pairs):
    p = pathlib.Path(fn)
    s = p.read_text()
    for a, b in pairs:
        assert s.count(a) == 1, (fn, a[:60])
        s = s.replace(a, b)
    p.write_text(s)


edit("find.py", [
    ('''def folders_of(email):
    return SEE.get(NAME.get(email or "", ""), ("mom",))''',
     '''OWN = {"Mom": "mom", "Jason": "jason", "Zanetta": "zanetta"}   # SCOPE-12-21: your own folder
ALL = ("mom", "jason", "zanetta")


def folders_of(email, extra=()):
    """Your own folder, plus the family folders you ticked under "Also search"."""
    me = OWN.get(NAME.get(email or "", ""), "mom")
    pick = {me} | {x for x in extra if x in ALL}
    return tuple(x for x in ALL if x in pick)


def with_of(s):
    """'mom,zanetta' from ?with= / the ask body -> a clean tuple of known folders."""
    return tuple(x for x in str(s or "").lower().split(",") if x in ALL)'''),
    ('''    if folder(c, fid) in folders_of(email):
        return True''',
     '''    if NAME.get(email or "") and folder(c, fid) in ALL:   # SCOPE-12-21: family may open each other's papers
        return True
    if folder(c, fid) in folders_of(email):
        return True'''),
    ('''def search(q, email=""):
    ws = words(q)
    see = folders_of(email)''',
     '''def search(q, email="", extra=()):
    ws = words(q)
    see = folders_of(email, extra)'''),
    ('''        h.send(200, search(unquote_plus(m[1]), email) if m else {"results": []})''',
     '''        w = re.search(r"[?&]with=([a-z,%2C]{0,40})", h.path)
        h.send(200, search(unquote_plus(m[1]), email, with_of(unquote_plus(w[1]) if w else "")) if m else {"results": []})'''),
])

edit("bridge.py", [
    ('''def cards_for(q):
    """Top pages for the question: Find's search on the keywords, else on each keyword alone (max 6)."""
    k = keywords(q)
    res = find.search(k).get("results", []) if k else []
    if not res:
        for w in k.split()[:4]:
            res += [r for r in find.search(w).get("results", []) if r not in res]''',
     '''def cards_for(q, email="", extra=()):
    """Top pages for the question, in the asker's own papers plus any they ticked (SCOPE-12-21)."""
    k = keywords(q)
    res = find.search(k, email, extra).get("results", []) if k else []
    if not res:
        for w in k.split()[:4]:
            res += [r for r in find.search(w, email, extra).get("results", []) if r not in res]'''),
    ('''    cards = cards_for(q)''', '''    cards = cards_for(q, email, find.with_of(b.get("with")))'''),
])

edit("static/find.js", [
    ('''  let timer, last = "", lastQ = "";''',
     '''  let timer, last = "", lastQ = "";
  // SCOPE-12-21 (Jason): search shows your own papers; "Also search" boxes add other people's. Saved per person.
  const me = document.documentElement.dataset.who || localStorage.pdWho || "Mom";
  const PEOPLE = [["mom", "Mom"], ["jason", "Jason"], ["zanetta", "Zanetta"]].filter(p => p[1] !== me);
  const scopeKey = "pdWith-" + me;
  let WITH = (localStorage[scopeKey] || "").split(",").filter(x => PEOPLE.some(p => p[0] === x));
  const sb = box.closest(".sbox");
  if (sb) {
    sb.insertAdjacentHTML("afterend", `<fieldset class="scope" id="scope"><legend>Also search</legend>${PEOPLE.map(p =>
      `<label class="chip"><input type="checkbox" value="${p[0]}"${WITH.includes(p[0]) ? " checked" : ""}> ${p[1]}'s papers</label>`).join("")}</fieldset>`);
    $("#scope").addEventListener("change", () => {
      WITH = [...document.querySelectorAll("#scope input:checked")].map(i => i.value);
      localStorage[scopeKey] = WITH.join(",");
      const q = last; last = ""; if (q) search(q);
    });
  }'''),
    ('''    const r = await fetch("/api/find?q=" + encodeURIComponent(q), {signal: ctl.signal})''',
     '''    const r = await fetch("/api/find?q=" + encodeURIComponent(q) + (WITH.length ? "&with=" + WITH.join(",") : ""), {signal: ctl.signal})'''),
    ('''    const r = await post("/api/ask", {q});''', '''    const r = await post("/api/ask", {q, with: WITH.join(",")});'''),
])

p = pathlib.Path("static/find.css")
p.write_text(p.read_text() + '''
/* SCOPE-12-21: "Also search" boxes under the search box, same rounded pills as the chips */
.scope{border:0;margin:10px 0 0;padding:0;display:flex;flex-wrap:wrap;gap:8px;align-items:center}
.scope legend{float:left;margin-right:4px;font-size:15px;color:var(--soft);padding:0}
.scope .chip{display:inline-flex;align-items:center;gap:8px;min-height:44px;border-radius:999px;cursor:pointer}
.scope input{width:20px;height:20px;accent-color:var(--bolt);margin:0}
.scope .chip:has(input:checked){border-color:var(--bolt);background:var(--btn)}
''')
print("ok")

for fn in ("static/index.html", "static/find.html"):   # keep the boxes in view while typing; new file versions
    edit(fn, [("findq: ['#findq', '#fstatus', '#results', '#flike'], askq: ['#askwrap'] }",
               "findq: ['#findq', '#scope', '#fstatus', '#results', '#flike'], askq: ['#scope', '#askwrap'] }")])
    s = pathlib.Path(fn).read_text()
    import re
    s = re.sub(r'/find\.(css|js)(\?v=[\w-]+)?"', r'/find.\1?v=scope1221"', s)
    pathlib.Path(fn).write_text(s)
print("ok2")
# (added after the first look: the page-wide label{flex-direction:column} stacked the box above its words)
p = pathlib.Path("static/find.css")
p.write_text(p.read_text() + '''#scope .chip{flex-direction:row;font-size:17px;color:var(--ink);padding:8px 16px;min-height:44px}   /* page-wide label{column} */
#scope input{padding:0;width:22px;height:22px;flex:none;border-radius:6px}
''')
