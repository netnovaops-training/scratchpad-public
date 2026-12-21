"""Old (≈90 kbps) vs new (48 kbps) opus: level and energy per frequency band over 60 s (mono mix), via ffmpeg."""
import subprocess, sys, os
import numpy as np
Q = sys.argv[1]
def pcm(p):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", p, "-ss", "30", "-t", "60", "-ac", "1", "-ar", "48000", "-f", "f32le", "-"], capture_output=True)
    return np.frombuffer(r.stdout, np.float32)
B = [(0, 2000), (2000, 6000), (6000, 10000), (10000, 14000), (14000, 18000), (18000, 20000)]
def bands(x):
    X = np.abs(np.fft.rfft(x)) ** 2; f = np.fft.rfftfreq(len(x), 1 / 48000)
    return [10 * np.log10(X[(f >= a) & (f < b)].sum() + 1e-12) for a, b in B]
for n in sorted(os.listdir(os.path.join(Q, "old"))):
    a, b = pcm(os.path.join(Q, "old", n)), pcm(os.path.join(Q, "new", n)); m = min(len(a), len(b)); a, b = a[:m], b[:m]
    rms = lambda x: 20 * np.log10(np.sqrt((x ** 2).mean()) + 1e-12)
    print(f"{n:22} {os.path.getsize(os.path.join(Q,'old',n))>>10:5} KB -> {os.path.getsize(os.path.join(Q,'new',n))>>10:5} KB | level {rms(a):6.1f} -> {rms(b):6.1f} dB | band change dB 0-2k..18-20k:", [round(y - x, 1) for x, y in zip(bands(a), bands(b))])
