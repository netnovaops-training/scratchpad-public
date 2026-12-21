"""completed_tab.py - 12-08: Jason "Put completed next to open". Main page tabs: Open, Completed, In progress, Blocked, All
(WAS Open, In progress, Blocked, Closed, All); the header facts put "completed" right after "open"; main-page cards say
Completed (WAS Closed). The tab key stays "Closed" inside (filter logic unchanged)."""
import pathlib, sys
p = pathlib.Path(sys.argv[1]) / "app.js"
s = p.read_text(encoding="utf-8")
def sub(a, b):
    global s
    assert s.count(a) == 1, a[:70]; s = s.replace(a, b)
sub('''`<li>${ic("list")}<b>${c.open}</b> open</li><li>${ic("shield")}<b>${c.sec8}</b> security 8 or more</li><li>${ic("warn")}<b>${c.status.Blocked}</b> blocked</li><li>${ic("check")}<b>${c.status.Verified}</b> closed</li>`''',
    '''`<li>${ic("list")}<b>${c.open}</b> open</li><li>${ic("check")}<b>${c.status.Verified}</b> completed</li><li>${ic("shield")}<b>${c.sec8}</b> security 8 or more</li><li>${ic("warn")}<b>${c.status.Blocked}</b> blocked</li>`''')
sub('''const tabs = [["Open",c.status.Open],["In Progress",c.status["In Progress"]],["Blocked",c.status.Blocked],["Closed",c.status.Verified],["All",c.open+c.status.Verified]];''',
    '''// 12-08 (Jason: "Put completed next to open"): Completed is the 2nd tab (WAS 4th, named Closed)
  const tabs = [["Open",c.status.Open],["Closed",c.status.Verified],["In Progress",c.status["In Progress"]],["Blocked",c.status.Blocked],["All",c.open+c.status.Verified]];''')
sub('''data-tab="${k}" aria-pressed="${S.tab===k}">${stWord(k)}<em>''', '''data-tab="${k}" aria-pressed="${S.tab===k}">${k === "Closed" ? "Completed" : stWord(k)}<em>''')
sub('''badge: x.closed ? "Closed" : stWord(x.status), k2:`No. ${x.id}, security''', '''badge: x.closed ? "Completed" : stWord(x.status), k2:`No. ${x.id}, security''')
p.write_text(s, encoding="utf-8", newline="\n")
print("ok")
