"""Build app/public/data/vessels.glb: the pulmonary arteries and veins that belong to the tree in model.glb.

Usage: build_vessels.py <BodyParts3D folder, as for build_model.py> <out.glb>
Needs numpy, scipy, scikit-image, scikit-learn, trimesh, fast-simplification.
Data: BodyParts3D, (c) The Database Center for Life Science, CC Attribution 4.0 International.

Every mesh comes from the source; nothing is drawn in. BodyParts3D 4.0 has no artery for RB7: it is missing here
as well. Same position and axes as model.glb. Build lungs.glb first: it is read from the output folder.

Veins run between segments, but the source gives each to one. A piece that runs along the border of two segments
of lungs.glb is therefore named after both: vein_RB4__RB5. Those borders are estimates. All other pieces keep the
segment the source gives them.
"""
import sys
from pathlib import Path

import fast_simplification
import numpy as np
import trimesh
from scipy.spatial import cKDTree

from build_lungs import LOBES, misplaced
from build_model import SEGMENTS, TRUNKS, read_obj

ARTERIES = {
    "RB1": "68662 68665", "RB2": "68670 68673", "RB3": "68677 68683 8620", "RB4": "68690 68691", "RB5": "68693 68694",
    "RB6": "68706 68709 68712", "RB8": "68723 68725", "RB9": "68728", "RB10": "68735 68738 68741",
    "LB1_2": "8634 8635", "LB3": "13279", "LB4": "8639", "LB5": "8640", "LB6": "8642", "LB7_8": "8644 8645", "LB9": "8646", "LB10": "8647"}
VEINS = {
    "RB1": "8681 68880 68921", "RB2": "8663", "RB3": "8662 68926 68928", "RB4": "68944 68945", "RB5": "68982 68983",
    "RB6": "8670", "RB7": "9422", "RB8": "8673", "RB9": "9425", "RB10": "9428",
    "LB1_2": "9437 9438", "LB3": "8667", "LB4": "8668", "LB5": "8669", "LB7_8": "8678", "LB9": "9450", "LB10": "9451"}
# Named "Left posterior segmental vein" (LB1+2) in the source, but they join the inferior pulmonary vein and run
# beside the LB6 bronchus in LS6: they are the vein of LB6. Likewise two pieces named "Right medial basal segmental
# vein" run in RS6, 6 to 10 mm from the RB6 bronchus and far from RB7.
RENAMED = {"FJ2939": "LB6", "FJ2940": "LB6", "FJ2941": "LB6", "FJ2942": "LB6", "FJ2943": "LB6",
           "FJ3054": "RB6", "FJ3055": "RB6"}
NEAR, SHARE = 5.0, 0.4  # a vein is shared when this part of it lies within NEAR mm of both segments
# Central vessels: only the mesh that carries the code itself, without the branches listed under it
CENTRAL = {"artery_trunk": "8612", "artery_right": "50872 68197", "artery_left": "50873",
           "vein_right_superior": "49914", "vein_right_inferior": "49911", "vein_left_superior": "49916", "vein_left_inferior": "49913"}
SEG = list(SEGMENTS)
FACES = 70000  # for the whole file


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


def main(folder, out):
    folder = Path(folder)
    files = {p.stem: p for p in folder.rglob("*.obj")}
    by_id, by_name = {}, {}
    for line in next(folder.rglob("*element_parts.txt")).read_text(encoding="utf8").splitlines()[1:]:
        cid, name, element = line.split("\t")
        by_id.setdefault(cid, []).append(element)
        by_name.setdefault(name, []).append(element)
    trachea = read_obj(files[TRUNKS["trunk_trachea"]]).vertices
    carina = trachea[trachea[:, 2] < trachea[:, 2].min() + 3].mean(0)
    stray = misplaced(files, by_id, by_name, carina)

    def own(element, code):
        return f"Concept ID : FMA{code}\n" in files[element].read_text(encoding="utf8")[:900]

    parts = {}
    for kind, table, word in (("artery", ARTERIES, "arter"), ("vein", VEINS, "vein")):
        for s in SEGMENTS:
            elements = list(dict.fromkeys(e for c in table.get(s, "").split() for e in by_id[f"FMA{c}"] if e not in stray))
            assert all(word in files[e].read_text(encoding="utf8")[:900].lower() for e in elements), (kind, s)
            if elements:
                parts[f"{kind}_{s}"] = elements
    # ---- correct names, check them against the central vein each piece joins, and find the shared veins
    app = lambda p: np.column_stack([p[:, 0], p[:, 2], -p[:, 1]])
    np.random.seed(0)
    owner = {e: RENAMED.get(e, n[5:]) for n, p in parts.items() if n.startswith("vein") for e in p}
    centres = {e: n for n, c in CENTRAL.items() if n.startswith("vein") for e in by_id[f"FMA{c}"] if own(e, c)}
    points = {e: app(read_obj(files[e]).sample(1500, seed=0) - carina) for e in [*owner, *centres]}
    lead = joins(list(owner), centres, points)
    for e, s in owner.items():
        lower = s in ("RB6", "RB7", "RB8", "RB9", "RB10", "LB6", "LB7_8", "LB9", "LB10")
        want = f"vein_{'right' if s[0] == 'R' else 'left'}_{'inferior' if lower else 'superior'}"
        assert lead.get(e) == want, f"{e} is named after {s} but joins {lead.get(e)}"
    scene = trimesh.load(Path(out).parent / "lungs.glb")
    lungs = {n[7:]: scene.geometry[scene.graph[n][1]] for n in scene.graph.nodes_geometry}
    face = {s: cKDTree(m.sample(9000, seed=0)) for s, m in lungs.items()}
    parts = {n: p for n, p in parts.items() if n.startswith("artery")}
    for e, s in owner.items():
        q = points[e][::3]
        close = {k: np.where(m.contains(q), 0, face[k].query(q)[0]) < NEAR for k, m in lungs.items() if k[0] == s[0]}
        pairs = {(a, b): (close[a] & close[b]).mean() for m in LOBES.values() for a in m for b in m
                 if a in close and SEG.index(a) < SEG.index(b)}  # never across a fissure
        pair = max(pairs, key=pairs.get)
        name = f"vein_{pair[0]}__{pair[1]}" if pairs[pair] >= SHARE else f"vein_{s}"
        if "__" in name:
            print(f"  {e} (source: {s}) runs between {pair[0]} and {pair[1]}: {pairs[pair]:.0%}")
        parts.setdefault(name, []).append(e)
    for s in SEGMENTS:
        for kind in ("artery", "vein"):
            if not any(n.startswith(kind) and s in n.split("_", 1)[1].split("__") for n in parts):
                print(f"  the source has no {kind} for {s}")
    for name, codes in CENTRAL.items():
        parts[name] = [e for c in codes.split() for e in by_id[f"FMA{c}"] if own(e, c)]
    used = [e for p in parts.values() for e in p]
    assert len(used) == len(set(used)), "a mesh is used twice"

    raw = {n: trimesh.util.concatenate([read_obj(files[e]) for e in p]) for n, p in parts.items()}
    keep = min(1.0, FACES / sum(len(m.faces) for m in raw.values()))
    scene = trimesh.Scene()
    for name, m in raw.items():
        p = m.vertices - carina
        v, f = np.column_stack([p[:, 0], p[:, 2], -p[:, 1]]).astype(np.float32), m.faces
        if keep < 1:
            v, f = fast_simplification.simplify(v, f, target_reduction=1 - keep)
        mesh = trimesh.Trimesh(v, f, process=True)
        mesh.vertex_normals  # make sure smooth normals are exported
        scene.add_geometry(mesh, node_name=name, geom_name=name)
        print(f"{name:20s} {len(parts[name]):2d} meshes {len(mesh.faces):6d} triangles")
    Path(out).write_bytes(scene.export(file_type="glb", include_normals=True))
    print(f"{len(used)} meshes, {Path(out).stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main(*sys.argv[1:3])
