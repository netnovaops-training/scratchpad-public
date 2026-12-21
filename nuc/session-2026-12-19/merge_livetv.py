#!/usr/bin/env python3
"""Merge free live-TV lists into one clean channel list + guide for Jellyfin (Jason, 2026-12-02).

Jason: "Samsung, Vizio, Tubi, Roku (apsattv rok.m3u) ... basically all the free ones but don't overlap and don't
make it too big or slow ... limit to 600 unique channels"; no kids or classic TV.

What it does, nightly (cron on the NUC host, before the 09:10 UTC Live TV test):
  1. Downloads each source playlist (M3U) and its guide (XMLTV). A source that fails is skipped, never fatal:
     yesterday's output stays in place unless at least one source worked.
  2. Drops duplicates across services: the same channel name (normalised) is kept once, from the first
     source in SOURCES order (sources with a real guide come first, so the kept copy usually has listings).
  3. Sorts every channel into one of 12 menu groups (from its own group-title) and numbers them in blocks
     (News 100s, Movies 200s, Sports 300s, ...), so Jellyfin's channel list and guide read top-down by type.
  4. Caps the list at MAX_CHANNELS: channels without a guide and out-of-town local news go first.
  5. Writes a guide with only the kept channels and the next GUIDE_HOURS hours (small = fast guide), and
     adds a <category> (Movie / Sports / News) to programmes on those channel types, because the
     source guides carry none (checked 12-02: Xumo 0 of 22,450 programmes had a category) and Jellyfin
     fills its Movies / Sports / News tabs only from programme categories.
2026-12-19 v2 (Jason: "only channels that are actively playing", "no duplicates", "a section for kids",
  "grouping the channels by what they are, like news, documentaries, reality, action, western", no Salem News):
  - more sources (Pluto, Plex, Local Now national channels, Roku, Distro, iptv-org US);
  - every copy of a channel is kept as a candidate; candidates are test-played (playlist + first video segment)
    in priority order and the first one that plays wins, so a dead copy never hides a working one;
  - 20 finer groups, each its own channel-number block (blocks start at the next free hundred, so a big group
    never runs into the next one); a Kids group, tagged Kids in the guide for Jellyfin's Kids tab;
  - dropped: names in drop_names.txt (one per line), out-of-town local stations (call signs, Local Now cities),
    religious, shopping, legislative, classic/retro (Jason 12-02);
  - cap 800 (Jason 12-19).
Output: OUT/channels.m3u + OUT/guide.xml (written to temp files, then renamed). Jellyfin reads them from a
read-only bind mount (/livetv), so nothing new listens on the network.
Legal note: every source is a free, ad-supported (FAST) service's own public stream; no paid or pirated lists.
"""
import datetime as dt
import gzip
import io
import os
import re
import sys
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
import xml.etree.ElementTree as ET
from pathlib import Path

OUT = Path(os.environ.get("LIVETV_OUT", Path.home() / "nuc-homelab/livetv/out"))
MAX_CHANNELS = int(os.environ.get("LIVETV_MAX", "800"))
GUIDE_HOURS = int(os.environ.get("LIVETV_HOURS", "24"))
UA = "Mozilla/5.0 (homelab live-tv merge)"

# (key, playlist URL, guide URL or None = use the playlist's url-tvg, stream-host rewrite or None, keep filter).
# Order = priority when the same channel is on two services: services with a working guide first.
# 12-02 checks: Xumo's guide stopped updating on 11-30 (upstream generator), so Xumo is below the guided ones;
# i.mjh.nz no longer serves a Samsung playlist (404), only the guide, so the playlist is BuddyChewChew's
# all-country list cut to US ids, minus "[DRM]" channels (they cannot play outside Samsung's own app).
ALL = lambda attrs, name: True
SOURCES = [
    # ErsatzTV ("home") removed 2026-12-02 with the container: it had no own videos to make channels from.
    ("samsung", "https://raw.githubusercontent.com/BuddyChewChew/samsungtvplus/main/output/samsung_tvplus.m3u",
     "https://i.mjh.nz/SamsungTVPlus/us.xml.gz", None,
     lambda attrs, name: attrs.get("tvg-id", "").startswith("US") and "[DRM]" not in name),
    # Roku OFF (12-02): apsattv rok.m3u streams point at aka-live491.delivery.roku.com, which no longer exists
    # (NXDOMAIN on 1.1.1.1 too), and BuddyChewChew/roku-playlist-generator's roku.m3u is empty. Re-enable when
    # a list plays again:
    # ("roku", "https://www.apsattv.com/rok.m3u", "https://i.mjh.nz/Roku/all.xml.gz", None, ALL),
    ("tubi", "https://raw.githubusercontent.com/BuddyChewChew/tubi-scraper/main/tubi_playlist.m3u",
     "https://raw.githubusercontent.com/BuddyChewChew/tubi-scraper/main/tubi_epg.xml", None, ALL),
    ("xumo", "https://raw.githubusercontent.com/BuddyChewChew/xumo-playlist-generator/main/playlists/xumo_playlist.m3u",
     "https://raw.githubusercontent.com/BuddyChewChew/xumo-playlist-generator/main/playlists/xumo_epg.xml.gz", None, ALL),
    # 12-19 v2 additions (Jason: "Add Pluto, Plex, Roku + iptv-org US"). Guides come from each list's url-tvg.
    ("pluto", "https://raw.githubusercontent.com/BuddyChewChew/app-m3u-generator/main/playlists/plutotv_us.m3u",
     None, None, ALL),
    ("plex", "https://raw.githubusercontent.com/BuddyChewChew/app-m3u-generator/main/playlists/plex_us.m3u",
     None, None, ALL),
    ("roku", "https://www.apsattv.com/rok.m3u", None, None, ALL),
    ("localnow", "https://www.apsattv.com/localnow.m3u", None, None,
     lambda attrs, name: "cit" not in attrs.get("group-title", "").lower()),   # national only, no city feeds
    ("vizio", "https://www.apsattv.com/vizio.m3u", None, None, ALL),   # no guide: only fills gaps, dropped first
    ("iptvorg", "https://iptv-org.github.io/iptv/countries/us.m3u", None, None,
     lambda attrs, name: not re.search(r"\[[^\]]*(geo-blocked|not 24/7)", name, re.I)),
    ("distro", "https://www.apsattv.com/distro.m3u", None, None, ALL),
]
DROP_FILE = Path(__file__).with_name("drop_names.txt")
CALLSIGN = re.compile(r"^[KW][A-Z]{3}(\b|-)")   # local broadcast stations (KTLA, WABC-DT): out of town here
# 12-19 Jason: "I'm not going to want local news stations at all" (guests live elsewhere). Affiliates by number
# ("FOX 5", "NBC 4 New York"), city-branded network news ("CBS News Chicago", "NBC Bay Area"), "News 12".
LOCAL = re.compile(r"\b(ABC|NBC|CBS|FOX|CW|PBS)\s?\d{1,2}\b|^(CBS|NBC|ABC|FOX) News (?!(24|live|now|"
                   r"headlines|weather|digital)\b)\w|\bNews ?\d{1,2}\b(?!/)|\bLocal\b|\bNBC (Bay Area|Chicago|"
                   r"Boston|Philadelphia|Los Angeles|New York|Washington|Dallas|Miami|San Diego|Connecticut)", re.I)

# Menu groups in channel-number order: (name, words in the source group-title OR the channel name).
# Order matters: the first group whose words match wins, so specific ones (Westerns, Kids) come before broad ones
# (Movies, Drama). "Drop" = not wanted. Each group gets its own block of numbers (see number()).
GROUPS = [
    ("Drop", ("religio", "faith", "church", "gospel", "christian", "bible", "shop", "legislat", "government",
              "classic tv", "retro", "nostalg", "daytime", "local news")),
    ("Kids & Family", ("kid", "children", "cartoon", "animat", "family", "toon", "junior", "baby", "teen")),
    ("News", ("news", "weather", "business", "politic", "opinion", "finance")),
    ("Westerns", ("western", "cowboy", "frontier")),
    ("Action", ("action", "adventure", "martial", "kung fu")),
    ("Sci-Fi & Horror", ("sci-fi", "science fiction", "horror", "scary", "fright", "paranormal", "fantasy")),
    ("True Crime", ("true crime", "crime", "cops", "police", "court", "justice", "forensic", "mystery")),
    ("Holiday & Fireplace", ("christmas", "xmas", "mistletoe", "fireplace", "yule", "holiday")),
    ("Anime", ("anime", "crunchyroll", "naruto", "boruto", "one piece", "inuyasha", "dragon ball", "sailor moon")),
    ("Movies", ("movie", "film", "cinema", "romance", "thriller", "cine")),
    ("Sports", ("sport", "combat", "boxing", "baseball", "football", "racing", "fight", "golf", "soccer", "nfl",
                "nba", "mlb", "nhl", "wrestl", "ufc", "poker", "billiard", "bowling", "tennis", "deportes",
                "bassmaster", "cornhole", "lucha")),
    ("Drama", ("drama", "soap", "series")),
    ("Comedy", ("comedy", "sitcom", "laugh", "funny", "stand-up", "standup")),
    ("Game Shows", ("game show", "gameshow", "quiz")),
    ("Reality", ("reality", "competition", "auction", "pawn", "pop culture", "celebrit", "dating")),
    ("Documentaries", ("doc", "biograph", "learning", "explor", "curiosity", "discovery")),
    ("History & Science", ("history", "science", "space", "war", "military", "tech")),
    ("Nature & Animals", ("nature", "animal", "wildlife", "pet", "ocean", "earth")),
    ("Food & Home", ("food", "cook", "kitchen", "home", "design", "garden", "diy", "lifestyle", "health",
                     "fashion")),
    ("Travel & Outdoors", ("travel", "outdoor", "fishing", "hunting", "adventure travel", "auto", "car")),
    ("Music", ("music", "radio", "concert", "karaoke")),
    ("Español", ("latino", "español", "espanol", "spanish", "en español", "telenovela", "novelas", "azteca",
                 "canela", "noticias", "estrella")),
    ("Entertainment", ()),   # everything else
]
# Display order of the number blocks (match order above is different: Kids must match before News etc.).
DISPLAY = ["News", "Movies", "Action", "Westerns", "Sci-Fi & Horror", "Drama", "True Crime", "Comedy",
           "Game Shows", "Reality", "Documentaries", "History & Science", "Nature & Animals", "Sports",
           "Food & Home", "Travel & Outdoors", "Music", "Anime", "Holiday & Fireplace", "Kids & Family", "Español",
           "Entertainment"]
GENERIC = ("united states", "undefined", "general", "entertainment", "", "other", "featured", "local")
LOCAL_NEWS = ("local news",)
GUIDE_CATEGORY = {"Movies": "Movie", "Westerns": "Movie", "Action": "Movie", "Sci-Fi & Horror": "Movie",
                  "Sports": "Sports", "News": "News", "Kids & Family": "Kids"}
ATTR = re.compile(r'([a-zA-Z-]+)="([^"]*)"')


def fetch(url):
    """Bytes of url (gunzipped when it is gzip); raises on HTTP errors and timeouts."""
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=120) as r:
        data = r.read()
    return gzip.decompress(data) if data[:2] == b"\x1f\x8b" else data


def parse_m3u(text):
    """[(attrs dict, display name, stream url)] and the header's guide URL (url-tvg / x-tvg-url) or None."""
    lines, out, guide = text.splitlines(), [], None
    head = lines[0] if lines else ""
    m = re.search(r'(?:url-tvg|x-tvg-url)="([^"]+)"', head)
    guide = m.group(1).split(",")[0] if m else None
    attrs = name = None
    for ln in lines:
        ln = ln.strip()
        if ln.startswith("#EXTINF"):
            head_part, _, name = ln.rpartition(",")
            attrs = dict(ATTR.findall(head_part))
        elif ln and not ln.startswith("#") and attrs is not None:
            out.append((attrs, name.strip(), ln))
            attrs = None
    return out, guide


def norm(name):
    """Name key for spotting the same channel on two services ("CBS News 24/7" == "CBS NEWS 24-7 HD")."""
    n = name.lower()
    n = re.sub(r"\b(hd|sd|4k|uhd|tv|channel|the|network|by [a-z]+)\b", "", n)
    return re.sub(r"[^a-z0-9]", "", n)


def group_for(src, source_group, name=""):
    """Menu group for a channel: its own group-title first, then its name (Plex/Distro have no real groups)."""
    g = re.sub(r"[^\w &+/-]", " ", source_group.lower())   # Local Now uses small-caps letters + flags
    g = g.split(":")[-1].strip()
    for text in ((g,) if g not in GENERIC else ()) + (name.lower(),):
        for gname, words in GROUPS:
            if any(re.search(r"\b" + re.escape(w), text) for w in words):
                return gname
    return "Entertainment"


def dropped(name, src):
    """True for channels Jason does not want: drop_names.txt entries and out-of-town local stations."""
    try:
        words = [w.strip().lower() for w in DROP_FILE.read_text().splitlines() if w.strip() and not w.startswith("#")]
    except OSError:
        words = []
    return any(w in name.lower() for w in words) or bool(CALLSIGN.match(name)) or bool(LOCAL.search(name))


def clean_name(name):
    """iptv-org adds "(1080p)" and similar to names; drop those so duplicates match."""
    name = re.sub(r"\s*\((\d{3,4}p|sd|hd|united states|us)\)", "", name, flags=re.I)
    name = re.sub(r"\s*\[[^\]]*\]", "", name)          # "[FAST]" and other bracket notes
    return re.sub(r"\s+(SD|HD|4K|UHD)$", "", name).strip()


def plays(url):
    """True when the stream answers with a playlist AND its first video segment downloads (12-19 v2)."""
    def get(u, rng=False):
        h = {"User-Agent": "Mozilla/5.0"}
        if rng:
            h["Range"] = "bytes=0-65535"
        with urllib.request.urlopen(urllib.request.Request(u, headers=h), timeout=12) as r:
            return r.geturl(), r.read(600_000)
    try:
        final, body = get(url)
        for _ in range(3):
            if not body.lstrip().startswith(b"#EXTM3U"):
                return len(body) > 1000
            text = body.decode("utf-8", "replace")
            if "SAMPLE-AES" in text or "widevine" in text.lower():
                return False
            uris = [l.strip() for l in text.splitlines() if l.strip() and not l.startswith("#")]
            if not uris:
                return False
            nxt = urllib.parse.urljoin(final, uris[0])
            is_master = "#EXT-X-STREAM-INF" in text
            final, body = get(nxt, rng=not is_master)
            if not is_master:
                return len(body) > 1000
        return False
    except Exception:
        return False


def collect():
    """Download every source; return kept channel dicts (deduped, in priority order) and guide URLs by source."""
    chans, guides, ok = [], {}, 0
    for src, m3u_url, guide_url, rewrite, keep in SOURCES:
        try:
            items, header_guide = parse_m3u(fetch(m3u_url).decode("utf-8", "replace"))
        except Exception as e:   # one dead source must not empty the whole list
            print(f"skip {src}: {type(e).__name__}: {e}", file=sys.stderr)
            continue
        ok += 1
        guides[src] = guide_url or header_guide
        new = 0
        for attrs, name, url in items:
            if not keep(attrs, name):          # on the raw name: iptv-org's "[Not 24/7]" tags are cut below
                continue
            name = clean_name(name)
            key = norm(name)
            if not key or dropped(name, src):
                continue
            if rewrite:
                url = url.replace(*rewrite)
                attrs = {k: v.replace(*rewrite) for k, v in attrs.items()}
            sgroup = attrs.get("group-title", "")
            grp = group_for(src, sgroup, name)
            if grp == "Drop":
                continue
            chans.append({"src": src, "name": name, "url": url, "logo": attrs.get("tvg-logo", ""),
                          "tvg": attrs.get("tvg-id", ""), "group": grp, "key": key,
                          "local": any(w in sgroup.lower() for w in LOCAL_NEWS)})
            new += 1
        print(f"{src}: {len(items)} listed, {new} new")
    return chans, guides, ok


def pick_working(chans):
    """One channel per name: candidates are tried in priority order (rounds, in parallel) until one plays."""
    by_key = {}
    for c in chans:
        by_key.setdefault(c["key"], []).append(c)
    won, todo, tried = {}, list(by_key), 0
    rnd = 0
    with ThreadPoolExecutor(max_workers=40) as pool:
        while todo:
            batch = [(k, by_key[k][rnd]) for k in todo if rnd < len(by_key[k])]
            if not batch:
                break
            results = list(pool.map(lambda kc: plays(kc[1]["url"]), batch))
            tried += len(batch)
            for (k, c), ok in zip(batch, results):
                if ok:
                    won[k] = c
            todo = [k for k, _ in batch if k not in won]
            rnd += 1
    print(f"play test: {len(by_key)} channels, {tried} streams tried, {len(won)} play, "
          f"{len(by_key) - len(won)} dead everywhere")
    return [c for c in chans if won.get(c["key"]) is c]


def cap(chans, guided_ids):
    """Keep at most MAX_CHANNELS: drop no-guide channels first, then out-of-town local news, then take the
    services in turn (round robin) so one big service cannot fill the list alone (first try 12-02: Samsung
    took 524 of 600 and Tubi got none)."""
    pos, nth = {}, []
    for c in chans:
        pos[c["src"]] = pos.get(c["src"], -1) + 1
        nth.append(pos[c["src"]])
    order = [s[0] for s in SOURCES]
    def rank(i_c):
        i, c = i_c
        has_guide = (c["src"], c["tvg"]) in guided_ids
        return (c["src"] != "home", not has_guide, c["local"], nth[i], order.index(c["src"]))
    kept = sorted(enumerate(chans), key=rank)[:MAX_CHANNELS]
    return [c for _, c in sorted(kept)]


def number(chans):
    """Give each channel a menu-block number; channels inside a block are sorted by name."""
    chans.sort(key=lambda c: (DISPLAY.index(c["group"]), c["name"].lower()))
    # 12-19: blocks start at the next free hundred after the previous group (fixed 100-blocks overlapped:
    # Reality & Lifestyle had 157 channels and ran into Docs at 700).
    nxt, cur, used = 100, None, 0
    for c in chans:
        if c["group"] != cur:
            if cur is not None:
                nxt = (nxt + used + 99) // 100 * 100
            cur, used = c["group"], 0
        c["chno"] = nxt + used
        used += 1
        c["id"] = f'{c["src"]}.{c["tvg"] or norm(c["name"])}'
    return chans


def guide(chans, guides):
    """XMLTV bytes: kept channels only, programmes in the next GUIDE_HOURS, plus menu categories."""
    now = dt.datetime.now(dt.timezone.utc)
    lo, hi = now - dt.timedelta(hours=1), now + dt.timedelta(hours=GUIDE_HOURS)
    by_src = {}
    for c in chans:
        if c["tvg"]:
            by_src.setdefault(c["src"], {})[c["tvg"]] = c
    root = ET.Element("tv", {"generator-info-name": "homelab merge_livetv"})
    for c in chans:
        ch = ET.SubElement(root, "channel", {"id": c["id"]})
        ET.SubElement(ch, "display-name").text = c["name"]
        if c["logo"]:
            ET.SubElement(ch, "icon", {"src": c["logo"]})
    progs, guided = [], set()
    for src, ids in by_src.items():
        url = guides.get(src)
        if not url:
            continue
        try:
            data = fetch(url)
        except Exception as e:
            print(f"guide skip {src}: {type(e).__name__}: {e}", file=sys.stderr)
            continue
        for _, el in ET.iterparse(io.BytesIO(data), events=("end",)):
            if el.tag != "programme":
                continue
            c = ids.get(el.get("channel", ""))
            if c is not None and _in_window(el, lo, hi):
                el.set("channel", c["id"])
                extra = GUIDE_CATEGORY.get(c["group"])
                have = {x.text for x in el.findall("category")}
                if extra and extra not in have:
                    ET.SubElement(el, "category", {"lang": "en"}).text = extra
                progs.append(el)
                guided.add((src, c["tvg"]))
            elif el.tag == "programme":
                el.clear()
    root.extend(progs)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True), guided


def _in_window(el, lo, hi):
    """True when an XMLTV programme overlaps [lo, hi]."""
    try:
        start = dt.datetime.strptime(el.get("start", "")[:20].strip(), "%Y%m%d%H%M%S %z")
        stop = dt.datetime.strptime(el.get("stop", "")[:20].strip(), "%Y%m%d%H%M%S %z")
    except ValueError:
        return False
    return stop > lo and start < hi


def write_m3u(chans):
    """M3U text in channel-number order; tvg-id matches the guide's channel ids."""
    rows = ['#EXTM3U']
    for c in chans:
        rows.append(f'#EXTINF:-1 tvg-id="{c["id"]}" tvg-chno="{c["chno"]}" tvg-name="{c["name"]}" '
                    f'tvg-logo="{c["logo"]}" group-title="{c["group"]}",{c["name"]}')
        rows.append(c["url"])
    return "\n".join(rows) + "\n"


def save(name, data):
    """Write OUT/name atomically (temp file + rename) so Jellyfin never reads half a file."""
    OUT.mkdir(parents=True, exist_ok=True)
    tmp = OUT / f".{name}.tmp"
    tmp.write_bytes(data if isinstance(data, bytes) else data.encode("utf-8"))
    tmp.replace(OUT / name)


def main():
    chans, guides, ok = collect()
    if not ok or not chans:
        sys.exit("no source worked; previous files kept")
    chans = pick_working(chans)
    # First pass guide over everything finds which channels really have listings; the cap uses that.
    _, guided = guide(number(list(chans)), guides)
    chans = number(cap(chans, guided))
    xml, guided = guide(chans, guides)
    save("guide.xml", xml)
    save("channels.m3u", write_m3u(chans))
    per = {}
    for c in chans:
        per[c["group"]] = per.get(c["group"], 0) + 1
    with_guide = sum(1 for c in chans if (c["src"], c["tvg"]) in guided)
    print(f"kept {len(chans)} channels ({with_guide} with guide), guide {len(xml) // 1024} KB; " +
          ", ".join(f"{g} {n}" for g, n in per.items()))


if __name__ == "__main__":
    main()
