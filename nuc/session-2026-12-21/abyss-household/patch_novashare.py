"""patch_novashare.py - household (SSO) accounts get Share only -> Encrypted direct on the Novashare front door
(Jason 12-21). Files go to Abyss /d/send?from=novashare (abyss-direct), same postMessage handoff. Jason keeps
the full How choice via /new. Backups: ~/archive/2026-12-21/<name>.before-household."""
import pathlib, shutil
I = pathlib.Path.home() / "nuc-homelab" / "intake"
ARC = pathlib.Path.home() / "archive" / "2026-12-21"
def edit(name, pairs):
    p = I / name
    a = ARC / (name + ".before-household")
    if not a.exists():
        shutil.copy2(p, a)
    s = p.read_text()
    for old, new in pairs:
        assert s.count(old) == 1, (name, old[:70], s.count(old))
        s = s.replace(old, new)
    p.write_text(s)

edit("pick.py", [(
'''def _own_live(''',
'''def direct_url(person: str) -> str | None:
    """Abyss's https origin for ANY signed-in person (Jason 12-21: household accounts may send encrypted direct
    shares through abyss-direct /d/send), else None."""
    import atomic_ui
    u = atomic_ui.ABYSS_URL
    return u if person and re.match(r"^https://[A-Za-z0-9.-]+(:[0-9]{1,5})?$", u) else None


def _own_live(''')])

edit("portal_v2.py", [
('''    abyss = html.escape(pick.abyss_url(person or "") or "", quote=True)''',
 '''    abyss = html.escape(pick.abyss_url(person or "") or "", quote=True)
    direct = html.escape(pick.direct_url(person or "") or "", quote=True)'''),
('''data-abyss="{abyss}">''', '''data-abyss="{abyss}" data-direct="{direct}">''')])

edit("portal_v2_share.py", [
('''chosen / finish. It does anything only for Jason: data-abyss is set only for the admin (pick.abyss_url), because only
Jason can make Abyss links. Everyone else keeps the old flow (pick = save).''',
 '''chosen / finish. Jason (data-abyss, pick.abyss_url) gets every way to share via Abyss /new. Household accounts
(data-direct, pick.direct_url; Jason 12-21 "1 yes") get Share only -> Encrypted direct via abyss-direct /d/send.
No data-direct (not signed in) = the old flow (pick = save).'''),
('''  const ABYSS = main.dataset.abyss || '';''',
 '''  const ABYSS = main.dataset.abyss || '', DIRECT = main.dataset.direct || '';
  const BASE = ABYSS || DIRECT;                             // the Abyss origin the handoff talks to'''),
('''    const w = window.open(ABYSS + '/new?from=novashare&how=' + how + (how === 'direct' ? '&auto=1' : ''), 'abyss');''',
 '''    const w = window.open(ABYSS ? ABYSS + '/new?from=novashare&how=' + how + (how === 'direct' ? '&auto=1' : '')
                                : DIRECT + '/d/send?from=novashare', 'abyss');'''),
('''      if (e.origin !== ABYSS || e.source !== w''', '''      if (e.origin !== BASE || e.source !== w'''),
('''        w.postMessage({type: 'abyss-files', files: out}, ABYSS, out.map((f) => f.buffer));''',
 '''        w.postMessage({type: 'abyss-files', files: out}, BASE, out.map((f) => f.buffer));'''),
('''    ...HOWS.map(([h, t, s], i) => big(i ? 'how' : 'primary how', t, s, () => toAbyss(files, h))));''',
 '''    ...HOWS.slice(0, ABYSS ? HOWS.length : 1).map(([h, t, s], i) => big(i ? 'how' : 'primary how', t, s, () => toAbyss(files, h))));'''),
('''    if (!ABYSS) return chosenSave(files);''', '''    if (!BASE) return chosenSave(files);'''),
('''           big('how', 'Share only', 'Not saved in your library. Pick how next.', () => howPick(files, again))),''',
 '''           ABYSS ? big('how', 'Share only', 'Not saved in your library. Pick how next.', () => howPick(files, again))
                 : big('how', 'Share only', 'Encrypted direct, not saved. They download it once, within 1 hour.', () => toAbyss(files, 'direct'))),'''),
('''    if (!ABYSS || !files.length''', '''    if (!BASE || !files.length'''),
])
print("novashare patched")
