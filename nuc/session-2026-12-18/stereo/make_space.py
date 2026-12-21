"""12-18 Jason: after FFmpeg stereo, "try these too to give added effects": pyroomacoustics + pedalboard.
- MOVERS (train, mower, trimmer, horns, gulls, distant dog): the MONO original moves along a path past two ears
  (0.18 m apart) in a pyroomacoustics AnechoicRoom (outdoors = no walls), chunk by chunk with overlap-add; the path
  is periodic (left -> right -> left over the clip) and the clip is run twice with the second pass kept, so the
  loop has no seam. A mild level pan + far-ear dullness is added so it also moves on speakers, not only headphones.
- BEDS (everything else): the FFmpeg Haas stereo (st/) + pedalboard Reverb (outdoor, wide, low mix) + a slow light
  Chorus; also run on the clip twice so the reverb tail wraps around the loop.
Out: space/<name>.opus (stereo, 96 kb/s). Originals in mono/ and st/ untouched. Usage: py -3.12 -E -s make_space.py"""
import subprocess, pathlib, numpy as np
import pyroomacoustics as pra
from pedalboard import Pedalboard, Reverb, Chorus, LowShelfFilter
FS = 48000
MOVERS = {"train_distant": (70, 1), "mower_distant": (35, 1), "whacker_distant": (30, 1),
          "horns_distant": (60, 1), "seagulls": (20, 2), "dog_distant": (45, 1)}   # 12-18 check: .5 = one side only   # name: (distance m, sweeps per clip)
D = pathlib.Path(__file__).parent; (D / "space").mkdir(exist_ok=True)
def read(p, ch):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(p), "-f", "f32le", "-ac", str(ch), "-ar", str(FS), "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, ch).T.copy()
def write(x, name):
    x = x / max(1e-6, np.abs(x).max()) * .89                               # same headroom for every clip
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(FS), "-ac", "2", "-i", "-", "-c:a", "libopus", "-b:a", "96k",
                    str(D / "space" / f"{name}.opus")], input=x.T.astype(np.float32).tobytes(), check=True)
def mover(x, dist, sweeps):
    n = len(x); y2 = np.concatenate([x, x]); N = len(y2); hop = 4800; win = np.hanning(2 * hop)
    out = np.zeros((2, N + 48000))
    ears = np.array([[-.09, .09], [0, 0], [1.6, 1.6]])                     # listener at the origin, 1.6 m up
    for s in range(0, N - 2 * hop, hop):
        t = (s + hop) / n                                                  # position on the (periodic) path
        px = np.sin(2 * np.pi * sweeps * t) * dist * 1.6                   # left <-> right
        room = pra.AnechoicRoom(dim=3, fs=FS, sigma2_awgn=None)
        room.add_source([px, dist, 1.5], signal=y2[s:s + 2 * hop] * win); room.add_microphone_array(ears)
        room.simulate(); sig = room.mic_array.signals
        ang = px / np.hypot(px, dist)                                      # -1 left .. +1 right
        g = np.array([np.sqrt((1 - .35 * ang) / 1), np.sqrt((1 + .35 * ang) / 1)])
        L = min(sig.shape[1], out.shape[1] - s); out[:, s:s + L] += sig[:, :L] * g[:, None]
    # 12-18 check: measured left louder while the source was on the right -> rows come out swapped; flip them
    return out[::-1, n:2 * n]                                              # second pass = seamless loop
def train(x, dist=40, period=40.0):
    """12-18 Jason "if the train is coming, it needs to go from one speaker to the next": full passes, far left ->
    far right every `period` s (fade in on the left, loudest crossing the middle, fade out on the right, so the jump
    back is silent); pyroomacoustics delays/distance + a full constant-power pan (speakers)."""
    n = len(x); y2 = np.concatenate([x, x]); N = len(y2); hop = 2400; win = np.hanning(2 * hop)
    out = np.zeros((2, N + 48000)); ears = np.array([[-.09, .09], [0, 0], [1.6, 1.6]])
    P = int(period * FS); P = n // max(1, round(n / P))                   # whole passes per clip: seamless loop
    for s in range(0, N - 2 * hop, hop):
        u = ((s + hop) % P) / P                                            # 0..1 through one pass
        px = (u * 2 - 1) * dist * 4                                        # -4d .. +4d
        room = pra.AnechoicRoom(dim=3, fs=FS, sigma2_awgn=None)
        room.add_source([px, dist, 1.5], signal=y2[s:s + 2 * hop] * win); room.add_microphone_array(ears)
        room.simulate(); sig = room.mic_array.signals[::-1]                # rows swapped (see mover)
        ang = px / np.hypot(px, dist); th = (ang + 1) * np.pi / 4          # constant-power pan, full left..right
        edge = np.clip(min(u, 1 - u) / .12, 0, 1)                          # silent at both ends of a pass
        g = np.array([np.cos(th), np.sin(th)]) * edge * 1.4
        L = min(sig.shape[1], out.shape[1] - s); out[:, s:s + L] += sig[:, :L] * g[:, None]
    return out[:, n:2 * n]
board = Pedalboard([LowShelfFilter(cutoff_frequency_hz=120, gain_db=-2),
                    Chorus(rate_hz=.12, depth=.12, centre_delay_ms=9, feedback=0, mix=.15),
                    Reverb(room_size=.55, damping=.6, wet_level=.14, dry_level=.9, width=1.0)])
def bed(x):
    n = x.shape[1]; y = board(np.concatenate([x, x], 1), FS)[:, n:2 * n]
    # 12-18 check: the Haas step left every bed ~3 dB to the right; even the two sides out
    r = np.sqrt((y ** 2).mean(1)); return y * (r.mean() / np.maximum(r, 1e-9))[:, None]
import sys
ONLY = set(sys.argv[1:])   # names to redo; none = all
for p in sorted((D / "mono").glob("*.opus")):
    name = p.stem
    if ONLY and name not in ONLY: continue
    if name == "train_distant": y = train(read(p, 1)[0])
    elif name in MOVERS: y = mover(read(p, 1)[0], *MOVERS[name])
    else: y = bed(read(D / "st" / p.name, 2))
    write(y, name); print(name, "mover" if name in MOVERS else "bed", round(y.shape[1] / FS, 1), "s")
