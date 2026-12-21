"""genre_map.py - step 5 of the music naming fix (12-13, Jason: "Broad + one style").
gmap(raw) -> (broad, style) or (None, None) when raw is noise ("Other", "Unknown genre", "Tag", an artist name...).
Broad: first rule whose keywords appear in the raw text, in priority order (so "Drum And Bass Electronic Rock" is
Drum & Bass, not Rock). Style: the first named sub-style found, only when it belongs to that broad genre.
Written to the file as "Broad; Style" (Navidrome splits genres on ";")."""
import re

BROAD = [  # (broad genre, keywords) - checked in this order
    ("Rock", ["rap rock", "rapcore", "funk rock", "reggae rock", "folk rock", "latin rock", "country rock", "dance rock"]),
    ("Punk", ["ska punk", "punk"]),
    ("Drum & Bass", ["drum and bass", "drum & bass", "drum n bass", "drum 'n' bass", "drum'n'bass", "drum  bass", "dnb",
                     "d'n'b", "jungle", "neurofunk", "liquid funk", "techstep", "darkstep", "hardstep", "trancestep"]),
    ("Trance", ["trance", "hands up"]),
    ("Hard Dance", ["happy hardcore", "uk hardcore", "gabber", "hardstyle", "jumpstyle", "speedcore", "hard dance",
                    "breakbeat hardcore", "rave"]),
    ("House", ["house", "uk garage", "bassline"]),
    ("Techno", ["techno", "minimal"]),
    ("Hip-Hop", ["hip hop", "hip-hop", "rap", "rapping", "crunk", "g-funk", "drill", "hyphy", "grime", "dirty south", "horrorcore",
                 "snap music", "bounce music", "trap music", "mafioso"]),
    ("R&B", ["r&b", "rnb", "r b", "r & b", "r and b", "rhythm and blues", "rhythum and blues", "swingbeat",
             "new jack swing", "urban contemporary", "minneapolis sound"]),
    ("Soul", ["soul", "motown", "doo-wop"]),
    ("Funk", ["funk"]),
    ("Gospel", ["gospel"]),
    ("Reggae", ["reggae", "dancehall", "dub", "ska"]),
    ("Jazz", ["jazz", "bossa nova", "swing"]),
    ("Blues", ["blues"]),
    ("Metal", ["metal", "goregrind"]),
    ("Rock", ["rock", "new wave", "post-punk", "grunge", "dark wave", "alternative", "indie", "psychedelic", "rockabilly"]),
    ("Country", ["country"]),
    ("Latin", ["latin", "reggaeton", "bachata", "salsa"]),
    ("Folk", ["folk"]),
    ("Classical", ["classical"]),
    ("Soundtrack", ["soundtrack", "film score", "stage and screen"]),
    ("Chill", ["ambient", "chillout", "downtempo", "trip hop", "new age", "lounge"]),
    ("Dance", ["eurodance", "euro house", "dance", "disco", "hi-nrg", "club", "italo"]),
    ("Electronic", ["electronic", "electronica", "edm", "electro", "dubstep", "breakbeat", "breaks", "big beat", "bass",
                    "intelligent dance", "industrial", "synthwave"]),
    ("Pop", ["pop", "top 40", "teen", "girl group", "ballad", "synthpop", "europop", "adult contemporary"]),
    ("R&B", ["urban"]),
    ("Holiday", ["christmas"]),
    ("World", ["world music"]),
    ("Spoken", ["spoken word", "audio book", "children's music"]),
]
STYLE = {  # broad -> sub-styles to look for, most specific first
    "Trance": ["Vocal Trance", "Uplifting Trance", "Progressive Trance", "Psychedelic Trance", "Psytrance", "Goa Trance",
               "Hard Trance", "Tech Trance", "Eurotrance", "Balearic Trance", "Ambient Trance", "Hands Up"],
    "Drum & Bass": ["Liquid Funk", "Neurofunk", "Jungle", "Techstep", "Darkstep", "Jump Up"],
    "House": ["Deep House", "Progressive House", "Electro House", "Future House", "Tech House", "Hard House",
              "French House", "Acid House", "Hip House", "Big Room House", "UK Garage"],
    "Techno": ["Minimal Techno", "Acid Techno", "Detroit Techno"],
    "Hard Dance": ["Happy Hardcore", "UK Hardcore", "Hardstyle", "Gabber", "Jumpstyle"],
    "Hip-Hop": ["East Coast Hip Hop", "West Coast Hip Hop", "Southern Hip Hop", "Gangsta Rap", "Alternative Hip Hop",
                "Old-School Hip Hop", "Conscious Hip Hop", "Jazz Rap", "Pop Rap", "Trap Music", "Crunk", "G-Funk", "Grime",
                "Drill", "UK Rap", "Latin Hip Hop"],
    "R&B": ["Contemporary R&B", "New Jack Swing", "Alternative R&B", "Swingbeat"],
    "Soul": ["Neo Soul", "Northern Soul", "Blue-Eyed Soul", "Hip Hop Soul", "Motown", "Doo-Wop", "Pop Soul"],
    "Funk": ["Jazz-Funk", "Disco Funk", "Synth Funk", "Funk Rock"],
    "Rock": ["Rap Rock", "Rapcore", "Funk Rock", "Alternative Rock", "Indie Rock", "Hard Rock", "Psychedelic Rock", "Classic Rock", "Soft Rock", "Pop Rock",
             "Progressive Rock", "Punk Rock", "Folk Rock", "Glam Rock", "Blues Rock", "Rap Rock", "New Wave", "Post-Punk"],
    "Metal": ["Heavy Metal", "Nu Metal", "Thrash Metal", "Death Metal", "Industrial Metal", "Gothic Metal"],
    "Punk": ["Hardcore Punk", "Ska Punk", "Pop-Punk", "Punk Rock"],
    "Pop": ["Synth-Pop", "Dance-Pop", "Electropop", "Art Pop", "Indie Pop", "Teen Pop", "K-Pop", "J-Pop", "Dream Pop"],
    "Dance": ["Eurodance", "Disco", "Nu-Disco", "Italo Dance", "Hi-Nrg"],
    "Electronic": ["Dubstep", "Breakbeat", "Big Beat", "Electro", "Trip Hop", "IDM", "Industrial"],
    "Chill": ["Trip Hop", "Downtempo", "Chillout", "Ambient"],
    "Reggae": ["Dancehall", "Dub", "Ska", "Reggae Rock"],
    "Jazz": ["Smooth Jazz", "Jazz Fusion", "Latin Jazz", "Bossa Nova", "Swing"],
    "Latin": ["Reggaeton", "Bachata", "Latin Pop"],
}
NOISE = re.compile(r"^(other|unknown( genre)?|genre|misc|tag|remix|cover|featuring|live|data & other|\d0s|american|"
                   r"female vocalists|romantic|instrumental|independent music|mashup|heard on pandora)$", re.I)


def norm(s):
    s = (s or "").lower().replace("-", " ").replace("_", " ")
    return " " + re.sub(r"\s+", " ", s).strip() + " "


EXACT = {  # whole-name matches checked first (a short name that the priority order would file wrongly)
    "indie pop": ("Pop", "Indie Pop"), "dream pop": ("Pop", "Dream Pop"), "art pop": ("Pop", "Art Pop"),
    "synth pop": ("Pop", "Synth-Pop"), "synthpop": ("Pop", "Synth-Pop"), "electropop": ("Pop", "Electropop"),
    "teen pop": ("Pop", "Teen Pop"), "k pop": ("Pop", "K-Pop"), "j pop": ("Pop", "J-Pop"), "dance pop": ("Pop", "Dance-Pop"),
}


def gmap(raw):
    raw = (raw or "").strip()
    if not raw or NOISE.match(raw):
        return None, None
    n = norm(raw)
    if n.strip() in EXACT:
        return EXACT[n.strip()]
    for broad, keys in BROAD:
        if any(norm(k) in n or (len(k) > 4 and norm(k).strip() in n) for k in keys):
            style = next((s for s in STYLE.get(broad, []) if norm(s) in n and s.lower() != broad.lower()), None)
            return broad, style
    return None, None


def as_tag(raw):
    b, s = gmap(raw)
    return None if not b else (f"{b}; {s}" if s else b)
