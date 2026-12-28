"""Before and after on the laptop's small model with the career-voice skill. Shows whether it helps and whether it invents. Nothing is used in a real letter."""
import json, re, sys; sys.path[:0] = ["../docs-host", "../career-kb"]
import docs_client, voice_check as V
from pathlib import Path
rule = Path("career-voice/SKILL.md").read_text(encoding="utf-8").split("## How it should sound")[1].split("Pattern list")[0]; ex = Path("career-voice/samples-jason.md").read_text(encoding="utf-8")[:1500]
IN = "I am thrilled to apply for the Help Desk Technician role. At SUNY Hometown I leveraged Remedyforce on a three-person team that resolved over 1,000 requests a year, ensuring seamless support for 5,000 users. I also spearheaded same-day guest Wi-Fi with QR codes, showcasing my passion for robust solutions. Ultimately, I am not just a technician, but a problem solver."
ask = lambda p: docs_client.job("ask", only="laptop", timeout=300, prompt=p)["text"].strip()
for name, p in (("without skill", "Rewrite this paragraph so it sounds human:\n\n" + IN), ("with skill", "Rewrite the paragraph in this person's voice. Keep every fact and number, add none. Give only the paragraph.\n\nRULES" + rule + "\n\nHOW THEY WRITE\n" + ex + "\n\nPARAGRAPH\n" + IN)):
    t = ask(p); new = sorted(set(re.findall(r"\d[\d,]*", t)) - set(re.findall(r"\d[\d,]*", IN))); print("##", name, "| to fix:", [a + ":" + b for a, b in V.check(t)], "| words a sentence:", V.stats(t), "| new numbers:", new, "\n", t, "\n")
