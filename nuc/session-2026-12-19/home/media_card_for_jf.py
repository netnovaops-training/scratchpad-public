"""media_card_for_jf.py (2026-12-19): show the Jellyfin "Media" card to everyone granted Jellyfin (jf), not only Jason.

Jason: Robin Lee has Jellyfin but no card ("Can it be put in entertainment"). Moves Media from home_v2.OWNER_APPS to
home_cards.CATALOG with grant "jf". Its context line (newest titles across ALL libraries, Private too) stays owner-only.
Run on the NUC in ~/learning-src: python3 - < media_card_for_jf.py. Backups: *.before-media-card-1219.
"""
from pathlib import Path

p = Path("home_cards.py")
t = p.read_text()
music = '    ("music", "Family & house", "Music", "Our music library, streamed.", "https://music.example.com/", "#ff7ab6"),\n'
assert t.count(music) == 1
t = t.replace(music, music + '    ("jf", "Family & house", "Media", "Films and shows on Jellyfin.", '
              '"https://media.example.com/", "#ff6b6b"),   # 12-19 Jason: anyone granted Jellyfin, not owner-only\n')
p.write_text(t)

p = Path("home_v2.py")
t = p.read_text()
own = '    ("Family & house", "Media", "Films and shows on Jellyfin.", "https://media.example.com/", "#ff6b6b"),\n'
assert t.count(own) == 1
t = t.replace(own, "")
c = '        ctx = (extra.get("ctx") or {}).get(name)\n'
assert t.count(c) == 1
t = t.replace(c, c + '        if name == "Media" and role != "owner":   # 12-19: newest titles span every library (Private too)\n'
              '            ctx = None\n')
p.write_text(t)
print("edited")
