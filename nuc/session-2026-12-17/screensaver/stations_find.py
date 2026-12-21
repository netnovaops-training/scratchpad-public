"""stations_find.py - candidate internet radio stations per genre for the /screen screensaver (2026-12-17).
Jason 12-17: "stations like top 40, pop, rnb, jazz, blues, contemporary, 80s, 90s, 2000s, dnb, trance, and a relax
station". Source: Radio Browser (community directory, no key). Top-voted, not broken, https or http streams; each
candidate is then probed (first bytes + content type) so only stations that really answer with audio are listed.
Output: candidates.json (top 3 working per genre). No personal data is sent.
"""
import json, urllib.request, urllib.parse

API = "https://de1.api.radio-browser.info/json/stations/search"
UA = {"User-Agent": "home-screensaver/1.0"}
GENRES = {"Top 40": "top 40", "Pop": "pop", "R&B": "rnb", "Jazz": "jazz", "Blues": "blues",
          "Contemporary": "adult contemporary", "80s": "80s", "90s": "90s", "2000s": "2000s",
          "Drum and bass": "drum and bass", "Trance": "trance", "Relax": "chillout"}

def probe(url):
    try:
        r = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=8)
        ct = r.headers.get("Content-Type", ""); b = r.read(4096); r.close()
        return ("audio" in ct or "ogg" in ct or "mpeg" in ct or "aac" in ct) and len(b) > 1000, ct
    except Exception as e:
        return False, type(e).__name__

def main():
  out = {}
  for name, tag in GENRES.items():
      q = urllib.parse.urlencode({"tag": tag, "tagExact": "true", "order": "votes", "reverse": "true", "hidebroken": "true",
                                  "limit": 15, "language": "english"} if name not in ("Drum and bass", "Trance", "Relax", "Jazz") else
                                 {"tag": tag, "tagExact": "true", "order": "votes", "reverse": "true", "hidebroken": "true", "limit": 15})
      rows = json.load(urllib.request.urlopen(urllib.request.Request(API + "?" + q, headers=UA), timeout=20))
      good = []
      for s in rows:
          url = s.get("url_resolved") or s.get("url")
          if not url or s.get("codec", "").upper() not in ("MP3", "AAC", "AAC+", "OGG"):
              continue
          ok, ct = probe(url)
          if ok:
              good.append({"name": s["name"].strip(), "country": s.get("countrycode", ""), "codec": s.get("codec"),
                           "bitrate": s.get("bitrate"), "votes": s.get("votes"), "homepage": s.get("homepage", ""), "url": url})
          if len(good) == 3:
              break
      out[name] = good
      print(name, "->", " | ".join(f"{g['name']} ({g['country']}, {g['bitrate']}k)" for g in good) or "NONE")
  json.dump(out, open("candidates.json", "w"), indent=1)


if __name__ == "__main__":
    main()
