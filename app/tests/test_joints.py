"""Heart and vessels must look like one body: where two parts meet, the surface runs on without a step, a slit or a hard corner."""
import os
import unittest
from pathlib import Path

import numpy as np
import trimesh

DATA = Path(__file__).resolve().parents[1] / "public/data"


def load(name):
    scene = trimesh.load(name)
    return {n: scene.geometry[scene.graph[n][1]] for n in scene.graph.nodes_geometry}


def systems(heart, vessels):
    vein = ("svc", "ivc", "azygos", "brachiocephalic_vein_right", "brachiocephalic_vein_left")
    return {"body veins": {n: m for n, m in heart.items() if n == "heart_right_atrium" or n[6:] in vein},
            "aorta": {n: m for n, m in heart.items() if n == "heart_left_ventricle" or n.startswith("great") and n[6:] not in vein},
            "lung arteries": {"heart_right_ventricle": heart["heart_right_ventricle"], **{n: m for n, m in vessels.items() if n.startswith("artery")}},
            "lung veins": {"heart_left_atrium": heart["heart_left_atrium"], **{n: m for n, m in vessels.items() if n.startswith("vein")}}}


def skin(mesh):
    """Triangles without the lids that close a part where the next one begins: app/tools/blend.py writes them last, each as a fan around
    a point of its own, and these points are the last ones."""
    f, middle, end = mesh.faces, len(mesh.vertices) - 1, len(mesh.faces)
    while True:
        i = end
        while i > 0 and f[i - 1][2] == middle:
            i -= 1
        if end - i < 3 or f[i][0] != f[end - 1][1]:
            return f[:end]
        middle, end = middle - 1, i


def corners(parts):
    """For each pair of parts that meet: angles between the two triangles at every edge of their seam. Under (): how much of the length of
    all cut edges has no partner in a neighbour, which means a step or a slit."""
    edges, normals = {}, {}
    for n, m in parts.items():
        f = skin(m)
        t = m.vertices[f]
        up = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
        normals[n] = up / np.maximum(np.linalg.norm(up, axis=1), 1e-9)[:, None]
        v = [tuple(p) for p in m.vertices.astype(np.float32).tolist()]
        count = {}
        for k, tri in enumerate(f):
            for a, b in zip(tri, np.roll(tri, -1)):
                count.setdefault((min(v[a], v[b]), max(v[a], v[b])), []).append(k)
        for e, k in count.items():
            if len(k) == 1:
                edges.setdefault(e, []).append((n, k[0]))
    found, alone, total = {}, 0.0, 0.0
    for (p, q), sides in edges.items():
        long = np.linalg.norm(np.subtract(p, q))
        total += long
        if len(sides) == 2:
            (a, i), (b, k) = sorted(sides)
            found.setdefault((a, b), []).append(np.degrees(np.arccos(np.clip(normals[a][i] @ normals[b][k], -1, 1))))
        else:
            alone += long
    return {**{k: np.array(a) for k, a in found.items()}, (): alone / max(total, 1e-9)}


class JointsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        heart, vessels = load(os.environ.get("HEART", DATA / "heart.glb")), load(os.environ.get("VESSELS", DATA / "vessels.glb"))
        cls.systems = systems(heart, vessels)
        cls.corners = {s: corners(p) for s, p in cls.systems.items()}
        cls.alone = {s: c.pop(()) for s, c in cls.corners.items()}

    def test_the_surface_runs_on_where_two_parts_meet(self):
        # Each circulation is one smooth skin, divided by name afterwards. So the parts must fit edge on edge. Only where a chamber (heart.glb)
        # meets the lung vessels (vessels.glb) an edge may be split on one side.
        for s, found in self.corners.items():
            self.assertGreaterEqual(len(found), len(self.systems[s]) - 1, s)
            self.assertLess(self.alone[s], 0.06, f"{s}: cut edges without a partner")
            angle = np.concatenate(list(found.values()))
            self.assertLess(np.percentile(angle, 99), 15, s)

    def test_every_part_belongs_to_the_whole(self):
        for s, found in self.corners.items():
            group = {next(iter(self.systems[s]))}
            while True:
                more = {n for k in found if set(k) & group for n in k} - group
                if not more:
                    break
                group |= more
            self.assertEqual(set(self.systems[s]) - group, set(), s)


if __name__ == "__main__":
    unittest.main()
