"""Shared by make_layers2.py (12-18): treeness() from make_layers.py."""
import numpy as np


def treeness(rgb):
    """1 = tree / branch / leaf, 0 = sky. Sky = blue over green and red, or bright and grey (haze, cloud)."""
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    mx, mn = rgb.max(-1), rgb.min(-1)
    lum, sat = (r + g + b) / 3, (mx - mn) / np.maximum(mx, 1e-3)
    blue = np.clip(((b - g) * 5 + (b - r) * 1.5 - .15) * 2.5, 0, 1) * np.clip((lum - .05) * 8, 0, 1)
    haze = np.clip((lum - .45) * 5, 0, 1) * np.clip((.22 - sat) * 6, 0, 1)
    return 1 - np.maximum(blue, haze)


