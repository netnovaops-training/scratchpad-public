"""jf_grade_s1_test.py (2026-12-22, best-shots S1): does a grade pushed into Jellyfin through its API survive a rescan?

Builds a scratch library "zz-grade-test" (3 symlinks under ~/jf-photo-share/zz-grade-test -> /media/photos/<rel>,
admin-only because jellyfin_sync.py grants only named libraries), writes CommunityRating + Tag "Grade-X" + locks on
each item, then forces (a) a library scan and (b) a full metadata refresh with replaceAllMetadata, and reads the
fields back after each. Finally removes the library and the folder. Prints only item ids, field values and statuses.
Run on the NUC: ~/bin/pass run --env-file ~/jf-sync/jf.refs -- python3 jf_grade_s1_test.py REL1 REL2 REL3
"""
import json, os, shutil, sys, time, urllib.parse, urllib.request

BASE = "http://127.0.0.1:8096"
NAME = "zz-grade-test"
DIR = os.path.expanduser(f"~/jf-photo-share/{NAME}")
CPATH = f"/media/photo-share/{NAME}"


def api(method, path, body=None):
    req = urllib.request.Request(BASE + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Authorization": f'MediaBrowser Token="{os.environ["JELLYFIN_API_KEY"]}"',
                                          "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        t = r.read()
        return json.loads(t) if t else None


def items(lib_id):
    return api("GET", f"/Items?ParentId={lib_id}&Recursive=true&IncludeItemTypes=Photo&Fields=Tags,LockedFields,Path")["Items"]


def show(tag, uid, ids):
    for i in ids:
        d = api("GET", f"/Users/{uid}/Items/{i}")
        print(tag, i[:8], "rating", d.get("CommunityRating"), "tags", d.get("Tags"), "locked", d.get("LockData"),
              d.get("LockedFields"), flush=True)


def main(rels):
    uid = next(u["Id"] for u in api("GET", "/Users") if u["Policy"]["IsAdministrator"])
    os.makedirs(DIR, exist_ok=True)
    for r in rels:
        link = os.path.join(DIR, os.path.basename(r))
        if not os.path.lexists(link):
            os.symlink(f"/media/photos/{r}", link)
    q = urllib.parse.urlencode({"name": NAME, "collectionType": "homevideos", "paths": CPATH, "refreshLibrary": "true"})
    api("POST", f"/Library/VirtualFolders?{q}", {"LibraryOptions": {}})
    lib = None
    try:
        for _ in range(60):
            time.sleep(5)
            lib = next((v for v in api("GET", "/Library/VirtualFolders") if v["Name"] == NAME), None)
            if lib and len(items(lib["ItemId"])) >= len(rels):
                break
        found = items(lib["ItemId"])
        print("items", len(found), flush=True)
        ids = [x["Id"] for x in found]
        for n, i in enumerate(ids):
            d = api("GET", f"/Users/{uid}/Items/{i}")
            d["CommunityRating"] = [5, 3, 1][n % 3]
            d["Tags"] = [t for t in d.get("Tags", []) if not t.startswith("Grade-")] + [f"Grade-{'ACF'[n % 3]}",
                                                                                        "Subject-test"]
            d["LockedFields"] = sorted(set(d.get("LockedFields") or []) | {"Tags", "CommunityRating"})
            d["LockData"] = True
            api("POST", f"/Items/{i}", d)
        show("after-write", uid, ids)
        api("POST", f"/Items/{lib['ItemId']}/Refresh?Recursive=true&metadataRefreshMode=Default")  # this library only
        time.sleep(45)
        show("after-scan", uid, ids)
        for i in ids:
            api("POST", f"/Items/{i}/Refresh?metadataRefreshMode=FullRefresh&imageRefreshMode=Default"
                        f"&replaceAllMetadata=true&replaceAllImages=false")
        time.sleep(30)
        show("after-full-refresh", uid, ids)
        tagged = api("GET", f"/Items?ParentId={lib['ItemId']}&Recursive=true&Tags=Grade-A")["TotalRecordCount"]
        print("filter Tags=Grade-A count", tagged, flush=True)
    finally:
        if lib:
            api("DELETE", f"/Library/VirtualFolders?name={urllib.parse.quote(NAME)}&refreshLibrary=false")
        shutil.rmtree(DIR, ignore_errors=True)
        print("cleanup done; library gone:", not any(v["Name"] == NAME for v in api("GET", "/Library/VirtualFolders")))


if __name__ == "__main__":
    main(sys.argv[1:])
