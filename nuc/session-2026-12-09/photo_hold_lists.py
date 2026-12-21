"""Build the NUL-separated file lists for a full, read-only md5 run on the NAS (2026-12-10):
held files that have a same-size file in Photos, plus every Photos file whose size matches a held file.
The NAS then runs md5sum over both lists in the background (nohup), writing
/volume1/homes/jay/_photo-hold-verify/{held,photos}.md5. Next step (later): a held file may be deleted only if its
md5 appears in photos.md5."""
import collections

P = collections.defaultdict(list); H = []
for line in open("/tmp/photo-sizes.tsv", encoding="utf-8", errors="surrogateescape"):
    k, s, p = line.rstrip("\n").split("\t", 2)
    (P[s].append(p) if k == "P" else H.append((s, p)))
held = [p for s, p in H if s in P]
sizes = {s for s, _ in H}
photos = [p for s, lst in P.items() if s in sizes for p in lst]
for name, lst in (("held", held), ("photos", photos)):
    with open(f"/tmp/{name}.lst0", "wb") as f:
        f.write(b"\0".join(x.encode("utf-8", "surrogateescape") for x in lst) + b"\0")
print("held with size twin:", len(held), "| photos candidates:", len(photos))
