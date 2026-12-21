"""patch_build_ai_art_audio.py - add an audio section to ~/nuc-homelab/bin/build_ai_art.py (2026-12-17).
Jason 12-17: "the bbc are coming to the ai-art under audio" (personal use; the page is owner-only). Lists every
.mp3/.ogg/.wav/.m4a in WEB/audio with a player; nothing is copied (the files live there). Idempotent.
Run on the NUC: python3 patch_build_ai_art_audio.py
"""
import pathlib

p = pathlib.Path("/home/user/nuc-homelab/bin/build_ai_art.py")
s = p.read_text()
if "def audio_section" in s:
    raise SystemExit("already patched")
helper = '''

AUDIO_EXT = {".mp3", ".ogg", ".wav", ".m4a"}


def audio_section(folder="audio", head="Audio: garden sounds",
                  note="Sound effects for the garden (BBC Sound Effects: personal use only, 12-17)."):
    """Players for every sound in WEB/<folder> (nothing copied). Returns (nav, section, count)."""
    d = WEB / folder
    fs = sorted(f for f in d.iterdir() if f.suffix.lower() in AUDIO_EXT) if d.is_dir() else []
    if not fs:
        return "", "", 0
    items = "".join(f'<li class="wide"><figure><audio controls preload="none" src="{folder}/{html.escape(f.name)}">'
                    f'</audio><figcaption>{html.escape(f.stem)}</figcaption></figure></li>' for f in fs)
    nav = f'<a href="#{folder}">{html.escape(head)} ({len(fs)})</a>'
    sec = (f'<section id="{folder}"><h2>{html.escape(head)}<small>{len(fs)} sounds</small></h2>'
           f'<p>{html.escape(note)}</p><ul class="grid">{items}</ul></section>')
    return nav, sec, len(fs)
'''
s = s.replace("\n\ndef main():", helper + "\n\ndef main():", 1)
s = s.replace("""    page = (f'<!doctype html>""", """    an, asec, ac = audio_section()   # 12-17: sounds listed after the videos
    if ac:
        nav.insert(1 if nav and nav[0].startswith('<a href="#garden-video"') else 0, an)
        parts.insert(1 if parts and parts[0].startswith('<section id="garden-video"') else 0, asec)
        print(f"audio: {ac} sounds")
    page = (f'<!doctype html>""", 1)
s = s.replace("video{width:100%;display:block;background:#000}",
              "video{width:100%;display:block;background:#000}audio{width:100%;display:block}", 1)
p.write_text(s)
print("patched")
