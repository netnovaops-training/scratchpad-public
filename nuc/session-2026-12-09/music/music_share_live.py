"""music_share_live.py - live end-to-end check of sharing ONE song with someone who has no account (2026-12-09).

Ticket P2-API-share-music-without-sso-through-novashare, the Verification Gate's "one real request". Today's Abyss
Send page already offers: From library -> Find -> (Music type) -> pick a song -> Shareable -> end date -> link.
Steps: sign in as Jason (CRAWL_EMAIL / CRAWL_PASSWORD via pass-cli run, never printed), make a Shareable 1-day link
for one song found by Find, open that link in a FRESH browser with no cookies at phone size, check the song plays
(audio currentTime moves), then revoke the link and check the same URL no longer plays. The link URL is never
printed whole (its #k= is the key): only its path prefix. Screens go to D:/scratchpad/nuc/ticket-shots/ (no
sign-in pages). Run:
  pass-cli run --env-file D:/scratchpad/nuc/session-2026-12-09/loops/crawl.refs -- \
      C:/Users/USER/.venvs/cardart/Scripts/python.exe D:/scratchpad/nuc/session-2026-12-09/music/music_share_live.py
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, "D:/scratchpad/tools")
from playwright.sync_api import sync_playwright  # noqa: E402

from ticket_shot import sign_in  # noqa: E402

ABYSS = "https://abyss.example.com/new"
SHOTS = Path("D:/scratchpad/nuc/ticket-shots")
SHOTS.mkdir(parents=True, exist_ok=True)
WORDS = sys.argv[1] if len(sys.argv) > 1 else "Airbase Escape"


def step(msg):
    print(time.strftime("%H:%M:%S"), msg, flush=True)


with sync_playwright() as p:
    b = p.chromium.launch()
    own = b.new_context(viewport={"width": 1280, "height": 900})
    pg = own.new_page()
    if not sign_in(pg):
        sys.exit("sign-in failed")
    pg.goto(ABYSS, wait_until="load")
    pg.wait_for_selector("#libOpen:not(.hidden)", timeout=20000)
    pg.click("#libOpen")
    pg.click("#tabFind")
    pg.wait_for_selector("#findKind button", timeout=15000)
    kinds = pg.eval_on_selector_all("#findKind button", "els => els.map(e => e.textContent)")
    step(f"type chips: {kinds}")
    music = [k for k in kinds if k.startswith("Music")]
    if music:
        pg.click("#findKind button:has-text('Music')")
    pg.fill("#findQ", WORDS)
    pg.wait_for_timeout(1500)
    pg.wait_for_function("() => !document.querySelector('#findMsg').textContent.startsWith('Searching')", timeout=20000)
    rows = pg.eval_on_selector_all("#findList .frow b", "els => els.map(e => e.textContent)")
    step(f"found {len(rows)}: {rows[:3]}")
    if not rows:
        sys.exit("no song found")
    meta = pg.eval_on_selector_all("#findList .frow", "els => els.map(e => [e.disabled, e.getAttribute('aria-label')])")
    step(f"rows (disabled, label): {[(d, (l or '')[-60:]) for d, l in meta[:4]]}")
    pg.locator("#findList .frow:not([disabled])").first.click()
    step("picked; libAdd text: " + pg.text_content("#libAdd"))
    pg.click("#libAdd")
    pg.wait_for_function("() => document.querySelector('#msg').textContent.startsWith('Added')", timeout=180000)
    step("song fetched into the browser")
    pg.click("#linkType button:has-text('Shareable')")
    if not pg.is_visible("#endPick"):
        pg.click("#moreSum")
    pg.click("#endPick button:has-text('1 day')")
    step("end pick: " + str(pg.eval_on_selector_all("#endPick button[aria-pressed=true]", "e => e.map(x => x.textContent)")))
    pg.screenshot(path=str(SHOTS / "music-share-1-picked.png"))
    step("go button: " + pg.text_content("#go"))
    pg.click("#go")
    for _ in range(36):
        pg.wait_for_timeout(5000)
        if (pg.input_value("#out") or "").startswith("http"):
            break
        step("msgs: " + str(pg.eval_on_selector_all(".msg, .err", "els => els.filter(e => e.offsetParent && e.textContent.trim()).map(e => (e.id || e.className) + ': ' + e.textContent.trim().slice(0, 140))")))
    else:
        pg.screenshot(path=str(SHOTS / "music-share-2-stuck.png"), full_page=True)
        sys.exit("no link after 3 min")
    url = pg.input_value("#out")
    step(f"link made: {url.split('#')[0][:45]}... (key not shown)")
    pg.screenshot(path=str(SHOTS / "music-share-2-link.png"))

    t, has_audio = -1.0, -1
    try:
        guest = b.new_context(**p.devices["Pixel 7"])
        gp = guest.new_page()
        gp.goto(url, wait_until="load")
        gp.wait_for_selector("#open:not(.hidden)", timeout=30000)
        gp.screenshot(path=str(SHOTS / "music-share-3a-guest-before.png"))
        gp.click("#open")
        gp.wait_for_selector("#shared audio", state="attached", timeout=180000)
        gp.evaluate("() => { const a = document.querySelector('#shared audio'); a.muted = true; return a.play().catch(() => 0); }")
        gp.wait_for_timeout(5000)
        t = gp.evaluate("() => document.querySelector('#shared audio').currentTime")
        step(f"guest (no cookies, phone): audio currentTime after 5 s = {t:.1f}")
        gp.screenshot(path=str(SHOTS / "music-share-3-guest-phone.png"))
    except Exception as e:  # noqa: BLE001  always revoke below
        step(f"guest step failed: {str(e)[:160]}")
        try:
            gp.screenshot(path=str(SHOTS / "music-share-3-guest-fail.png"))
            step("guest page says: " + gp.inner_text("body")[:200].replace(chr(10), " | "))
        except Exception:  # noqa: BLE001
            pass
    finally:
        j = pg.evaluate("async () => (await fetch('/api/share/list', {cache: 'no-store'})).json()")
        s0 = (j.get("shares") or [])[0]
        for g in s0.get("links") or []:
            code = pg.evaluate(f"async () => (await fetch('/api/share/{s0['id']}/grants/{g['id']}/revoke', {{method: 'POST'}})).status")
            step(f"revoke -> {code}")
    g2 = b.new_context(**p.devices["Pixel 7"]).new_page()
    g2.goto(url, wait_until="load")
    g2.wait_for_timeout(5000)
    if g2.locator("#open:not(.hidden)").count():
        g2.click("#open")
        g2.wait_for_timeout(8000)
    has_audio = g2.locator("#shared audio").count()
    step(f"after revoke: audio elements {has_audio}; page says: {g2.inner_text('body')[:160].replace(chr(10), ' | ')!r}")
    g2.screenshot(path=str(SHOTS / "music-share-4-revoked.png"))
    b.close()
    ok = t > 0.5 and not has_audio
    print("RESULT", "PASS" if ok else "FAIL")
