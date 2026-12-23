"""Fetch the scans of reading_cases.json from the NCI Imaging Data Commons (LIDC-IDRI, CC BY 3.0) and store each as <number>.npz.

Usage: fetch_lidc.py <folder> [patient number, e.g. 0428 ...]
Needs idc-index, pydicom, requests, numpy. Then, for each scan: TotalSegmentator --ta total --ml with the five lobes, liver, spleen, stomach,
colon and oesophagus as --roi_subset, saved as <number>_lobes.nii.gz.
v: Hounsfield units, x to the patient's left, y to the back, z to the head; sp: mm; uid: the series.
"""
import io
import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pydicom
import requests
from idc_index import index

STORE = "https://idc-open-data.s3.amazonaws.com/"


def files(prefix):
    keys, more = [], ""
    while True:
        text = requests.get(STORE, params={"list-type": 2, "prefix": prefix, **({"continuation-token": more} if more else {})}, timeout=60).text
        keys += re.findall(r"<Key>([^<]+\.dcm)</Key>", text)
        found = re.search("<NextContinuationToken>([^<]+)", text)
        if not found:
            return keys
        more = found.group(1)


def slice_of(key):
    for _ in range(4):
        try:
            return pydicom.dcmread(io.BytesIO(requests.get(STORE + key, timeout=60).content))
        except Exception as e:
            problem = e
            time.sleep(1)
    raise problem


def main(folder, *only):
    folder = Path(folder)
    cases = json.loads((Path(__file__).parent / "reading_cases.json").read_text())
    table = index.IDCClient().index
    for case in cases.values():
        number = case["patient"][-4:]
        if (only and number not in only) or (folder / f"{number}.npz").exists():
            continue
        row = table[(table.PatientID == case["patient"]) & (table.Modality == "CT")].iloc[0]  # one CT series for each of these patients
        with ThreadPoolExecutor(24) as pool:
            s = list(pool.map(slice_of, files(row.series_aws_url.split("idc-open-data/")[1].rstrip("*"))))
        s.sort(key=lambda x: float(x.ImagePositionPatient[2]))
        z = np.array([float(x.ImagePositionPatient[2]) for x in s])
        assert np.ptp(np.diff(z)) < 0.02 and [float(v) for v in s[0].ImageOrientationPatient] == [1, 0, 0, 0, 1, 0], number
        v = np.stack([x.pixel_array.astype(np.float32) * float(x.RescaleSlope) + float(x.RescaleIntercept) for x in s], 2).transpose(1, 0, 2)
        np.savez_compressed(folder / f"{number}.npz", v=v.clip(-1100, 3000).astype(np.int16), uid=str(s[0].SeriesInstanceUID),
                            sp=np.array([float(s[0].PixelSpacing[1]), float(s[0].PixelSpacing[0]), float(np.median(np.diff(z)))]))
        print(number, v.shape, flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:])
