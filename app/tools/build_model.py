"""Build app/public/data/model.glb from BodyParts3D 4.0 ("partof" OBJ set).

Usage: build_model.py <folder> <out.glb>
<folder> holds the .obj files (any depth) and partof_element_parts.txt, both from
https://dbarchive.biosciencedbc.jp/en/bodyparts3d/download.html
Data: BodyParts3D, (c) The Database Center for Life Science, CC Attribution 4.0 International.

BodyParts3D has no lung surface, so the segment territories are COMPUTED here: each point of
lung goes to the segment whose bronchi or arteries are nearest. Veins are left out because they
run between segments. The territories are approximate and must be labelled so in the app.
"""
import sys
from pathlib import Path

import numpy as np
import trimesh
from scipy import ndimage
from scipy.spatial import cKDTree
from skimage.measure import marching_cubes

# segment -> (bronchial tree concepts, whole segment concepts)
SEGMENTS = {
    "RB1": (["FMA68211"], ["FMA7338"]), "RB2": (["FMA68213"], ["FMA7339"]),
    "RB3": (["FMA68212"], ["FMA7359"]), "RB4": (["FMA68215"], ["FMA7361"]),
    "RB5": (["FMA68214"], ["FMA7360"]), "RB6": (["FMA68216"], ["FMA7366"]),
    "RB7": (["FMA68218"], ["FMA7365"]), "RB8": (["FMA68321"], ["FMA7364"]),
    "RB9": (["FMA68220"], ["FMA7363"]), "RB10": (["FMA68221"], ["FMA7362"]),
    "LB1_2": (["FMA68223", "FMA68225"], ["FMA7385", "FMA7386"]),
    "LB3": (["FMA68222"], ["FMA7373"]), "LB4": (["FMA68226"], ["FMA7374"]),
    "LB5": (["FMA68227"], ["FMA7375"]), "LB6": (["FMA68228"], ["FMA7376"]),
    "LB7_8": (["FMA68230", "FMA68231"], ["FMA7377", "FMA7378"]),
    "LB9": (["FMA68232"], ["FMA7379"]), "LB10": (["FMA68233"], ["FMA7380"]),
}
TRUNKS = {"trunk_trachea": "FJ2541", "trunk_right": "FJ2539", "trunk_left": "FJ2450"}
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
VOXEL, REACH, CLOSE = 3.0, 13.0, 12.0  # mm


def read_obj(path):
    """Return (mesh, English name); BodyParts3D keeps the name in a header comment."""
    name, v, f = "", [], []
    for line in path.read_text(encoding="utf8").splitlines():
        if line.startswith("# English name"):
            name = line.split(":", 1)[1].strip().lower()
        elif line.startswith("v "):
            v.append([float(x) for x in line.split()[1:4]])
        elif line.startswith("f "):
            idx = [int(x.split("/")[0]) - 1 for x in line.split()[1:]]
            f += [[idx[0], idx[i], idx[i + 1]] for i in range(1, len(idx) - 1)]
    return trimesh.Trimesh(v, f, process=True), name


def cut_stem(tube, trunk, sibling):
    """Split `tube` where `sibling` leaves it. Returns (stem, rest)."""
    pts = tube.sample(20000)
    start = pts[np.argsort(cKDTree(trunk.sample(20000)).query(pts)[0])[:100]].mean(0)
    gap, i = cKDTree(pts).query(sibling.sample(8000))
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


def cut_end(trunk, sibling, end):
    """Split off the end of `trunk` just past where `sibling` leaves it. Returns (end piece, rest)."""
    pts = trunk.sample(40000)
    far = np.linalg.norm(pts - end, axis=1)
    tip = pts[np.argsort(far)[:150]].mean(0)
    far = np.linalg.norm(pts - tip, axis=1)
    axis = tip - pts[(far > 7) & (far < 12)].mean(0)
    axis /= np.linalg.norm(axis)
    on_trunk = sibling.sample(20000)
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

    trachea = read_obj(files[TRUNKS["trunk_trachea"]])[0].vertices
    carina = trachea[trachea[:, 2] < trachea[:, 2].min() + 3].mean(0)

    def to_app(mesh):
        """BodyParts3D is x left, y back, z up; the app is x left, y up, z front."""
        p = mesh.vertices - carina
        mesh.vertices = np.column_stack([p[:, 0], p[:, 2], -p[:, 1]])
        return mesh

    def load(elements, skip=lambda name: False):
        parts = [read_obj(files[e]) for e in elements]
        return to_app(trimesh.util.concatenate([m for m, n in parts if not skip(n)]))

    scene = trimesh.Scene()

    def add(name, mesh):
        mesh = trimesh.Trimesh(mesh.vertices, mesh.faces, process=True)
        mesh.vertex_normals  # make sure smooth normals are exported
        scene.add_geometry(mesh, node_name=name, geom_name=name)

    np.random.seed(0)
    trunks = {name: load([element]) for name, element in TRUNKS.items()}
    ends = {}
    for seg, (trunk, sibling, end) in ENDS.items():
        branch = load([e for c in SEGMENTS[sibling][0] for e in concept[c]])
        ends[seg], trunks[trunk] = cut_end(trunks[trunk], branch, end)
    for name, mesh in trunks.items():
        add(name, mesh)
    cut = {}
    for name, (element, seg, sibling, trunk) in STEMS.items():
        branch = load([e for c in SEGMENTS[sibling][0] for e in concept[c]])
        stem, cut[seg] = cut_stem(load([element]), load([TRUNKS[trunk]]), branch)
        add(name, stem)

    points, owner = [], []
    for i, (seg, (bronchi, whole)) in enumerate(SEGMENTS.items()):
        elements = [e for c in bronchi for e in concept[c]]
        stem_holder = next((e for e, s, _, _ in STEMS.values() if s == seg), None)
        airway = load([e for e in elements if e != stem_holder])
        add(f"airway_{seg}", trimesh.util.concatenate([airway] + [d[seg] for d in (cut, ends) if seg in d]))
        filled = load(sorted({e for c in whole for e in concept[c]}), skip=lambda n: "vein" in n)
        p = np.vstack([filled.sample(6000), filled.vertices])
        points.append(p)
        owner.append(np.full(len(p), i))
    points, owner = np.vstack(points), np.concatenate(owner)

    lo = points.min(0) - REACH - CLOSE - 2 * VOXEL
    shape = np.ceil((points.max(0) + REACH + CLOSE + 2 * VOXEL - lo) / VOXEL).astype(int)
    grid = np.stack(np.meshgrid(*[np.arange(n) for n in shape], indexing="ij"), -1) * VOXEL + lo
    dist, near = cKDTree(points).query(grid.reshape(-1, 3))
    dist, label = dist.reshape(shape), owner[near].reshape(shape)

    # Fill the gaps between branches, one lung at a time so the two never join.
    ids = list(SEGMENTS)
    is_right = np.array([s.startswith("R") for s in ids])[label]
    lung = np.zeros(shape, bool)
    for side in (is_right, ~is_right):
        near_side = (dist < REACH) & side
        grown = ndimage.distance_transform_edt(~near_side, sampling=VOXEL) <= CLOSE
        lung |= (ndimage.distance_transform_edt(grown, sampling=VOXEL) > CLOSE) & side
    for i, seg in enumerate(ids):
        mask = lung & (label == i)
        part, n = ndimage.label(mask)
        mask = part == 1 + np.argmax(ndimage.sum(mask, part, range(1, n + 1)))
        v, f, _, _ = marching_cubes(ndimage.gaussian_filter(mask.astype(float), 0.8), 0.5)
        region = trimesh.Trimesh(v * VOXEL + lo, f, process=True)
        region = max(region.split(only_watertight=True), key=lambda m: abs(m.volume))
        trimesh.smoothing.filter_taubin(region, iterations=12)
        region.fix_normals()
        add(f"region_{seg}", region)

    Path(out).parent.mkdir(parents=True, exist_ok=True)
    Path(out).write_bytes(scene.export(file_type="glb", include_normals=True))
    for n in scene.graph.nodes_geometry:
        g = scene.geometry[n]
        print(f"{n:16s} faces {len(g.faces):6d}" + (f"  {abs(g.volume) / 1000:6.0f} mL" if n[0] == "r" else ""))


if __name__ == "__main__":
    main(*sys.argv[1:3])
