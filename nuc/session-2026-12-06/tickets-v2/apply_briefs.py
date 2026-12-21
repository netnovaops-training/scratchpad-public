#!/usr/bin/env python3
"""apply_briefs.py - write the local-model briefs into the ticket files (NUC side). Dry run unless --apply.

Ticket: P2-OPS-ticket-system-v2-parts-1-n, part 3. Input: briefs.jsonl from llm_brief.py (PC, Ollama, local only).
Usage: python3 apply_briefs.py BRIEFS_JSONL [--apply]
For each open ticket in the file:
  - sets **Address:** (tickets_v2.set_address; added after Title, or replaced)
  - writes a "## Brief" section (Scope / Problem / Plan / Checks / Pages + code), placed before ## Parts or
    ## History. An existing ## Brief is replaced, so a rerun never stacks two.
  The brief is labelled "draft by local model, check before trusting" so nobody mistakes it for a verified fact.
Skips names that no longer exist (closed or renamed since the snapshot). One git commit afterwards is the undo.
OUTCOME: see README.md next to llm_brief.py (D:/scratchpad/nuc/session-2026-12-06/tickets-v2/).
"""
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path.home() / "nuc-homelab" / "bin"))
import tickets_lib as tl  # noqa: E402
import tickets_v2 as tv  # noqa: E402


def clean(x, n=400):
    """One line of plain text, capped; lists become '; '-joined."""
    if isinstance(x, list):
        x = "; ".join(str(i) for i in x)
    return " ".join(str(x or "").split())[:n]


def brief_block(r):
    plan = r.get("plan") or []
    plan = plan if isinstance(plan, list) else [plan]
    lines = ["## Brief", "", "_Draft by the local model (2026-12-06); check before trusting._", "",
             f"- **Scope:** {clean(r.get('scope'))}",
             f"- **Problem:** {clean(r.get('problem'))}",
             # "Steps", not "Plan": tickets_lib.read() parses every "- **X:**" line before ## History as a field,
             # and a brief "Plan" would overwrite the ticket's own Plan field (scaffold() and prompt() read it).
             "- **Steps:**"] + [f"  {i}. {clean(s, 200)}" for i, s in enumerate(plan[:3], 1)] + [
             f"- **Checks:** {clean(r.get('checks'))}",
             f"- **Pages + code:** {clean(r.get('pages_code'), 300)}", ""]
    return lines


def put_brief(text, block):
    """Replace an existing ## Brief section, else insert before ## Parts / ## History / end."""
    lines = text.split("\n")
    if "## Brief" in lines:
        s = lines.index("## Brief")
        e = s + 1
        while e < len(lines) and not lines[e].startswith("## "):
            e += 1
        lines[s:e] = block
    else:
        at = next((i for i, x in enumerate(lines) if x in ("## Parts", "## History")), len(lines))
        lines[at:at] = block
    return "\n".join(lines)


def main():
    apply = "--apply" in sys.argv
    recs = [json.loads(x) for x in pathlib.Path(sys.argv[1]).read_text(encoding="utf-8").splitlines() if x.strip()]
    done = skipped = 0
    for r in recs:
        p = tl.ROOT / f"{r['name']}.md"
        if not p.exists():
            skipped += 1
            continue
        if not apply:
            done += 1
            continue
        tv.set_address(r["name"], r["address"])
        with tl.locked():
            t = tl.read(r["name"])
            tl.write(t["path"], put_brief(t["text"], brief_block(r)))
        done += 1
    if apply:
        with tl.locked():
            tl.build_index()
    print(f"{'applied' if apply else 'DRY RUN, would apply'} {done}; skipped {skipped} (closed/renamed)")


if __name__ == "__main__":
    main()
