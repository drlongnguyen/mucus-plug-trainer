"""Checks the built CT scans: names where anatomy says they should be, nothing mirrored, airways really air."""
import gzip
import json
import unittest
from pathlib import Path

import numpy as np

SCANS = Path(__file__).resolve().parents[1] / "public/scans"
SEGS = [f"RB{i}" for i in range(1, 11)] + ["LB1+2", "LB3", "LB4", "LB5", "LB6", "LB7+8", "LB9", "LB10"]
X, Y, Z = 0, 1, 2  # x to patient's left, y to back, z to head


class Checks:
    @classmethod
    def setUpClass(cls):
        d = SCANS / cls.scan
        cls.meta = json.loads((d / "meta.json").read_text())
        shape = cls.meta["size"][::-1]
        cls.vol, cls.air = (np.frombuffer(gzip.decompress((d / f).read_bytes()), np.uint8).reshape(shape).transpose(2, 1, 0)
                            for f in ("volume.gz", "airways.gz"))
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
            "left_main", "left_upper", "upper_division", "lingular", "left_lower", "left_basal"})

    def test_not_mirrored(self):
        for s in SEGS:
            self.assertEqual(self.c(s, X) < self.carina[X], s[0] == "R", s)
        heart_side = self.vol[:, :, : int(self.meta["carina"][2])] > 95  # soft tissue below the carina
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
        hu = self.vol.astype(int) * 10 - 1050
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

    def test_small_enough_to_load(self):
        self.assertLess((SCANS / self.scan / "volume.gz").stat().st_size, 60_000_000)


class TourScan(Checks, unittest.TestCase):
    scan = "aeropath-7"

    def test_role(self):
        self.assertEqual(self.meta["role"], "tour")


class TestScan(Checks, unittest.TestCase):
    scan = "aeropath-4"

    def test_role(self):
        self.assertEqual(self.meta["role"], "test")


if __name__ == "__main__":
    unittest.main()
