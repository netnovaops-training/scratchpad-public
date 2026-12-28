"""Second try (12-22): one sentence at a time, told exactly which words to drop, up to 3 tries; a line with a new or missing number, or still flagged, is refused and the original stays marked for a person."""
import re, sys; sys.path[:0] = ["../docs-host"]
import docs_client, voice_check as V
IN = re.search(r'IN = "(.*?)"\n', open("laptop_try.py", encoding="utf-8").read())[1]; nums = lambda s: sorted(re.findall(r"\d[\d,]*", s)); out = []; left = 0
for s in re.split(r"(?<=[.!?])\s+", IN):
    h = V.check(s); best = s; t = s
    for _ in range(3 if h else 0):
        t = docs_client.job("ask", only="laptop", timeout=120, prompt="Say this in plain words, like a person talking. One sentence, first person. Do not use these words: " + ", ".join(sorted({b for _, b in V.check(t)} | {"passion", "excited"})) + ". Keep every fact and number. Add nothing.\n\nSentence: " + s + "\n\nPlain sentence:")["text"].strip().strip('"').split("\n")[0]
        if not V.check(t) and nums(t) == nums(s): best = t; break
    left += bool(V.check(best)); out.append(best)
print(" ".join(out)); print("still flagged sentences:", left, "of", len(out), "| words a sentence", V.stats(" ".join(out)))
