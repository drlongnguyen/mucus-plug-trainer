"""Build app/public/data/vessels.glb: the pulmonary arteries and veins that belong to the tree in model.glb.

Usage: build_vessels.py <BodyParts3D folder, as for build_model.py> <out.glb>
Needs numpy, scipy, scikit-image, scikit-learn, trimesh, fast-simplification.
Data: BodyParts3D, (c) The Database Center for Life Science, CC Attribution 4.0 International.

Every vessel comes from the source; nothing is drawn in. BodyParts3D 4.0 has no artery for RB7: it is missing here
as well. Same position and axes as model.glb. 
The source gives 190 separate pieces. build_heart.py joins all arteries with the right ventricle and all veins with the
left atrium into one smooth surface each (see blend.py) and leaves these two skins in the source folder. Here they are
only cut and named. So the order is: build_model.py, build_heart.py, build_lungs.py, build_vessels.py.

Veins run between segments, but the source gives each to one. A piece that runs along the border of two segments
of lungs.glb is therefore named after both: vein_RB4__RB5. Those borders are estimates. All other pieces keep the
segment the source gives them.
"""
import sys
from pathlib import Path

import numpy as np
import trimesh
from scipy.spatial import cKDTree

from blend import named, share_out
from build_heart import ARTERIES, SKINS, VEINS, central, segmental
from build_lungs import LOBES, Body
from build_model import CENTRAL, SEGMENTS, read_obj

# Named "Left posterior segmental vein" (LB1+2) in the source, but they join the inferior pulmonary vein and run
# beside the LB6 bronchus in LS6: they are the vein of LB6. Likewise two pieces named "Right medial basal segmental
# vein" run in RS6, 6 to 10 mm from the RB6 bronchus and far from RB7.
RENAMED = {"FJ2939": "LB6", "FJ2940": "LB6", "FJ2941": "LB6", "FJ2942": "LB6", "FJ2943": "LB6",
           "FJ3054": "RB6", "FJ3055": "RB6"}
# The source has no vein for RB7, so no piece gets its name either, even where one runs along the border of RS7.
APART = {("LB3", "LB5"), ("RB8", "RB10"), ("RB6", "RB7"), ("RB7", "RB8"), ("RB7", "RB9"), ("RB7", "RB10")}  # S4 and S9 lie between them; they come close only at the root of the lingula and at the base
NEAR, SHARE = 5.0, 0.4  # a vein is shared when this part of it lies within NEAR mm of both segments
SEG = list(SEGMENTS)


def joins(veins, centres, points):
    """Which central vein does each piece lead to? Follows pieces that touch."""
    tree = {e: cKDTree(points[e]) for e in [*veins, *centres]}
    found, todo = dict(centres), list(centres)
    while todo:
        a = todo.pop(0)
        for b in veins:
            if b not in found and tree[a].query(points[b])[0].min() < 2.5:
                found[b] = found[a]
                todo.append(b)
    return found


def without_crumbs(made):
    """Joining can leave a crumb that touches nothing: one lay beside the heart, 4 mm away from every vessel, and counted as RV2."""
    out = {}
    for name, m in made.items():
        rest = cKDTree(np.vstack([made[n].vertices for n in made if n != name]))
        place = np.unique(m.vertices.round(4), axis=0, return_inverse=True)[1].ravel()
        joined = trimesh.Trimesh(np.zeros((place.max() + 1, 3)), place[m.faces], process=False)
        keep = np.ones(len(m.faces), bool)
        for c in trimesh.graph.connected_components(joined.face_adjacency, nodes=np.arange(len(m.faces))):
            if m.area_faces[c].sum() < 30 and len(c) < len(m.faces) / 2 and rest.query(m.vertices[np.unique(m.faces[c])])[0].min() > 2:
                print(f"  {name}: a crumb of {m.area_faces[c].sum():.0f} mm2 left out")
                keep[c] = False
        used, f = np.unique(m.faces[keep], return_inverse=True)
        out[name] = trimesh.Trimesh(m.vertices[used], f.reshape(-1, 3), vertex_normals=m.vertex_normals[used], process=False)
    return out


def main(folder, out):
    body = Body(folder)
    parts = segmental(body)
    # ---- correct names, check them against the central vein each piece joins, and find the shared veins
    app = lambda p: np.column_stack([p[:, 0], p[:, 2], -p[:, 1]])
    np.random.seed(0)
    owner = {e: RENAMED.get(e, n[5:]) for n, p in parts.items() if n.startswith("vein") for e in p}
    centres = {e: n for n in CENTRAL if n.startswith("vein") for e in central(body, n)}
    points = {e: app(read_obj(body.files[e]).sample(1500, seed=0) - body.carina) for e in [*owner, *centres]}
    lead = joins(list(owner), centres, points)
    for e, s in owner.items():
        lower = s in ("RB6", "RB7", "RB8", "RB9", "RB10", "LB6", "LB7_8", "LB9", "LB10")
        want = f"vein_{'right' if s[0] == 'R' else 'left'}_{'inferior' if lower else 'superior'}"
        assert lead.get(e) == want, f"{e} is named after {s} but joins {lead.get(e)}"
    lungs = {n[7:]: m for n, m in named(Path(out).parent / "lungs.glb").items()}
    face = {s: cKDTree(m.sample(9000, seed=0)) for s, m in lungs.items()}
    parts = {n: p for n, p in parts.items() if n.startswith("artery")}
    for e, s in owner.items():
        q = points[e][::3]
        close = {k: np.where(m.contains(q), 0, face[k].query(q)[0]) < NEAR for k, m in lungs.items() if k[0] == s[0]}
        pairs = {(a, b): (close[a] & close[b]).mean() for m in LOBES.values() if s in m for a in m for b in m
                 if a in close and SEG.index(a) < SEG.index(b) and (a, b) not in APART}  # in the lobe it is named after, never across a fissure
        pair = max(pairs, key=pairs.get)
        name = f"vein_{pair[0]}__{pair[1]}" if pairs[pair] >= SHARE else f"vein_{s}"
        if "__" in name:
            print(f"  {e} (source: {s}) runs between {pair[0]} and {pair[1]}: {pairs[pair]:.0%}")
        parts.setdefault(name, []).append(e)
    for s in SEGMENTS:
        for kind in ("artery", "vein"):
            if not any(n.startswith(kind) and s in n.split("_", 1)[1].split("__") for n in parts):
                print(f"  the source has no {kind} for {s}")
    for name in CENTRAL:
        parts[name] = central(body, name)
    used = [e for p in parts.values() for e in p]
    assert len(used) == len(set(used)), "a mesh is used twice"


    made = {}
    for kind, chamber in (("artery", "heart_right_ventricle"), ("vein", "heart_left_atrium")):
        skin = np.load(Path(folder) / SKINS[kind])
        names = {chamber: chamber, **{e: n for n, p in parts.items() for e in p}}
        made |= share_out(skin["points"], skin["triangles"], skin["direction"], skin["pieces"].tolist(), skin["claim"], names, chamber)
    made = without_crumbs(made)
    scene = trimesh.Scene()
    for name in parts:
        scene.add_geometry(made[name], node_name=name, geom_name=name)
        print(f"{name:20s} {len(parts[name]):2d} meshes {len(made[name].faces):6d} triangles")
    Path(out).write_bytes(scene.export(file_type="glb", include_normals=True))
    print(f"{len(used)} meshes, {Path(out).stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main(*sys.argv[1:3])
