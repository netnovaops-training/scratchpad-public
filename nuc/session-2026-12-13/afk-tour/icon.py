from playwright.sync_api import sync_playwright
from PIL import Image
with sync_playwright() as pw:
    b = pw.chromium.launch(); p = b.new_page(viewport={'width':512,'height':512})
    p.goto('http://127.0.0.1:8599/tour/vegas/_afk_icon.html', wait_until='networkidle'); p.evaluate('document.fonts.ready'); p.wait_for_timeout(300)
    print('bungee loaded:', p.evaluate('document.fonts.check("200px Bungee")'))
    p.locator('#i').screenshot(path='icon-512.png'); b.close()
im = Image.open('icon-512.png').convert('RGB')
for n in (192, 180): im.resize((n, n), Image.LANCZOS).save(f'icon-{n}.png', optimize=True)
im.save('icon-512.png', optimize=True)
