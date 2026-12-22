"""Build app/public/data/vessels.glb: the pulmonary arteries and veins that belong to the tree in model.glb.

Usage: build_vessels.py <BodyParts3D folder, as for build_model.py> <out.glb>
Needs numpy, scipy, scikit-image, scikit-learn, trimesh, fast-simplification.
Data: BodyParts3D, (c) The Database Center for Life Science, CC Attribution 4.0 International.

Every mesh comes from the source; nothing is drawn in. BodyParts3D 4.0 has no artery for RB7 and no vein for
LB6: those two are missing here as well. The source gives each vein to one segment, although veins run between
segments. Same position and axes as model.glb.
"""
import sys
from pathlib import Path

import fast_simplification
import numpy as np
import trimesh

from build_lungs import misplaced
from build_model import SEGMENTS, TRUNKS, read_obj

ARTERIES = {
    "RB1": "68662 68665", "RB2": "68670 68673", "RB3": "68677 68683 8620", "RB4": "68690 68691", "RB5": "68693 68694",
    "RB6": "68706 68709 68712", "RB8": "68723 68725", "RB9": "68728", "RB10": "68735 68738 68741",
    "LB1_2": "8634 8635", "LB3": "13279", "LB4": "8639", "LB5": "8640", "LB6": "8642", "LB7_8": "8644 8645", "LB9": "8646", "LB10": "8647"}
VEINS = {
    "RB1": "8681 68880 68921", "RB2": "8663", "RB3": "8662 68926 68928", "RB4": "68944 68945", "RB5": "68982 68983",
    "RB6": "8670", "RB7": "9422", "RB8": "8673", "RB9": "9425", "RB10": "9428",
    "LB1_2": "9437 9438", "LB3": "8667", "LB4": "8668", "LB5": "8669", "LB7_8": "8678", "LB9": "9450", "LB10": "9451"}
# Central vessels: only the mesh that carries the code itself, without the branches listed under it
CENTRAL = {"artery_trunk": "8612", "artery_right": "50872 68197", "artery_left": "50873",
           "vein_right_superior": "49914", "vein_right_inferior": "49911", "vein_left_superior": "49916", "vein_left_inferior": "49913"}
FACES = 70000  # for the whole file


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
            else:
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
