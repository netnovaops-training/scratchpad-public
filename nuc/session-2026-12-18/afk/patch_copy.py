"""AFK 12-18 better-writing pass on the relax settings copy (index.html, screen.js). Run in the app folder.
- Weather hint: "(night off: pick day)" said nothing a reader could act on.
- Location refused: the message named no way back (now: where to allow it, then try again).
- Start card: "Tap" only fits touch screens; "Tap or click" fits both.
"""
import sys
def sub(p, a, b):
    s = open(p, encoding="utf-8", newline="").read()
    if b in s:
        return
    if s.count(a) != 1:
        sys.exit(f"{p}: count {s.count(a)}: {a[:50]}")
    open(p, "w", encoding="utf-8", newline="").write(s.replace(a, b))
sub("index.html",
    "Outside scenes follow the live weather. With Choose weather on, they use the season, time and weather picked here (night off: pick day).",
    "Outside scenes follow the live weather. Turn on Choose weather to pick the season, time of day and weather yourself.")
sub("index.html", "Tap to turn on sound and music", "Tap or click to turn on sound and music")
sub("screen.js", '$("geo").textContent = "Location not allowed - live weather off";',
    '$("geo").textContent = "Location is blocked. Allow it for this site in your browser settings, then tap here again.";')
print("ok")
