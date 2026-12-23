"""Checks the 3D lungs built around the simulated bronchial tree."""
import unittest
from pathlib import Path

import numpy as np
import trimesh
from tubes import whole
from scipy import ndimage
from scipy.spatial import ConvexHull, cKDTree

DATA = Path(__file__).resolve().parents[1] / "public/data"
LOBES = [["RB1", "RB2", "RB3"], ["RB4", "RB5"], ["RB6", "RB7", "RB8", "RB9", "RB10"], ["LB1_2", "LB3", "LB4", "LB5"], ["LB6", "LB7_8", "LB9", "LB10"]]
SEGS = [f"RB{i}" for i in range(1, 11)] + ["LB1_2", "LB3", "LB4", "LB5", "LB6", "LB7_8", "LB9", "LB10"]
X, Y, Z = 0, 1, 2  # +X patient's left, +Y up, +Z front; mm from the carina


def load(name):
    scene = trimesh.load(DATA / name)
    meshes = {n: scene.geometry[scene.graph[n][1]] for n in scene.graph.nodes_geometry}
    for m in meshes.values():  # corners are stored once per face group, so that edges look crisp: join them again
        m.merge_vertices(merge_norm=True, merge_tex=True)
    return meshes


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
            lung = self.lungs[f"region_{s}"]
            inside = lung.contains(outer)
            self.assertGreater(inside.mean(), 0.95, s)
            near = np.abs(trimesh.proximity.closest_point(lung, outer[~inside])[1]) < 1 if (~inside).any() else np.array([])  # mm: finer than the cubes of the build
            self.assertGreater((inside.sum() + near.sum()) / len(outer), 0.98, s)

    def test_size_and_arrangement(self):
        litres = {side: sum(self.lungs[f"region_{s}"].volume for s in SEGS if s[0] == side) / 1e6 for side in "RL"}
        self.assertTrue(1.3 < litres["L"] < litres["R"] < 2.4, litres)  # quiet breathing, as large as ribs, diaphragm and heart of the body allow
        self.assertTrue(all((self.at(s)[X] < 0) == (s[0] == "R") for s in SEGS))
        for above, below in (("RB1", "RB3"), ("RB3", "RB5"), ("RB6", "RB10"), ("LB1_2", "LB3"), ("LB4", "LB5"), ("LB6", "LB10")):
            self.assertGreater(self.at(above)[Y], self.at(below)[Y], (above, below))
        for front, back in (("RB3", "RB2"), ("RB5", "RB10"), ("RB8", "RB10"), ("LB3", "LB1_2"), ("LB5", "LB10"), ("LB7_8", "LB10")):
            self.assertGreater(self.at(front)[Z], self.at(back)[Z], (front, back))
        for outer, inner in (("RB4", "RB5"), ("RB9", "RB7"), ("LB9", "LB10")):
            self.assertGreater(abs(self.at(outer)[X]), abs(self.at(inner)[X]), (outer, inner))


    def outline(self, side, along, out, sign, front=None):
        """Furthest point in one direction, for every 2 mm along an axis: the outline of a lung as the eye sees it."""
        p = np.vstack([np.asarray(trimesh.sample.sample_surface(m, 40000, seed=0)[0]) for n, m in self.lungs.items() if n[7] == side])
        p = p if front is None else p[p[:, Z] > front]
        k = np.floor(p[:, along] / 2).astype(int)
        places = np.arange(k.min() + 6, k.max() - 5)  # not the very ends
        return places * 2.0, np.array([(p[k == i, out] * sign).max() for i in places])

    def test_the_front_edges_have_no_fingers(self):
        """mm that an edge runs back and forth beyond one swing out and back (left: the cardiac notch).
        An earlier version, cut by rules, had 24 on the right and 62 on the left, and 19 on the front outline from the side."""
        def back_and_forth(v):
            v = ndimage.gaussian_filter1d(v, 1.5, mode="nearest")
            far = np.abs(v - v[0]).argmax()
            return np.abs(np.diff(v)).sum() - abs(v[far] - v[0]) - abs(v[-1] - v[far])
        for side, sign in (("R", 1), ("L", -1)):
            self.assertLess(back_and_forth(self.outline(side, Y, X, sign, front=35)[1]), 10, f"{side}, seen from in front")
            self.assertLess(back_and_forth(self.outline(side, Y, Z, 1)[1]), 5, f"{side}, seen from the side")

    def test_the_lower_border_has_no_hollow(self):
        """Seen from the side: how far the lower border lies above a straight line between its own lowest points.
        An earlier version had a hollow of 32 mm under the right S4, the first published one 18 mm."""
        for side in "RL":
            z, low = self.outline(side, Z, Y, -1)
            corners = ConvexHull(np.column_stack([z, low])).vertices
            line = np.interp(z, [z[0], z[-1]], [low[0], low[-1]])
            corners = np.sort(corners[low[corners] >= line[corners] - 1e-6])
            self.assertLess((np.interp(z, z[corners], low[corners]) - low).max(), 10, side)

    def test_no_segment_has_a_hole(self):
        """Every segment is one closed body without a tunnel. An earlier version had one in RS10, through which the stem of RS8 ran."""
        for s in SEGS:
            m = trimesh.Trimesh(self.lungs[f"region_{s}"].vertices, self.lungs[f"region_{s}"].faces, process=True)
            m.merge_vertices(merge_norm=True, merge_tex=True)
            self.assertEqual(m.euler_number, 2, s)

    def test_no_part_of_a_segment_sticks_out_like_a_branch(self):
        """A segment is a wedge with its tip at the hilum. What a ball of 7 mm radius cannot reach must be a wide edge, not a finger.
        An earlier version had fingers of 23 mm on RS7, 29 mm on LS5 and 15 mm on RS10."""
        fingers = {}
        for s in SEGS:
            m = self.lungs[f"region_{s}"]
            low = m.bounds[0] - 12
            size = np.ceil(m.bounds[1] + 12 - low).astype(int)
            grid = np.stack(np.meshgrid(*[low[i] + np.arange(size[i]) for i in range(3)], indexing="ij"), -1).reshape(-1, 3)
            inside = m.contains(grid).reshape(size)
            body = ndimage.distance_transform_edt(ndimage.distance_transform_edt(inside) <= 7) <= 7
            lab, n = ndimage.label(body)
            body = lab == 1 + np.argmax(np.bincount(lab.ravel())[1:])
            away = ndimage.distance_transform_edt(~body)
            lab, n = ndimage.label(inside & (away > 4), np.ones((3, 3, 3)))
            for k in range(1, n + 1):
                part = np.argwhere(lab == k)
                reach = away[tuple(part.T)]
                middle = part[(reach > 6) & (reach < 10)]
                if reach.max() > 12 and len(middle) > 5:
                    width = 4 * np.sqrt(np.linalg.eigvalsh(np.cov(middle.T))[-1])
                    if width < 20 and reach.max() > 0.6 * width:
                        fingers[s] = f"{reach.max():.0f} mm long, {width:.0f} mm wide"
        self.assertEqual(fingers, {})

    def test_no_border_between_segments_is_frayed(self):
        """Each border as the eye sees it, from four sides: mm that it strays from a smooth curve within 10 mm. The dots of the
        picture are 0.4 mm. An earlier version had 0.9 mm between LS3 and LS4 and 3 mm between RS7 and RS10."""
        step, frayed = 0.4, {}
        for (view, side), (direction, _, _) in self.ATLAS.items():
            who, _ = self.picture(direction, side, step)
            points = {}
            for a, b, down, right in ((who[:-1], who[1:], 0.5, 0), (who[:, :-1], who[:, 1:], 0, 0.5)):
                for y, x in np.argwhere((a != b) & (a >= 0) & (b >= 0)):
                    points.setdefault(tuple(sorted((SEGS[a[y, x]], SEGS[b[y, x]]))), []).append(((x + right) * step, (y + down) * step))
            for pair, p in points.items():
                p, strays = np.array(p), []
                tree = cKDTree(p)
                for c in p[::max(1, len(p) // 120)]:
                    near = p[tree.query_ball_point(c, 5)]
                    if len(near) < 8:
                        continue
                    along, across = ((near - near.mean(0)) @ np.linalg.svd(near - near.mean(0), full_matrices=False)[2].T).T
                    if np.ptp(along) > 7:
                        curve = np.column_stack([along ** 3, along ** 2, along, np.ones_like(along)])
                        strays.append(np.percentile(np.abs(across - curve @ np.linalg.lstsq(curve, across, rcond=None)[0]), 95))
                if len(strays) > 8:
                    frayed[(view, *pair)] = round(float(np.percentile(strays, 90)), 2)
        self.assertGreater(len(frayed), 30)
        self.assertEqual({k: v for k, v in frayed.items() if v > 0.5}, {})

    def picture(self, direction, side, step):
        """One lung seen from outside, on a grid of `step` mm: number of the segment (-1 beside the lung) and position."""
        axis, sign = direction
        m = trimesh.util.concatenate([self.lungs[f"region_{s}"] for s in SEGS if s[0] == side])
        owner = np.concatenate([np.full(len(self.lungs[f"region_{s}"].faces), i) for i, s in enumerate(SEGS) if s[0] == side])
        u, v = [a for a in (X, Y, Z) if a != axis]
        lo, hi = m.bounds
        g = np.stack(np.meshgrid(np.arange(lo[u], hi[u], step), np.arange(lo[v], hi[v], step)), -1)
        size, g = g.shape[:2], g.reshape(-1, 2)
        start, ray = np.zeros((len(g), 3)), np.zeros((len(g), 3))
        start[:, u], start[:, v], start[:, axis], ray[:, axis] = g[:, 0], g[:, 1], (hi if sign > 0 else lo)[axis] + sign * 50, -sign
        p, r, f = m.ray.intersects_location(start, ray, multiple_hits=False)
        who, where = np.full(len(g), -1), np.zeros((len(g), 3))
        who[r], where[r] = owner[f], p
        return who.reshape(size), where.reshape(*size, 3)

    def seen(self, direction, side):
        """What is seen of one lung from outside: {segment: (share, mean position)}. direction: +1/-1 along an axis."""
        who, p = self.picture(direction, side, 7)
        return {SEGS[i]: ((who == i).sum() / (who >= 0).sum(), p[who == i].mean(0)) for i in np.unique(who[who >= 0])}

    # The arrangement in anatomical atlases (checked against Netter's plates of the bronchopulmonary segments)
    # For each view: segments that must be seen, and the most that any other segment may show.
    ATLAS = {
        ("front", "R"): ((Z, 1), "1 3 4 5 8", 0.12), ("front", "L"): ((Z, 1), "1_2 3 4 5 7_8", 0.16),
        ("back", "R"): ((Z, -1), "1 2 6 9 10", 0.08), ("back", "L"): ((Z, -1), "1_2 6 9 10", 0.08),
        ("outer side", "R"): ((X, -1), "1 2 3 4 5 6 8 9", 0.12), ("outer side", "L"): ((X, 1), "1_2 3 4 5 6 7_8 9", 0.12),
        ("inner side", "R"): ((X, 1), "1 2 3 5 6 7 10", 0.07), ("inner side", "L"): ((X, -1), "1_2 3 4 5 6 7_8 10", 0.07),
    }

    LEAST = {("front", "RB8"): 0.008}  # CT patients 7 and 4: 2.9 and 4.0%; less here, RS4 covers it; elsewhere 4%

    def test_every_segment_is_where_the_atlas_shows_it(self):
        wrong = []
        for (view, side), (direction, names, most) in self.ATLAS.items():
            share = {s: v[0] for s, v in self.seen(direction, side).items()}
            listed = [f"{side}B{n}" for n in names.split()]
            wrong += [f"{view}: {s} hardly seen ({share.get(s, 0):.0%})" for s in listed if share.get(s, 0) < self.LEAST.get((view, s), 0.04)]
            wrong += [f"{view}: {s} should not be seen much ({v:.0%})" for s, v in share.items() if s not in listed and v > most]
        self.assertEqual(wrong, [])

    def test_right_s8_reaches_the_base_in_front_of_s9(self):
        r = self.seen((X, -1), "R")
        self.assertTrue(1.1 < r["RB8"][0] / r["RB9"][0] < 1.8, r["RB8"][0] / r["RB9"][0])  # CT patients 7 and 4: 1.27 and 1.22, in deep breath
        low = {s: np.percentile(self.lungs[f"region_{s}"].vertices[:, Y], 2) for s in ("RB8", "RB9")}
        self.assertLess(low["RB8"] - low["RB9"], 20, low)  # CT patients 7 and 4: 9 and 15 mm; this model is 1.2 times as tall there

    def test_left_s7_8_takes_the_front_of_the_outer_base(self):
        l = self.seen((X, 1), "L")
        self.assertGreater(l["LB7_8"][0], 0.7 * l["LB9"][0])

    def test_left_s4_lies_between_s3_and_s5_in_front(self):
        f = self.seen((Z, 1), "L")
        self.assertGreater(f["LB3"][1][Y], f["LB4"][1][Y] + 15)
        self.assertGreater(f["LB4"][1][Y], f["LB5"][1][Y] + 10)
        y = np.concatenate([self.lungs[f"region_{s}"].vertices[:, Y] for s in SEGS if s[0] == "L"])
        low = (y.max() - np.percentile(self.lungs["region_LB3"].vertices[:, Y], 3)) / np.ptp(y)
        self.assertLess(low, 0.60, "S3 ends about half way down")  # CT patients 7 and 4: 0.49 and 0.50 of the height
        p = self.lungs["region_LB4"].triangles_center
        p = p[p[:, Z] > 35]
        inner = np.abs(p[:, X]).argmin()
        self.assertLess(np.abs(p[inner, X]) - self.inner_edge("L", p[inner, Y], True), 22, "S4 reaches the inner border in front")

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
        self.assertTrue(-77 < front < -46, front)  # the 4th cartilage of this body lies at -64 mm  # below the hilum this model is about 1.2 times as tall as the patients

    def test_left_oblique_fissure_is_nearly_flat(self):
        # CT patients 7 and 4: slope 56 and 50 degrees, 90% within 6 to 7 mm of a plane
        p = self.fissure(("LB1_2", "LB3", "LB4", "LB5"), ("LB6", "LB7_8", "LB9", "LB10"))
        c = p.mean(0)
        normal = np.linalg.svd(p - c, full_matrices=False)[2][2]
        self.assertTrue(40 < np.degrees(np.arccos(abs(normal[Y]))) < 62)
        self.assertLess(np.percentile(np.abs((p - c) @ normal), 90), 11)  # a little more than on CT, to keep every bronchus in its lobe

    def test_rs5_not_rs3_forms_the_right_border_beside_the_heart(self):
        level = self.fissure(("RB1", "RB2", "RB3"), ("RB4", "RB5"))[:, Y]
        s3 = np.percentile(self.lungs["region_RB3"].vertices[:, Y], 3)
        self.assertGreater(s3, level.mean() - 25, "RS3 runs down past the horizontal fissure")  # the fissure itself falls forwards, in Netter by a tenth of the height
        owner = []
        for y in np.arange(level.min() - 4, -92, -3):
            edge = {}
            for s in SEGS[:10]:
                q = self.lungs[f"region_{s}"].triangles_center
                q = q[(np.abs(q[:, Y] - y) < 4) & (q[:, Z] > 45)]
                if len(q):
                    edge[s] = np.abs(q[:, X]).min()
            owner.append(min(edge, key=edge.get))
        self.assertGreater(len(owner), 2)
        self.assertGreater(owner.count("RB5") / len(owner), 0.8, owner)

    # Median % of both lungs in 253 people with normal CT (Kumeda 2026, doi 10.1016/j.xjon.2026.101580, figure 2E),
    # and the middle half of people, read by eye from figure 2D
    NORMAL = {"RB1": (6.1, 5.0, 7.0), "RB2": (5.9, 5.0, 6.9), "RB3": (8.1, 6.8, 9.4), "RB4": (4.4, 3.6, 5.1), "RB5": (4.7, 3.8, 5.7),
              "RB6": (6.0, 5.2, 7.0), "RB7": (2.3, 1.8, 2.6), "RB8": (5.6, 4.7, 6.4), "RB9": (4.2, 3.4, 5.2), "RB10": (6.0, 4.9, 7.0),
              "LB1_2": (8.4, 7.6, 9.7), "LB3": (8.2, 7.2, 9.5), "LB4": (4.3, 3.4, 5.2), "LB5": (3.2, 2.4, 4.0),
              "LB6": (5.0, 4.2, 5.8), "LB7_8": (5.7, 4.8, 6.9), "LB9": (4.2, 3.3, 5.3), "LB10": (5.7, 4.6, 6.9)}

    def test_segment_volumes_are_those_of_normal_lungs(self):
        total = sum(self.lungs[f"region_{s}"].volume for s in SEGS)
        share = {s: 100 * self.lungs[f"region_{s}"].volume / total for s in SEGS}
        reading = 0.6  # the values are read from a figure (0.3), and the bronchi of this body leave the middle lobe a little large
        off = {s: (round(share[s], 1), self.NORMAL[s]) for s in SEGS if not self.NORMAL[s][1] - reading <= share[s] <= self.NORMAL[s][2] + reading}
        self.assertEqual(off, {})
        self.assertLess(np.mean([abs(share[s] - self.NORMAL[s][0]) for s in SEGS]), 0.6)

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
        self.assertTrue(30 < notch < 66, notch)  # the heart of this body is broad in front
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

    def weaving(self):
        """How far the visible borders inside the lobes weave: mm from an even curve through 25 mm on either side."""
        found = {}
        for (view, side), (direction, _, _) in self.ATLAS.items():
            who, p = self.picture(direction, side, 2)
            for a, b, pa, pb in ((who[1:], who[:-1], p[1:], p[:-1]), (who[:, 1:], who[:, :-1], p[:, 1:], p[:, :-1])):
                edge = (a != b) & (a >= 0) & (b >= 0) & (np.linalg.norm(pa - pb, axis=-1) < 6)
                for i, j, q in zip(a[edge], b[edge], ((pa + pb) / 2)[edge]):
                    pair = tuple(sorted((SEGS[i], SEGS[j])))
                    if any(set(pair) <= set(g) for g in LOBES):
                        found.setdefault((view, *pair), []).append(q)
        out = {}
        for key, q in found.items():
            q = np.array(q)
            if len(q) < 25:
                continue
            off = []
            for c in q[::4]:
                near = q[np.linalg.norm(q - c, axis=1) < 25]
                u = np.linalg.svd(near - near.mean(0), full_matrices=False)[2]
                along, across = (near - near.mean(0)) @ u[0], (near - near.mean(0)) @ u[1:].T
                fit = np.column_stack([along ** 2, along, np.ones_like(along)])
                off.append(np.sqrt(((across - fit @ np.linalg.lstsq(fit, across, rcond=None)[0]) ** 2).sum(1).mean()))
            out[key] = float(np.percentile(off, 90))
        return out

    def grooves(self):
        """How deep the surface sinks at the visible borders inside the lobes, mm: a rounded edge on each segment makes a groove.

        The higher of the two points beside a border counts, because the other may look into the fine gap between them."""
        sink = []
        for (view, side), ((axis, sign), _, _) in self.ATLAS.items():
            who, p = self.picture((axis, sign), side, 2)
            for a, h in ((who, p[..., axis] * sign), (who.T, p[..., axis].T * sign)):
                here, there = a[3:-4], a[4:-3]
                lobe = np.array([next(k for k, g in enumerate(LOBES) if s in g) for s in SEGS] + [-1])
                edge = (here != there) & (here >= 0) & (there >= 0) & (lobe[here] == lobe[there]) & (a[:-7] == here) & (a[7:] == there)
                sink.append(((h[:-7] + h[7:]) / 2 - np.maximum(h[3:-4], h[4:-3]))[edge])
        return np.concatenate(sink)

    def test_rs5_not_rs4_forms_the_root_of_the_middle_lobe(self):
        # Walsh 2017: the medial segment lies 3.6 +- 1.9 mm from the left atrium between the right pulmonary veins. Here the
        # RB7 bronchus of the model runs through that very place, so RS5 can only come close to it.
        veins = load("vessels.glb")
        between = np.mean([veins[n].vertices[np.abs(veins[n].vertices[:, X]).argsort()[:30]].mean(0) for n in ("vein_right_superior", "vein_right_inferior")], 0)
        near = {s: cKDTree(self.lungs[f"region_{s}"].triangles_center).query(between)[0] for s in ("RB4", "RB5")}
        self.assertLess(near["RB5"], near["RB4"] - 8)
        self.assertLess(near["RB5"], 30)

    def test_right_upper_lobe_in_horizontal_cuts(self):
        """As on axial CT: S1 alone fills the top, S2 begins as a small wedge at the back and grows downwards, S3 lies in front."""
        def share(y):
            area = {}
            for s in ("RB1", "RB2", "RB3"):
                cut = self.lungs[f"region_{s}"].section(plane_origin=(0, y, 0), plane_normal=(0, 1, 0))
                area[s] = 0 if cut is None else cut.to_2D()[0].area
            return {s: a / sum(area.values()) for s, a in area.items()}
        self.assertGreater(share(55)["RB1"], 0.95)
        self.assertGreater(share(40)["RB1"], 0.7)
        s2 = [share(y)["RB2"] for y in (50, 40, 25, 5)]
        self.assertEqual(s2, sorted(s2), "S2 grows from the top downwards")
        self.assertLess(share(0)["RB1"], 0.13, "below the carina S2 and S3 share the lobe")

    def test_segments_are_compact(self):
        """No thin sheets or long arms: share of its own convex hull that each segment fills (CT patients 7 and 4: 0.56 to 0.93).
        The lingula and the segments beside the heart are curved around it."""
        fill = {s: round(m.volume / m.convex_hull.volume, 2) for s, m in ((s, self.lungs[f"region_{s}"]) for s in SEGS)}
        self.assertEqual({s: f for s, f in fill.items() if f < 0.44}, {})

    def test_fissures_are_curved_like_real_ones(self):
        """90% of the fissures of CT patients 7 and 4 lie within 5 to 9 mm of a plane, but none is flat."""
        for upper, lower in ((("RB1", "RB2", "RB3"), ("RB4", "RB5")), (("RB1", "RB2", "RB3", "RB4", "RB5"), ("RB6", "RB7", "RB8", "RB9", "RB10")),
                             (("LB1_2", "LB3", "LB4", "LB5"), ("LB6", "LB7_8", "LB9", "LB10"))):
            p = self.fissure(upper, lower)
            c = p - p.mean(0)
            off = np.percentile(np.abs(c @ np.linalg.svd(c, full_matrices=False)[2][2]), 90)
            self.assertTrue(3 < off < 11, (upper[-1], off))

    def test_s4_crosses_the_front_of_the_left_lung(self):
        who, p = self.picture((Z, 1), "L", 3)
        y = np.concatenate([self.lungs[f"region_{s}"].vertices[:, Y] for s in SEGS if s[0] == "L"])
        h = (y.max() - p[..., Y]) / np.ptp(y)
        band = who[(who >= 0) & (h > 0.50) & (h < 0.60) & (p[..., Z] > 40)]
        self.assertGreater((band == SEGS.index("LB4")).mean(), 0.5)

    def test_s5_forms_the_tip_of_the_lingula_and_surrounds_its_own_bronchus(self):
        p = np.vstack([self.lungs[f"region_{s}"].triangles_center for s in ("LB3", "LB4", "LB5")])
        who = np.concatenate([np.full(len(self.lungs[f"region_{s}"].faces), s) for s in ("LB3", "LB4", "LB5")])
        front = p[:, Z] > p[:, Z].max() - 25
        low = front & (p[:, Y] < p[front, Y].min() + 12)
        self.assertGreater((who[low] == "LB5").mean(), 0.9)
        # LS5 begins as a tip at the root of the lingula and widens downwards around its bronchus; an earlier version left the
        # first 30 mm of LB5 as a bare tube inside LS4
        stem = self.tree["airway_LB5"].triangles_center
        stem = stem[(stem[:, Y] < -60) & (stem[:, Y] > -95)]
        self.assertGreater(self.lungs["region_LB5"].contains(stem).mean(), 0.97)
        area = [self.lungs["region_LB5"].section([0, 1, 0], [0, y, 0]).to_2D()[0].area for y in (-63, -69, -75, -84, -93)]
        self.assertEqual(area, sorted(area))
        self.assertGreater(area[1], 500, "mm2 of LS5 around the stem")

    def test_the_apex_is_a_dome(self):
        # depth from front to back 10% below the top, share of the largest: CT patient 7 0.57 and 0.55, patient 4 0.44 and 0.55
        for side in "RL":
            p = np.vstack([trimesh.sample.sample_surface(self.lungs[f"region_{s}"], 20000, seed=1)[0] for s in SEGS if s[0] == side])
            top, height = p[:, Y].max(), np.ptp(p[:, Y])
            deep = [np.ptp(p[np.abs(p[:, Y] - top + f * height) < 3][:, Z]) for f in (0.1, *np.arange(0.3, 0.9, 0.05))]
            self.assertTrue(0.40 < deep[0] / max(deep[1:]) < 0.72, (side, deep[0] / max(deep[1:])))
            self.assertTrue(1.1 < height / np.ptp(p[:, Z]) < 1.5, "height against depth: CT 1.30 to 1.50 in deep breath, lower in quiet breathing")

    def test_bronchi_and_vessels_enter_through_an_open_hilum(self):
        central = load("vessels.glb")
        tubes = {n: central[n] for n in ("artery_trunk", "artery_right", "artery_left", "vein_right_superior")}
        tubes |= {n: whole(self.tree)[n] for n in ("trunk_left", "trunk_right")}
        for n, m in tubes.items():
            p = m.triangles_center
            p = p[np.abs(p[:, X]) < 30]
            buried = np.any([self.lungs[f"region_{s}"].contains(p) for s in SEGS], 0).mean()
            self.assertLess(buried, 0.2 if n == "trunk_right" else 0.05, n)

    def test_borders_between_segments_run_evenly(self):
        self.assertLess(np.percentile(self.grooves(), 90), 1.3, "the lung surface runs on across the borders")
        weave = self.weaving()
        self.assertGreater(len(weave), 20)
        # on the inner side the borders run over the imprints of heart and great vessels
        self.assertEqual({k: round(v, 1) for k, v in weave.items() if v > (6 if k[0] == "inner side" else 3.3)}, {})

    def test_no_segment_shows_as_a_dot_inside_another(self):
        dots = []
        for (view, side), (direction, _, _) in self.ATLAS.items():
            picture = self.picture(direction, side, 3)[0]
            for i in np.unique(picture[picture >= 0]):
                patches, n = ndimage.label(picture == i, np.ones((3, 3)))
                for k in range(1, n + 1):
                    around = np.unique(picture[ndimage.binary_dilation(patches == k, np.ones((3, 3))) & (patches != k)])
                    if len(around) == 1 and around[0] >= 0:
                        dots.append(f"{view}: {SEGS[i]} inside {SEGS[around[0]]}, about {9 * (patches == k).sum()} mm2")
        self.assertEqual(dots, [])

    def test_all_basal_segments_form_the_base(self):
        for side, names in (("R", ("RB7", "RB8", "RB9", "RB10")), ("L", ("LB7_8", "LB9", "LB10"))):
            base = self.seen((Y, -1), side)
            for s in names:
                self.assertGreater(base[s][0], 0.06, s)
            self.assertLess(base.get(f"{side}B6", (0,))[0], 0.05)

    def test_the_base_is_even(self):
        for side in "RL":
            lowest = {s: np.percentile(self.lungs[f"region_{s}"].vertices[:, Y], 2) for s in SEGS if s[0] == side and s[2:] in ("8", "7_8", "9", "10")}
            self.assertLess(max(lowest.values()) - min(lowest.values()), 36, lowest)  # CT patients 7 and 4: 21 to 36 mm


if __name__ == "__main__":
    unittest.main()
