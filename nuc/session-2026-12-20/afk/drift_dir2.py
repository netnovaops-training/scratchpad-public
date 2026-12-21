"""12-20 afk: which way does the water texture drift? Two frames 150 ms apart of open water (wind, mirror off so the
mirrored sky does not count), horizontal shift by phase correlation, 6 pairs. + = left to right (with the clouds)."""
import sys, io
import numpy as np
from PIL import Image
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
CLIP = {"x": 760, "y": 470, "width": 420, "height": 110}
def shift(a, b):
    A = np.fft.fft2(a - a.mean()); B = np.fft.fft2(b - b.mean()); R = A * np.conj(B); R /= np.abs(R) + 1e-9
    r = np.abs(np.fft.ifft2(R)); out = []
    for i in np.argsort(r.ravel())[::-1][:3]:
        y, x = np.unravel_index(i, r.shape)
        if x > a.shape[1] // 2: x -= a.shape[1]
        if y > a.shape[0] // 2: y -= a.shape[0]
        out.append((int(-x), int(-y), round(float(r.ravel()[i]), 3)))
    return out
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
    pg = b.new_page(viewport={"width": 1600, "height": 900}); sign_in(pg)
    for name, url in (                      ("new (beta)", "https://example.com/home/ivy-beta/app/beta.html?add=&time=day&wx=wind&mirror=0"), ("new, paws off", "https://example.com/home/ivy-beta/app/beta.html?add=&time=day&wx=wind&mirror=0&off=catpaws")):
        pg.goto(url, wait_until="load"); pg.wait_for_timeout(12000); res = []
        for _ in range(3):
            a = np.asarray(Image.open(io.BytesIO(pg.screenshot(clip=CLIP))).convert("L"), float); pg.wait_for_timeout(400)
            c = np.asarray(Image.open(io.BytesIO(pg.screenshot(clip=CLIP))).convert("L"), float); res.append(shift(a, c)); pg.wait_for_timeout(300)
        print(name, "x,y shift px per pair:", res)
