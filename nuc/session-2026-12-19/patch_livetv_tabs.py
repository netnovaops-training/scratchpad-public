"""12-19 (Jason): genre tabs follow the channel count. Adds Korean and Foreign groups (checked before the
source's own group-title, so a Korean movie channel lands in Korean, not Movies), orders the groups by how many
channels each has in tonight's list (most first, Entertainment last), and writes out/genre_tally.txt nightly.
Run on the NUC: python3 patch_livetv_tabs.py ~/nuc-homelab/livetv/merge_livetv.py
"""
import sys
from pathlib import Path

p = Path(sys.argv[1])
s = p.read_text()
assert "PRIORITY_GROUPS" not in s, "already patched"

# 1. Korean / Foreign groups, matched on the name (and group-title) before anything else except Drop.
anchor = "DISPLAY = ["
assert s.count(anchor) == 1
s = s.replace(anchor, '''# 12-19: matched on name + group-title BEFORE the source's own genre. "mbc masr" is Egyptian, not Korean.
PRIORITY_GROUPS = [
    ("Korean", ("korea", "k-drama", "kdrama", "k-pop", "kpop", "kocowa", "arirang", "kbs", "sbs", "mbc america",
                "mbc drama", "tvn")),
    ("Foreign", ("bollywood", "hindi", "tamil", "telugu", "punjabi", "japan", "chinese", "mandarin", "cantonese",
                 "french", "français", "francais", "german", "deutsch", "italia", "portugu", "brasil", "brazil",
                 "arab", "masr", "turk", "russia", "filipino", "tagalog", "pinoy", "vietnam", "thai", "polish",
                 "polska", "greek", "persian", "farsi", "urdu", "international")),
]
''' + anchor, 1)

# Korean/Foreign must exist in DISPLAY (used as the fallback order on ties).
s = s.replace('"Español",\n           "Entertainment"]', '"Español", "Korean", "Foreign",\n           "Entertainment"]', 1)
assert '"Korean", "Foreign"' in s, "DISPLAY tail not found"

old_gf = '''    g = g.split(":")[-1].strip()
'''
new_gf = '''    g = g.split(":")[-1].strip()
    both = f"{g} {name.lower()}"
    if not any(re.search(r"\\b" + re.escape(w), both) for w in GROUPS[0][1]):   # Drop still wins
        for gname, words in PRIORITY_GROUPS:
            if any(re.search(r"\\b" + re.escape(w), both) for w in words) and "anime" not in both:
                return gname
'''
assert s.count(old_gf) == 1, "group_for anchor"
s = s.replace(old_gf, new_gf)

# 2. Order the menu blocks by channel count, most first, Entertainment last.
old_sort = '''    chans.sort(key=lambda c: (DISPLAY.index(c["group"]), c["name"].lower()))
'''
new_sort = '''    count = {}
    for c in chans:
        count[c["group"]] = count.get(c["group"], 0) + 1
    # 12-19 Jason: biggest genre first (a tab per genre, sorted by how many channels it has); catch-all last.
    rank = {g: (g == "Entertainment", -n, DISPLAY.index(g)) for g, n in count.items()}
    chans.sort(key=lambda c: (rank[c["group"]], c["name"].lower()))
'''
assert s.count(old_sort) == 1
s = s.replace(old_sort, new_sort)

# 3. Nightly tally file next to the playlist.
old_save = '''    save("channels.m3u", write_m3u(chans))
'''
new_save = '''    save("channels.m3u", write_m3u(chans))
    save("genre_tally.txt", genre_tally(chans).encode())
'''
assert s.count(old_save) == 1
s = s.replace(old_save, new_save)

s = s.replace("def save(name, data):", '''def genre_tally(chans):
    """Plain-text list of genres by channel count with their channel-number blocks (12-19)."""
    first, count = {}, {}
    for c in chans:
        first.setdefault(c["group"], c["chno"])
        count[c["group"]] = count.get(c["group"], 0) + 1
    rows = [f"Live TV genres, {dt.date.today()}: {len(chans)} channels"]
    for i, g in enumerate(first, 1):
        rows.append(f"{i:2}. {g:22} {count[g]:4} channels  starts at {first[g]}")
    return "\\n".join(rows) + "\\n"


def save(name, data):''', 1)

p.write_text(s)
print("patched")
