from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    b = pw.chromium.launch(); p = b.new_context(**pw.devices['Pixel 7']).new_page(); errs=[]; p.on('pageerror', lambda e: errs.append(str(e)))
    p.goto('http://127.0.0.1:8599/vegas/', wait_until='networkidle')
    k = lambda: p.locator('#e-kind .pill').first.inner_text().replace('\n',' ')
    print('kind:', k(), '| list:', p.locator('#ecount').inner_text())
    p.click('#e-more button'); print('chains on -> kind:', k(), '| list:', p.locator('#ecount').inner_text())
    print('errors:', errs or 'none'); b.close()
