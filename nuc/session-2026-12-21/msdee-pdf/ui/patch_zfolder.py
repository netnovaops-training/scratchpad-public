"""12-21 AFK (Jason: Zanetta's "Z" folder shows in Mom's and Jason's too; she sends paperwork from overseas to be
printed or saved at Mom's). Mom and Jason now also see the zanetta folder and Zanetta's print-list items.
Jason's own folder stays Jason + Zanetta only. Run on msdee in ~/print-dammit; idempotent."""
from pathlib import Path
def edit(fn, pairs):
    p = Path(fn); s = p.read_text()
    for a, b in pairs:
        if b in s: continue
        assert a in s, (fn, a[:60]); s = s.replace(a, b, 1)
    p.write_text(s)
edit("find.py", [('SEE = {"Mom": ("mom",), "Jason": ("mom", "jason"), "Zanetta": ("mom", "jason", "zanetta")}',
                  'SEE = {"Mom": ("mom", "zanetta"), "Jason": ("mom", "jason", "zanetta"), "Zanetta": ("mom", "jason", "zanetta")}')])
edit("app.py", [('see = {"Mom": {"Mom"}, "Jason": {"Mom", "Jason"}, "Zanetta": {"Mom", "Jason", "Zanetta"}}.get(me, {me})',
                 'see = {"Mom": {"Mom", "Zanetta"}, "Jason": {"Mom", "Jason", "Zanetta"}, "Zanetta": {"Mom", "Jason", "Zanetta"}}.get(me, {me})')])
print("patched")
