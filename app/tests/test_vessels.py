"""Checks the arteries and veins of the simulated model against its bronchi and lungs."""
import re
import unittest
from pathlib import Path

import numpy as np
import trimesh
from scipy.spatial import cKDTree

DATA = Path(__file__).resolve().parents[1] / "public/data"
SEGS = [f"RB{i}" for i in range(1, 11)] + ["LB1_2", "LB3", "LB4", "LB5", "LB6", "LB7_8", "LB9", "LB10"]
LOBES = {"RUL": "RB1 RB2 RB3", "RML": "RB4 RB5", "RLL": "RB6 RB7 RB8 RB9 RB10", "LUL": "LB1_2 LB3 LB4 LB5", "LLL": "LB6 LB7_8 LB9 LB10"}
CENTRAL = {"artery_trunk", "artery_right", "artery_left", "vein_right_superior", "vein_right_inferior", "vein_left_superior", "vein_left_inferior"}
MISSING = {"artery_RB7", "vein_RB7"}  # BodyParts3D 4.0 has no mesh that runs beside RB7; none may be made up
X, Y, Z = 0, 1, 2  # +X patient's left, +Y up, +Z front; mm from the carina


def segments(node):
    """The segments a vessel belongs to: one, or two for a vein that runs between them."""
    return [] if node in CENTRAL else node.split("_", 1)[1].split("__")


def load(name):
    scene = trimesh.load(DATA / name)
    return {n: scene.geometry[scene.graph[n][1]] for n in scene.graph.nodes_geometry}


class VesselsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        np.random.seed(0)
        cls.vessels, cls.tree, cls.lungs = load("vessels.glb"), load("model.glb"), load("lungs.glb")
        cls.points = {n: m.sample(1500) for n, m in cls.vessels.items()}
        cls.air = {s: cKDTree(cls.tree[f"airway_{s}"].sample(4000)) for s in SEGS}

    def test_no_crumb_floats_away_from_the_vessels(self):
        """Seen in the app on 2026-12-23: a red speck beside the heart, 4 mm away from everything, that counted as RV2."""
        parts = load("vessels.glb")
        for n, m in parts.items():
            rest = cKDTree(np.vstack([x.vertices for k, x in parts.items() if k != n]))
            for piece in trimesh.Trimesh(m.vertices, m.faces, process=True).split(only_watertight=False):
                self.assertFalse(piece.area < 30 and rest.query(piece.vertices)[0].min() > 2, f"{n}: {piece.area:.0f} mm2 at {piece.vertices.mean(0).round()}")

    def test_every_vessel_of_the_source_is_there_and_nothing_else(self):
        shared = {n for n in self.vessels if "__" in n}  # vein_RB4__RB5 runs between RS4 and RS5
        self.assertEqual({n for n in self.vessels if n.startswith("artery")}, {f"artery_{s}" for s in SEGS} - MISSING | {n for n in CENTRAL if n.startswith("artery")})
        self.assertTrue({n for n in CENTRAL if n.startswith("vein")} <= set(self.vessels))
        self.assertGreater(len(shared), 5)
        without = {f"vein_{s}" for s in SEGS if not any(s in segments(n) for n in self.vessels if n.startswith("vein"))}
        self.assertEqual(without, {n for n in MISSING if n.startswith("vein")})
        # build_heart.py stops when one of the 190 pieces is missing; here only the whole. Joined, the source has 155 mL;
        # a little lies in the chambers, and the hidden cut ends inside the wide arteries do not fit together perfectly
        self.assertTrue(135 < sum(m.volume for m in self.vessels.values()) / 1000 < 155)
        self.assertLessEqual((DATA / "vessels.glb").stat().st_size, 3_000_000)

    def test_right_and_left_are_not_swapped(self):
        for n, p in self.points.items():
            side = n.split("_", 1)[1]
            if side != "trunk":
                right = side.startswith(("RB", "right"))
                self.assertEqual(p[:, X].mean() < 0, right, n)

    def test_no_vessel_lies_below_the_lungs(self):
        base = {s: min(self.lungs[f"region_{k}"].bounds[0][Y] for k in SEGS if k[0] == s) for s in "RL"}
        for n, p in self.points.items():
            self.assertGreater(p[:, Y].min(), min(base.values()) - 5, n)

    def test_segmental_vessels_lie_in_the_lungs(self):
        surface = {s: trimesh.util.concatenate([self.lungs[f"region_{k}"] for k in SEGS if k[0] == s]) for s in "RL"}
        for n, p in self.points.items():
            if n in CENTRAL:
                continue
            far = p[np.linalg.norm(p, axis=1) > 75][::5]  # past the hilum, where the first branches lie free
            if not len(far):
                continue
            inside = sum(self.lungs[f"region_{k}"].contains(far).astype(int) for k in SEGS if k[0] == n.split("_", 1)[1][0]) > 0
            near = cKDTree(surface[n.split("_", 1)[1][0]].vertices).query(far)[0] < 6
            self.assertGreater((inside | near).mean(), 0.9, n)

    def test_each_artery_runs_beside_the_bronchus_of_the_same_name(self):
        wrong = []
        for members in LOBES.values():
            for s in members.split():
                if f"artery_{s}" in MISSING:
                    continue
                d = {k: np.median(self.air[k].query(self.points[f"artery_{s}"])[0]) for k in members.split()}
                if min(d, key=d.get) != s:
                    wrong.append((s, {k: round(float(v), 1) for k, v in d.items()}))
        self.assertEqual(wrong, [])

    def test_each_vein_drains_its_own_lobe(self):
        lobe = {s: l for l, m in LOBES.items() for s in m.split()}
        for n, p in self.points.items():
            if n.startswith("vein") and n not in CENTRAL:
                d = {k: np.median(self.air[k].query(p)[0]) for k in SEGS if k[0] == segments(n)[0][0]}
                self.assertIn(lobe[min(d, key=d.get)], {lobe[s] for s in segments(n)}, n)

    def test_no_piece_of_a_vein_lies_in_another_lobe(self):
        # checked piece by piece: a median over the whole vein once hid that veins of LB6 were named LB1+2 in the source
        lobe = {s: l for l, m in LOBES.items() for s in m.split()}
        for n, m in self.vessels.items():
            if n.startswith("vein") and n not in CENTRAL:
                for piece in m.split(only_watertight=False):
                    if piece.area < 150:
                        continue
                    p = piece.sample(300)
                    p = p[np.linalg.norm(p, axis=1) > 45]
                    if len(p) < 100:
                        continue
                    d = {k: np.median(self.air[k].query(p)[0]) for k in SEGS if k[0] == segments(n)[0][0]}
                    near = min(d, key=d.get)
                    own = min(d[k] for k in SEGS if k[0] == near[0] and lobe[k] in {lobe[s] for s in segments(n)})
                    self.assertLess(own - d[near], 8, f"{n}: a piece runs beside {near}")

    def test_veins_renamed_to_rb6_run_beside_rb6(self):
        self.assertFalse([n for n in self.vessels if n.startswith("vein") and "RB7" in n], "the RB7 card says that there is none")
        near = self.air["RB6"].query(self.vessels["vein_RB6"].sample(4000))[0] < 12
        self.assertGreater(near.mean(), 0.12, "17 % in the source; the rest is the way to the left atrium")

    def test_shared_veins_run_along_the_border_of_their_two_segments(self):
        for n in self.vessels:
            if "__" in n:
                a, b = segments(n)
                self.assertTrue(any({a, b} <= set(m.split()) for m in LOBES.values()), f"{n} would cross a fissure")
                p = self.points[n][::3]
                away = [np.where(self.lungs[f"region_{s}"].contains(p), 0, cKDTree(self.lungs[f"region_{s}"].sample(6000)).query(p)[0]) for s in (a, b)]
                self.assertGreater((np.maximum(*away) < 6).mean(), 0.36, n)

    def test_only_neighbouring_segments_share_a_vein(self):
        text = (Path(__file__).resolve().parents[1] / "public/js/segments.js").read_text(encoding="utf8")
        cards = {i.replace("+", "_"): n.replace("+", "_") for i, n in re.findall(r"seg\('(\S+?)',.*?\[.*?\], \[(.*?)\]", text)}
        self.assertEqual(len(cards), 18)
        for n in self.vessels:
            if "__" in n:
                a, b = segments(n)
                self.assertIn(f"'{b}'", cards[a], f"{n}: the cards do not name these as neighbours")

    def test_left_atrium_side_and_heart_side(self):
        # the arteries leave in front of the bronchi, the lower veins enter behind and below the carina
        self.assertGreater(self.points["artery_trunk"][:, Z].mean(), 10)
        for n in ("vein_right_inferior", "vein_left_inferior"):
            self.assertLess(self.points[n][:, Y].mean(), -20, n)


if __name__ == "__main__":
    unittest.main()
