"""portfolio_build.py (2026-12-22): turn pick.json + AI write-ups into the Jellyfin "Portfolio" library entries.

Jason 12-22: movie-style entries ("like when you see a movie, it makes the metadata"), MD/JSON as the repeatable
source, webp to save space ("I don't want to waste space"), a still clip ("Still clip, card only"), and "a way to
organize it on the app and jellyfin". Organisation = what every Jellyfin app already shows for movies:
  Collections (<set>) = theme shelves, Genre = subject, People (<actor>) = named people/pets (tap a name -> their
  photos), Tags = Grade-X + Best-list names, Year = year taken, Rating = score/10 (sort by rating).
Stages:  prep   -> adds theme/assignment to pick.json, writes small 1024 px JPEGs for the AI (PORTFOLIO/small)
         render -> for each judged/<sha12>.json: cards (webp), 3 s still clip (clean card), .nfo, .md
                   into PORTFOLIO/out/<Folder>/ (folder = "<Title> - <sha6> (<year>)"); same input = same output.
Usage: py -3.14 portfolio_build.py prep|render [LIMIT]
"""
import concurrent.futures as cf, html, json, os, subprocess, sys, time
from PIL import Image, ImageOps

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import portfolio_card as card

ROOT = r"M:\photo-convert\portfolio"
PICK, SMALL, JUDGED, OUT = (os.path.join(ROOT, x) for x in ("pick.json", "small", "judged", "out"))
THEMES = [("Gardens & Flowers", {"garden", "flowers", "macro"}),
          ("Landscapes & Water", {"landscape", "panorama", "sky", "water"}),
          ("City & Night", {"city", "night", "cars"}),
          ("Animals", {"animals"}),
          ("Pets", {"cat", "dog"}),
          ("People & Moments", {"portrait", "selfie", "group", "kids", "party", "sports"}),
          ("Home, Food & Art", {"home", "food", "art", "general"})]


def theme(subject):
    return next((t for t, s in THEMES if subject in s), "Home, Food & Art")


def prep():
    pick = json.load(open(PICK, encoding="utf-8"))
    for p in pick:
        p["assignment"] = theme(p["subject"])
    json.dump(pick, open(PICK, "w", encoding="utf-8"), indent=0)
    os.makedirs(SMALL, exist_ok=True)

    def one(p):
        out = os.path.join(SMALL, p["sha"][:12] + ".jpg")
        # grade.rel can be a copy the duplicate clean-up moved away: use the first copy that still exists
        live = [r for r in [p["rel"]] + p.get("rels", []) if os.path.exists(os.path.join(card.PHOTOS, r.replace("/", os.sep)))]
        if not live:
            raise FileNotFoundError(p["rel"])
        p["rel"] = live[0]
        if not os.path.exists(out):
            im = ImageOps.exif_transpose(Image.open(os.path.join(card.PHOTOS, p["rel"].replace("/", os.sep)))).convert("RGB")
            im.thumbnail((1024, 1024), Image.LANCZOS)
            im.save(out + ".tmp", "JPEG", quality=85); os.replace(out + ".tmp", out)
    bad = 0
    with cf.ThreadPoolExecutor(8) as ex:
        for p, f in [(p, ex.submit(one, p)) for p in pick]:
            try:
                f.result()
            except Exception as e:
                bad += 1; print("small fail", p["rel"], type(e).__name__, e)
    pick = [p for p in pick if os.path.exists(os.path.join(SMALL, p["sha"][:12] + ".jpg"))]
    json.dump(pick, open(PICK, "w", encoding="utf-8"), indent=0)
    print(len(pick), "kept,", bad, "small failures (dropped)")


def safe(s):
    """Folder name from the model's title: allowlist (letters, digits, space, basic punctuation), no leading '-',
    max 60 chars. The title is model output and the name later goes through tar/ssh (12-22 security review)."""
    s = "".join(c for c in s if c.isalnum() or c in " ,'&!()-").strip(" .-")[:60].strip(" .-")
    return s or "Untitled"


def render_one(p, j):
    year = time.strftime("%Y", time.localtime(p["taken"])) if p.get("taken") else ""
    day = time.strftime("%B %-d, %Y" if os.name != "nt" else "%B %#d, %Y", time.localtime(p["taken"])) if p.get("taken") else ""
    title = j.get("title") or "Untitled"
    folder = f"{safe(title)} - {p['sha'][:6]}" + (f" ({year})" if year else "")
    d = os.path.join(OUT, folder)
    if os.path.exists(os.path.join(d, folder + ".nfo")):
        return "skip"
    os.makedirs(d, exist_ok=True)
    c = dict(p, title=title, notes=j["notes"], comment=j["comment"], assignment=p["assignment"], taken=day)
    tmp = os.path.join(d, "_tmp"); os.makedirs(tmp, exist_ok=True)
    card.teacher(c, tmp); card.clean(c, tmp)
    s12 = p["sha"][:12]
    Image.open(os.path.join(tmp, s12 + "-teacher.jpg")).save(os.path.join(d, folder + "-poster.webp"), "WEBP", quality=80)
    clean = Image.open(os.path.join(tmp, s12 + "-clean.jpg"))
    clean.save(os.path.join(d, folder + "-fanart.webp"), "WEBP", quality=80)
    clean.resize((1280, 720), Image.LANCZOS).save(os.path.join(tmp, "f.png"))
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-loop", "1", "-t", "3", "-i", os.path.join(tmp, "f.png"),
                    "-r", "1", "-c:v", "libx264", "-tune", "stillimage", "-crf", "26", "-pix_fmt", "yuv420p", "-an",
                    os.path.join(d, folder + ".mp4")], check=True)
    for f in os.listdir(tmp):
        os.remove(os.path.join(tmp, f))
    os.rmdir(tmp)
    e = html.escape
    notes = "\n".join(f"- {n['text']}" for n in sorted(j["notes"], key=lambda n: n.get("y", .5)))
    people = [n.split("-", 1)[1] for n in p["names"] if n.startswith(("Person-", "Pet-")) and n != "Person-Unknown person"]
    parts = " · ".join(f"{k.replace('aesthetic', 'look').capitalize()} {round(v * 10)}/10" for k, v in p["parts"].items()
                       if k in ("sharp", "light", "aesthetic", "subject"))
    md = (f"# {title}\n**{p['grade']}** · {p['score']}/100 · {'★' * card.STARS[p['letter']]} · "
          f"{p['subject'].capitalize()} · {day}\n\n*Assignment: {p['assignment']}*\n\n## Teacher's notes\n{notes}\n\n"
          f"## Comment\n{j['comment']}\n\n{parts}\n\n"
          + (f"People: {', '.join(people)}\n\n" if people else "")
          + f"<sub>Photo: {p['rel']} · write-up by {j['model']}</sub>\n")
    open(os.path.join(d, folder + ".md"), "w", encoding="utf-8").write(md)
    tags = [f"Grade-{p['grade']}", f"Grade-{p['letter']}"] + p.get("lists", [])
    nfo = ['<?xml version="1.0" encoding="utf-8" standalone="yes"?>', "<movie>",
           f"  <title>{e(title)}</title>", f"  <sorttitle>{100 - p['score']:03d} {e(title)}</sorttitle>",
           f"  <originaltitle>{e(p['rel'])}</originaltitle>",
           f"  <tagline>{e(p['grade'])} · {p['score']}/100 · {e(parts)}</tagline>",
           f"  <plot>{e(j['comment'] + chr(10) + chr(10) + 'Teacher' + chr(39) + 's notes:' + chr(10) + notes)}</plot>",
           f"  <rating>{p['score'] / 10:.1f}</rating>", f"  <criticrating>{p['score']}</criticrating>",
           f"  <genre>{e(p['subject'].capitalize())}</genre>", f"  <studio>{e(p['assignment'])}</studio>",
           f"  <set><name>{e(p['assignment'])}</name></set>"]
    if p.get("taken"):
        nfo += [f"  <premiered>{time.strftime('%Y-%m-%d', time.localtime(p['taken']))}</premiered>", f"  <year>{year}</year>"]
    nfo += [f"  <tag>{e(t)}</tag>" for t in tags]
    nfo += [f"  <actor><name>{e(n)}</name><role>{'Pet' if ('Pet-' + n) in p['names'] else 'In the photo'}</role></actor>"
            for n in people]
    nfo.append("</movie>")
    open(os.path.join(d, folder + ".nfo"), "w", encoding="utf-8").write("\n".join(nfo) + "\n")
    return "ok"


def render(limit=None):
    pick = json.load(open(PICK, encoding="utf-8"))
    todo = [(p, os.path.join(JUDGED, p["sha"][:12] + ".json")) for p in pick]
    todo = [(p, f) for p, f in todo if os.path.exists(f)][:limit]
    res = {"ok": 0, "skip": 0, "fail": 0}
    with cf.ThreadPoolExecutor(6) as ex:
        for p, fu in [(p, ex.submit(render_one, p, json.load(open(f, encoding="utf-8")))) for p, f in todo]:
            try:
                res[fu.result()] += 1
            except Exception as e:
                res["fail"] += 1; print("render fail", p["rel"], type(e).__name__, e, flush=True)
    print(res, "of", len(pick), "picked")


if __name__ == "__main__":
    {"prep": prep, "render": lambda: render(int(sys.argv[2]) if len(sys.argv) > 2 else None)}[sys.argv[1]]()
