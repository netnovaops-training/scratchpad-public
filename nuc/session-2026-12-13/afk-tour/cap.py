from playwright.sync_api import sync_playwright
B='http://127.0.0.1:8599/capital/'
with sync_playwright() as pw:
    b = pw.chromium.launch()
    c = b.new_context(**pw.devices['Pixel 7'], geolocation={'latitude':42.6526,'longitude':-73.7562}, permissions=['geolocation'])
    p = c.new_page(); errs=[]; bad=[]
    p.on('pageerror', lambda e: errs.append(str(e))); p.on('response', lambda r: r.status>=400 and bad.append((r.status, r.url.split('8599')[1])))
    p.goto(B, wait_until='networkidle')
    print('range:', p.locator('#range').inner_text())
    n0 = p.locator('#list .ev').count(); bt = p.locator('#list button.more').first; t = bt.inner_text(); bt.click(); p.wait_for_timeout(300)
    print('week: first group', p.locator('#list .group').first.inner_text(), '| cards', n0, '->', p.locator('#list .ev').count(), '|', t)
    s = c.new_cdp_session(p); print('manifest errors:', s.send('Page.getAppManifest')['errors'], '| installability:', s.send('Page.getInstallabilityErrors')['installabilityErrors'])
    p.goto(B + 'places/', wait_until='networkidle')
    print('places: near visible', p.locator('#enear').is_visible(), '| price row hidden', p.evaluate("document.getElementById('e-pricebox').hidden"))
    print('kind:', p.locator('#e-kind .pill').first.inner_text().replace('\n',' '), '| list:', p.locator('#ecount').inner_text(), '| chains pill:', p.locator('#e-more').inner_text().replace('\n',' '))
    p.click('#enear'); p.wait_for_timeout(800); print('near msg:', p.locator('#egpsmsg').inner_text(), '| first:', p.locator('#elist .ev').first.inner_text().replace('\n',' | '))
    p.screenshot(path='cap-places-after.png')
    for part in ('always/', 'cal/', 'forms/', 'help/', 'support/'):
        p.goto(B + part, wait_until='networkidle')
    print('part pages loaded; errors:', errs or 'none', '| 4xx:', bad or 'none'); b.close()
