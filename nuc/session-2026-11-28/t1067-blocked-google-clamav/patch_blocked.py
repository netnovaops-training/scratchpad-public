"""T1067 (2026-11-28): a site that refuses servers (Akamai "Access Denied", .mil sites) gets a plain
"open it on your phone, download, share the file" answer with an Open-the-page link, not "Try again later".
Run on COPIES: patch_blocked.py share.py atomic_ui.py"""
import pathlib
import sys

sh, ui = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
s = sh.read_text()


def sub(text, old, new):
    assert text.count(old) == 1, old[:80]
    return text.replace(old, new)


s = sub(s, '''BOT_WALLS = (''', '''# T1067 (2026-11-28, Jason's afpc.af.mil link): some sites refuse every server (Akamai "Access Denied"; all of
# af.mil answered 403 to the NUC, curl and Gotenberg's headless Chromium alike) but serve a phone's browser.
# Retrying never helps, so the answer says what works: open it on the phone, download it, share the FILE.
# BLOCKED = the probe's status codes that mean "the site refused us"; the printer is still tried (a real
# Chromium passes some walls a HEAD request does not), and only if it fails or prints the refusal page is
# the link answered with BLOCKED_WHY + "open" (the link, shown as an "Open the page" button).
BLOCKED = (401, 403, 407, 429, 451)
DENIED_WORDS = ("accessdenied", "youdon'thavepermissiontoaccess", "forbidden", "requestblocked")
BLOCKED_WHY = ("this site blocks servers, so only your phone can get it. Tap Open the page, download it "
               "(menu > Download, or Share > Print > Save as PDF), then share the downloaded file here")
BOT_WALLS = (''')
s = sub(s, '''            else:
                info = got[1] if safe else None
                try:''', '''            else:
                info = got[1] if safe else None
                blocked = bool(info and info.get("status") in BLOCKED)   # T1067
                try:''')
s = sub(s, '''                    if safe and any(w in flat for w in BOT_WALLS) and len(flat) < 4000:
                        results.append({"name": link, "status": "refused",''', '''                    if blocked and any(w in flat for w in DENIED_WORDS) and len(flat) < 4000:   # T1067
                        results.append({"name": link, "status": "refused", "why": BLOCKED_WHY, "open": safe})
                        raise _Skip
                    if safe and any(w in flat for w in BOT_WALLS) and len(flat) < 4000:
                        results.append({"name": link, "status": "refused", "open": safe,''')
s = sub(s, '''                except httpx.HTTPError as e:
                    results.append({"name": link or "text", "status": "error",
                                    "why": "The page could not be printed to PDF. Try again later."})
                    details.append({"name": link or "text", "detail": f"{type(e).__name__}: {e}"})''',
        '''                except httpx.HTTPError as e:
                    if blocked:   # T1067: the site refused us AND the printer failed: say what works instead
                        results.append({"name": link, "status": "refused", "why": BLOCKED_WHY, "open": safe})
                    else:
                        results.append({"name": link or "text", "status": "error",
                                        "why": "The page could not be printed to PDF. Try again later."})
                    details.append({"name": link or "text", "detail": f"{type(e).__name__}: {e}"})''')
# the no-JS result page: the same Open-the-page link
s = sub(s, '''    rows = "".join("<li class='{}'><b>{}</b><small>{}</small></li>".format(
        "err" if r.get("status") in ("error", "refused") else "ok", html.escape(str(r.get("name", ""))),
        html.escape(_plain(r)[:300])) for r in results) or "<li><b>Nothing was shared.</b></li>"''',
        '''    rows = "".join("<li class='{}'><b>{}</b><small>{}{}</small></li>".format(
        "err" if r.get("status") in ("error", "refused") else "ok", html.escape(str(r.get("name", ""))),
        html.escape(_plain(r)[:300]), _open_link(r)) for r in results) or "<li><b>Nothing was shared.</b></li>"''')
s = sub(s, '''def _page(results: list[dict]) -> str:''', '''def _open_link(r: dict) -> str:
    """T1067: " Open the page" link for a row with an http(s) "open" URL (a site that blocks servers), else ""."""
    u = str(r.get("open") or "")
    if not u.lower().startswith(("https://", "http://")):
        return ""
    return " <a href='{}' target=_blank rel='noopener noreferrer'>Open the page</a>".format(html.escape(u, quote=True))


def _page(results: list[dict]) -> str:''')
sh.write_text(s)

u = ui.read_text()
u = sub(u, '''  r.s.textContent = results.map(Atomic.plain).join(' ');
}''', '''  r.s.textContent = results.map(Atomic.plain).join(' ');
  // T1067 (2026-11-28): a site that blocks servers answers with its link in "open": show it as a button,
  // so the next step (open it, download it, share the file) is one tap. http(s) only; never javascript: etc.
  for (const x of results) {
    const u = String(x.open || '');
    if (!(u.startsWith('https://') || u.startsWith('http://'))) continue;
    const a = document.createElement('a'); a.href = u; a.target = '_blank'; a.rel = 'noopener noreferrer';
    a.className = 'open'; a.textContent = 'Open the page'; r.s.append(document.createElement('br'), a);
  }
}''')
ui.write_text(u)
print("share + atomic_ui patched")
