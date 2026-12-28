"""PC graphics-card model vs laptop model on the same clean-up, sentence by sentence and whole. Same rules, same refusal of new numbers."""
import json, re, subprocess, sys, time, urllib.request; sys.path[:0] = ["../docs-host"]
import docs_client, voice_check as V
from pathlib import Path
IN = re.search(r'IN = "(.*?)"\n', open("laptop_try.py", encoding="utf-8").read())[1]; nums = lambda s: sorted(re.findall(r"\d[\d,]*", s))
rule = Path("career-voice/SKILL.md").read_text(encoding="utf-8").split("## How it should sound")[1].split("Pattern list")[0]; ex = Path("career-voice/samples-jason.md").read_text(encoding="utf-8")[:1500]
def gpu(p):
    b = json.dumps({"model": "gemma4:12b", "stream": False, "think": False, "options": {"temperature": 0.3, "num_ctx": 4096, "num_predict": 400}, "messages": [{"role": "user", "content": p}]})
    r = subprocess.run(["docker", "exec", "-i", "litellm", "python3", "-c", "import sys,urllib.request as u;print(u.urlopen(u.Request('http://ollama:11434/api/chat',sys.stdin.buffer.read(),{'Content-Type':'application/json'}),timeout=90).read().decode())"], input=b.encode(), capture_output=True, timeout=110); return json.loads(r.stdout.decode("utf-8"))["message"]["content"].strip()
t = time.time(); print("laptop:", {k: v for k, v in docs_client.job("ping", only="laptop").items() if k != "secs"}); d = docs_client.job("pdf", only="laptop", md="# Test\n\nHello."); print("laptop PDF", len(d["data"]), "letters of data,", round(time.time() - t, 1), "s")
P = "Rewrite the paragraph in this person's voice. Keep every fact and number, add none. Give only the paragraph.\n\nRULES" + rule + "\n\nHOW THEY WRITE\n" + ex + "\n\nPARAGRAPH\n" + IN
t = time.time(); o = gpu(P); print(f"GPU, whole paragraph: {time.time()-t:.1f} s | to fix {len(V.check(o))} {[b for a,b in V.check(o)]} | numbers kept {nums(o)==nums(IN)}\n{o}\n")
if V.check(o): t = time.time(); o = gpu(P.replace("PARAGRAPH\n" + IN, "Do not use: " + ", ".join(b for a, b in V.check(o)) + "\n\nPARAGRAPH\n" + o)); print(f"GPU, second pass: {time.time()-t:.1f} s | to fix {len(V.check(o))} | numbers kept {nums(o)==nums(IN)}\n{o}")
