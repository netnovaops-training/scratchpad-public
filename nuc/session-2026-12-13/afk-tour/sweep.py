from playwright.sync_api import sync_playwright
B='http://127.0.0.1:8599/'
pages=['vegas/','capital/','capital/always/','capital/places/','capital/support/','capital/help/','capital/forms/','capital/cal/']
with sync_playwright() as pw:
    b = pw.chromium.launch(); c = b.new_context(**pw.devices['Pixel 7'], reduced_motion='reduce')
    for u in pages:
        p = c.new_page(); errs=[]; p.on('pageerror', lambda e: errs.append(str(e)[:120])); bad=[]
        p.on('response', lambda r: r.status>=400 and bad.append((r.status, r.url.split('8599')[-1][:60])))
        p.goto(B+u, wait_until='networkidle')
        clicks=0; empties=set()
        sel = 'button:visible'
        n = p.locator(sel).count()
        for i in range(min(n, 60)):
            el = p.locator(sel).nth(i)
            try:
                if el.is_disabled(): continue
                t = el.inner_text()[:30].replace('\n',' ')
                if any(w in t for w in ('Near me','Copy','Install','Add to my calendar','Print','Download','Fill')): continue
                el.click(timeout=2000); clicks+=1; p.wait_for_timeout(60)
                if p.evaluate("document.body.textContent.includes('Nothing matches') || document.body.textContent.includes('Nothing here yet')"): empties.add(t)
            except Exception as e: pass
        print(f'{u:20} buttons {n:3} clicked {clicks:3} errors {errs[:3] or "none"} 4xx {bad[:3] or "none"} empty-after {sorted(empties)[:6]}')
        p.close()
    b.close()
