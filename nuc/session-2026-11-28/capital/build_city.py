"""build_city.py - build the two design previews (Las Vegas, Capital District) from city.tpl.html (T1092, 2026-11-28).

    python build_city.py        writes vegas-slot-week.html and capital-week.html beside this file

Vegas uses the real week (site/events.json, ongoing.json + extra free items, site/news.json); Capital District has no
feeds yet, so its events are labelled examples and its always-on list is the researched starter set.
Weather: weather.txt, two NWS forecast lines pulled from the NUC on 2026-11-28 (Vegas first, then Albany).
"""
import json
import re
from pathlib import Path

HERE = Path(__file__).parent
TPL = (HERE / "city.tpl.html").read_text(encoding="utf-8")
WX = [json.loads(line) for line in (HERE / "weather.txt").read_text(encoding="utf-8").splitlines() if line.strip()]

VEGAS_TOKENS = """  /* Las Vegas: casino velvet, marquee gold, neon pink + cyan; Bungee = real sign lettering */
  --bg: #2B0820; --card: #45102F; --deep: #1A0412; --fg: #FFF6E0; --dim: #EBCFDD; --edge: #8A4A6C;
  --hot: #FFC83D; --link: #49E6E0; --stub: #FF5DA2; --paper: #FFF6E0; --on-light: #2B0820;
  --ink-link: #7A0040; --ink-dim: #5A2A44; --reel-bg: #FFF6E0; --reel-fg: #2B0820; --reel-big: #A3004F; --reel-edge: #1A0412; --reel-r: 12px;
  --sign-bg: radial-gradient(120% 90% at 50% 0%, #6A1846 0%, #45102F 60%);
  --machine-bg: linear-gradient(#5A1A3E, #3A0C28);
  --machine-ring: 0 0 0 4px #2B0820, 0 0 0 6px #FF5DA2, 0 0 36px rgb(255 93 162 / .35);
  --go-bg: linear-gradient(#FFE08A, #FFC83D 55%, #E0A100); --go-shadow: 0 5px 0 #A86E00, 0 0 22px rgb(255 200 61 / .5);
  --glow: 0 0 2px #fff6, 0 0 18px #FF5DA2, 0 0 42px rgb(255 93 162 / .5); --glow-sm: 0 0 14px rgb(255 93 162 / .55);
  --map-bg: repeating-linear-gradient(45deg, #3A0C28 0 14px, #40102E 14px 28px);
  --font-sign: "Bungee", "Arial Black", Impact, sans-serif;
  color-scheme: dark;"""

CAPITAL_TOKENS = """  /* Capital District: Hudson slate night, Troy brick, autumn gold, river teal; Alfa Slab One = painted brick-warehouse signs */
  --bg: #1C2731; --card: #2A3A47; --deep: #131B22; --fg: #F6F1E7; --dim: #D3DCE3; --edge: #6F8597;
  --hot: #F2B84B; --link: #8CD3E3; --stub: #C9573F; --paper: #F6F1E7; --on-light: #1C2731;
  --ink-link: #8A2E1C; --ink-dim: #3E4C57; --reel-bg: #111; --reel-fg: #F2B84B; --reel-big: #F2B84B; --reel-edge: #3E4C57; --reel-r: 6px;
  --sign-bg: linear-gradient(#8E3B2B, #6E2C21);
  --machine-bg: #131B22;
  --machine-ring: 0 0 0 4px #1C2731, 0 0 0 6px #6F8597;
  --go-bg: #F2B84B; --go-shadow: 0 5px 0 #A9761C;
  --glow: 0 3px 0 #4A1C14; --glow-sm: none;
  --map-bg: repeating-linear-gradient(0deg, #24323D 0 16px, #273642 16px 32px);
  --font-sign: "Alfa Slab One", Rockwell, Georgia, serif;
  color-scheme: dark;"""

# Skylines: plain polygons, drawn to a 400x90 box; colors from the theme.
VEGAS_SKY = """<svg viewBox="0 0 400 90" aria-hidden="true" focusable="false">
  <path d="M0 90V58l40-22 30 14 38-30 34 26 26-12 40 28H0z" fill="#7B2A3E"/>
  <path d="M0 90V70l60-18 44 12 52-20 60 26 40-10 60 18 84-16v28z" fill="#9C3D3A"/>
  <g fill="#1A0412"><rect x="236" y="10" width="6" height="80"/><rect x="230" y="18" width="18" height="8" rx="3"/>
  <rect x="200" y="52" width="22" height="38"/><rect x="252" y="44" width="18" height="46"/><rect x="274" y="56" width="26" height="34"/>
  <rect x="304" y="38" width="14" height="52"/><path d="M322 90V48l12-14 12 14v42z"/><rect x="350" y="58" width="22" height="32"/><rect x="160" y="60" width="34" height="30"/></g>
  <g fill="#FFC83D"><rect x="206" y="58" width="3" height="3"/><rect x="214" y="66" width="3" height="3"/><rect x="258" y="52" width="3" height="3"/>
  <rect x="280" y="62" width="3" height="3"/><rect x="290" y="70" width="3" height="3"/><rect x="308" y="46" width="3" height="3"/><rect x="356" y="64" width="3" height="3"/></g>
  <circle cx="239" cy="22" r="2.5" fill="#FF5DA2"/></svg>"""

CAPITAL_SKY = """<svg viewBox="0 0 400 90" aria-hidden="true" focusable="false">
  <path d="M0 90V46c40-14 80-18 130-8s100 6 150-6 90-10 120-2v60z" fill="#4E5D3F"/>
  <g fill="#131B22"><path d="M120 90V60h70v30z"/><path d="M112 62l43-16 43 16z"/>
  <rect x="210" y="20" width="22" height="70"/><ellipse cx="270" cy="66" rx="24" ry="12"/><rect x="262" y="66" width="16" height="24"/>
  <rect x="300" y="54" width="16" height="36"/><rect x="320" y="48" width="12" height="42"/><rect x="40" y="64" width="28" height="26"/><rect x="72" y="58" width="20" height="32"/></g>
  <path d="M0 84c60-6 120 4 200-2s140 6 200 0v8H0z" fill="#3B6E80"/>
  <g fill="#F2B84B"><rect x="216" y="28" width="3" height="3"/><rect x="224" y="40" width="3" height="3"/><rect x="216" y="52" width="3" height="3"/>
  <rect x="140" y="70" width="3" height="3"/><rect x="164" y="70" width="3" height="3"/><rect x="306" y="62" width="3" height="3"/></g></svg>"""

VEGAS_EXTRA = [
    {"sec": "new", "title": "Flamingo Wildlife Habitat", "place": "Flamingo", "area": "The Strip", "what": "Flamingos, birds, turtles and fish in a garden in the middle of the Strip. Free, no reservation.", "url": "https://www.aaa.com/tripcanvas/attraction/flamingo-wildlife-habitat-VA100767", "source": "AAA; Afar", "cost": "Free"},
    {"sec": "new", "title": "Marjorie Barrick Museum of Art (UNLV)", "place": "UNLV campus", "area": "University District", "what": "Art from Nevada and the Southwest on the UNLV campus. Free; a donation is welcome.", "url": "https://www.unlv.edu/barrickmuseum", "source": "National Geographic; UNLV", "cost": "Free"},
    {"sec": "new", "title": "UNLV Arts in the Center", "place": "Commercial Center", "area": "East of the Strip", "what": "Free music, film, theater and art by UNLV students each spring. Some shows ask you to reserve a seat.", "url": "https://www.unlv.edu/news/release/college-fine-arts-clark-county-announce-new-arts-innovation-project-series", "source": "UNLV College of Fine Arts", "cost": "Free"},
    {"sec": "new", "title": "CSN student concerts and dance", "place": "CSN Performing Arts Center", "area": "North Las Vegas", "what": "College orchestra and dance concerts; past tickets were $5 for seniors and military.", "url": "https://knpr.org/desert-companion/the-guide/event/csn-orchestra-perfroms-09-04-2026-14-22-41", "source": "KNPR Desert Companion", "cost": "$5 seniors"},
    {"sec": "new", "title": "Nevada State Museum", "place": "Springs Preserve", "area": "Central", "what": "Nevada history, a mammoth and desert life. Free with a Springs Preserve ticket.", "url": "https://www.springspreserve.org", "source": "Review-Journal museum guide", "cost": "Discount"},
    {"sec": "deals", "title": "Cinemark Discount Tuesdays: $5 movies", "place": "Century 18 at Sam's Town", "area": "East Las Vegas", "what": "Every Tuesday, online or at the box office.", "url": "https://www.smartervegas.com/attractions/century_18_at_sams_town.aspx", "source": "Smarter Vegas (offer listed through Dec 31, 2026)", "cost": "$5", "updated": "2026-11-28"},
    {"sec": "deals", "title": "Galaxy at Cannery: $5 matinees for 50+", "place": "Galaxy Luxury Theater, Cannery", "area": "North Las Vegas", "what": "Ages 50 and up, Tuesday to Thursday matinees. Tuesday is $6.50 for everyone with the free Galaxy card.", "url": "https://www.smartervegas.com/attractions/galaxy_luxury_theater_at_cannery.aspx", "source": "Smarter Vegas (offer listed through Dec 31, 2026)", "cost": "$5", "updated": "2026-11-28"},
    {"sec": "deals", "title": "AMC: half price Tuesdays and Wednesdays", "place": "AMC Town Square 18", "area": "South of the Strip", "what": "50% off with the free AMC Stubs card.", "url": "https://www.smartervegas.com/attractions/amc_town_square_18.aspx", "source": "Smarter Vegas (offer listed through Dec 31, 2026)", "cost": "Half price", "updated": "2026-11-28"},
    {"sec": "deals", "title": "Regal Value Tuesdays: $8 movies", "place": "Regal Cinebarre, Palace Station", "area": "West of the Strip", "what": "$8 tickets and half-off popcorn for free Regal Crown Club members.", "url": "https://www.smartervegas.com/attractions/regal_cinebarre_at_palace_station.aspx", "source": "Smarter Vegas (offer listed through Dec 31, 2026)", "cost": "$8", "updated": "2026-11-28"},
    {"sec": "deals", "title": "Locals' dining deals list", "place": "Restaurants and taverns all over town", "area": "All over", "what": "Cheap breakfasts, happy hours and weekly specials, kept up to date by Smarter Vegas. Tavern specials (like Dotty's in North Las Vegas) get their own list once the weekly pull is built.", "url": "https://www.smartervegas.com/dining-deals.aspx", "source": "Smarter Vegas", "updated": "2026-11-28"},
    {"sec": "season", "title": "Fourth of July: Summerlin Patriotic Parade and fireworks", "place": "Summerlin; fireworks across the valley", "area": "Summerlin", "what": "The big hometown parade on the morning of July 4 (free, about 70 entries in 2026), then fireworks at night. 2027 details come in June.", "from": "2027-06-01", "to": "2027-07-05", "url": "https://news3lv.com/news/local/32nd-summerlin-council-patriotic-parade-marks-america250-with-70-entries", "source": "News 3; Las Vegas Sun", "cost": "Free", "vet": True},
]

CAPITAL_ONGOING = {"checked": "2026-11-28", "items": [
    {"sec": "shows", "title": "Proctors", "place": "Proctors", "area": "Hometown", "what": "The big theater on State Street: Broadway tours, comedy and concerts.", "url": "https://www.atproctors.org", "source": "Proctors", "pending": True},
    {"sec": "shows", "title": "Palace Theatre", "place": "Palace Theatre", "area": "Albany", "what": "A 1931 movie palace with comedy, concerts and the Albany Symphony.", "url": "https://www.palacealbany.org", "source": "Palace Theatre", "pending": True},
    {"sec": "shows", "title": "Troy Savings Bank Music Hall", "place": "Troy Music Hall", "area": "Troy", "what": "A famous-sounding 1875 concert hall over a bank, known for its organ.", "url": "https://www.troymusichall.org", "source": "Troy Music Hall", "pending": True},
    {"sec": "shows", "title": "The Egg", "place": "Empire State Plaza", "area": "Albany", "what": "The egg-shaped theater on the Plaza: folk, comedy, dance.", "url": "https://www.theegg.org", "source": "The Egg", "pending": True},
    {"sec": "new", "title": "New York State Museum", "place": "Empire State Plaza", "area": "Albany", "what": "The state's big museum: a mastodon, a carousel, New York history. Free.", "url": "https://www.nysm.nysed.gov", "source": "Wonderful Museums; iLoveNY", "cost": "Free"},
    {"sec": "new", "title": "Albany Center Gallery", "place": "Albany Center Gallery", "area": "Albany", "what": "Shows by local artists. Exhibits and openings are free.", "url": "https://www.albanycentergallery.org", "source": "Wonderful Museums", "cost": "Free"},
    {"sec": "new", "title": "Arts Center of the Capital Region", "place": "Arts Center", "area": "Troy", "what": "Gallery shows in downtown Troy, free and open to the public.", "url": "https://capartscenter.org", "source": "Which Museum", "cost": "Free"},
    {"sec": "new", "title": "Five Rivers Environmental Education Center", "place": "Five Rivers", "area": "Delmar", "what": "Easy trails, ponds and birds run by the state. Free.", "url": "https://dec.ny.gov/places/five-rivers-environmental-education-center", "source": "NYS DEC", "cost": "Free"},
    {"sec": "new", "title": "Albany Pine Bush Discovery Center", "place": "Pine Bush Preserve", "area": "Albany", "what": "A rare pine barrens with an indoor nature center and short trails.", "url": "https://albanypinebush.org", "source": "Albany Pine Bush Preserve"},
    {"sec": "new", "title": "miSci, Museum of Innovation and Science", "place": "miSci", "area": "Hometown", "what": "Science, GE history and a planetarium. Check the site for prices.", "url": "https://www.misci.org", "source": "miSci"},
    # T1101 (2026-11-28): free museum entry with a library card, checked on each library's own page that day
    {"sec": "new", "title": "Free museum passes: Troy Public Library", "place": "Troy Public Library", "area": "Troy", "what": "Borrow a pass with your library card for free entry to the Albany Institute, Burden Iron Works, USS Slater, Empire State Aerosciences Museum, Hart-Cluett and more; miSci is half off.", "url": "https://www.thetroylibrary.org/library-launches-a-new-museum-pass-program/", "source": "Troy Public Library", "cost": "Free with a library card", "updated": "2026-11-28"},
    {"sec": "new", "title": "Museum and Adventure Passes: Albany Public Library", "place": "Albany Public Library", "area": "Albany", "what": "Reserve a museum or NY State Parks Empire Pass online for a day, then pick it up at the library.", "url": "https://www.albanypubliclibrary.org/museum-adventure-pass/", "source": "Albany Public Library", "cost": "Free with a library card", "updated": "2026-11-28"},
    {"sec": "new", "title": "Shaker Heritage Society", "place": "1848 Shaker Meeting House", "area": "Colonie", "what": "The first Shaker settlement in America, by the airport: museum, shop, herb garden and the grave of Mother Ann Lee. Docent tours at 11 and 1 in season.", "url": "https://www.shakerheritage.org/visit/", "source": "Shaker Heritage Society", "cost": "Suggested donation $5", "updated": "2026-11-28"},
    {"sec": "vets", "title": "Free lifetime pass to national parks", "place": "Saratoga National Historical Park and more", "area": "Nearby", "what": "Veterans get the Military Lifetime Pass free at a park gate or on Recreation.gov.", "url": "https://www.nps.gov/planyourvisit/veterans-and-gold-star-families-free-access.htm", "source": "National Park Service", "cost": "Free"},
    {"sec": "vets", "title": "NY State Parks Lifetime Liberty Pass", "place": "New York state parks", "area": "New York", "what": "New York resident veterans with a qualifying service-connected disability get free state park entry. Check the rules.", "url": "https://parks.ny.gov/admission/passes", "source": "NY State Parks", "cost": "Free"},
    {"sec": "black", "title": "Stephen and Harriet Myers Residence", "place": "194 Livingston Ave", "area": "Albany", "what": "An Underground Railroad home, tours and the yearly Underground Railroad conference.", "url": "https://undergroundrailroadhistory.org", "source": "Underground Railroad Education Center"},
    {"sec": "shows", "title": "Funny Bone Comedy Club", "place": "Crossgates Mall", "area": "Guilderland", "what": "Touring stand-up comics most weekends; free parking at the mall. Many shows are 18+ or 21+.", "url": "https://albany.funnybone.com/", "source": "Funny Bone; ticket listings 2026", "pending": True},
    {"sec": "landmarks", "title": "Uncle Sam's grave, Oakwood Cemetery", "place": "Oakwood Cemetery, 50 101st St", "area": "Troy", "what": "Samuel Wilson, the Troy meat packer behind 'Uncle Sam'. Follow the small signs from the south gate; open daily 7 am to 7:30 pm.", "url": "https://www.iloveny.com/listing/oakwood-cemetery-uncle-sams-gravesite/2955/", "source": "I Love NY; Atlas Obscura", "cost": "Free"},
    {"sec": "landmarks", "title": "Waterford Flight of Locks (Erie Canal)", "place": "Waterford Harbor Visitor Center, 1 Tugboat Alley", "area": "Waterford", "what": "Five locks lift boats 169 feet from the Hudson to the Mohawk. Visitor center open 7 am to 6 pm.", "url": "https://www.iloveny.com/listing/waterford-flight-of-locks/131379/", "source": "I Love NY; Mohawk Towpath Byway", "cost": "Free"},
    {"sec": "landmarks", "title": "Cohoes Falls", "place": "Falls View Park", "area": "Cohoes", "what": "A 75-foot waterfall on the Mohawk; the RiverSpark Visitor Center is at 58 Remsen St (Tue to Sat, 10 to 2).", "url": "https://www.canals.ny.gov/News/2019/Cohoes-Visitor-Center-Funded-by-Canal-Grant-Debuts", "source": "NY Canals; Albany.org", "cost": "Free"},
    {"sec": "landmarks", "title": "The Egg and the Empire State Plaza", "place": "Empire State Plaza", "area": "Albany", "what": "The egg-shaped theater, the reflecting pools, the State Museum and the Capitol in one walk.", "url": "https://www.theegg.org", "source": "The Egg", "cost": "Free to walk"},
    {"sec": "season", "title": "Bowman Orchards: apples and pumpkins", "place": "Bowman Orchards", "area": "Rexford", "what": "Pick-your-own apples and pumpkins in the fall. Check the farm for this year's dates.", "from": "2027-08-25", "to": "2027-10-31", "url": "https://www.bowmanorchards.com", "source": "Bowman Orchards (dates: check)"},
    {"sec": "black", "title": "Chalked Up(state) queer climbing", "place": "Albany's Indoor Rockgym and gyms in Latham, Troy, Clifton Park", "area": "Albany", "what": "LGBTQ+ climbing meet-ups, free; the Albany one is the last Monday of the month. Beginners welcome.", "url": "https://www.eventbrite.com/cc/capital-region-chalked-upstate-1267669", "source": "CRUX LGBTQIA+ Climbing (Eventbrite)", "cost": "Free", "updated": "2026-11-28"},
    {"sec": "deals", "title": "Spectrum 8 Theatres", "place": "290 Delaware Ave", "area": "Albany", "what": "The local art-house theater. Listed prices: $8.25 seniors, $8.50 matinees and Tuesdays.", "url": "https://www.cinemaclock.com/movie-theaters/scene-one-spectrum-8-theatres", "source": "Cinemaclock (prices: check)", "cost": "$8.25 seniors", "updated": "2026-11-28"},
    {"sec": "deals", "title": "the store and Price Chopper weekly flyer", "place": "the store / Price Chopper stores", "area": "All over", "what": "This week's grocery sales; the flyer changes every week.", "url": "https://shop.pricechopper.com/store/price-chopper-ny/pages/flyers", "source": "Price Chopper", "updated": "2026-11-28"},
    {"sec": "deals", "title": "Stewart's Shops", "place": "Stewart's Shops", "area": "All over", "what": "The local ice cream and gas chain; monthly specials and the famous sundaes.", "url": "https://www.stewartsshops.com", "source": "Stewart's Shops", "updated": "2026-11-28"},
]}

EXAMPLES = [  # Capital District has no feeds yet: layout examples only, marked as such
    ("Example: library book talk", "Library", "2026-12-04T13:00:00-05:00", "Albany Public Library", "Albany", True, True),
    ("Example: holiday greens show", "Festivities", "2026-12-05T10:00:00-05:00", "Troy Atrium", "Troy", True, False),
    ("Example: comedy night", "Comedy", "2026-12-05T20:00:00-05:00", "Proctors", "Hometown", False, False),
    ("Example: symphony holiday concert", "Music", "2026-12-06T15:00:00-05:00", "Palace Theatre", "Albany", False, True),
    ("Example: senior lunch and bingo", "Food", "2026-12-08T11:30:00-05:00", "Community center", "Hometown", True, True),
    ("Example: museum gallery talk", "Attractions", "2026-12-09T12:00:00-05:00", "New York State Museum", "Albany", True, True),
    ("Example: veterans coffee hour", "Other", "2026-12-10T09:00:00-05:00", "Library branch", "Troy", True, True),
]


SUBS = {  # child menus: (parent, sub, test on the title) - first match wins; season subs are worked out on the page
    "vegas": [("shows", "Cirque du Soleil", r"Cirque"), ("shows", "Comedy clubs", r"Comedy|Laugh|Wiseguys|Delirious"),
              ("deals", "Movies", r"movie|matinee"), ("deals", "Food and drink", r"."),
              ("shows", "Headliners", r"."),
              ("new", "Gardens and wildlife", r"Wildlife|Conservatory|Springs Preserve"),
              ("new", "Museums and college", r"Museum|UNLV|CSN"), ("new", "Food and places", r"."),
              ("vets", "Free passes", r"pass|permit"), ("vets", "Discounts", r"discount"), ("vets", "Help", r"."),
              ("black", "Places and groups", r".")],
    "capital": [("shows", "Comedy clubs", r"Funny Bone"), ("shows", "Stages", r"."),
                ("landmarks", "History", r"Uncle Sam|Egg"), ("landmarks", "Canal and falls", r"."),
                ("deals", "Movies", r"Theatre|movie"), ("deals", "Groceries and treats", r"."), ("new", "Nature", r"Five Rivers|Pine Bush"), ("new", "Museums and galleries", r"."),
                ("vets", "Free passes", r"."), ("black", "LGBTQ+", r"queer|LGBTQ"), ("black", "Black history", r".")],
}
SUB_ORDER = {"shows": ["Cirque du Soleil", "Headliners", "Comedy clubs", "Stages"],
             "deals": ["Movies", "Food and drink", "Groceries and treats"], "landmarks": ["History", "Canal and falls"],
             "new": ["Gardens and wildlife", "Nature", "Museums and college", "Museums and galleries", "Food and places"],
             "vets": ["Happening now", "Coming up", "Free passes", "Discounts", "Help"], "season": ["Happening now", "Coming up"],
             "black": ["Happening now", "Coming up", "Places and groups"],
             "news": ["Free and deals", "Shows and comedy", "Veterans", "Seniors", "Holidays and events", "Black community", "Food help"]}


def assign_subs(items, city):
    import re
    for i in items:
        for sec, sub, rx in SUBS[city]:
            if i["sec"] == sec and re.search(rx, i["title"], re.I):
                i["sub"] = sub
                break
    return items


def capital_events():
    out = []
    for i, (t, c, w, p, a, free, sen) in enumerate(EXAMPLES):
        out.append({"title": t, "cat": c, "when": w, "place": p, "area": a, "free": free, "senior": sen,
                    "pick": i in (2, 3, 5, 6), "url": "https://www.albany.com/events/", "source": "Example only (not a real listing)"})
    return out


SHORT = {"Festivities": "Holiday", "Attractions": "Sights"}

COLORS_V = {"Comedy": "#FF5DA2", "Music": "#B79CFF", "Dance": "#FF9F5A", "Theater": "#FF7FB0", "Attractions": "#49E6E0",
            "Food": "#7EE08A", "Library": "#6FD3F2", "Festivities": "#FFC83D", "Sports": "#C9C2CC", "Other": "#D7C7D0"}
COLORS_C = {"Comedy": "#F28B6B", "Music": "#B7A6F0", "Dance": "#F2A65A", "Theater": "#E0789A", "Attractions": "#8CD3E3",
            "Food": "#9CD67E", "Library": "#7FB8E8", "Festivities": "#F2B84B", "Sports": "#C9CED3", "Other": "#D3DCE3"}


LEAFLET = ('<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.css" '
           'integrity="sha384-c6Rcwz4e4CITMbu/NBmnNS8yN2sC3cUElMEMfP3vqqKFp7GOYaaBBCqmaWBjmkjb" crossorigin="anonymous">\n'
           '<script src="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.js" '
           'integrity="sha384-NElt3Op+9NBMCYaef5HxeJmU4Xeard/Lku8ek6hoPTvYkQPh3zLIrJP7KiRocsxO" crossorigin="anonymous"></script>\n')
LOADER = """await (async () => {  // live page: the data files beside index.html, refreshed by the NUC crons
  const j = f => fetch(f, {cache: "no-store"}).then(r => r.ok ? r.json() : null).catch(() => null);
  const [e, o, n, w, p] = await Promise.all(["events.json", "ongoing.json", "news.json", "weather.json", "places.json"].map(j));
  return {start: e?.start, end: e?.end, events: e?.events || [], ongoing: o || {items: []}, news: n?.items || [],
          weather: w || [], places: p || [], theme: THEME};
})()"""


def build_live(out_dir, title, tokens, signclass, sky, theme, ongoing, color="#2B0820"):
    """The real page (T1094): same template, data fetched at load time, fonts from ../fonts, Leaflet map."""
    body = (TPL.replace("{{TITLE}}", title).replace("/*TOKENS*/", tokens)
            .replace("{{SIGNCLASS}}", signclass).replace("{{SKYLINE}}", sky))
    body = re.sub(r'<link rel="stylesheet" href="https://fonts\.googleapis\.com[^>]*>\n', "", body)
    body = body.replace('<meta name="claude:viewport-fit-sides" content="cover">\n', "")
    theme_js = json.dumps(theme, ensure_ascii=False).replace("</", "<\\/")
    old = "<script>\nconst DATA = /*DATA*/;"
    assert old in body
    body = body.replace(old, '<script type="module">\nconst THEME = ' + theme_js + ";\nconst DATA = " + LOADER + ";")
    head_end = body.index('<div class="wrap">')
    html = ("<!doctype html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n"
            "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1,viewport-fit=cover\">\n"
            "<meta name=\"robots\" content=\"noindex, nofollow\">\n<meta name=\"theme-color\" content=\"" + color + "\">\n"
            "<link rel=\"stylesheet\" href=\"../fonts/fonts.css\">\n" + LEAFLET
            + body[:head_end] + "</head>\n<body>\n" + body[head_end:].rstrip() + "\n</body>\n</html>\n")
    out = Path(out_dir)
    out.mkdir(exist_ok=True)
    (out / "index.html").write_text(html, encoding="utf-8")
    (out / "ongoing.json").write_text(json.dumps(ongoing, ensure_ascii=False, indent=1), encoding="utf-8")
    print("live", out, len(html))

def places(city):
    """OSM restaurants (osm_places.py output) if present; [] keeps the page working without them."""
    f = HERE / f"site/places-{city}.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else []


def build(out, title, fontq, tokens, signclass, sky, data):
    html = (TPL.replace("{{TITLE}}", title).replace("{{FONTQ}}", fontq).replace("/*TOKENS*/", tokens)
            .replace("{{SIGNCLASS}}", signclass).replace("{{SKYLINE}}", sky)
            .replace("/*DATA*/", json.dumps(data, ensure_ascii=False).replace("</", "<\\/")))
    (HERE / out).write_text(html, encoding="utf-8")
    print(out, len(html))


def main():
    ev = json.loads((HERE / "site/events.json").read_text(encoding="utf-8"))
    keep = ("title", "when", "place", "area", "cat", "free", "senior", "pick", "url", "source", "lat", "lon")
    og = json.loads((HERE / "ongoing.json").read_text(encoding="utf-8"))
    og.pop("_about", None)
    og["items"] = assign_subs(og["items"] + VEGAS_EXTRA, "vegas")
    news = json.loads((HERE / "site/news.json").read_text(encoding="utf-8"))["items"][:14]
    vd = {
        "start": ev["start"], "end": ev["end"], "events": [{k: e.get(k) for k in keep} for e in ev["events"]],
        "ongoing": og, "news": [{k: n[k] for k in ("title", "url", "source", "topic", "when")} for n in news], "weather": WX[0], "places": places("vegas"),
        "theme": {"tz": "America/Los_Angeles", "place": "Las Vegas", "center": [36.15, -115.17], "kicker": "Las Vegas, for Mom", "title": "This Week in Vegas",
                  "preview": "Design preview 2 with this week's real list (Dec 4 to 10). The live page adds the map and refreshes every Wednesday.",
                  "machine": "Feeling lucky?", "machineLede": "Pull the lever and the reels pick something for you this week. Comedy and picks come up more often.",
                  "button": "Pull the lever", "spinning": "Spinning…", "winIdle": "Tap the gold button to spin.", "winTag": "Your pick",
                  "idle": ["Comedy", "Fri", "Spin me"], "subOrder": SUB_ORDER, "colors": COLORS_V, "ics": "https://tour.example.com/vegas/picks.ics",
                  "alwaysLede": "Big shows all year, free museums and wildlife, veteran deals, holidays, the Black community and good local news.",
                  "tabs": [["shows", "Big shows"], ["deals", "Deals"], ["new", "Free and new"], ["vets", "Veterans"], ["season", "Holidays"], ["black", "Community"], ["news", "News"]],
                  "areaEg": "Henderson or the Strip", "short": SHORT, "pending": {"shows": "Showtimes and the cheapest seats for these shows, pulled every Wednesday once Ticketmaster approves our free key.",
                  "deals": "This week's movies and prices, and tavern specials like Dotty's, pulled every week."},
                  "foot": "An unofficial list made at home for family. It is not run by any group listed. Check each event's own page before you go."}}
    build("vegas-slot-week.html", "Vegas Slot Week", "Bungee", VEGAS_TOKENS, "lights", VEGAS_SKY, vd)
    build_live(HERE / "live-vegas", "This Week in Vegas", VEGAS_TOKENS, "lights", VEGAS_SKY, {**vd["theme"], "preview": ""}, vd["ongoing"])
    cd = {
        "start": "2026-12-04T00:00:00-05:00", "end": "2026-12-11T00:00:00-05:00", "events": capital_events(),
        "places": places("capital"), "ongoing": {**CAPITAL_ONGOING, "items": assign_subs(CAPITAL_ONGOING["items"], "capital")}, "news": [], "weather": WX[1],
        "theme": {"tz": "America/New_York", "place": "the Capital District", "center": [42.70, -73.80], "kicker": "Albany, Troy, Hometown", "title": "This Week in the Capital District",
                  "preview": "Design preview: the template for the Capital District. Events here are labelled examples until the local feeds are set up; museums, stages and weather are real.",
                  "machine": "Next departure", "machineLede": "Like the board at Albany-Rensselaer station: tap and it posts an outing for you this week.",
                  "button": "Post my next outing", "spinning": "Updating the board…", "winIdle": "Tap the gold button to post an outing.", "winTag": "Now boarding",
                  "idle": ["Music", "Sat", "Your outing"], "subOrder": SUB_ORDER, "colors": COLORS_C, "ics": "https://tour.example.com/capital/picks.ics",
                  "alwaysLede": "Big stages, free museums and nature, veteran deals, holidays and Black history in the Capital District.",
                  "tabs": [["shows", "Stages and comedy"], ["landmarks", "Landmarks"], ["deals", "Deals"], ["new", "Free museums"], ["vets", "Veterans"], ["season", "Seasons"], ["black", "Community"], ["news", "News"]],  # News: T1101, capital_news.py
                  "areaEg": "Troy or Hometown", "short": SHORT, "pending": {"shows": "Showtimes and prices once the local feeds are set up.",
                  "deals": "What's playing at Spectrum 8 and this week's flyer deals, pulled every week."},
                  "foot": "An unofficial list made at home for family and friends. Check each place's own page before you go."}}
    build("capital-week.html", "Capital District Week", "Alfa+Slab+One", CAPITAL_TOKENS, "", CAPITAL_SKY, cd)
    build_live(HERE / "live-capital", "This Week in the Capital District", CAPITAL_TOKENS, "", CAPITAL_SKY,
               {**cd["theme"], "preview": ""}, cd["ongoing"], color="#1C2731")


if __name__ == "__main__":
    main()
