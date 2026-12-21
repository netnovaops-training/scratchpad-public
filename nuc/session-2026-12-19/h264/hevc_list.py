"""12-19 read-only: list non-H.264 video paths + sizes in Jellyfin General/Private from a copy of jellyfin.db."""
import sqlite3, sys
c = sqlite3.connect(sys.argv[1])
for path, codec, size in c.execute("""select b.Path, m.Codec, b.Size from BaseItems b join MediaStreamInfos m
        on m.ItemId=b.Id and m.StreamType=1 where (b.Path like '/media/general/%' or b.Path like '/media/private/%')
        and b.MediaType='Video' and m.Codec != 'h264' order by b.Size"""):
    print(f"{(size or 0)/1e6:8.1f} MB {codec:6} {path}")
