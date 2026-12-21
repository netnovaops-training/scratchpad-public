"""Tests for neardup.text_key / group_by_text (ticket P2-DB-garden-drop-tag-pipeline-part-2, step 1).
Pure: no model, no network.  python test_neardup.py  -> prints PASS lines, exits 1 on a failure."""
import sys

import neardup as nd

FAILED = []


def check(name: str, ok: bool) -> None:
    """Print PASS/FAIL and remember failures."""
    print(("PASS " if ok else "FAIL ") + name)
    if not ok:
        FAILED.append(name)


A = {"name": "May Night Salvia", "size": "#1", "vendor": "Green Acre", "barcode": "0012345678905"}
A_UPC = dict(A, barcode="012345678905")                       # same code, UPC-A form
A_NOBC = dict(A, barcode="", name="MAY NIGHT  salvia.")       # re-shot, barcode not read
B = {"name": "Blue Angel Hosta", "size": "#1", "vendor": "Green Acre", "barcode": "0098765432109"}
B_NOBC = dict(B, barcode="")
EMPTY = {"name": "", "size": "", "vendor": "", "barcode": ""}

check("barcode forms match", nd.text_key(A) == nd.text_key(A_UPC))
check("name key ignores case/punct", nd.text_key(A_NOBC) == nd.text_key(dict(A, barcode="")))
check("different plants differ", nd.text_key(A) != nd.text_key(B))
check("nothing read -> no key", nd.text_key(EMPTY) == "")
check("short digits are not a barcode", nd.text_key(dict(A, barcode="1234")).startswith("nm:"))
g = nd.group_by_text([A, B, A_UPC, EMPTY, EMPTY, B])
check("groups keep order, first is kept", g == [[0, 2], [1, 5], [3], [4]])
# A copy whose barcode was missed still joins through the name key (was a limit before keys()).
check("barcode tag + name-only copy group", nd.group_by_text([A, A_NOBC]) == [[0, 1]])
check("name-only copies group", nd.group_by_text([B_NOBC, dict(B_NOBC, name="blue angel hosta")]) == [[0, 1]])

sys.exit(1 if FAILED else 0)
