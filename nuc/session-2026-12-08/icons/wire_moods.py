"""12-08 batch 4: /home card pictures follow the card's status (Jason: "different emotions like action drama").
frantic = 3+ status changes in 30 min, drama = bad, busy = answers slower than 800 ms, action = other warn,
celebration = back to ok within 30 min (or, for To-do, a ticket closed in the last 60 min), calm = the rest. State per page address in ~/learning-src/state/home_moods.json (not public).
Run on the NUC; every edit checks its anchor once, so a changed file stops the script instead of guessing."""
from pathlib import Path
H = Path.home()


def once(p, old, new):
    s = p.read_text()
    assert s.count(old) == 1, (p.name, old[:60])
    p.write_text(s.replace(old, new))


v2 = H / "learning-src/home_v2.py"
# 1) the 5 owner extras get pictures too
once(v2, '''       "Android": "android", "Engine Bay": "engine", "Log history": "logs"}''',
     '''       "Android": "android", "Engine Bay": "engine", "Log history": "logs",
       "Your page": "home", "Abyss": "abyss", "Novashare": "novashare", "Media": "media", "Automations": "automations"}
# 12-08 batch 4: mood pictures. MOOD_STATE keeps, per page address, the last status and when it came back to ok.
MOOD_STATE = Path(__file__).parent / "state/home_moods.json"
CELEBRATE_S, TICKET_CELEBRATE_S = 1800, 3600
FLAP_S, FLAP_N, BUSY_MS = 1800, 3, 800   # frantic: 3+ status changes in 30 min; busy: answers slower than 800 ms
_MOOD = {}   # href -> mood for this cycle, filled by update_moods() before the cards are built


def mood_for(status, recovered_at, now, ms=None, flips=0):
    """status -> picture mood. Pure, so the rule is testable. Order matters: flapping beats everything (frantic),
    then down (drama), slow (busy, Jason 12-08), other warnings (action), back up after a fault (celebration)."""
    if flips >= FLAP_N:
        return "frantic"
    if status == "bad":
        return "drama"
    if ms is not None and ms > BUSY_MS and status in ("ok", "warn"):
        return "busy"
    if status == "warn":
        return "action"
    if status == "ok" and recovered_at and now - recovered_at < CELEBRATE_S:
        return "celebration"
    return "calm"


def update_moods(hrefs, status_of, now):
    """Work out every app's mood once per cycle; remember status changes in MOOD_STATE (atomic write)."""
    try:
        state = json.loads(MOOD_STATE.read_text())
    except (OSError, ValueError):
        state = {}
    try:
        closed = Path.home() / "nuc-homelab/tickets/closed"
        last_close = max((f.stat().st_mtime for f in closed.glob("P*.md")), default=0)
    except OSError:
        last_close = 0
    for h in hrefs:
        st, detail = status_of(h)
        n = re.search(r"([0-9]+) ms", detail or "")
        s = state.get(h) or {}
        if st == "ok" and s.get("s") in ("warn", "bad"):
            s["back"] = now
        if s.get("s") and s["s"] != st:
            s["flips"] = (s.get("flips") or []) + [now]
        s["flips"] = [t for t in (s.get("flips") or []) if now - t < FLAP_S]
        s["s"] = st
        state[h] = s
        m = mood_for(st, s.get("back"), now, int(n.group(1)) if n else None, len(s["flips"]))
        if h == "/tickets/" and st == "ok" and now - last_close < TICKET_CELEBRATE_S:
            m = "celebration"
        _MOOD[h] = m
    MOOD_STATE.parent.mkdir(exist_ok=True)
    tmp = MOOD_STATE.with_suffix(".tmp")
    tmp.write_text(json.dumps(state))
    os.replace(tmp, MOOD_STATE)''')
once(v2, '''        if name in ART:
            card["art"] = f"icons/{ART[name]}.webp"''',
     '''        if name in ART:
            mood = _MOOD.get(href, "calm")
            card["art"] = f"icons/{ART[name]}.webp" if mood == "calm" else f"icons/{ART[name]}-{mood}.webp"
            card["mood"] = mood''')
once(v2, '''    status_of = lambda h: res.get(repr(check_for(h)), ("unknown", "No check for this page yet"))  # noqa: E731
''', '''    status_of = lambda h: res.get(repr(check_for(h)), ("unknown", "No check for this page yet"))  # noqa: E731
    try:
        update_moods(hrefs, status_of, now)   # 12-08 batch 4: a failure here only means calm pictures
    except Exception as e:  # noqa: BLE001
        sys.stderr.write(f"home moods: {type(e).__name__}\\n")
''')

# 2) home.js: a missing mood file falls back to the calm picture, then to the sprite
js = H / "nuc-homelab/web/public/wall/home.js"
once(js, '''      im.onload = () => { g.replaceChildren(im); g.classList.add("art"); };''',
     r'''      im.onload = () => { g.replaceChildren(im); g.classList.add("art"); };
      im.onerror = () => { const calm = c.art.replace(/-(action|drama|celebration|busy|frantic)\.webp$/, ".webp");   // 12-08 moods
        if (calm !== c.art && !im.dataset.calm) { im.dataset.calm = "1"; im.src = calm; } };''')
print("wired moods")
