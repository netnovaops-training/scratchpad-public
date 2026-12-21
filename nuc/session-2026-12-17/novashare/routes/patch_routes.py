"""Part 1/4 (12-17): /routes shows real folders, plain 'who' wording, and live dots for shelves and held folders."""
import pathlib
p = pathlib.Path("/home/user/nuc-homelab/intake/gateway.py"); s = p.read_text()
old_loop = s[s.index("    for kind, lib in dropconfig.LIBRARIES.items():"):s.index('    rows.append({"name": "Anything else"')]
new_loop = '''    import classify
    who = {"paperless": "people with Paperless", "recipe": "people with Recipes", "gym": "people with Gym",
           "read": "people with Reading"}
    for kind, lib in dropconfig.LIBRARIES.items():
        if "dest" in lib:   # the real folder; <person> stands for whoever shared it
            where = lib["dest"].format(pending=classify.PENDING_ROOT, person="<person>")
            base = lib["dest"].split("{person}")[0].format(pending=classify.PENDING_ROOT).rstrip("/")
        else:
            base = f"/srv/{lib.get('shelf')}"
            where = f"{base}/<person> (their own {lib.get('shelf')} shelf)"
        target = {"document": ("Paperless", "paperless-ngx (NAS Paperless/consume)", "mount:/srv/consume"),
                  "book": ("Kavita books", "kavita (NAS shelves)", "dir:" + base),
                  "comic": ("Kavita manga", "kavita", "dir:" + base),
                  "recipe": ("held for the recipe app", "pending folder", "dir:" + base),
                  "workout": ("held for the gym app", "pending folder", "dir:" + base)}.get(kind, (kind, "intake", None))
        g = lib.get("grant")
        rows.append({"name": kind.capitalize(), "match": f"classifier says {kind}", "send": target[0],
                     "computer": NUC, "container": target[1], "via": where, "grant": who.get(g, f"people with {g}"),
                     "check": target[2]})
'''
s = s.replace(old_loop, new_loop)
a = '''"computer": NUC, "container": "intake", "via": "/srv/unsorted", "grant": "-", "check": None})'''
assert s.count(a) == 1
s = s.replace(a, '''"computer": NUC, "container": "intake", "via": "/srv/unsorted", "grant": "anyone", "check": "dir:/srv/unsorted"})''')
a = '''    if name.startswith("mount:"):'''
s = s.replace(a, '''    if name.startswith("dir:"):            # a plain folder: green when it is there and writable
        d = name[4:]
        return "green" if os.path.isdir(d) and os.access(d, os.W_OK) else "red"
''' + a)
p.write_text(s); print("patched")
