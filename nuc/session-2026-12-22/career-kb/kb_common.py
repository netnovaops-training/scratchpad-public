"""kb_common.py (12-22): shared by the Career KB builders: scrub, home-model call with a file cache, run log."""
import hashlib, json, os, re, time, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CACHE = ROOT / "cache"
LLM_URL = os.environ.get("LLM_URL", "http://100.64.0.10:8553/v1/chat/completions")
IDS = re.compile(r"(?<![\w.])(?:\d[ -]?){7,}(?!\w)|\b[A-Z]\d{7,}\b|\b\d{3}-\d{2}-\d{4}\b")
MAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
DATE = re.compile(r"(?:19|20)\d\d[- ]\d{1,2}[- ]\d{1,2}|\d{1,2}-\d{1,2}-(?:19|20)\d\d|(?:19|20)\d\d ?- ?(?:19|20)\d\d")
CODE = re.compile(r"(?i)\bCOMP\d{6,}\b|(?<=Code: )[A-Z0-9]{10,}|^\s*\d{2,5} [A-Z][\w ]{2,25} (?:st|street|ave|avenue|rd|road|pl|place|dr|drive|ln|lane|blvd|ct|court)\b.*$", re.M)
BORN = re.compile(r"(?i)\b(?:aug(?:ust)?\s+0?5,?\s+1985|0?5-aug(?:-\d+)?|0?8/0?5/(?:19)?85)\b")
IPS = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}(?:/\d+)?(?::\d+)?\b")
DOB = re.compile(r"(?im)^.*\b(date of birth|birth ?date|dob|ssn|social security)\b.*$")


def scrub(s, ips=False):
    """Take out ID-like numbers, birth dates and e-mail addresses (and IPs when asked)."""
    s = IDS.sub(lambda m: m[0] if DATE.fullmatch(m[0].strip(" -")) else "[n]", BORN.sub("", CODE.sub("[n]", MAIL.sub("[email]", DOB.sub("", s)))))
    return IPS.sub("[ip]", s) if ips else s


def ask(prompt, tag, model="private", timeout=600):
    """One JSON answer from the home model. Cached by prompt. Junk JSON -> None and is not cached (next run retries)."""
    CACHE.mkdir(exist_ok=True)
    p = CACHE / f"{tag}-{hashlib.sha256((model + prompt).encode()).hexdigest()[:20]}.json"
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    body = {"model": model, "temperature": 0, "response_format": {"type": "json_object"},
            "messages": [{"role": "user", "content": prompt}]}
    for attempt in range(3):
        try:
            req = urllib.request.Request(LLM_URL, json.dumps(body).encode(), {
                "Content-Type": "application/json", "Authorization": "Bearer " + os.environ["LLM_KEY"]})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                t = json.load(r)["choices"][0]["message"]["content"]
            m = re.search(r"\{.*\}", re.sub(r"<think>.*?</think>", "", t, flags=re.S), re.S)
            out = json.loads(m[0]) if m else None
            if isinstance(out, dict):
                p.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
                return out
        except (OSError, ValueError, KeyError, TypeError) as e:
            print(json.dumps({"tag": tag, "attempt": attempt, "error": type(e).__name__}), flush=True)
            time.sleep(5 * (attempt + 1))
    return None


def log(**kw):
    """One JSON line per run (runs.jsonl) and on screen."""
    kw = {"at": time.strftime("%F %T"), **kw}
    with open(ROOT / "runs.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(kw) + "\n")
    print(json.dumps(kw), flush=True)
