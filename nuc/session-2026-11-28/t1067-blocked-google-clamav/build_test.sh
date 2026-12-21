#!/bin/sh
# T1067: patch a COPY of intake, build a test image, run the new test + every existing test_*.py.
set -e
rm -rf /tmp/t1067-build
cp -r ~/nuc-homelab/intake /tmp/t1067-build
cd /tmp/t1067-build
python3 /tmp/patch_blocked.py share.py atomic_ui.py
python3 /tmp/patch_google.py share.py
cp /tmp/test_t1067_blocked.py .
python3 -m py_compile share.py atomic_ui.py
docker build -q -t nuc-homelab-intake:t1067-test . >/dev/null && echo BUILT
E="-e GOTENBERG_URL=http://x -e LLM_BASE=http://10.255.255.1 -e AUTH_LEVELS_URL=http://10.255.255.1 -e INTAKE_KEY=k -e INTAKE_TOKEN=t"
for t in test_t1067_blocked.py test_t0889_share.py test_t0889_step4.py test_t0889_step6.py test_capture.py; do
  out=$(docker run --rm --network none $E --entrypoint python nuc-homelab-intake:t1067-test "$t" 2>&1 | tail -1)
  echo "$t: $out"
done
