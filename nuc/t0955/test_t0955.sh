#!/usr/bin/env bash
# test_t0955.sh - T0955 proof on COPIES of the to-do lists (TODO_FILE points at them; HOME is throw-away).
#   bash test_t0955.sh DIR_WITH_PATCHED_COPIES
# 1) todo_close.py: close the highest open item, add one -> the new number is above every closed number.
# 2) todo_api.add(): same check for an item typed on the page.
# The same checks on the unpatched copies show the reuse (proof the test catches the bug).
# Variables: D (patched copies), T (throw-away HOME + list copies), top (highest open number), fails.
set -u
D=$1; T=$(mktemp -d); mkdir -p "$T/list"; fails=0
cp ~/nuc-homelab/TODO-ALL.md ~/nuc-homelab/TODO-DONE.md "$T/list/"
cp ~/learning-src/todo_close.py "$D/" 2>/dev/null || true
maxnum() { grep -o '\*\*T[0-9]*\*\*' "$1" | tr -d '*T' | sort -n | tail -1; }
top=$(maxnum "$T/list/TODO-ALL.md")
env HOME=$T TODO_FILE=$T/list/TODO-ALL.md PYTHONPATH=$D python3 "$D/todo_close.py" NUC --done "T$top" "test close for the T0955 check" \
  --add "t0955 check item|where|found|do" > "$T/out.txt" 2>&1
new=$(grep -o 'Next free number: T[0-9]*' "$T/out.txt" | tr -dc 0-9)
newitem=$(grep -n 't0955 check item' "$T/list/TODO-ALL.md" | head -1)
newnum=$(echo "$newitem" | grep -o '\*\*T[0-9]*\*\*' | tr -dc 0-9)
donemax=$(maxnum "$T/list/TODO-DONE.md")
if [ -n "$newnum" ] && [ "$((10#$newnum))" -gt "$((10#$donemax))" ]; then echo "PASS close T$top then add -> T$newnum (highest closed T$donemax)"
else echo "FAIL close T$top then add -> T${newnum:-none} (highest closed T$donemax)"; fails=1; fi
# the page's add()
pagenum=$(cd "$D" && env HOME=$T TODO_FILE=$T/list/TODO-ALL.md python3 -c "import todo_api; print(todo_api.add('t0955 page check'))" 2>/dev/null | tr -dc 0-9)
donemax=$(maxnum "$T/list/TODO-DONE.md")
if [ -n "$pagenum" ] && [ "$((10#$pagenum))" -gt "$((10#$donemax))" ]; then echo "PASS page add -> T$pagenum (highest closed T$donemax)"
else echo "FAIL page add -> T${pagenum:-none} (highest closed T$donemax)"; fails=1; fi
trash-put "$T"
[ $fails = 0 ] && echo "ALL PASS" || echo "SOME FAILED"
exit $fails
