#!/usr/bin/env python3
"""add_batch1130.py - file the 2026-11-30 security + reliability batch as T1111-T1138 in TODO-ALL.md.

Inserts one Now section right before "### Next: sign-in on every browser". Refuses to run if any of the ids
already exist (no duplicates) or the anchor heading is missing. The caller backs up the file first.
Source: Jason's 11-30 request + the read-only NUC/PC scan the same night (plan file
pure-jumping-frog-of-f58e4971...md). No secrets in this file.
OUTCOME: written 2026-11-30; result recorded in the session README next to this file.
"""
import re
import sys

PATH = "/home/user/nuc-homelab/TODO-ALL.md"
ANCHOR = "### Next: sign-in on every browser"
F = "(2026-11-30 scan)"

ITEMS = [
    ("Helper team", "[P1][2h][feature][wanted][medium][rec]",
     "LiteLLM cloud tiers: DeepSeek cheap-code/cheap-reason, OpenAI second-opinion if the old key works, helpers key $3/day",
     "PC ai-stack/litellm/config.yaml, .env (pass refs), docker-compose.yml litellm env",
     f"{F} asked by Jason: cheap helpers so Claude usage drops. Keys in Pass 'API keys' (DeepSeek new 11-30, OpenAI old).",
     "Back up config, add tiers + DEEPSEEK_API_KEY ref, recreate via ai-compose.cmd, one test call per tier, virtual key helpers max_budget 3 / 1d."),
    ("Helper team", "[P1][2h][feature][wanted][medium][rec]",
     "Team MCP server v1 on the NUC (stdio over SSH): delegate, delegate_batch, usage, todo_read",
     "NUC ~/team-mcp/server.py, ~/bin/team-mcp-stdio, Claude Code user MCP config",
     f"{F} same pattern as actual-budget; no port; secrets from Pass at start only.",
     "Build with the mcp SDK, register, test delegate + usage + injection-as-text."),
    ("Helper team", "[P1][2h][feature][wanted][medium]",
     "Team MCP run_code: tests in a throwaway no-network container on the NUC",
     "NUC team-mcp; docker run --network none --read-only, caps, allowlist",
     f"{F} helpers and Claude run tests on the NUC instead of the PC session.",
     "Allowlist pytest/ruff/cargo/npm test; 10 min cap; test no network inside."),
    ("Helper team", "[P2][1h][feature][wanted][medium]",
     "Team MCP budget_summary (read-only), local model only",
     "NUC team-mcp + actual-mcp path",
     f"{F} Jason picked code + to-do + budget as the data scope.",
     "Budget data never goes to a cloud tier: tool refuses; test both ways."),
    ("Helper team", "[P2][2h][broken][wanted][medium]",
     "Hermes: fix exit 127 and make it the long-job helper on the LiteLLM tiers",
     "PC ai-stack hermes, hermes-http (Exited 127 since ~11-20)",
     f"{F} both containers down 10 days.",
     "Find the missing command, rebuild, point at tiers, add job-on-a-branch mode, test one job."),
    ("Helper team", "[P2][1h][feature][wanted][easy]",
     "Skill team-lead: when and how Claude delegates, referees and stops at the cap",
     "~/.claude/skills/team-lead/SKILL.md",
     f"{F} asked by Jason: skills so the team works efficiently.",
     "Write the skill, pilot on T1123, report tokens saved."),
    ("Helper team", "[P2][1h][security][necessary][easy]",
     "Helper team security audit + records",
     "team-mcp, litellm config",
     f"{F} new trust boundary (cloud models, code runner, budget data).",
     "security-reviewer pass, gitleaks + secret_scan, no new listener, close items, memory budget-mcp-setup."),
]


def main():
    text = open(PATH, encoding="utf-8").read()
    if ANCHOR not in text:
        sys.exit("anchor heading not found; nothing written")
    first = 1139
    ids = [f"T{first + i}" for i in range(len(ITEMS))]
    clash = [t for t in ids if re.search(rf"\*\*{t}\*\*", text)]
    if clash:
        sys.exit(f"ids already used: {clash}; nothing written")
    out = ["### Now too: helper team (asked 2026-11-30)"]
    section = None
    for tid, (sec, tags, title, where, found, do) in zip(ids, ITEMS):
        if sec != section:
            out.append(f"#### {sec}")
            section = sec
        out.append(f"- [ ] **{tid}** {tags} {title}")
        out.append(f"  Where: {where}")
        out.append(f"  Found: {found}")
        out.append(f"  Do: {do}")
    block = "\n".join(out) + "\n"
    text = text.replace(ANCHOR, block + ANCHOR, 1)
    open(PATH, "w", encoding="utf-8").write(text)
    print(f"added {ids[0]}-{ids[-1]} ({len(ids)} items)")


if __name__ == "__main__":
    main()
