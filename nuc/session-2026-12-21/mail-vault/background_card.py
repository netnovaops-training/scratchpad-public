"""background_card.py (12-22): one small "background.md" per person for training / résumé context.

Reads the career-library notes the person took part in (school, interviews, offers, training, Access VR, benefits,
and job mail from people they wrote to; not the VA/job newsletters) and asks the home gateway's "private" model
(PC GPU, nothing leaves the house) for facts ABOUT the person only. Each fact keeps the note it came from.
Long digit runs (IDs, phone, account numbers) are stripped before and after the model. Output is capped per section
so the card stays ~2-4 KB.

Run (PC): pass-cli run --env-file ..\\resume-maker\\rm.env -- python -I background_card.py --who Mom
Tested 12-22: see README in this folder for the counts.
"""
import argparse
import hashlib
import json
import os
import re
import urllib.request
from pathlib import Path

MD = Path("D:/ai-stack/All-Documents/Markdown")
CACHE = Path(__file__).with_name("cache")
LLM_URL = os.environ.get("LLM_URL", "http://100.64.0.10:8553/v1/chat/completions")
CATS = ["education", "work", "skills", "certifications", "job_search", "agencies", "health_benefits", "goals"]
PERSONAL = {"school", "interview", "offer", "training", "access vr", "benefits"}
CAP = 15


def scrub(s):
    """Remove ID-like digit runs (7+ digits, with spaces/dashes) and email-style case numbers."""
    return re.sub(r"(?:\d[\s-]?){7,}", "[n]", s)


def pick(lib):
    """Notes the person took part in, as short text blocks (title, date, sender domain, key facts)."""
    out = []
    for f in sorted(lib.glob("*.md")):
        t = f.read_text(encoding="utf-8", errors="replace")
        typ = {x.strip().lower() for x in (re.search(r"^Type:(.*)$", t, re.M) or [0, ""])[1].split(",")}
        why = (re.search(r"^- Why kept:(.*)$", t, re.M) or [0, ""])[1]
        if not (typ & PERSONAL or ("job" in typ and "trusted sender" not in why)):
            continue
        title = t.splitlines()[0].lstrip("# ")[:100]
        frm = (re.search(r"@([\w.-]+)", (re.search(r"^- From:(.*)$", t, re.M) or [0, ""])[1]) or [0, "?"])[1]
        date = (re.search(r"^- Date: (\S+)", t, re.M) or [0, ""])[1]
        facts = t.split("Key facts:", 1)[-1].split("To do:", 1)[0].strip()[:600]
        out.append({"src": f.name, "body": scrub(f"{date} from {frm}: {title}\n{facts}")})
    return out


def llm(name, batch):
    """Ask the private model for facts about `name` in this batch; cached by batch content."""
    for i, b in enumerate(batch, 1):   # short ids: the model mangles long file names (tested 12-22)
        b["text"] = f"[N{i:02d}] {b['body']}"
    key = hashlib.sha256(json.dumps(["v2", name, [b["text"] for b in batch]]).encode()).hexdigest()[:20]
    cp = CACHE / f"bg-{key}.json"
    if cp.exists():
        return json.loads(cp.read_text(encoding="utf-8"))
    prompt = (f"These are short notes from {name}'s own email (school, jobs, agencies, benefits). "
              f"List facts ABOUT {name} only: schools/classes, jobs held or applied for, skills, certificates, "
              "job-search steps, agencies and case-manager roles helping them, benefits status, stated goals. "
              "Ignore newsletter content and offers sent to everyone. Never copy ID numbers, claim/case numbers, "
              "dates of birth, phone numbers, street addresses or account details. One short plain sentence per "
              f"fact. JSON: {{\"facts\": [{{\"cat\": one of {CATS}, \"fact\": str, \"date\": \"YYYY-MM\", "
              "\"src\": the note id like N07}]}. Empty list if nothing is about them.\n\n"
              + "\n\n".join(b["text"] for b in batch))
    body = {"model": "private", "temperature": 0, "response_format": {"type": "json_object"},
            "messages": [{"role": "user", "content": prompt}]}
    req = urllib.request.Request(LLM_URL, json.dumps(body).encode(), {
        "Content-Type": "application/json", "Authorization": "Bearer " + os.environ["LLM_KEY"]})
    with urllib.request.urlopen(req, timeout=300) as r:
        txt = json.loads(r.read())["choices"][0]["message"]["content"]
    try:
        facts = json.loads(txt).get("facts", [])
    except ValueError:
        facts = []
    raw = [f for f in facts if isinstance(f, dict)] if isinstance(facts, list) else []
    facts = [g for g in (fix(f, batch) for f in raw) if g]
    DROPS[0] += len(raw) - len(facts)
    CACHE.mkdir(exist_ok=True)
    cp.write_text(json.dumps(facts), encoding="utf-8")
    return facts


DROPS = [0]
SYN = {"job search": "job_search", "jobs": "work", "job": "work", "certificates": "certifications",
       "health": "health_benefits", "benefits": "health_benefits", "agency": "agencies", "school": "education"}


def fix(f, batch):
    """Tested 12-22: the model capitalises cat ("Education"), drops the date prefix from src and leaves date null.
    Normalise cat, find the real note by name ending, take the date from the note name. None = drop the fact."""
    cat = str(f.get("cat", "")).strip().lower()
    cat = SYN.get(cat, cat.replace(" ", "_"))
    m = re.search(r"(\d+)", str(f.get("src", "")))
    i = int(m[1]) if m else 0
    if cat not in CATS or not f.get("fact") or not 1 <= i <= len(batch):
        return None
    src = batch[i - 1]["src"]
    return {"cat": cat, "fact": str(f["fact"]), "src": src, "date": src[:7]}


def card(name, facts, n_notes):
    """Group, de-duplicate, keep the newest CAP per section, write markdown."""
    seen, by = set(), {c: [] for c in CATS}
    for f in sorted(facts, key=lambda f: str(f.get("date", "")), reverse=True):
        k = re.sub(r"\W+", " ", f["fact"].lower()).strip()
        if k in seen:
            continue
        seen.add(k)
        by[f["cat"]].append(f)
    lines = [f"# {name}: background", "",
             f"Facts only, taken from {n_notes} of {name}'s own email notes (newest first). Each line names its note.",
             ""]
    for c in CATS:
        if not by[c]:
            continue
        lines += [f"## {c.replace('_', ' ').capitalize()}", ""]
        for f in by[c][:CAP]:
            lines.append(f"- {scrub(f['fact'].strip())[:200]} ({f.get('date', '')}; {str(f['src']).strip('[]')})")
        lines.append("")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--who", required=True, choices=["Mom", "Jason"])
    a = ap.parse_args()
    notes = pick(MD / f"{a.who} career library")
    facts = []
    for i in range(0, len(notes), 8):
        facts += llm(a.who, notes[i:i + 8])
    out = MD / f"{a.who} email index" / "background.md"
    out.write_text(card(a.who, facts, len(notes)), encoding="utf-8")
    print(json.dumps({"who": a.who, "notes": len(notes), "facts": len(facts), "dropped": DROPS[0], "bytes": out.stat().st_size}))


if __name__ == "__main__":
    main()
