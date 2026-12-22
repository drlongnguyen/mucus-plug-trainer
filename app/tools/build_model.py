"""Build app/public/data/model.glb from BodyParts3D 4.0 ("partof" OBJ set).

Usage: build_model.py <folder> <out.glb>
<folder> holds the .obj files (any depth) and partof_element_parts.txt, both from
https://dbarchive.biosciencedbc.jp/en/bodyparts3d/download.html
Data: BodyParts3D, (c) The Database Center for Life Science, CC Attribution 4.0 International.
"""
import sys
from pathlib import Path

import numpy as np
import trimesh
from scipy.spatial import cKDTree

# segment -> bronchial tree concepts
SEGMENTS = {
    "RB1": ["FMA68211"], "RB2": ["FMA68213"],
    "RB3": ["FMA68212"], "RB4": ["FMA68215"],
    "RB5": ["FMA68214"], "RB6": ["FMA68216"],
    "RB7": ["FMA68218"], "RB8": ["FMA68321"],
    "RB9": ["FMA68220"], "RB10": ["FMA68221"],
    "LB1_2": ["FMA68223", "FMA68225"],
    "LB3": ["FMA68222"], "LB4": ["FMA68226"],
    "LB5": ["FMA68227"], "LB6": ["FMA68228"],
    "LB7_8": ["FMA68230", "FMA68231"],
    "LB9": ["FMA68232"], "LB10": ["FMA68233"],
}
TRUNKS = {"trunk_trachea": "FJ2541", "trunk_right": "FJ2539", "trunk_left": "FJ2450"}
# Vessels between the heart and the lobes, FMA codes; used by build_vessels.py and build_lungs.py. Only the mesh that carries the code
# itself counts, not the branches listed under it.
CENTRAL = {"artery_trunk": "8612", "artery_right": "50872 68197", "artery_left": "50873",
           "vein_right_superior": "49914", "vein_right_inferior": "49911", "vein_left_superior": "49916", "vein_left_inferior": "49913"}
# BodyParts3D draws each of these shared stems as part of ONE of its two children.
# They are cut off where the sibling branches away, so neither segment owns them.
# new node: (mesh holding the stem, its segment, sibling segment, trunk it starts from)
STEMS = {
    "trunk_middle_lobe": ("FJ2449", "RB4", "RB5", "trunk_right"),
    "trunk_lingula": ("FJ2441", "LB5", "LB4", "trunk_left"),
    "trunk_LB9_10": ("FJ2446", "LB10", "LB9", "trunk_left"),
}
# Past the last sibling a trunk supplies one segment only. That end piece is given to the segment.
# segment: (trunk, sibling that leaves last, end of the trunk in mm from the carina)
ENDS = {
    "LB1_2": ("trunk_left", "LB3", (65, 10, 8)),
    "RB1": ("trunk_right", "RB2", (-32, 10, -1)),
    "RB10": ("trunk_right", "RB9", (-46, -82, -16)),
}

# In the source RB7 turns inwards almost to the midline, into the place of the heart. In CT patients 7 and 4 of AeroPath it runs nearly
# straight down and a little forwards, 47 and 28 degrees away from that. It is turned to the mean of these two; its length stays (50 mm;
# CT 49 and 51 mm). The source has no vessels for RB7, so nothing else has to move.
# segment: (trunk it starts from, direction in the app: x left, y up, z front)
TURNED = {"RB7": ("trunk_right", (-0.09, -0.94, 0.34))}
BEND = 16.0  # mm: the turn is spread over this length, so that the bronchus has no kink


def read_obj(path):
    v, f = [], []
    for line in path.read_text(encoding="utf8").splitlines():
        if line.startswith("v "):
            v.append([float(x) for x in line.split()[1:4]])
        elif line.startswith("f "):
            idx = [int(x.split("/")[0]) - 1 for x in line.split()[1:]]
            f += [[idx[0], idx[i], idx[i + 1]] for i in range(1, len(idx) - 1)]
    return trimesh.Trimesh(v, f, process=True)


def evenly(mesh, count):
    """Points all over a surface, the same ones every time, so that the model always comes out the same."""
    return np.asarray(trimesh.sample.sample_surface(mesh, count, seed=0)[0])


def cut_stem(tube, trunk, sibling):
    """Split `tube` where `sibling` leaves it. Returns (stem, rest)."""
    pts = evenly(tube, 20000)
    start = pts[np.argsort(cKDTree(evenly(trunk, 20000)).query(pts)[0])[:100]].mean(0)
    gap, i = cKDTree(pts).query(evenly(sibling, 8000))
    joint = pts[i[gap < 1.0]].mean(0)
    along = np.linalg.norm(pts - start, axis=1)
    reach = np.linalg.norm(joint - start)
    before, after = (pts[(along > reach + a) & (along < reach + b)].mean(0) for a, b in ((-9, -3), (3, 9)))
    normal = (after - before) / np.linalg.norm(after - before)
    centre = (before + after) / 2
    stem, rest = [], []
    for side, sign in ((stem, -1), (rest, 1)):
        for piece in tube.slice_plane(centre, sign * normal).split(only_watertight=False):
            # a curved tube can cross the plane again further out; that part is not the stem
            near = np.linalg.norm(piece.vertices - start, axis=1).min() < reach
            (stem if side is stem and near else rest).append(piece)
    return trimesh.util.concatenate(stem), trimesh.util.concatenate(rest)


def turn(branch, trunk, direction):
    """Turn a bronchus around its origin on `trunk` until its middle lies in `direction` from there."""
    points = branch.vertices
    origin = points[np.argsort(cKDTree(evenly(trunk, 40000)).query(points)[0])[:40]].mean(0)
    now, wanted = evenly(branch, 20000).mean(0) - origin, np.array(direction) / np.linalg.norm(direction)
    now /= np.linalg.norm(now)
    axis = np.cross(now, wanted)
    angle = np.arctan2(np.linalg.norm(axis), now @ wanted)
    axis /= np.linalg.norm(axis)
    p = points - origin
    part = np.clip(np.linalg.norm(p, axis=1) / BEND, 0, 1)
    a = (angle * part * part * (3 - 2 * part))[:, None]
    branch.vertices = origin + p * np.cos(a) + np.cross(axis, p) * np.sin(a) + axis * (p @ axis)[:, None] * (1 - np.cos(a))
    return branch


def cut_end(trunk, sibling, end):
    """Split off the end of `trunk` just past where `sibling` leaves it. Returns (end piece, rest)."""
    pts = evenly(trunk, 40000)
    far = np.linalg.norm(pts - end, axis=1)
    tip = pts[np.argsort(far)[:150]].mean(0)
    far = np.linalg.norm(pts - tip, axis=1)
    axis = tip - pts[(far > 7) & (far < 12)].mean(0)
    axis /= np.linalg.norm(axis)
    on_trunk = evenly(sibling, 20000)
    on_trunk = on_trunk[cKDTree(pts).query(on_trunk)[0] < 0.8]
    past = np.median((on_trunk - tip) @ axis) + 3  # mm beyond the middle of the sibling's opening
    centre = tip + axis * past
    # The plane also crosses the trunk elsewhere, so keep only what lies around the tip. Slicing can
    # leave loose slivers along the edge: sort every loose part by distance, not just the largest one.
    piece, rest = [], [trunk.slice_plane(centre, -axis)]
    for part in trunk.slice_plane(centre, axis).split(only_watertight=False):
        (piece if np.linalg.norm(part.triangles_center - tip, axis=1).max() < 2 * abs(past) + 8 else rest).append(part)
    return trimesh.util.concatenate(piece), trimesh.util.concatenate(rest)


def main(folder, out):
    folder = Path(folder)
    files = {p.stem: p for p in folder.rglob("*.obj")}
    concept = {}
    for line in next(folder.rglob("*element_parts.txt")).read_text(encoding="utf8").splitlines()[1:]:
        cid, _, element = line.split("\t")
        concept.setdefault(cid, []).append(element)

    trachea = read_obj(files[TRUNKS["trunk_trachea"]]).vertices
    carina = trachea[trachea[:, 2] < trachea[:, 2].min() + 3].mean(0)

    def to_app(mesh):
        """BodyParts3D is x left, y back, z up; the app is x left, y up, z front."""
        p = mesh.vertices - carina
        mesh.vertices = np.column_stack([p[:, 0], p[:, 2], -p[:, 1]])
        return mesh

    def load(elements):
        return to_app(trimesh.util.concatenate([read_obj(files[e]) for e in elements]))

    scene = trimesh.Scene()

    def add(name, mesh):
        mesh = trimesh.Trimesh(mesh.vertices, mesh.faces, process=True)
        mesh.vertex_normals  # make sure smooth normals are exported
        scene.add_geometry(mesh, node_name=name, geom_name=name)

    trunks = {name: load([element]) for name, element in TRUNKS.items()}
    ends = {}
    for seg, (trunk, sibling, end) in ENDS.items():
        branch = load([e for c in SEGMENTS[sibling] for e in concept[c]])
        ends[seg], trunks[trunk] = cut_end(trunks[trunk], branch, end)
    for name, mesh in trunks.items():
        add(name, mesh)
    cut = {}
    for name, (element, seg, sibling, trunk) in STEMS.items():
        branch = load([e for c in SEGMENTS[sibling] for e in concept[c]])
        stem, cut[seg] = cut_stem(load([element]), load([TRUNKS[trunk]]), branch)
        add(name, stem)

    for seg, bronchi in SEGMENTS.items():
        elements = [e for c in bronchi for e in concept[c]]
        stem_holder = next((e for e, s, _, _ in STEMS.values() if s == seg), None)
        airway = load([e for e in elements if e != stem_holder])
        if seg in TURNED:
            airway = turn(airway, trunks[TURNED[seg][0]], TURNED[seg][1])
        add(f"airway_{seg}", trimesh.util.concatenate([airway] + [d[seg] for d in (cut, ends) if seg in d]))

    Path(out).parent.mkdir(parents=True, exist_ok=True)
    Path(out).write_bytes(scene.export(file_type="glb", include_normals=True))
    for n in scene.graph.nodes_geometry:
        g = scene.geometry[n]
        print(f"{n:16s} faces {len(g.faces):6d}")


if __name__ == "__main__":
    main(*sys.argv[1:3])
