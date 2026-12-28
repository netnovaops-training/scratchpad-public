import json, os, sys, urllib.request
H = {"Authorization": "MediaBrowser Token=\"%s\"" % os.environ["JELLYFIN_API_KEY"]}
def get(p, m="GET"):
    with urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8096" + p, method=m, headers=H, data=b"" if m == "POST" else None), timeout=60) as f:
        b = f.read(); return json.loads(b) if b else None
lib = [v for v in get("/Library/VirtualFolders") if v["Name"] == "Portfolio"][0]
print("lib", lib["ItemId"], lib["Locations"], lib.get("RefreshStatus"), lib.get("RefreshProgress"))
if sys.argv[1:] == ["refresh"]:
    get("/Items/%s/Refresh?Recursive=true&MetadataRefreshMode=FullRefresh&ImageRefreshMode=FullRefresh" % lib["ItemId"], "POST"); print("refresh sent")
for t in get("/ScheduledTasks"):
    if t["State"] != "Idle": print("task", t["Name"], t["State"], t.get("CurrentProgressPercentage"))
it = get("/Items?ParentId=%s&Recursive=true&Fields=Overview,Tags,Genres,Taglines,Studios" % lib["ItemId"])["Items"]
for i in it: print(i["Type"], i["Id"], i["Name"], i.get("Genres"), i.get("Tags"), i.get("Taglines"), i.get("CommunityRating"), i.get("CriticRating"), (i.get("Overview") or "")[:50], list(i.get("ImageTags", {})), len(i.get("BackdropImageTags") or []))
