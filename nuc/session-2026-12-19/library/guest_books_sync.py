#!/usr/bin/env python3
"""guest_books_sync.py (2026-12-19): share new books with the Kavita Guest library (what Robin Lee and other guests get).

Runs from cron on the NUC every 10 minutes. Copies only, never deletes, never overwrites (--ignore-existing).
1. Whole folders that are meant to be shared: shared/garden catalogs/guides/reference/plant collections,
   jason/library (classic books) and jason/Autism books.
2. New PDFs/EPUBs dropped at the top of jason/ (Novashare puts uploads there, next to private files):
   each one is read (file name + first 3 pages, via pypdf inside the intake container, which mounts
   /home/user/documents as /srv/books) and copied ONLY if it is clearly about plants/seeds/gardens
   (-> guest/Plant catalogs) and shows no sign of being personal. Autism uploads are only flagged in the log
   (share one by moving it to jason/Autism books). Everything else stays private (deny by default).
   Each file is decided once (state file) after it has been unchanged for 5 minutes (upload finished).
Log: ~/guest-books-sync.log. Decisions: ~/.local/state/guest-books-sync/decided.tsv (delete a line to re-check).
"""
import json, os, re, subprocess, sys, time, unicodedata

DOCS = "/home/user/documents"
GUEST = f"{DOCS}/guest"
FOLDERS = [  # (source, guest destination)
    ("/mnt/vault/documents/shared/garden/Catalogues", "Plant catalogs"),
    ("/mnt/vault/documents/shared/garden/Reference", "Garden reference"),
    ("/mnt/vault/documents/shared/garden/Guides", "Garden guides"),
    ("/mnt/vault/documents/shared/garden/Plant collections", "Plant collections"),
    (f"{DOCS}/jason/library", "Library"),
    (f"{DOCS}/jason/Autism books", "Autism"),
    (f"{DOCS}/jason/Share with guests", "Shared by Jason"),  # explicit opt-in: anything Jason drops here
]
CATALOG_WORD = re.compile(r"\b(catalog(ue)?s?|seeds?|nursery|varieties)\b", re.I)
REVIEW = os.path.expanduser("~/guest-books-review.txt")
STATE = os.path.expanduser("~/.local/state/guest-books-sync/decided.tsv")
# Whole words only; vague words (annual, plant, zone, catalog alone) left out on purpose (security review 2026-12-19:
# substring matches like "implant" or "annual report" could share a private file).
PLANT = re.compile(r"\b(seeds?|seedlings?|perennials?|shrubs?|bulbs?|vegetables?|tomato(es)?|flowers?|horticultur\w*|"
                   r"botanical|growers?|cultivars?|varieties|herbs?|orchards?|germination|pollinators?|"
                   r"hardiness|nursery|gardens?|gardening|days to maturity|full sun|part shade)\b", re.I)
AUTISM = re.compile(r"\b(autism|autistic|asperger\w*|neurodiver\w*|neurotypical)\b", re.I)
# Anything that looks personal is never shared, whatever it scores.
PRIVATE = re.compile(r"\b(jason|Owner|veterans?\s+affairs|va\s*form\w*|claim\w*|c-?file|patient\w*|diagnos\w*|"
                     r"prescri\w*|medical\s+record\w*|invoic\w*|statement\w*|acc(oun)?t\.?\s*(number|no\.?|#)|"
                     r"s\.?\s?s\.?\s?n\b\.?|social\s+security|date[\s._-]*of[\s._-]*birth|d\.?o\.?b\b\.?|confidential\w*|"
                     r"password\w*|resume\w*|transcript\w*|benefit\w*|disabilit\w*|insurance|policy\s+(number|no))", re.I)
MIN_TEXT = 500  # less readable text than this = cannot judge = review, never auto-share (fail closed)
TEXT_IN_INTAKE = r'''
import sys, json, pypdf
try:
    r = pypdf.PdfReader(sys.argv[1])
    pages = [(r.pages[i].extract_text() or "") for i in range(min(len(r.pages), 3))]
    print(json.dumps({"ok": True, "head": " ".join(pages)[:20000], "pages": len(r.pages)}))
except Exception as e:
    print(json.dumps({"ok": False, "err": type(e).__name__}))
'''

def log(msg):
    print(time.strftime("%Y-%m-%d %H:%M ") + msg, flush=True)

def sync_folders():
    for src, dest in FOLDERS:
        if not os.path.isdir(src):
            continue
        out = subprocess.run(["rsync", "-a", "--ignore-existing", "--itemize-changes", "--chmod=D775,F664",
                              "--include=*/", "--include=*.pdf", "--include=*.epub", "--exclude=*",
                              src + "/", f"{GUEST}/{dest}/"], capture_output=True, text=True)
        for line in out.stdout.splitlines():
            if line.startswith(">f"):
                log(f"shared folder copy: {dest}/{line.split(' ', 1)[1]}")

def norm(s):
    """Casefold and strip accents so "Résumé" and "RESUME" match the same pattern."""
    # Drop only accents (combining marks); any other non-ASCII char becomes a space so word boundaries survive
    # (security review 2026-12-19: "owner\u2022name" must not collapse to "ownername").
    # Invisible format chars (soft hyphen, zero-width space, BOM: category Cf) are removed, not spaced, so
    # "ja\u00adson" still reads "jason" (security review 2026-12-19, 4th pass).
    s = unicodedata.normalize("NFKD", s)
    return "".join("" if unicodedata.category(c) == "Cf" or unicodedata.combining(c) else (" " if ord(c) > 127 else c)
                   for c in s).casefold()

def norm_spaced(s):
    """Fourth variant for the personal-word check: invisible format chars become spaces ("social\u200bsecurity")."""
    s = unicodedata.normalize("NFKD", s)
    return "".join(" " if unicodedata.category(c) == "Cf" or ord(c) > 127 else c
                   for c in s if not unicodedata.combining(c)).casefold()

def private_hits(s):
    """Personal markers in ANY of four spellings of the text (raw, Cf deleted, Cf spaced, all non-ASCII deleted)."""
    return sum(score(PRIVATE, v) for v in (s, norm(s), norm_spaced(s), norm_glued(s)))

def norm_glued(s):
    """Third variant for the personal-word check: every non-ASCII char removed (old behaviour)."""
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().casefold()

def letters(s):
    """Readable amount of text = ASCII letters only (spaces and symbols do not count)."""
    return sum(1 for c in s if c.isascii() and c.isalpha())

def text_of(name):
    """(ok, normalised first-3-pages text, raw text) read inside the intake container. EPUB/failure/timeout -> ok False (fail closed).
    Whole-document scanning was tried 2026-12-19 and dropped: every long catalog contains words like
    "statement" or "claim" (Fedco: 106 hits), so nothing would ever share, and 600-page reads took >10 min."""
    if not name.lower().endswith(".pdf"):
        return False, "", ""
    try:
        r = subprocess.run(["docker", "exec", "-i", "intake", "python3", "-", f"/srv/books/jason/{name}"],
                           input=TEXT_IN_INTAKE, capture_output=True, text=True, timeout=180)
        d = json.loads(r.stdout)
    except (subprocess.TimeoutExpired, ValueError):
        return False, "", ""
    head = d.get("head", "")
    return bool(d.get("ok")), norm(head), head

def score(pat, s):
    return len(pat.findall(s))

def sort_new_uploads():
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    done = set()
    if os.path.exists(STATE):
        done = {l.split("\t")[0] for l in open(STATE, encoding="utf-8") if l.strip()}
    for name in sorted(os.listdir(f"{DOCS}/jason")):
        p = f"{DOCS}/jason/{name}"
        if name in done or not os.path.isfile(p) or not name.lower().endswith((".pdf", ".epub")):
            continue
        if time.time() - os.path.getmtime(p) < 300:
            continue  # still uploading
        ok, body, raw = text_of(name)
        hay = f"{norm(name)} {norm(name)} {body}"
        ps, as_ = score(PLANT, hay), score(AUTISM, hay)
        # personal markers in the name or first 3 pages, raw AND normalised text; either match blocks sharing
        pv = private_hits(f"{name} {raw}")
        readable = ok and letters(body) >= MIN_TEXT
        body_plant = score(PLANT, body)  # plant words in the pages themselves, not just the file name
        # Deny by default: only clear plant/seed catalogs are copied, and never anything that looks personal.
        # Autism uploads are NOT copied automatically (health topics can be private); they are logged for Jason.
        looks_catalog = bool(CATALOG_WORD.search(f"{name} {body[:2000]}"))
        dest = ("Plant catalogs" if readable and pv == 0 and as_ == 0 and ps >= 10 and body_plant >= 8 and looks_catalog
                else None)
        if dest:
            os.makedirs(f"{GUEST}/{dest}", mode=0o775, exist_ok=True)
            subprocess.run(["cp", "--update=none", "--preserve=timestamps", p, f"{GUEST}/{dest}/"], check=True)
            os.chmod(f"{GUEST}/{dest}/{name}", 0o664)
        elif ps >= 3 or as_ >= 3 or looks_catalog or not readable:
            why = "autism book" if as_ > ps else "plant item"
            with open(REVIEW, "a", encoding="utf-8") as f:
                f.write(f"{time.strftime('%Y-%m-%d')}\t{name}\t{why}\tplant={ps} autism={as_} private={pv}\n")
            log(f"REVIEW {name}: maybe a {why}, not shared. To share: move it to jason/Share with guests"
                + (" or jason/Autism books." if why == "autism book" else "."))
        decision = dest or "kept private"
        with open(STATE, "a", encoding="utf-8") as f:
            f.write(f"{name}\t{decision}\tplant={ps}\tautism={as_}\tprivate={pv}\ttext={len(body)}\n")
        log(f"upload {name}: {decision} (plant {ps}, autism {as_}, private {pv}, text chars {len(body)})")

if __name__ == "__main__":
    sync_folders()
    sort_new_uploads()
