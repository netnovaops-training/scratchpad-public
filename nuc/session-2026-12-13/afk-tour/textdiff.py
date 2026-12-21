import difflib
from playwright.sync_api import sync_playwright
pairs = [('https://tour.example.com/vegas/', 'http://127.0.0.1:8599/vegas/'),
         ('https://tour.example.com/capital/', 'http://127.0.0.1:8599/capital/'),
         ('https://tour.example.com/capital/places/', 'http://127.0.0.1:8599/capital/places/'),
         ('https://tour.example.com/capital/support/', 'http://127.0.0.1:8599/capital/support/')]
with sync_playwright() as pw:
    b = pw.chromium.launch(); c = b.new_context(**pw.devices['Pixel 7'])
    for live, br in pairs:
        t = []
        for u in (live, br):
            p = c.new_page(); p.goto(u, wait_until='networkidle'); p.wait_for_timeout(300)
            t.append([l.strip() for l in p.locator('body').inner_text().splitlines() if l.strip()]); p.close()
        d = [x for x in difflib.unified_diff(t[0], t[1], lineterm='', n=0) if x[:1] in '+-' and x[:3] not in ('+++', '---')]
        print(f'== {br.split("8599")[1]}  live {len(t[0])} lines, branch {len(t[1])}, changed {len(d)}')
        for x in d[:14]: print('  ', x[:110])
    b.close()
