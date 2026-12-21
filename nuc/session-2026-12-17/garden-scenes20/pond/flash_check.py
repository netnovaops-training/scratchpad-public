"""12-17 Jason: "the water is flashing ... very noticeable in squares". Grab 24 frames (250 ms apart) of the stage and
map how much each pixel changes between frames; frame-to-frame jumps (not smooth motion) show as bright squares."""
import io, sys
import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright
w = sys.argv[1] if len(sys.argv) > 1 else "sun"
with sync_playwright() as pw:
    br = pw.chromium.launch(); pg = br.new_page(viewport={"width": 1100, "height": 800})
    pg.goto("http://127.0.0.1:8731/index.html"); pg.wait_for_timeout(2500)
    pg.click(f"button[data-k=weather][data-v={w}]"); pg.click("button[data-k=time][data-v=day]"); pg.wait_for_timeout(3000)
    fr = []
    for i in range(24):
        fr.append(np.asarray(Image.open(io.BytesIO(pg.locator(".stage").screenshot())).convert("L"), np.float32)); pg.wait_for_timeout(250)
    br.close()
d = np.abs(np.diff(np.stack(fr), axis=0))
jump = d.max(0); mean = d.mean(0)
print("mean change", mean.mean().round(2), "max-jump p99", np.percentile(jump, 99).round(1))
big = (d.mean((1, 2)))
print("per-step mean change:", " ".join(f"{v:.1f}" for v in big))
Image.fromarray(np.clip(jump * 3, 0, 255).astype(np.uint8)).save(f"flash-{w}.png")
