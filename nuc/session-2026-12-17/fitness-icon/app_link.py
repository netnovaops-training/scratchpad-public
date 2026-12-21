"""Workouts card opens the phone app on Android (Jason 12-17: "when clicking it opens the phone app rather than the
website version, they can be asked for the website version").
- home_v2.py: APP_LINKS name -> Android intent link; the card gets "app_href".
- home.js appTile: on Android only, a valid intent link becomes the tile's link and a small "Website" link is added
  under it. Chrome opens the app, or the website (browser_fallback_url) when the app is not installed. Computers
  and iPhones keep the website. The click animation already skips non-http links, so the intent goes straight through.
- home.css: the small link. index.html: bump ?v so phones fetch the new script/style.
All edits in place; backups in ~/archive/2026-12-17/."""
import pathlib
import shutil

A = pathlib.Path.home() / "archive/2026-12-17"
W = pathlib.Path.home() / "nuc-homelab/web/public/wall"
L = pathlib.Path.home() / "learning-src"


def edit(p, pairs, tag):
    """Replace each (old, new) once in file p (in place), after a backup; skip pairs already applied."""
    shutil.copy2(p, A / f"{p.name}.before-{tag}")
    t = p.read_text()
    for old, new in pairs:
        if new in t:
            continue
        if old not in t:
            raise SystemExit(f"{p.name}: anchor not found: {old[:60]!r}")
        t = t.replace(old, new, 1)
    with open(p, "r+") as f:
        f.seek(0)
        f.write(t)
        f.truncate()


INTENT = ("intent://open#Intent;scheme=sparkyfitnessmobile;package=com.SparkyApps.SparkyFitnessMobile;"
          "S.browser_fallback_url=https%3A%2F%2Ffitness.example.com%2F;end")
edit(L / "home_v2.py", [
    ("# name -> (icon id in the page's sprite, theme_hint for the card skin)\n",
     "# 12-17: cards that open a phone app on Android (home.js uses it only there; computers keep the website).\n"
     f"APP_LINKS = {{\"Workouts\": \"{INTENT}\"}}\n"
     "# name -> (icon id in the page's sprite, theme_hint for the card skin)\n"),
    ("        ctx = (extra.get(\"ctx\") or {}).get(name)\n",
     "        if name in APP_LINKS:\n            card[\"app_href\"] = APP_LINKS[name]\n"
     "        ctx = (extra.get(\"ctx\") or {}).get(name)\n"),
], "applink")
edit(W / "home.js", [
    ("    li.append(a); return li;\n  }\n",
     "    li.append(a);\n"
     "    // 12-17: on Android a card with an app link opens the phone app (Chrome falls back to the website if the app\n"
     "    // is missing); a small \"Website\" link stays under it. Only intent:// links of this exact shape are used.\n"
     "    if (/Android/i.test(navigator.userAgent) && typeof c.app_href === \"string\" &&\n"
     "        /^intent:\\/\\/[\\w.\\/-]*#Intent;[\\w.;=%-]+;end$/.test(c.app_href) && h) {\n"
     "      a.href = c.app_href; a.dataset.appLink = \"1\";\n"
     "      const w = el(\"a\", \"alt\", \"Website\"); w.href = h; li.append(w);\n"
     "    }\n"
     "    return li;\n  }\n"),
], "applink")
edit(W / "home.css", [
    (".app > span { min-width: 0; }\n",
     ".app > span { min-width: 0; }\n"
     "/* 12-17: the small \"Website\" link under a card that opens a phone app (Android) */\n"
     "li > a.alt { display: inline-block; margin: 6px 0 0 14px; padding: 6px 4px; font-size: .875rem; color: inherit; opacity: .8; }\n"),
], "applink")
edit(W / "index.html", [
    ('home.js?v=20261217a', 'home.js?v=20261217b'),
    ('home.css?v=20261209n', 'home.css?v=20261217a'),
], "applink")
print("ok")
