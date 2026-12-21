"""New sounds: source mp3 vs converted opus. Loudness (ebur128), channels, peak, and band shape with the level lift
taken out (>1.5 dB in 0-18 kHz -> re-encode at 64k)."""
import subprocess, sys, os, re
import numpy as np
Q = sys.argv[1]
def pcm(p, ch=1, t=60):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", p, "-ss", "5", "-t", str(t), "-ac", str(ch), "-ar", "48000", "-f", "f32le", "-"], capture_output=True)
    return np.frombuffer(r.stdout, np.float32)
def lufs(p):
    e = subprocess.run(["ffmpeg", "-nostats", "-i", p, "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True).stderr
    return float(re.findall(r"I:\s+(-?[\d.]+) LUFS", e)[-1]), float(re.findall(r"Peak:\s+(-?[\d.]+) dBFS", e)[-1])
B = [(0, 2000), (2000, 6000), (6000, 10000), (10000, 14000), (14000, 18000)]
def bands(x):
    X = np.abs(np.fft.rfft(x)) ** 2; f = np.fft.rfftfreq(len(x), 1 / 48000)
    return np.array([10 * np.log10(X[(f >= a) & (f < b)].sum() + 1e-12) for a, b in B])
bad = []
for line in open(os.path.join(Q, "map.txt")):
    n, src, m, t = line.strip().split("|")
    o = os.path.join(Q, n + ".opus"); s = os.path.join(Q, "src", n + ".mp3")
    L, pk = lufs(o); st = pcm(o, 2, 20).reshape(-1, 2); corr = np.corrcoef(st[:, 0], st[:, 1])[0, 1]
    a, b = pcm(s), pcm(o); k = min(len(a), len(b)); d = bands(b[:k]) - bands(a[:k]); d -= np.median(d)
    flag = "64k" if np.abs(d).max() > 1.5 else "ok"
    if flag != "ok": bad.append(n)
    print(f"{n:20} LUFS {L:6.1f} (target {t}) peak {pk:5.1f} dBTP | L/R corr {corr:4.2f} | band shape {np.round(d,1).tolist()} {flag}")
print("re-encode at 64k:", " ".join(bad))
