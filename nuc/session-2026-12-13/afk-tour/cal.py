from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    b = pw.chromium.launch(); c = b.new_context(**pw.devices['Pixel 7'], accept_downloads=True, reduced_motion='reduce')
    p = c.new_page(); errs=[]; p.on('pageerror', lambda e: errs.append(str(e)))
    p.goto('http://127.0.0.1:8599/vegas/', wait_until='networkidle')
    p.click('#spin'); p.wait_for_timeout(300)
    print('win:', p.locator('#win').inner_text().replace('\n',' | '))
    with p.expect_download() as d: p.click('#addcal')
    path = d.value.path(); txt = open(path, encoding='utf-8').read()
    print(d.value.suggested_filename); print(txt)
    p.locator('#win').screenshot(path='cal-win.png')
    print('errors:', errs or 'none'); b.close()
