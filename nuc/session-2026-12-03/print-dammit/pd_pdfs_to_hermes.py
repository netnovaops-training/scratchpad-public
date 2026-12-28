"""pd_pdfs_to_hermes.py (2026-12-13, ticket P1-OPS-ms-pat-pi-ssh-850-tailscale): every PDF sent to Ms Pat's
print box goes into Mom's Hermes as a note she (and Hermes) can find later.

Path: Ms Pat's Pi (print-dammit, ~/print-files/files/<id>.pdf; also copied to her PAT-USB stick)
  -> NUC ~/bin/pat-pdfs-pull.sh (hourly :17): ~/pat-pdfs/<id>.pdf + <id>.txt (text, pypdf from the find image)
  -> THIS script on the PC (Hermes runs here): one fact per PDF in Mom's store, kind "papers",
     source "print-dammit"; then marks it done on the NUC with <id>.hermes. Re-running skips marked ones.
The PDF itself stays on the NUC (Kopia backup) and on her USB stick; Hermes holds the text (max 6,000 chars).
Usage: py -3.14 -I pd_pdfs_to_hermes.py [--dry-run] [--test]
  --test  writes into a throwaway store (selftest@invite.local) and deletes the fact again; Mom's store untouched.
Verified 2026-12-13 with a Gotenberg-made test PDF (--test). Prints counts only, never the text.
"""
import json
import subprocess
import sys

NUC = "server@100.64.0.10"
MOM = "user5@example.com"

LOADER = r'''
import json, os, sys
sys.path.insert(0, "/app")
from shared.memory import MemoryStore
job = json.load(sys.stdin)
st = MemoryStore(os.environ.get("HERMES_MEMORY_ROOT", "/memory"), job["email"], job["name"])
done = []
for d in job["docs"]:
    f = st.remember(d["summary"], d["body"], kind="papers", source="print-dammit")
    done.append(d["id"])
    if job["test"]:
        hits = [x for x in st.facts() if getattr(x, "summary", "") == d["summary"]]
        print("test fact stored:", bool(hits))
        st.forget(f.slug)
        print("test fact removed:", not [x for x in st.facts() if getattr(x, "summary", "") == d["summary"]])
print(json.dumps(done))
'''


def ssh(cmd, **kw):
    return subprocess.run(["ssh", "-o", "BatchMode=yes", NUC, cmd], capture_output=True, text=True, timeout=120, **kw)


def main():
    dry, test = "--dry-run" in sys.argv, "--test" in sys.argv
    pattern = "selftest-*.txt" if test else "*.txt"
    ls = ssh(f"cd ~/pat-pdfs 2>/dev/null && for t in {pattern}; do [ -e \"$t\" ] || continue; "
             f"b=${{t%.txt}}; {'' if test else '[ -e $b.hermes ] && continue;'} case $b in selftest-*) {'' if test else 'continue;'} esac; "
             f"echo \"$b $(date -r $b.pdf +%F)\"; done")
    rows = [l.split() for l in ls.stdout.splitlines() if l.strip()]
    # 12-23 private guard: skip any PDF whose SHA-256 is a private I-9 paper (list kept by pat-pdfs-pull.sh).
    # Fail closed: if the list can't be read, load nothing this run.
    priv = ssh("cat ~/pat-pdfs/.private-sha256")
    if priv.returncode:
        return print("private list unreadable: nothing loaded")
    if rows and priv.stdout.strip():
        sums = ssh("cd ~/pat-pdfs && sha256sum -- " + " ".join(f"{fid}.pdf" for fid, _ in rows)).stdout
        bad = {l.split()[1].lstrip("*")[:-4] for l in sums.splitlines()
               if len(l.split()) == 2 and l.split()[0] in set(priv.stdout.split())}
        if bad:
            print(f"skipped {len(bad)} private paper(s)")
        rows = [r for r in rows if r[0] not in bad]
    # 12-23 review M3: only Mom's own PDFs go into Mom's store. pat-pdfs-pull.sh writes ~/pat-pdfs/.owners
    # ("<id> <by>" from pat's queue). Fail closed: no owner list, or no owner for a PDF, loads nothing for it.
    own = ssh("cat ~/pat-pdfs/.owners") if not test else subprocess.CompletedProcess([], 0,
        "".join(f"{r[0]} Mom\n" for r in rows), "")   # --test: its own selftest files count as Mom's
    if own.returncode:
        return print("owner list unreadable: nothing loaded")
    owners = dict(l.split(None, 1) for l in own.stdout.splitlines() if len(l.split()) == 2)
    others = [r for r in rows if owners.get(r[0]) != "Mom"]
    if others:
        print(f"skipped {len(others)} PDF(s) that are not Mom's")
    rows = [r for r in rows if owners.get(r[0]) == "Mom"]
    if not rows:
        return print("nothing new")
    docs = []
    for fid, day in rows:
        text = ssh(f"head -c 6000 ~/pat-pdfs/{fid}.txt").stdout.strip()
        first = next((l.strip() for l in text.splitlines() if l.strip()), "(no text)")[:80]
        docs.append({"id": fid, "summary": f"PDF from Print Dammit {day}: {first}",
                     "body": f"Sent to Ms Pat's print box on {day} (file {fid}.pdf, kept on her USB stick and the NUC).\n\n{text}"})
    if dry:
        return print(f"{len(docs)} new PDF(s) would be added")
    job = {"email": "selftest@invite.local" if test else MOM, "name": "Test" if test else "Mom", "docs": docs, "test": test}
    r = subprocess.run(["docker", "exec", "-i", "hermes", "python", "-c", LOADER], input=json.dumps(job),
                       capture_output=True, text=True, timeout=180)
    lines = r.stdout.strip().splitlines()
    if r.returncode or not lines:
        sys.exit("hermes load failed: " + r.stderr.strip()[-300:])
    for l in lines[:-1]:
        print(l)
    done = json.loads(lines[-1])
    if not test and done:
        ssh("cd ~/pat-pdfs && touch " + " ".join(f"{d}.hermes" for d in done))
    print(f"{len(done)} PDF(s) {'tested' if test else 'added to Mom’s Hermes'}")


if __name__ == "__main__":
    main()
