"""12-19: tally every Live TV channel (all sources, one per name, before the play test and the 800 cap) by genre,
plus Korean / other foreign-language counts, so the genre tabs follow what we actually have most of.
Run on the NUC from ~/nuc-homelab/livetv: python3 livetv_genre_tally.py
"""
import collections
import importlib.util
import re

sp = importlib.util.spec_from_file_location("m", "merge_livetv.py")
m = importlib.util.module_from_spec(sp)
sp.loader.exec_module(m)

KOREAN = re.compile(r"korea|k-?drama|k-?pop|kbs|mbc|sbs|jtbc|arirang|tvn\b|[가-힣]", re.I)
FOREIGN_WORDS = ("japan", "anime", "bollywood", "hindi", "india", "chinese", "china", "french", "france", "german",
                 "italia", "portug", "brasil", "brazil", "arab", "turk", "russia", "filipin", "tagalog", "vietnam",
                 "thai", "polish", "greek", "persian", "korea")

seen, genre, korean, foreign, raw_groups = set(), collections.Counter(), [], [], collections.Counter()
for src, m3u_url, guide_url, rewrite, keep in m.SOURCES:
    try:
        items, _ = m.parse_m3u(m.fetch(m3u_url).decode("utf-8", "replace"))
    except Exception as e:
        print("skip", src, type(e).__name__)
        continue
    for attrs, name, url in items:
        if not keep(attrs, name):
            continue
        name = m.clean_name(name)
        key = m.norm(name)
        if not key or key in seen or m.dropped(name, src):
            continue
        sgroup = attrs.get("group-title", "")
        g = m.group_for(src, sgroup, name)
        if g == "Drop":
            continue
        seen.add(key)
        genre[g] += 1
        text = f"{sgroup} {name} {attrs.get('tvg-language', '')} {attrs.get('tvg-country', '')}".lower()
        if KOREAN.search(text):
            korean.append(name)
        elif any(w in text for w in FOREIGN_WORDS):
            foreign.append(name)
        raw_groups[sgroup.split(":")[-1].strip().lower()[:30]] += 1

print(f"\n{len(seen)} unique channels\n\nGENRE TALLY (most first)")
for i, (g, n) in enumerate(genre.most_common(), 1):
    print(f"{i:2}. {g:22} {n}")
print(f"\nKorean: {len(korean)}  e.g. {korean[:12]}")
print(f"Other foreign (not Spanish): {len(foreign)}  e.g. {foreign[:12]}")
print("\nTop source group-titles:", raw_groups.most_common(40))
