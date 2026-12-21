from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    b = pw.chromium.launch(); p = b.new_context(**pw.devices['Pixel 7']).new_page(); bad=[]
    p.on('response', lambda r: r.status >= 400 and bad.append((r.status, r.url)))
    p.goto('http://127.0.0.1:8599/vegas/', wait_until='networkidle')
    s = p.context.new_cdp_session(p)
    m = s.send('Page.getAppManifest'); print('manifest url:', m['url'].split('/')[-1], 'errors:', m['errors'])
    try: print('installability:', s.send('Page.getInstallabilityErrors')['installabilityErrors'])
    except Exception as e: print('installability check n/a', e)
    print('4xx:', bad or 'none'); b.close()
