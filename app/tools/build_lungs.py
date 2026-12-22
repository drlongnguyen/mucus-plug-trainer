"""Build app/public/data/lungs.glb: 18 lung segments that fit the bronchial tree in model.glb.

Usage: build_lungs.py <BodyParts3D folder, as for build_model.py> <out.glb>
Needs numpy, scipy, scikit-image, scikit-learn, trimesh, fast-simplification.
Data: BodyParts3D, (c) The Database Center for Life Science, CC Attribution 4.0 International.

BodyParts3D has no lung surface, so the lungs are CONSTRUCTED from the same body: the space inside the
ribs, above the diaphragm, outside the heart, great vessels, spine, trachea and oesophagus.
The two right fissures are flat surfaces between the branches of the lobes, with the slope found on CT and set
at rib landmarks; the left one is the smooth surface that best separates bronchi and arteries. Inside a lobe, each
point goes to the segment whose bronchi or arteries are nearest, guided by the arrangement shown in anatomical
atlases where the model has too few branches to decide. Everything here is an illustration.
"""
import sys
from pathlib import Path

import fast_simplification
import numpy as np
import trimesh
from scipy import ndimage
from scipy.spatial import cKDTree
from skimage.measure import marching_cubes
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import PolynomialFeatures, StandardScaler

from build_model import SEGMENTS, TRUNKS, read_obj

WHOLE = {"RB1": ["FMA7338"], "RB2": ["FMA7339"], "RB3": ["FMA7359"], "RB4": ["FMA7361"], "RB5": ["FMA7360"],
         "RB6": ["FMA7366"], "RB7": ["FMA7365"], "RB8": ["FMA7364"], "RB9": ["FMA7363"], "RB10": ["FMA7362"],
         "LB1_2": ["FMA7385", "FMA7386"], "LB3": ["FMA7373"], "LB4": ["FMA7374"], "LB5": ["FMA7375"],
         "LB6": ["FMA7376"], "LB7_8": ["FMA7377", "FMA7378"], "LB9": ["FMA7379"], "LB10": ["FMA7380"]}
LOBES = {"RUL": ("RB1", "RB2", "RB3"), "RML": ("RB4", "RB5"), "RLL": ("RB6", "RB7", "RB8", "RB9", "RB10"),
         "LUL": ("LB1_2", "LB3", "LB4", "LB5"), "LLL": ("LB6", "LB7_8", "LB9", "LB10")}
CAGE = ["rib cage", "sternum", "thoracic vertebral column"]
MIDDLE = ["aorta", "esophagus", "trachea", "superior vena cava", "pulmonary trunk", "thoracic vertebral column"]
# Below S6 the basal segments stand around the basal trunk, seen from below: degrees from the inner side (0)
# through the front (90), the outer side (180) and the back (270).
SECTORS = {"RB7": (-35, 48), "RB8": (48, 150), "RB9": (150, 225), "RB10": (225, 325),
           "LB7_8": (-25, 138), "LB9": (138, 220), "LB10": (220, 335)}
GAIN = {"LB4": 22.0, "RB7": 10.0, "RB8": 18.0, "LB7_8": 8.0}  # mm: segments with few branches in the model reach this much further
STRAY = 15.0  # mm: a vessel whose middle lies further than this below the diaphragm is misplaced in the source
# Right fissures: allowed slope from the horizontal and direction it falls towards (270 = forwards), in degrees.
# Measured on CT patients AeroPath 7 and 4: horizontal 13 and 9 (towards 280, 258), right oblique 47 and 40
# (252, 256), left oblique 56 and 50; 90% of each lies within 5 to 9 mm of a plane.
HORIZONTAL = (range(0, 10), range(250, 291, 5))  # up to the flatter of the two: steeper lets RS3 reach too low
OBLIQUE = (range(40, 57), range(245, 266, 5))
PERICARDIUM = 5.0  # mm between the heart and the lung
COVER = 24.0  # mm: lung between the chest wall and the sides of the heart
NOTCH = 37.0  # mm from the midline to the left lung where the heart lies behind the 4th and 5th costal cartilages
VOXEL = 2.0  # mm
WALL = 1.0   # mm between the ribs and the lung
AROUND = 9.0   # mm of lung beyond the ends of the branches


def misplaced(files, by_id, by_name, carina):
    """Vessel meshes that the source puts in the wrong place: far below the diaphragm or outside the chest."""
    under = read_obj(files[by_name["diaphragm"][0]]).vertices - carina
    ribs = np.vstack([read_obj(files[e]).vertices for e in by_name["rib cage"]]) - carina
    stray = set()
    for s in SEGMENTS:
        for e in dict.fromkeys(e for c in WHOLE[s] for e in by_id[c]):
            head = files[e].read_text(encoding="utf8")[:900]
            title = head.split("English name :")[1].split("\n")[0].strip()
            if "bronch" in title.lower():
                continue
            c = (read_obj(files[e]).vertices - carina).mean(0)
            over = under[np.hypot(under[:, 0] - c[0], under[:, 1] - c[1]) < 8]
            low = len(over) and c[2] < over[:, 2].max() - STRAY
            outside = (c < ribs.min(0)).any() or (c > ribs.max(0)).any() or (c[0] < 0) != (s[0] == "R")
            if low or outside:
                stray.add(e)
                print(f"  left out: {e} {title} ({s}), middle at x {c[0]:.0f}, y {c[1]:.0f}, z {c[2]:.0f} mm,",
                      f"{over[:, 2].max() - c[2]:.0f} mm below the diaphragm" if low else "outside the chest")
    return stray


def main(folder, out):
    folder = Path(folder)
    files = {p.stem: p for p in folder.rglob("*.obj")}
    by_id, by_name = {}, {}
    for line in next(folder.rglob("*element_parts.txt")).read_text(encoding="utf8").splitlines()[1:]:
        cid, name, element = line.split("\t")
        by_id.setdefault(cid, []).append(element)
        by_name.setdefault(name, []).append(element)
    np.random.seed(0)
    trachea = read_obj(files[TRUNKS["trunk_trachea"]]).vertices
    carina = trachea[trachea[:, 2] < trachea[:, 2].min() + 3].mean(0)

    def cloud(elements, gap=1.5):
        """Points all over the surfaces, about `gap` mm apart, relative to the carina (x left, y back, z up)."""
        out = []
        for e in elements:
            m = read_obj(files[e])
            out += [m.sample(int(m.area / gap ** 2) + 20), m.vertices]
        return np.vstack(out) - carina

    def vein(e):
        return "vein" in files[e].read_text(encoding="utf8")[:900].lower()

    stray = misplaced(files, by_id, by_name, carina)
    tree = {s: cloud([e for c in WHOLE[s] for e in by_id[c] if e not in stray and not vein(e)], 2.0) for s in SEGMENTS}
    air = {s: cloud([e for c in SEGMENTS[s] for e in by_id[c]], 2.0) for s in SEGMENTS}  # bronchi only: these shape the surface
    cage = cloud([e for n in CAGE for e in by_name[n]])
    lo = np.array([-165, cage[:, 1].min(), -230.0])
    hi = np.array([165, cage[:, 1].max(), 110.0])
    shape = np.ceil((hi - lo) / VOXEL).astype(int)
    x, y, z = (lo[i] + VOXEL * np.arange(shape[i]) for i in range(3))

    def mark(points):
        g = np.zeros(shape, bool)
        q = np.rint((points - lo) / VOXEL).astype(int)
        g[tuple(q[((q >= 0) & (q < shape)).all(1)].T)] = True
        return g

    # ---- the middle of the chest
    middle = mark(np.vstack([cloud(by_name[n]) for n in MIDDLE if n in by_name]))
    organs = middle.copy()
    middle = ndimage.binary_closing(np.pad(middle, 12), ndimage.generate_binary_structure(3, 1), iterations=3)[12:-12, 12:-12, 12:-12]
    for k in range(shape[2]):
        middle[:, :, k] = ndimage.binary_fill_holes(middle[:, :, k])
        organs[:, :, k] = ndimage.binary_fill_holes(organs[:, :, k])

    X0 = np.broadcast_to(x[:, None], shape[:2])

    # ---- the heart: a hollow in both lungs, and a notch in the front border of the left one
    heart = np.pad(mark(cloud(by_name["heart"])), 12)
    heart = ndimage.binary_closing(heart, iterations=9)[12:-12, 12:-12, 12:-12]
    for k in range(shape[2]):
        heart[:, :, k] = ndimage.binary_fill_holes(heart[:, :, k])
    heart = ndimage.gaussian_filter((ndimage.distance_transform_edt(~heart) <= PERICARDIUM / VOXEL).astype(np.float32), 4 / VOXEL) > 0.5
    level = {}
    for n in ("third", "fourth", "fifth", "sixth"):
        c = cloud(by_name[f"left {n} costal cartilage"])
        level[n] = c[np.argsort(np.abs(c[:, 0]))[:80], 2].mean()
    edge = np.interp(z, [level["sixth"] - 22, level["sixth"] - 4, level["fifth"], level["fourth"], level["third"], level["third"] + 14],
                     [NOTCH - 16, NOTCH - 7, NOTCH + 5, NOTCH, NOTCH - 14, 0])
    depth = np.argwhere(heart)[:, 1] * VOXEL + lo[1]
    before = y < depth.mean()  # in front of the middle of the heart
    beside = (y >= depth.mean()) & (y < np.percentile(depth, 92))
    notch = (x[:, None, None] < edge[None, None, :]) & (x[:, None, None] > 0) & before[None, :, None]
    notch |= (x[:, None, None] < NOTCH) & (x[:, None, None] > 0) & beside[None, :, None] & (z < level["third"])[None, None, :]

    # ---- floor: the top of the diaphragm under each point
    d = cloud(by_name["diaphragm"], 1.0)
    floor = np.full(shape[:2], -np.inf)
    q = np.rint((d[:, :2] - lo[:2]) / VOXEL).astype(int)
    ok = ((q >= 0) & (q < shape[:2])).all(1)
    np.maximum.at(floor, tuple(q[ok].T), d[ok, 2])
    near = ndimage.distance_transform_edt(~np.isfinite(floor), return_distances=False, return_indices=True)
    floor = floor[tuple(near)]
    for half in (X0 < 0, X0 >= 0):  # an even base: not into the deep recess beside the ribs
        top = np.percentile(floor[half & (np.abs(X0) > 40) & (np.abs(X0) < 100)], 90)
        floor[half] = np.maximum(floor[half], top - 48)
    floor = ndimage.gaussian_filter(floor, 3)
    b = np.vstack(list(air.values()))
    low = np.full(shape[:2], np.inf)
    np.minimum.at(low, tuple(np.rint((b[:, :2] - lo[:2]) / VOXEL).astype(int).T), b[:, 2] - AROUND)
    low = ndimage.minimum_filter(low, int(44 / VOXEL))
    floor -= ndimage.gaussian_filter(np.where(np.isfinite(low), np.maximum(floor - np.where(np.isfinite(low), low, 0), 0), 0), 9 / VOXEL)
    below = mark(cloud(by_name["liver"] + by_name["stomach"]))
    below = ndimage.binary_closing(below, iterations=2)
    for k in range(shape[2]):
        below[:, :, k] = ndimage.binary_fill_holes(below[:, :, k])
    organs |= ndimage.binary_erosion(below, iterations=2)

    # ---- walls: inside of the ribs, as a distance from an axis through each half of the chest
    lungs = np.zeros(shape, bool)
    X, Y = np.meshgrid(x, y, indexing="ij")
    angles = np.radians(np.arange(0, 360, 5))
    for side, letter in ((-1, "R"), (1, "L")):
        own = np.vstack([p for s, p in air.items() if s[0] == letter])
        ahead = np.median(own[:, 1])
        centre = lambda h: side * np.interp(h, [-40, 75], [74.0, 44.0])  # the chest narrows towards the top
        c = cage[cage[:, 0] * side > -12]
        rel = np.column_stack([c[:, 0] - centre(c[:, 2]), c[:, 1] - ahead])
        r, a = np.hypot(*rel.T), np.arctan2(rel[:, 1], rel[:, 0]) % (2 * np.pi)
        ia, iz = np.rint(a / np.radians(5)).astype(int) % 72, np.rint((c[:, 2] - lo[2]) / VOXEL).astype(int)
        ok = (iz >= 0) & (iz < shape[2])
        wall = np.full((72, shape[2]), np.inf)
        np.minimum.at(wall, (ia[ok], iz[ok]), r[ok])
        known = np.isfinite(wall)
        blur = lambda v: ndimage.gaussian_filter(v, (1.6, 7 / VOXEL), mode=("wrap", "nearest"))
        wide = lambda v: ndimage.gaussian_filter(v, (5, 22 / VOXEL), mode=("wrap", "nearest"))
        v, w = np.where(known, wall, 0), known.astype(float)
        fine, coarse = blur(v) / np.maximum(blur(w), 1e-9), wide(v) / np.maximum(wide(w), 1e-9)
        trust = np.clip(blur(w) / 0.06, 0, 1)
        wall = fine * trust + coarse * (1 - trust) - WALL
        # where branches reach further than the ribs allow, move the wall out smoothly
        b = own[np.linalg.norm(own, axis=1) > 45]
        rb, ab = np.hypot(b[:, 0] - centre(b[:, 2]), b[:, 1] - ahead), np.arctan2(b[:, 1] - ahead, b[:, 0] - centre(b[:, 2])) % (2 * np.pi)
        need = np.zeros_like(wall)
        np.maximum.at(need, (np.rint(ab / np.radians(5)).astype(int) % 72, np.clip(np.rint((b[:, 2] - lo[2]) / VOXEL).astype(int), 0, shape[2] - 1)), rb + AROUND)
        need = ndimage.maximum_filter(need, (7, int(34 / VOXEL)), mode=("wrap", "nearest"))
        extra = np.maximum(need - wall, 0)
        wall += ndimage.gaussian_filter(extra, (2.5, 12 / VOXEL), mode=("wrap", "nearest"))
        # the top of the lung: a dome just above the first rib
        rib1 = cloud(by_name[("right" if side < 0 else "left") + " first rib"])
        base = rib1[:, 2].mean() - 8
        height = max(40.0, own[:, 2].max() + 9 - base)
        print("  first rib at", rib1[:, 2].min().round(), rib1[:, 2].max().round(), "dome from", round(base), "to", round(base + height))
        for k, h in enumerate(z):
            t = (h - base) / height
            shrink = 1.0 if t <= 0 else np.sqrt(max(0.0, 1 - t * t))
            ring = np.interp(np.arctan2(Y - ahead, X - centre(h)) % (2 * np.pi), np.r_[angles, 2 * np.pi], np.r_[wall[:, k], wall[0, k]])
            lungs[:, :, k] |= (np.hypot(X - centre(h), Y - ahead) < ring * shrink) & (X * side > 4) & (h > floor + 3)
    chest = lungs.copy()
    left, right = np.searchsorted(x, 10), np.searchsorted(x, -10)
    chest[right:left] = chest[right - 1] | chest[left + 1]  # the midline is not a wall
    chest = ndimage.gaussian_filter(chest.astype(np.float32), 5 / VOXEL) > 0.5
    heart &= ndimage.distance_transform_edt(np.pad(chest, 1))[1:-1, 1:-1, 1:-1] > COVER / VOXEL
    lungs &= ~middle
    # every branch has lung around it, joined smoothly to the rest
    branches = mark(np.vstack([p[np.linalg.norm(p, axis=1) > 45] for p in air.values()]))
    lungs |= ndimage.distance_transform_edt(~branches) < 5 / VOXEL
    room = ndimage.gaussian_filter((ndimage.distance_transform_edt(~branches) > 17 / VOXEL).astype(np.float32), 6 / VOXEL) > 0.5
    heart = (heart & room) | notch
    lungs = ndimage.binary_closing(np.pad(lungs, 12), iterations=8)[12:-12, 12:-12, 12:-12] & ~ndimage.binary_erosion(organs)
    lungs &= (np.abs(X) > 13)[:, :, None]
    lungs = ndimage.gaussian_filter(lungs.astype(np.float32), 5 / VOXEL) > 0.5  # an even surface
    lungs |= ndimage.distance_transform_edt(~branches) < 3 / VOXEL

    def drop_thin(mask, mm):
        """Remove parts that a ball of this radius does not fit into, but keep the branches covered."""
        ball = ndimage.distance_transform_edt(np.pad(mask, 1))[1:-1, 1:-1, 1:-1] > mm / VOXEL
        return mask & ((ndimage.distance_transform_edt(~ball) <= mm / VOXEL) | (ndimage.distance_transform_edt(~branches) < 5 / VOXEL))

    def even(mask, mm):
        return ndimage.gaussian_filter(mask.astype(np.float32), mm / VOXEL) > 0.5

    lungs = even(drop_thin(lungs, 14), 3)          # no knobs or tongues
    lungs = even(drop_thin(lungs & ~heart, 7), 3)  # then the hollow, leaving the thinner lung beside the heart
    lungs |= ndimage.distance_transform_edt(~branches) < 4 / VOXEL
    for side in (-1, 1):  # one piece per lung
        half = lungs & (X * side > 0)[:, :, None]
        lab, _ = ndimage.label(half)
        lungs &= ~(half & (lab != 1 + np.argmax(np.bincount(lab.ravel())[1:])))

    # ---- fissures
    pts = np.argwhere(lungs) * VOXEL + lo

    def upper(a, b, where):
        """True where a point lies on the side of lobes `a`; a smooth surface between lobes a and b."""
        P = [np.vstack([tree[s] for l in group for s in LOBES[l]]) for group in (a, b)]
        P = [p[np.random.choice(len(p), 6000)] for p in P]
        fit = make_pipeline(StandardScaler(), PolynomialFeatures(2, include_bias=False), LogisticRegression(C=0.02, max_iter=2000))
        fit.fit(np.vstack(P), np.r_[np.ones(6000), np.zeros(6000)])
        print("  fissure", "+".join(a), "|", "+".join(b), f"separates {100 * fit.score(np.vstack(P), np.r_[np.ones(6000), np.zeros(6000)]):.1f}% of the branches")
        return fit.predict(where) == 1

    def flat(a, b, slopes, anchor, margin=3.0):
        """True above a flat fissure: no bronchus of lobes `a` below it, none of lobes `b` above it, and as close
        to `anchor` (a rib landmark) as that allows."""
        A, B = (np.vstack([air[s][np.linalg.norm(air[s], axis=1) > 45] for l in g for s in LOBES[l]]) for g in (a, b))
        best = None
        for tilt in slopes[0]:
            for turn in slopes[1]:
                t, r = np.radians(tilt), np.radians(turn)
                n = np.array([np.sin(t) * np.cos(r), np.sin(t) * np.sin(r), np.cos(t)])  # leans the way the surface falls
                lowest, highest = np.percentile(A @ n, 0.5) - margin, np.percentile(B @ n, 99.5) + margin
                if lowest < highest:
                    continue
                at = np.clip(anchor @ n, highest, lowest)
                key = (round(abs(anchor @ n - at) / n[2]), -(lowest - highest))
                if best is None or key < best[0]:
                    best = key, n, at, tilt, turn
        assert best, f"no flat fissure between {a} and {b} keeps every bronchus on its side"
        _, n, at, tilt, turn = best
        wrong = 100 * np.r_[A @ n < at, B @ n > at].mean()
        front = (at - anchor[0] * n[0] - anchor[1] * n[1]) / n[2]
        print("  fissure", "+".join(a), "|", "+".join(b), f"slope {tilt} towards {turn}, {wrong:.1f}% of the bronchi wrong,",
              f"height at the landmark {front:.0f} (landmark {anchor[2]:.0f})")
        return lambda where: where @ n > at

    def cartilage(name, inner):
        c = cloud(by_name[f"right {name} costal cartilage"])
        return c[np.argsort(np.abs(c[:, 0]) * (1 if inner else -1))[:80]].mean(0)

    lobe = np.empty(len(pts), object)
    right = pts[:, 0] < 0
    above = flat(("RUL", "RML"), ("RLL",), OBLIQUE, cartilage("sixth", False), margin=1.0)(pts[right])  # meets the rib-cartilage joint
    top = flat(("RUL",), ("RML",), HORIZONTAL, cartilage("fourth", True))(pts[right])
    lobe[right] = np.where(above, np.where(top, "RUL", "RML"), "RLL")
    lobe[~right] = np.where(upper(("LUL",), ("LLL",), pts[~right]), "LUL", "LLL")
    lobe[(lobe == "LUL") & (pts[:, 0] < NOTCH + 6) & (pts[:, 1] > depth.mean() - 12) & (pts[:, 2] < level["third"])] = "LLL"  # behind the heart

    # ---- segments
    ids = list(SEGMENTS)
    seg = np.zeros(shape, np.uint8)
    for name, members in LOBES.items():
        mask = np.zeros(shape, bool)
        mask[tuple(np.rint((pts[lobe == name] - lo) / VOXEL).astype(int).T)] = True
        where = np.argwhere(mask)
        at = where * VOXEL + lo
        cost = np.stack([cKDTree(tree[s]).query(at)[0] for s in members])
        free = np.clip((np.stack([cKDTree(air[s]).query(at)[0] for s in members]) - 5) / 12, 0, 1)  # right beside its own branches a segment is never moved
        cost -= np.array([GAIN.get(s, 0) for s in members])[:, None] * free
        if name == "LUL":  # from above: S3, S4, S5
            outer = {s: air[s][np.linalg.norm(air[s], axis=1) > 75][:, 2] for s in ("LB4", "LB5")}
            cost[members.index("LB3")] += 1.5 * np.maximum(outer["LB4"].mean() + 4 - at[:, 2], 0) * free[members.index("LB3")]
            split = outer["LB4"].mean() - 28
            cost[members.index("LB5")] += 1.5 * np.maximum(at[:, 2] - split, 0) * free[members.index("LB5")]
            cost[members.index("LB4")] += 1.5 * np.maximum(np.maximum(split - at[:, 2], at[:, 2] - outer["LB4"].max() - 4), 0) * free[members.index("LB4")]
        basal = [s for s in members if s in SECTORS]
        if basal:
            b6 = tree[members[0]]
            low = np.percentile(b6[np.linalg.norm(b6, axis=1) > 55][:, 2], 10) - 8
            cost[0] += np.maximum(low - at[:, 2], 0) * free[0]
            mid = at[at[:, 2] < low].mean(0)
            inner = 1 if name == "RLL" else -1
            ray = np.hypot(at[:, 0] - mid[0], at[:, 1] - mid[1])
            turn = np.degrees(np.arctan2(mid[1] - at[:, 1], inner * (at[:, 0] - mid[0])))
            for s in basal:
                a, b = SECTORS[s]
                off = np.abs((turn - (a + b) / 2 + 180) % 360 - 180) - (b - a) / 2
                cost[members.index(s)] += np.radians(np.maximum(off, 0)) * ray * free[members.index(s)]
        first = np.zeros(shape, np.uint8)
        first[tuple(where.T)] = np.array([ids.index(s) + 1 for s in members])[cost.argmin(0)]
        best, vote = np.zeros(shape, np.float32), np.zeros(shape, np.uint8)
        for s in members:
            v = ndimage.gaussian_filter((first == ids.index(s) + 1).astype(np.float32), 7 / VOXEL)
            vote[v > best] = ids.index(s) + 1
            best = np.maximum(best, v)
        keep = np.zeros(shape, bool)
        for s in members:
            lab, _ = ndimage.label(mask & (vote == ids.index(s) + 1))
            keep |= lab == 1 + np.argmax(np.bincount(lab.ravel())[1:])
        near = ndimage.distance_transform_edt(~keep, return_distances=False, return_indices=True)
        seg[mask] = vote[tuple(near)][mask]

    scene = trimesh.Scene()
    for i, s in enumerate(ids):
        m = np.pad((seg == i + 1).astype(np.float32), 4)
        v, f, _, _ = marching_cubes(ndimage.gaussian_filter(m, 1.1), 0.5)
        v = (v - 4) * VOXEL + lo
        mesh = trimesh.Trimesh(np.column_stack([v[:, 0], v[:, 2], -v[:, 1]]), f, process=True)
        mesh = max(mesh.split(only_watertight=True), key=lambda q: abs(q.volume))
        trimesh.smoothing.filter_taubin(mesh, iterations=20)
        if len(mesh.faces) > 5000:
            v, f = fast_simplification.simplify(mesh.vertices.astype(np.float32), mesh.faces, target_count=5000)
            mesh = trimesh.Trimesh(v, f, process=True)
        if mesh.volume < 0:
            mesh = trimesh.Trimesh(mesh.vertices, mesh.faces[:, ::-1], process=False)
        mesh.vertex_normals  # make sure smooth normals are exported
        scene.add_geometry(mesh, node_name=f"region_{s}", geom_name=f"region_{s}")
        print(f"{s:6s} {mesh.volume / 1000:5.0f} mL")
    Path(out).write_bytes(scene.export(file_type="glb", include_normals=True))


if __name__ == "__main__":
    main(*sys.argv[1:3])
