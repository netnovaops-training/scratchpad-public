"""For held files with no byte twin (RAWs and 'converted-dupes' JPGs): is there a kept photo with the same name stem in
the same folder in Photos (the JPG the RAW was converted to / replaced by)? Also lists the kept sizes for a few."""
import collections, os

H_ROOT = "/volume1/homes/jay/_photo-hold-2026-12-01/"
kept = collections.defaultdict(list)
for line in open("/tmp/photo-sizes.tsv", encoding="utf-8", errors="surrogateescape"):
    k, s, p = line.rstrip("\n").split("\t", 2)
    if k == "P":
        d, b = os.path.split(p)
        kept[(d, os.path.splitext(b)[0].lower())].append((b, int(s)))
res = collections.Counter(); bad = []
for p in open("/tmp/photo-nosize.txt", encoding="utf-8", errors="surrogateescape").read().split("\n"):
    if not p:
        continue
    sub, rest = p[len(H_ROOT):].split("/", 1)
    orig = "/volume1/homes/jay/" + rest
    d, b = os.path.split(orig)
    stem = os.path.splitext(b)[0].lower()
    hit = kept.get((d, stem), [])
    hit = [h for h in hit if h[0] != b]
    key = sub + ":" + ("kept-same-name" if hit else "NO-kept-same-name")
    res[key] += 1
    if not hit and len(bad) < 10:
        bad.append(p[len(H_ROOT):])
print(dict(res))
print("examples with no kept same-name photo:")
for b in bad:
    print("  ", b)
