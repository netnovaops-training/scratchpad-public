"""T1067 (2026-11-28): ClamAV scans files up to 4000 MB (was 95 MB). Mount our clamd.conf + intake env. COPY only."""
import pathlib
import sys

p = pathlib.Path(sys.argv[1])
s = p.read_text()


def sub(old, new):
    global s
    assert s.count(old) == 1, old[:70]
    s = s.replace(old, new)


sub("""    image: clamav/clamav:stable
    restart: unless-stopped
    volumes:
      - clamav_db:/var/lib/clamav
""", """    image: clamav/clamav:stable
    restart: unless-stopped
    volumes:
      - clamav_db:/var/lib/clamav
      # T1067 (2026-11-28, Jason: "up the limit to 4gb"): the image's own clamd.conf + 4000M size limits and
      # longer timeouts at the end (clamav/clamd.conf). Undo: delete this line and recreate clamav.
      - ./clamav/clamd.conf:/etc/clamav/clamd.conf:ro
""")
sub("""      # T0920: virus check before filing (scan.py); scanner down = upload held, not filed
      - CLAMD_HOST=clamav
""", """      # T0920: virus check before filing (scan.py); scanner down = upload held, not filed
      - CLAMD_HOST=clamav
      # T1067 (2026-11-28): scan files up to 4000 MB (was 95; clamav/clamd.conf allows 4000M). A 4 GB scan
      # takes minutes, so the wait for clamd's answer is 30 min (was 5).
      - INTAKE_SCAN_MAX_MB=4000
      - CLAMD_TIMEOUT=1800
""")
p.write_text(s)
print("compose patched")
