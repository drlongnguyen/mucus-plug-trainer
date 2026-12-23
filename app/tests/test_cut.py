"""Checks app/public/cut, the real CT slices of the horizontal cut: anatomy, and agreement with the same scan in the CT tab."""
import gzip
import io
import json
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

PUBLIC = Path(__file__).resolve().parents[1] / "public"
CUT = PUBLIC / "cut"


class CutTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.meta = json.loads((CUT / "meta.json").read_text())
        cls.w, cls.h, cls.n = cls.meta["size"]
        cls.ct, cls.labels = (CUT / "ct.bin").read_bytes(), (CUT / "labels.bin").read_bytes()
        cls.code = {p["node"]: i for i, p in enumerate(cls.meta["parts"], 1)}

    def tone(self, k):
        return np.asarray(Image.open(io.BytesIO(self.ct[self.meta["ct"][k]:self.meta["ct"][k + 1]])).convert("L")).astype(int)

    def names(self, k):
        both = np.frombuffer(gzip.decompress(self.labels[self.meta["labels"][k]:self.meta["labels"][k + 1]]), np.uint8)
        return both[:self.w * self.h].reshape(self.h, self.w), both[self.w * self.h:].reshape(self.h, self.w)

    def at(self, mm):
        return round((mm - self.meta["lowest"]) / self.meta["spacing"][2])

    def test_small_enough_to_load(self):
        self.assertLess(sum(f.stat().st_size for f in CUT.iterdir()), 9_000_000)

    def test_all_slices_open_and_cover_the_lungs(self):
        for k in range(0, self.n, 12):
            self.assertEqual(self.tone(k).shape, (self.h, self.w))
        self.assertLess(self.names(0)[1].max() and (self.names(0)[1] > 0).sum(), 6000)
        self.assertLess((self.names(self.n - 1)[1] > 0).sum(), 6000)

    def test_grey_values_fit_the_names(self):
        part, seg = self.names(self.at(-50))
        tone = self.tone(self.at(-50))
        hu = np.interp(tone, [t for _, t in self.meta["tones"]], [h for h, _ in self.meta["tones"]])
        self.assertLess(np.median(hu[(seg > 0) & (part == 0)]), -750, "lung")
        for node, low in (("aorta", 150), ("heart", 100)):
            self.assertGreater(np.median(hu[part == self.code[node]]), low, node)
        k = self.at(-14)  # the pulmonary trunk; further out the arteries are thinner than a slice
        self.assertGreater(np.median(np.interp(self.tone(k), [t for _, t in self.meta["tones"]], [h for h, _ in self.meta["tones"]])[self.names(k)[0] == self.code["artery"]]), 150)
        air = np.isin(part, [i for i, p in enumerate(self.meta["parts"], 1) if p["kind"] == "bronchus"])
        self.assertLess(np.median(hu[air]), -800, "airways")

    def test_anatomy(self):
        x = lambda node, mm: np.nonzero(self.names(self.at(mm))[0] == self.code[node])[1].mean()
        y = lambda node, mm: np.nonzero(self.names(self.at(mm))[0] == self.code[node])[0].mean()
        self.assertGreater(x("heart", -80), self.w / 2, "most of the heart lies on the patient's left, right in the picture")
        self.assertLess(x("superior_vena_cava", 5), x("aorta", 5))
        self.assertGreater(y("esophagus", -40), y("heart", -40), "the oesophagus runs behind the heart")
        self.assertLess(x("liver", -120), x("stomach", -120))
        for mm in (40, 0, -40, -80):
            seg, middle = self.names(self.at(mm))[1], self.w / 2
            self.assertLess(np.nonzero((seg > 0) & (seg < 11))[1].mean(), middle - 40)
            self.assertGreater(np.nonzero(seg > 10)[1].mean(), middle + 40)

    def test_same_segments_as_in_the_ct_tab(self):
        scan = PUBLIC / "scans" / self.meta["id"]
        meta = json.loads((scan / "meta.json").read_text())
        nx, ny, nz = meta["size"]
        seg = np.frombuffer(gzip.decompress((scan / "segments.gz").read_bytes()), np.uint8).reshape(nz, ny, nx)
        self.assertEqual(self.meta["confirmed"], meta["check"]["confirmed"])
        for mm in (30, -20, -70):
            own, k = self.names(self.at(mm))[1], round(meta["carina"][2] + mm / meta["spacing"][2])
            near = [np.bincount(seg[q].ravel(), minlength=19)[1:] for q in range(k - 2, k + 3)]
            count = np.bincount(own.ravel(), minlength=19)[1:]
            self.assertTrue(((count >= np.min(near, 0) * 0.97 - 5) & (count <= np.max(near, 0) * 1.03 + 5)).all(), mm)

    def test_levels_rise_together_with_the_model(self):
        a = np.array(self.meta["anchors"])
        self.assertTrue((np.diff(a, axis=0) > 0).all() and [0, 0] in a.tolist())
        self.assertLess(np.abs(a[:, 0] - a[:, 1]).max(), 25)

    def test_the_best_slice_shows_the_segment_and_its_bronchus(self):
        for s, k in self.meta["best"].items():
            part, seg = self.names(k)
            code = next(i for i, p in enumerate(self.meta["parts"], 1) if p.get("id") == s)
            self.assertGreater((part == code).sum(), 3, s)


if __name__ == "__main__":
    unittest.main()
