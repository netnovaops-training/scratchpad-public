"""patch_json.py (2026-12-03): 12-03 action test: "contacts" failed on model JSON with a trailing comma.
Fix: ask for JSON mode, repair trailing commas, retry the model once; clearer error text for Mom."""
from pathlib import Path
D = Path(__file__).resolve().parent.parent
def patch(name, pairs):
    p = D / name; s = p.read_text(encoding="utf-8")
    for a, b in pairs:
        assert s.count(a) == 1, (name, a[:70]); s = s.replace(a, b)
    p.write_text(s, encoding="utf-8", newline="\n")
patch("skills.py", [
    ('    body = {"model": model, "temperature": 0.1, "max_tokens": 3000,\n',
     '    body = {"model": model, "temperature": 0.1, "max_tokens": 3000, "response_format": {"type": "json_object"},\n'),
    ('''    req = urllib.request.Request(LLM_BASE + "/chat/completions", data=json.dumps(body).encode(), method="POST",
                                 headers={"Authorization": f"Bearer {LLM_KEY}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=240) as r:
        out = json.load(r)["choices"][0]["message"]["content"] or ""
    out = re.sub(r"(?s)<think>.*?</think>", "", out)
    m = re.search(r"(?s)\{.*\}", out)
    if not m:
        raise ValueError("model returned no JSON")
    d = json.loads(m.group(0))''',
     '''    last = None
    for _ in range(2):   # one retry: local models sometimes return broken JSON (12-03 test)
        req = urllib.request.Request(LLM_BASE + "/chat/completions", data=json.dumps(body).encode(), method="POST",
                                     headers={"Authorization": f"Bearer {LLM_KEY}", "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=240) as r:
            out = json.load(r)["choices"][0]["message"]["content"] or ""
        out = re.sub(r"(?s)<think>.*?</think>", "", out)
        m = re.search(r"(?s)\{.*\}", out)
        try:
            if not m:
                raise ValueError("model returned no JSON")
            d = json.loads(re.sub(r",\s*([}\]])", r"\1", m.group(0)))   # drop trailing commas
            break
        except ValueError as e:
            last = e
    else:
        raise last'''),
])
patch("app.py", [
    ('''        print(f"skill failed: {type(e).__name__}: {str(e)[:200]}", flush=True)
        return None, "model unavailable"''',
     '''        print(f"skill failed: {type(e).__name__}: {str(e)[:200]}", flush=True)
        import urllib.error
        return None, ("model unavailable" if isinstance(e, (urllib.error.URLError, TimeoutError, OSError))
                      else "bad answer")'''),
    ('''        upd = {"status": "failed", "error": "Couldn't make a nicer page (the PC may be off). The original is "
                                            "still there." if job[0] == "nicer" else "Couldn't turn this into a PDF."}''',
     '''        if job[0] != "nicer":
            msg = "Couldn't turn this into a PDF."
        elif "unavailable" in str(e):
            msg = "Jason's computer is off or busy right now. Try again later; the original is still there."
        else:
            msg = "That one didn't come out right. Tap Make it again."
        upd = {"status": "failed", "error": msg}'''),
])
print("patched")
