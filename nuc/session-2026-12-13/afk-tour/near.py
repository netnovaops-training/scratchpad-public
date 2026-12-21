from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    b = pw.chromium.launch(); c = b.new_context(**pw.devices['Pixel 7'], geolocation={'latitude':36.1147,'longitude':-115.1728}, permissions=['geolocation'])
    p = c.new_page(); errs=[]; p.on('pageerror', lambda e: errs.append(str(e)))
    p.goto('http://127.0.0.1:8599/vegas/', wait_until='networkidle')
    p.locator('#enear').scroll_into_view_if_needed(); p.click('#enear'); p.wait_for_timeout(800)
    print('msg:', p.locator('#egpsmsg').inner_text(), '| top msg:', p.locator('#gpsmsg').inner_text())
    print('first place:', p.locator('#elist .ev').first.inner_text().replace('\n',' | '))
    print('events sorted:', p.locator('#list .group').first.inner_text())
    p.locator('#eat').scroll_into_view_if_needed(); p.screenshot(path='near-after.png')
    # denied
    c2 = b.new_context(**pw.devices['Pixel 7']); p2 = c2.new_page(); p2.goto('http://127.0.0.1:8599/vegas/', wait_until='networkidle')
    p2.click('#enear'); p2.wait_for_timeout(1500); print('denied msg:', p2.locator('#egpsmsg').inner_text())
    print('errors:', errs or 'none'); b.close()
