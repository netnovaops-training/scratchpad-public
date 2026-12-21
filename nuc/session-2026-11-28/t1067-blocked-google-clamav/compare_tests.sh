#!/bin/sh
# T1067: run every test_*.py in the patched image AND the live (before-t1067) image, same env, and print
# only the files whose last line differs. Many tests need their own env/args, so the baseline matters.
cd /tmp/t1067-build
E="-e GOTENBERG_URL=http://x -e LLM_BASE=http://10.255.255.1 -e AUTH_LEVELS_URL=http://10.255.255.1"
for t in test_*.py; do
  new=$(docker run --rm --network none $E --entrypoint python nuc-homelab-intake:t1067-test "$t" 2>&1 | tail -1)
  if [ "$t" = test_t1067_blocked.py ]; then echo "$t NEW: $new"; continue; fi
  old=$(docker run --rm --network none $E -v /tmp/t1067-build/$t:/app/$t:ro --entrypoint python nuc-homelab-intake:before-t1067 "$t" 2>&1 | tail -1)
  [ "$new" = "$old" ] || echo "DIFF $t | before: $old | after: $new"
done
echo COMPARE_DONE
