"""Drop the test functions (inside `mod tests`) that contain the given line numbers; keeps CRLF. Prints their names."""
import re, sys
p, lines_bad = sys.argv[1], {int(x) for x in sys.argv[2:]}
L = open(p, "rb").read().decode("utf-8").replace("\r\n", "\n").split("\n")
start = next(i for i, l in enumerate(L) if l.startswith("mod tests"))
spans, i = [], start
while i < len(L):
    if re.match(r"^    (async )?fn \w+", L[i]):
        a = i
        while a - 1 > start and (L[a - 1].startswith("    #[") or L[a - 1].startswith("    //")):
            a -= 1
        j = i
        while L[j] != "    }":
            j += 1
        spans.append((a, j, re.search(r"fn (\w+)", L[i]).group(1)))
        i = j + 1
        continue
    i += 1
drop = [s for s in spans if any(s[0] + 1 <= n <= s[1] + 1 for n in lines_bad)]
keep = [l for k, l in enumerate(L) if not any(a <= k <= b for a, b, _ in drop)]
open(p, "wb").write("\n".join(keep).replace("\n", "\r\n").encode("utf-8"))
print("dropped tests:", " ".join(n for _, _, n in drop))
