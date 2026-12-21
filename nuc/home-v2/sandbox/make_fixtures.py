#!/usr/bin/env python3
"""Fake per-person me.json files for the sandbox (no real names, emails, to-dos or numbers).
Writes sandbox/fixtures/{jason,family,guest}.json in the generator's contract (generator/home_v2.py).
One app is down and one machine runs warm on purpose, so the screenshots show those states too."""
import json
import time
from pathlib import Path

NOW = int(time.time())
OUT = Path(__file__).parent / "fixtures"


def app(name, line, shelf, href, accent, icon, hint, status="ok", detail="Online, 12 ms"):
    return {"id": "app-" + name.lower().replace(" ", "-"), "kind": "app", "title": name, "line": line, "shelf": shelf,
            "href": href, "status": status, "accent": accent, "icon": icon, "theme_hint": hint,
            "items": [{"label": "Status", "detail": detail}], "updated": NOW}


DAY = {"id": "day", "kind": "day", "title": "Clifton Park", "status": "ok", "size": "wide", "accent": "#ffb36b",
       "icon": "cloud-sun", "theme_hint": "sky", "updated": NOW,
       "now": {"temp": 41, "feels": 36, "word": "Partly cloudy"},
       "hours": [{"t": f"{h:02d}:00", "temp": t, "icon": i, "rain": r} for h, t, i, r in
                 [(15, 42, "cloud-sun", 5), (16, 41, "cloud", 10), (17, 39, "cloud", 20), (18, 37, "rain", 45),
                  (19, 36, "rain", 50), (20, 35, "cloud", 20)]],
       "sun": {"rise": "06:58", "set": "16:25"},
       "items": [{"label": "High", "value": 44, "unit": "°"}, {"label": "Low", "value": 31, "unit": "°"},
                 {"label": "Rain", "value": 50, "unit": "%"}, {"label": "Wind", "value": 9, "unit": " mph"},
                 {"label": "Sunset", "value": "16:25"}]}
PHOTOS = {"id": "photos", "kind": "photos", "title": "Recent photos", "icon": "camera", "theme_hint": "warm",
          "status": "soon", "accent": "#ffb36b", "line": "Synology Photos thumbnails will show here.", "items": [], "updated": None}
NOVA = {"id": "novashare", "kind": "novashare", "title": "Novashare", "icon": "share", "theme_hint": "focus", "status": "ok",
        "accent": "#b388ff", "line": "Online, 3 ms", "href": "https://drop.example.invalid/",
        "items": [{"label": "Waiting for you", "value": None, "detail": "Count comes with the relay"}], "updated": NOW}


def machine(mid, name, role, rows, status, accent):
    return {"id": "machine-" + mid, "kind": "machine", "title": name, "line": role, "status": status, "icon": "server",
            "theme_hint": "health", "accent": accent, "href": "/engine", "updated": NOW,
            "items": [{"label": l, "value": v, "unit": u, "status": s} for l, v, u, s in rows]}


APPS_ALL = [
    app("Your page", "Your notes, cards and library.", "Yours", "/sample/", "#FFD58A", "home", "warm"),
    app("Library", "Books to read here, the lending shelf, and listen-along.", "Family & house", "/library/", "#9FD3FF", "book", "paper"),
    app("Garden Library", "Garden for All: guides, handbooks and catalogues.", "Family & house", "/garden/", "#7dc98f", "leaf", "garden"),
    app("Listen", "Documents read aloud in one of the house voices.", "Family & house", "/listen", "#c78af0", "headphones", "cinema"),
    app("Recipes", "Everything we cook, searchable.", "Family & house", "/recipe/", "#e8894a", "pot", "kitchen", detail="Online, 99.9% of the last day"),
    app("Media", "Films and shows on Jellyfin.", "Family & house", "https://media.example.invalid/", "#ff6b6b", "film", "cinema"),
    app("To-do", "The work list: what is next, tick it off, add new items.", "Administrative", "/todo/", "#f0c75e", "check", "focus"),
    app("Money", "Actual Budget: your budget, accounts and spending.", "Administrative", "/money", "#4fc79b", "wallet", "finance"),
    app("Receipts", "Snap a receipt: kept, read, and matched to your budget.", "Administrative", "/receipts/", "#5fd6a1", "receipt", "finance"),
    app("Warranties", "What we own and when the cover runs out.", "Administrative", "https://homebox.example.invalid/", "#e8a35a", "shield", "paper"),
    app("Documents", "Household paperwork, searchable by its text.", "Administrative", "/paperless/", "#b0885f", "doc", "paper",
        status="bad", detail="Not answering"),
    app("PDF tools", "Merge, split, compress and sign.", "Administrative", "/pdf/", "#e86a6a", "pdf", "tool"),
    app("Code", "Everything running here, and its history.", "Administrative", "/git/", "#7f9cf5", "code", "code"),
    app("The First Voice", "The radio tribute to Pee-Wee Harris.", "Projects", "https://peewee.example.invalid/", "#e8a33d", "radio", "cinema"),
    app("Abyss", "One-time, view-only links that burn after opening.", "Projects", "https://abyss.example.invalid/", "#ff8a3d", "eye", "void"),
    app("Novashare", "Send a file anywhere: it lands in the right app.", "Projects", "https://drop.example.invalid/", "#b388ff", "share", "focus"),
    app("Engine Bay", "SuperNova and the NUC, in detail.", "Dashboards", "/engine", "#e8a33d", "gauge", "health",
        status="warn", detail="Slow to answer (1820 ms)"),
    app("Log history", "Both machines' logs, searchable.", "Dashboards", "/grafana/", "#f59e0b", "logs", "code"),
]

jason = {"v": 2, "at": NOW, "who": "Jason", "role": "owner", "theme": "horizon",
         "alert": {"level": 0, "text": "All good. Everything's running."},
         "cards": [DAY,
                   {"id": "todo", "kind": "todo", "title": "Up next", "icon": "check", "theme_hint": "focus", "status": "ok",
                    "accent": "#f0c75e", "size": "tall", "line": "128 open, 14 marked P1", "href": "/todo/", "updated": NOW,
                    "actions": [{"label": "Open the list", "href": "/todo/"}],
                    "items": [{"label": "T0101", "detail": "Sample item: tidy the shared folders on every computer", "href": "/todo/#T0101"},
                              {"label": "T0102", "detail": "Sample item: check last night's backups finished", "href": "/todo/#T0102"},
                              {"label": "T0103", "detail": "Sample item: move the photo library to one place, no duplicates", "href": "/todo/#T0103"},
                              {"label": "T0104", "detail": "Sample item: write the home page notes", "href": "/todo/#T0104"}]},
                   {"id": "abyss", "kind": "abyss", "title": "Abyss", "icon": "eye", "theme_hint": "void", "status": "ok",
                    "accent": "#ff8a3d", "line": "Your one-time links, last 24 hours", "href": "https://abyss.example.invalid/",
                    "items": [{"label": "Waiting", "value": 2}, {"label": "Opened", "value": 1}, {"label": "Burned", "value": None}],
                    "updated": NOW},
                   NOVA,
                   machine("supernova", "SuperNova", "the PC, with the RTX 4070",
                           [("CPU", 34, "%", "ok"), ("Memory", 88, "%", "warn"), ("GPU", 12, "%", "ok"), ("Temperature", 47, "°C", "ok"),
                            ("Disk C", 46, "%", "ok"), ("Disk D", 19, "%", "ok")], "warn", "#f2b441"),
                   machine("nuc", "NUC", "the server: sign-in, notes, files",
                           [("CPU", 18, "%", "ok"), ("Memory", 61, "%", "ok"), ("Temperature", 52, "°C", "ok"),
                            ("Disk System", 41, "%", "ok"), ("Disk Vault", 63, "%", "ok")], "ok", "#5fd3a6"),
                   machine("pi", "Pi", "the always-on helper",
                           [("CPU", 7, "%", "ok"), ("Memory", 39, "%", "ok"), ("Temperature", None, "°C", "unknown"),
                            ("Disk SD card", 22, "%", "ok")], "ok", "#5fd3a6"),
                   {"id": "hardware", "kind": "hardware", "title": "Hardware", "status": "ok", "accent": "#9fd3ff", "icon": "chip",
                    "line": "Sample card in the shared contract (the other job's card renders like this).",
                    "items": [{"label": "Fans", "value": 1180, "unit": "rpm"}, {"label": "Drives", "value": 6},
                              {"label": "UPS", "value": None, "detail": "not reporting"}], "updated": NOW - 900},
                   {"id": "calendar", "kind": "calendar", "title": "Calendar", "icon": "calendar", "theme_hint": "focus",
                    "status": "soon", "accent": "#9fd3ff", "line": "No calendar is connected yet.", "items": [], "updated": None},
                   PHOTOS] + APPS_ALL}

FAMILY_APPS = {"Your page", "Library", "Listen", "Recipes", "Media", "Money", "Warranties", "Documents", "PDF tools", "The First Voice"}
family = {"v": 2, "at": NOW, "who": "Sam", "role": "family", "theme": "grove",
          "cards": [DAY, PHOTOS, NOVA] + [a for a in APPS_ALL if a["title"] in FAMILY_APPS]}
guest = {"v": 2, "at": NOW, "who": "Alex", "role": "guest", "theme": "harbor",
         "cards": [DAY] + [a for a in APPS_ALL if a["title"] in {"Your page", "Library", "Recipes", "PDF tools"}]}

# Fans & temps (2026-11-24): a card the generator built from real Prometheus readings (fans-card.json, made on the
# NUC with home_v2.fans_card(home_v2.hw_readings(), now)); hardware numbers only, no names or serials.
# The live generator puts it right after the day card while it is red (a broken card floats up).
FANS = OUT / "fans-card.json"
if FANS.exists():
    jason["cards"].insert(1, {**json.loads(FANS.read_text(encoding="utf-8")), "updated": NOW})

OUT.mkdir(exist_ok=True)
for n, d in (("jason", jason), ("family", family), ("guest", guest)):
    (OUT / f"{n}.json").write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
print("fixtures written:", sorted(p.name for p in OUT.glob("*.json")))
