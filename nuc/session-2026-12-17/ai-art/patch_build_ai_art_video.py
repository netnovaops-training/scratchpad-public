"""patch_build_ai_art_video.py - add a videos section to ~/nuc-homelab/bin/build_ai_art.py (2026-12-17).
Jason 12-17: list the garden videos on /ai-art/ and never show a blank player (H.265 first, H.264 fallback).
Run on the NUC: python3 patch_build_ai_art_video.py   (idempotent: does nothing if VIDEO_DIRS is already there).
Outcome: see README in this folder.
"""
import pathlib

p = pathlib.Path("/home/user/nuc-homelab/bin/build_ai_art.py")
s = p.read_text()
if "VIDEO_DIRS" in s:
    raise SystemExit("already patched")
helper = '''

VIDEO_DIRS = [("garden-video", "Garden: animated tests",
               "Animated garden clips (12-17). H.265 first, H.264 for browsers without it.")]


def video_section(folder, head, note):
    """One section of players for WEB/<folder> (the videos live there; nothing is copied). Pairs <stem>-h265.mp4 and
    <stem>-h264.mp4: the browser plays the first source it supports (Jason 12-17: no blank players)."""
    d = WEB / folder
    if not d.is_dir():
        return "", "", 0
    stems = sorted({f.name[:-9] for f in d.glob("*-h26[45].mp4")})
    items = []
    for st in stems:
        src = "".join(f'<source src="{folder}/{html.escape(st)}-{c}.mp4" type="{t}">'
                      for c, t in (("h265", "video/mp4; codecs=&quot;hvc1&quot;"), ("h264", "video/mp4"))
                      if (d / f"{st}-{c}.mp4").exists())
        items.append(f'<li class="wide"><figure><video controls loop muted playsinline preload="metadata">{src}'
                     f'</video><figcaption>{html.escape(st)}</figcaption></figure></li>')
    if not items:
        return "", "", 0
    nav = f'<a href="#{folder}">{html.escape(head)} ({len(items)})</a>'
    sec = (f'<section id="{folder}"><h2>{html.escape(head)}<small>{len(items)} videos</small></h2>'
           f'<p>{html.escape(note)}</p><ul class="grid">{"".join(items)}</ul></section>')
    return nav, sec, len(items)
'''
s = s.replace("\n\ndef main():", helper + "\n\ndef main():", 1)
s = s.replace("""    page = (f'<!doctype html>""", """    for vf, vh, vn in VIDEO_DIRS:   # 12-17: videos listed too, first on the page
        n_, s_, c_ = video_section(vf, vh, vn)
        if c_:
            nav.insert(0, n_)
            parts.insert(0, s_)
            print(f"{vf}: {c_} videos")
    page = (f'<!doctype html>""", 1)
s = s.replace("figcaption{font-size", ".wide{grid-column:span 2}video{width:100%;display:block;background:#000}\n"
              "figcaption{font-size", 1)
p.write_text(s)
print("patched")
