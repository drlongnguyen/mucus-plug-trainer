"""Turn an open CT with an airway outline into the small files the app reads.

Usage: build_scan.py <ct.nii.gz> <airways.nii.gz> <lobes.nii.gz> <names.json> <out folder>
Needs numpy, scipy, scikit-image, nibabel, networkx, pillow. AeroPath files: https://doi.org/10.5281/zenodo.10069289
Lobes: made from the CT with lungmask (https://github.com/JoHof/lungmask), model LTRCLobes filled with R231;
its labels are 1 left upper, 2 left lower, 3 right upper, 4 right middle, 5 right lower.

names.json says which branch carries which name. A name covers its branch and everything beyond it,
until another name starts. "at" is a point on that branch, in mm from the carina (+R, +A, +S).
A trunk may be named at more than one branch. "check" stays null until an experienced reader has looked at
the names; then it is {"by", "date", "confirmed": [...], "held": [...]}. "held" are names the reader did not
doubt but the segment map contradicts. Only "confirmed" segments are taught and scored. "remark" (optional): what a learner should know about this scan.
Output voxels run x to the patient's left, y to the back, z to the head.
"""
import gzip
import json
import sys
from pathlib import Path

import networkx as nx
import nibabel as nib
import numpy as np
from scipy import ndimage
from scipy.spatial import cKDTree

from airway_tree import branches, build_tree, load_mask
from light import TONES, pack

SEGMENTS = [f"RB{i}" for i in range(1, 11)] + ["LB1+2", "LB3", "LB4", "LB5", "LB6", "LB7+8", "LB9", "LB10"]
TRUNKS = {"trachea": "Trachea", "right_main": "Right main bronchus", "right_upper": "Right upper lobe bronchus",
          "intermedius": "Bronchus intermedius", "middle": "Middle lobe bronchus", "right_lower": "Right lower lobe bronchus",
          "right_basal": "Right basal trunk", "left_main": "Left main bronchus", "left_upper": "Left upper lobe bronchus",
          "upper_division": "Upper division bronchus", "lingular": "Lingular bronchus",
          "left_lower": "Left lower lobe bronchus", "left_basal": "Left basal trunk",
          "right_9_10": "Common stem of RB9 and RB10"}
OPTIONAL = {"trachea", "right_9_10"}  # not every patient has this stem; the trachea needs no entry
LOBES = {3: ("RB1", "RB2", "RB3"), 4: ("RB4", "RB5"), 5: ("RB6", "RB7", "RB8", "RB9", "RB10"),
         1: ("LB1+2", "LB3", "LB4", "LB5"), 2: ("LB6", "LB7+8", "LB9", "LB10")}
UNNAMED = 200
SLICE, MARGIN = 0.75, 12.0  # mm


def smooth(p, n=5):
    """Moving average along a centreline; the ends stay put."""
    if len(p) < 3:
        return p
    out = p.copy()
    for i in range(1, len(p) - 1):
        k = min(n, i, len(p) - 1 - i)
        out[i] = p[i - k:i + k + 1].mean(0)
    return out


def tidy(lobes, spacing):
    """The lobe finder works slice by slice: drop thin slivers and smooth the steps between slices."""
    lungs = ndimage.binary_opening(lobes > 0, iterations=2)
    lab, _ = ndimage.label(lungs)
    size = np.bincount(lab.ravel())
    size[0] = 0
    lungs = (size > 0.05 * size.max())[lab]
    best, out = np.zeros(lobes.shape, np.float32), np.zeros(lobes.shape, np.uint8)
    for k in LOBES:
        v = ndimage.gaussian_filter((lobes == k).astype(np.float32), 1.5 / np.array(spacing))
        out[v > best] = k
        best = np.maximum(best, v)
    out[~lungs] = 0
    for k in LOBES:  # one piece per lobe
        lab, _ = ndimage.label(out == k)
        out[(lab > 0) & (lab != 1 + np.argmax(np.bincount(lab.ravel())[1:]))] = 0
    near = ndimage.distance_transform_edt(out == 0, return_distances=False, return_indices=True)
    return np.where(lungs, out[tuple(near)], 0).astype(np.uint8)


def divide(lobes, seeds, spacing):
    """Give every point of a lobe to the nearest segmental bronchus of that lobe. An estimate: the true
    borders follow the veins between segments. seeds: {segment number: centreline points in voxels}."""
    out = np.zeros(lobes.shape, np.uint8)
    for lobe, members in LOBES.items():
        box = ndimage.find_objects((lobes == lobe).astype(np.uint8))[0]
        inside = lobes[box] == lobe
        numbers = [SEGMENTS.index(s) + 1 for s in members]
        pts = np.vstack([seeds[n] for n in numbers]) - [b.start for b in box]
        whose = np.concatenate([np.full(len(seeds[n]), n) for n in numbers])
        vox = np.argwhere(inside)
        part = np.zeros(inside.shape, np.uint8)
        part[tuple(vox.T)] = whose[cKDTree(pts * spacing).query(vox * spacing, workers=-1)[1]]
        # smooth the borders by a local vote, then give stray islands to their surroundings
        best, vote = np.zeros(inside.shape, np.float32), np.zeros(inside.shape, np.uint8)
        for n in numbers:
            v = ndimage.gaussian_filter((part == n).astype(np.float32), 4 / np.array(spacing))
            vote[v > best] = n
            best = np.maximum(best, v)
        vote[~inside] = 0
        for _ in range(2):
            keep = np.zeros(inside.shape, bool)
            for n in numbers:
                lab, k = ndimage.label(vote == n)
                keep |= lab == 1 + np.argmax(np.bincount(lab.ravel())[1:])
            near = ndimage.distance_transform_edt(~keep, return_distances=False, return_indices=True)
            vote = np.where(inside, vote[tuple(near)], 0).astype(np.uint8)
        out[box][inside] = vote[inside]
    return out


def main(ct_file, airway_file, lobe_file, names_file, out):
    names = json.loads(Path(names_file).read_text())
    mask, img = load_mask(airway_file)
    tree, root, pos, radius = build_tree(mask, img)
    parts = branches(tree, root)
    carina = np.array(names["carina"])

    # ---- give every branch a name
    nodes = np.array([n for b in parts for n in b["nodes"]])
    owner = np.array([b["id"] for b in parts for _ in b["nodes"]])
    finder = cKDTree(pos[nodes])
    start = {}
    for b in names["branches"]:
        gap, i = finder.query(carina + b["at"])
        assert gap < 0.2, f"{b['name']}: no airway at that point"
        assert owner[i] not in start, f"{b['name']}: branch named twice"
        start[owner[i]] = b["name"] or "unnamed"
    given = [x for x in start.values() if x != "unnamed"]
    assert set(SEGMENTS) | set(TRUNKS) - OPTIONAL <= set(given) <= set(SEGMENTS) | set(TRUNKS)
    assert all(given.count(s) == 1 for s in SEGMENTS), "a segment is named twice"
    check = names["check"]
    assert check is None or (check["by"] and check["date"] and set(check["confirmed"]) <= set(SEGMENTS)
                             and not set(check["confirmed"]) & set(check["held"]))
    code = {**{s: i + 1 for i, s in enumerate(SEGMENTS)}, **{t: 100 + i for i, t in enumerate(TRUNKS)}, "unnamed": UNNAMED}
    name = {}
    for b in parts:  # parents come before children
        name[b["id"]] = start.get(b["id"], "trachea" if b["parent"] is None else name[b["parent"]])

    # ---- output grid
    size = np.array(img.header.get_zooms()[:3], float)
    lobes = np.asarray(nib.as_closest_canonical(nib.load(lobe_file)).dataobj).astype(np.uint8)
    lungs = lobes > 0
    box = ndimage.find_objects(lungs.astype(np.uint8))[0]
    pad = np.ceil(MARGIN / size).astype(int)
    lo = np.maximum([s.start for s in box] - pad, 0)
    hi = np.minimum([s.stop for s in box] + pad, lungs.shape)
    tops = np.argwhere(mask.any((0, 1)))
    hi[2] = min(max(hi[2], tops.max() + 1), lungs.shape[2])
    ct = nib.as_closest_canonical(nib.load(ct_file))
    assert np.allclose(ct.affine, img.affine, atol=1e-2), "CT and airway outline do not line up"
    levels = np.arange(0, hi[2] - lo[2] - 1, SLICE / size[2])
    src = np.asarray(ct.dataobj[lo[0]:hi[0], lo[1]:hi[1], lo[2]:hi[2]], dtype=np.float32)
    below, part = levels.astype(int), (levels % 1).astype(np.float32)
    vol = np.empty((src.shape[0], src.shape[1], len(levels)), np.int16)
    for k, (z, f) in enumerate(zip(below, part)):
        hu = src[:, :, z] * (1 - f) + src[:, :, min(z + 1, src.shape[2] - 1)] * f
        vol[:, :, k] = np.rint(hu)
    del src

    inner = mask[lo[0]:hi[0], lo[1]:hi[1], lo[2]:hi[2]][:, :, np.rint(levels).astype(int)]
    vox = np.argwhere(inner)
    mm = nib.affines.apply_affine(img.affine, np.column_stack([vox[:, 0] + lo[0], vox[:, 1] + lo[1], lo[2] + np.rint(levels)[vox[:, 2]]]))
    air = np.zeros(vol.shape, np.uint8)
    air[tuple(vox.T)] = np.array([code[name[o]] for o in owner])[finder.query(mm)[1]]
    lobes = lobes[lo[0]:hi[0], lo[1]:hi[1], lo[2]:hi[2]][:, :, np.rint(levels).astype(int)]
    vol, air, lobes = vol[::-1, ::-1], air[::-1, ::-1], lobes[::-1, ::-1]  # x to the left, y to the back

    to_voxel = np.linalg.inv(img.affine)

    def grid(p):
        q = nib.affines.apply_affine(to_voxel, np.atleast_2d(p))
        return np.column_stack([hi[0] - 1 - q[:, 0], hi[1] - 1 - q[:, 1], (q[:, 2] - lo[2]) * size[2] / SLICE])

    spacing = [float(size[0]), float(size[1]), SLICE]
    seg = divide(tidy(lobes, spacing), {i + 1: grid(pos[[n for n, o in zip(nodes, owner) if name[o] == s]]) for i, s in enumerate(SEGMENTS)}, spacing)

    # ---- path, steps and quiz points for each segment
    up = dict(nx.bfs_predecessors(tree, root))
    along = nx.single_source_dijkstra_path_length(tree, root, weight="w")
    node_name = {n: name[b["id"]] for b in parts for n in b["nodes"]}
    centre = int(nodes[np.argmin(np.linalg.norm(pos[nodes] - carina, axis=1))])
    first = {v: parts[k]["nodes"][0] for k, v in start.items() if v in SEGMENTS}
    top = centre  # where every path starts: in the trachea, 25 mm above the carina
    while along[centre] - along[top] < 25 and top in up:
        top = up[top]
    segments = []
    for s in SEGMENTS:
        own = [n for n in node_name if node_name[n] == s]
        origin = first[s]
        deep = {n: along[n] - along[origin] for n in own}
        # the widest way on: the end point about 25 mm in with the largest airway
        end = max(own, key=lambda n: min(deep[n], 25) + 4 * radius[n] * (deep[n] > 8))
        line = [end]
        while line[-1] != top:
            line.append(up[line[-1]])
        line = line[::-1]
        labels = [node_name[n] for n in line]
        p = smooth(pos[line])

        def angle(i):
            a, b = p[max(i - 4, 0)], p[min(i + 4, len(p) - 1)]
            return round(float(np.degrees(np.arccos(abs(b[2] - a[2]) / np.linalg.norm(b - a)))))  # 0 = straight through the slice

        steps = [dict(i=2, name="trachea", angle=angle(2))]
        for t in dict.fromkeys(labels):
            at = [i for i, x in enumerate(labels) if x == t]
            if t in TRUNKS and t != "trachea" and len(at) >= 3:
                steps.append(dict(i=at[len(at) // 2], name=t, angle=angle(at[len(at) // 2])))
        own_at = [i for i, x in enumerate(labels) if x == s]
        steps += [dict(i=i, name=s, angle=angle(i)) for i in (own_at[min(4, len(own_at) // 2)], own_at[-1])]

        points = []
        for n in sorted(own, key=lambda n: deep[n]):
            if deep[n] >= 4 and radius[n] >= 0.9 and all(np.linalg.norm(pos[n] - pos[m]) > 6 for m in points):
                points.append(n)
        points = [points[i] for i in np.unique(np.linspace(0, len(points) - 1, min(len(points), 12)).astype(int))]
        segments.append(dict(id=s, unsure=s in names["unsure"], path=np.round(grid(p), 1).tolist(), steps=steps,
                             points=np.rint(grid(pos[points])).astype(int).tolist(),
                             depth=[round(float(deep[n])) for n in points]))

    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    begins = pack(vol, out / "ct.bin")
    for f, a in (("airways.gz", air), ("segments.gz", seg)):
        (out / f).write_bytes(gzip.compress(a.transpose(2, 1, 0).tobytes(), 9, mtime=0))
    meta = dict(id=names["id"], title=names["title"], role=names["role"], source=names["source"], check=names["check"],
                size=list(vol.shape), spacing=[round(float(size[0]), 4), round(float(size[1]), 4), SLICE], tones=TONES, ct=begins,
                carina=np.round(grid(carina)[0], 1).tolist(),
                trunks=[dict(id=t, code=code[t], label=v) for t, v in TRUNKS.items() if t == "trachea" or t in given], segments=segments)
    (out / "meta.json").write_text(json.dumps(meta, separators=(",", ":")))
    print(names["id"], vol.shape, {f.name: f"{f.stat().st_size / 1e6:.1f} MB" for f in out.iterdir()})


if __name__ == "__main__":
    main(*sys.argv[1:6])
