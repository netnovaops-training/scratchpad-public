import sys
from playwright.sync_api import sync_playwright
url = sys.argv[1]
with sync_playwright() as pw:
    b = pw.chromium.launch(); p = b.new_context(**pw.devices['Pixel 7']).new_page()
    errs=[]; p.on('pageerror', lambda e: errs.append(str(e))); p.on('console', lambda m: m.type=='error' and errs.append(m.text))
    p.goto(url, wait_until='networkidle')
    g = p.locator('#list .group').first.inner_text(); n0 = p.locator('#list .ev').count()
    btn = p.locator('#list button.more').first; t = btn.inner_text(); btn.click(); p.wait_for_timeout(300)
    print('group:', g, '| cards before', n0, 'after click', p.locator('#list .ev').count(), '| button', t)
    print('range:', p.locator('#range').inner_text()); print('first pick:', p.locator('#tickets .ticket').first.inner_text().replace('\n',' '))
    print('errors:', errs or 'none'); b.close()
