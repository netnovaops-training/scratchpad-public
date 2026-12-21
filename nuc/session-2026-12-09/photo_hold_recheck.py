"""Re-check the sample misses from photo_hold_verify.py against EVERY same-size Photos file (the first pass tried 6)."""
import collections, shlex

P = collections.defaultdict(list); H = {}
for line in open("/tmp/photo-sizes.tsv", encoding="utf-8", errors="surrogateescape"):
    k, s, p = line.rstrip("\n").split("\t", 2)
    if k == "P":
        P[s].append(p)
    else:
        H[p] = s
lines = open("/tmp/photo-sample.sh", encoding="utf-8", errors="surrogateescape").read().splitlines()
miss = [int(l.split()[0]) for l in open("/tmp/photo-sample.out") if l.split()[1] == "0"]
with open("/tmp/photo-9.sh", "w", encoding="utf-8", errors="surrogateescape") as f:
    for i in miss:
        p = shlex.split(lines[i].split(" | cut")[0][len("h=$(md5sum "):])[0]
        c = P[H[p]]
        f.write("h=$(md5sum " + shlex.quote(p) + " | cut -c1-32); ok=0; for c in " + " ".join(shlex.quote(x) for x in c)
                + '; do [ "$(md5sum "$c" | cut -c1-32)" = "$h" ] && ok=1 && break; done; echo "'
                + str(i) + " cands=" + str(len(c)) + ' $ok"\n')
print(len(miss), "to recheck")
