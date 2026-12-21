"""G1 security fix (2026-12-13): add a last layer to ~/nuc-homelab/voice/Dockerfile.cpu that
lifts starlette past CVE-2026-48710 (CISA KEV, fixed in 1.0.1).

Why a last layer: chatterbox-tts 0.1.7 pins gradio 6.8.0, which caps starlette<1.0,
fastapi<1.0 and pillow<13. gradio is only chatterbox's demo UI; voice/server.py never
imports it. The layer upgrades over the cap and fails the build if starlette/fastapi/PIL
or chatterbox.tts stop importing. Idempotent: a second run changes nothing.
Run on the NUC: python3 g1_voice_dockerfile_patch.py ~/nuc-homelab/voice/Dockerfile.cpu
"""
import sys

path = sys.argv[1]
text = open(path).read()
marker = "security fix G1"
anchor = "ENV PYTHONPATH=/opt/luxtts:/app\n"
layer = r'''
# 2026-12-13 security fix G1 (ticket P1-SEC-security-fix-g1-patch-actively-exploited):
# CVE-2026-48710 (CISA KEV) is fixed in starlette 1.0.1, but chatterbox-tts 0.1.7 pins
# gradio 6.8.0, which caps starlette<1.0, fastapi<1.0 and pillow<13. gradio is only
# chatterbox's demo web UI; server.py never imports it. Upgrade over the cap, last;
# the import check fails the build if either engine or the web stack breaks.
RUN pip install --no-cache-dir "starlette>=1.0.1" "fastapi>=0.168" "pillow>=13.0.0" \
    && python -c "import starlette, fastapi, PIL; print(starlette.__version__, fastapi.__version__, PIL.__version__)" \
    && python -c "import chatterbox.tts"
'''
if marker in text:
    print("already patched")
    sys.exit(0)
if text.count(anchor) != 1:
    sys.exit("anchor not found exactly once; not changed")
open(path, "w", newline="\n").write(text.replace(anchor, anchor + layer))
print("patched")
