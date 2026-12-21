"""add_items.py - add T1094-T1101 (Vegas/Capital app ideas, Jason 2026-11-28) right after the T1092 item. Idempotent."""
import re
p = "/home/user/nuc-homelab/TODO-ALL.md"
s = open(p, encoding="utf-8").read()
if "**T1094**" in s:
    raise SystemExit("already added")
NEW = """- [ ] **T1094** [P1][2h][feature][wanted][medium][rec] Vegas page redesign go-live: one city template (marquee + slot reels), even pills, Days/Time/Good for/Kind filters, weather strip, install sheet
  Where: D:/scratchpad/nuc/session-2026-11-28/vegas-ongoing/ (city.tpl.html, build_city.py); previews claude.ai artifacts "Vegas Slot Week", "Vegas Desert and Neon", "Capital District Week"
  Do: After Jason's review of the 3 previews: make the live index.html from city.tpl.html (fetch events/ongoing/news/weather.json, Leaflet map, self-hosted Bungee + Atkinson Hyperlegible), weather.json from api.weather.gov daily, add the 5 free museum/wildlife/college items to ongoing.json, Playwright chromium + webkit, swap with backup.
- [ ] **T1095** [P1][2h][feature][wanted][medium] Daily news-to-events: vegas_news.py also reads each event story, checks the link, pulls date/time/place, keeps a rolling vegas_news_events.json the Wednesday pull merges
  Do: Design approved in chat 11-28 (6 steps): JSON-LD Event first, then date-phrase regex, venue list; status verified/unclear/dead; re-check links daily; unclear ones go to Jason's Wednesday email, never the page.
- [ ] **T1096** [P2][2h][feature][wanted][medium] Install as an app (PWA): manifest, icons, service worker, Install button, Web Push notifications
  Found: iPhone push only works after Add to Home Screen (iOS 16.4+); Android Chrome shows a real Install prompt. The 11-28 preview has the install sheet only.
- [ ] **T1097** [P2][2h][feature][wanted][hard] Sign-in with a passkey for Mom and friends + profile (chosen name, profile photo), behind the existing sign-in (see T1045)
- [ ] **T1098** [P2][2h][feature][wanted][hard] Went-there check: GPS dwell at a venue + next-day "how was it? 1-5" email, fed to Hermes to recommend more like it
  Found: a web page/PWA cannot read GPS in the background on iPhone or Android (only while open). Options: (a) check-in while the page is open, (b) the free open-source OwnTracks app posting to the NUC, (c) a Capacitor app wrapper. Privacy: Mom opts in, data stays on the NUC, delete after 90 days, one switch to stop.
  Ask: Which location source: (a) page open only, (b) OwnTracks app, or (c) wrapped app?
  Blocked: (2026-11-28) waits on the Ask above.
- [ ] **T1099** [P3][2h][feature][optional][medium] Near-you ping: when Mom passes or shops near a listed event, a notification; "not for me" stops that kind
  Do: Needs T1096 (push) and T1098 (location source).
- [ ] **T1100** [P3][2h][feature][optional][hard] Friends meet-up: share live location 20-60 min by code or phone, map overlay with heading, ping within 5 min, auto-expires; free self-hosted on the NUC
  Found: safety: sharing ends by itself, invite-only codes, no history kept, nothing public. Same background-GPS limit as T1098.
- [ ] **T1101** [P2][2h][feature][wanted][medium] Capital District page (Albany, Troy, Hometown) from the city template: own feeds, weather, free museums, zoos, schools
  Do: Preview built 11-28 (brick + departures board). Next: pick the subdomain/path, find RSS/ICS feeds (Times Union, albany.com, library systems, colleges), Always-on list check, then build like Vegas."""
lines = s.split("\n")
i = next(n for n, l in enumerate(lines) if "**T1092**" in l)
j = i + 1
while j < len(lines) and lines[j].startswith("  "):
    j += 1
lines[j:j] = NEW.split("\n")
open(p, "w", encoding="utf-8").write("\n".join(lines))
print("added T1094-T1101 after line", j)
