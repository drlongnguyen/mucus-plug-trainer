"""Checks the 3D lungs built from the tour CT."""
import unittest
from pathlib import Path

import numpy as np
import trimesh

GLB = Path(__file__).resolve().parents[1] / "public/data/lungs.glb"
SEGS = [f"RB{i}" for i in range(1, 11)] + ["LB1_2", "LB3", "LB4", "LB5", "LB6", "LB7_8", "LB9", "LB10"]
X, Y, Z = 0, 1, 2  # +X patient's left, +Y up, +Z front; mm from the carina


class LungsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        scene = trimesh.load(GLB)
        cls.nodes = {n: scene.geometry[scene.graph[n][1]] for n in scene.graph.nodes_geometry}

    def test_parts_and_size(self):
        self.assertEqual(set(self.nodes), {f"{k}_{s}" for k in ("airway", "region") for s in SEGS} | {"trunk"})
        self.assertLess(GLB.stat().st_size, 8_000_000)

    def test_each_segment_is_closed_and_holds_its_bronchus(self):
        for s in SEGS:
            region, tube = self.nodes[f"region_{s}"], self.nodes[f"airway_{s}"]
            self.assertTrue(region.is_watertight, s)
            self.assertGreater(region.volume, 0, f"{s} is inside out")
            shade = np.einsum("ij,ij->i", region.face_normals, region.vertex_normals[region.faces].mean(1))
            self.assertGreater((shade > 0).mean(), 0.97, f"{s} is lit from the inside")
            pts = tube.triangles_center[::5]
            far = np.linalg.norm(pts - region.triangles_center.mean(0), axis=1)
            self.assertGreater(region.contains(pts[far < np.median(far)]).mean(), 0.8, s)

    def test_whole_lungs_have_a_normal_size_and_place(self):
        litres = {side: sum(abs(self.nodes[f"region_{s}"].volume) for s in SEGS if s[0] == side) / 1e6 for side in "RL"}
        self.assertTrue(1.5 < litres["L"] < litres["R"] * 1.05 < 4, litres)
        c = {s: self.nodes[f"region_{s}"].triangles_center.mean(0) for s in SEGS}
        self.assertTrue(all((c[s][X] < 0) == (s[0] == "R") for s in SEGS))
        self.assertGreater(c["RB3"][Z], c["RB2"][Z])
        self.assertGreater(c["RB5"][Z], c["RB10"][Z])
        self.assertGreater(c["LB5"][Z], c["LB10"][Z])
        self.assertGreater(c["LB1_2"][Y], c["LB9"][Y])


if __name__ == "__main__":
    unittest.main()
