"""Before deleting _photo-hold-2026-12-01 (Jason 12-09: "a) yes, delete it"): independent re-check that held files
still have an identical copy in Photos. Input /tmp/photo-sizes.tsv (H|P, size, path from the NAS). Reports held
files with no same-size file in Photos (by kind), and writes /tmp/photo-sample.sh: md5 of 300 random held files vs
their same-size Photos candidates (run on the NAS). The RAW-converted ones are expected to have no twin: their
full-size JPG replaced them (RAWs held after conversion, 12-01)."""
import collections, os, random, shlex

P = collections.defaultdict(list); H = []
for line in open("/tmp/photo-sizes.tsv", encoding="utf-8", errors="surrogateescape"):
    k, s, p = line.rstrip("\n").split("\t", 2)
    (P[s].append(p) if k == "P" else H.append((s, p)))
nosize = [h for h in H if h[0] not in P]
kinds = collections.Counter(os.path.splitext(p)[1].lower() for _, p in nosize)
tops = collections.Counter(p.split("/_photo-hold-2026-12-01/")[1].split("/")[0] for _, p in nosize)
print("held:", len(H), "| no same-size twin in Photos:", len(nosize), round(sum(int(s) for s, _ in nosize) / 1e9, 1), "GB")
print("  by type:", kinds.most_common(8))
print("  by hold subfolder:", tops.most_common(8))
random.seed(10)
samp = random.sample([h for h in H if h[0] in P], 300)
with open("/tmp/photo-sample.sh", "w", encoding="utf-8", errors="surrogateescape") as f:
    for i, (s, p) in enumerate(samp):
        cands = " ".join(shlex.quote(c) for c in P[s][:6])
        f.write("h=$(md5sum " + shlex.quote(p) + " | cut -c1-32); ok=0; for c in " + cands
                + '; do [ "$(md5sum "$c" | cut -c1-32)" = "$h" ] && ok=1 && break; done; echo "' + str(i) + ' $ok"\n')
open("/tmp/photo-nosize.txt", "w", encoding="utf-8", errors="surrogateescape").write("\n".join(p for _, p in nosize) + "\n")
