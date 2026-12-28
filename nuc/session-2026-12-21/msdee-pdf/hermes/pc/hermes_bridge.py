"""hermes-bridge: PC half of the Print Dammit <-> Hermes Agent bridge (12-21, ticket 1419 / 1413).

Loop: ask msdee (Mom's Pi, over Tailscale) for one waiting "Ask about my papers" question -> send it with the numbered
pages msdee found to Hermes Agent (Mom's profile: local model "mama", memory tools with HER memories only) -> post the
answer, the page numbers it used and a short "why this matches" line per page back to msdee.
Pull only: nothing on the PC listens; msdee checks the PC's Tailscale address + the bridge token on every call.
Answers may only cite the pages msdee sent (msdee drops any other number), so Hermes cannot invent a paper.
Logs: ask id, seconds, ok/fail. Never the question or the answer (Mom's private papers).
Env: PD_URL, PD_BRIDGE_TOKEN, HERMES_URL, HERMES_AGENT_KEY_MOM (tokens come from Pass via ai-compose.cmd).
"""
import json
import os
import re
import time
import urllib.error
import urllib.request

PD = os.environ.get("PD_URL", "http://100.64.0.16:8790")
PD_TOKEN = os.environ["PD_BRIDGE_TOKEN"]
HERMES = os.environ.get("HERMES_URL", "http://hermes-agent-mom:8642/v1/chat/completions")
H_KEY = os.environ["HERMES_AGENT_KEY_MOM"]
IDLE = 3          # seconds between polls when there is nothing to do
BACKOFF = 30      # msdee unreachable (Pi off / Wi-Fi down)

PROMPT = """You are helping {who} find things in the family papers. {who} typed this question:

{q}

Here are the pages the search found, numbered:

{pages}

Answer {who} by name in 1 to 3 short, warm, plain sentences, like a helpful family member would. Use ONLY these pages
(and what you remember). Never call {who} by anyone else's name. Put the page numbers you used in "cites". If the pages do not answer the question, say so kindly
and suggest one other word to search for. Never make up dates, phone numbers or names.
For every page, write one short line (under 15 words) saying why it matches her question.
Reply with JSON only, no other text:
{{"answer": "...", "cites": [1], "notes": {{"1": "why page 1 matches", "2": "..."}}}}"""


def pd(path, body=None):
    """POST to msdee's bridge routes."""
    req = urllib.request.Request(PD + path, json.dumps(body or {}).encode(), method="POST",
                                 headers={"Authorization": "Bearer " + PD_TOKEN, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)


def ask_hermes(job):
    """One chat call to Hermes Agent; returns the parsed JSON reply."""
    pages = "\n\n".join(
        f"[{p['n']}] {p['title']} (page {p['page']}, {p.get('date') or 'no date'})\n{p['text']}" for p in job["pages"])
    body = {"model": "hermes-agent", "stream": False,
            "messages": [{"role": "user", "content": PROMPT.format(who=job.get("who") or "Mom", q=job["q"], pages=pages or "(no pages found)")}]}
    req = urllib.request.Request(HERMES, json.dumps(body).encode(), method="POST",
                                 headers={"Authorization": "Bearer " + H_KEY, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        text = json.load(r)["choices"][0]["message"]["content"]
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return {"answer": text.strip()[:1500], "cites": [], "notes": {}}
    out = json.loads(m[0])
    return {"answer": str(out.get("answer", ""))[:1500],
            "cites": [int(n) for n in out.get("cites", []) if str(n).isdigit()],
            "notes": {str(k): str(v)[:200] for k, v in (out.get("notes") or {}).items()}}


def main():
    print("hermes-bridge: started", flush=True)
    while True:
        try:
            job = pd("/api/bridge/next")
        except (urllib.error.URLError, OSError, ValueError) as e:
            print(f"hermes-bridge: msdee unreachable ({type(e).__name__}); retry in {BACKOFF}s", flush=True)
            time.sleep(BACKOFF)
            continue
        if not job.get("id"):
            time.sleep(IDLE)
            continue
        t0 = time.time()
        try:
            out = ask_hermes(job)
            pd("/api/bridge/answer", {"id": job["id"], **out})
            print(f"hermes-bridge: ask {job['id']} ok {time.time() - t0:.1f}s", flush=True)
        except Exception as e:  # noqa: BLE001  one bad answer must not stop the loop; msdee shows "try again"
            print(f"hermes-bridge: ask {job['id']} failed {type(e).__name__} {time.time() - t0:.1f}s", flush=True)
            try:
                pd("/api/bridge/fail", {"id": job["id"], "error": type(e).__name__})
            except (urllib.error.URLError, OSError, ValueError):
                pass


if __name__ == "__main__":
    main()
