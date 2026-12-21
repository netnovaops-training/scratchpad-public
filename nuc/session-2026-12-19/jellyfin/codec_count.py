"""12-19 read-only: videos per Jellyfin library folder and video codec, from a copy of jellyfin.db."""
import sqlite3, sys
c = sqlite3.connect(sys.argv[1])
q = """select b.Path, m.Codec, b.Size from BaseItems b join MediaStreamInfos m on m.ItemId=b.Id and m.StreamType=1
where b.Path like '/media/%' and b.MediaType='Video'"""
agg = {}
for path, codec, size in c.execute(q):
    lib = "/".join(path.split("/")[:3]); k = (lib, codec); n, s = agg.get(k, (0, 0)); agg[k] = (n + 1, s + (size or 0))
for (lib, codec), (n, s) in sorted(agg.items()): print(f"{lib:22} {str(codec):10} {n:6} files {s/1e9:8.1f} GB")
