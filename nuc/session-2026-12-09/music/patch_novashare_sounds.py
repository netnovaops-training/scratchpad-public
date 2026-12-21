#!/usr/bin/env python3
"""patch_novashare_sounds.py - Novashare "Send as Abyss" also takes sounds (2026-12-09).

Ticket P2-API-share-music-without-sso-through-novashare step 4: Novashare's share-target picker ("who is it for?")
offered "Send as Abyss" for photos and videos only, and Abyss's receiver dropped anything else. A song shared to
Novashare from a phone could not reach a Shareable Abyss link. Abyss already plays sounds on its links (verified live
12-09: guest phone, no account, song played; revoked link "has ended"). The older /sending page is not changed.
"""
H = "/home/user/nuc-homelab/"


def sub(path, old, new):
    s = open(H + path, encoding="utf-8").read()
    assert s.count(old) == 1, (path, old[:50], s.count(old))
    open(H + path, "w", encoding="utf-8").write(s.replace(old, new))


sub("intake/pick_js.py", "/^(image|video)\\//.test(", "/^(image|video|audio)\\//.test(")
sub("intake/pick_js.py", "'Photos and videos only.'", "'Photos, videos and sounds only.'")
sub("intake/pick_js.py", "plural(m.length, 'photo or video', 'photos and videos')",
    "plural(m.length, 'photo, video or sound', 'photos, videos and sounds')")
sub("intake/pick.py", "photos and videos up to 200 MB", "photos, videos and sounds up to 200 MB")
sub("abyss/static/send.js", "if (!/^(image|video)\\/[a-z0-9.+-]+$/i.test(f.type)) continue;",
    "if (!/^(image|video|audio)\\/[a-z0-9.+-]+$/i.test(f.type)) continue;")
sub("abyss/static/send.js", "only photos and videos; at most 20 files", "only photos, videos and sounds; at most 20 files")
print("patched")
