"""ticket_shot.py - take a picture of what changed and put it on the ticket (2026-12-09, P2-UI-one-ticket-app-beta part 9).

Jason 12-09: "I don't want to see [the sign-in page]. I need to see what changed. Can we have the pc follow along ...
when doing tickets ... upload it to the ticket." Used by Claude (or Jason) after each step that changes something
you can see: signs in as Jason when the page is on example.com (CRAWL_EMAIL / CRAWL_PASSWORD from Proton Pass via
pass-cli run, never printed), opens the page, pictures only the changed part (--sel CSS) or the top of the page,
and sends it to the NUC's ticket_pic.py (same store and checks as Jason's own uploads; caption kept with it).

Run (venv python WITHOUT -I: Playwright lives in that venv):
  pass-cli run --env-file D:/scratchpad/nuc/session-2026-12-09/loops/crawl.refs -- \
      C:/Users/USER/.venvs/cardart/Scripts/python.exe D:/scratchpad/tools/ticket_shot.py \
      NAME|NO URL "what it shows" [--click CSS ...] [--sel CSS] [--desktop] [--light] [--wait MS] [--dry]
--dry saves the picture to D:/scratchpad/nuc/ticket-shots/ instead of uploading (to look first).
An error page (HTTP >= 400, error title) or the sign-in page is refused: nothing is uploaded.
"""
import argparse
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

NUC = "server@100.64.0.10"
OWN = re.compile(r"https://([a-z0-9-]+\.)?example\.com/")
ERR_RE = re.compile(r"bad gateway|error code|50[234]|not found|404", re.I)
NAME_RE = re.compile(r"\d{1,6}|P[0-3]-[A-Z]{2,4}-[a-z0-9-]{3,80}")
MAX_H = 1646


def sign_in(pg):
    """Jason's password sign-in (same steps as snap_signed_in.py); True when it worked."""
    pg.goto("https://example.com/auth/?next=/home/")
    pg.click("details.pw-fallback summary")
    pg.fill("input[type=email]", os.environ["CRAWL_EMAIL"])
    pg.fill("input[type=password]", os.environ["CRAWL_PASSWORD"])
    pg.locator("input[type=password]").press("Enter")
    pg.wait_for_timeout(4000)
    return "/auth/" not in pg.url


def shoot(o):
    """PNG bytes of the page (or the --sel part of it); raises SystemExit with the reason when it must not be kept."""
    own = bool(OWN.match(o.url))
    with sync_playwright() as p:
        b = p.chromium.launch()
        size = {"width": 1280, "height": 900} if o.desktop else {"width": 412, "height": 823}
        ctx = b.new_context(viewport=size, device_scale_factor=2, color_scheme="light" if o.light else "dark",
                            is_mobile=not o.desktop, has_touch=not o.desktop)
        pg = ctx.new_page()
        try:
            if own and not sign_in(pg):
                raise SystemExit("sign-in failed: nothing taken")
            try:
                r = pg.goto(o.url, wait_until="networkidle", timeout=45000)
            except Exception:  # noqa: BLE001  12-09: Abyss keeps a connection open, never "idle"; take it as loaded
                r = None
                pg.wait_for_load_state("load", timeout=20000)
            pg.wait_for_timeout(o.wait)
            for c in o.click:   # open a tab / panel first (e.g. --click "#tab-s" for a ticket's Pictures tab)
                pg.locator(c).first.click(timeout=10000)
                pg.wait_for_timeout(800)
            if "/auth/" in pg.url:
                raise SystemExit("landed on the sign-in page: nothing uploaded")
            if (r and r.status >= 400) or ERR_RE.search(pg.title() or ""):
                raise SystemExit(f"error page (HTTP {r.status if r else '?'}): nothing uploaded")
            if o.sel:
                el = pg.locator(o.sel).first
                # sticky / fixed bars float over a cropped part: put them back in the page flow first
                pg.evaluate("""() => { for (const e of document.querySelectorAll('body *')) {
                    const p = getComputedStyle(e).position; if (p === 'sticky' || p === 'fixed') e.style.position = 'static'; } }""")
                pg.wait_for_timeout(300)
                # 12-09: JS scroll, not scroll_into_view_if_needed(): that waits for the element to stop moving, and
                # the /home star cards breathe forever ("element is not stable" timeout on Notes/Files/Grab).
                el.wait_for(state="attached", timeout=10000)
                el.evaluate("e => e.scrollIntoView({block: 'center', behavior: 'instant'})")
                pg.wait_for_timeout(400)
                bx = el.bounding_box()
                sy = pg.evaluate("window.scrollY")
                # 12-09: crop the full page to the element's box, two screens at most. WAS el.screenshot(): the app's
                # sticky header was painted over the middle (#1150) and long sections came out 5000 px tall.
                top = bx["y"] + sy
                # 12-09 (P3-UI-start-page-buttons-tidy): a full_page shot grows the viewport, so vh-sized parts (the
                # /home header) change height and the crop missed the card by ~150 px. An element that fits the
                # screen is now clipped from the plain viewport shot (no resize); tested on the /home Secrets card.
                if bx["height"] <= size["height"] and 0 <= bx["y"] and bx["y"] + bx["height"] <= size["height"]:
                    return pg.screenshot(type="png", clip=bx)
                return pg.screenshot(full_page=True, type="png", clip={"x": bx["x"], "y": top, "width": bx["width"],
                                                                        "height": min(bx["height"], MAX_H)})
            h = min(pg.evaluate("document.documentElement.scrollHeight"), MAX_H if not o.desktop else 1800)
            return pg.screenshot(full_page=True, clip={"x": 0, "y": 0, "width": size["width"], "height": h}, type="png")
        finally:
            if own:
                try:
                    pg.goto("https://example.com/auth/logout", timeout=20000)
                except Exception:  # noqa: BLE001  the browser closes anyway
                    pass
            b.close()


def main(a):
    ap = argparse.ArgumentParser()
    ap.add_argument("ticket"), ap.add_argument("url"), ap.add_argument("caption")
    ap.add_argument("--sel", default=""), ap.add_argument("--desktop", action="store_true")
    ap.add_argument("--light", action="store_true"), ap.add_argument("--wait", type=int, default=2500)
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--click", action="append", default=[], help="CSS of something to click before the picture")
    o = ap.parse_args(a)
    if not NAME_RE.fullmatch(o.ticket) or not o.url.startswith("https://"):
        print("ticket must be a number or P1-SEC-slug name; url must be https://")
        return 2
    png = shoot(o)
    if o.dry:
        d = Path("D:/scratchpad/nuc/ticket-shots")
        d.mkdir(parents=True, exist_ok=True)
        f = d / f"{o.ticket}-{len(list(d.glob(o.ticket + '-*')))+1}.png"
        f.write_bytes(png)
        print(f"saved {f} ({len(png) // 1024} KB), not uploaded")
        return 0
    cmd = " ".join(shlex.quote(x) for x in ["python3", "nuc-homelab/bin/ticket_pic.py", o.ticket, o.caption,
                                             "--url", o.url, "--by", "pc"])
    r = subprocess.run(["ssh", NUC, cmd], input=png, capture_output=True, timeout=90)
    print((r.stdout or r.stderr).decode(errors="replace").strip(), f"({len(png) // 1024} KB)")
    return r.returncode


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
