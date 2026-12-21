"""12-18 routes shared by tv_check / remote_check (copied from tv_check.py) for the /screen "Outside" TV (new/): menu sections, modern + old TV, dials, wallpaper picker,
resolution, the lake playing in the TV frame. Playwright routes serve new/ (no server); media/index.json is the real
index (test-index.json), art pictures are a generated stand-in, videos and radio are blocked. Open-Meteo is live.
Run: py -3.14 tv_check.py   -> prints results, screenshots in shots/tv-*.png
"""
import json, pathlib
from playwright.sync_api import sync_playwright

HERE = pathlib.Path(__file__).parent
NEW, SHOTS = HERE / "new", HERE / "shots"
SHOTS.mkdir(exist_ok=True)
IDX = (HERE / "test-index.json").read_text(encoding="utf-8")
TYPES = {".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".json": "application/json",
         ".webp": "image/webp", ".png": "image/png", ".mp4": "video/mp4"}
SVG = ('<svg xmlns="http://www.w3.org/2000/svg" width="320" height="200"><defs><linearGradient id="g"><stop offset="0" '
       'stop-color="#3a6b8a"/><stop offset="1" stop-color="#c98b5a"/></linearGradient></defs><rect width="320" height="200" fill="url(#g)"/></svg>')


def route(r):
    u = r.request.url
    if "open-meteo" in u:
        return r.continue_()
    if "x.test" not in u:
        return r.abort()
    p = u.split("://x.test/screen/", 1)[-1].split("?")[0] or "index.html"
    if p == "media/index.json":
        return r.fulfill(body=IDX, content_type="application/json")
    if p.startswith("media/art/"):
        return r.fulfill(body=SVG, content_type="image/svg+xml")
    if p.startswith("media/"):
        return r.fulfill(status=404, body="")
    f = NEW / p
    if f.is_file():
        return r.fulfill(body=f.read_bytes(), content_type=TYPES.get(f.suffix, "application/octet-stream"))
    r.fulfill(status=404, body="")


