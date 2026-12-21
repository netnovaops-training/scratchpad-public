import sys
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    b = pw.chromium.launch(); p = b.new_context(**pw.devices['Pixel 7']).new_page(); errs=[]; p.on('pageerror', lambda e: errs.append(str(e)))
    p.goto(sys.argv[1], wait_until='networkidle')
    bt = p.locator('#list button.more').first; bt.focus(); p.keyboard.press('Enter'); p.wait_for_timeout(300)
    print('focused:', p.evaluate("document.activeElement.tagName + ' ' + document.activeElement.textContent.slice(0,50)"),
          '| is 5th card of its group:', p.evaluate("(()=>{const a=document.activeElement.closest('.ev');let n=a,i=0;while(n&&!n.matches('h3')){n=n.previousElementSibling;i++}return i})()"))
    print('errors:', errs or 'none'); b.close()
