#!/usr/bin/env python3
"""v2.2 sandbox fixtures: jason22.json and family22.json from the v2.1 ones, plus the new cards with MADE-UP content
(no real note titles or book names). python make_fixtures22.py
  - notes (Jason: 3 open notes + a profile line; family: profile only), shelf (Jason: own; family: shared),
    photos placeholder moved to the new wording, ctx lines on Reader / Media / Documents / Listen / Recipes,
    day card with "endpoint": "wx" (serve.py answers wx: Jason = a visitor city, family = home)."""
import json
import time
from pathlib import Path

FIX = Path(__file__).resolve().parent / "fixtures"
NOW = int(time.time())
CTX = {"Reader": "Newest: The Lighthouse Keeper's Almanac", "Media": "Latest added: Night Train to Lisbon",
       "Documents": "3 documents to sort", "Listen": "Newest: A Short History of Rivers", "Recipes": "412 recipes"}
PHOTOS = {"id": "photos", "kind": "photos", "title": "Photos of you", "icon": "camera", "theme_hint": "warm",
          "status": "soon", "accent": "#ffb36b",
          "line": "Photos you are in will show here once the gallery is ready. Safe-for-work photos only.",
          "items": [], "updated": None}


def shelf(own, books):
    return {"id": "shelf", "kind": "shelf", "title": "Your shelf" if own else "New on the shelf", "icon": "book",
            "theme_hint": "paper", "status": "ok", "accent": "#7dc98f",
            "line": "Newest in your library" if own else "Newest in the shared library",
            "items": [{"label": t, "at": NOW - i * 86400 * 3} for i, t in enumerate(books)], "href": "/read/",
            "actions": [{"label": "Open the Reader", "href": "/read/"}], "updated": NOW}


def build(src, out, notes, sh):
    d = json.loads((FIX / src).read_text(encoding="utf-8"))
    cards = [c for c in d["cards"] if c["kind"] != "photos"]
    for c in cards:
        if c["kind"] == "day":
            c.update(endpoint="wx", home=True)
        if c["kind"] == "app" and c["title"] in CTX:
            c["ctx"] = CTX[c["title"]]
    extra = ([notes] if notes else []) + [sh, PHOTOS]
    d["cards"] = cards[:1] + extra + cards[1:]
    (FIX / out).write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    print("wrote", out, len(d["cards"]), "cards")


build("jason21.json", "jason22.json",
      {"id": "notes", "kind": "notes", "title": "Your notes", "icon": "doc", "theme_hint": "paper", "status": "ok",
       "accent": "#FFD58A", "href": "/jason/", "line": "3 open notes", "updated": NOW,
       "items": [{"label": "Questions for the network lab", "detail": "2026-11-21", "href": "/jason/"},
                 {"label": "Interview prep: subnetting drills", "detail": "2026-11-18", "href": "/jason/"},
                 {"label": "Ideas for the garden page", "detail": "2026-11-02", "href": "/jason/"}],
       "profile": [{"label": "Goal", "value": "Land a network or security role"}],
       "actions": [{"label": "Open your page", "href": "/jason/"}]},
      shelf(True, ["Packet Paths, Volume 2", "The Quiet Firewall", "Subnets by Hand", "A Field Guide to Logs"]))
build("family21.json", "family22.json",
      {"id": "notes", "kind": "notes", "title": "Your notes", "icon": "doc", "theme_hint": "paper", "status": "ok",
       "accent": "#FFD58A", "href": "/mom/", "line": None, "updated": NOW, "items": [],
       "profile": [{"label": "Interests", "value": "gardening, gospel music, quilting"}], "actions": []},
      shelf(False, ["The Lighthouse Keeper's Almanac", "Bread for Beginners", "Small Gardens, Big Harvests"]))
