from pathlib import Path
p = Path(__file__).with_name("vegas_events.py")
s = p.read_text()


def rep(a, b):
    global s
    assert s.count(a) == 1, a
    s = s.replace(a, b)


rep(r'celebrat|fair\b|market|winter|santa|lights"', r'celebrat|fair\b|market|santa|lights"')
rep(r'film|movie|flix|noir|show\b|attraction"', r'film|movie|flix|noir|cinema|\(\d{4}\)|show\b|attraction"')
rep('''    text = (e["title"] + " " + " ".join(e["tags"])).lower()
    for name, rx in CATS:
        if re.search(rx, text):
            return name
    if e["kind"] == "show":''', '''    # The title decides first. Library tags are too broad ("Entertainment & Theater" covers podcasting and movie
    # nights), so tags only count for Ticketmaster shows, whose genres are exact (checked 2026-11-28).
    texts = [e["title"].lower()] + ([" ".join(e["tags"]).lower()] if e["kind"] == "show" else [])
    for text in texts:
        for name, rx in CATS:
            if re.search(rx, text):
                return name
    if e["kind"] == "show":''')
rep('{"sports": 1, "show": 3}.get(e["kind"], 3)', '{"sports": 1, "show": 3}.get(e["kind"], 4)')
p.write_text(s)
print("ok")
