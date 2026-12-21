#!/usr/bin/env python3
"""patch_find_music_kind.py - Abyss Find gets a "Music" type (2026-12-09, AFK, branch afk/2026-12-09-music).

Evidence: after the NAS music sources went in, 99,620 of 100,051 music rows were kind "other" (mp3/flac/m4a), so the
type chips could not narrow a search to songs, and a song row said "File". Sounds were already servable (SEND has the
audio MIME types); only the KIND was missing. Edits the worktree copy at ~/afk-wt-music (never the live tree).
"""
W = "/home/user/afk-wt-music/abyss/"


def sub(path, old, new, count=1):
    s = open(W + path).read()
    assert s.count(old) == count, (path, old, s.count(old))
    open(W + path, "w").write(s.replace(old, new))


sub("find.py", 'KINDS = ("photo", "video", "pdf", "document", "other")',
    'MUSIC = {".mp3", ".flac", ".m4a", ".wav", ".ogg", ".opus", ".aac", ".wma", ".aiff", ".alac"}\n'
    'KINDS = ("photo", "video", "music", "pdf", "document", "other")   # music: 12-09, NAS Music sources')
sub("find.py", '    if ext in VIDEO:\n        return "video"\n',
    '    if ext in VIDEO:\n        return "video"\n    if ext in MUSIC:\n        return "music"\n')
sub("static/send.js", '["video", "Videos"], ["pdf", "PDFs"]', '["video", "Videos"], ["music", "Music"], ["pdf", "PDFs"]')
sub("static/send.js", 'video: "Video", pdf: "PDF"', 'video: "Video", music: "Song", pdf: "PDF"')
sub("test_abyss.py", 'check("find type filter: video / photo / document / other",',
    'check("find type filter: video / photo / music / document / other",')
sub("test_abyss.py", 'and q(kind="document") == ["notes.docx"] and sorted(q(kind="other")) == ["pi-song.mp3", "setup.exe"])',
    'and q(kind="document") == ["notes.docx"] and q(kind="music") == ["pi-song.mp3"]\n'
    '          and sorted(q(kind="other")) == ["setup.exe"])')
sub("test_abyss.py", 'jk.get("kinds") == {"other": 1}', 'jk.get("kinds") == {"music": 1}')
print("patched")
