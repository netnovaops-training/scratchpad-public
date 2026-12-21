"""cards_only.py - 12-08: the ticket main page shows cards only (Jason: "Let cards be the only way ... turn off list").
Removes the List/Cards switch, the list rows and the saved view; adds "Show 40 more" so no ticket hides past 40."""
import pathlib, re, sys
d = pathlib.Path(sys.argv[1])
def sub(f, a, b, n=1):
    p = d / f; s = p.read_text(encoding="utf-8")
    assert s.count(a) == n, (f, a[:70], s.count(a)); p.write_text(s.replace(a, b), encoding="utf-8", newline="\n")
# index.html: drop the switch
p = d / "index.html"; s = p.read_text(encoding="utf-8")
s2 = re.sub(r'\n <div class="seg" role="group" aria-label="Show tickets as">.*?\n </div>', "", s, count=1, flags=re.S)
assert s2 != s; p.write_text(s2, encoding="utf-8", newline="\n")
# app.js
a = (d / "app.js").read_text(encoding="utf-8")
sub("app.js", 'view:(() => { try { return localStorage.getItem("tickets-view") || "list"; } catch { return "list"; } })() };',
    'more:40 };   // 12-08: cards only (WAS view: list|cards in localStorage); `more` = how many cards are shown')
i = a.index('  document.querySelectorAll("[data-view]")'); j = a.index('    : `<li class="empty">Nothing matches.', i)
k = a.index("\n", j)
new = '''  // Cards are the only view (Jason 12-08: "Let cards be the only way people enjoy the ticket main page and turn off
  // list"). WAS a List/Cards switch with list rows by default. 40 at a time; "Show 40 more" adds the next 40.
  if (!r.length) { $("#rows").innerHTML = `<li class="empty">Nothing matches. Clear the search or a filter.</li>`; return; }
  const list = r.slice(0, S.more).map(x => { const role = ROLE_OF[x.closed ? "Verified" : x.status] || "sky";
    return {id:x.id, img:img(x.id, role), c:ROLE_C[role], badge: x.closed ? "Closed" : stWord(x.status), k2:`No. ${x.id}, security ${x.sec ?? "-"}`,
      big: x.closed ? "" : `${fm(x.left)} left`, title:x.title, why:`${parts(x)}${x.qopen ? `, ${x.qopen} question${x.qopen>1?"s":""} for you` : ""}`}; });
  const left = r.length - list.length;
  $("#rows").innerHTML = `<li class="deck">${cards(list, "link")}${left > 0 ? `<button type="button" class="btn more" data-more>Show ${Math.min(40, left)} more <span class="dim">(${left} not shown)</span></button>` : ""}</li>`;'''
s = (d / "app.js").read_text(encoding="utf-8"); s = s[:i] + new + s[k:]; (d / "app.js").write_text(s, encoding="utf-8", newline="\n")
sub("app.js", '''  else if (t.dataset.view) { S.view = t.dataset.view; try { localStorage.setItem("tickets-view", S.view); } catch {} drawList(); }''',
    '''  else if ("more" in t.dataset) { S.more += 40; drawList(); }''')
# reset paging when the filter changes
sub("app.js", '''  else if (t.dataset.tab) { S.tab = t.dataset.tab; drawList(); }''', '''  else if (t.dataset.tab) { S.tab = t.dataset.tab; S.more = 40; drawList(); }''')
sub("app.js", '''$("#q").addEventListener("input", e => { S.q = e.target.value.trim(); drawList(); });''',
    '''$("#q").addEventListener("input", e => { S.q = e.target.value.trim(); S.more = 40; drawList(); });''')
# css: switch styles gone, more button
sub("app.css", ".tabs,.seg,.bar-top", ".tabs,.bar-top")
p = d / "app.css"; s = p.read_text(encoding="utf-8")
s = re.sub(r"\.seg\{[^\n]*\n\.seg button\{[^\n]*\n\.seg button\[aria-pressed=true\]\{[^\n]*\n",
           "/* 12-08: .seg (List/Cards switch) removed: cards only */\n.deck .more{display:flex;margin:16px auto 4px;gap:8px}\n", s, count=1)
assert ".deck .more" in s; p.write_text(s, encoding="utf-8", newline="\n")
print("ok")
