"""Jellyfin-only invite PDFs for Matt and Mikey (2026-12-02), same look as Joe's v2 (joe-pdf/joe.html).

argv: NAME CODEFILE OUTDIR. The invite code is read from CODEFILE (copied from the NUC's
~/sandbox/t-invite/out/code-NAME) and only written into the PDF, never printed. Covers: passkey setup (email
fallback), signing in to Jellyfin with "Sign in with ULTRANOVA", what they can see, and Fire TV via Quick
Connect (enabled 12-02 and checked: /QuickConnect/Initiate issues a 6-character code from outside).
Rendered with local Playwright, Letter size, backgrounds on.
"""
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

name, code = sys.argv[1], Path(sys.argv[2]).read_text().strip()
# Optional argv[4] = what they see (Josh 12-02: General only). Default: Matt/Mikey wording.
libs = sys.argv[4] if len(sys.argv) > 4 else "the General and Private libraries."
out = Path(sys.argv[3])
invite = f"https://example.com/auth/invite?c={code}"
css = (Path(__file__).parent.parent / "joe-pdf" / "joe.html").read_text(encoding="utf-8")
css = css[css.index("<style>"):css.index("</style>") + 8]

html = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>{name} - movies and shows</title>{css}
<style>.steps3{{display:grid;grid-template-columns:1fr 1fr 1fr;gap:.16in;margin-top:.08in}}
.steps3 .lk{{min-height:1.2in}}</style></head><body>
<section class="page">
  <div class="hero">
    <div class="tag">Personal invite</div>
    <h1>Movies and shows, {name}</h1>
    <p>You're invited to Jason's home media server. Watch on your phone, computer or Fire TV. No password needed.</p>
  </div>
  <div class="body">
    <div class="invite">
      <div class="k">Your invite link</div>
      <div class="link"><a href="{invite}">example.com/auth/invite?c={code}</a></div>
      <div class="note">Works once, for 14 days. Open it in Safari (iPhone) or Chrome (Android), not inside a text or Facebook window.</div>
    </div>

    <h2><span class="dot" style="background:#6A2FD0">1</span>Set up your sign-in (once)</h2>
    <div class="grid">
      <div class="card a"><h3>Plan A: passkey (best)</h3><ol>
        <li>Tap your invite link.</li><li>Tap <b>Create your passkey</b>.</li>
        <li>Approve with Face ID, fingerprint or PIN. Done.</li></ol></div>
      <div class="card b"><h3>Plan B: email link</h3><ol>
        <li>Passkey won't work? Tap <b>Use email instead</b>.</li>
        <li>Type your email, tap <b>Email me a link</b>.</li>
        <li>Open <b>"Your sign-in link"</b> on the same phone, tap <b>Sign in</b>.</li></ol></div>
    </div>

    <h2><span class="dot" style="background:#E2477A">2</span>Start watching</h2>
    <div class="card a"><ol>
      <li>Go to <b><a href="https://media.example.com">media.example.com</a></b>.</li>
      <li>Tap <b>Sign in with ULTRANOVA</b>. Your passkey (or email link) signs you in.</li>
      <li>Pick a movie or show. Add it to your home screen for one-tap access.</li></ol></div>

    <div class="stuck"><b>What you'll see:</b> {libs} You can watch and download
      to your own device, but nothing on the server can be changed or deleted. <b>Stuck?</b> "Link isn't valid"
      means it was used or expired: ask Jason for a new one. Anything else, text Jason.</div>
  </div>
  <div class="foot"><span>media.example.com</span><span>Page 1 of 2</span></div>
</section>

<section class="page">
  <div class="hero" style="padding-bottom:.4in">
    <div class="tag">Fire TV</div>
    <h1>Watch on the big screen</h1>
    <p>The TV gets a short code, your phone says yes. No typing passwords with a remote.</p>
  </div>
  <div class="body">
    <h2><span class="dot" style="background:#FF9A3D">3</span>Install the app</h2>
    <p>On the Fire TV, search <b>Jellyfin</b> in the app store and install it. When it asks for a server, enter
      <b>media.example.com</b>.</p>

    <h2><span class="dot" style="background:#2C8BD6">4</span>Sign in with Quick Connect</h2>
    <div class="steps3">
      <div class="lk l1"><div class="t">On the TV</div>
        <div class="d">Choose <b>Quick Connect</b>. The TV shows a 6-character code.</div></div>
      <div class="lk l2"><div class="t">On your phone</div>
        <div class="d">Open media.example.com, sign in, then tap your picture, then <b>Quick Connect</b>.</div></div>
      <div class="lk l3"><div class="t">Enter the code</div>
        <div class="d">Type the TV's code and tap <b>Authorize</b>. The TV signs in as you.</div></div>
    </div>

    <div class="stuck" style="margin-top:.3in"><b>Code expired?</b> Codes last a few minutes. Pick Quick Connect on
      the TV again for a fresh one. The same steps work on Roku, Android TV, Apple TV and game consoles with the
      Jellyfin app.</div>

    <h2><span class="dot" style="background:#1FA37A">5</span>Good to know</h2>
    <div class="help">
      <div><b>Your own account.</b> Your watch history and "continue watching" are yours alone.</div>
      <div><b>Missing something?</b> Text Jason a title you'd like and he'll see what he can do.</div>
    </div>
  </div>
  <div class="foot"><span>Enjoy the show.</span><span>Page 2 of 2</span></div>
</section></body></html>"""

out.mkdir(parents=True, exist_ok=True)
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 816, "height": 1056})
    pg.set_content(html)
    pg.pdf(path=str(out / f"{name}-media-invite.pdf"), format="Letter", print_background=True)
    b.close()
print("ok", name)
