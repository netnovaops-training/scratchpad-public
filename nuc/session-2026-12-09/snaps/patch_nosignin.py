"""patch_nosignin.py - no sign-in pictures on tickets (2026-12-09).

Jason 12-09: "There is still my sign in page. I don't want to see that. I need to see what changed."
The NUC's Lighthouse runs signed out, so the home page and the gated apps photograph as the sign-in / landing page.
A capture is now shown only when it is the PC's signed-in copy, or a page that is public anyway. Hidden pictures stay
on disk (speed numbers are unchanged).
Run on the NUC: python3 patch_nosignin.py (backup tickets_app.py.bak-nosignin-20261209).
"""
import pathlib
import shutil

p = pathlib.Path.home() / "learning-src/tickets_app.py"
shutil.copy2(p, p.with_name(p.name + ".bak-nosignin-20261209"))
s = p.read_text()
pairs = [
    ('''def _shots(tid, key, page_snap, opened=None, closed=None):''',
     '''SIGNIN_PAGES = {"home", "signin"}   # signed out these show the landing / sign-in page, never the change


def _signin_pic(p, name):
    """True when capture p (shown as `name`) is a picture of the sign-in or landing page: signed out and either sent
    to /auth/ or one of SIGNIN_PAGES. The PC's signed-in copy (-signed) is never one."""
    if name.endswith("-signed"):
        return False
    try:
        r = json.loads(p.read_text())
    except (OSError, ValueError):
        return True
    return bool(r.get("signed_out_redirect")) or r.get("page") in SIGNIN_PAGES or "/auth/" in str(r.get("final_url", ""))


def _shots(tid, key, page_snap, opened=None, closed=None):'''),
    ('''        name, signed = _signed(p)
        if p.with_name(name + ".jpg").exists():
            r = json.loads(p.read_text())''',
     '''        name, signed = _signed(p)
        if p.with_name(name + ".jpg").exists() and not _signin_pic(p, name):   # 12-09: no sign-in pictures
            r = json.loads(p.read_text())'''),
    ('''        hist = [(st, p) for st, p in page_snap._page_hist(key) if p.with_name(_signed(p)[0] + ".jpg").exists()]''',
     '''        hist = [(st, p) for st, p in page_snap._page_hist(key) if p.with_name(_signed(p)[0] + ".jpg").exists()
                and not _signin_pic(p, _signed(p)[0])]'''),
]
for old, new in pairs:
    assert s.count(old) == 1, old[:60]
    s = s.replace(old, new)
p.write_text(s)
print("patched tickets_app.py")
