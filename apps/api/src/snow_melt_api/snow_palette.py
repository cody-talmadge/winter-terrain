"""Shared v9 snow colors for indexed public tiles and RGBA previews."""

import json
from functools import lru_cache
from pathlib import Path

import numpy as np

BANDS = json.loads(Path(__file__).with_name("snow_palette.json").read_text())
CAP = BANDS[-1]["min"]
# Index zero is transparent. Index one starts just above zero, then a new
# index starts every quarter inch. All band boundaries are representable.
DEPTHS = np.arange(4 * CAP + 1, dtype=np.float32) / 4
THRESHOLDS_CM = DEPTHS[1:] * np.float32(2.54)


def indices_for_depth(data):
    visible = np.isfinite(data) & (data > 0)
    indices = np.zeros(data.shape, dtype=np.uint8)
    indices[visible] = np.searchsorted(THRESHOLDS_CM, data[visible], side="right") + 1
    return indices


@lru_cache(maxsize=1)
def palette():
    rgba = np.zeros((256, 4), dtype=np.uint8)
    entries = rgba[1:len(DEPTHS) + 1]
    for index, band in enumerate(BANDS):
        start = band["min"]
        end = BANDS[index + 1]["min"] if start < CAP else CAP + 1
        mask = (DEPTHS >= start) & (DEPTHS < end)
        colors = np.array([list(bytes.fromhex(c[1:])) for c in band["colors"]])
        stops = np.linspace(start, end, len(colors))
        for channel in range(3):
            entries[mask, channel] = np.rint(
                np.interp(DEPTHS[mask], stops, colors[:, channel])
            )
    entries[:, 3] = np.rint(np.interp(DEPTHS, [24, CAP], [185, 255]))
    return rgba
