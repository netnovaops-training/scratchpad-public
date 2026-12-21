"""snap_signed_in.py - signed-in screenshots for ticket captures that only show the sign-in page (2026-12-09).

Jason 12-09: "We didn't include snapshots into the tickets" + "You have my password" + "Run from the PC". The NUC's
page_snap.py runs Lighthouse signed out, so a page behind sign-in records the sign-in page (237 of 436 captures on
12-09). The NUC cannot read the vault with Jason's login, so this runs on the PC:

  1. asks the NUC for the list (`page_snap.py signin-todo`: [{dir, stem, url}], captures with no signed-in copy yet);
  2. signs in once as Jason (CRAWL_EMAIL / CRAWL_PASSWORD from Proton Pass via pass-cli run, never printed);
  3. shoots each distinct url once at Lighthouse's 412 px phone width, top two screens (1646 px), JPEG; an error
     page (HTTP >= 400 or an error title, e.g. Cloudflare 502) is skipped and retried next run;
  4. copies <stem>-signed.jpg + <stem>-signed.json {taken, url, final_url, signed_in} next to each capture
     (~/ticket-stats/snap/<dir>/ on the NUC; dir and stem checked against fixed patterns first);
  5. signs out (the session ends).

Run (venv python WITHOUT -I: Playwright lives in that venv):
  pass-cli run --env-file D:/scratchpad/nuc/session-2026-12-09/loops/crawl.refs -- \
      C:/Users/USER/.venvs/cardart/Scripts/python.exe D:/scratchpad/tools/snap_signed_in.py [--max N] [--dry]
Scheduled task "Ticket snapshots signed in" runs it every 30 min while the PC is on.
The picture is dated when it was taken: an old "before" re-shot today is a picture of today, and the page says so.
"""
import datetime as dt
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

NUC = "server@100.64.0.10"
DIR_RE = re.compile(r"\d{1,6}|_pages")
STEM_RE = re.compile(r"(?:before|mid|after|now|[a-z0-9-]{1,40})-\d{8}-\d{4}")
HOST_RE = re.compile(r"https://([a-z0-9-]+\.)?example\.com/")
ERR_RE = re.compile(r"bad gateway|error code|50[234]|not found|404", re.I)
MAX_H = 1646   # two 823 px phone screens


def todo():
    """The NUC's list of captures that need a signed-in copy (only well-formed entries)."""
    out = subprocess.run(["ssh", NUC, "python3 ~/nuc-homelab/bin/page_snap.py signin-todo"],
                         capture_output=True, text=True, timeout=120, check=True).stdout
    return [x for x in json.loads(out) if DIR_RE.fullmatch(x.get("dir", "")) and STEM_RE.fullmatch(x.get("stem", ""))
            and HOST_RE.match(x.get("url", ""))]


def sign_in(pg):
    """Jason's password sign-in (the same steps as the /home checks); True when it worked."""
    pg.goto("https://example.com/auth/?next=/home/")
    pg.click("details.pw-fallback summary")
    pg.fill("input[type=email]", os.environ["CRAWL_EMAIL"])
    pg.fill("input[type=password]", os.environ["CRAWL_PASSWORD"])
    pg.locator("input[type=password]").press("Enter")
    pg.wait_for_timeout(4000)
    return "/auth/" not in pg.url


def send(tmp, items, jpg, meta):
    """Copy the shot + its note next to every capture of that url (one scp per file pair)."""
    for x in items:
        base = Path(tmp) / f"{x['dir']}__{x['stem']}"
        (base.with_suffix(".jpg")).write_bytes(jpg)
        (base.with_suffix(".json")).write_text(json.dumps(meta))
        dest = f"{NUC}:ticket-stats/snap/{x['dir']}/"
        subprocess.run(["scp", "-q", str(base.with_suffix(".jpg")), dest + f"{x['stem']}-signed.jpg"], check=True, timeout=60)
        subprocess.run(["scp", "-q", str(base.with_suffix(".json")), dest + f"{x['stem']}-signed.json"], check=True, timeout=60)


def main(a):
    dry = "--dry" in a
    mx = int(a[a.index("--max") + 1]) if "--max" in a else 20
    items = todo()
    urls = {}
    for x in items:
        urls.setdefault(x["url"], []).append(x)
    print(f"{len(items)} captures need a signed-in copy, {len(urls)} pages; this run: {min(mx, len(urls))} pages")
    if dry or not urls:
        return 0
    with sync_playwright() as p, tempfile.TemporaryDirectory() as tmp:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={"width": 412, "height": 823}, device_scale_factor=1, color_scheme="dark",
                            is_mobile=True, has_touch=True)
        pg = ctx.new_page()
        try:
            if not sign_in(pg):
                print("sign-in failed: nothing taken")
                return 1
            for url, group in list(urls.items())[:mx]:
                status = 0
                try:
                    r = pg.goto(url, wait_until="networkidle", timeout=45000)
                    status = r.status if r else 0
                except Exception as e:   # a slow page still gets its picture; a dead one is skipped
                    print(f"  {url}: load {type(e).__name__}")
                pg.wait_for_timeout(2500)
                if "/auth/" in pg.url:
                    print(f"  {url}: still the sign-in page, skipped")
                    continue
                # 12-09 first run saved Cloudflare's "Bad gateway" page for msdee (host down): never keep an error page
                if status >= 400 or ERR_RE.search(pg.title() or ""):
                    print(f"  {url}: error page (HTTP {status}, title {pg.title()[:40]!r}), skipped; retried next run")
                    continue
                # two phone screens at most (WAS full page: /tickets/ came out 10235 px tall)
                h = min(pg.evaluate("document.documentElement.scrollHeight"), MAX_H)
                jpg = pg.screenshot(full_page=True, clip={"x": 0, "y": 0, "width": 412, "height": h}, type="jpeg", quality=70)
                meta = {"taken": dt.datetime.now().isoformat(timespec="minutes"), "url": url,
                        "final_url": pg.url.split("?")[0], "signed_in": True, "width": 412}
                send(tmp, group, jpg, meta)
                print(f"  {url}: {len(group)} captures, {len(jpg) // 1024} KB")
        finally:
            try:
                pg.goto("https://example.com/auth/logout", timeout=20000)
            finally:
                b.close()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
