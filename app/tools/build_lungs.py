"""Build app/public/data/lungs.glb: the 18 lung segments and their bronchi from a prepared CT scan.

Usage: build_lungs.py <scan folder made by build_scan.py> <out.glb>
Needs numpy, scipy, scikit-image, trimesh, fast-simplification.
Axes as in model.glb: +X patient's left, +Y up, +Z front; millimetres from the carina.
"""
import gzip
import json
import sys
from pathlib import Path

import fast_simplification
import numpy as np
import trimesh
from scipy import ndimage
from skimage.measure import marching_cubes


def surface(mask, spacing, carina, blur, level, faces, step=1):
    """A smooth closed surface around a mask, with about `faces` triangles."""
    box = ndimage.find_objects(mask.astype(np.uint8))[0]
    start = np.array([b.start for b in box])
    m = np.pad(mask[box][::step, ::step, ::step].astype(np.float32), 4)
    v, f, _, _ = marching_cubes(ndimage.gaussian_filter(m, blur), level)
    v = ((v - 4) * step + start - carina) * spacing
    mesh = trimesh.Trimesh(np.column_stack([v[:, 0], v[:, 2], -v[:, 1]]), f, process=True)
    if len(mesh.faces) > faces:
        v, f = fast_simplification.simplify(mesh.vertices.astype(np.float32), mesh.faces, target_count=faces)
        mesh = trimesh.Trimesh(v, f, process=True)
    mesh.fix_normals()
    return mesh


def main(folder, out):
    folder = Path(folder)
    meta = json.loads((folder / "meta.json").read_text())
    read = lambda f: np.frombuffer(gzip.decompress((folder / f).read_bytes()), np.uint8).reshape(meta["size"][::-1]).transpose(2, 1, 0)
    seg, air = read("segments.gz"), read("airways.gz")
    spacing, carina = np.array(meta["spacing"]), np.array(meta["carina"])
    scene = trimesh.Scene()

    def add(name, mesh):
        mesh.vertex_normals  # make sure smooth normals are exported
        scene.add_geometry(mesh, node_name=name, geom_name=name)

    add("trunk", surface(air >= 100, spacing, carina, 0.6, 0.45, 9000))
    for i, s in enumerate(meta["segments"]):
        name = s["id"].replace("+", "_")
        add(f"airway_{name}", surface(air == i + 1, spacing, carina, 0.5, 0.3, 2500))
        region = surface(seg == i + 1, spacing, carina, 1.0, 0.5, 5000, step=2)
        region = max(region.split(only_watertight=True), key=lambda m: abs(m.volume))
        if region.volume < 0:  # inside out
            region = trimesh.Trimesh(region.vertices, region.faces[:, ::-1], process=False)
        add(f"region_{name}", region)
    Path(out).write_bytes(scene.export(file_type="glb", include_normals=True))
    for n in scene.graph.nodes_geometry:
        g = scene.geometry[n]
        print(f"{n:14s} faces {len(g.faces):5d}" + (f"  {abs(g.volume) / 1000:5.0f} mL" if n[0] == "r" else ""))


if __name__ == "__main__":
    main(*sys.argv[1:3])
