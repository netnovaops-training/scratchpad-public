"""pd_seed_hermes.py (2026-12-03): load the notes made from Mom's existing Paperless documents into Hermes. PC, by hand.

Jason 12-03 option A. Input: ~/pd-seed-mom.jsonl on the NUC, written by ~/nuc-homelab/bin/pd_seed_mom.py (private
model only; numbers checked against the document).
- Mom's Hermes (user5@example.com): one fact per personal paper (kind "papers", source "paperless"), plus ONE fact
  "Books and guides in her Paperless library" listing the books (cookbooks, Gutenberg) so they do not crowd her index.
- Jason's Hermes (both emails): ONE fact "Mom's papers in Paperless" with every title + Paperless id + first facts,
  because his Hermes cannot open her store ("share them, as I may need to help her").
Re-running is safe: Hermes replaces a fact with the same summary. Prints counts only.
Usage: python pd_seed_hermes.py [--dry-run]       Status: written 2026-12-03.
"""
import json
import subprocess
import sys

NUC = "server@100.64.0.10"
MOM, JASONS = "user5@example.com", ["user3@example.com", "user1@example.com"]

LOADER = r'''
import json, os, sys
sys.path.insert(0, "/app")
from shared.memory import MemoryStore
job = json.load(sys.stdin)
root = os.environ.get("HERMES_MEMORY_ROOT", "/memory")
mom = MemoryStore(root, job["mom"], "Mom")
for m in job["papers"]:
    mom.remember(m["summary"], m["body"], kind="papers", source="paperless")
if job["library"]:
    mom.remember("Books and guides in her Paperless library", job["library"], kind="papers", source="paperless")
for email in job["jasons"]:
    MemoryStore(root, email, "Jason").remember("Mom's papers in Paperless", job["overview"],
                                               kind="family", source="paperless")
print(f"saved {len(job['papers'])} papers + library for Mom, overview for {len(job['jasons'])} Jason store(s)")
'''


def main():
    dry = "--dry-run" in sys.argv
    out = subprocess.run(["ssh", "-o", "BatchMode=yes", NUC, "cat ~/pd-seed-mom.jsonl"],
                         capture_output=True, text=True, timeout=60)
    rows = [json.loads(l) for l in out.stdout.splitlines() if l.strip()]
    if not rows:
        sys.exit(f"no notes on the NUC (rc {out.returncode})")
    papers = [r for r in rows if not r["summary"].startswith("In her library: ")]
    books = [r for r in rows if r["summary"].startswith("In her library: ")]
    library = "Books and guides Mom has in Paperless (ask Jason to print any):\n" + "\n".join(
        f"- {r['summary'][len('In her library: '):]} (Paperless {r['doc']})" for r in books)
    overview = ("Mom's (user5@example.com) papers already in Paperless, with key facts. Her own Hermes has the full "
                "notes (kind 'papers').\n" + "\n".join(
                    f"- {r['summary']} [Paperless {r['doc']}]: " + " | ".join(r["body"].splitlines()[1:5])[:300]
                    for r in papers)
                + f"\nPlus {len(books)} books/guides: " + "; ".join(r["summary"][16:60] for r in books))
    if dry:
        return print(f"{len(papers)} papers, {len(books)} books; overview {len(overview)} chars")
    r = subprocess.run(["docker", "exec", "-i", "hermes", "python", "-c", LOADER],
                       input=json.dumps({"mom": MOM, "jasons": JASONS, "papers": papers,
                                         "library": library if books else "", "overview": overview}),
                       capture_output=True, text=True, timeout=180)
    print(r.stdout.strip() or r.stderr.strip()[-300:])


if __name__ == "__main__":
    main()
