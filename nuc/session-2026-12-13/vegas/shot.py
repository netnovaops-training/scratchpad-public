import json, time
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    b = pw.chromium.launch(); c = b.new_context(**pw.devices['Pixel 7']); p = c.new_page()
    errs = []; p.on('pageerror', lambda e: errs.append(str(e)))
    p.goto(f'https://tour.example.com/vegas/?v={int(time.time())}', wait_until='networkidle')
    p.locator('#e-more').scroll_into_view_if_needed()
    print(json.dumps(p.evaluate("""() => ({price: document.getElementById('e-pricebox').hidden, more: document.getElementById('e-more').innerText,
      count: document.getElementById('ecount').innerText, card: document.querySelector('#elist .ev .meta')?.innerText,
      soon: document.body.innerText.includes('coming soon')})""")), 'errors:', errs or 'none')
    p.screenshot(path='vegas-after.png')
    p.click('#e-more button'); print('after toggle:', p.locator('#ecount').inner_text())
    b.close()
