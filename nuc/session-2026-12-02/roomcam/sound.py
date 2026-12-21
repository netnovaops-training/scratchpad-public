"""roomcam sound trigger (2026-12-02): any noise louder than the room's background starts an event, except dogs.

Jason: "very sensitive, except I don't want to include dog barking". The mic stream (mono, 16 kHz, s16le) comes
from roomcam's ffmpeg through a FIFO. Every 0.5 s the loudness (dBFS) is compared with a slowly tracked noise
floor; a window SOUND_DB louder than the floor is classified by YAMNet (Google's AudioSet model, 521 classes,
TFLite, run with ai-edge-litert). Dog classes (dog, bark, yip, howl, bow-wow, growling, whimper) and silence are
ignored; anything else calls on_sound(label). Model + labels: /app/yamnet.tflite (sha256 pinned in Dockerfile).
"""
import os
import time
import zipfile

import numpy as np
from ai_edge_litert.interpreter import Interpreter

RATE, WIN, HOP = 16000, 15600, 8000
SOUND_DB = float(os.environ.get("SOUND_DB", "8"))      # dB above the background that counts as a noise
MIN_DBFS = float(os.environ.get("SOUND_MIN_DBFS", "-62"))
DOG = {"Dog", "Bark", "Yip", "Howl", "Bow-wow", "Growling", "Whimper (dog)", "Canidae, dogs, wolves"}
IGNORE = DOG | {"Silence"}
MODEL = "/app/yamnet.tflite"


class Classifier:
    """YAMNet wrapper: waveform (float32, -1..1, 15600 samples) to (top label, dog score)."""

    def __init__(self):
        self.it = Interpreter(model_path=MODEL)
        self.it.allocate_tensors()
        self.inp = self.it.get_input_details()[0]["index"]
        self.out = self.it.get_output_details()[0]["index"]
        with zipfile.ZipFile(MODEL) as z:
            self.labels = z.read("yamnet_label_list.txt").decode().splitlines()
        self.dog_idx = [i for i, n in enumerate(self.labels) if n in DOG]

    def classify(self, wave):
        """Top non-trivial label and the summed dog-class score for one window."""
        self.it.set_tensor(self.inp, wave.astype(np.float32))
        self.it.invoke()
        s = self.it.get_tensor(self.out)[0]
        return self.labels[int(np.argmax(s))], float(s[self.dog_idx].sum())


def listen(fifo, on_sound, log):
    """Read the mic FIFO until EOF (ffmpeg stopped); call on_sound(label) for each non-dog noise."""
    clf = Classifier()
    floor, ring = None, np.zeros(WIN, np.float32)
    last_log = 0.0
    with open(fifo, "rb") as fh:
        while True:
            raw = fh.read(HOP * 2)
            if len(raw) < HOP * 2:
                return
            chunk = np.frombuffer(raw, np.int16).astype(np.float32) / 32768.0
            ring = np.concatenate([ring[HOP:], chunk])
            db = 20 * np.log10(max(float(np.sqrt(np.mean(chunk ** 2))), 1e-6))
            if floor is None:
                floor = db
            loud = db > floor + SOUND_DB and db > MIN_DBFS
            if not loud:
                floor = floor * 0.98 + db * 0.02          # background follows only quiet windows
                continue
            label, dog = clf.classify(ring)
            if label in IGNORE or dog >= 0.3:
                if time.time() - last_log > 60:
                    log(f"sound ignored: {label} (dog {dog:.2f}, {db:.0f} dBFS)")
                    last_log = time.time()
                continue
            on_sound(label, db)
