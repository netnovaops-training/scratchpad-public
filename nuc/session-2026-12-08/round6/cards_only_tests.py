"""cards_only_tests.py - 12-08: shoot_preview.py follows the cards-only main page (no List/Cards switch, no .row)."""
import pathlib, sys
p = pathlib.Path(sys.argv[1]) / "shoot_preview.py"
s = p.read_text(encoding="utf-8")
def sub(a, b, n=1):
    global s
    assert s.count(a) == n, (a[:70], s.count(a)); s = s.replace(a, b)
sub('''        w1 = pg.evaluate(WIDE)
        pg.click("[data-view=cards]")
        w2 = pg.evaluate(WIDE)
        pg.click("[data-view=list]")
''', '''        w1 = w2 = pg.evaluate(WIDE)   # 12-08: cards are the only main view
''')
sub('''check(f"{tag} nova={mode}: list + cards fit 360 px"''', '''check(f"{tag} nova={mode}: cards fit 360 px"''')
sub('''            row = [snap(pg, f"{dev}-{mode}-1-list")]
            pg.click("[data-view=cards]")
            pg.wait_for_timeout(400)
''', '''            row = [snap(pg, f"{dev}-{mode}-1-list")]
            check(f"{tag}: no List/Cards switch (cards only, 12-08)", pg.locator("[data-view]").count() == 0 and pg.locator(".row").count() == 0)
''')
sub('''            pg.click("[data-view=list]")
            n_open = pg.locator(".row").count()''', '''            n_open = pg.locator("#rows .card").count()''')
sub('''            check(f"{tag}: Blocked tab shows only blocked", pg.locator(".row").count() > 0
                  and pg.locator(".row .st.blocked").count() == pg.locator(".row").count())''',
    '''            bd = pg.evaluate("[...document.querySelectorAll('#rows .card .badge')].map(b=>b.textContent.trim())")
            check(f"{tag}: Blocked tab shows only blocked", len(bd) > 0 and all(b == "Blocked" for b in bd), bd[:5])''')
sub('''pg.locator(".row").count() == 1 and pg.get_attribute(".row", "data-id") == "1071"''',
    '''pg.locator("#rows .card").count() == 1 and pg.get_attribute("#rows .card", "data-id") == "1071"''')
sub('''0 < pg.locator(".row").count() < n_open + 40''', '''0 < pg.locator("#rows .card").count() <= n_open''')
sub('''.closest('.row').click()''', '''.closest('#rows .card').click()''')
sub('''            pg.click(".row[data-id='1060']")''', '''            pg.click("#rows .card[data-id='1060']")''')
sub('''check(f"{tag}: row opens ticket 1060''', '''check(f"{tag}: card opens ticket 1060''')
sub('''and pg.locator(".row").count() > 0, (kw, pg.locator(".row").count()))''',
    '''and pg.locator("#rows .card").count() > 0, (kw, pg.locator("#rows .card").count()))''')
p.write_text(s, encoding="utf-8", newline="\n")
print("ok")
