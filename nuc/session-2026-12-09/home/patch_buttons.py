"""patch_buttons.py - P3-UI-start-page-buttons-tidy (/home plan part 7/7, 2026-12-09).

Ticket: remove Connect, Engine, Gym, Mama, Special; add notes, secrets, n8n, files, drop, grab, library, backlog.
Already true before this: Connect/Gym/Mama/Special gone; n8n (Automations), drop (Novashare), Library present;
backlog page was removed 12-06 (Jason), so no card. This patch: Engine Bay removed; Notes, Secrets, Files, Grab added
as owner-only cards (OWNER_APPS) with their health checks and icons. Addresses from Caddyfile.nuc.
Run on the NUC: python3 patch_buttons.py (backups in ~/backups/home-buttons-20261209/).
"""
import pathlib
import shutil

L = pathlib.Path.home() / "learning-src"
B = pathlib.Path.home() / "backups/home-buttons-20261209"
B.mkdir(parents=True, exist_ok=True)


def edit(name, pairs):
    p = L / name
    shutil.copy2(p, B / name)
    s = p.read_text()
    for old, new in pairs:
        assert s.count(old) == 1, (name, old[:60])
        s = s.replace(old, new)
    p.write_text(s)
    print("patched", name)


edit("home_cards.py", [
    ('    ("engine", "Dashboards", "Engine Bay", "SuperNova and the NUC, in detail.", "/engine", "#e8a33d"),\n',
     '    # 12-09 (P3-UI-start-page-buttons-tidy, Jason: remove Engine). Back: uncomment.\n'
     '    # ("engine", "Dashboards", "Engine Bay", "SuperNova and the NUC, in detail.", "/engine", "#e8a33d"),\n'),
])
edit("home_v2.py", [
    ('''    ("Administrative", "Automations", "n8n flows that run the house's chores.", "https://n8n.example.com/", "#ff9e6b"),
]''',
     '''    ("Administrative", "Automations", "n8n flows that run the house's chores.", "https://n8n.example.com/", "#ff9e6b"),
    # 12-09 (P3-UI-start-page-buttons-tidy, Jason): notes, secrets, files, grab. Addresses from Caddyfile.nuc.
    ("Administrative", "Notes", "Your notes, by date and topic.", "/jason/notes/", "#9fb7ff"),
    ("Administrative", "Secrets", "Keys and passwords, read from Proton Pass.", "/secrets/", "#c8a2ff"),
    ("Administrative", "Files", "The PC's files, from anywhere.", "/files/", "#7fd1c7"),
    ("Projects", "Grab", "Save a video or page for later.", "https://grab.example.com/", "#ffb86b"),
]'''),
    ('''    "/jason/android": PC, "/engine": PC,''',
     '''    "/jason/android": PC, "/engine": PC,
    # 12-09 new owner cards (secrets: the Pi service behind /secrets/; grab: its sign-in service answers)
    "/jason/notes/": NUC_WEB, "/secrets/": ("tcp", "100.64.0.11", 17743), "/files/": PC,
    "https://grab.": ("http", "http://127.0.0.1:8113/"),'''),
    ('''    "Automations": ("flow", "tool"),
}''',
     '''    "Automations": ("flow", "tool"),
    "Notes": ("doc", "paper"), "Secrets": ("shield", "void"), "Files": ("box", "paper"), "Grab": ("cloud", "tool"),
}'''),
])
