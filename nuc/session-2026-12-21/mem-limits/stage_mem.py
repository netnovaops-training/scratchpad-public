"""stage_mem.py (2026-12-21): stage ONLY this ticket's docker-compose.yml changes (other sessions have uncommitted
edits in it). Copies each of my lines/blocks from the working file onto HEAD's text, writes it to the index."""
import re, subprocess

def git(*a, inp=None):
    return subprocess.run(["git", *a], input=inp, capture_output=True, text=True, check=True).stdout

work, head = open("docker-compose.yml").read(), git("show", "HEAD:docker-compose.yml")
# 1. every mem_limit line tagged with this ticket goes after the same service's restart line in HEAD
for m in re.finditer(r"\n(  ([a-z0-9-]+):[^\n]*)\n(?:(?!\n  [a-z]).)*?\n(    mem_limit: [^\n]*P2-OPS-memory-limits[^\n]*\n(?:    environment:\n      #[^\n]*\n      #[^\n]*\n      - JAVA_TOOL_OPTIONS=[^\n]*\n)?)", work, re.S):
    svc_line, svc, block = m.group(1), m.group(2), m.group(3)
    i = head.index("\n" + svc_line + "\n")
    if svc == "voice":
        j = head.index("    restart: unless-stopped\n", i)
        r = re.search(r"    restart: \"no\"[^\n]*\n", work[work.index("\n" + svc_line + "\n"):]).group(0)
        head = head[:j] + r + block + head[j + len("    restart: unless-stopped\n"):]
    else:
        j = head.index("    restart: unless-stopped\n", i) + len("    restart: unless-stopped\n")
        head = head[:j] + block + head[j:]
# 2. voice port + profile
a = work.index("      # 2026-12-21 Jason: stop when unused."); b = work.index('      - "127.0.0.1:18091:8091"\n') + len('      - "127.0.0.1:18091:8091"\n')
old = '      - "127.0.0.1:8091:8091"   # 2026-11-28 Jason: closed (no LAN client in 7 days); reopen = 192.168.1.86\n'
assert head.count(old) == 1
head = head.replace(old, work[a:b])
prof = re.search(r"    profiles: \[\"on-demand\"\][^\n]*\n", work).group(0)
head = head.replace("    container_name: voice-cpu\n", "    container_name: voice-cpu\n" + prof, 1)
assert head.count("P2-OPS-memory-limits") == 9, head.count("P2-OPS-memory-limits")
h = git("hash-object", "-w", "--stdin", inp=head).strip()
mode = git("ls-files", "-s", "docker-compose.yml").split()[0]
git("update-index", "--cacheinfo", "%s,%s,docker-compose.yml" % (mode, h))
print("staged")
