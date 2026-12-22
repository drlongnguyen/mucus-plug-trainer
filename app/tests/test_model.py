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
        want = {f"airway_{s}" for s in SEGS} | {"trunk_trachea", "trunk_right", "trunk_left"} | set(STEMS)
        self.assertEqual(set(self.nodes), want)
        for n, m in self.nodes.items():
            self.assertGreater(len(m.faces), 50, n)

    def test_file_is_small_enough_to_open_quickly(self):
        self.assertLess(GLB.stat().st_size, 6_000_000)

    def test_right_and_left_are_not_swapped(self):
        for s in SEGS:
            self.assertEqual(self.c(s, X) < 0, s.startswith("R"), s)

    def test_right_lung_anatomy(self):
        self.assertEqual(max((s for s in SEGS if s[0] == "R"), key=lambda s: self.c(s, Y)), "RB1")
        self.assertLess(self.c("RB2", Z), self.c("RB3", Z), "RB2 is behind RB3")
        self.assertLess(self.c("RB4", X), self.c("RB5", X), "RB4 is lateral to RB5")
        self.assertLess(self.c("RB6", Z), self.c("RB8", Z), "RB6 is behind RB8")
        self.assertLess(self.c("RB10", Z), self.c("RB8", Z), "RB10 is behind RB8")
        self.assertLess(self.c("RB9", X), self.c("RB7", X), "RB9 is lateral to RB7")

    def test_rb7_runs_down_and_not_into_the_heart(self):
        """From its origin to the middle of its branches, compared with CT patients 7 and 4. The source is 47 and 28 degrees off."""
        points = self.nodes["airway_RB7"].sample(6000)
        gap = np.abs(trimesh.proximity.closest_point(self.nodes["trunk_right"], points)[1])
        way = points.mean(0) - points[np.argsort(gap)[:40]].mean(0)
        for ct in ((-0.24, -0.93, 0.28), (0.07, -0.92, 0.39)):
            angle = np.degrees(np.arccos(way @ np.array(ct) / np.linalg.norm(way) / np.linalg.norm(ct)))
            self.assertLess(angle, 15, ct)
        self.assertLess(points[:, X].max(), -20, "RB7 stays clear of the midline")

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

    def test_last_branch_starts_right_after_its_sibling_leaves(self):
        # beyond the last sibling, a trunk supplies one segment only, so it belongs to that segment
        for seg, sibling, trunk in (("LB1_2", "LB3", "trunk_left"), ("RB10", "RB9", "trunk_right"), ("RB1", "RB2", "trunk_right")):
            wall = self.nodes[trunk].sample(15000)
            sib, own = (self.nodes[f"airway_{s}"].sample(8000) for s in (sibling, seg))
            takeoff = sib[np.abs(trimesh.proximity.closest_point(self.nodes[trunk], sib)[1]) < 0.8].mean(0)
            near = np.linalg.norm(own - takeoff, axis=1).min()
            self.assertLess(near, 8, f"{seg} starts {near:.0f} mm from where {sibling} leaves")
            up = np.sign(self.c(seg, Y) - takeoff[Y])
            beyond = wall[(np.linalg.norm(wall - takeoff, axis=1) < 25) & (up * (wall[:, Y] - takeoff[Y]) > 7)]
            beyond = beyond[np.abs(beyond[:, X] - takeoff[X]) < 12]
            self.assertLess(len(beyond), 15, f"{trunk} still continues past {sibling}")


if __name__ == "__main__":
    unittest.main()
