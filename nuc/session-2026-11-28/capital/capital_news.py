#!/usr/bin/env python3
"""capital_news.py - T1101 (2026-11-28): good local news for the Capital District page's "In the news" tab.

Twin of vegas_news.py: same parser, same safety rules (DOCTYPE/ENTITY feeds skipped, http(s) links only, tags
stripped) and the same "things you can do or use" filter, with Capital District feeds and local words added.
Writes ~/nuc-homelab/web/public/tour/capital/news.json (git-ignored), read by tour.example.com/capital/.

Feeds (checked 2026-11-28 from the NUC, all answered with items): NEWS10 ABC, CBS6, WNYT, Spectrum News Capital
Region, WAMC, The Record (Troy), City of Albany.
Not used: Times Union, Daily Gazette (no RSS at the URLs tried, 404); Albany Business Review, Saratogian (403).

    python3 capital_news.py           pull and write news.json
    python3 capital_news.py --dry     pull and print, write nothing
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path.home() / "learning-src"))
import vegas_news as vn  # noqa: E402

vn.OUT = Path.home() / "nuc-homelab/web/public/tour/capital/news.json"
vn.FEEDS = {
    "NEWS10 ABC": "https://www.news10.com/feed/",
    "CBS6 Albany": "https://cbs6albany.com/news/local.rss",
    "WNYT NewsChannel 13": "https://wnyt.com/feed/",
    "Spectrum News Capital Region": "https://spectrumlocalnews.com/services/contentfeed.nys%7Ccapital-region%7Cnews.landing.rss",
    "WAMC": "https://www.wamc.org/news.rss",
    "The Record (Troy)": "https://www.troyrecord.com/feed/",
    "City of Albany": "https://www.albanyny.gov/RSSFeed.aspx?ModID=58",
}
# Same groups and order as Vegas; the Vegas place names (Nellis, Three Square, Westside) swapped for local ones.
LOCAL = {"Veterans": r"|Stratton|Watervliet Arsenal", "Black community": r"|Arbor Hill|South End",
         "Food help": r"|Regional Food Bank|Capital Roots|Food Pantries for the Capital District"}
vn.TOPICS = [(n, re.compile(rx.pattern.replace("|Nellis", "").replace("|Three Square", "").replace("|Westside", "")
                            + LOCAL.get(n, ""), re.IGNORECASE)) for n, rx in vn.TOPICS]
# Upstate winter and high-school sports filled the first dry run (2026-11-28): storms, outages, "black ice"
# (matched Black community), dated forecast posts, football playoffs. Dropped on top of the Vegas list.
vn.DROP = re.compile(vn.DROP.pattern + r"|storm|power\b|outage|black ice|icing|\brain|snow|wind\b|windy|gloomy|"
                     r"\d+/\d+/\d{4}:|football|soccer|playoff|survey|fires?\b|Thruway|unclaimed|"
                     # state politics and hard news (second dry run, same day)
                     r"Hochul|governor|comptroller|audit|\bbann?(ed)?\b|repeal|rally|violence|SNAP|priciest|construction|"
                     r"7-OH|kratom", re.IGNORECASE)

if __name__ == "__main__":
    vn.main()
