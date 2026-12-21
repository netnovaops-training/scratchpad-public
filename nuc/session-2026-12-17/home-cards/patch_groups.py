"""12-17 (Jason: "grouped by type of data like music, media, entertainment, cooking, reading, free utilities"): app
tiles are grouped by what they hold, in one fixed order, for everyone and both themes. Was: Family & house /
Administrative / Projects / Dashboards from the catalog. An app missing here keeps its catalog shelf, after the rest."""
p = "/home/user/learning-src/home_v2.py"
s = open(p, encoding="utf-8").read()
a = "    for shelf, name, line, href, accent in tiles:\n        st, detail = status_of(href)\n"
assert s.count(a) == 1
s = s.replace(a, "    tiles.sort(key=lambda t: GROUP_RANK.get(GROUP.get(t[1], t[0] or \"Yours\"), len(GROUP_ORDER)))   # 12-17 by type\n" + a, 1)
a = '"title": name, "line": LINE.get(name, line), "shelf": shelf or "Yours", "href": href,'
assert s.count(a) == 1
s = s.replace(a, '"title": name, "line": LINE.get(name, line), "shelf": GROUP.get(name, shelf or "Yours"), "href": href,')
a = "# v2.2: Jason's order for every person: weather, apps, notes/profile, shelf, (the rest), photos, metrics last.\n"
assert s.count(a) == 1
s = s.replace(a, '''# 12-17: app tiles grouped by type (Jason), in this order. Keys are tile titles.
GROUP_ORDER = ["Yours", "Tour", "Reading", "Music", "Media & entertainment", "Cooking", "Health", "Family",
               "Money & papers", "Free tools", "Projects", "Dashboards"]
GROUP_RANK = {g: i for i, g in enumerate(GROUP_ORDER)}
GROUP = {"Your page": "Yours", "Vegas": "Tour", "Capital": "Tour",
         **dict.fromkeys(["Library", "Garden Library", "For each other", "Reader", "Listen", "Learning"], "Reading"),
         "Music": "Music",
         **dict.fromkeys(["Media", "Gallery", "Game"], "Media & entertainment"),
         **dict.fromkeys(["Recipes", "Kitchen"], "Cooking"),
         "Workouts": "Health",
         **dict.fromkeys(["Mom's page", "Casey's page", "Find", "Help"], "Family"),
         **dict.fromkeys(["Money", "Receipts", "Warranties", "Documents", "PDF tools"], "Money & papers"),
         **dict.fromkeys(["Utilities", "Office", "Notes", "Files", "Secrets", "Cloud", "Novashare", "Abyss", "Grab",
                          "Tor", "Torrents", "Automations"], "Free tools"),
         **dict.fromkeys(["Tickets", "The First Voice", "Android", "Portfolio", "Reviews", "Code", "Containers"], "Projects"),
         **dict.fromkeys(["Watch", "Log history"], "Dashboards")}


''' + a)
open(p, "w", encoding="utf-8").write(s)
print("ok")
