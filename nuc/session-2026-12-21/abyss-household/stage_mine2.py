"""stage_mine2.py (2026-12-21): stage ONLY this change's hunks of docker-compose.yml and web/Caddyfile.nuc (other
sessions have uncommitted edits in both): HEAD + my blocks copied from the working file, written to the index."""
import subprocess

def git(*a, inp=None):
    return subprocess.run(["git", *a], input=inp, capture_output=True, text=True, check=True).stdout

def stage(path, text):
    h = git("hash-object", "-w", "--stdin", inp=text).strip()
    mode = git("ls-files", "-s", path).split()[0]
    git("update-index", "--cacheinfo", "%s,%s,%s" % (mode, h, path))

head = git("show", "HEAD:docker-compose.yml")
old = "      - DIRECT_TTL_S=3600\n"
assert head.count(old) == 1
stage("docker-compose.yml", head.replace(old, old + "      - DIRECT_HANDOFF_ORIGIN=https://drop.example.com   # Novashare hands files to /d/send\n"))

work, head = open("web/Caddyfile.nuc").read(), git("show", "HEAD:web/Caddyfile.nuc")
start, end = "\t# 2026-12-21 abyss-direct", "\tlog_skip /v/*\n"
wa = work.index(start); wb = work.index(end, wa)
ha = head.index(start); hb = head.index(end, ha)
head = head[:ha] + work[wa:wb] + head[hb:]
old = "@album_public path /album/manifest.webmanifest /album/icon-192.png"
assert head.count(old) == 1
head = head.replace(old, "@album_public path /album/manifest.webmanifest /album/icon-32.png /album/icon-192.png")
stage("web/Caddyfile.nuc", head)
print("staged")
