"""Checks heart.glb: four chambers and the great vessels, against published normal values.
Sources and limits: Kawel-Boehm 2025 (doi 10.1016/j.jocmr.2025.101853), Sathananthan 2015 (10.1002/ca.22532),
Mahlon 2007 (10.1016/j.jvir.2007.06.002), Lin 2009 (10.1016/j.acra.2009.02.013), Truong 2012 (10.1161/CIRCIMAGING.111.968610)."""
import unittest
import zipfile
from pathlib import Path

import numpy as np
import trimesh
from scipy.spatial import cKDTree
from tubes import whole

DATA = Path(__file__).resolve().parents[1] / "public/data"
X, Y, Z = 0, 1, 2  # +X patient's left, +Y up, +Z front; mm from the carina
CHAMBERS = ("right_atrium", "right_ventricle", "left_atrium", "left_ventricle")
GREAT = ("aorta", "svc", "ivc", "brachiocephalic_vein_right", "brachiocephalic_vein_left", "azygos",
         "brachiocephalic_artery", "left_common_carotid", "left_subclavian")
CAVITY = {"left_ventricle": 98, "right_ventricle": 117, "left_atrium": 52, "right_atrium": 85}  # mL, cavities of the source


def load(name):
    scene = trimesh.load(DATA / name)
    meshes = {n: scene.geometry[scene.graph[n][1]] for n in scene.graph.nodes_geometry}
    for m in meshes.values():
        m.merge_vertices(merge_norm=True, merge_tex=True)
    return meshes


def points(m, n=6000):
    return np.asarray(trimesh.sample.sample_surface(m, n, seed=0)[0])


class HeartTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.all = load("heart.glb")
        cls.heart = {c: cls.all[f"heart_{c}"] for c in CHAMBERS}
        cls.great = {g: cls.all[f"great_{g}"] for g in GREAT}
        cls.tree, cls.vessels = whole(load("model.glb")), load("vessels.glb")

    def test_parts_and_size(self):
        self.assertEqual(set(self.all), {f"heart_{c}" for c in CHAMBERS} | {f"great_{g}" for g in GREAT})
        self.assertLess((DATA / "heart.glb").stat().st_size, 2_000_000)
        for n, m in self.all.items():
            triangles = np.unique(np.sort(m.edges, 1), axis=0, return_counts=True)[1]  # at each edge
            self.assertTrue((triangles % 2 == 0).all() and m.volume > 0, f"{n} is not closed")

    def test_chambers_do_not_overlap(self):
        for a in CHAMBERS:
            for b in CHAMBERS:
                if a < b:
                    p = trimesh.sample.volume_mesh(self.heart[a], 6000)
                    shared = self.heart[b].contains(p).mean() * self.heart[a].volume / 1000
                    self.assertLess(shared, 1.0, (a, b, "mL"))

    def test_muscle_weighs_what_it_should(self):
        # for a body surface of 1.77 m2: left 64 (44-84) g/m2, right 25 (10-41) g/m2
        for c, low, high in (("left_ventricle", 78, 149), ("right_ventricle", 18, 73)):
            grams = (self.heart[c].volume / 1000 - CAVITY[c]) * 1.05
            self.assertTrue(low < grams < high, (c, grams))

    def test_place_of_the_chambers(self):
        p = {c: points(m) for c, m in self.heart.items()}
        everything = np.vstack(list(p.values()))
        self.assertEqual(min(p, key=lambda c: p[c][:, X].min()), "right_atrium", "right border")
        self.assertEqual(max(p, key=lambda c: p[c][:, X].max()), "left_ventricle", "left border")
        self.assertEqual(min(p, key=lambda c: p[c][:, Z].min()), "left_atrium", "back")
        front = everything[:, Z].max()
        self.assertGreater(p["right_ventricle"][:, Z].max(), front - 6, "front")
        volume = {c: m.volume for c, m in self.heart.items()}
        inner = np.vstack([trimesh.sample.volume_mesh(self.heart[c], int(4e-2 * volume[c] / 1000 * 1000)) for c in CHAMBERS])
        self.assertTrue(0.60 < (inner[:, X] > -1).mean() < 0.80, (inner[:, X] > -1).mean())  # two thirds left of the midline (Gray)

    def test_long_axis(self):
        # 38 +- 8 degrees below the horizontal, seen from the front
        lv, la = self.heart["left_ventricle"], self.heart["left_atrium"]
        p = lv.vertices
        apex = p[np.linalg.norm(p - la.center_mass, axis=1).argsort()[-40:]].mean(0)
        axis = apex - la.center_mass
        self.assertTrue(25 < np.degrees(np.arctan2(-axis[Y], axis[X])) < 54, axis)
        self.assertTrue(60 < apex[X] < 95, "apex 8 to 9 cm from the midline (Gray)")

    def test_lung_veins_stay_out_of_the_heart_wall(self):
        for n, m in self.vessels.items():
            if n.startswith("vein"):
                for c in ("right_atrium", "right_ventricle", "left_ventricle"):
                    self.assertLess(self.heart[c].contains(points(m, 1500)).mean(), 0.02, f"{n} runs through the {c}")

    def test_nothing_runs_through_the_bronchi(self):
        for n, m in self.tree.items():
            if n == "trunk_trachea":
                continue
            p = points(m, 1500)
            for k, organ in self.all.items():
                inside = organ.contains(p)
                self.assertLess(inside.mean(), 0.004, f"{n} runs through {k}")

    def joint(self, a, b):
        return cKDTree(points(a, 30000)).query(points(b, 30000))[0].min()

    def test_everything_joins(self):
        h, g, v = self.heart, self.great, self.vessels
        for a, b, name in ((g["svc"], h["right_atrium"], "SVC, right atrium"), (g["ivc"], h["right_atrium"], "IVC, right atrium"),
                           (g["aorta"], h["left_ventricle"], "aorta, left ventricle"), (v["artery_trunk"], h["right_ventricle"], "pulmonary trunk, right ventricle"),
                           (v["vein_right_superior"], h["left_atrium"], "right upper vein"), (v["vein_right_inferior"], h["left_atrium"], "right lower vein"),
                           (v["vein_left_superior"], h["left_atrium"], "left upper vein"), (v["vein_left_inferior"], h["left_atrium"], "left lower vein"),
                           (g["azygos"], g["svc"], "azygos, SVC"), (g["brachiocephalic_vein_right"], g["svc"], "right brachiocephalic vein"),
                           (g["brachiocephalic_vein_left"], g["svc"], "left brachiocephalic vein"),
                           *((g[s], g["aorta"], s) for s in ("brachiocephalic_artery", "left_common_carotid", "left_subclavian"))):
            self.assertLess(self.joint(a, b), 1.5, name)

    def width(self, m, at, normal):
        """Diameter of a circle of the same area as the smallest cut through this point."""
        best, n0 = np.inf, np.array(normal, float) / np.linalg.norm(normal)
        for turn in (0.4, 0.2, 0.1):  # turn the plane until the cut is smallest
            u = np.cross(n0, [0.3, 0.2, 1.0])
            u /= np.linalg.norm(u)
            v, keep = np.cross(n0, u), n0
            for a in (-turn, 0, turn):
                for b in (-turn, 0, turn):
                    n = keep + a * u + b * v
                    cut = m.section(plane_origin=at, plane_normal=n / np.linalg.norm(n))
                    if cut is None:
                        continue
                    flat, back = cut.to_2D()
                    here = trimesh.transform_points([at], np.linalg.inv(back))[0][:2]
                    area = min((q.area for q in flat.polygons_full if np.linalg.norm(np.array(q.centroid.coords[0]) - here) < 8), default=np.inf)
                    if area < best:
                        best, n0 = area, n / np.linalg.norm(n)
        return 2 * np.sqrt(best / np.pi)

    def test_width_of_the_great_vessels(self):
        def middle(m, y, front=None):
            p = m.vertices[np.abs(m.vertices[:, Y] - y) < 4]
            return (p if front is None else p[(p[:, Z] > 0) == front]).mean(0)

        a, svc = self.great["aorta"], self.great["svc"]
        self.assertTrue(19 < self.width(a, middle(a, -15, True), (0, 1, 0)) < 35, "ascending aorta")
        self.assertTrue(16 < self.width(a, middle(a, -80, False), (0, 1, 0)) < 24, "descending aorta")
        self.assertTrue(1.08 < np.pi * (self.width(svc, middle(svc, 0), (0, 1, 0)) / 20) ** 2 < 4.42, "SVC, cm2")

    def test_the_aorta_narrows_evenly(self):
        """No step and no waist. Healthy men: 26.7 mm ascending, 20.6 at the start of the descending part, 17.6 low in the chest."""
        m = self.great["aorta"]
        p = np.asarray(trimesh.sample.volume_mesh(m, 40000))
        width = np.array([self.width(m, c, t) for c, t in self.course(p)])
        self.assertGreater(len(width), 25)
        steps = np.abs(width[2:] - width[:-2])  # over about 16 mm
        self.assertLess(steps.max(), 2.0, width.round(1).tolist())
        self.assertTrue(22 < width[2] < 31, width[2])
        self.assertTrue(18 < np.interp(0.5, np.linspace(0, 1, len(width)), width) < 24)
        self.assertTrue(15 < width[-3] < 20, width[-3])

    def course(self, p, step=8.0):
        """Middle points and directions along the aorta, from the root to the lower end."""
        start = p[(p[:, Z] > 25)][:, Y].argmin()
        at = p[p[:, Z] > 25][start]
        near = cKDTree(p)
        going, points_ = np.array([0, 1.0, 0]), []
        c = p[near.query_ball_point(at, 14)].mean(0)
        for _ in range(60):
            ball = p[near.query_ball_point(c, 13)]
            if len(ball) < 30:
                break
            flat = ball[np.abs((ball - c) @ going) < 3]
            c = flat.mean(0) if len(flat) > 10 else ball.mean(0)
            points_.append(c)
            ahead = p[near.query_ball_point(c + going * step, 11)]
            if len(ahead) < 30:
                break
            new = ahead.mean(0) - c
            going = new / np.linalg.norm(new)
            c = c + going * step
            if c[Y] < p[:, Y].min() + 8:
                break
        q = np.array(points_)
        t = np.gradient(q, axis=0)
        return list(zip(q, t / np.linalg.norm(t, axis=1)[:, None]))[1:-1]

    def test_svc(self):
        # length 70.7 +- 14.1 mm; it begins 30.4 +- 11.2 mm above the carina and ends 40.3 +- 13.6 mm below it.
        # In the source the atrium lies high; its tubular upper part is counted as SVC.
        y = self.great["svc"].vertices[:, Y]
        self.assertTrue(8 < y.max() < 53, y.max())
        self.assertTrue(-60 < y.min() < -16, y.min())
        self.assertGreater(np.ptp(y), 40)

    def test_arch_and_neighbours(self):
        aorta, trunk = self.great["aorta"], self.vessels["artery_trunk"]
        left = self.tree["trunk_left"].vertices
        crossing = left[np.abs(left[:, X] - 20) < 5]
        above = aorta.vertices[(np.abs(aorta.vertices[:, X] - 20) < 6) & (np.abs(aorta.vertices[:, Z] - crossing[:, Z].mean()) < 6)]
        self.assertGreater(above[:, Y].max(), crossing[:, Y].max() + 10, "the arch passes over the left main bronchus")
        self.assertGreater(aorta.vertices[:, Y].max(), trunk.vertices[:, Y].max() + 10, "and over the pulmonary bifurcation")
        self.assertEqual(len(aorta.split(only_watertight=False)), 1, "ascending, arch and descending are one vessel")
        az, right = self.great["azygos"].vertices, self.tree["trunk_right"].vertices
        d, k = cKDTree(right[:, [X, Z]]).query(az[:, [X, Z]], k=12, distance_upper_bound=3)
        over = az[:, Y] > -30  # the arch, not the vein beside the spine
        clear = [az[n, Y] - right[k[n][np.isfinite(d[n])], Y].max() for n in np.flatnonzero(over) if np.isfinite(d[n]).any()]
        self.assertGreater(len(clear), 30, "the azygos vein crosses the right main bronchus")
        self.assertGreater(np.median(clear), 3, "and passes over it")
        self.assertGreater(min(clear), -1.5)  # measured up to 3 mm beside each point, on a sloping bronchus

    def test_arch_branches_are_short_stumps_in_order(self):
        # from right to left: brachiocephalic trunk, left common carotid, left subclavian artery
        first = {}
        aorta = cKDTree(points(self.great["aorta"], 20000))
        for s in ("brachiocephalic_artery", "left_common_carotid", "left_subclavian"):
            p = self.great[s].vertices
            d = aorta.query(p)[0]
            first[s] = p[d < 4].mean(0)
            self.assertTrue(10 < d.max() < 20, (s, d.max()))
            self.assertGreater(p[:, Y].max(), first[s][Y] + 5, "upwards")
        order = [first[s][Z] for s in ("brachiocephalic_artery", "left_common_carotid", "left_subclavian")]
        self.assertEqual(order, sorted(order, reverse=True), "from front to back along the arch")



SOURCE = Path(__file__).resolve().parents[2] / "private/bodyparts3d"  # not in the public repository


@unittest.skipUnless(SOURCE.exists(), "needs the source body")
class LungsInTheRibCageTest(unittest.TestCase):
    def test_the_lungs_fill_the_rib_cage_and_do_not_cross_it(self):
        packed = zipfile.ZipFile(next(SOURCE.glob("*obj*.zip")))
        files = {Path(n).stem: n for n in packed.namelist() if n.endswith(".obj")}
        parts = [l.split("\t") for l in next(SOURCE.rglob("*element_parts.txt")).read_text(encoding="utf8").splitlines()[1:]]
        element = lambda name: list(dict.fromkeys(e for _, n, e in parts if n == name))
        read = lambda e: np.array([l.split()[1:4] for l in packed.read(files[e]).decode("utf8").splitlines() if l.startswith("v ")], float)
        trachea = read(element("trachea")[0]) if element("trachea") else None
        zero = trachea[trachea[:, 2] < trachea[:, 2].min() + 3].mean(0)
        lungs = {n: m for n, m in load("lungs.glb").items()}
        side = {s: cKDTree(np.vstack([points(m, 8000) for n, m in lungs.items() if n[7] == s])) for s in "RL"}
        count = within = deep = 0
        far = []
        for e in element("rib cage") + element("sternum"):
            p = read(e) - zero
            p = np.column_stack([p[:, 0], p[:, 2], -p[:, 1]])[::3]
            count += len(p)
            for m in lungs.values():
                inside = m.contains(p)
                within += inside.sum()
                if inside.any():
                    deep += (trimesh.proximity.closest_point(m, p[inside])[1] > 4).sum()
            beside = p[(p[:, Y] < 20) & (p[:, Y] > -90) & (np.abs(p[:, X]) > 70)]  # the side wall of the chest
            if len(beside):
                far.append(np.min([t.query(beside)[0] for t in side.values()], 0))
        # Ribs may mark the lung a little. Where the last bronchi of the source run right up to a rib, the lung has to follow.
        # Before the rib cage shaped the lungs, 36 % of it lay inside them, up to 25 mm deep.
        self.assertLess(within / count, 0.12, "share of the rib cage inside the lungs")
        self.assertLess(deep / count, 0.02, "and deeper than 4 mm")
        self.assertLess(np.median(np.concatenate(far)), 9, "mm between ribs (both faces) and lung")


class LungsAroundTheHeartTest(unittest.TestCase):
    """The lungs fit the heart and the great vessels: no overlap, no wide gaps, hilum and grooves as in anatomy."""

    @classmethod
    def setUpClass(cls):
        cls.organs, cls.lungs, cls.vessels, cls.tree = load("heart.glb"), load("lungs.glb"), load("vessels.glb"), whole(load("model.glb"))
        cls.skin = {s[7:]: cKDTree(points(m, 12000)) for s, m in cls.lungs.items()}

    def side(self, letter):
        return [m for n, m in self.lungs.items() if n[7] == letter]

    def to_lung(self, p, segments):
        """Distance to the nearest of these segments (or of a whole lung, "R" or "L")."""
        return np.min([t.query(p)[0] for s, t in self.skin.items() if s in segments or s[0] == segments], axis=0)

    def test_no_organ_lies_inside_a_lung(self):
        for n, m in {**self.organs, "trachea": self.tree["trunk_trachea"], "pulmonary_trunk": self.vessels["artery_trunk"]}.items():
            p = points(m, 2500)
            inside = np.any([l.contains(p) for l in self.lungs.values()], 0).mean()
            self.assertLess(inside, 0.02, n)

    def facing(self, names, letter, least=0.6):
        """Points of these organs whose surface looks towards one lung."""
        out = []
        for n in names:
            m = self.organs[n]
            p, f = trimesh.sample.sample_surface(m, 5000, seed=0)
            out.append(np.asarray(p)[m.face_normals[f][:, X] * (1 if letter == "L" else -1) > least])
        return np.vstack(out)

    def test_the_lungs_lie_against_the_heart(self):
        chambers = [f"heart_{c}" for c in CHAMBERS]
        everything = np.vstack([points(self.organs[c]) for c in chambers])
        for letter, border in (("R", everything[:, X].min()), ("L", everything[:, X].max())):
            p = self.facing(chambers, letter)
            p = p[np.abs(p[:, X] - border) < 20]  # the outer part of that side, not the grooves of the heart
            gap = self.to_lung(p, letter)
            self.assertLess(np.median(gap), 5, letter)
            self.assertLess(np.percentile(gap, 90), 14, letter)  # 13 while a tube of lung followed RB7 to the heart, before RB7 was turned

    def test_grooves_of_the_great_vessels(self):
        # Gray 1918: right lung: SVC, arch of the azygos vein; left lung: aortic arch and descending aorta.
        # The IVC too, but in this body it joins the heart right at the diaphragm: below that it runs through the liver.
        for organ, letter, low, high in (("great_svc", "R", -15, 20), ("great_azygos", "R", -40, 15),
                                         ("great_aorta", "L", 0, 25), ("great_aorta", "L", -130, -20)):
            p = self.facing([organ], letter, 0.7)
            p = p[(p[:, Y] > low) & (p[:, Y] < high)]
            self.assertLess(np.median(self.to_lung(p, letter)), 8.5, (organ, low, high))

    def test_the_left_lung_covers_the_apex_of_the_heart(self):
        p = self.organs["heart_left_ventricle"].vertices
        apex = p[np.linalg.norm(p - self.organs["heart_left_atrium"].center_mass, axis=1).argsort()[-40:]].mean(0)
        near = {s: self.to_lung(apex[None], [s])[0] for s in ("LB3", "LB4", "LB5", "LB7_8")}
        self.assertLess(min(near.values()), 8)
        self.assertIn(min(near, key=near.get), ("LB4", "LB5"), near)

    def openings(self):
        """Where the pulmonary veins enter the left atrium."""
        la = cKDTree(points(self.organs["heart_left_atrium"], 30000))
        out = {}
        for n in ("right_superior", "right_inferior", "left_superior", "left_inferior"):
            p = points(self.vessels[f"vein_{n}"], 5000)
            out[n] = p[la.query(p)[0].argsort()[:200]].mean(0)
        return out

    def test_distance_to_the_left_atrium(self):
        # Walsh 2017, CT of 100 patients, doi 10.1007/s10840-017-0245-7: mean +- 2 standard deviations, and 2 mm for the wall
        # (measured there from the inner surface of the atrium, here from the veins at their openings)
        o, right, left = self.openings(), ("RB6", "RB7", "RB8", "RB9", "RB10"), ("LB6", "LB7_8", "LB9", "LB10")
        self.assertLess(self.to_lung(o["right_inferior"][None], right)[0], 9, "2.7 +- 1.9")
        self.assertLess(self.to_lung(o["right_superior"][None], right)[0], 16.7, "7.1 +- 3.8")
        self.assertGreater(self.to_lung(o["left_superior"][None], left)[0], 5, "more than 5 mm in all")

    def test_no_lung_between_the_organs_of_the_upper_mediastinum(self):
        # the space between trachea, SVC, aortic arch and azygos arch holds fat and lymph nodes, no lung
        for height in (8, 15, 22):
            ring = [m.vertices[np.abs(m.vertices[:, Y] - height) < 5][:, [X, Z]].mean(0) for m in
                    (self.tree["trunk_trachea"], self.organs["great_svc"], self.organs["great_aorta"])]
            w = np.random.default_rng(0).dirichlet([1, 1, 1], 400)
            q = w @ np.array(ring)
            p = np.column_stack([q[:, 0], np.full(len(q), float(height)), q[:, 1]])
            self.assertLess(np.any([l.contains(p) for l in self.lungs.values()], 0).mean(), 0.01, height)

    def test_the_lungs_stay_inside_the_chest(self):
        # front of the lungs, mm in front of the carina: the sternum of the source body reaches 105, 117 and 128 mm at these
        # heights, the fitted lungs of the scan 110
        for low, high, wall in ((-35, -10, 111), (-60, -35, 115), (-85, -60, 120)):
            for letter in "RL":
                p = np.vstack([m.vertices for m in self.side(letter)])
                p = p[(p[:, Y] > low) & (p[:, Y] < high)]
                self.assertLess(p[:, Z].max(), wall, (letter, low, high))

    def test_no_lung_under_the_carina(self):
        # the space between the main bronchi, above the left atrium, holds lymph nodes and fat
        x, y, z = np.meshgrid(np.arange(-8, 11, 3), np.arange(-22, -9, 3), np.arange(-4, 9, 3))
        p = np.column_stack([x.ravel(), y.ravel(), z.ravel()]).astype(float)
        self.assertLess(np.any([l.contains(p) for l in self.lungs.values()], 0).mean(), 0.01)

    def test_the_spine_keeps_the_lungs_apart_behind_the_heart(self):
        # vertebral bodies are about 3 cm wide: no lung within 1 cm of the midline behind the aorta and the azygos vein
        for height in (-30, -60, -90, -120):
            back = min(self.organs[n].vertices[np.abs(self.organs[n].vertices[:, Y] - height) < 5][:, Z].min() for n in ("great_aorta", "great_azygos"))
            x, z = np.meshgrid(np.arange(-8, 9, 4), back - np.arange(6, 22, 4))
            p = np.column_stack([x.ravel(), np.full(x.size, float(height)), z.ravel()]).astype(float)
            self.assertLess(np.any([l.contains(p) for l in self.lungs.values()], 0).mean(), 0.02, height)

    def test_order_in_the_hilum(self):
        # Gray 1918. Front to back on both sides: upper vein, artery, bronchus. Top to bottom, left: artery, bronchus, lower vein;
        # right: artery above the lower bronchus and the lower vein.
        def cut(m, x):
            p = points(m, 20000)
            return p[np.abs(p[:, X] - x) < 2].mean(0)

        for x, side, trunk in ((-32, "right", "trunk_right"), (50, "left", "trunk_left")):
            artery, bronchus = cut(self.vessels[f"artery_{side}"], x), cut(self.tree[trunk], x)
            upper, lower = (cut(self.vessels[f"vein_{side}_{w}"], x) for w in ("superior", "inferior"))
            self.assertGreater(upper[Z], artery[Z] - 2, side)
            self.assertGreater(artery[Z], bronchus[Z], side)
            self.assertGreater(artery[Y], bronchus[Y] + 5, side)
            self.assertGreater(bronchus[Y], lower[Y], side)

    def test_the_first_part_of_the_hilar_tubes_is_free(self):
        def buried(p):
            return np.any([l.contains(p) for l in self.lungs.values()], 0).mean()

        for n, limit in (("trunk_left", 32), ("trunk_right", 22)):
            p = points(self.tree[n], 4000)
            self.assertLess(buried(p[np.abs(p[:, X]) < limit]), 0.08, n)
        for n in ("artery_right", "artery_left"):
            p = points(self.vessels[n], 4000)
            self.assertLess(buried(p[np.abs(p[:, X]) < 35]), 0.05, n)
        for n, at in self.openings().items():
            p = points(self.vessels[f"vein_{n}"], 4000)
            self.assertLess(buried(p[np.linalg.norm(p - at, axis=1) < 12]), 0.17, n)


if __name__ == "__main__":
    unittest.main()
