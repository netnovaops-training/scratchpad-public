#!/usr/bin/env python3
"""The "Your pages" tiles on /home, one file per person (Jason, 2026-11-04: everyone gets the new
/home, "but only will shape what they see ... explicit pages they already have access to").

Writes ~/nuc-homelab/web/public/wall/cards/<email>.json from the LIVE people.json (read from
auth-nuc each run, so a grant changed in the admin page shows within a minute). Caddy serves
/home/cards.json by rewriting to the file named by X-Auth-Email, the header forward_auth sets and
a browser cannot forge; /home/cards/* itself is refused, so nobody can ask for someone else's.

THE SAME RULE AS THE OLD LANDING /home (common/src/people.rs level_for): a card shows when the
account holds "app" or "app:<level>", or is unrestricted and the app is not EXPLICIT_ONLY.
CATALOG is landing's home_cards() as of 2026-11-04, minus the "Debug Found" card (that is this
page). Hiding a tile protects nothing: every path stays gated by forward_auth on its own.
Called from wall_snapshot.py once a minute; also runnable by hand: python3 home_cards.py
"""
import json
import os
import subprocess
from pathlib import Path

WALL = Path.home() / "nuc-homelab/web/public/wall"
OUT = WALL / "cards"
LANDING = Path.home() / "nuc-homelab/auth-data/landing.json"
EXPLICIT_ONLY = {"ex", "garden", "lgbt", "special", "grab", "backlog", "reviews", "secrets", "tickets", "todo"}
# (app that gates it, shelf, name, one line, link, accent)
CATALOG = [
    # 12-17 (Jason: "everyone joining getting access to the tour sites including me"): public sites, so no grant.
    ("", "Tour", "Vegas", "This week in Vegas.", "https://tour.example.com/vegas/", "#f2b84b"),
    ("", "Tour", "Capital", "This week in the Capital District.", "https://tour.example.com/capital/", "#7fb2ff"),
    ("", "Family & house", "Library", "Books to read here, the lending shelf, and listen-along.", "/library/", "#9FD3FF"),
    ("garden", "Family & house", "Garden Library", "Robin's garden guides, handbooks and catalogues.", "/garden/", "#7dc98f"),
    ("ex", "Family & house", "For each other", "Reading we picked for both of us.", "/us/", "#E45B9C"),
    ("read", "Family & house", "Reader", "Read EPUBs and PDFs; it remembers where you stopped.", "/read/", "#7dc98f"),
    ("", "Family & house", "Gallery", "The AI art as a slideshow: share, screensaver.", "https://gallery.example.com/", "#7fc8a9"),   # 12-17
    ("audiobookshelf", "Family & house", "Listen", "Documents read aloud in one of the house voices.", "/listen", "#c78af0"),
    ("fitness", "Family & house", "Workouts", "Track workouts, food, water and health.", "https://fitness.example.com/", "#e8584a"),  # 12-17 SparkyFitness
    ("recipe", "Family & house", "Recipes", "Everything we cook, searchable.", "/recipe/", "#e8894a"),
    ("todo", "Administrative", "Tickets", "Every ticket: what is next, in progress and done.", "/tickets/", "#f0c75e"),  # Jason 11-17: quick way to /todo; explicit grant only. 12-08: renamed To-do -> Tickets (Jason)
    ("money", "Administrative", "Money", "Actual Budget: your budget, accounts and spending.", "https://nuc.tail42aedd.ts.net:8443/", "#4fc79b"),  # 12-09: /money is a 404 on purpose (12-03, tailnet only)
    ("receipts", "Administrative", "Receipts", "Snap a receipt: kept, read, and matched to your budget.", "/receipts/", "#5fd6a1"),
    ("homebox", "Administrative", "Warranties", "What we own and when the cover runs out.", "https://homebox.example.com/", "#e8a35a"),
    ("paperless", "Administrative", "Documents", "Household paperwork, searchable by its text.", "/paperless/", "#b0885f"),
    ("pdf", "Administrative", "PDF tools", "Merge, split, compress and sign.", "/pdf/", "#e86a6a"),
    ("tools", "Administrative", "Utilities", "Converters, formatters, generators.", "/tools/", "#8fa3b8"),
    ("git", "Administrative", "Code", "Everything running here, and its history.", "/git/", "#7f9cf5"),
    ("portainer", "Administrative", "Containers", "Start, stop and inspect containers.", "/portainer/", "#38bdf8"),
    # 12-08: offline since 12-02 (Jason: "Put peewee down"); back: uncomment + its CHECKS line in home_v2.py
    ("tribute", "Projects", "The First Voice", "The radio tribute to Pee-Wee Harris.", "https://peewee.example.com/", "#e8a33d"),
    # 2026-11-24: Studio taken offline by Jason (Caddy answers 503). To bring it back, uncomment:
    # ("studio", "Projects", "Pee-Wee Studio", "Manage the tribute.", "https://studio.example.com/", "#c8452c"),
    ("git", "Projects", "Android", "The Android apps I've built.", "/jason/android", "#3ddc84"),
    # 12-09 (P3-UI-start-page-buttons-tidy, Jason: remove Engine). Back: uncomment.
    # ("engine", "Dashboards", "Engine Bay", "SuperNova and the NUC, in detail.", "/engine", "#e8a33d"),
    # 12-17 Jason: "Make music, cloud, office, watch, tor, torrent, peewee, help ... /kitchen, /game, /find, /reviews,
    # /portfolio, /learning" + Mom's and Casey's pages (owner + Jason). Cards follow the grants; @jason = Jason only.
    ("music", "Family & house", "Music", "Our music library, streamed.", "https://music.example.com/", "#ff7ab6"),
    ("kitchen", "Family & house", "Kitchen", "Add recipes, photos and steps to the cookbook.", "/kitchen/", "#e8a35a"),
    ("find", "Family & house", "Find", "One search box for recipes, workouts, documents and code.", "/find/", "#7fb2ff"),
    ("", "Family & house", "Learning", "Your lessons, one step at a time.", "/learning/", "#9ad17a"),
    ("", "Family & house", "Help", "Help lists: who to call and where to go.", "https://help.example.com/", "#f2b84b"),
    ("", "Family & house", "Game", "Sprout Pals, the phone game.", "/game/", "#7dc98f"),
    ("@mom", "Family & house", "Mom's page", "Mom's notes, lessons and links.", "/mom/", "#c78af0"),
    ("@casey", "Family & house", "Casey's page", "Casey's notes, lessons and her agent.", "/casey/", "#ff8fb1"),
    ("@jason", "Administrative", "Cloud", "Nextcloud: files, calendar and contacts.", "https://cloud.example.com/", "#38bdf8"),
    ("@jason", "Administrative", "Office", "Edit documents and spreadsheets.", "https://office.example.com/", "#5fa8e8"),
    ("@jason", "Administrative", "Tor", "Private browsing through the VPN.", "https://tor.example.com/", "#9b6bd6"),
    ("@jason", "Administrative", "Torrents", "Downloads through the VPN.", "https://torrent.example.com/", "#4fc79b"),
    ("portfolio", "Projects", "Portfolio", "The work I show people.", "/portfolio/", "#f0c75e"),
    ("@jason", "Projects", "Reviews", "Pull requests, alerts and forks to look at.", "/reviews/", "#e86a6a"),
    ("status", "Dashboards", "Watch", "Is everything up? The uptime checks.", "https://watch.example.com/", "#5fd6a1"),
    ("grafana", "Dashboards", "Log history", "Both machines' logs, searchable.", "/grafana/", "#f59e0b"),
]


def can_use(person: dict, app: str) -> bool:
    if app == "":  # pages open to everyone signed in (/library), no grant needed
        return True
    owners = {"@mom": "user5@example.com", "@casey": "guest-casey-3363a24b@invite.local"}   # 12-17 Jason: owner + you
    if app in owners:
        return (person.get("email") or "").strip().lower() in (owners[app], "user1@example.com")
    if app == "@jason":  # 12-17: Jason's own tools (Tor, torrents, Nextcloud, Office); no grant exists for these
        return (person.get("email") or "").strip().lower() == "user1@example.com"
    if app == "todo":  # 11-17: /todo is Jason's work list; a guest invite also had a todo grant, so name him
        return (person.get("email") or "").strip().lower() == "user1@example.com"
    if app == "money":  # 12-09: Actual Budget is tailnet-only and Jason's alone since 12-03 ("only allow me")
        return (person.get("email") or "").strip().lower() == "user1@example.com"
    if app == "receipts":  # 2026-11-07: whoever is on receipts_people.json (rolled out person by person)
        try:
            ok = json.loads((Path(__file__).parent / "receipts_people.json").read_text())["people"]
        except (OSError, ValueError, KeyError):
            ok = ["user1@example.com"]
        return (person.get("email") or "").strip().lower() in [e.lower() for e in ok]
    if app == "garden":   # the gardeners group: the grant, or the gardeners.json list (11-05, until the admin box exists)
        import garden_page
        return (person.get("email") or "").strip().lower() in garden_page.gardeners()
    for a in person.get("apps", []):
        if a == app or a.startswith(app + ":"):
            return True
    return bool(person.get("apps_unrestricted")) and app not in EXPLICIT_ONLY


HW_STATUS = Path.home() / "hwmon/hw-status.json"


def hardware_tile():
    """Jason's "Hardware" tile (2026-11-24): the worst item from ~/hwmon/hw_watch.py first, coloured by how bad.
    Jason only: it names drives and machines. None if the status file is missing."""
    import time
    try:
        st = json.loads(HW_STATUS.read_text())
    except (OSError, ValueError):
        return None
    items = st.get("items") or []
    probs = [i for i in items if i.get("sev", 0) > 0]
    if time.time() - st.get("at", 0) > 1800:
        line, accent = "Hardware watch is not updating (hw_watch.py).", "#f0c75e"
    elif probs:
        line = probs[0]["text"] + (f" (+{len(probs) - 1} more)" if len(probs) > 1 else "")
        accent = "#e86a6a" if st.get("level", 0) >= 2 else "#f0c75e"
    else:
        line = "All fans and drives normal. " + "; ".join(i["text"] for i in items[:2])
        accent = "#4fc79b"
    return {"name": "Hardware", "line": line, "href": "/grafana/d/hw-health/", "shelf": "Dashboards", "accent": accent}


def write_all() -> int:
    people = json.loads(subprocess.run(["docker", "exec", "auth-nuc", "cat", "/data/people.json"],
                                       capture_output=True, text=True, check=True, timeout=20).stdout)
    try:
        landing = json.loads(LANDING.read_text())
    except (OSError, ValueError):
        landing = {}
    OUT.mkdir(parents=True, exist_ok=True)
    keep = set()
    for p in people:
        email = (p.get("email") or "").strip().lower()
        if not email or "/" in email or email.startswith("."):
            continue
        tiles = []
        if landing.get(email):
            tiles.append({"name": "Your page", "line": "Your notes, cards and library.", "href": landing[email],
                          "shelf": "", "accent": "#FFD58A"})
        tiles += [{"name": n, "line": l, "href": h, "shelf": s, "accent": c}
                  for app, s, n, l, h, c in CATALOG if can_use(p, app)]
        if email == "user1@example.com":   # 2026-11-24: Hardware tile first (worst fan/drive/NAS item)
            hw = hardware_tile()
            if hw:
                tiles.insert(0, hw)
        name = f"{email}.json"
        tmp = OUT / f".{name}.tmp"
        tmp.write_text(json.dumps({"who": (p.get("name") or email.split("@")[0]).strip(), "tiles": tiles},
                                  separators=(",", ":")))
        os.replace(tmp, OUT / name)
        keep.add(name)
    for f in OUT.glob("*.json"):  # someone removed from the list loses their file
        if f.name not in keep:
            f.unlink()
    return len(keep)


if __name__ == "__main__":
    print("wrote", write_all(), "card files")
