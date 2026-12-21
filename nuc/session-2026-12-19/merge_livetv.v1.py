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
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

OUT = Path(os.environ.get("LIVETV_OUT", Path.home() / "nuc-homelab/livetv/out"))
MAX_CHANNELS = int(os.environ.get("LIVETV_MAX", "600"))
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
    ("vizio", "https://www.apsattv.com/vizio.m3u", None, None, ALL),   # no guide: only fills gaps, dropped first
]

# Menu groups in channel-number order: (name, first number, words that put a source group here).
# "Drop" = not wanted (Jason 12-02: "I don't really need kids or classic tv"); it sits after Movies/Sports/News
# so "Classic Movies" still lands in Movies. "animat" (not "anim") so "Animals" is not read as cartoons.
GROUPS = [
    ("News", 100, ("news", "weather", "business", "politic")),
    ("Movies", 200, ("movie", "film", "cinema", "holiday", "romance", "horror", "sci-fi", "science fiction",
                     "thriller", "western")),
    ("Sports", 300, ("sport", "combat", "boxing", "baseball", "football", "racing", "outdoor", "fishing",
                     "hunting", "golf", "fight")),
    ("Drop", 0, ("kid", "children", "cartoon", "animat", "teen", "classic", "retro", "daytime", "nostalg")),
    ("Drama & Crime", 400, ("drama", "crime", "action", "mystery", "true crime", "soap")),
    ("Comedy", 500, ("comedy", "sitcom", "game show", "gameshow")),
    ("Reality & Lifestyle", 600, ("reality", "food", "cooking", "home", "design", "travel", "lifestyle", "auto",
                                  "auction", "pop culture", "fashion", "health", "gaming")),
    ("Docs & Nature", 700, ("doc", "nature", "animal", "history", "learning", "science", "explor")),
    ("Music", 800, ("music", "radio", "concert")),
    ("Latino & Español", 900, ("latino", "español", "espanol", "spanish", "en español")),
    ("Entertainment", 1000, ()),   # everything else
]
LOCAL_NEWS = ("local news",)
GUIDE_CATEGORY = {"Movies": "Movie", "Sports": "Sports", "News": "News"}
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
    n = re.sub(r"\b(hd|tv|channel|the|network|by [a-z]+)\b", "", n)
    return re.sub(r"[^a-z0-9]", "", n)


def group_for(src, source_group):
    """Menu group name for a channel, from its source and its own group-title."""
    g = source_group.lower()
    for name, _, words in GROUPS:
        if any(w in g for w in words):
            return name
    return "Entertainment"


def collect():
    """Download every source; return kept channel dicts (deduped, in priority order) and guide URLs by source."""
    seen, chans, guides, ok = set(), [], {}, 0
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
            key = norm(name)
            if not key or key in seen or not keep(attrs, name):
                continue
            seen.add(key)
            if rewrite:
                url = url.replace(*rewrite)
                attrs = {k: v.replace(*rewrite) for k, v in attrs.items()}
            sgroup = attrs.get("group-title", "")
            if group_for(src, sgroup) == "Drop":
                continue
            chans.append({"src": src, "name": name, "url": url, "logo": attrs.get("tvg-logo", ""),
                          "tvg": attrs.get("tvg-id", ""), "group": group_for(src, sgroup),
                          "local": any(w in sgroup.lower() for w in LOCAL_NEWS)})
            new += 1
        print(f"{src}: {len(items)} listed, {new} new")
    return chans, guides, ok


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
    starts = {g: s for g, s, _ in GROUPS}
    order = [g for g, _, _ in GROUPS]
    chans.sort(key=lambda c: (order.index(c["group"]), c["name"].lower()))
    used = {}
    for c in chans:
        used[c["group"]] = used.get(c["group"], -1) + 1
        c["chno"] = starts[c["group"]] + used[c["group"]]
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
                for x in el.findall("category"):   # no Kids row (Jason 12-02); some guides tag shows Kids
                    if (x.text or "").strip().lower() in ("kids", "children", "child"):
                        el.remove(x)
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
