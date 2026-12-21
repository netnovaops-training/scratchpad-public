"""es.py - tiny Epidemic Sound API client (developers.epidemicsound.com, read 2026-12-17). The key is read from
Proton Pass ("API keys" / "Epidemic sound Api key" / field "API Key") into memory, sent only as
"Authorization: Bearer", never printed or logged; any error text is scrubbed of it.
Free API plan: 1,500 requests/day; 25 music + 250 SFX downloads total (one-time 25,000 credits); prototyping licence.
Usage: python -I es.py check | search-sfx TERM [N] | download-sfx ID OUTDIR
"""
import json, subprocess, sys, urllib.parse, urllib.request, urllib.error

BASE = "https://api.epidemicsound.com"
KEY = subprocess.run(["pass-cli", "item", "view", "--vault-name", "API keys", "--item-title", "Epidemic sound Api key",
                      "--field", "API Key"], capture_output=True, text=True).stdout.strip()


def scrub(s):
    return str(s).replace(KEY, "<key>") if KEY else str(s)


def get(path, **q):
    url = BASE + path + ("?" + urllib.parse.urlencode(q) if q else "")
    req = urllib.request.Request(url, headers={"Authorization": "Bearer " + KEY, "Accept": "application/json",
                                               "User-Agent": "garden-sounds/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, {"error": scrub(e.read()[:300])}


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "check":
        print("key length", len(KEY), "starts epidemic_live_:", KEY.startswith("epidemic_live_"))
        st, d = get("/v0/sound-effects/search", term="rain", limit=3)
        print("search status", st, "| results:", [(x.get("id"), x.get("title"), x.get("length")) for x in
                                                  (d.get("tracks") or d.get("soundEffects") or d.get("data") or [])][:3]
              if st == 200 else scrub(d)[:300], "| keys:", list(d)[:8])
