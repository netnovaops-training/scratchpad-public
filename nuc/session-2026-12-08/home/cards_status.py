"""Print each home card's title, status and first detail from the owner's me.json (12-08 outage check).
Run on the NUC: python3 cards_status.py"""
import glob
import json

f = sorted(glob.glob("/home/user/nuc-homelab/web/public/wall/me/*.json"))[0]
d = json.load(open(f, encoding="utf-8"))
for c in d["cards"]:
    det = (c.get("items") or [{}])[0].get("detail", "")
    print(c["title"].ljust(18), c["status"].ljust(8), str(det)[:60])
