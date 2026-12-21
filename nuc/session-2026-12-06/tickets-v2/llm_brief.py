#!/usr/bin/env python3
"""llm_brief.py - LOCAL model pass (Ollama on the PC, nothing leaves the house): address + mini brief per ticket.

Ticket: P2-OPS-ticket-system-v2-parts-1-n, part 3 ("LLM pass for duplicates + mini briefs").
Why local: tickets hold personal matters (health, loans, family); memory rule "private data -> private tier only".
The NUC gateway's helpers key has no `private` tier and adding it was refused (needs Jason), so this calls the
PC's Ollama directly.

Usage: python llm_brief.py SNAPDIR PROPOSED_TSV OUT_JSONL [--limit N] [--model gemma4:12b]
  SNAPDIR       copy of ~/nuc-homelab/tickets/P*.md
  PROPOSED_TSV  classify_address.py dry run (name, address, rule); used as the starting address
  OUT_JSONL     one JSON object per ticket; resumable (names already in it are skipped)
Writes nothing to the tickets. Applying is a separate, reviewed step (apply_briefs.py on the NUC).
OUTCOME: see README.md in this folder.
"""
import argparse
import json
import pathlib
import re
import time
import urllib.request

ADDRS = ["example.com > abyss", "example.com > drop (Novashare)", "example.com > sign-in (auth)",
         "example.com > todo (tickets)", "example.com > / (home)", "example.com > dj",
         "example.com > tandoor", "example.com > homebox", "example.com > media",
         "example.com > cloud", "example.com > studio", "example.com > msdee (Mom)",
         "Garden for All > weather + garden", "Money > Actual budget", "AI > gateway + helpers", "Career",
         "Network", "Accounts + secrets", "Backups", "NAS", "Pi", "PC", "NUC", "Code + repos", "Photos",
         "Containers", "Email + alerts", "Life admin"]

PROMPT = """You sort one homelab ticket. Answer JSON only, keys:
"address": the best tree path. Start with one of: {addrs}. You may add ONE deeper level after " > " when the
  ticket names a specific page, path or service (e.g. "example.com > abyss > /new", "Backups > kopia").
"scope": one sentence: what is in scope (pages, services, files).
"problem": one sentence: what is wrong or missing.
"plan": up to 3 short steps.
"checks": one sentence: security, code and visual checks needed after the fix.
"pages_code": list of up to 4 pages, paths, services or files affected (only ones named or clearly implied).
Plain words. Do not invent facts, numbers or file names that are not in the ticket.

Ticket ({name}). A keyword rule guessed "{guess}"; it is often wrong, so pick by what the ticket is really about.
{body}"""


def body_of(text):
    """The ticket's fields plus the last 3 history lines, capped so a long history cannot flood the prompt."""
    head, _, hist = text.partition("## History")
    hl = [x for x in hist.splitlines() if x.startswith("- ")][-3:]
    return (head.strip()[:2500] + "\nRecent history:\n" + "\n".join(h[:400] for h in hl))[:3500]


def ask(model, prompt):
    body = {"model": model, "prompt": prompt, "format": "json", "stream": False,
            "options": {"temperature": 0.1, "num_ctx": 8192}}  # 12-07: was 4096; 2 tickets kept failing JSONDecodeError (output cut off)
    r = urllib.request.Request("http://127.0.0.1:11434/api/generate", data=json.dumps(body).encode(),
                               headers={"Content-Type": "application/json"})
    return json.loads(json.load(urllib.request.urlopen(r, timeout=300))["response"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("snap"), ap.add_argument("tsv"), ap.add_argument("out")
    ap.add_argument("--limit", type=int, default=0), ap.add_argument("--model", default="gemma4:12b")
    o = ap.parse_args()
    guess = {}
    for line in pathlib.Path(o.tsv).read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#"):
            n, a = line.split("\t")[:2]
            guess[n] = a
    out = pathlib.Path(o.out)
    done = {json.loads(x)["name"] for x in out.read_text(encoding="utf-8").splitlines()} if out.exists() else set()
    files = sorted(pathlib.Path(o.snap).glob("P*.md"))
    todo = [f for f in files if f.stem not in done][: o.limit or None]
    t0 = time.time()
    with out.open("a", encoding="utf-8") as fh:
        for i, f in enumerate(todo, 1):
            p = PROMPT.format(addrs="; ".join(ADDRS), name=f.stem, guess=guess.get(f.stem, "?"),
                              body=body_of(f.read_text(encoding="utf-8")))
            try:
                r = ask(o.model, p)
                err = ""
            except Exception as e:  # one bad ticket must not stop the run; it is recorded and retried next run
                r, err = {}, type(e).__name__
            if err:
                print(f"{f.stem}: {err}")
                continue
            a = str(r.get("address", "")).strip()
            if not any(a == x or a.startswith(x + " > ") for x in ADDRS):
                a = guess.get(f.stem, "Unsorted")   # model left the tree: keep the rule-based guess
            rec = {"name": f.stem, "address": a, "guess": guess.get(f.stem, ""),
                   **{k: r.get(k) for k in ("scope", "problem", "plan", "checks", "pages_code")}}
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            fh.flush()
            if i % 25 == 0:
                print(f"{i}/{len(todo)} {round((time.time() - t0) / i, 1)} s/ticket", flush=True)
    print(f"done {len(todo)} in {round(time.time() - t0)} s")


if __name__ == "__main__":
    main()
