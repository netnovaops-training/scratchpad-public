"""portfolio_judge.py (2026-12-22): ask a vision model for the teacher write-up of ONE photo (runs on the NUC).

Ladder (Jason 12-22: free first, paid next, plus local): vision (PC local model) -> gemini-free -> cloud-vision (paid,
capped by the gateway budget). Gateway 127.0.0.1:4100, key GW_KEY injected by `~/bin/pass run --env-file
~/litellm-gw-tools/helpers.refs`. The key is never printed.
Usage: python3 portfolio_judge.py SMALL.jpg FACTS.json OUT.json          (one photo)
       python3 portfolio_judge.py --batch PICK.json SMALLDIR OUTDIR [THREADS]  (skips photos already judged)
FACTS: {subject, score, grade, parts{...}, assignment}. OUT: FACTS + {title, notes[{text,x,y}], comment, model}.
Names of people are never sent to the model.
"""
import base64, json, os, re, sys, urllib.request

LADDER = ["gemini-free", "cloud-vision"]   # 12-22: local "vision" timed out (300 s); gemini-free 403 for the helpers key
PROMPT = """You are a warm but honest photography teacher grading a student's photo. The automatic grader gave it
{grade} ({score}/100), subject "{subject}", assignment "{assignment}", part scores (0-1): {parts}.
Reply with JSON only:
{{"title": "short evocative title, max 6 words",
 "notes": [3 margin notes, each {{"text": "max 7 words, specific to what you see", "x": 0-1, "y": 0-1}}
           where x,y point at the spot in the photo the note is about],
 "comment": "2-3 sentences: what works, one concrete tip for next time. Plain words, no names of people."}}"""


def ask(model, img_b64, facts):
    body = {"model": model, "temperature": 0.4, "max_tokens": 3000,
            "messages": [{"role": "user", "content": [
                {"type": "text", "text": PROMPT.format(subject=facts["subject"], score=facts["score"], grade=facts["grade"],
                                                     assignment=facts.get("assignment", ""), parts=facts["parts"])},
                {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + img_b64}}]}]}
    req = urllib.request.Request("http://127.0.0.1:4100/v1/chat/completions", json.dumps(body).encode(),
                                 {"Content-Type": "application/json", "Authorization": "Bearer " + os.environ["GW_KEY"]})
    txt = json.load(urllib.request.urlopen(req, timeout=300))["choices"][0]["message"]["content"]
    j = json.loads(re.search(r"\{.*\}", txt, re.S).group(0))
    assert j.get("comment") and len(j.get("notes", [])) >= 2
    return j


def judge(small, facts):
    img = base64.b64encode(open(small, "rb").read()).decode()
    errs = []
    for m in LADDER:
        try:
            j = ask(m, img, facts)
            return dict(facts, title=j.get("title", ""), notes=j["notes"][:4], comment=j["comment"], model=m)
        except Exception as e:
            errs.append(f"{m}:{type(e).__name__}")
    raise RuntimeError(" ".join(errs))


def batch(pick, smalldir, outdir, threads=3):
    import concurrent.futures as cf, time
    os.makedirs(outdir, exist_ok=True)
    todo = [p for p in json.load(open(pick)) if not os.path.exists(os.path.join(outdir, p["sha"][:12] + ".json"))]
    print(len(todo), "to judge", flush=True)
    t0, done, bad = time.time(), 0, 0
    def one(p):
        facts = {k: p[k] for k in ("sha", "subject", "score", "grade", "parts", "assignment")}
        j = judge(os.path.join(smalldir, p["sha"][:12] + ".jpg"), facts)
        tmp = os.path.join(outdir, p["sha"][:12] + ".tmp")
        json.dump(j, open(tmp, "w"), indent=1); os.replace(tmp, tmp[:-4] + ".json")
    with cf.ThreadPoolExecutor(threads) as ex:
        for p, f in [(p, ex.submit(one, p)) for p in todo]:
            try:
                f.result(); done += 1
            except Exception as e:
                bad += 1; print("fail", p["sha"][:12], str(e)[:200], flush=True)
            if (done + bad) % 50 == 0:
                print(f"{done} ok {bad} fail {time.time() - t0:.0f} s", flush=True)
    print(f"end {done} ok {bad} fail {time.time() - t0:.0f} s", flush=True)


if __name__ == "__main__" and sys.argv[1] == "--batch":
    batch(sys.argv[2], sys.argv[3], sys.argv[4], int(sys.argv[5]) if len(sys.argv) > 5 else 3)
elif __name__ == "__main__":                        # one photo: same field allowlist as batch mode
    j = judge(sys.argv[1], json.load(open(sys.argv[2])))
    json.dump(j, open(sys.argv[3], "w"), indent=1)
    print("ok", j["model"])
