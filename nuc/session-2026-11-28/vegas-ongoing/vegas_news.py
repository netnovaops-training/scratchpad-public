#!/usr/bin/env python3
"""vegas_news.py - T1092 (2026-11-28): good local news for Mom from Las Vegas RSS feeds.

Jason 11-28: "What about local news rss". Reads free local RSS feeds once a day, keeps the last 7 days of stories
that are about things Mom can DO or USE (free things, deals, shows, comedy, veterans, seniors, holidays, food
help, the Black community) and drops crime, crashes and deaths. Writes
~/nuc-homelab/web/public/tour/vegas/news.json (git-ignored, rewritten each run), which the "In the news" tab on
tour.example.com/vegas/ reads.

Feeds (checked 2026-11-28 from the NUC, all answered with items): Review-Journal (main, Neon, entertainment),
Las Vegas Sun, 8 News Now, Fox5, News 3, KTNV, Vital Vegas, the Library District, City of Las Vegas.
Not used: KNPR, Las Vegas Weekly, Vegas4Locals, City Cast (no items at the URLs tried).

Safety: feed text is untrusted. A feed with a DOCTYPE/ENTITY is skipped (no entity tricks; expat 2.7 also caps
expansion). Only http(s) links are kept. Titles are plain text (tags stripped); the page escapes them again.
One feed failing never stops the others; failures are printed for the log.

    python3 vegas_news.py           pull and write news.json
    python3 vegas_news.py --dry     pull and print, write nothing
"""
import html
import json
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import UTC, datetime, timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path

OUT = Path.home() / "nuc-homelab/web/public/tour/vegas/news.json"
UA = "Mozilla/5.0 community-events-map/1.0"
DAYS = 7
FEEDS = {
    "Las Vegas Review-Journal": "https://www.reviewjournal.com/feed/",
    "Review-Journal Neon": "https://neon.reviewjournal.com/feed/",
    "Review-Journal Entertainment": "https://www.reviewjournal.com/entertainment/feed/",
    "Las Vegas Sun": "https://lasvegassun.com/feeds/headlines/all/",
    "8 News Now": "https://www.8newsnow.com/feed/",
    "Fox5 Las Vegas": "https://www.fox5vegas.com/arc/outboundfeeds/rss/?outputType=xml",
    "News 3 Las Vegas": "https://news3lv.com/news/local.rss",
    "KTNV Channel 13": "https://www.ktnv.com/index.rss",
    "Vital Vegas": "https://www.vitalvegas.com/feed/",
    "Library District": "https://thelibrarydistrict.org/feed/",
    "City of Las Vegas": "https://www.lasvegasnevada.gov/RSS",
}
# Topic -> words. First match wins, so the order is the order of the tab's groups.
TOPICS = [
    ("Veterans", r"\bveteran|\bVA\b|\bVFW\b|American Legion|Nellis|military (famil|discount|appreciation|members)|service members"),
    ("Black community", r"\bBlack\b(?! Friday)|African American|Kwanzaa|Juneteenth|\bMLK\b|Martin Luther King|Westside|\bHBCU|NAACP"),
    ("Free and deals", r"\bfree\b|discount|\bdeal|\bsale\b|half.price|giveaway|\bcoupon|happy hour|\bcheap|bargain|\$\d+ or less|for locals|locals"),
    ("Food help", r"food (bank|pantry|drive|distribution)|Three Square|free (meal|lunch|dinner|food)|turkey giveaway|soup kitchen|groceries"),
    ("Seniors", r"\bseniors?\b|retire|older adults|\bAARP|Medicare|Social Security"),
    ("Shows and comedy", r"comedy|comedian|\bshow\b|residency|Cirque|concert|magic|musical|theater|theatre|headlin"),
    ("Holidays and events", r"holiday|Christmas|Hanukkah|Thanksgiving|New Year|festival|parade|lights|market|fair\b|celebrat|things to do|this weekend|pop-up|block party"),
]
TOPICS = [(n, re.compile(p, re.IGNORECASE)) for n, p in TOPICS]
# Not for Mom's list: crime, crashes, deaths, courts, politics fights, sports scores and betting lines.
DROP = re.compile(
    r"kill|dead\b|death|died|dies\b|murder|shoot|shot\b|stab|homicide|crash|collision|fatal|arrest|charged|police|"
    r"\bcops?\b|suspect|robber|burglar|assault|sentenced|prison|jail|court|lawsuit|sues\b|trial\b|abuse|fire\b|"
    r"overdose|missing|odds|betting|spread|point total|injur|lockout|layoff|trump|election|senat|congress|scam|"
    r"weather|forecast|airport|flights?\b|travel|Wall Street|401\(k\)|stocks?\b|steps down|dispute|saga|debate|"
    r"cancels|warn|Iran|blockade|Ukraine|Russia|Israel|Gaza|China\b|stadium funding|public funding|streaming|cannabis|marijuana|dramab|hospital staff",
    re.IGNORECASE)


def fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/rss+xml, application/xml"})
    with urllib.request.urlopen(req, timeout=25) as r:
        return r.read(3_000_000)


def text(s: str | None) -> str:
    s = re.sub(r"<[^>]+>", " ", html.unescape(s or ""))
    return re.sub(r"\s+", " ", s).strip()


def parse(source: str, body: bytes, since: datetime) -> list:
    if b"<!DOCTYPE" in body[:2000].upper() or b"<!ENTITY" in body:
        raise ValueError("DOCTYPE/ENTITY in feed, skipped")
    root = ET.fromstring(body)
    out = []
    for it in root.iter("item"):
        title = text(it.findtext("title"))
        link = (it.findtext("link") or "").strip()
        if not title or not re.match(r"https?://", link):
            continue
        try:
            when = parsedate_to_datetime(it.findtext("pubDate") or "")
            if when.tzinfo is None:
                when = when.replace(tzinfo=UTC)
        except (TypeError, ValueError):
            continue
        if when < since:
            continue
        blurb = text(it.findtext("description"))[:240]
        hay = title + " " + blurb
        if DROP.search(title):
            continue
        topic = next((n for n, rx in TOPICS if rx.search(hay)), None)
        if not topic:
            continue
        out.append({"title": title, "url": link, "source": source, "when": when.isoformat(), "topic": topic,
                    "blurb": blurb})
    return out


def main() -> None:
    now = datetime.now(UTC)
    since = now - timedelta(days=DAYS)
    items, problems = [], []
    for source, url in FEEDS.items():
        try:
            got = parse(source, fetch(url), since)
            items += got
            print(f"{source}: {len(got)} kept", flush=True)
        except Exception as e:  # noqa: BLE001 - one bad feed never stops the rest
            problems.append(f"{source}: {type(e).__name__}: {e}"[:200])
            print(problems[-1], flush=True)
    seen, uniq = set(), []
    for it in sorted(items, key=lambda x: x["when"], reverse=True):
        key = re.sub(r"\W+", "", it["title"].lower())[:60]
        if key in seen or it["url"] in seen:
            continue
        seen.update((key, it["url"]))
        uniq.append(it)
    data = {"made": now.isoformat(timespec="seconds"), "days": DAYS, "items": uniq[:80], "problems": problems}
    if "--dry" in sys.argv:
        for it in uniq[:80]:
            print(f"[{it['topic']}] {it['title']} ({it['source']})")
        return
    tmp = OUT.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.chmod(0o644)
    tmp.replace(OUT)
    print(f"{now:%Y-%m-%d %H:%M} wrote {len(data['items'])} stories, {len(problems)} feed problems", flush=True)


if __name__ == "__main__":
    main()
