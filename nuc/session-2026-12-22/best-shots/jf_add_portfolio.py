import json, os, urllib.request, urllib.parse
K = os.environ["JELLYFIN_API_KEY"]; B = "http://127.0.0.1:8096"
def call(method, path, body=None):
    r = urllib.request.Request(B + path, json.dumps(body).encode() if body is not None else None, method=method,
                               headers={"Authorization": f"MediaBrowser Token=\"{K}\"", "Content-Type": "application/json"})
    with urllib.request.urlopen(r, timeout=60) as f: return f.read()
names = [v["Name"] for v in json.loads(call("GET", "/Library/VirtualFolders"))]
if "Portfolio" in names: print("exists")
else:
    opts = {"EnableRealtimeMonitor": True, "EnableInternetProviders": False, "SaveLocalMetadata": False,
            "LocalMetadataReaderOrder": ["Nfo"], "MetadataSavers": [], "EnableChapterImageExtraction": False,
            "ExtractChapterImagesDuringLibraryScan": False, "EnableTrickplayImageExtraction": False,
            "PathInfos": [{"Path": "/media/photo-share/Portfolio"}],
            "TypeOptions": [{"Type": "Movie", "MetadataFetchers": [], "ImageFetchers": []}]}
    q = urllib.parse.urlencode({"name": "Portfolio", "collectionType": "movies", "refreshLibrary": "true"})
    call("POST", "/Library/VirtualFolders?" + q, {"LibraryOptions": opts}); print("added")
