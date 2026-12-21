"""patch_build.py - one-off: add Deals/Landmarks/July 4th/Funny Bone/etc. to build_city.py (2026-11-28, Jason's review)."""
from pathlib import Path

p = Path(__file__).with_name("build_city.py")
s = p.read_text(encoding="utf-8")
if '"sec": "deals"' in s:
    raise SystemExit("already patched")

VEGAS_MORE = '''
    {"sec": "deals", "title": "Cinemark Discount Tuesdays: $5 movies", "place": "Century 18 at Sam's Town", "area": "East Las Vegas", "what": "Every Tuesday, online or at the box office.", "url": "https://www.smartervegas.com/attractions/century_18_at_sams_town.aspx", "source": "Smarter Vegas (offer listed through Dec 31, 2026)", "cost": "$5", "updated": "2026-11-28"},
    {"sec": "deals", "title": "Galaxy at Cannery: $5 matinees for 50+", "place": "Galaxy Luxury Theater, Cannery", "area": "North Las Vegas", "what": "Ages 50 and up, Tuesday to Thursday matinees. Tuesday is $6.50 for everyone with the free Galaxy card.", "url": "https://www.smartervegas.com/attractions/galaxy_luxury_theater_at_cannery.aspx", "source": "Smarter Vegas (offer listed through Dec 31, 2026)", "cost": "$5", "updated": "2026-11-28"},
    {"sec": "deals", "title": "AMC: half price Tuesdays and Wednesdays", "place": "AMC Town Square 18", "area": "South of the Strip", "what": "50% off with the free AMC Stubs card.", "url": "https://www.smartervegas.com/attractions/amc_town_square_18.aspx", "source": "Smarter Vegas (offer listed through Dec 31, 2026)", "cost": "Half price", "updated": "2026-11-28"},
    {"sec": "deals", "title": "Regal Value Tuesdays: $8 movies", "place": "Regal Cinebarre, Palace Station", "area": "West of the Strip", "what": "$8 tickets and half-off popcorn for free Regal Crown Club members.", "url": "https://www.smartervegas.com/attractions/regal_cinebarre_at_palace_station.aspx", "source": "Smarter Vegas (offer listed through Dec 31, 2026)", "cost": "$8", "updated": "2026-11-28"},
    {"sec": "deals", "title": "Locals' dining deals list", "place": "Restaurants and taverns all over town", "area": "All over", "what": "Cheap breakfasts, happy hours and weekly specials, kept up to date by Smarter Vegas. Tavern specials (like Dotty's in North Las Vegas) get their own list once the weekly pull is built.", "url": "https://www.smartervegas.com/dining-deals.aspx", "source": "Smarter Vegas", "updated": "2026-11-28"},
    {"sec": "season", "title": "Fourth of July: Summerlin Patriotic Parade and fireworks", "place": "Summerlin; fireworks across the valley", "area": "Summerlin", "what": "The big hometown parade on the morning of July 4 (free, about 70 entries in 2026), then fireworks at night. 2027 details come in June.", "from": "2027-06-01", "to": "2027-07-05", "url": "https://news3lv.com/news/local/32nd-summerlin-council-patriotic-parade-marks-america250-with-70-entries", "source": "News 3; Las Vegas Sun", "cost": "Free", "vet": True},'''

CAP_MORE = '''
    {"sec": "shows", "title": "Funny Bone Comedy Club", "place": "Crossgates Mall", "area": "Guilderland", "what": "Touring stand-up comics most weekends; free parking at the mall. Many shows are 18+ or 21+.", "url": "https://albany.funnybone.com/", "source": "Funny Bone; ticket listings 2026", "pending": True},
    {"sec": "landmarks", "title": "Uncle Sam's grave, Oakwood Cemetery", "place": "Oakwood Cemetery, 50 101st St", "area": "Troy", "what": "Samuel Wilson, the Troy meat packer behind 'Uncle Sam'. Follow the small signs from the south gate; open daily 7 am to 7:30 pm.", "url": "https://www.iloveny.com/listing/oakwood-cemetery-uncle-sams-gravesite/2955/", "source": "I Love NY; Atlas Obscura", "cost": "Free"},
    {"sec": "landmarks", "title": "Waterford Flight of Locks (Erie Canal)", "place": "Waterford Harbor Visitor Center, 1 Tugboat Alley", "area": "Waterford", "what": "Five locks lift boats 169 feet from the Hudson to the Mohawk. Visitor center open 7 am to 6 pm.", "url": "https://www.iloveny.com/listing/waterford-flight-of-locks/131379/", "source": "I Love NY; Mohawk Towpath Byway", "cost": "Free"},
    {"sec": "landmarks", "title": "Cohoes Falls", "place": "Falls View Park", "area": "Cohoes", "what": "A 75-foot waterfall on the Mohawk; the RiverSpark Visitor Center is at 58 Remsen St (Tue to Sat, 10 to 2).", "url": "https://www.canals.ny.gov/News/2019/Cohoes-Visitor-Center-Funded-by-Canal-Grant-Debuts", "source": "NY Canals; Albany.org", "cost": "Free"},
    {"sec": "landmarks", "title": "The Egg and the Empire State Plaza", "place": "Empire State Plaza", "area": "Albany", "what": "The egg-shaped theater, the reflecting pools, the State Museum and the Capitol in one walk.", "url": "https://www.theegg.org", "source": "The Egg", "cost": "Free to walk"},
    {"sec": "season", "title": "Bowman Orchards: apples and pumpkins", "place": "Bowman Orchards", "area": "Rexford", "what": "Pick-your-own apples and pumpkins in the fall. Check the farm for this year's dates.", "from": "2027-08-25", "to": "2027-10-31", "url": "https://www.bowmanorchards.com", "source": "Bowman Orchards (dates: check)"},
    {"sec": "black", "title": "Chalked Up(state) queer climbing", "place": "Albany's Indoor Rockgym and gyms in Latham, Troy, Clifton Park", "area": "Albany", "what": "LGBTQ+ climbing meet-ups, free; the Albany one is the last Monday of the month. Beginners welcome.", "url": "https://www.eventbrite.com/cc/capital-region-chalked-upstate-1267669", "source": "CRUX LGBTQIA+ Climbing (Eventbrite)", "cost": "Free", "updated": "2026-11-28"},
    {"sec": "deals", "title": "Spectrum 8 Theatres", "place": "290 Delaware Ave", "area": "Albany", "what": "The local art-house theater. Listed prices: $8.25 seniors, $8.50 matinees and Tuesdays.", "url": "https://www.cinemaclock.com/movie-theaters/scene-one-spectrum-8-theatres", "source": "Cinemaclock (prices: check)", "cost": "$8.25 seniors", "updated": "2026-11-28"},
    {"sec": "deals", "title": "the store and Price Chopper weekly flyer", "place": "the store / Price Chopper stores", "area": "All over", "what": "This week's grocery sales; the flyer changes every week.", "url": "https://shop.pricechopper.com/store/price-chopper-ny/pages/flyers", "source": "Price Chopper", "updated": "2026-11-28"},
    {"sec": "deals", "title": "Stewart's Shops", "place": "Stewart's Shops", "area": "All over", "what": "The local ice cream and gas chain; monthly specials and the famous sundaes.", "url": "https://www.stewartsshops.com", "source": "Stewart's Shops", "updated": "2026-11-28"},'''


def rep(old, new):
    global s
    assert old in s, old[:80]
    s = s.replace(old, new, 1)


rep('"cost": "Discount"},\n]\n\nCAPITAL_ONGOING', '"cost": "Discount"},' + VEGAS_MORE + '\n]\n\nCAPITAL_ONGOING')
rep('"source": "Underground Railroad Education Center"},\n]}', '"source": "Underground Railroad Education Center"},' + CAP_MORE + '\n]}')
rep('"pending": "Showtimes and prices for the big stages come once the feeds are set up.", ', '')
rep('("shows", "Comedy clubs", r"Comedy|Laugh|Wiseguys|Delirious"),',
    '("shows", "Comedy clubs", r"Comedy|Laugh|Wiseguys|Delirious"),\n              ("deals", "Movies", r"movie|matinee"), ("deals", "Food and drink", r"."),')
rep('"capital": [("shows", "Stages", r"."),',
    '"capital": [("shows", "Comedy clubs", r"Funny Bone"), ("shows", "Stages", r"."),\n'
    '                ("landmarks", "History", r"Uncle Sam|Egg"), ("landmarks", "Canal and falls", r"."),\n'
    '                ("deals", "Movies", r"Theatre|movie"), ("deals", "Groceries and treats", r"."),')
rep('("vets", "Free passes", r"."), ("black", "Places and groups", r".")],',
    '("vets", "Free passes", r"."), ("black", "LGBTQ+", r"queer|LGBTQ"), ("black", "Black history", r".")],')
rep('SUB_ORDER = {"shows": ["Cirque du Soleil", "Headliners", "Comedy clubs", "Stages"],',
    'SUB_ORDER = {"shows": ["Cirque du Soleil", "Headliners", "Comedy clubs", "Stages"],\n'
    '             "deals": ["Movies", "Food and drink", "Groceries and treats"], "landmarks": ["History", "Canal and falls"],')
rep('[["shows", "Big shows"], ["new", "Free and new"], ["vets", "Veterans"], ["season", "Holidays"], ["black", "Community"], ["news", "News"]]',
    '[["shows", "Big shows"], ["deals", "Deals"], ["new", "Free and new"], ["vets", "Veterans"], ["season", "Holidays"], ["black", "Community"], ["news", "News"]],\n'
    '                  "short": SHORT, "pending": {"shows": "Showtimes and the cheapest seats for these shows, pulled every Wednesday once Ticketmaster approves our free key.",\n'
    '                  "deals": "This week\'s movies and prices, and tavern specials like Dotty\'s, pulled every week."}')
rep('[["shows", "Big stages"], ["new", "Free museums"], ["vets", "Veterans"], ["season", "Holidays"], ["black", "Black history"]]',
    '[["shows", "Stages and comedy"], ["landmarks", "Landmarks"], ["deals", "Deals"], ["new", "Free museums"], ["vets", "Veterans"], ["season", "Seasons"], ["black", "Community"]],\n'
    '                  "short": SHORT, "pending": {"shows": "Showtimes and prices once the local feeds are set up.",\n'
    '                  "deals": "What\'s playing at Spectrum 8 and this week\'s flyer deals, pulled every week."}')
rep('COLORS_V = {', 'SHORT = {"Festivities": "Holiday", "Attractions": "Sights"}\n\nCOLORS_V = {')
p.write_text(s, encoding="utf-8")
print("patched")
