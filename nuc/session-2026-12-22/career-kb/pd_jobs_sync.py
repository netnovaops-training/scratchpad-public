#!/usr/bin/env python3
"""pd_jobs_sync.py (12-22, NUC cron every 15 min): packs -> the My jobs card on Mom's Pi, and taps on the card (Applied /
Interview / Skip) -> the Status line in jobs/*.md. A tap always wins over the machine's own status."""
import json, os, re, subprocess, sys, tempfile, time
from pathlib import Path
H = Path.home(); PDFS = H / "career-packs"; BACK = {"applied": "applied", "interview": "reply", "skipped": "skipped"}
fld = lambda t, k: (re.search(rf"^- {k}: *(.*)$", t, re.M) or [0, ""])[1].strip()  # noqa: E731
def answers(d):
    """Form answers as [question, answer] pairs for the Copy buttons (lines marked [YOU] stay questions for the person)."""
    f = d / "answers.md"
    return [[a, b.strip()] for a, b in re.findall(r"^- \*\*(.+?):?\*\* *(.*)$", f.read_text(encoding="utf-8"), re.M)] if f.is_file() else []


def about(company):
    """What is publicly said about this employer (company_check.py cache only; looking it up happens when the pack is made)."""
    import company_check as K
    try: c = json.loads(K.C.read_text(encoding="utf-8")).get(" ".join(x for x in re.findall(r"[a-z0-9]+", company.lower().replace("'", "")) if x not in ("inc", "llc", "corp", "corporation", "co", "ltd", "incorporated", "the")))
    except (OSError, ValueError): c = None
    return {"line": K.line(c), "watch": c["watch"][:5], "good": c["good"][:3], "read": list({w["site"]: w for w in reversed(c["read"])}.values())[::-1][:3]} if c and K.line(c) else None


def practice(d):
    f = d / "practice.md"
    return [x[2:] for x in f.read_text(encoding="utf-8").splitlines() if x.startswith("- ")][:4] if f.is_file() else []


SSH = ["ssh", "-p", "850", "-o", "BatchMode=yes", "-o", "ConnectTimeout=15", "jason@100.64.0.16"]
r = subprocess.run(SSH + ["cat ~/print-files/jobs/status.json 2>/dev/null || echo '{}'"], capture_output=True, text=True, timeout=60)
if r.returncode: sys.exit("Pi not reachable; next run tries again")
marks = json.loads(r.stdout or "{}"); changed = 0
st = subprocess.run(SSH + ["cat ~/print-files/jobs/style.json 2>/dev/null || echo '{}'"], capture_output=True, text=True, timeout=60)   # resume style picked on the card (12-22)
for who, c in (json.loads(st.stdout or "{}") if st.returncode == 0 else {}).items():
    f = H / f"career-kb-tools/style-{who}.json"
    if who in ("jason", "mom") and isinstance(c, dict) and re.fullmatch(r"[a-z]{4,8}", str(c.get("style"))) and re.fullmatch(r"[a-z]{0,8}", str(c.get("color") or "")):
        new = json.dumps({"style": c["style"], "color": c.get("color") or ""})
        if not f.is_file() or f.read_text() != new:
            old = f.read_text() if f.is_file() else ""; f.write_text(new)
            x = subprocess.run([sys.executable, str(H / "career-kb-tools/packs.py"), "restyle", "--who", who], env={**os.environ, "KB_WHO": who}, capture_output=True, text=True, timeout=900)
            if x.returncode: f.write_text(old or "{}"); print("restyle failed, tries again:", x.stderr[-150:])
with tempfile.TemporaryDirectory() as td:
    for who, repo in (("jason", "career-kb"), ("mom", "career-kb-mom")):
        rows = []
        for p in (H / repo / "jobs").glob("*.md"):
            jid = p.stem.rsplit("-", 1)[-1]; t = p.read_text(encoding="utf-8"); st = fld(t, "Status"); mk = marks.get(who, {}).get(jid, {}).get("mark", "")
            want = BACK.get(mk) or ("sent" if st in ("applied", "reply", "skipped") and jid in marks.get(who, {}) else st)
            at = marks.get(who, {}).get(jid, {}).get("at")
            if want != st:
                t = re.sub(r"^- Status: .*$", f"- Status: {want}", t, count=1, flags=re.M)
                if want == "applied" and at and not fld(t, "Applied"): t = t.replace("\n- Match:", f"\n- Applied: {time.strftime('%Y-%m-%d', time.localtime(at))}\n- Match:", 1)
                p.write_text(t, encoding="utf-8"); changed += 1; st = want
            pdf = PDFS / who / p.stem
            if who == "jason" and fld(t, "Source") != "Pasted" and mk not in ("applied", "interview") and st not in ("applied", "reply"): continue   # 12-22 he asked: only jobs he made papers for himself, not the ones made each night. Those stay on the NUC and in his mail
            if st in ("packed", "sent", "applied", "reply", "skipped") and (pdf / "resume.pdf").is_file():
                ti, _, co = t.splitlines()[0].lstrip("# ").rpartition(" - "); m = fld(t, "Match")
                rows.append({"id": jid, "title": ti, "company": co, "place": fld(t, "Place"), "pay": fld(t, "Pay"), "match": int((re.search(r"\d+", m) or [0])[0]), "missing": "; ".join(x for x in ((re.search(r"missing: (.*?)\)", m) or [0, ""])[1], (re.search(r"stretch: (.*?)\]", m) or [0, ""])[1]) if x), "apply": fld(t, "Apply"), "hours": fld(t.split("## Posting")[0], "Hours"), "benefits": fld(t.split("## Posting")[0], "Benefits"), "general": fld(t, "Version") == "general", "about": about(co), "answers": answers(H / repo / "packs" / p.stem), "applied_on": fld(t, "Applied"), "practice": practice(H / repo / "packs" / p.stem)})
                d = Path(td) / who; d.mkdir(exist_ok=True)
                for k in ("resume", "cover"):
                    for x in ("pdf", "docx"):
                        if (pdf / f"{k}.{x}").is_file(): (d / f"{jid}-{k}.{x}").write_bytes((pdf / f"{k}.{x}").read_bytes())
        lf = H / f"career-kb-tools/leads-{who}.json"
        if lf.is_file(): (Path(td) / f"{who}-leads.json").write_text(lf.read_text(encoding="utf-8"), encoding="utf-8")
        L = json.loads((H / f"career-kb-tools/library-{who}.json").read_text(encoding="utf-8")); C = L["contact"]; first, _, last = L["name"].partition(" "); city, _, state = C.get("city", "").partition(", ")
        (Path(td) / f"{who}-profile.json").write_text(json.dumps({"first": first, "last": last, "name": L["name"], "email": C.get("email", ""), "phone": C.get("phone", ""), "city": city, "state": state, "linkedin": "https://www." + C["link"] if C.get("link") else "", "website": "https://" + C["site"] if C.get("site") else ""}), encoding="utf-8")   # for the browser button's form filling
        g = PDFS / who / "_masters" / ("helpdesk" if who == "jason" else "office"); dd = Path(td) / who / "styles"; dd.mkdir(parents=True, exist_ok=True)
        for k in ("margin", "band", "path", "columns", "dense", "resume"):
            if (g / f"{k}.pdf").is_file(): (dd / f"{'classic' if k == 'resume' else k}.pdf").write_bytes((g / f"{k}.pdf").read_bytes())
        iv = PDFS / who / "_interview"   # practice questions + work timeline (interview.py, 12-22)
        if (iv / "interview.json").is_file():
            (Path(td) / f"{who}-interview.json").write_text((iv / "interview.json").read_text(encoding="utf-8"), encoding="utf-8")
            d = Path(td) / who; d.mkdir(exist_ok=True)
            for k in ("practice", "timeline"): (d / f"{k}.pdf").write_bytes((iv / f"{k}.pdf").read_bytes())
        (Path(td) / f"{who}.json").write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    c = subprocess.run(["rsync", "-rc", "--chmod=D700,F600", "-e", "ssh -p 850 -o BatchMode=yes -o ConnectTimeout=15", td + "/", "jason@100.64.0.16:print-files/jobs/"], capture_output=True, text=True, timeout=120)
print(json.dumps({"step": "pd_jobs_sync", "status_changes": changed, "pushed": c.returncode == 0, "err": c.stderr[-120:]}))
