"""12-18 Jason: "a card ... on everyone's card so that everyone can see it" for the /screen screensaver.

Adds a "Screensaver" card to home_cards.CATALOG with no grant (app "" = anyone signed in; the gallery host's
gate already lets every house sign-in through to /screen). home_v2.py gets its glyph, picture (reuses the
Gallery icons) and group. Edits in place (same inode); backups *.bak-screen-1218 made by the caller.
Run on the NUC from ~/learning-src: python3 add_screen_card.py
"""
def edit(fn, pairs):
    s = open(fn).read()
    for a, b in pairs:
        assert s.count(a) == 1, (fn, a[:40], s.count(a))
        s = s.replace(a, b)
    with open(fn, "r+") as f:
        f.seek(0); f.write(s); f.truncate()

g = '"https://gallery.example.com/", "#7fc8a9"),   # 12-17\n'
edit("home_cards.py", [(g, g + '    ("", "Family & house", "Screensaver", "Living scenes and AI art for any screen, with weather and radio.", '
                           '"https://gallery.example.com/screen/", "#8fb8a8"),   # 12-18 Jason: on everyone\'s /home (gate: any house sign-in)\n')])
edit("home_v2.py", [('"Gallery": ("image", "cinema"), ', '"Gallery": ("image", "cinema"), "Screensaver": ("film", "cinema"), '),
                    ('ART = {"Gallery": "gallery", ', 'ART = {"Gallery": "gallery", "Screensaver": "gallery", '),
                    ('["Media", "Gallery", "Game"]', '["Media", "Gallery", "Screensaver", "Game"]')])
print("ok")
