"""Checks the built 3D model, including that each bronchus lies where anatomy says it should."""
import unittest
from pathlib import Path

import numpy as np
import trimesh
from scipy.spatial import cKDTree

GLB = Path(__file__).resolve().parents[1] / "public/data/model.glb"
SEGS = [f"RB{i}" for i in range(1, 11)] + ["LB1_2", "LB3", "LB4", "LB5", "LB6", "LB7_8", "LB9", "LB10"]
# stems shared by two segments -> those segments
STEMS = {"trunk_middle_lobe": ("RB4", "RB5"), "trunk_lingula": ("LB4", "LB5"), "trunk_LB9_10": ("LB9", "LB10")}
# every large bronchus -> the segments that start directly from it
FROM = {"trunk_right_main": (), "trunk_right_upper": ("RB1", "RB2", "RB3"), "trunk_intermedius": (), "trunk_right_lower": ("RB6",),
        "trunk_right_basal": ("RB7", "RB8", "RB9", "RB10"), "trunk_left_main": (), "trunk_left_upper": (), "trunk_left_upper_division": ("LB1_2", "LB3"),
        "trunk_left_lower": ("LB6",), "trunk_left_basal": ("LB7_8",), **STEMS}
# where one large bronchus goes over into the next
JOINTS = [("trunk_right_main", "trunk_right_upper"), ("trunk_right_main", "trunk_intermedius"), ("trunk_intermedius", "trunk_right_lower"),
          ("trunk_right_lower", "trunk_right_basal"), ("trunk_left_main", "trunk_left_upper"), ("trunk_left_upper", "trunk_left_lower"),
          ("trunk_left_upper", "trunk_left_upper_division"), ("trunk_left_lower", "trunk_left_basal"), ("trunk_right_lower", "trunk_middle_lobe")]
X, Y, Z = 0, 1, 2  # +X patient's left, +Y up, +Z front


class ModelTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        scene = trimesh.load(GLB)
        cls.nodes = {n: scene.geometry[scene.graph[n][1]] for n in scene.graph.nodes_geometry}

    def c(self, seg, axis):
        return self.nodes[f"airway_{seg}"].triangles_center.mean(0)[axis]

    def test_has_every_named_part(self):
        want = {f"airway_{s}" for s in SEGS} | {"trunk_trachea"} | set(FROM)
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
        gap = np.abs(trimesh.proximity.closest_point(self.nodes["trunk_right_basal"], points)[1])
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
        trunks = {n: cKDTree(np.vstack([m.sample(60000), m.vertices])) for n, m in self.nodes.items() if n.startswith("trunk_")}
        for s in SEGS:
            pts = self.nodes[f"airway_{s}"].sample(6000)
            gap = {n: t.query(pts)[0].min() for n, t in trunks.items()}
            self.assertLess(min(gap.values()), 1.5, f"{s} starts from no trunk or stem")
            for stem, children in FROM.items():
                if s in children:
                    self.assertLess(gap[stem], min(gap.values()) + 0.3, f"{s} starts from {stem}")
        for stem in STEMS:
            length = np.ptp(self.nodes[stem].vertices, axis=0).max()
            self.assertTrue(8 < length < 40, f"{stem} {length:.0f} mm")

    def rim(self, n):
        m = self.nodes[n]
        return {tuple(p) for p in np.round(m.vertices[np.unique(m.edges_sorted[trimesh.grouping.group_rows(m.edges_sorted, require_count=1)])], 4)}

    def test_large_bronchi_are_as_long_as_on_ct(self):
        """From border to border. Main bronchi: 5% to 95% of 503 adults on CT (doi 10.1186/s13037-025-00450-2), left also of 2107 (doi 10.1371/journal.pone.0123177);
        intermediate bronchus: the same 2107. Others: the two open CT scans, wide limits, because the ends are a matter of convention. The right upper lobe bronchus is 16 and 17 mm long there.
        The left upper lobe bronchus is measured from the end of the main bronchus, so the width of its opening is part of the length."""
        border = {(a, b): np.mean([*(self.rim(a) & self.rim(b))], axis=0) for a, b in JOINTS}
        start = {b: p for (_, b), p in border.items()} | {"trunk_right_main": np.zeros(3), "trunk_left_main": np.zeros(3)}
        for n, to, low, high in (("right_main", "intermedius", 18, 33), ("left_main", "left_upper", 34, 62), ("intermedius", "right_lower", 16, 45), ("right_lower", "right_basal", 4, 16),
                                 ("left_upper", "left_upper_division", 8, 25), ("left_lower", "left_basal", 8, 20), ("right_upper", None, 9, 20), ("middle_lobe", None, 12, 32),
                                 ("left_upper_division", None, 8, 20), ("right_basal", None, 18, 36), ("left_basal", None, 18, 36)):
            way = (np.array([border[f"trunk_{n}", f"trunk_{to}"]]) if to else self.nodes[f"trunk_{n}"].vertices) - start[f"trunk_{n}"]
            length = np.percentile(np.linalg.norm(way, axis=1), 95)
            self.assertTrue(low < length < high, f"{n} {length:.0f} mm")

    def test_large_bronchi_lie_as_on_ct(self):
        at = {n[6:]: m.triangles_center.mean(0) for n, m in self.nodes.items() if n.startswith("trunk_")}
        self.assertGreater(at["right_upper"][Y], at["left_upper"][Y] + 8, "the right upper lobe bronchus lies higher than the left")
        self.assertGreater(at["left_upper_division"][Y], at["lingula"][Y], "the lingular bronchus is the lower of the two")
        self.assertGreater(at["middle_lobe"][Z], at["right_lower"][Z] + 8, "the middle lobe bronchus runs to the front")
        self.assertGreater(at["intermedius"][Y], at["right_lower"][Y])
        for side, sign in (("right", -1), ("left", 1)):
            self.assertGreater(sign * at[f"{side}_upper"][X], sign * at[f"{side}_main"][X], "an upper lobe bronchus lies further out than its main bronchus")

    def test_large_bronchi_fit_together_without_a_gap(self):
        """Neighbours share the same points along their border, and nothing of the surface got lost."""
        rim = {n: self.rim(n) for n in FROM}
        for a, b in JOINTS:
            self.assertGreater(len(rim[a] & rim[b]), 5, f"{a}, {b}")
        for n in FROM:  # what is open borders on a neighbour, except at the trachea and where a segment begins
            if n in ("trunk_right_lower", "trunk_left_lower", "trunk_intermedius"):
                self.assertFalse(rim[n] - set().union(*(rim[k] for k in FROM if k != n)), n)
        for a, b in JOINTS:  # smooth light across the border
            A, B = ({tuple(p): q for p, q in zip(np.round(self.nodes[n].vertices, 4), self.nodes[n].vertex_normals)} for n in (a, b))
            for p in rim[a] & rim[b]:
                self.assertGreater(A[p] @ B[p], 0.99, f"{a}, {b}")

    def test_central_bronchi_do_not_reach_into_a_lobar_bronchus(self):
        """A user saw it in the 3D view: the grey went over the border. No part of a central bronchus lies further from its centre line than its own wall
        (7 to 9 mm), and it ends at the first lobar opening."""
        right = [(-8.8, 2.3, 1.3), (-20.4, -14, -1.2), (-23.6, -22.2, -3), (-27.2, -29.9, -3.9)]
        for n, line, region in (("trunk_right_main", right, lambda v: v[:, Y] < 0), ("trunk_intermedius", right, lambda v: v[:, Y] < 0),
                                ("trunk_left_main", [(8, 0.2, 0.9), (15, -4.2, -1.2), (22, -13.2, -4.1), (30, -21.8, -6.7), (39.8, -28.6, -7)], lambda v: v[:, X] > 22)):
            v = self.nodes[n].vertices
            far = np.linalg.norm(v - trimesh.proximity.closest_point(trimesh.Trimesh(*self.ribbon(line)), v)[0], axis=1)[region(v)]
            self.assertLess(far.max(), 9.8, n)

    @staticmethod
    def ribbon(line):
        """A line as very thin triangles, to measure distances from it."""
        p = np.array(line, float)
        return np.vstack([p, p + 1e-3]), [t for i in range(len(p) - 1) for t in ((i, i + 1, i + len(p)), (i + 1, i + 1 + len(p), i + len(p)))]

    def test_segments_of_the_right_upper_lobe_begin_where_they_leave(self):
        """A user saw it in the 3D view: the lobar bronchus covered the first 8 to 10 mm of RB2 and RB3, and the root of RB1 was missing."""
        middle = np.array([-33.7, -7, 0.8])  # where the three centre lines meet
        lobar = self.nodes["trunk_right_upper"].sample(20000) - middle
        for s, way in (("RB2", (-0.8, 0.12, -0.6)), ("RB3", (-0.51, -0.12, 0.85))):
            self.assertLess((lobar @ np.array(way)).max(), 6, f"the lobar bronchus reaches into {s}")
        for s, axis in (("RB2", (-0.8, 0.12, -0.6)), ("RB3", (-0.51, -0.12, 0.85)), ("RB1", (0, 1, 0))):
            own = (self.nodes[f"airway_{s}"].vertices - middle) @ np.array(axis, float)
            self.assertLess(own.min(), 4.2, f"the root of {s} is missing")

    def test_no_scraps_of_a_segment_lie_on_another_bronchus(self):
        """Flat cuts used to leave thin slivers of RB1 on RB2 and on the main bronchus, and of LB1+2 beside LB3."""
        for s in SEGS:
            for part in self.nodes[f"airway_{s}"].split(only_watertight=False):
                if part.area < 12:
                    away = min(cKDTree(self.nodes[n].vertices).query(part.vertices)[0].min() for n in FROM)
                    self.assertGreater(away, 3, f"{s}: a scrap of {part.area:.1f} mm2 at {part.vertices.mean(0).round(0)}")

    def test_last_branch_starts_right_after_its_sibling_leaves(self):
        # beyond the last sibling, a trunk supplies one segment only, so it belongs to that segment
        for seg, sibling, trunk in (("LB1_2", "LB3", "trunk_left_upper_division"), ("RB10", "RB9", "trunk_right_basal"), ("RB1", "RB2", "trunk_right_upper")):
            wall = self.nodes[trunk].sample(15000)
            sib, own = (self.nodes[f"airway_{s}"].sample(8000) for s in (sibling, seg))
            takeoff = sib[np.abs(trimesh.proximity.closest_point(self.nodes[trunk], sib)[1]) < 0.8].mean(0)
            near = np.linalg.norm(own - takeoff, axis=1).min()
            self.assertLess(near, 7, f"{seg} starts {near:.0f} mm from where {sibling} leaves")
            up = np.sign(self.c(seg, Y) - takeoff[Y])
            beyond = wall[(np.linalg.norm(wall - takeoff, axis=1) < 25) & (up * (wall[:, Y] - takeoff[Y]) > 7)]
            beyond = beyond[np.abs(beyond[:, X] - takeoff[X]) < 12]
            self.assertLess(len(beyond), 15, f"{trunk} still continues past {sibling}")


if __name__ == "__main__":
    unittest.main()
