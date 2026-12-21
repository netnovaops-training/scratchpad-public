"""12-19: at ?time=night, read each .pic tint's computed opacity and the hang add-on's filter (is the dimming live?)."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
U = "https://example.com/home/ivy-beta/app/beta.html?time=night&wx=clear&add=hang"
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1440, "height": 1020}); sign_in(pg)
    pg.goto(U, wait_until="networkidle"); pg.wait_for_timeout(9000)
    print(pg.evaluate("""() => ({tints: [...document.querySelectorAll('.pic > .tint')].map(t => t.className + '=' + getComputedStyle(t).opacity),
        filter: document.querySelector('.addon-hang')?.style.filter, stageCls: document.querySelector('.stage')?.className,
        picFilter: getComputedStyle(document.querySelector('.pic')).filter})"""))
    b.close()
