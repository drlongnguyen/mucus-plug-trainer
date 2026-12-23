"""Build the reading cases of the CT tab from public LIDC-IDRI scans and the published marks of their mucus plugs. The cases: reading_cases.json.

Usage: build_reading.py <folder> <folder of the app's scans> [case ...]
<folder> holds, for each patient number: <number>.npz (fetch_lidc.py), <number>_lobes.nii.gz (TotalSegmentator, see there), and the folder ground_truth from
https://github.com/miscelllaneous/MucusPlugDetector (MIT licence). A case without marks: the readers of that study found no plug.
The folder of the app's scans must hold aeropath-4 and aeropath-7; the cases are written beside them.
Needs numpy, scipy, nibabel, scikit-image, pillow. Scans: LIDC-IDRI, https://doi.org/10.7937/K9/TCIA.2015.LO9QL9SX (CC BY 3.0).

ct.bin: one WebP picture for each slice, from the feet upwards. lobes.gz: for every point the lobe (1 to 5), plus 8 where the point lies within 2 cm of ribs or
diaphragm; plugs there do not count. meta.json: sizes and the key.
"""
import gzip
import json
import sys
from pathlib import Path

import nibabel as nib
import numpy as np
from scipy import ndimage
from scipy.spatial import cKDTree
from skimage.morphology import convex_hull_image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from light import TONES, pack

LOBES = ["RUL", "RML", "RLL", "LUL", "LLL"]
TOTAL = {"lung_upper_lobe_right": 1, "lung_middle_lobe_right": 2, "lung_lower_lobe_right": 3, "lung_upper_lobe_left": 4, "lung_lower_lobe_left": 5}
BELLY = ("liver", "spleen", "stomach", "colon")
SEGMENTS = ["RB1", "RB2", "RB3", "RB4", "RB5", "RB6", "RB7", "RB8", "RB9", "RB10", "LB1+2", "LB3", "LB4", "LB5", "LB6", "LB7+8", "LB9", "LB10"]
OF_LOBE = {1: (1, 2, 3), 2: (4, 5), 3: (6, 7, 8, 9, 10), 4: (11, 12, 13, 14), 5: (15, 16, 17, 18)}
EDGE = 20.0  # mm, the rule of Dunican et al.
MARGIN = 9.0  # mm around the lungs
NEAR = 6.0  # mm around a plug in which its lobe is looked up


def atlas(folder):
    """The two scans with confirmed names: points of each lobe with their segment."""
    out = []
    for a in ("aeropath-4", "aeropath-7"):
        meta = json.loads((Path(folder) / a / "meta.json").read_text())
        nx, ny, nz = meta["size"]
        seg = np.frombuffer(gzip.decompress((Path(folder) / a / "segments.gz").read_bytes()), np.uint8).reshape(nz, ny, nx)[::3, ::3, ::3]
        z, y, x = np.nonzero(seg)
        points, own = np.column_stack([x, y, z]) * 3 * np.array(meta["spacing"]), seg[z, y, x]
        out.append({lobe: (cKDTree(relative(points[np.isin(own, s)])(points[np.isin(own, s)])), own[np.isin(own, s)]) for lobe, s in OF_LOBE.items()})
    return out


def relative(points):
    """Place within a lobe, from 0 to 1 along each direction."""
    low, high = np.percentile(points, (1, 99), axis=0)
    return lambda p: (np.atleast_2d(p) - low) / (high - low)


def near_the_edge(lobes, belly, sp):
    """Lung within EDGE of ribs or diaphragm. Between the lungs lies the mediastinum, which does not count as an edge."""
    few = np.maximum(np.round(2.0 / sp).astype(int), 1)
    small, organs = (lobes > 0)[::few[0], ::few[1], ::few[2]], belly[::few[0], ::few[1], ::few[2]]
    chest = np.stack([convex_hull_image(small[:, :, k]) if small[:, :, k].sum() > 9 else small[:, :, k] for k in range(small.shape[2])], 2)
    chest &= ~ndimage.binary_dilation(organs) | small
    deep = ndimage.distance_transform_edt(np.pad(chest, 1), sampling=sp * few)[1:-1, 1:-1, 1:-1]
    return deep, few


def build(name, case, folder, maps, out):
    number = case["patient"][-4:]
    d = np.load(folder / f"{number}.npz")
    hu, sp = d["v"], d["sp"]
    from totalsegmentator.map_to_binary import class_map  # only its list of names
    code_of = {n: i for i, n in class_map["total"].items()}
    total = np.asarray(nib.load(folder / f"{number}_lobes.nii.gz").dataobj).astype(np.uint8)
    lobes = np.zeros_like(total)
    for n, code in TOTAL.items():
        lobes[total == code_of[n]] = code
    belly = np.isin(total, [code_of[b] for b in BELLY])
    plugs = np.zeros(hu.shape, np.uint8)
    if case["marks"]:  # stored with the slices from head to feet
        mask = np.asarray(nib.load(folder / "ground_truth" / f"{case['marks']}_original.nii.gz").dataobj)[:, :, ::-1] > 0
        assert mask.shape == hu.shape, "the marks belong to another scan"
        plugs, n = ndimage.label(mask, np.ones((3, 3, 3)))
        assert np.mean(lobes[mask] > 0) > 0.8, "the marks do not lie in the lungs"

    pad = np.ceil(MARGIN / sp).astype(int)
    box = ndimage.find_objects((lobes > 0).astype(np.uint8))[0]
    cut = tuple(slice(max(s.start - p, 0), min(s.stop + p, n)) for s, p, n in zip(box, pad, hu.shape))
    hu, lobes, belly, plugs = (a[cut] for a in (hu, lobes, belly, plugs))
    if sp[2] < 0.65:  # two thin slices make one: less noise, half the size
        even = hu.shape[2] // 2 * 2
        hu = (hu[:, :, 0:even:2].astype(np.float32) + hu[:, :, 1:even:2]) / 2
        lobes, belly = lobes[:, :, 0:even:2], belly[:, :, 0:even:2]
        plugs = np.maximum(plugs[:, :, 0:even:2], plugs[:, :, 1:even:2])
        sp = sp * [1, 1, 2]

    deep, few = near_the_edge(lobes, belly, sp)
    full = ndimage.zoom(deep, np.array(hu.shape) / deep.shape, order=1, mode="nearest", grid_mode=True)
    code = lobes + 8 * ((lobes > 0) & (full < EDGE)).astype(np.uint8)

    place = {lobe: relative(np.argwhere(lobes == lobe)[::97] * sp) for lobe in range(1, 6)}
    key = []
    for i in range(1, plugs.max() + 1):
        voxels = np.argwhere(plugs == i)
        if not len(voxels):
            continue
        middle = voxels.mean(0)
        middle = voxels[np.argmin(np.linalg.norm((voxels - middle) * sp, axis=1))]
        reach = np.ceil(NEAR / sp).astype(int)
        around = lobes[tuple(slice(max(c - r, 0), c + r + 1) for c, r in zip(middle, reach))]
        share = np.bincount(around[around > 0], minlength=6) / (around > 0).sum()
        here = [int(lobe) for lobe in np.argsort(-share) if share[lobe] > 0.25]  # beside a fissure two lobes are possible
        guess = []
        for lobe in here:
            for tree, own in (m[lobe] for m in maps):
                near = own[tree.query(place[lobe](middle * sp), k=25)[1][0]]
                guess.append(SEGMENTS[np.bincount(near).argmax() - 1])
        key.append({"at": middle.tolist(), "lobes": [LOBES[lobe - 1] for lobe in here], "guess": sorted(set(guess), key=SEGMENTS.index), "volume": round(float(len(voxels) * sp.prod()), 1),
                    "edge": round(float(full[tuple(middle)])), "voxels": voxels.tolist()})
    key.sort(key=lambda p: -p["at"][2])  # from top to base

    out.mkdir(parents=True, exist_ok=True)
    begins = pack(hu, out / "ct.bin")
    (out / "lobes.gz").write_bytes(gzip.compress(code.transpose(2, 1, 0).tobytes(), 9, mtime=0))
    meta = {"id": name, "role": "read", "size": list(hu.shape), "spacing": [round(float(s), 4) for s in sp], "tones": TONES, "ct": begins,
            "source": {"text": "LIDC-IDRI (CC BY 3.0)", "url": "https://doi.org/10.7937/K9/TCIA.2015.LO9QL9SX", "uid": str(d["uid"]), "name": case["patient"]}, "key": key}
    (out / "meta.json").write_text(json.dumps(meta, separators=(",", ":")))
    print(name, meta["size"], meta["spacing"], {f.name: round(f.stat().st_size / 1e6, 2) for f in out.iterdir()}, "plugs", [(p["lobes"], p["guess"], p["edge"]) for p in key])


def main(folder, scans, *only):
    maps = atlas(scans)
    for name, case in json.loads((Path(__file__).parent / "reading_cases.json").read_text()).items():
        if not only or name in only:
            build(name, case, Path(folder), maps, Path(scans) / name)


if __name__ == "__main__":
    main(*sys.argv[1:])
