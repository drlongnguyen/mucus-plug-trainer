"""Checks the built 3D model, including that each bronchus lies where anatomy says it should."""
import unittest
from pathlib import Path

import numpy as np
import trimesh

GLB = Path(__file__).resolve().parents[1] / "public/data/model.glb"
SEGS = [f"RB{i}" for i in range(1, 11)] + ["LB1_2", "LB3", "LB4", "LB5", "LB6", "LB7_8", "LB9", "LB10"]
# stems shared by two segments -> those segments
STEMS = {"trunk_middle_lobe": ("RB4", "RB5"), "trunk_lingula": ("LB4", "LB5"), "trunk_LB9_10": ("LB9", "LB10")}
X, Y, Z = 0, 1, 2  # +X patient's left, +Y up, +Z front


class ModelTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        scene = trimesh.load(GLB)
        cls.nodes = {n: scene.geometry[scene.graph[n][1]] for n in scene.graph.nodes_geometry}

    def c(self, seg, axis):
        return self.nodes[f"airway_{seg}"].triangles_center.mean(0)[axis]

    def test_has_every_named_part(self):
        want = {f"{k}_{s}" for k in ("airway", "region") for s in SEGS} | {"trunk_trachea", "trunk_right", "trunk_left"} | set(STEMS)
        self.assertEqual(set(self.nodes), want)
        for n, m in self.nodes.items():
            self.assertGreater(len(m.faces), 50, n)

    def test_file_is_small_enough_to_open_quickly(self):
        self.assertLess(GLB.stat().st_size, 6_000_000)

    def test_right_and_left_are_not_swapped(self):
        for s in SEGS:
            for kind in ("airway", "region"):
                x = self.nodes[f"{kind}_{s}"].triangles_center.mean(0)[X]
                self.assertTrue(x < 0 if s.startswith("R") else x > 0, f"{kind}_{s} x={x:.0f}")

    def test_right_lung_anatomy(self):
        self.assertEqual(max((s for s in SEGS if s[0] == "R"), key=lambda s: self.c(s, Y)), "RB1")
        self.assertLess(self.c("RB2", Z), self.c("RB3", Z), "RB2 is behind RB3")
        self.assertLess(self.c("RB4", X), self.c("RB5", X), "RB4 is lateral to RB5")
        self.assertLess(self.c("RB6", Z), self.c("RB8", Z), "RB6 is behind RB8")
        self.assertLess(self.c("RB10", Z), self.c("RB8", Z), "RB10 is behind RB8")
        self.assertLess(self.c("RB9", X), self.c("RB7", X), "RB9 is lateral to RB7")

    def test_left_lung_anatomy(self):
        self.assertEqual(max((s for s in SEGS if s[0] == "L"), key=lambda s: self.c(s, Y)), "LB1_2")
        self.assertGreater(self.c("LB4", Y), self.c("LB5", Y), "LB4 is above LB5")
        self.assertLess(self.c("LB6", Z), self.c("LB7_8", Z), "LB6 is behind LB7+8")
        self.assertLess(self.c("LB10", Z), self.c("LB7_8", Z), "LB10 is behind LB7+8")

    def test_shared_stems_belong_to_no_single_segment(self):
        trunks = {n: m for n, m in self.nodes.items() if n.startswith("trunk_")}
        for s in SEGS:
            pts = self.nodes[f"airway_{s}"].sample(6000)
            gap = {n: np.abs(trimesh.proximity.closest_point(m, pts)[1]).min() for n, m in trunks.items()}
            self.assertLess(min(gap.values()), 1.5, f"{s} starts from no trunk or stem")
            for stem, children in STEMS.items():
                if s in children:
                    self.assertEqual(min(gap, key=gap.get), stem, s)
        for stem in STEMS:
            length = np.ptp(self.nodes[stem].vertices, axis=0).max()
            self.assertTrue(8 < length < 40, f"{stem} {length:.0f} mm")

    def test_each_region_surrounds_its_own_airway(self):
        for s in SEGS:
            region, pts = self.nodes[f"region_{s}"], self.nodes[f"airway_{s}"].triangles_center
            self.assertTrue(region.is_watertight, s)
            carina_dist = np.linalg.norm(pts, axis=1)
            outer = pts[carina_dist > np.median(carina_dist)][::5]
            self.assertGreater(region.contains(outer).mean(), 0.8, s)


if __name__ == "__main__":
    unittest.main()
