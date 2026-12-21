"""2026-12-06: make roomcam send no per-event emails (Jason chose "daily digest only").

Run on the NUC from ~/nuc-homelab/roomcam: python3 roomcam_digest_patch.py
Backup taken first: ~/archive/2026-12-06/roomcam.py.before-digest, image tag nuc-roomcam:before-digest.
Each replace asserts exactly one match, so a changed file fails loudly instead of half-patching.
"""
from pathlib import Path

p = Path("roomcam.py")
s = p.read_text()

EDITS = [
    (
        'MOTION_FRACTION = float(os.environ.get("MOTION_FRACTION", "0.02"))\n',
        'MOTION_FRACTION = float(os.environ.get("MOTION_FRACTION", "0.02"))\n'
        "# 2026-12-06: Jason got ~300 emails a day (one early + one full clip per event, plus sound triggers).\n"
        '# He chose "daily digest only": EVENT_EMAILS=0 (default) still saves every clip to the NUC/NAS but\n'
        "# sends no per-event email; the 9 AM daily check lists the events. Set EVENT_EMAILS=1 to get them back.\n"
        'EVENT_EMAILS = os.environ.get("EVENT_EMAILS", "0") == "1"\n',
    ),
    (
        "                if clip:\n                    queue_email(f\"Room camera: {ev['why'][0].upper()}",
        "                if clip and EVENT_EMAILS:\n                    queue_email(f\"Room camera: {ev['why'][0].upper()}",
    ),
    (
        '                if clip:\n                    note = ""',
        '                if clip and EVENT_EMAILS:\n                    note = ""',
    ),
    (
        'Their videos follow in separate emails:")',
        '" + ("Their videos follow in separate emails:" if EVENT_EMAILS '
        'else "Their videos are saved on the NAS (Cam-Events):"))',
    ),
]
for old, new in EDITS:
    assert s.count(old) == 1, f"expected exactly one match for: {old[:60]!r}"
    s = s.replace(old, new)
p.write_text(s)
print("patched")
