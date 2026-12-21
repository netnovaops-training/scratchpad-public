"""Shorter page text for /home and /library: the 14 changed lines of the approved proposal
(reports/caveman-home-library-proposal.html; Jason 12-09: "a) all proposed lines"). Lines 12, 13, 16 were "keep".
Exact replacements, each asserted to match once; backups in ~/archive/2026-12-09/caveman/.
Line 8 differs from the proposal on purpose: "resting" is a status word the page logic reads (home_v2.py: GPU
"resting" never crashes a meteor), so only its detail text shrinks: "0 rpm, resting while the GPU is cool"."""
import pathlib, shutil

H = pathlib.Path.home()
W = H / "nuc-homelab/web/public/wall"
L = H / "nuc-homelab/web/public/library"
BK = H / "archive/2026-12-09/caveman"
BK.mkdir(parents=True, exist_ok=True)

EDITS = {
    W / "home.js": [
        ('"Allow location to see the weather where you are.', '"Allow location for local weather.'),
        ('"Connect your calendar to see today\'s events here.', '"Connect your calendar to see today\'s events.'),
        ('"Your calendar\'s sharing link (ICS)', '"Calendar link (ICS)'),
        ('"Proton: Settings, Calendars, Share, Share with anyone, copy the link. Google: the calendar\'s "\n'
         '      + "settings, Secret address in iCal format. Apple: share the calendar as Public, copy the link.");',
         '"Proton: Settings > Calendars > Share > Share with anyone, copy the link. Google: calendar "\n'
         '      + "settings > Secret address in iCal format. Apple: share as Public, copy the link.");'),
        ('"The link stays in this browser only. The server fetches your events when you open "\n'
         '      + "this page and keeps nothing. Treat the link like a password: anyone who has it can read this calendar, so "\n'
         '      + "use Disconnect on a shared computer.");',
         '"The link stays in this browser. The server fetches your events on each visit and keeps "\n'
         '      + "nothing. Anyone with the link can read the calendar, so use Disconnect on a shared computer.");'),
        ('"Only you and the people you allow see this part.', '"Only you and people you allow see this.'),
    ],
    W / "index.html": [
        ('Only you and the people you allow see this part.', 'Only you and people you allow see this.'),
        ('Only you see this page. Each light is checked from the server once a minute.',
         'Only you see this page. Each light refreshes every minute.'),
        ('Weather by <a href="https://open-meteo.com/">Open-Meteo</a>. Your city for the weather: <a href="https://db-ip.com">IP Geolocation by DB-IP</a>, used under <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>. Your address is looked up and dropped, never kept.',
         'Weather: <a href="https://open-meteo.com/">Open-Meteo</a>. City from your address: <a href="https://db-ip.com">IP Geolocation by DB-IP</a> (<a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>); the address is never kept.'),
    ],
    H / "learning-src/home_v2.py": [
        ('"line": "Connect your calendar to see today\'s events here."', '"line": "Connect your calendar to see today\'s events."'),
        ('"line": "Photos you are in will show here once the gallery is ready. Safe-for-work photos only."',
         '"line": "Your photos show here once the gallery is ready (safe-for-work only)."'),
        ('"Round trip from the NUC over Tailscale, measured every minute."', '"Round trip from the NUC over Tailscale, every minute."'),
        ('"zero-RPM mode while the GPU is cool"', '"while the GPU is cool"'),
    ],
}
LIB = [
    ("books anyone with a sign-in can read, right here, page by page. Tap a book to open it.",
     "books for anyone signed in. Tap one to read it."),
    ('<a href="lend/">The lending shelf</a>: books people here bought, lent one reader at a time.',
     '<a href="lend/">Lending shelf</a>: books people here bought, lent to one reader at a time.'),
]
for f in (H / "learning-src/library_page.py", L / "index.html", L / "index-family.html"):
    EDITS[f] = LIB

for f, pairs in EDITS.items():
    s = f.read_text()
    for a, b in pairs:
        assert s.count(a) == 1, (f.name, a[:60], s.count(a))
        s = s.replace(a, b)
    shutil.copy2(f, BK / (f.parent.name + "__" + f.name))
    f.write_text(s)
    print("ok", f.relative_to(H), len(pairs))
