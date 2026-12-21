#!/usr/bin/env python3
"""add_t1154.py - file T1154 (studio MCP: docs/PDF + images) and T1155 (own all-in-one CLI) in TODO-ALL.md.

Jason 2026-12-01 asked for a Pi MCP that writes documents/PDFs with cheap images, a review of which machine
should do what, and an all-in-one CLI later. Decisions he made (AskUserQuestion 12-01): "NUC hub + PC GPU" and
"Own thin server" (official MCP Python SDK; no official docs/PDF MCP exists). Inserts right after the T1150 item.
Refuses if T1154 exists or T1150 is missing. Caller backs the file up first. No secrets in this file.
OUTCOME: see the session README next to this file.
"""
import re
import sys

PATH = "/home/user/nuc-homelab/TODO-ALL.md"
LINES = [
    "- [ ] **T1154** [P2][6h][feature][wanted][medium][rec] Studio MCP on the NUC: Markdown -> PDF/DOCX + images "
    "for Claude Code and Hermes",
    "  Where: NUC ~/studio-mcp (stdio over SSH like memory/actual; no port); images cloud via LiteLLM, local on PC GPU",
    "  Found: (2026-12-01) Pi 5 = 4 cores, 4 GB RAM (~1 GB free), SD card, already busy -> not the host. NUC = 12 "
    "cores, 22 GB, 136 GB free -> MCP hub + databases. PC RTX 4070 12 GB -> free local images, Whisper, TTS, video "
    "encode (only when on). NAS -> store finished media/PDFs. Pi keeps edge jobs (n8n, Kuma, music, downloads). "
    "No official docs/PDF MCP in modelcontextprotocol/servers; community mcp-pandoc needs TeX Live. Imagen 4 retired "
    "2026; Gemini Flash Image ~$0.039/image (verify ai.google.dev/pricing).",
    "  Do: Jason chose own thin server (official mcp SDK, pandoc + Typst, pinned + sha256). Tools md_to_pdf, "
    "md_to_docx, make_image(tier local|cloud), usage, list_outputs. Daily $ cap; PC off = clear error, never silent "
    "paid fallback. Blueprint: D:/scratchpad/nuc/session-2026-11-30/t1154/blueprint.md. Approve before build.",
    "- [ ] **T1155** [P3][?][feature][wanted][hard] Own all-in-one CLI: log in anywhere, every tool behind one door",
    "  Where: Hermes as the front (SSH over Tailscale), MCPs behind it (memory, budget, team, studio), Novashare to share",
    "  Found: (2026-12-01) Jason's end goal: one CLI of his own that integrates and automates everything and shares "
    "pages like Novashare. Builds on T1143 (Hermes fix), team MCP plan, T1154.",
    "  Do: later; after T1154 and the team MCP work. Design first (backend-design:design).",
]


def main():
    lines = open(PATH, encoding="utf-8").read().split("\n")
    if any(re.search(r"\*\*T1154\*\*", ln) for ln in lines):
        sys.exit("T1154 already used; nothing written")
    idx = next((i for i, ln in enumerate(lines) if "**T1150**" in ln), None)
    if idx is None:
        sys.exit("T1150 not found; nothing written")
    j = idx + 1
    while j < len(lines) and lines[j].startswith("  "):
        j += 1
    lines[j:j] = LINES
    open(PATH, "w", encoding="utf-8").write("\n".join(lines))
    print(f"added T1154-T1155 after line {j}")


if __name__ == "__main__":
    main()
