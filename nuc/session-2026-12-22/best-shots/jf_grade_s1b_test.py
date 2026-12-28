"""S1b: grade write on 3 real items of the Jason-only Photos library; originals restored at the end."""
import json, os, time, urllib.request
BASE = "http://127.0.0.1:8096"
def api(m, p, b=None):
    r = urllib.request.Request(BASE + p, method=m, data=json.dumps(b).encode() if b is not None else None,
        headers={"Authorization": f'MediaBrowser Token="{os.environ["JELLYFIN_API_KEY"]}"', "Content-Type": "application/json"})
    with urllib.request.urlopen(r, timeout=60) as x:
        t = x.read(); return json.loads(t) if t else None
uid = next(u["Id"] for u in api("GET", "/Users") if u["Policy"]["IsAdministrator"])
lib = next(v for v in api("GET", "/Library/VirtualFolders") if v["Name"] == "Photos")
its = api("GET", f"/Items?ParentId={lib['ItemId']}&Recursive=true&IncludeItemTypes=Photo&Limit=3&Fields=Tags")
print("types ok, total photos", its["TotalRecordCount"])
ids = [x["Id"] for x in its["Items"]]
F="Tags,LockedFields,Genres,Overview,ProviderIds,People,Studios,Taglines,DateCreated,PremiereDate,ProductionYear,SortName,OriginalTitle,Path"
def one(i): return api("GET", f"/Items?ids={i}&Fields={F}")["Items"][0]
orig = {i: one(i) for i in ids}
def show(tag):
    for i in ids:
        d = one(i)
        print(tag, i[:8], d.get("CommunityRating"), d.get("Tags"), d.get("LockData"), d.get("LockedFields"), flush=True)
try:
    for n, i in enumerate(ids):
        d = json.loads(json.dumps(orig[i]))
        d["CommunityRating"] = [5, 3, 1][n]; d["Tags"] = (d.get("Tags") or []) + [f"Grade-{'ACF'[n]}"]
        d["LockedFields"] = sorted(set(d.get("LockedFields") or []) | {"Tags"}); d["LockData"] = True
        api("POST", f"/Items/{i}", d)
    show("written")
    for i in ids:
        api("POST", f"/Items/{i}/Refresh?Recursive=false&metadataRefreshMode=FullRefresh&imageRefreshMode=None&replaceAllMetadata=true&replaceAllImages=false")
    time.sleep(40); show("after-full-refresh")
    print("filter Grade-A", api("GET", f"/Items?ParentId={lib['ItemId']}&Recursive=true&Tags=Grade-A")["TotalRecordCount"])
    print("filter rating>=4", api("GET", f"/Items?ParentId={lib['ItemId']}&Recursive=true&IncludeItemTypes=Photo&MinCommunityRating=4&Limit=0")["TotalRecordCount"])
finally:
    for i in ids:
        api("POST", f"/Items/{i}", orig[i])
    show("restored")
