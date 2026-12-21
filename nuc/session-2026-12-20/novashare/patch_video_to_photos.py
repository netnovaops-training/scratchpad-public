"""patch_video_to_photos.py (2026-12-20, Novashare part 2): a camera video sent through Novashare WITHOUT the
video-library card goes with the sender's photos (/srv/photos/<person>), not to unsorted, so the nightly mover
(novashare_to_nas.py) carries photos and videos together to NAS Photos/Novashare/<sender>/. The video card (hint
"video") is decided in app.py before classify() runs, so Jellyfin uploads are unchanged.
Run in ~/nuc-homelab/intake. Backups: *.before-video-to-photos-1220. Refuses to run twice."""
import pathlib
import shutil

C, T = pathlib.Path("classify.py"), pathlib.Path("test_photos.py")
c, t = C.read_text(), T.read_text()
assert "VIDEO = {" not in c, "already patched"
for f in (C, T):
    shutil.copy2(f, f.with_name(f.name + ".before-video-to-photos-1220"))

a = 'IMAGE = {".jpg", ".jpeg", ".png", ".webp", ".tif", ".tiff", ".bmp", ".gif"}\n'
assert c.count(a) == 1
c = c.replace(a, a + '# 2026-12-20 Jason: camera videos go with the sender\'s photos, then nightly to NAS Photos (not unsorted)\n'
              'VIDEO = {".mp4", ".m4v", ".mov", ".3gp", ".mkv", ".webm", ".avi", ".wmv", ".mpg", ".mpeg", ".mts", ".m2ts"}\n')
b = '''    elif ext in PHOTO_EXT:
        kind = "photo"
        why.append(f"{ext} is a camera photo format")
'''
assert c.count(b) == 1
c = c.replace(b, b + '''    elif ext in VIDEO:
        kind = "photo"
        why.append(f"{ext} is a video, so with the sender's photos")
''')

m = 'check("classify: photo needs no grant", "photo" not in classify.GRANT_FOR_KIND)\n'
assert t.count(m) == 1
t = t.replace(m, m + '''(T / "clip.mov").write_bytes(b"\\x00\\x00\\x00\\x14ftypqt  ")
v = classify.classify(str(T / "clip.mov"), "clip.mov", None, "mom")
check("classify: camera video = with mom's photos", v["kind"] == "photo" and v["dest"] == "/srv/photos/mom")
(T / "clip.mp4").write_bytes(b"\\x00\\x00\\x00\\x18ftypmp42")
v = classify.classify(str(T / "clip.mp4"), "clip.mp4", None, "jason")
check("classify: .mp4 = with jason's photos", v["kind"] == "photo" and v["dest"] == "/srv/photos/jason")
''')
C.write_text(c)
T.write_text(t)
print("patched classify.py + test_photos.py")
