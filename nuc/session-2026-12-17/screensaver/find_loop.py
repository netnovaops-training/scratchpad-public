"""find_loop.py - find where a 'long' ambience video starts repeating (Jason 12-17: "many are just 8 min loops").
Input: mono 8 kHz wav of the first ~25 min. Takes a 20 s fingerprint (RMS envelope, 50 ms frames) from minute 1,
slides it across the rest; the best match after 2 min = loop length. Prints seconds and match score (1.0 = exact)."""
import sys, wave, numpy as np
w = wave.open(sys.argv[1]); sr = w.getframerate(); a = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32)
f = sr // 20; env = np.sqrt((a[: len(a) // f * f].reshape(-1, f) ** 2).mean(1)); env = np.log1p(env)
s0, L = 60 * 20, 20 * 20; ref = env[s0:s0 + L]; ref = (ref - ref.mean()) / (ref.std() + 1e-9)
best = (0, -1)
for i in range(s0 + 120 * 20, len(env) - L):
    seg = env[i:i + L]; seg = (seg - seg.mean()) / (seg.std() + 1e-9); c = float((ref * seg).mean())
    if c > best[1]: best = (i, c)
print(f"loop length {(best[0] - s0) / 20:.1f} s, match {best[1]:.3f}")
