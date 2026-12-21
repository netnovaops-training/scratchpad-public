"""12-08 batch 5 (Jason: "All the other containers" = a live line on every other /home card; skip Money/Receipts).
Adds read-only, counts-only line makers to home_v2.py and hooks them into app_context() with the usual cached()
(any failure = no line). Lines are shared by everyone who sees the card, so nothing personal, no names, no paths.
  Containers  "24 running · 0 unhealthy · 2 stopped"   docker ps -a (60 s)
  Code        "Today: N commits"                        Gitea bare repos via docker exec (600 s)
  Log history "Today: N errors"                         Loki count_over_time({level="error"}) since midnight (300 s)
  Engine Bay  "CPU 12% · 48 °C"                         Prometheus node_cpu / node_hwmon on host nuc (60 s)
  Warranties  "8 items · 1 ending in 30 days"           Homebox SQLite copied (db + wal + shm) to /tmp/hbro (1800 s)
  Abyss       "N shares live"                           ~/abyss-data/albums/*/album.json with "share": true (300 s)
Not done: Novashare (intake log has no clean "delivered" line), Library (would repeat Reader's line), Automations
(n8n is on the PC, no key here), Recipes (needs a Tandoor key in Pass), Money/Receipts (Jason: skip).
Run on the NUC in ~/learning-src; the anchor is checked once."""
from pathlib import Path

v2 = Path.home() / "learning-src/home_v2.py"
s = v2.read_text()
old = '''    t = cached("tickets-today", 120, tickets_today)   # 12-08: Jason, "the tickets going in and closed", today only
    if t:
        out["Tickets"] = t
    return out
'''
new = '''    t = cached("tickets-today", 120, tickets_today)   # 12-08: Jason, "the tickets going in and closed", today only
    if t:
        out["Tickets"] = t
    for title, key, secs, fn in CARD_LINES:   # 12-08 batch 5: "All the other containers"
        v = cached(key, secs, fn)
        if v:
            out[title] = v
    return out


def _midnight_s():
    lt = time.localtime()
    return lt.tm_hour * 3600 + lt.tm_min * 60 + lt.tm_sec


def line_containers():
    r = subprocess.run(["docker", "ps", "-a", "--format", "{{.State}}|{{.Status}}"], capture_output=True, text=True,
                       timeout=8, check=True)
    rows = [x.split("|", 1) for x in r.stdout.splitlines() if "|" in x]
    run = sum(1 for st, _ in rows if st == "running")
    sick = sum(1 for st, d in rows if st == "running" and "unhealthy" in d)
    stop = sum(1 for st, _ in rows if st in ("exited", "dead", "created"))
    return f"{run} running \\u00b7 {sick} unhealthy \\u00b7 {stop} stopped"


def line_code():
    sh = ("n=0; for r in /data/git/repositories/*/*.git; do "
          "c=$(git --git-dir=\\"$r\\" rev-list --all --count --since=midnight 2>/dev/null || echo 0); n=$((n+c)); done; echo $n")
    r = subprocess.run(["docker", "exec", "-u", "git", "nuc-homelab-gitea-1", "sh", "-c", sh], capture_output=True,
                       text=True, timeout=8, check=True)
    n = int(r.stdout.strip() or 0)
    return f"Today: {n} commit{'s' if n != 1 else ''}"


def _prom_one(q):   # not _prom: home_v2 already has one (line ~865) that returns a list
    d = _api("http://127.0.0.1:9090/api/v1/query?" + urllib.parse.urlencode({"query": q}), {})
    res = (d.get("data") or {}).get("result") or []
    return float(res[0]["value"][1]) if res else None


def line_engine():
    cpu = _prom_one('100 - avg(rate(node_cpu_seconds_total{mode="idle",host="nuc"}[5m])) * 100')
    temp = _prom_one('max(node_hwmon_temp_celsius{host="nuc"})')
    parts = ([f"CPU {cpu:.0f}%"] if cpu is not None else []) + ([f"{temp:.0f} \\u00b0C"] if temp is not None else [])
    return " \\u00b7 ".join(parts) or None


def line_logs():
    q = 'sum(count_over_time({level="error"}[%ds]))' % max(60, _midnight_s())
    d = _api("http://127.0.0.1:3100/loki/api/v1/query?" + urllib.parse.urlencode({"query": q}), {})
    res = (d.get("data") or {}).get("result") or []
    n = int(float(res[0]["value"][1])) if res else 0
    return f"Today: {n:,} error{'s' if n != 1 else ''}"


def line_warranties():
    import sqlite3
    tmp = Path("/tmp/hbro")
    tmp.mkdir(exist_ok=True)
    for f in ("homebox.db", "homebox.db-wal", "homebox.db-shm"):   # WAL too, or recent changes are missing
        subprocess.run(["docker", "cp", f"homebox:/data/{f}", str(tmp / f)], capture_output=True, timeout=8)
    c = sqlite3.connect(str(tmp / "homebox.db"))
    try:
        base = ("from entities e join entity_types t on t.id = e.entity_type_entities "
                "where t.is_location = 0 and coalesce(e.archived, 0) = 0")
        items = c.execute("select count(*) " + base).fetchone()[0]
        soon = c.execute("select count(*) " + base + " and coalesce(e.lifetime_warranty, 0) = 0 and "
                         "date(e.warranty_expires) between date('now') and date('now', '+30 days')").fetchone()[0]
    finally:
        c.close()
    if not items:   # 12-08: Homebox holds 8 locations and no items yet
        return "No items added yet"
    return f"{items} item{'s' if items != 1 else ''} \\u00b7 {soon} ending in 30 days"


def line_abyss():
    n = 0
    for f in (Path.home() / "abyss-data/albums").glob("*/album.json"):
        try:
            n += bool(json.loads(f.read_text()).get("share"))
        except (OSError, ValueError):
            continue
    return f"{n} share{'s' if n != 1 else ''} live"


CARD_LINES = [("Containers", "line-containers", 60, line_containers), ("Code", "line-code", 600, line_code),
              ("Log history", "line-logs", 300, line_logs), ("Engine Bay", "line-engine", 60, line_engine),
              ("Warranties", "line-warranties", 1800, line_warranties), ("Abyss", "line-abyss", 300, line_abyss)]
'''
assert s.count(old) == 1, s.count(old)
v2.write_text(s.replace(old, new))
print("card lines wired")
