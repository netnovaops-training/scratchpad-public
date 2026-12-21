#!/usr/bin/env python3
"""records.py - T1154 + T1156 records on the NUC (2026-12-01): file the follow-up items T1157-T1160 after T1156, then
the caller runs todo_edit.py with records.json (close T1154/T1156, note T1143/T1153) and appends DONE-LOG lines.
Refuses if T1157 exists. Caller backs up TODO-ALL.md first. No secrets. OUTCOME: session README.
"""
import re
import sys

PATH = "/home/user/nuc-homelab/TODO-ALL.md"
LINES = [
    "- [ ] **T1157** [P1][1h][security][necessary][medium][rec] Tang key server on the Pi is down since 11-28: NUC "
    "vault auto-unlock (clevis) cannot work",
    "  Where: Pi tangd.socket (override.conf ListenStream=192.168.1.69:7500), NUC LUKS vault /dev/sda1 clevis binding",
    "  Found: (2026-12-01) `systemctl status tangd.socket`: failed (Result: resources) since 2026-11-28 02:00, before "
    "the LAN closing; and T1153's LAN block would now drop 192.168.1.x:7500 anyway.",
    "  Do: move tang to 100.64.0.11:7500 (override.conf), add the docker-style wait for tailscale0, then Jason "
    "re-binds clevis on the NUC to http://100.64.0.11:7500 (needs the vault passphrase; guided).",
    "- [ ] **T1158** [P2][30m][bug][necessary][easy][rec] Pi alert scripts post to ntfy without a token: every alert "
    "gets 403 and is lost",
    "  Where: Pi /usr/local/sbin/swap-care.sh, apt-auto.sh (topic pi-alerts); ntfy auth-default-access deny-all",
    "  Found: (2026-12-01) anonymous POST to pi-alerts and studio = 403 forbidden. (Their URLs were moved to the "
    "tailnet address on 12-01; pi-power-watch posts to Kuma and works.)",
    "  Do: a write-only ntfy account for pi-alerts like 'studio' (make_ntfy_studio.py), token from Pass in the scripts.",
    "- [ ] **T1159** [P2][1h][feature][wanted][easy][rec] Team MCP onto the NUC gateway (works with the PC off)",
    "  Where: NUC ~/bin/team-mcp-stdio + ~/team-mcp/server.py; gateway key 'helpers' ($3/day) already in Pass",
    "  Found: (2026-12-01) team MCP still uses the PC LiteLLM via :8547. Its PRIVATE folders must use the gateway's "
    "'private' tier (no cloud fallback), not chat/coding (those fall back to DeepSeek when the PC is off).",
    "  Do: LLM_BASE http://127.0.0.1:4100, key 'LiteLLM gateway key helpers (NUC, 2026-12-01)', map private context "
    "to tier 'private'; drop cloud-fast/groq tiers (not on the gateway) or add them; test delegate + usage.",
    "- [ ] **T1160** [P3][10m][feature][optional][easy] Turn on Google AI Studio billing to use Gemini images",
    "  Where: aistudio.google.com, project of 'ai-stack GEMINI_API_KEY'; gateway tiers image-gemini / image-lite",
    "  Found: (2026-12-01) both Gemini image models answer 429 'exceeded your current quota' (no free tier for "
    "images). Images work now through OpenAI gpt-image-1-mini (low: $0.0022 each).",
    "  Do: Jason's choice; only if he wants Gemini images. Then point gateway 'image' at gemini/gemini-3.1-flash-image.",
]

lines = open(PATH, encoding="utf-8").read().split("\n")
if any(re.search(r"\*\*T1157\*\*", ln) for ln in lines):
    sys.exit("T1157 already used; nothing written")
i = next((i for i, ln in enumerate(lines) if "**T1156**" in ln), None)
if i is None:
    sys.exit("T1156 not found; nothing written")
j = i + 1
while j < len(lines) and lines[j].startswith("  "):
    j += 1
lines[j:j] = LINES
open(PATH, "w", encoding="utf-8").write("\n".join(lines))
print(f"added T1157-T1160 after line {j}")
