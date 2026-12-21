"""12-19 read-only: Jellyfin Live TV channels in a copy of jellyfin.db: total, repeated names, Hitchcock rows."""
import collections, sqlite3, sys
c = sqlite3.connect(sys.argv[1])
rows = c.execute("select Name, ExternalId, DateCreated from BaseItems where Type like '%LiveTvChannel'").fetchall()
print("channels in Jellyfin:", len(rows))
cnt = collections.Counter(r[0] for r in rows)
print("names used more than once:", sum(1 for n in cnt.values() if n > 1), "| extra rows:", sum(n - 1 for n in cnt.values() if n > 1))
for n, k in cnt.most_common(6): print(f"  {k:4} x {n}")
for r in rows:
    if "Hitchcock" in (r[0] or ""): print("  hitch", r[1], str(r[2])[:10])
