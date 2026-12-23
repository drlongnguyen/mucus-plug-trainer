"""Checks the built CT scans: names where anatomy says they should be, nothing mirrored, airways really air."""
import gzip
import io
import json
import unittest
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

SCANS = Path(__file__).resolve().parents[1] / "public/scans"
SEGS = [f"RB{i}" for i in range(1, 11)] + ["LB1+2", "LB3", "LB4", "LB5", "LB6", "LB7+8", "LB9", "LB10"]
X, Y, Z = 0, 1, 2  # x to patient's left, y to back, z to head


class Checks:
    @classmethod
    def setUpClass(cls):
        d = SCANS / cls.scan
        cls.meta = json.loads((d / "meta.json").read_text())
        shape = cls.meta["size"][::-1]
        cls.air, cls.seg = (np.frombuffer(gzip.decompress((d / f).read_bytes()), np.uint8).reshape(shape).transpose(2, 1, 0) for f in ("airways.gz", "segments.gz"))
        ct, at = (d / "ct.bin").read_bytes(), cls.meta["ct"]
        tone = np.stack([np.asarray(Image.open(io.BytesIO(ct[a:b])).convert("L")) for a, b in zip(at, at[1:])]).transpose(2, 1, 0)
        table = np.interp(np.arange(256), [t for _, t in cls.meta["tones"]], [h for h, _ in cls.meta["tones"]])
        cls.hu = table[tone].astype(np.int16)
        sp = np.array(cls.meta["spacing"])
        cls.pos = {s: (np.argwhere(cls.air == i + 1) * sp).mean(0) for i, s in enumerate(SEGS)}
        cls.carina = np.array(cls.meta["carina"]) * sp

    def c(self, s, axis):
        return self.pos[s][axis]

    def test_every_name_is_there(self):
        self.assertEqual([s["id"] for s in self.meta["segments"]], SEGS)
        for s in SEGS:
            self.assertGreater((self.air == SEGS.index(s) + 1).sum(), 150, s)
        self.assertEqual({t["id"] for t in self.meta["trunks"]}, {
            "trachea", "right_main", "right_upper", "intermedius", "middle", "right_lower", "right_basal",
            "left_main", "left_upper", "upper_division", "lingular", "left_lower", "left_basal"} | self.extra)

    def test_not_mirrored(self):
        for s in SEGS:
            self.assertEqual(self.c(s, X) < self.carina[X], s[0] == "R", s)
        heart_side = self.hu[:, :, : int(self.meta["carina"][2])] > -100  # soft tissue below the carina
        self.assertGreater(np.argwhere(heart_side)[:, 0].size, 0)

    def test_right_lung_anatomy(self):
        self.assertEqual(max((s for s in SEGS if s[0] == "R"), key=lambda s: self.c(s, Z)), "RB1")
        self.assertGreater(self.c("RB2", Y), self.c("RB3", Y), "RB2 is behind RB3")
        self.assertLess(self.c("RB4", X), self.c("RB5", X), "RB4 is lateral to RB5")
        self.assertGreater(self.c("RB6", Y), self.c("RB5", Y), "RB6 is behind the middle lobe")
        self.assertGreater(self.c("RB6", Z), self.c("RB10", Z), "RB6 is above RB10")
        self.assertGreater(self.c("RB10", Y), self.c("RB8", Y), "RB10 is behind RB8")
        self.assertEqual(max(("RB7", "RB8", "RB9"), key=lambda s: self.c(s, X)), "RB7", "RB7 is the medial one")

    def test_left_lung_anatomy(self):
        self.assertEqual(max((s for s in SEGS if s[0] == "L"), key=lambda s: self.c(s, Z)), "LB1+2")
        self.assertGreater(self.c("LB1+2", Y), self.c("LB3", Y), "LB1+2 is behind LB3")
        self.assertGreater(self.c("LB4", Z), self.c("LB5", Z), "LB4 is above LB5")
        self.assertGreater(self.c("LB6", Y), self.c("LB7+8", Y), "LB6 is behind LB7+8")
        self.assertGreater(self.c("LB10", Y), self.c("LB7+8", Y), "LB10 is behind LB7+8")
        self.assertGreater(self.c("LB9", X), self.c("LB10", X), "LB9 is lateral to LB10")

    def test_main_bronchi_have_no_unnamed_holes(self):
        sp = np.array(self.meta["spacing"])
        hole = np.argwhere(self.air == 200)
        if len(hole):
            self.assertGreater(np.linalg.norm((hole - self.meta["carina"]) * sp, axis=1).min(), 25)

    def test_airways_contain_air(self):
        hu = self.hu
        for s in SEGS:
            self.assertLess(np.median(hu[self.air == SEGS.index(s) + 1]), -700, s)
        self.assertLess(np.median(hu[self.air == 100]), -900, "trachea")

    def test_each_path_leads_from_the_carina_into_its_segment(self):
        sp = np.array(self.meta["spacing"])
        for i, s in enumerate(self.meta["segments"]):
            p = np.array(s["path"])
            start = (p[0] - self.meta["carina"]) * sp  # in the trachea, 2 to 3 cm above the carina
            self.assertTrue(18 < start[Z] < 32, f"{s['id']} starts {start[Z]:.0f} mm above the carina")
            self.assertLess(np.linalg.norm((p - self.meta["carina"]) * sp, axis=1).min(), 3, s["id"])
            self.assertLess(np.linalg.norm(np.diff(p, axis=0) * sp, axis=1).max(), 3, s["id"])
            q = np.rint(p[-1]).astype(int)
            near = self.air[tuple(slice(v - 2, v + 3) for v in q)]
            self.assertIn(i + 1, near, s["id"])
            self.assertEqual([x["name"] for x in s["steps"]][-2:], [s["id"], s["id"]])
            self.assertGreaterEqual(len(s["steps"]), 4)
            self.assertTrue(all(0 <= x["angle"] <= 90 for x in s["steps"]))

    def test_quiz_points_lie_in_their_segment(self):
        for i, s in enumerate(self.meta["segments"]):
            self.assertGreaterEqual(len(s["points"]), 2, s["id"])
            for q in s["points"]:
                near = self.air[tuple(slice(int(v) - 1, int(v) + 2) for v in q)]
                self.assertIn(i + 1, near, s["id"])

    def test_segments_fill_the_lungs(self):
        voxel = np.prod(self.meta["spacing"]) / 1000  # mL
        ml = {s: (self.seg == i + 1).sum() * voxel for i, s in enumerate(SEGS)}
        self.assertTrue(all(25 < v < 600 for v in ml.values()), ml)
        self.assertEqual(set(np.unique(self.seg)), set(range(19)))
        lung = ndimage.binary_erosion(ndimage.binary_opening(self.hu < -650, iterations=2), iterations=3)  # clearly lung: below -650 HU
        lung &= ndimage.binary_dilation(self.seg > 0, iterations=3)  # not the air outside the body or in the trachea
        lung &= self.air == 0
        self.assertGreater((self.seg[lung] > 0).mean(), 0.97)

    def test_each_segment_is_one_piece_around_its_own_bronchus(self):
        for i, s in enumerate(SEGS):
            lab, n = ndimage.label(self.seg == i + 1)
            self.assertGreater(np.bincount(lab.ravel())[1:].max() / (lab > 0).sum(), 0.995, s)
            own = self.seg[(self.air == i + 1) & (self.seg > 0)]
            self.assertGreater((own == i + 1).mean(), 0.9, s)  # the first 5 mm may run through a neighbour

    def test_confirmed_basal_segments_reach_the_diaphragm(self):
        # S7 to S10 meet on the diaphragm (doi 10.21037/tlcr.2019.12.21); a name that fails here needs another look
        for names in (("RB6", "RB7", "RB8", "RB9", "RB10"), ("LB6", "LB7+8", "LB9", "LB10")):
            ids = [SEGS.index(s) + 1 for s in names]
            lobe = np.isin(self.seg, ids)
            i, j = np.nonzero(lobe.any(2))
            bottom = self.seg[i, j, lobe.argmax(2)[i, j]]
            for s, n in zip(names[1:], ids[1:]):
                if s in self.meta["check"]["confirmed"]:
                    self.assertGreater((bottom == n).mean(), 0.05, s)

    def test_confirmed_lateral_basal_segments_reach_the_outer_side(self):
        for side, s in (("R", "RB9"), ("L", "LB9")):
            if s not in self.meta["check"]["confirmed"]:
                continue
            seg = self.seg if side == "R" else self.seg[::-1]
            ids = [i + 1 for i, x in enumerate(SEGS) if x[0] == side]
            lung = np.isin(seg, ids)
            j, k = np.nonzero(lung.any(0))
            outer = seg[lung.argmax(0)[j, k], j, k]
            basal = np.isin(outer, [i + 1 for i, x in enumerate(SEGS) if x[0] == side and x[2:] in ("6", "7", "8", "7+8", "9", "10")])
            share = (outer[basal] == SEGS.index(s) + 1).mean()
            if side == "L" and self.small_s9:
                self.assertIn("LS9 is small", self.meta["check"]["remark"])
                self.assertLess(share, 0.1, "LS9 fits the rule now: take the remark away")
            else:
                self.assertGreater(share, 0.1, s)

    small_s9 = False

    def test_the_lung_map_has_no_thin_slivers(self):
        lungs = self.seg > 0
        thin = lungs & ~ndimage.binary_opening(lungs, iterations=2)
        self.assertLess(thin.sum() / lungs.sum(), 0.005)

    def test_names_checked_by_the_radiologist(self):
        self.assertEqual([s for s in SEGS if s not in self.meta["check"]["confirmed"]], self.doubtful)
        self.assertTrue(self.meta["check"]["date"])
        self.assertEqual(self.meta["check"]["held"], self.held)

    def test_a_doubtful_s9_also_holds_back_s10(self):
        # the map gives the area of a wrongly named S9 to its neighbours, mostly S10
        for side in "RL":
            if f"{side}B9" in self.doubtful:
                self.assertIn(f"{side}B10", self.doubtful)

    def test_small_enough_to_load(self):
        self.assertLess((SCANS / self.scan / "ct.bin").stat().st_size, 12_000_000)


class TestScan(Checks, unittest.TestCase):
    scan = "aeropath-7"
    doubtful = ["RB9", "RB10"]  # renamed after review; waiting for a check of their arteries
    held = []
    extra = {"right_9_10"}

    def test_the_new_rb9_and_rb10_fit_the_lung_map(self):
        lobe = np.isin(self.seg, range(6, 11))
        i, j = np.nonzero(lobe.any(2))
        bottom = self.seg[i, j, lobe.argmax(2)[i, j]]
        for s in (9, 10):
            self.assertGreater((bottom == s).mean(), 0.15, f"RB{s}")
        self.assertLess(self.c("RB9", X), self.c("RB10", X) - 8, "RB9 lies outside RB10")
        self.assertGreater(self.c("RB10", Y), self.c("RB8", Y) + 10)

    def test_role(self):
        self.assertEqual(self.meta["role"], "test")


class TourScan(Checks, unittest.TestCase):
    scan = "aeropath-4"
    doubtful = []  # the last three (LB7+8, LB9, LB10) were confirmed on 2026-12-23
    extra = set()
    held = []
    small_s9 = True  # confirmed although the map gives LS9 less than 1% of the outer side; the app says so

    def test_borders_between_lobes_lie_on_the_fissures(self):
        """A fissure is a thin dense line. On the other scan it is too faint for this; that one was checked by eye."""
        lobe = np.array([0, 1, 1, 1, 2, 2, 3, 3, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5, 5])[self.seg]
        hu = ndimage.maximum_filter1d(ndimage.gaussian_filter(self.hu.astype(np.float32), 0.6), 5, axis=2)
        for upper, lower in ((1, 3), (1, 2), (4, 5)):
            e = np.argwhere((lobe[:, :, 1:] == upper) & (lobe[:, :, :-1] == lower))
            e = e[(e[:, 2] > 12) & (e[:, 2] < self.seg.shape[2] - 12)]
            above, line, below = (np.median(hu[e[:, 0], e[:, 1], e[:, 2] + d]) for d in (6, 0, -5))
            self.assertGreater(line - max(above, below), 5, (upper, lower))

    def test_role(self):
        self.assertEqual(self.meta["role"], "tour")


if __name__ == "__main__":
    unittest.main()
