"""12-17 part 3/3, first batch (Jason: "numbers ... and a log under the box so there's stats to see"): a context
source may now return {"n": int, "label": str, "log": [str, ...]} instead of one line; the tile shows the number and
up to 3 log lines (home.js 12-17 square tile). Media / Documents / Recipes / Listen / Reader upgraded here.
Media's old line showed a file id ("61ab5910-...-1_all_78317"): names that look like ids are skipped now."""
p = "/home/user/learning-src/home_v2.py"
s = open(p, encoding="utf-8").read()

def rep(a, b):
    global s
    assert s.count(a) == 1, a[:60]
    s = s.replace(a, b)

# Jellyfin: films + shows count, the 3 newest real names
rep('''def _ctx_jellyfin(tok):
    q = urllib.parse.urlencode({"SortBy": "DateCreated", "SortOrder": "Descending", "Limit": 1, "Recursive": "true",
                                "IncludeItemTypes": "Movie,Series"})
    d = _api(f"http://127.0.0.1:8096/Items?{q}", {"Authorization": f'MediaBrowser Token="{tok}"'})
    it = (d.get("Items") or [None])[0]
    return f"Latest added: {str(it.get('Name'))[:60]}" if isinstance(it, dict) and it.get("Name") else None
''', '''_IDLIKE = re.compile(r"^[0-9a-f]{6,}[-_][0-9a-f-]{8,}|^[0-9a-f]{24,}", re.I)   # 12-17: file ids are not names


def _ctx_jellyfin(tok):
    """12-17: films + shows, and the 3 newest by name (id-looking names skipped)."""
    h = {"Authorization": f'MediaBrowser Token="{tok}"'}
    c = _api("http://127.0.0.1:8096/Items/Counts", h)
    films, shows = int(c.get("MovieCount") or 0), int(c.get("SeriesCount") or 0)
    q = urllib.parse.urlencode({"SortBy": "DateCreated", "SortOrder": "Descending", "Limit": 12, "Recursive": "true",
                                "IncludeItemTypes": "Movie,Series"})
    names = [str(i.get("Name"))[:60] for i in (_api(f"http://127.0.0.1:8096/Items?{q}", h).get("Items") or [])
             if isinstance(i, dict) and i.get("Name") and not _IDLIKE.match(str(i.get("Name")))][:3]
    return {"n": films + shows, "label": f"films & shows ({films:,} / {shows:,})", "log": ["New: " + n for n in names]}
''')

# Paperless: total, today, to sort, newest title
rep('''    inbox = int(_api(base + "&is_in_inbox=true", h).get("count") or 0)
    return f"Today: {today:,} added \\u00b7 {total:,} total" + (f" \\u00b7 {inbox} to sort" if inbox else "")
''', '''    inbox = int(_api(base + "&is_in_inbox=true", h).get("count") or 0)
    new = _api("http://localhost:8000/api/documents/?page_size=1&ordering=-added&fields=id,title", h).get("results") or []
    log = [f"{today:,} added today"] + ([f"{inbox:,} to sort"] if inbox else [])
    log += ["Newest: " + str(new[0].get("title"))[:60]] if new and new[0].get("title") else []
    return {"n": total, "label": "documents", "log": log}   # 12-17: number + log (was one line)
''')

# Tandoor: count + 3 newest names
rep('''    d = _api(f"{base.rstrip('/')}/api/recipe/?page_size=1", {"Authorization": "Bearer " + tok})
    n = int(d.get("count") or 0)
    return f"{n:,} recipes" if n else None
''', '''    d = _api(f"{base.rstrip('/')}/api/recipe/?page_size=3&sort_order=-created_at", {"Authorization": "Bearer " + tok})
    n = int(d.get("count") or 0)
    names = [str(r.get("name"))[:60] for r in (d.get("results") or []) if isinstance(r, dict) and r.get("name")]
    return {"n": n, "label": "recipes", "log": ["New: " + x for x in names]} if n else None   # 12-17
''')

# Audiobookshelf: items across libraries + 3 newest
rep('''    libs = _api(f"{base.rstrip('/')}/api/libraries", {"Authorization": "Bearer " + tok}).get("libraries") or []
    newest = None
    for lib in libs[:4]:
        d = _api(f"{base.rstrip('/')}/api/libraries/{urllib.parse.quote(str(lib.get('id')))}/items?sort=addedAt&desc=1&limit=1",
                 {"Authorization": "Bearer " + tok})
        for it in d.get("results") or []:
            md = (it.get("media") or {}).get("metadata") or {}
            if md.get("title") and (newest is None or (it.get("addedAt") or 0) > newest[0]):
                newest = (it.get("addedAt") or 0, md["title"])
    return f"Newest: {str(newest[1])[:60]}" if newest else None
''', '''    libs = _api(f"{base.rstrip('/')}/api/libraries", {"Authorization": "Bearer " + tok}).get("libraries") or []
    total, newest = 0, []
    for lib in libs[:4]:
        d = _api(f"{base.rstrip('/')}/api/libraries/{urllib.parse.quote(str(lib.get('id')))}/items?sort=addedAt&desc=1&limit=3",
                 {"Authorization": "Bearer " + tok})
        total += int(d.get("total") or 0)
        for it in d.get("results") or []:
            md = (it.get("media") or {}).get("metadata") or {}
            if md.get("title"):
                newest.append((it.get("addedAt") or 0, str(md["title"])[:60]))
    newest.sort(reverse=True)
    return {"n": total, "label": "to listen to", "log": ["New: " + t for _, t in newest[:3]]} if total or newest else None   # 12-17
''')

# Reader: the 3 newest shared books as the log
rep('''        out["Reader"] = "Newest: " + shelf["shared"][0]["title"]
''', '''        out["Reader"] = {"n": None, "label": "", "log": ["New: " + b["title"][:60] for b in shelf["shared"][:3]]}   # 12-17
''')

# card build: a dict becomes stat + log, a string stays the ctx line
rep('''        if ctx:
            card["ctx"] = ctx          # v2.2 (T1005 part 1): one shared, non-personal line from the app itself
''', '''        if isinstance(ctx, dict):      # 12-17: number + log for the square tile
            if isinstance(ctx.get("n"), int):
                card["stat"] = {"n": ctx["n"], "label": str(ctx.get("label") or "")}
            log = [str(x) for x in (ctx.get("log") or []) if x][:6]
            if log:
                card["log"] = log
        elif ctx:
            card["ctx"] = ctx          # v2.2 (T1005 part 1): one shared, non-personal line from the app itself
''')
open(p, "w", encoding="utf-8").write(s)
print("ok")
