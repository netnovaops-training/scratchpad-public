"""evidence.py (12-22, Jason: "use only factual data that's documented by facts that you can back up with actual documented proof"): data/facts-jason.json -> private .md files + a gate for resumes.
Each fact holds the exact words that prove it and where they are. This script opens every source and refuses a fact whose words are not there.
Level A = written by someone else (manager, HR, pay stub, award, director). B = in two or more of his own papers, no conflict. J = he said it himself when asked, no paper yet: may be used, and he must be ready to back it up. C = one paper only, papers disagree, or still a question: never on a resume.
Sources: mail:UID (employer-mail.jsonl), file:UID/name (attachment), paper:ID (school.jsonl), doc:ID (proof-docs.json). Pay, ID numbers, birth date, addresses and phones never reach the .md files.
  python evidence.py check   -> verify only      python evidence.py write DIR -> also write the files"""
import base64, io, json, re, sys, zipfile
from pathlib import Path
R = Path(__file__).resolve().parent; D = R / "data"
sq = lambda t: re.sub(r"[^a-z0-9]+", " ", t.lower()).strip()   # noqa: E731  scans add stray marks: compare words only
CAP = 20_000_000
def sources(F):
    S = {}; need = {s for f in F for s, w in f["proof"]}
    for l in open(D / "employer-mail.jsonl", encoding="utf-8"):
        r = json.loads(l); S[f"mail:{r['uid']}"] = (f"e-mail, {r['date'][5:16].strip()}", r.get("subject", "") + "\n" + r.get("text", ""))
        for a in r.get("files", []):
            if a.get("data") and a["name"].lower().endswith(".docx"):
                if f"file:{r['uid']}" not in need: continue   # mail attachments come from outside: open only the ones a fact points to
                try:
                    with zipfile.ZipFile(io.BytesIO(base64.b64decode(a["data"]))).open("word/document.xml") as z: x = z.read(CAP + 1)
                    if len(x) > CAP: raise ValueError("too big")
                    S[f"file:{r['uid']}"] = (f"{a['name']}, sent {r['date'][5:16].strip()}", re.sub(r"<[^>]+>", "", re.sub(r"</w:p>|<w:tab/>", "\n", x.decode("utf-8"))))
                except (zipfile.BadZipFile, KeyError, ValueError) as e: print("skipped attachment", r["uid"], type(e).__name__)
    for l in open(D / "school.jsonl", encoding="utf-8"):
        r = json.loads(l); S[f"paper:{r['id']}"] = (r["title"].rsplit("/", 1)[-1], r["text"])
    for i, (t, c) in json.loads((D / "proof-docs.json").read_text(encoding="utf-8")).items(): S[f"doc:{i}"] = (t, c)
    for i, t in json.loads((D / "jason-said.json").read_text(encoding="utf-8")).items(): S[i] = ("his own words to the career helper", t)
    return S
def check(F, S):
    bad = []
    PRIVATE = re.compile(r"(?i)covid|medical|medicat|doctor|psych|disab|diagnos(?!e|ing)|social security|rehab|recovery program|food stamp|snap\b")
    for f in F:
        if PRIVATE.search(json.dumps(f)): bad.append((f["id"], "", "health or benefit words do not belong in a career file"))
    for f in F:
        for src, words in f["proof"]:
            if src not in S: bad.append((f["id"], src, "no such source"))
            elif sq(words) not in sq(S[src][1]): bad.append((f["id"], src, "words not found: " + words[:60]))
        n = len({s for s, w in f["proof"]})   # different papers, not two lines of one
        if f["level"] == "B" and n < 2: bad.append((f["id"], "", "B needs two papers"))
        if f["level"] == "A" and not f.get("by"): bad.append((f["id"], "", "A needs who wrote it"))
        if f["level"] == "J" and not all(s.startswith("jason:") for s, w in f["proof"]): bad.append((f["id"], "", "J must quote him"))
        if f.get("ask") and f["level"] != "C": bad.append((f["id"], "", "an open question can not be A or B"))
    return bad
def used(F):
    """Resume and letter lines name the fact they rest on ("fact:ID"). A line on a C fact, or on nothing, fails."""
    ok = {f["id"] for f in F if f["level"] in "ABJ"}; L = json.loads((D / "library.json").read_text(encoding="utf-8")); bad = []
    for j in L["jobs"] + L["projects"]:
        for x in re.findall(r"fact:([\w-]+)", " ".join([j.get("src", "")] + [b["src"] for b in j["bullets"]])):
            if x not in ok: bad.append((x, "library", "not an A or B fact"))
    B = json.loads((D / "letters-jason.json").read_text(encoding="utf-8"))
    for k, v in B.get("proof", {}).items():
        for x in v.split():
            if x not in ok: bad.append((x, "letter " + k, "not an A or B fact"))
    return bad
def write(F, S, out):
    (Path(out) / "evidence").mkdir(parents=True, exist_ok=True)   # one folder, never copied to Google Drive (career_daily.sh drive)
    LV = {"A": "Proven: written by someone else", "B": "In two or more of his own papers", "J": "He said so himself. No paper yet", "C": "Not proven yet: do not use on a resume"}; made = []
    groups = {}
    for f in F: groups.setdefault(f["file"], []).append(f)
    for name, rows in groups.items():
        o = [f"# {rows[0]['head']}", ""]
        for f in rows:
            o += [f"## {f['fact']}", "", f"- Proof: {f['level']}. {LV[f['level']]}" + (f" ({f['by']})" if f.get("by") else "")] + [f"- \"{w}\" ({re.sub(r"[ _-]*[0-9][0-9-]{11,}", "", S[s][0])}; {s})" for s, w in f["proof"]]
            if f.get("ask"): o.append(f"- Question: {f['ask']}")
            if f.get("note"): o.append(f"- Note: {f['note']}")
            o.append("")
        p = Path(out) / "evidence" / f"{name}.md"; p.parent.mkdir(parents=True, exist_ok=True); p.write_text("\n".join(o), encoding="utf-8", newline="\n"); made.append(name)
    c = [f for f in F if f["level"] == "C"]
    (Path(out) / "evidence" / "open-questions.md").write_text("# Not proven yet\n\nNothing here goes on a resume until Jason answers or a paper is found.\n\n" + "\n".join(f"- {f['fact']}. {f.get('ask', '')}" for f in c) + "\n", encoding="utf-8", newline="\n")
    return made
if __name__ == "__main__":
    F = json.loads((D / "facts-jason.json").read_text(encoding="utf-8")); S = sources(F); bad = check(F, S) + used(F)
    for b in bad: print("BAD", *b)
    print(json.dumps({"facts": len(F), **{k: sum(f["level"] == k for f in F) for k in "ABJC"}, "problems": len(bad)}))
    if sys.argv[1:2] == ["write"] and not bad: print("wrote", write(F, S, sys.argv[2]))
    sys.exit(bool(bad))
