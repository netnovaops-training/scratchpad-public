import urllib.parse
from pathlib import Path
from playwright.sync_api import sync_playwright
z = urllib.parse.quote(Path("casey.svg").read_text()); j = urllib.parse.quote(Path("jason.svg").read_text())
h = f"""<body style="margin:0;display:flex;font:20px system-ui">
<div style="width:412px;height:600px;background:#fff7fa url('data:image/svg+xml,{z}');padding:20px;box-sizing:border-box;color:#3a2230"><h1 style="color:#b03a73">PRINT DAMMIT</h1><div style="background:#fff;border-radius:14px;padding:14px">Find my papers<br><small>Body text stays readable</small></div></div>
<div style="width:412px;height:600px;background:#121212 url('data:image/svg+xml,{j}');padding:20px;box-sizing:border-box;color:#f2f2f2"><h1 style="color:#ff5a52">PRINT DAMMIT</h1><div style="background:#1c1c1c;border-radius:14px;padding:14px">Find my papers<br><small>Body text stays readable</small></div></div></body>"""
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 824, "height": 600}); pg.set_content(h); pg.screenshot(path="prev.png"); b.close()
