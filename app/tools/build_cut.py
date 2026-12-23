"""Build app/public/cut: the real CT slices of the horizontal cut in Explore.

Usage: build_cut.py <ct.nii.gz> <lobes.nii.gz> <total.nii.gz> <lung_vessels.nii.gz> <prepared scan, e.g. app/public/scans/aeropath-4> <out folder>
<lobes>: the file build_scan.py was run with; it tells where the prepared scan lies in the full one.
<total>, <lung_vessels>: TotalSegmentator 2.16 (Apache 2.0), tasks of that name, option --ml, run on this computer.
Needs numpy, scipy, nibabel, trimesh, pillow. Segments and airway names come from the prepared scan; nothing is drawn by hand.

ct.bin: one WebP picture for each slice. labels.bin: for each slice, packed with gzip, first the part, then the lung segment of every point.
meta.json: where each slice begins, names of the parts, where to write the segment names, how CT levels fit those of the 3D model.
"""
import gzip
import io
import json
import sys
from pathlib import Path

import nibabel as nib
import numpy as np
import trimesh
from PIL import Image
from scipy import ndimage

STEP = 1.0  # mm between two slices; each is the mean of the thin slices in it
MARGIN = 12.0  # mm, as in build_scan.py
# Grey values: 6 HU a step in the lung, 5 HU in soft tissue, so that both windows look smooth. js/ctcut.js reads them back.
TONES = [[-1000, 0], [-190, 135], [410, 255]]
SEGMENTS = ["RB1", "RB2", "RB3", "RB4", "RB5", "RB6", "RB7", "RB8", "RB9", "RB10", "LB1+2", "LB3", "LB4", "LB5", "LB6", "LB7+8", "LB9", "LB10"]
# names of the large bronchi: prepared scan -> app
LARGE = {"middle": "middle_lobe", "upper_division": "left_upper_division", "lingular": "lingula"}
SIDES = {"left": "Left", "right": "Right"}
TOTAL = {"heart": "Heart", "atrial_appendage_left": "Left atrial appendage", "aorta": "Aorta", "superior_vena_cava": "Superior vena cava",
         "inferior_vena_cava": "Inferior vena cava", "brachiocephalic_trunk": "Brachiocephalic artery", "pulmonary_vein": "Pulmonary vein",
         "esophagus": "Oesophagus", "thyroid_gland": "Thyroid gland", "liver": "Liver", "stomach": "Stomach", "spleen": "Spleen", "colon": "Colon", "pancreas": "Pancreas",
         "sternum": "Sternum", "costal_cartilages": "Rib cartilage", "spinal_cord": "Spinal cord",
         **{f"brachiocephalic_vein_{s}": f"{S} brachiocephalic vein" for s, S in SIDES.items()}, **{f"common_carotid_artery_{s}": f"{S} common carotid artery" for s, S in SIDES.items()},
         **{f"subclavian_artery_{s}": f"{S} subclavian artery" for s, S in SIDES.items()}, **{f"kidney_{s}": f"{S} kidney" for s, S in SIDES.items()},
         **{f"scapula_{s}": f"{S} shoulder blade" for s, S in SIDES.items()}, **{f"clavicula_{s}": f"{S} collarbone" for s, S in SIDES.items()},
         **{f"rib_{s}_{n}": f"{S} rib {n}" for s, S in SIDES.items() for n in range(1, 13)}, **{f"vertebrae_{v}": f"Vertebra {v}" for v in ["C7", *(f"T{n}" for n in range(1, 13)), "L1"]}}
RED = {"aorta", "brachiocephalic_trunk", "common_carotid_artery_left", "common_carotid_artery_right", "subclavian_artery_left", "subclavian_artery_right"}
BLUE = {"superior_vena_cava", "inferior_vena_cava", "brachiocephalic_vein_left", "brachiocephalic_vein_right"}
HEART = {"heart", "atrial_appendage_left"}


def main(ct_file, lobe_file, total_file, vessel_file, scan, out):
    scan, out = Path(scan), Path(out)
    meta = json.loads((scan / "meta.json").read_text())
    ct = nib.as_closest_canonical(nib.load(ct_file))
    size = np.array(ct.header.get_zooms()[:3], float)
    load = lambda f: np.asarray(nib.as_closest_canonical(nib.load(f)).dataobj)[::-1, ::-1].astype(np.uint8)  # x to the left, y to the back
    total, vessels = load(total_file), load(vessel_file)
    lobes = np.asarray(nib.as_closest_canonical(nib.load(lobe_file)).dataobj) > 0
    # the same box as in build_scan.py
    box = ndimage.find_objects(lobes.astype(np.uint8))[0]
    pad = np.ceil(MARGIN / size).astype(int)
    low = np.maximum([s.start for s in box] - pad, 0)
    high = np.minimum([s.stop for s in box] + pad, lobes.shape)
    nx, ny, nz = meta["size"]
    corner = [lobes.shape[0] - high[0], lobes.shape[1] - high[1]]
    assert (high - low)[:2].tolist() == [nx, ny], "this is not the prepared form of that scan"
    prepared = lambda name: np.frombuffer(gzip.decompress((scan / f"{name}.gz").read_bytes()), np.uint8).reshape(nz, ny, nx)
    segment, airway = prepared("segments"), prepared("airways")

    # ---- names of the parts
    from totalsegmentator.map_to_binary import class_map  # only its list of names
    number = {n: i for i, n in class_map["total"].items()}
    parts, table = [], np.zeros(256, np.uint8)

    def part(node, name="", kind="other", **more):
        parts.append({"node": node, "name": name, "kind": kind, **more})
        return len(parts)
    for node, name in TOTAL.items():
        if (total == number[node]).sum() * size.prod() > 200:
            table[number[node]] = part(node, name, "aorta" if node in RED else "vena" if node in BLUE else "heart" if node in HEART else "vein" if node == "pulmonary_vein" else "other")
    artery, vein = part("artery", "Pulmonary artery", "artery"), part("vein", "Pulmonary vein", "vein")
    tubes = np.zeros(256, np.uint8)
    confirmed = meta["check"]["confirmed"]
    for n, s in enumerate(SEGMENTS):
        tubes[n + 1] = part(s, "", "bronchus", id=s, sure=s in confirmed)
    for t in meta["trunks"]:
        tubes[t["code"]] = part(f"trunk_{t['id']}", "", "bronchus", id=LARGE.get(t["id"], t["id"]), sure=True)
    tubes[200] = part("airway", "Small bronchus", "bronchus")

    # ---- slices, from the base upwards
    spacing = meta["spacing"]
    top = min(high[2] * size[2], lobes.shape[2] * size[2])
    levels = np.arange(low[2] * size[2] + STEP / 2, top - STEP / 2, STEP)  # mm from the lowest slice of the full scan
    thin = max(int(round(STEP / size[2])), 1)
    zero = low[2] * size[2] + meta["carina"][2] * spacing[2]
    body = np.zeros(lobes.shape[:2], bool)
    made = []
    for z in levels:
        k = min(int(round(z / size[2] - thin / 2)), lobes.shape[2] - thin)
        hu = np.asarray(ct.dataobj[:, :, k:k + thin], np.float32).mean(2)[::-1, ::-1].T
        lab, n = ndimage.label(ndimage.binary_opening(hu > -350, iterations=2))
        whole = ndimage.binary_fill_holes(lab == 1 + int(np.argmax(ndimage.sum_labels(np.ones_like(lab), lab, range(1, n + 1)))))
        whole = ndimage.binary_dilation(whole, iterations=2)
        body |= whole.T
        m = min(k + thin // 2, lobes.shape[2] - 1)
        seg, air = np.zeros(hu.shape, np.uint8), np.zeros(hu.shape, np.uint8)
        q = int(round((z - low[2] * size[2]) / spacing[2]))
        if 0 <= q < nz:
            at = np.s_[corner[1]:corner[1] + ny, corner[0]:corner[0] + nx]
            seg[at], air[at] = segment[q], airway[q]
        what = table[total[:, :, m].T]
        v = vessels[:, :, m].T
        what[v == 3], what[(v == 4) & (what == 0)] = artery, vein
        what[air > 0] = tubes[air[air > 0]]
        made.append((np.where(whole, hu, -1000), what, seg))
    ys, xs = np.nonzero(body.T)
    y0, y1, x0, x1 = max(ys.min() - 4, 0), min(ys.max() + 5, body.shape[1]), max(xs.min() - 4, 0), min(xs.max() + 5, body.shape[0])

    pictures, labels, begins, starts, spots, areas, tubesize = [], [], [0], [0], [], [], []
    for hu, what, seg in made:
        hu, what, seg = (a[y0:y1, x0:x1] for a in (hu, what, seg))
        tone = np.interp(hu, *zip(*TONES)).round().astype(np.uint8)
        f = io.BytesIO()
        Image.fromarray(tone).convert("RGB").save(f, "WEBP", quality=86, method=6)
        pictures.append(f.getvalue())
        labels.append(gzip.compress(what.tobytes() + seg.tobytes(), 9, mtime=0))
        begins.append(begins[-1] + len(pictures[-1]))
        starts.append(starts[-1] + len(labels[-1]))
        here = []
        count = np.bincount(seg.ravel(), minlength=19)
        for n in range(1, 19):
            if count[n] * size[0] * size[1] < 260:
                continue
            deep = ndimage.distance_transform_edt((seg == n) & (what == 0))
            y, x = np.unravel_index(deep.argmax(), deep.shape)
            if deep[y, x] * size[0] > 3.5:
                here.append([n, int(x), int(y)])
        spots.append(here)
        areas.append(count)
        tubesize.append(np.bincount(what.ravel(), minlength=len(parts) + 1))
    areas, tubesize = np.array(areas), np.array(tubesize)

    # ---- where to look for a segment: a slice that shows much of it and its bronchus; for a large bronchus the slice that shows most of it
    best = {}
    for n, s in enumerate(SEGMENTS):
        a, tube = areas[:, n + 1], tubesize[:, tubes[n + 1]]
        both = np.where(tube > 6, a, 0)
        best[s] = int(np.argmax(both if both.max() > 0.25 * a.max() else a))
    for p_i, p in enumerate(parts):
        if p["node"].startswith("trunk_"):
            best[p["id"]] = int(np.argmax(tubesize[:, p_i + 1]))

    # ---- the middle of the chest: where the trachea lies just above the carina. It tells right from left for vessels outside the lungs
    windpipe = next(i for i, p in enumerate(parts, 1) if p["node"] == "trunk_trachea")
    midline = int(round(np.mean([np.nonzero(what[y0:y1, x0:x1] == windpipe)[1].mean() for z, (_, what, _) in zip(levels - zero, made) if 2 < z < 10])))

    # ---- CT levels against levels of the 3D model, both in mm above the carina
    data = scan.parents[1] / "data"
    mesh = lambda f: (lambda s: {n: s.geometry[s.graph[n][1]] for n in s.graph.nodes_geometry})(trimesh.load(data / f))
    lungs, tree = mesh("lungs.glb"), mesh("model.glb")
    height = (levels - zero).round(2)
    has = np.nonzero(areas[:, 1:].sum(1) > 300)[0]
    code = next(i for i, p in enumerate(parts, 1) if p["node"] == "trunk_middle")
    y = np.vstack([m.vertices for m in lungs.values()])[:, 1]
    fork = tree["trunk_middle_lobe"].vertices[:, 1].max()
    anchors = [[float(height[has[0]]), float(y.min())], [float(height[np.nonzero(tubesize[:, code] > 6)[0].max()]), float(fork)], [0.0, 0.0], [float(height[has[-1]]), float(y.max())]]
    assert all(a[0] < b[0] and a[1] < b[1] for a, b in zip(anchors, anchors[1:])), anchors

    out.mkdir(parents=True, exist_ok=True)
    (out / "ct.bin").write_bytes(b"".join(pictures))
    (out / "labels.bin").write_bytes(b"".join(labels))
    info = {"id": meta["id"], "title": meta["title"], "source": meta["source"], "confirmed": confirmed, "remark": meta["check"].get("remark", ""), "size": [int(x1 - x0), int(y1 - y0), len(levels)], "spacing": [round(float(size[0]), 4), round(float(size[1]), 4), STEP],
            "lowest": float(height[0]), "tones": TONES, "ct": begins, "labels": starts, "parts": parts, "spots": spots, "best": best, "midline": midline, "anchors": [[round(a, 1), round(b, 1)] for a, b in anchors]}
    (out / "meta.json").write_text(json.dumps(info, separators=(",", ":")))
    print(info["size"], "anchors", info["anchors"], "best", {k: round(float(height[v])) for k, v in best.items()})
    print({f.name: round(f.stat().st_size / 1e6, 2) for f in out.iterdir()}, len(parts), "parts")


if __name__ == "__main__":
    main(*sys.argv[1:7])
