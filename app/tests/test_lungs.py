"""Checks the 3D lungs built around the simulated bronchial tree."""
import unittest
from pathlib import Path

import numpy as np
import trimesh
from scipy.spatial import cKDTree

DATA = Path(__file__).resolve().parents[1] / "public/data"
SEGS = [f"RB{i}" for i in range(1, 11)] + ["LB1_2", "LB3", "LB4", "LB5", "LB6", "LB7_8", "LB9", "LB10"]
X, Y, Z = 0, 1, 2  # +X patient's left, +Y up, +Z front; mm from the carina


def load(name):
    scene = trimesh.load(DATA / name)
    return {n: scene.geometry[scene.graph[n][1]] for n in scene.graph.nodes_geometry}


class LungsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lungs, cls.tree = load("lungs.glb"), load("model.glb")

    def at(self, s):
        return self.lungs[f"region_{s}"].triangles_center.mean(0)

    def test_parts_and_size(self):
        self.assertEqual(set(self.lungs), {f"region_{s}" for s in SEGS})
        self.assertLess((DATA / "lungs.glb").stat().st_size, 6_000_000)

    def test_surfaces_are_closed_and_face_outwards(self):
        for s in SEGS:
            m = self.lungs[f"region_{s}"]
            self.assertTrue(m.is_watertight, s)
            self.assertGreater(m.volume, 0, f"{s} is inside out")
            shade = np.einsum("ij,ij->i", m.face_normals, m.vertex_normals[m.faces].mean(1))
            self.assertGreater((shade > 0).mean(), 0.97, f"{s} is lit from the inside")

    def test_every_branch_of_the_simulated_tree_lies_in_its_own_segment(self):
        for s in SEGS:
            pts = self.tree[f"airway_{s}"].triangles_center
            d = np.linalg.norm(pts, axis=1)
            outer = pts[d > np.median(d)][::4]
            self.assertGreater(self.lungs[f"region_{s}"].contains(outer).mean(), 0.97, s)

    def test_size_and_arrangement(self):
        litres = {side: sum(self.lungs[f"region_{s}"].volume for s in SEGS if s[0] == side) / 1e6 for side in "RL"}
        self.assertTrue(1.5 < litres["L"] < litres["R"] < 4, litres)
        self.assertTrue(all((self.at(s)[X] < 0) == (s[0] == "R") for s in SEGS))
        for above, below in (("RB1", "RB3"), ("RB3", "RB5"), ("RB6", "RB10"), ("LB1_2", "LB3"), ("LB4", "LB5"), ("LB6", "LB10")):
            self.assertGreater(self.at(above)[Y], self.at(below)[Y], (above, below))
        for front, back in (("RB3", "RB2"), ("RB5", "RB10"), ("RB8", "RB10"), ("LB3", "LB1_2"), ("LB5", "LB10"), ("LB7_8", "LB10")):
            self.assertGreater(self.at(front)[Z], self.at(back)[Z], (front, back))
        for outer, inner in (("RB4", "RB5"), ("RB9", "RB7"), ("LB9", "LB10")):
            self.assertGreater(abs(self.at(outer)[X]), abs(self.at(inner)[X]), (outer, inner))


    def seen(self, direction, side):
        """What is seen of one lung from outside: {segment: (share, mean position)}. direction: +1/-1 along an axis."""
        axis, sign = direction
        m = trimesh.util.concatenate([self.lungs[f"region_{s}"] for s in SEGS if s[0] == side])
        owner = np.concatenate([np.full(len(self.lungs[f"region_{s}"].faces), i) for i, s in enumerate(SEGS) if s[0] == side])
        u, v = [a for a in (X, Y, Z) if a != axis]
        lo, hi = m.bounds
        g = np.stack(np.meshgrid(np.arange(lo[u], hi[u], 7), np.arange(lo[v], hi[v], 7)), -1).reshape(-1, 2)
        start, ray = np.zeros((len(g), 3)), np.zeros((len(g), 3))
        start[:, u], start[:, v], start[:, axis], ray[:, axis] = g[:, 0], g[:, 1], (hi if sign > 0 else lo)[axis] + sign * 50, -sign
        p, _, f = m.ray.intersects_location(start, ray, multiple_hits=False)
        who = owner[f]
        return {SEGS[i]: ((who == i).mean(), p[who == i].mean(0)) for i in np.unique(who)}

    # The arrangement in anatomical atlases (checked against Netter's plates of the bronchopulmonary segments)
    # For each view: segments that must be seen, and the most that any other segment may show.
    ATLAS = {
        ("front", "R"): ((Z, 1), "1 3 4 5 8", 0.12), ("front", "L"): ((Z, 1), "1_2 3 4 5 7_8", 0.16),
        ("back", "R"): ((Z, -1), "1 2 6 9 10", 0.08), ("back", "L"): ((Z, -1), "1_2 6 9 10", 0.08),
        ("outer side", "R"): ((X, -1), "1 2 3 4 5 6 8 9", 0.12), ("outer side", "L"): ((X, 1), "1_2 3 4 5 6 7_8 9", 0.12),
        ("inner side", "R"): ((X, 1), "1 2 3 5 6 7 10", 0.07), ("inner side", "L"): ((X, -1), "1_2 3 4 5 6 7_8 10", 0.07),
    }

    def test_every_segment_is_where_the_atlas_shows_it(self):
        wrong = []
        for (view, side), (direction, names, most) in self.ATLAS.items():
            share = {s: v[0] for s, v in self.seen(direction, side).items()}
            listed = [f"{side}B{n}" for n in names.split()]
            wrong += [f"{view}: {s} hardly seen ({share.get(s, 0):.0%})" for s in listed if share.get(s, 0) < 0.04]
            wrong += [f"{view}: {s} should not be seen much ({v:.0%})" for s, v in share.items() if s not in listed and v > most]
        self.assertEqual(wrong, [])

    def test_right_s8_reaches_the_base_in_front_of_s9(self):
        r = self.seen((X, -1), "R")
        self.assertGreater(r["RB8"][0], 1.3 * r["RB9"][0])
        low = {s: np.percentile(self.lungs[f"region_{s}"].vertices[:, Y], 2) for s in ("RB8", "RB9")}
        self.assertLess(low["RB8"] - low["RB9"], 15, low)

    def test_left_s4_lies_between_s3_and_s5_in_front(self):
        f = self.seen((Z, 1), "L")
        self.assertGreater(f["LB3"][1][Y], f["LB4"][1][Y] + 15)
        self.assertGreater(f["LB4"][1][Y], f["LB5"][1][Y] + 10)
        self.assertGreater(np.percentile(self.lungs["region_LB3"].vertices[:, Y], 3), -66, "S3 does not run down beside S5")
        p = self.lungs["region_LB4"].triangles_center
        p = p[p[:, Z] > 35]
        inner = np.abs(p[:, X]).argmin()
        self.assertLess(np.abs(p[inner, X]) - self.inner_edge("L", p[inner, Y], True), 10, "S4 reaches the inner border in front")

    def fissure(self, upper, lower):
        """Points where the surfaces of two groups of segments face each other."""
        a, b = (np.vstack([self.lungs[f"region_{s}"].triangles_center for s in g]) for g in (upper, lower))
        return a[cKDTree(b).query(a)[0] < 5]

    def test_horizontal_fissure_is_nearly_flat_at_the_fourth_cartilage(self):
        # CT patients 7 and 4: slope 13 and 9 degrees, 90% within 5 mm of a plane, front height -61 and -54 mm
        p = self.fissure(("RB1", "RB2", "RB3"), ("RB4", "RB5"))
        c = p.mean(0)
        normal = np.linalg.svd(p - c, full_matrices=False)[2][2]
        self.assertLess(np.degrees(np.arccos(abs(normal[Y]))), 17)
        self.assertLess(np.percentile(np.abs((p - c) @ normal), 90), 8)
        front = p[p[:, Z] > np.percentile(p[:, Z], 90)][:, Y].mean()
        self.assertTrue(-66 < front < -46, front)

    def test_rs5_not_rs3_forms_the_right_border_beside_the_heart(self):
        level = self.fissure(("RB1", "RB2", "RB3"), ("RB4", "RB5"))[:, Y]
        s3 = np.percentile(self.lungs["region_RB3"].vertices[:, Y], 3)
        self.assertGreater(s3, level.mean() - 10, "RS3 runs down past the horizontal fissure")
        owner = []
        for y in np.arange(level.min() - 4, -92, -4):
            edge = {}
            for s in SEGS[:10]:
                q = self.lungs[f"region_{s}"].triangles_center
                q = q[(np.abs(q[:, Y] - y) < 4) & (q[:, Z] > 45)]
                if len(q):
                    edge[s] = np.abs(q[:, X]).min()
            owner.append(min(edge, key=edge.get))
        self.assertGreater(len(owner), 4)
        self.assertGreater(owner.count("RB5") / len(owner), 0.8, owner)

    def test_lobe_sizes(self):
        # supine CT of 32 volunteers: middle lobe 6.6-13.8%, right lower lobe 22.3-34.0% of both lungs (PMC7490509, table 3)
        ml = {s: self.lungs[f"region_{s}"].volume for s in SEGS}
        share = lambda *g: 100 * sum(ml[s] for s in g) / sum(ml.values())
        self.assertTrue(6.6 <= share("RB4", "RB5") <= 13.8, share("RB4", "RB5"))
        self.assertGreaterEqual(share("RB6", "RB7", "RB8", "RB9", "RB10"), 22.3)

    def inner_edge(self, side, y, front):
        """Distance from the midline to one lung at height y, in front (or behind) of the middle of the heart."""
        v = np.vstack([self.lungs[f"region_{s}"].triangles_center for s in SEGS if s[0] == side])
        v = v[(np.abs(v[:, Y] - y) < 5) & ((v[:, Z] > 45) == front)]
        return np.abs(v[:, X]).min()

    def test_the_left_lung_leaves_a_notch_for_the_heart(self):
        # about 3.5 cm to the side at the 4th costal cartilage, curving back by the 6th (Elsevier, left lung)
        above, notch = self.inner_edge("L", 15, True), max(self.inner_edge("L", y, True) for y in range(-85, -35, 10))
        self.assertLess(above, 22)
        self.assertTrue(30 < notch < 60, notch)
        self.assertLess(max(self.inner_edge("R", y, True) for y in range(-75, -35, 10)), 30, "the right lung has no such notch")

    def test_the_lingula_does_not_reach_in_behind_the_heart(self):
        for s in ("LB4", "LB5"):
            p = self.lungs[f"region_{s}"].triangles_center
            behind = p[(p[:, X] < 36) & (p[:, Z] < 35) & (p[:, Y] < -35)]
            self.assertLess(len(behind) / len(p), 0.02, s)

    def hollow(self, side):
        """Depth of the heart's hollow in the inner side: how far the surface lies behind its own rim."""
        sign = 1 if side == "R" else -1
        m = trimesh.util.concatenate([self.lungs[f"region_{s}"] for s in SEGS if s[0] == side])
        z, y = np.meshgrid(np.arange(-70, 100, 5), np.arange(-95, -25, 5))
        o = np.column_stack([np.full(z.size, 0.0), y.ravel(), z.ravel()])
        p, i, _ = m.ray.intersects_location(o, np.tile([-sign, 0, 0.0], (len(o), 1)), multiple_hits=False)
        x = np.abs(p[:, 0])
        return np.percentile(x, 90) - np.percentile(x, 10)

    def test_the_heart_leaves_a_hollow_in_both_lungs_deeper_on_the_left(self):
        left, right = self.hollow("L"), self.hollow("R")
        self.assertGreater(left, 40)
        self.assertGreater(right, 12)
        self.assertGreater(left, right + 8)

    def test_seen_from_the_side(self):
        r, l = self.seen((X, -1), "R"), self.seen((X, 1), "L")
        for s in ("RB2", "RB3", "RB4", "RB6", "RB8", "RB9"):
            self.assertGreater(r[s][0], 0.06, s)
        for s in ("LB1_2", "LB3", "LB4", "LB5", "LB6", "LB7_8", "LB9"):
            self.assertGreater(l[s][0], 0.05, s)
        self.assertGreater(r["RB8"][1][Z], r["RB9"][1][Z] + 15, "RS8 lies in front of RS9")
        self.assertLess(abs(r["RB8"][1][Y] - r["RB9"][1][Y]), 30, "RS8 and RS9 lie side by side, both reaching the base")
        self.assertGreater(l["LB7_8"][1][Z], l["LB9"][1][Z] + 15)

    def test_seen_from_behind(self):
        for side in "RL":
            b = self.seen((Z, -1), side)
            s6, s9, s10 = (b[f"{side}B{n}"] for n in (6, 9, 10))
            self.assertTrue(min(s6[0], s10[0]) > 0.15 and s9[0] > 0.06, (side, s6[0], s9[0], s10[0]))
            self.assertGreater(s6[1][Y], s10[1][Y] + 30, "S6 lies above S10")
            self.assertGreater(abs(s9[1][X]), abs(s10[1][X]) + 20, "S9 lies outside S10")

    def test_seen_from_the_front(self):
        r, l = self.seen((Z, 1), "R"), self.seen((Z, 1), "L")
        for s in ("RB1", "RB3", "RB4", "RB5"):
            self.assertGreater(r[s][0], 0.05, s)
        self.assertGreater(abs(r["RB4"][1][X]), abs(r["RB5"][1][X]) + 20, "RS4 lies outside RS5")
        self.assertGreater(min(l["LB4"][0], l["LB5"][0]), 0.06)
        self.assertGreater(l["LB4"][1][Y], l["LB5"][1][Y] + 10, "LS4 lies above LS5")

    def test_seen_from_the_middle(self):
        r, l = self.seen((X, 1), "R"), self.seen((X, -1), "L")
        self.assertGreater(r["RB7"][0], 0.05, "RS7 forms part of the inner side")
        self.assertGreater(r["RB7"][1][Z], r["RB10"][1][Z] + 15, "RS7 lies in front of RS10")
        self.assertGreater(l["LB10"][0], 0.08)

    def test_all_basal_segments_form_the_base(self):
        for side, names in (("R", ("RB7", "RB8", "RB9", "RB10")), ("L", ("LB7_8", "LB9", "LB10"))):
            base = self.seen((Y, -1), side)
            for s in names:
                self.assertGreater(base[s][0], 0.06, s)
            self.assertLess(base.get(f"{side}B6", (0,))[0], 0.05)

    def test_the_base_is_even(self):
        for side in "RL":
            lowest = {s: np.percentile(self.lungs[f"region_{s}"].vertices[:, Y], 2) for s in SEGS if s[0] == side and s[2:] in ("8", "7_8", "9", "10")}
            self.assertLess(max(lowest.values()) - min(lowest.values()), 32, lowest)


if __name__ == "__main__":
    unittest.main()
