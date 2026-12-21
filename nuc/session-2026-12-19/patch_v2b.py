"""12-19 merge_livetv v2b: name cleanup, Anime + Holiday groups, display order (News first, Kids near the end)."""
p = "merge_livetv.py"; s = open(p, encoding="utf-8").read()
def rep(a, b):
    global s
    assert s.count(a) == 1, a[:70]
    s = s.replace(a, b)
rep(r'''not re.search(r"\[(geo-blocked|not 24/7)\]", name, re.I)),''',
    r'''not re.search(r"\[[^\]]*(geo-blocked|not 24/7)", name, re.I)),''')
rep(r'''    return re.sub(r"\s*\((\d{3,4}p|sd|hd)\)\s*$", "", name, flags=re.I).strip()''',
    r'''    name = re.sub(r"\s*\((\d{3,4}p|sd|hd|united states|us)\)", "", name, flags=re.I)
    name = re.sub(r"\s*\[[^\]]*\]", "", name)          # "[FAST]" and other bracket notes
    return re.sub(r"\s+(SD|HD|4K|UHD)$", "", name).strip()''')
rep(r'''    n = re.sub(r"\b(hd|tv|channel|the|network|by [a-z]+)\b", "", n)''',
    r'''    n = re.sub(r"\b(hd|sd|4k|uhd|tv|channel|the|network|by [a-z]+)\b", "", n)''')
rep('''    ("Movies", ("movie", "film", "cinema", "holiday", "romance", "thriller")),''',
    '''    ("Holiday & Fireplace", ("christmas", "xmas", "mistletoe", "fireplace", "yule", "holiday")),
    ("Anime", ("anime", "crunchyroll", "naruto", "boruto", "one piece", "inuyasha", "dragon ball", "sailor moon")),
    ("Movies", ("movie", "film", "cinema", "romance", "thriller", "cine")),''')
rep('''    ("Documentaries", ("doc", "biograph", "learning", "explor", "curiosity")),''',
    '''    ("Documentaries", ("doc", "biograph", "learning", "explor", "curiosity", "discovery")),''')
rep('''GENERIC = (''', '''# Display order of the number blocks (match order above is different: Kids must match before News etc.).
DISPLAY = ["News", "Movies", "Action", "Westerns", "Sci-Fi & Horror", "Drama", "True Crime", "Comedy",
           "Game Shows", "Reality", "Documentaries", "History & Science", "Nature & Animals", "Sports",
           "Food & Home", "Travel & Outdoors", "Music", "Anime", "Holiday & Fireplace", "Kids & Family", "Español",
           "Entertainment"]
GENERIC = (''')
rep('''    order = [g for g, _ in GROUPS]
    chans.sort(key=lambda c: (order.index(c["group"]), c["name"].lower()))''',
    '''    chans.sort(key=lambda c: (DISPLAY.index(c["group"]), c["name"].lower()))''')
open(p, "w", encoding="utf-8").write(s)
import importlib.util
spec = importlib.util.spec_from_file_location("m", p); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
assert set(m.DISPLAY) == {g for g, _ in m.GROUPS} - {"Drop"}
for n in ["Boomerang (United States)", "Cartoon Network (United States) (720p) [Not 24/7;Geo-blocked]", "Bloomberg Originals SD", "365BLK [FAST]"]:
    print(repr(m.clean_name(n)), m.norm(m.clean_name(n)))
for n in ["Pluto TV Anime", "Always Christmas", "Discovery Channel", "Todo Cine", "Festive Fireplace"]:
    print(n, "->", m.group_for("x", "General", n))
