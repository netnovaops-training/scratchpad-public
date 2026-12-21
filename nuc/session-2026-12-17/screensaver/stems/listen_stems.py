"""listen_stems.py - "listen" to every screensaver sound clip (Jason 12-17: "Ok listen").
AudioSet classifier (MIT AST, 527 sound labels) on CPU. 12 windows of 10 s per clip (every 30 s). Reports the top 3
labels and the strongest Music / Speech score in any window, and flags a clip when music or talking shows up where
it should not. Output: listen.tsv + printed table."""
import subprocess, sys, pathlib, numpy as np, torch
from transformers import ASTFeatureExtractor, ASTForAudioClassification
torch.set_num_threads(16)
M = "MIT/ast-finetuned-audioset-10-10-0.4593"
fe, model = ASTFeatureExtractor.from_pretrained(M), ASTForAudioClassification.from_pretrained(M).eval()
lab = model.config.id2label
MUSIC = [i for i, n in lab.items() if n in ("Music", "Musical instrument", "Singing", "Piano", "Guitar", "Synthesizer")]
SPEECH = [i for i, n in lab.items() if n in ("Speech", "Male speech, man speaking", "Female speech, woman speaking", "Narration, monologue")]
TALK_OK = {"kids_distant", "city_crowd", "airport_hall", "suburb_day"}   # voices expected here
rows = []
for f in sorted(pathlib.Path(sys.argv[2] if len(sys.argv) > 2 else "out").glob(sys.argv[1] if len(sys.argv) > 1 else "*.opus")):
    pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", str(f), "-ac", "1", "-ar", "16000", "-f", "s16le", "-"], capture_output=True).stdout
    a = np.frombuffer(pcm, np.int16).astype(np.float32) / 32768
    wins = [a[s * 16000:(s + 10) * 16000] for s in range(5, 350, 30)]
    x = fe(wins, sampling_rate=16000, return_tensors="pt")
    with torch.no_grad(): p = torch.sigmoid(model(**x).logits).numpy()
    mean = p.mean(0); top = ", ".join(f"{lab[i]} {mean[i]:.2f}" for i in mean.argsort()[::-1][:3])
    mu, sp = p[:, MUSIC].max(), p[:, SPEECH].max()
    name = f.stem; flag = []
    if mu > 0.3: flag.append(f"MUSIC {mu:.2f}")
    if sp > 0.3 and name not in TALK_OK: flag.append(f"TALK {sp:.2f}")
    rows.append((name, top, f"{mu:.2f}", f"{sp:.2f}", " ".join(flag) or "ok"))
    print(f"{name:18} {rows[-1][4]:22} {top}", flush=True)
open("listen.tsv", "w", encoding="utf-8").write("\n".join("\t".join(r) for r in rows) + "\n")
