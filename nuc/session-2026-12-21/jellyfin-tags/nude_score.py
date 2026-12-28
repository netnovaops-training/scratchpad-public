"""nude_score.py (2026-12-21): second opinion on the NSFW-flagged and kids-candidate photos with NudeNet.

Why: the Falconsai whole-picture NSFW score flagged ordinary baby/family photos at 0.94 (Jason 12-21: "These photos
that got flagged are perfectly fine ... Use better judgment"). NudeNet detects actual exposed body parts, so a hug or a
baby in pyjamas scores 0. Exposed classes counted: FEMALE_BREAST_EXPOSED, FEMALE_GENITALIA_EXPOSED,
MALE_GENITALIA_EXPOSED, BUTTOCKS_EXPOSED, ANUS_EXPOSED (confidence >= 0.45).
Images: the file itself. Videos: 3 frames (10%, 50%, 90%) via ffmpeg into a temp folder on M: (local, deleted after).
Output M:\\photo-convert\\nude-scores.csv (sha256, exposed = max confidence or 0, parts). Read-only on the photos.
Usage: python -I nude_score.py
"""
import csv, os, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kids_remove, nsfw_review

OUT = r"M:\photo-convert\nude-scores.csv"
EXPOSED = {"FEMALE_BREAST_EXPOSED", "FEMALE_GENITALIA_EXPOSED", "MALE_GENITALIA_EXPOSED", "BUTTOCKS_EXPOSED",
           "ANUS_EXPOSED"}
TMP = r"M:\photo-convert\nude-tmp"


def frames(path):
    os.makedirs(TMP, exist_ok=True)
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                       capture_output=True, text=True, timeout=60)
    try:
        dur = float(r.stdout.strip())
    except ValueError:
        dur = 3.0
    out = []
    for k, frac in enumerate((0.1, 0.5, 0.9)):
        f = os.path.join(TMP, f"f{k}.jpg")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{dur * frac:.2f}", "-i", path, "-frames:v", "1",
                        "-vf", "scale=640:-2", f], capture_output=True, timeout=120)
        if os.path.exists(f):
            out.append(f)
    return out


def main():
    from nudenet import NudeDetector
    det = NudeDetector()
    done = set()
    if os.path.exists(OUT):
        with open(OUT, encoding="utf-8", newline="") as f:
            done = {r["sha256"] for r in csv.DictReader(f)}
    items = {i["sha256"]: i for i in nsfw_review.ITEMS}
    for k in kids_remove.candidates():
        items.setdefault(k["sha256"], dict(sha256=k["sha256"], path=kids_remove.resolve(k["path"]) or k["path"],
                                           kind=k["kind"]))
    todo = [i for i in items.values() if i["sha256"] not in done]
    print("to score", len(todo), flush=True)
    new = not os.path.exists(OUT)
    with open(OUT, "a", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, ["sha256", "exposed", "parts"])
        if new:
            w.writeheader()
        for n, it in enumerate(todo, 1):
            p = it["path"]
            best, parts = 0.0, set()
            try:
                if os.path.exists(p) and it["kind"] != "raw":
                    imgs = frames(p) if it["kind"] == "video" else [p]
                    for im in imgs:
                        for d in det.detect(im):
                            if d["class"] in EXPOSED and d["score"] >= 0.45:
                                best = max(best, d["score"]); parts.add(d["class"])
                    w.writerow(dict(sha256=it["sha256"], exposed=round(best, 3), parts=" ".join(sorted(parts))))
                else:
                    w.writerow(dict(sha256=it["sha256"], exposed="", parts="not scored"))
            except Exception as e:
                w.writerow(dict(sha256=it["sha256"], exposed="", parts=f"error {type(e).__name__}"))
            f.flush()
            if n % 100 == 0:
                print(n, flush=True)
    print("done", flush=True)


if __name__ == "__main__":
    main()
