"""stage_mine.py (2026-12-21): stage ONLY this ticket's hunks of docker-compose.yml and web/Caddyfile.nuc (other
sessions have uncommitted edits in both). Takes HEAD's version, applies this ticket's blocks copied from the working
file, writes the result into the index (git hash-object -w + update-index). The working files are not touched."""
import subprocess

def git(*a, inp=None):
    return subprocess.run(["git", *a], input=inp, capture_output=True, text=True, check=True).stdout

def stage(path, text):
    h = git("hash-object", "-w", "--stdin", inp=text).strip()
    mode = git("ls-files", "-s", path).split()[0]
    git("update-index", "--cacheinfo", "%s,%s,%s" % (mode, h, path))

# compose: the abyss-direct service block
work, head = open("docker-compose.yml").read(), git("show", "HEAD:docker-compose.yml")
a = work.index("  abyss-direct:   # 2026-12-21"); b = work.index("  abyss-mounts:   # 2026-11-24 Abyss Find")
anchor = "  abyss-mounts:   # 2026-11-24 Abyss Find"
assert head.count(anchor) == 1 and "abyss-direct:" not in head
stage("docker-compose.yml", head.replace(anchor, work[a:b] + anchor))

# Caddyfile: the /d + /api/dsend block and /sent in @create
work, head = open("web/Caddyfile.nuc").read(), git("show", "HEAD:web/Caddyfile.nuc")
a = work.index("\t# 2026-12-21 abyss-direct"); b = work.index("\tlog_skip /v/*\n", a)
anchor = "\tlog_skip /v/*\n"
assert head.count(anchor) == 1 and "8310" not in head
head = head.replace(anchor, work[a:b] + anchor)
old = "@create path /new /api/items "
assert head.count(old) == 1
stage("web/Caddyfile.nuc", head.replace(old, "@create path /new /sent /api/items "))
print("staged")
