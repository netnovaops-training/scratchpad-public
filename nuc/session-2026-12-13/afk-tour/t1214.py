from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    b = pw.chromium.launch(); c = b.new_context(**pw.devices['Pixel 7'], accept_downloads=True); p = c.new_page(); errs=[]; p.on('pageerror', lambda e: errs.append(str(e)))
    for u in ('https://tour.example.com/vegas/', 'https://tour.example.com/capital/'):
        p.goto(u, wait_until='networkidle')
        n0 = p.locator('#list .ev').count(); p.locator('#list button.more:not([data-cal])').first.click(); p.wait_for_timeout(300)
        with p.expect_download() as d: p.locator('#list [data-cal]').nth(2).click()
        txt = open(d.value.path(), encoding='utf-8').read(); summ = [l for l in txt.splitlines() if l.startswith(('SUMMARY','DTSTART'))]
        card = p.locator('#list .ev').nth(2).inner_text().split('\n')[0]
        print(u.split('.com')[1], '| show more', n0, '->', p.locator('#list .ev').count(), '| card 3:', card[:40], '| ics:', summ)
        if 'vegas' in u:
            p.click('#e-kind button[data-k="learn"]'); p.wait_for_timeout(200)
            print('  learn pill:', p.locator('#e-kind button[data-k="learn"]').inner_text().replace('\n',' '), '| list:', p.locator('#ecount').inner_text(), '| schools pill:', p.locator('#e-learn button[data-k="school"]').inner_text().replace('\n',' '))
            p.click('#tabs button[data-sec="shows"]'); print('  shows tab coming-soon:', 'Ticketmaster' in p.locator('#olist').inner_text())
    print('errors:', errs or 'none'); b.close()
