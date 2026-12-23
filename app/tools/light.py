"""The light form of a CT volume: one WebP picture for each slice, one after the other in one file. Used by the scans of the CT tab."""
import io
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from PIL import Image

# Grey values: 6 HU a step in the lung, 5 HU in soft tissue, so that both windows look smooth. js/volume.js reads them back.
TONES = [[-1000, 0], [-190, 135], [410, 255]]


def pack(hu, file, quality=90):
    """hu: x to the patient's left, y to the back, z to the head. Returns where each slice begins; the last number is the size of the file."""
    def picture(k):
        f = io.BytesIO()
        Image.fromarray(np.interp(hu[:, :, k].T, *zip(*TONES)).round().astype(np.uint8)).convert("RGB").save(f, "WEBP", quality=quality, method=4)
        return f.getvalue()
    with ThreadPoolExecutor(6) as pool:
        parts = list(pool.map(picture, range(hu.shape[2])))
    file.write_bytes(b"".join(parts))
    return np.cumsum([0] + [len(p) for p in parts]).tolist()
