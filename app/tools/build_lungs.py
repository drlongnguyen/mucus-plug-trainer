"""Build app/public/data/lungs.glb: 18 lung segments that fit the bronchial tree in model.glb.

Usage: build_lungs.py <BodyParts3D folder, as for build_model.py> <scan folder: app/public/scans/aeropath-7> <out.glb>
Order: build_model.py, build_heart.py, build_lungs.py, build_vessels.py.
Needs numpy, scipy, scikit-image, trimesh, fast-simplification.
Data: BodyParts3D, (c) The Database Center for Life Science, CC Attribution 4.0 International.
      AeroPath patient 7, https://doi.org/10.5281/zenodo.10069289, CC BY 4.0.

BodyParts3D has no lungs. Their SURFACE is that of a real CT (AeroPath patient 7), first stretched and shifted to the
bronchi, then bent gently, as a whole and without any cut, until it fills the chest of this body: it lies against the
ribs from inside, on the diaphragm, against the heart and the great vessels, and encloses the bronchi. Its lower border
follows the normal line in quiet breathing (6th rib in front, 8th at the side, 10th at the back), its left front edge
keeps the normal distance from the midline (cardiac notch). The hilum is opened where bronchi and vessels enter.
The FISSURES are those of the same CT, with their natural curves, moved until every bronchus lies in its own lobe.
The BORDERS inside a lobe are estimates: each point goes to the segment whose bronchi or arteries are nearest on a way
that avoids crossing veins, because veins run between segments. A short table (RULES) says where in the lung each
segment belongs, as in anatomical atlases. The borders are then evened while every segment keeps a volume close to
that of normal lungs. Everything here is an illustration.
"""
import gzip
import json
import sys
from pathlib import Path

import fast_simplification
import numpy as np
import trimesh
from scipy import ndimage
from scipy.optimize import least_squares
from scipy.spatial import cKDTree
from skimage.graph import MCP_Geometric
from skimage.measure import marching_cubes
from skimage.morphology import convex_hull_image

from build_model import CENTRAL, SEGMENTS, TRUNKS, read_obj

WHOLE = {"RB1": ["FMA7338"], "RB2": ["FMA7339"], "RB3": ["FMA7359"], "RB4": ["FMA7361"], "RB5": ["FMA7360"],
         "RB6": ["FMA7366"], "RB7": ["FMA7365"], "RB8": ["FMA7364"], "RB9": ["FMA7363"], "RB10": ["FMA7362"],
         "LB1_2": ["FMA7385", "FMA7386"], "LB3": ["FMA7373"], "LB4": ["FMA7374"], "LB5": ["FMA7375"],
         "LB6": ["FMA7376"], "LB7_8": ["FMA7377", "FMA7378"], "LB9": ["FMA7379"], "LB10": ["FMA7380"]}
LOBES = {"RUL": ("RB1", "RB2", "RB3"), "RML": ("RB4", "RB5"), "RLL": ("RB6", "RB7", "RB8", "RB9", "RB10"),
         "LUL": ("LB1_2", "LB3", "LB4", "LB5"), "LLL": ("LB6", "LB7_8", "LB9", "LB10")}
CAGE = ["rib cage", "sternum", "thoracic vertebral column"]
OESOPHAGUS = "FJ2563"  # the heart and the great vessels come from heart.glb
HILUM = [("RB1", "RB2", "RB3"), ("RB4", "RB5"), ("RB6",), ("RB7", "RB8"), ("LB1_2", "LB3"), ("LB4", "LB5"), ("LB6",), ("LB7_8",)]
# Median share of each segment, % of both lungs, in 253 people with normal CT: Kumeda 2026, doi 10.1016/j.xjon.2026.101580
NORMAL = {"RB1": 6.1, "RB2": 5.9, "RB3": 8.1, "RB4": 4.4, "RB5": 4.7, "RB6": 6.0, "RB7": 2.3, "RB8": 5.6, "RB9": 4.2, "RB10": 6.0,
          "LB1_2": 8.4, "LB3": 8.2, "LB4": 4.3, "LB5": 3.2, "LB6": 5.0, "LB7_8": 5.7, "LB9": 4.2, "LB10": 5.7}
STRAY = 15.0  # mm: a vessel whose middle lies further than this below the diaphragm is misplaced in the source
# Where each segment belongs, in the coordinates of its lung: h from the top (0) to the base (1), v from the front (0)
# to the back (1), s from the inner side (0) to the outer side (1). Each rule (h, v, s, limit, weight) makes a segment
# dearer where h*H + v*V + s*S > limit; a rule with several (h, v, s, limit) only where all of them hold. Tuned so that
# size, place and shape of all segments agree with normal volumes, with the arrangement in atlases (side views and
# horizontal cuts) and with the shapes on two CT scans.
RULES = {
    "RB1": [(1, 0, 0, 0.16, 4.5), (0, 0, -1, -0.14, 1)],  # the top; lower down only a wedge at the outer side
    "RB2": [(-1, 0, 0, -0.12, 3), (0, -1, 0, -0.55, 0.5), (-0.6, -0.8, 0, -0.7, 0.5)],  # not at the top, where only its tip shows at the back
    "RB3": [(0, 1, 0, 0.42, 4)],  # in front
    "RB4": [(0, 0, -1, -0.32, 0.5), (0, -1, 0, -0.22, 3.5), (0, -0.7, -0.7, -0.39, 1)],  # not at the inner side, not in front
    "RB6": [(1, 0, 0, 0.36, 1.5)],  # not in the lower half
    "RB7": [(0, 0, 1, 0.36, 3)],  # at the inner side
    "RB8": [(0, 1, 0, 0.7, 2.5), (0, 0, -1, -0.62, 3), (-1, 0, 0, -0.79, 3.3)],  # in front, at the outer side, and at the base
    "RB9": [(0, -1, 0, -0.84, 2.5), (0, -1, 0, -0.60, 10)],  # not in front, and not at all between RS7 and RS8
    "RB10": [(0, 0, 1, 0.46, 2), (0, -1, 0, -0.70, 8)],  # at the inner side, at the back: RS7 and RS8 touch each other in front of it
    "LB1_2": [(1, 0.5, 0, 0.74, 7)],  # neither LS1+2 nor LS3 runs down behind the lingula
    "LB3": [(1, -0.15, 0, 0.40, 7), (1, 0.5, 0, 0.72, 5)],  # and LS3 not below the front of LS4
    # LS4 and LS5 share a slanted border: LS5 forms the tip of the lingula and reaches up beside the heart to the origin of
    # its bronchus, LS4 lies outside it and crosses the front above it
    "LB4": [(-1, 0, 0, -0.39, 3), (1, 0.64, -0.08, 0.80, 7), (1, 0, 0, 0.72, 7)],
    "LB5": [((-1, -0.64, 0.08, -0.80), (-1, 0, 0, -0.72), 7)],
    "LB6": [(1, 0, 0, 0.44, 2.8)],  # not in the lower half
    "LB9": [((0, 0, -1, -0.55), (-1, 0, 0, -0.68), 10)],  # above, not at the inner side: there it would stick out between LS6 and LS10
    "LB10": [(0, 0, 1, 0.66, 0.7)],  # at the inner side
}
# RS5, not RS4, forms the root of the middle lobe beside the right pulmonary veins (Walsh 2017, doi 10.1007/s10840-017-0245-7)
NEVER = {"RB4": (0, 1, -1, 0.3), "RB7": (0, 0, 1, 0.34)}  # and RS7 stays at the inner side
CENTRE = np.array([0, 0, -30.0])  # the middle of the stretching, near the hilum; mm from the carina (x left, y back, z up)
# weights of the fit: hilum on hilum, little stretching, the same stretching in front and behind and above and below,
# ribs outside, heart and great vessels outside, natural proportions of height and depth, not much beyond the branches, no tilt
FIT = 0.6, 8.0, 8.0, 0.5, 3.0, 60.0, 12.0, 90.0
ROOM = np.array([0, 16, 20]), np.array([0, 13, 18])  # mm between the last branches and the ends of the lung: front and bottom, back and top
BASE = 0.2  # stretching the lower half makes the base steeper than in the scan: this takes it back
BEND = 25.0  # mm over which the stretching changes from below to above, and from front to back
RIM = 8.0  # mm: edges of the scan's lungs thinner than twice this are rounded off
VOXEL = 1.6  # mm
FACES = 7000  # triangles per segment
OPEN = 2.0, 4.0, 18.0  # mm: free space around the bronchi and vessels of the hilum, gaps between them that close (half the width), depth of the opening
# The bronchi of this body leave the left upper lobe a little less room than normal, and the middle lobe a little more. Asking
# for these shares keeps their segments in the normal range.
# LS3 must not ask for more than fits above LS4: the rest would spill down at the front edge, suddenly and after tiny changes elsewhere.
WANTED = {**NORMAL, "LB1_2": 8.8, "LB3": 7.9, "LB4": 4.5, "RB4": 4.25, "RB5": 4.45, "RB7": 2.5}
SHARE = 200.0, 70.0  # how much the normal size of the lobes counts when an oblique and the horizontal fissure is placed
TILT = 0.12  # slope of the horizontal fissure, share of that in the scan
STIFF = 0.06, 0.3, 1.5  # how hard a fissure of the scan is to shift, to tilt and to bend
# mm from the carina: the first stretch of a bronchus claims no lung of its own. The basal bronchi run in or beside a common
# stem for longer; the first 20 mm of LB5 run along the root of the lingula, where the segments meet.
FAN = {**dict.fromkeys(SEGMENTS, 70.0), "RB8": 85.0, "RB9": 100.0, "RB10": 95.0, "LB5": 105.0, "LB7_8": 80.0, "LB9": 85.0, "LB10": 85.0}
ROUND = 10.0  # mm: borders between segments are smoothed on this scale
VEIN = 4.0, 3.0  # how much longer a way becomes across a vein, and the half width of that zone in mm
ROOT = 62.0  # mm from the carina: vessels further out than this lie inside the lung
BETWEEN = 14.0  # mm: gaps between the ribs up to twice this are closed
EVEN = 8.0  # mm: smoothing of the rib marks from top to bottom
DOME = 9.0  # mm: height of the top of the lung above the first rib
CREASE = 18.0  # mm: hollows of the chest wall narrower than twice this are evened out
LINING = 3.2  # mm between ribs or diaphragm and lung
FRINGE = 3.5  # mm: edges of the lung thinner than twice this are left out
LOWER_RIM = -105.0, 6.0  # mm: below this height the surface is smoothed over this distance
GENTLY = 36, 24, 16  # mm: how wide the lower border gives way where a bronchus reaches down to it
HILUM_FRINGE = 5.0  # mm: the same between the great vessels of the left hilum
FLOOR = 10.0  # mm: how softly the domes of the diaphragm pass into the lower border of the lungs
SETTLE = [36] * 5 + [24] * 8 + [16] * 8 + [11] * 7  # mm: over what distance each step of the bending is spread
# mm: normal distance of the left front edge from the midline at these heights: beside it down to the 4th rib cartilage, which
# lies at -64 mm in this body, then further out (cardiac notch); in front of this plane; how hard it is drawn there; only in
# the steps that reach no further than this, so that nothing else is moved along
EDGE = (-105, -70, -45, -5), (48, 34, 26, 12), -45.0, 1.0, 24
RISE = 1.2  # how steeply the floor rises from the lower border inwards
BESIDE = 14.0  # mm: from closer than this the lung is drawn to the heart and the great vessels
ENCLOSE = 4.0  # mm of lung around each bronchus while it is bent
COAT = 2.8  # mm of lung that stays on every segmental bronchus after smoothing
SLEEVE = 3.0  # mm of lung around a branch that touches one of the organs
CLEAR = 1.5  # mm between the organs in the middle of the chest and the lungs
HILUM_TOP = 25.0  # mm: vessels above this height do not belong to the opening of the hilum
FAT, UPPER = (8.0, 18.0), -10.0  # mm: gaps between the organs up to twice this are fat, below and above this height
FREE = 14.0  # mm: this first part of the pulmonary veins, from the left atrium, lies outside the lung
EVENLY, OUTSIDE, SKIN = 3.0, 10.0, 7.0  # mm: smoothing of the finished borders inside the lung and at its surface; how deep the surface reaches
ROUNDED = 2.5  # mm: how far the edges of the segments are rounded
GAP = 0.1  # mm: half of the space left between two neighbours, so that their border shows as a fine line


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


def on_scan(fit, points, side):
    """Points of the model in the scan. fit: log stretch (x right, x left, front, back, below, above), pitch, shifts."""
    shift = fit[7:10] if side == "R" else fit[10:13]
    c, s = np.cos(fit[6]), np.sin(fit[6])
    u = (points - CENTRE - shift * 10) @ np.array([[1, 0, 0], [0, c, -s], [0, s, c]])
    u[:, 2] -= BASE * u[:, 1] / (1 + np.exp(np.clip((u[:, 2] + 80) / 15, -50, 50)))
    out = [u[:, 0] * np.exp(-fit[0 if side == "R" else 1])]
    for k, a, b in ((1, 2, 3), (2, 4, 5)):
        beyond = BEND * (np.logaddexp(0, u[:, k] / BEND) - np.log(2))
        out.append(np.exp(-fit[a]) * (u[:, k] - beyond) + np.exp(-fit[b]) * beyond)
    return np.column_stack(out) + CENTRE


class Scan:
    """The lungs of a published scan: depth below the surface in mm (negative outside) at points from the carina."""

    def __init__(self, folder):
        meta = json.loads((folder / "meta.json").read_text(encoding="utf8"))
        self.spacing, self.carina = np.array(meta["spacing"]), np.array(meta["carina"])
        seg = np.frombuffer(gzip.decompress((folder / "segments.gz").read_bytes()), np.uint8).reshape(meta["size"][::-1]).transpose(2, 1, 0)
        self.step, pad = self.spacing * 2, 40
        self.origin = -self.carina * self.spacing - pad * self.step
        self.depth = {}
        for side, own in (("R", (seg > 0) & (seg < 11)), ("L", seg > 10)):
            own = np.pad(own[::2, ::2, ::2], pad)
            # fill the channels that the patient's own vessels leave at the hilum: the model's own are cut out later
            own = ndimage.distance_transform_edt(~own, sampling=self.step) < 6
            own = ndimage.binary_fill_holes(ndimage.distance_transform_edt(own, sampling=self.step) > 6)
            core = ndimage.distance_transform_edt(own, sampling=self.step) > RIM  # no thin rim hanging down behind the diaphragm
            own = ndimage.distance_transform_edt(~core, sampling=self.step) < RIM
            d = ndimage.distance_transform_edt(own, sampling=self.step) - ndimage.distance_transform_edt(~own, sampling=self.step)
            self.depth[side] = ndimage.gaussian_filter(d.astype(np.float32), 2.8 / self.step)
        # the real fissures, each as a sheet: a plane and the height of the fissure above it, level where the scan has none
        self.sheet = {}
        for name, upper, lower in (("right oblique", range(1, 6), range(6, 11)), ("horizontal", range(1, 4), range(4, 6)), ("left oblique", range(11, 15), range(15, 19))):
            u, v = (np.isin(seg[::2, ::2, ::2], list(g)) for g in (upper, lower))
            touch = ndimage.binary_dilation(u, iterations=2) & ndimage.binary_dilation(v, iterations=2)
            p = np.argwhere(touch) * self.step - self.carina * self.spacing
            c = p.mean(0)
            axes = np.linalg.svd(p[::5] - c, full_matrices=False)[2]
            axes[2] *= np.sign(axes[2][2])  # upwards, to the upper lobe
            a, b, h = ((p - c) @ axes.T).T
            hits, over = np.zeros((2, 121, 121))
            cell = tuple(np.clip(np.rint(np.stack([a, b]) / 4 + 60).astype(int), 0, 120))
            np.add.at(hits, cell, 1)
            np.add.at(over, cell, h)
            some = hits > 0
            mean = np.where(some, over / np.maximum(hits, 1), 0)
            over = ndimage.gaussian_filter(mean, 2.5) / (ndimage.gaussian_filter(some.astype(float), 2.5) + 0.03)
            self.sheet[name] = c, axes, over
            print(f"  {name} fissure of the scan: 90% within {np.percentile(np.abs(h), 90):.0f} mm of a plane")
        self.starts = {}
        for s in meta["segments"]:
            i = next(q["i"] for q in s["steps"] if q["name"] == s["id"])
            self.starts[s["id"].replace("+", "_")] = (np.array(s["path"][i]) - self.carina) * self.spacing

    def at(self, points, what):
        """Depth in lung "R" or "L", or height above a fissure, at points in the scan."""
        if what in self.sheet:
            c, axes, over = self.sheet[what]
            a, b, h = ((points - c) @ axes.T).T
            return h - ndimage.map_coordinates(over, (a / 4 + 60, b / 4 + 60), order=1, mode="nearest")
        return ndimage.map_coordinates(self.depth[what], ((points - self.origin) / self.step).T, order=1, mode="nearest")


def fit_lungs(scan, air, trunk, cage, middle):
    """Stretch and shift the two lungs of the scan so that they suit the model."""
    parts, side_of = {}, {"R": -1, "L": 1}
    for side, sign in side_of.items():
        b = np.vstack([p for s, p in air.items() if s[0] == side])[::3]
        low, high = b.min(0) - ROOM[0], b.max(0) + ROOM[1]  # walls a little beyond the last branches: front and bottom, back and top
        u, v = np.meshgrid(np.arange(-160, 161, 8), np.arange(-220, 121, 8))
        walls = np.vstack([np.column_stack(c) for c in ((u.ravel(), 0 * u.ravel() + low[1], v.ravel()), (u.ravel(), 0 * u.ravel() + high[1], v.ravel()),
                                                         (u.ravel(), v.ravel(), 0 * u.ravel() + low[2]), (u.ravel(), v.ravel(), 0 * u.ravel() + high[2]))])
        parts[side] = b[np.linalg.norm(b, axis=1) > 45], cage[cage[:, 0] * sign > -15][::9], middle[middle[:, 0] * sign > -20][::9], walls
    near = cKDTree(trunk)
    start = {s: air[s][near.query(air[s])[0].argsort()[:15]].mean(0) for s in air}
    ours = np.array([np.mean([start[s] for s in g], 0) for g in HILUM])
    theirs = np.array([np.mean([scan.starts[s] for s in g], 0) for g in HILUM])

    def miss(fit):
        out = []
        for side, (branches, ribs, organs, walls) in parts.items():
            for points, limit, sign, weight in ((branches, 9, -1, 3), (ribs, -1, 1, FIT[3]), (organs, 0, 1, FIT[4]), (walls, 0, 1, FIT[6])):
                d = scan.at(on_scan(fit, points, side), side)
                out.append(np.maximum(sign * (d - limit), 0) * weight / np.sqrt(len(points)))
        hilum = np.vstack([on_scan(fit, o[None], g[0][0]) for o, g in zip(ours, HILUM)]) - theirs
        out.append(hilum.ravel() * FIT[0] / np.sqrt(len(ours)))
        shape = [(fit[0] - fit[1]) * 20, *fit[:6] * FIT[1], (fit[2:4].mean() - fit[4:6].mean()) * FIT[5], (fit[2] - fit[3]) * FIT[2], (fit[4] - fit[5]) * FIT[2], fit[6] * FIT[7],
                 *(fit[8:10] - fit[11:13]) * 1.5, (fit[7] + fit[10]) * 0.5]
        return np.concatenate([*out, shape])

    first = np.zeros(13)
    first[[8, 11]] = -2
    fit = least_squares(miss, first, diff_step=1e-3).x
    print("  stretch: right, left, front, back, below, above", np.exp(fit[:6]).round(2), "pitch", np.degrees(fit[6]).round(1),
          "shift in mm: right", (fit[7:10] * 10).round(), "left", (fit[10:13] * 10).round())
    return fit


def meet(a, b, k=1.6):
    """The smaller of two depths, rounded over about k mm where they cross, so that edges come out even."""
    near = np.maximum(k - np.abs(a - b), 0) / k
    return np.minimum(a, b) - near * near * k / 4


def ball(mask, mm):
    """Grow (mm > 0) or shrink (mm < 0) a shape."""
    if mm > 0:
        return ndimage.distance_transform_edt(~mask, sampling=VOXEL) <= mm
    return ndimage.distance_transform_edt(mask, sampling=VOXEL) > -mm


NOWHERE = 6.0  # stronger than everything else
HOLD = 1.8  # how firmly each bronchus holds the lung around it in its own segment
# mm around a bronchus over which RULES come into force; further in the lower lobes, where the bronchi run long side by side
LOOSE = {"RUL": 7.0, "RML": 7.0, "RLL": 16.0, "LUL": 7.0, "LLL": 16.0}
DEEP = 2.5  # mm: at the surface of the lung this hold fades out over this depth, so that the outer borders stay even
FARTHEST = 400.0  # mm: up to here a place counts as ever less suitable; with a low limit a segment could jump to a distant place


def smooth_borders(cost, beside, field, share, never):
    """Soft map of the segments of one lobe: smooth borders, the wanted shares, each bronchus in its own segment.

    cost: how far each point is from each segment; beside: distance to the segment's own bronchi; field: depth below the surface of the lobe;
    never: 1 where a segment must not be."""
    inside = field > 0
    size = ROUND / VOXEL
    full = np.maximum(ndimage.gaussian_filter(inside.astype(np.float32), size), 1e-3)
    within = np.clip((field - 1) / DEEP, 0, 1)  # a bronchus holds its border inside the lung, not at the surface
    pull = np.stack([HOLD * np.exp(-(b / 6) ** 2) * within for b in beside]).astype(np.float32)
    lead = np.stack([-np.clip(c - cost.min(0), 0, FARTHEST) / 40 for c in cost]).astype(np.float32)
    lead = np.stack([ndimage.gaussian_filter(np.where(inside, v, 0), size / 2) for v in lead]) / np.maximum(ndimage.gaussian_filter(inside.astype(np.float32), size / 2), 1e-3)
    some = np.flatnonzero(inside.ravel())[::7]
    level = np.zeros(len(cost))

    def balance(field, level):
        f = field.reshape(len(field), -1)[:, some]
        for step in range(400):
            now = np.bincount((f + level[:, None]).argmax(0), minlength=len(f)) / len(some)
            level = level + (2.0 if step < 200 else 0.5) * (share - now) * 0.5
        return level

    level = balance(lead + pull - NOWHERE * never, level)
    owner = (lead + pull - NOWHERE * never + level[:, None, None, None]).argmax(0)
    cut_off = np.zeros((len(cost), *inside.shape), np.float32)
    for turn in range(18):
        field = np.stack([ndimage.gaussian_filter(((owner == i) & inside).astype(np.float32), size) for i in range(len(cost))]) / full
        field += 0.6 * lead + pull - NOWHERE * never
        if turn > 10:  # one piece each: what is cut off goes to the segment around it, and the shares are balanced again
            for i in range(len(cost)):
                lab, n = ndimage.label((owner == i) & inside)
                if n > 1:
                    main = lab == 1 + np.argmax(np.bincount(lab.ravel())[1:])
                    cut_off[i][ndimage.binary_dilation((lab > 0) & ~main, iterations=2) & ~main] = 5
            field -= cut_off
        level = balance(field, level)
        owner = (field + level[:, None, None, None]).argmax(0)
    return field + level[:, None, None, None]


class Body:
    """The source body: bronchi, arteries, veins and organs as points, mm from the carina (x left, y back, z up)."""

    def __init__(self, folder):
        folder = Path(folder)
        self.files = files = {p.stem: p for p in folder.rglob("*.obj")}
        self.by_id, self.by_name = by_id, by_name = {}, {}
        for line in next(folder.rglob("*element_parts.txt")).read_text(encoding="utf8").splitlines()[1:]:
            cid, name, element = line.split("\t")
            by_id.setdefault(cid, []).append(element)
            by_name.setdefault(name, []).append(element)
        trachea = read_obj(files[TRUNKS["trunk_trachea"]]).vertices
        self.carina = trachea[trachea[:, 2] < trachea[:, 2].min() + 3].mean(0)
        self.trachea = trachea - self.carina
        self.stray = stray = misplaced(files, by_id, by_name, self.carina)
        # the bronchi as in the app: stems shared by two segments belong to neither
        own_tree = trimesh.load(Path(__file__).resolve().parents[1] / "public/data/model.glb")
        self.air, self.tree, self.veins, self.vessels = {}, {}, {}, {}
        for s in SEGMENTS:
            m = own_tree.geometry[own_tree.graph[f"airway_{s}"][1]]
            p = np.vstack([np.asarray(trimesh.sample.sample_surface(m, int(m.area / 4) + 20, seed=0)[0]), m.vertices])
            self.air[s] = np.column_stack([p[:, 0], -p[:, 2], p[:, 1]])
            kinds = {"arter": [], "vein": []}
            for e in dict.fromkeys(e for c in WHOLE[s] for e in by_id[c]):
                title = files[e].read_text(encoding="utf8")[:900].split("English name :")[1].split("\n")[0].lower()
                for kind in kinds:
                    if e not in stray and kind in title:
                        kinds[kind].append(e)
            arteries = [self.cloud(kinds["arter"], 2.0)] if kinds["arter"] else []
            self.tree[s] = np.vstack([self.air[s], *arteries])
            self.veins[s] = self.cloud(kinds["vein"], 1.5) if kinds["vein"] else np.empty((0, 3))
            self.vessels[s] = np.vstack([*arteries, self.veins[s]])
        self.trunk = self.cloud([e for n, e in TRUNKS.items() if n != "trunk_trachea"])

    def cloud(self, elements, gap=1.5):
        """Points all over the surfaces, about `gap` mm apart; the same points every time."""
        out = []
        for e in elements:
            m = read_obj(self.files[e])
            out += [np.asarray(trimesh.sample.sample_surface(m, int(m.area / gap ** 2) + 20, seed=0)[0]), m.vertices]
        return np.vstack(out) - self.carina

    def of(self, names, cloud="air", beyond=45):
        """Points of these segments that lie at least `beyond` mm from the carina."""
        p = np.vstack([getattr(self, cloud)[s] for s in names])
        return p[np.linalg.norm(p, axis=1) > beyond]


class Space:
    """A block of the chest, cut into cubes."""

    def __init__(self):
        self.lo, hi = np.array([-170, -135, -225.0]), np.array([170, 120, 105.0])
        self.shape = np.ceil((hi - self.lo) / VOXEL).astype(int)
        self.grid = np.stack(np.meshgrid(*(self.lo[i] + VOXEL * np.arange(self.shape[i]) for i in range(3)), indexing="ij"), -1).astype(np.float32)

    def index(self, points):
        q = np.rint((points - self.lo) / VOXEL).astype(int)
        return tuple(q[((q >= 0) & (q < self.shape)).all(1)].T)

    def mark(self, points):
        g = np.zeros(self.shape, bool)
        g[self.index(points)] = True
        return g

    def away(self, points):
        """Distance from the points, mm, everywhere."""
        return ndimage.distance_transform_edt(~self.mark(points), sampling=VOXEL).astype(np.float32)

    def push(self, field, points, need, reaches=(24, 16, 10, 6)):
        """Raise the field gently around the points until it is at least `need` there."""
        q = self.index(points)
        for reach in reaches:
            lack = np.zeros(self.shape, np.float32)
            np.maximum.at(lack, q, np.maximum(need - field[q], 0))
            field = field + ndimage.gaussian_filter(ndimage.maximum_filter(lack, int(2 * reach / VOXEL) | 1), reach / 2 / VOXEL)
        return field


def signed(mask):
    """Depth inside a shape in mm, negative outside."""
    return (ndimage.distance_transform_edt(mask, sampling=VOXEL) - ndimage.distance_transform_edt(~mask, sampling=VOXEL)).astype(np.float32)


def organs(body):
    """Points on everything in the middle of the chest that presses on the lungs: heart.glb, oesophagus, trachea, pulmonary trunk."""
    heart = trimesh.load(Path(__file__).resolve().parents[1] / "public/data/heart.glb")
    out = {}
    for n in heart.graph.nodes_geometry:
        m = heart.geometry[heart.graph[n][1]]
        p = np.vstack([np.asarray(trimesh.sample.sample_surface(m, int(m.area / 0.7) + 50, seed=0)[0]), m.vertices])
        out[n] = np.column_stack([p[:, 0], -p[:, 2], p[:, 1]])
    out["oesophagus"] = body.cloud([OESOPHAGUS], 0.9)
    out["trachea"] = body.cloud([TRUNKS["trunk_trachea"]], 0.9)
    main = body.cloud([e for n, e in TRUNKS.items() if n != "trunk_trachea"], 0.9)
    out["main_bronchi"] = main[np.abs(main[:, 0]) < 28]
    out["spine"] = body.cloud(dict.fromkeys(body.by_name["thoracic vertebral column"]), 1.2)
    out["pulmonary_trunk"] = body.cloud([e for c in CENTRAL["artery_trunk"].split() for e in body.by_id[f"FMA{c}"]], 0.9)
    return out


def solid(space, points):
    """The inside of a closed surface given by dense points."""
    g = ndimage.binary_closing(np.pad(space.mark(points), 3), iterations=2)[3:-3, 3:-3, 3:-3]
    for axis in range(3):
        for i in range(space.shape[axis]):
            cut = tuple(i if k == axis else slice(None) for k in range(3))
            g[cut] = ndimage.binary_fill_holes(g[cut])
    return g


def rib_cage(body, space):
    """Depth inside the rib cage, mm: ribs, their cartilages, breastbone and spine, with the gaps between them closed."""
    bone = space.mark(body.cloud(dict.fromkeys(e for n in CAGE for e in body.by_name[n]), 0.9))
    pad = int(2 * BETWEEN / VOXEL) + 3
    wall = ball(ball(np.pad(bone, pad), BETWEEN), -BETWEEN)[(slice(pad, -pad),) * 3] | bone
    room = np.zeros_like(wall)
    for k in range(space.shape[2]):  # level by level; where the ring is open in front, a straight line closes it
        if wall[:, :, k].sum() > 30:
            spaces, n = ndimage.label(convex_hull_image(wall[:, :, k]) & ~wall[:, :, k])
            if n:
                room[:, :, k] = spaces == 1 + np.argmax(np.bincount(spaces.ravel())[1:])
    # smooth mostly from top to bottom: the ribs mark the lung only slightly
    room = ndimage.gaussian_filter(signed(room), (2.4 / VOXEL, 2.4 / VOXEL, EVEN / VOXEL))
    # the top of the lung rises as a dome above the slanting ring of the first rib
    for side in ("right", "left"):
        ring = body.cloud([e for part in ("rib", "costal cartilage") for e in dict.fromkeys(body.by_name[f"{side} first {part}"])])
        middle = (ring.min(0) + ring.max(0)) / 2
        up = np.linalg.svd(ring - ring.mean(0), full_matrices=False)[2][2]
        up = up * np.sign(up[2])
        inner = np.percentile(np.linalg.norm(ring - middle, axis=1), 5) - 3
        way = space.grid - middle
        high = way @ up
        wide = np.sqrt(np.maximum((way ** 2).sum(-1) - high ** 2, 0))
        dome = np.minimum(DOME * (1 - (wide / inner) ** 2) - high, high + 12)  # above the ring; below it the ribs decide
        room = np.maximum(room, np.where(wide < inner, dome, -9))
    return ndimage.gaussian_filter(signed(ball(ball(room > 0, CREASE), -CREASE)), 2.4 / VOXEL)  # no crease along the first rib


def floor(body, space, ribs):
    """Height above the floor of the lungs, mm: the domes of the diaphragm, and around them the normal lower border of the
    lungs in quiet breathing, which crosses the 6th rib in front, the 8th at the side and the 10th at the back."""
    p = body.cloud(dict.fromkeys(body.by_name["diaphragm"]), 1.0)
    i = np.rint((p - space.lo) / VOXEL).astype(int)
    p, i = (q[((i >= 0) & (i < space.shape)).all(1)] for q in (p, i))
    dome = np.full(space.shape[:2], -1e3)
    np.maximum.at(dome, (i[:, 0], i[:, 1]), p[:, 2])
    dome = dome[tuple(ndimage.distance_transform_edt(dome < -900, return_distances=False, return_indices=True))]
    marks = []
    for side, sign in (("right", -1), ("left", 1)):
        for rib, far in (("sixth", 75), ("eighth", None), ("tenth", 45)):
            q = body.cloud([e for part in ("rib", "costal cartilage") for e in body.by_name.get(f"{side} {rib} {part}", [])], 1.5)
            out = q[:, 0] * sign
            here = out > np.percentile(out, 97) if far is None else np.abs(out - far) < 6
            if far is not None:
                here &= (q[:, 1] < np.median(q[:, 1])) == (rib == "sixth")
            marks.append(q[here].mean(0))
    marks = np.array(marks)
    border = np.polyval(np.polyfit(marks[:, 1], marks[:, 2], 2), space.lo[1] + VOXEL * np.arange(space.shape[1]))
    # the dome does not rise straight behind the ribs: from the border inwards at most this steeply, so that the edge stays even
    inwards = np.maximum(ribs[:, :, round((border.min() + 30 - space.lo[2]) / VOXEL)], 0)
    level = ndimage.gaussian_filter(np.clip(dome, border, border + RISE * inwards), FLOOR / VOXEL)
    return (space.grid[..., 2] - level[:, :, None]).astype(np.float32)


def read(field, points, lo, step):
    return ndimage.map_coordinates(field, ((points - lo) / step).T, order=1, mode="nearest")


def uphill(field, points, lo, step):
    """Direction in which a field grows fastest."""
    g = np.stack([read(field, points + step * e, lo, step) - read(field, points - step * e, lo, step) for e in np.eye(3)], 1)
    return g / np.maximum(np.linalg.norm(g, axis=1), 1e-6)[:, None]


def settle(start, ribs, ground, clear, branches, space, sign):
    """Bend a real lung surface gently, as a whole, until it lies against the chest wall from inside and against the heart and
    great vessels, and encloses its bronchi. No cut anywhere: every step is a smooth shift, first over wide, then over shorter
    distances. start: depth in the lung as a function of points; ribs: depth inside the rib cage; ground: height above the floor;
    clear: distance outside the organs. Returns the shift, on a grid of double width: the new depth at p is start(p + shift(p))."""
    step = 2 * VOXEL
    ribs, ground, clear = (ndimage.gaussian_filter(f, 0.8)[::2, ::2, ::2] for f in (ribs, ground, clear))
    shape, grid, lo = clear.shape, space.grid[::2, ::2, ::2].reshape(-1, 3), space.lo
    shift = np.zeros((3, *shape), np.float32)
    for reach in SETTLE:
        depth = start(grid + shift.reshape(3, -1).T).reshape(shape).astype(np.float32)
        p = marching_cubes(depth, 0)[0] * step + lo
        outwards = -uphill(depth, p, lo, step)
        move = np.zeros_like(p)
        to_ribs, gap = -uphill(ribs, p, lo, step), read(ribs, p, lo, step)
        faces = np.clip(((outwards * to_ribs).sum(1) - 0.3) / 0.4, 0, 1)
        move += np.where(gap < 0, gap, np.minimum(gap, 40) * faces)[:, None] * to_ribs
        gap = read(ground, p, lo, step)  # the floor acts straight up and down
        move[:, 2] -= np.where(gap < 0, np.maximum(gap, -40), np.minimum(gap, 40) * np.clip((-outwards[:, 2] - 0.3) / 0.4, 0, 1))
        to_organ, gap = -uphill(clear, p, lo, step), read(clear, p, lo, step)
        faces = np.clip(((outwards * to_organ).sum(1) - 0.5) / 0.3, 0, 1)
        move += np.where(gap < 0, np.maximum(gap, -30), np.where(gap < BESIDE, gap, 0) * faces)[:, None] * to_organ
        move[:, 0] -= sign * np.minimum(p[:, 0] * sign - 1, 0)  # not beyond the midline
        if sign > 0 and reach <= EDGE[4]:  # cardiac notch: the front edge of the left lung keeps its normal distance from the midline
            gap = p[:, 0] - np.interp(p[:, 2], *EDGE[:2])
            here = np.clip((EDGE[2] - p[:, 1]) / 15, 0, 1) * np.clip((20 - p[:, 2]) / 20, 0, 1)
            move[:, 0] -= np.clip(gap, -20, 40) * np.clip((-outwards[:, 0] - 0.2) / 0.4, 0, 1) * here * EDGE[3]
        lack = ENCLOSE - read(depth, branches, lo, step)
        few = branches[lack > 0]
        points = np.vstack([p, few])
        move = np.vstack([move, lack[lack > 0, None] * -uphill(depth, few, lo, step)])
        weight = np.r_[np.ones(len(p)), np.full(len(few), 3.0)]
        cell = tuple(np.clip(np.rint((points - lo) / step).astype(int), 0, np.array(shape) - 1).T)

        def spread(values):
            out = np.zeros(shape, np.float32)
            np.add.at(out, cell, values)
            return ndimage.gaussian_filter(out, reach / step)

        total = spread(weight) + 1e-6
        push = np.stack([spread(weight * move[:, k]) / total for k in range(3)])
        push *= np.minimum(1, 0.35 * reach / np.maximum(np.sqrt((push ** 2).sum(0)), 1e-6))  # small enough not to fold
        back = grid - push.reshape(3, -1).T
        shift = np.stack([read(s, back, lo, step).reshape(shape) for s in shift]) - push
    return shift


def surface(body, scan, space):
    """The two lungs: a real lung surface, bent until it fills the chest of this body. Returns depth below the surface for each
    side, and how the scan fits before it is bent (for its fissures, which follow the bronchi)."""
    middle = organs(body)
    fit = fit_lungs(scan, body.air, body.trunk, body.cloud([e for n in CAGE for e in body.by_name[n]], 4), np.vstack(list(middle.values()))[::25])
    parts = {n: solid(space, p) for n, p in middle.items()}
    parts["spine"] = np.maximum.accumulate(parts["spine"], axis=1)  # and all that lies behind it, without the marks of single vertebrae
    parts["spine"] = ndimage.gaussian_filter(signed(parts["spine"]), (2 / VOXEL, 2 / VOXEL, EVEN / VOXEL)) > 0
    heart = np.logical_or.reduce([g for n, g in parts.items() if n.startswith("heart")])
    parts["below the heart"] = np.logical_or.accumulate(heart[:, :, ::-1], axis=2)[:, :, ::-1]  # diaphragm and liver, never lung
    whole = np.logical_or.reduce(list(parts.values()))
    # between the organs lies fat, not lung: narrow gaps are filled, and wider ones between the vessels above the heart
    narrow, wide = (ball(ball(np.pad(whole, 16), mm), -mm)[16:-16, 16:-16, 16:-16] for mm in FAT)
    whole = np.where(space.grid[..., 2] > UPPER, wide, narrow)
    clear = ndimage.gaussian_filter(-signed(whole), 1.6 / VOXEL) - CLEAR
    ribs = rib_cage(body, space)
    ribs = space.push(ribs - LINING, body.of(SEGMENTS), 3.0)  # room for the last bronchi
    ground = space.push(floor(body, space, ribs + LINING) - LINING, body.of(SEGMENTS), 6.0, GENTLY)  # the same below, without a dent for each of them
    chest = np.minimum(ribs, ground)
    central = body.cloud([e for codes in CENTRAL.values() for c in codes.split() for e in body.by_id[f"FMA{c}"]])
    atrium = cKDTree(middle["heart_left_atrium"]).query(central)[0]
    central = central[(np.linalg.norm(central, axis=1) < ROOT) | (atrium < FREE)]
    central = central[central[:, 2] < HILUM_TOP]
    tubes = space.away(np.vstack([central, body.trunk, body.trachea])) < OPEN[0] + OPEN[1]
    entrance = ndimage.gaussian_filter(OPEN[1] - signed(tubes), 2 / VOXEL)  # one opening around all of them: negative inside it
    near_hilum = (space.away(central) < 14) & (space.grid[..., 0] > 0) & (space.grid[..., 1] > -35)  # on the left, not at the front edge
    free = space.away(np.vstack([central, body.trunk[np.linalg.norm(body.trunk, axis=1) < ROOT]])) - 1
    depth = {}
    for side, sign in (("R", -1), ("L", 1)):
        points = body.of([s for s in SEGMENTS if s[0] == side])
        lung = lambda p: scan.at(on_scan(fit, p.astype(float), side), side)
        shift = settle(lung, ribs, ground, clear, points, space, sign)
        at = space.grid.reshape(-1, 3)
        d = lung(at + np.stack([read(s, at, space.lo, 2 * VOXEL) for s in shift], 1)).reshape(space.shape)
        print(f"  {side}: median distance to ribs and floor {np.median(np.abs(chest[(np.abs(d) < 1) & (chest < 12)])):.1f} mm")
        lung = np.minimum(np.minimum(d, clear), np.maximum(entrance, d - OPEN[2])) > 0
        sleeve = space.away(points) < SLEEVE  # where a bronchus runs close to the heart or a great vessel
        lung = ball(ball(lung | sleeve, 4), -4) & (np.maximum(np.minimum(clear, free), sleeve) > 0)  # no cracks
        lung = np.where(near_hilum, ball(ball(lung, -HILUM_FRINGE), HILUM_FRINGE), ball(ball(lung, -FRINGE), FRINGE)) | sleeve  # no fringes
        lung |= ball(ball(lung, 8), -8) & (space.away(points) < 9) & (np.minimum(clear, free) > -2)  # the sleeve is bedded in
        lab, _ = ndimage.label(lung)
        lung = ndimage.binary_fill_holes(lab == 1 + np.argmax(np.bincount(lab.ravel())[1:]))
        lung = signed(lung)
        low = np.clip((LOWER_RIM[0] - space.grid[..., 2]) / 15, 0, 1)  # the lower rim is evened out more than the rest
        even = (1 - low) * ndimage.gaussian_filter(lung, 2.8 / VOXEL) + low * ndimage.gaussian_filter(lung, LOWER_RIM[1] / VOXEL)
        lung = lung > 0
        coat = ndimage.gaussian_filter(COAT - space.away(points), 1.6 / VOXEL)  # smoothing must not strip a bronchus bare
        coat = np.where(ndimage.distance_transform_edt(~lung, sampling=VOXEL) < 9, coat, -9)
        depth[side] = np.maximum(even, coat).astype(np.float32)
        print(f"  {side}: least depth of a branch {depth[side][space.index(points)].min():.1f} mm, volume {(depth[side] > 0).sum() * VOXEL ** 3 / 1e6:.2f} L")
    apart = depth["R"] - depth["L"]
    return {"R": np.minimum(depth["R"], apart / 2 - 1), "L": np.minimum(depth["L"], -apart / 2 - 1)}, fit  # the lungs never touch


def fissures(body, scan, fit, space, depth):
    """Height above each fissure of the scan, fitted: moved, tilted and bent a little until the bronchi lie in their lobes."""
    def bend(p):
        x, y, z = ((p - CENTRE) / 60).T
        return np.column_stack([np.ones_like(x), x, y, z, x * x, y * y, z * z, x * y, x * z, y * z])

    out = {}
    for name, side, upper, lower in (("right oblique", "R", ("RUL", "RML"), ("RLL",)), ("horizontal", "R", ("RUL",), ("RML",)), ("left oblique", "L", ("LUL",), ("LLL",))):
        up, down = ([s for l in g for s in LOBES[l]] for g in (upper, lower))
        a, b = body.of(up), body.of(down)
        inside = depth[side] > 0
        if name == "horizontal":
            inside = inside & (out["right oblique"] > 0)
        within = space.grid[inside][::60].astype(float)
        share = sum(NORMAL[s] for s in up) / sum(NORMAL[s] for s in up + down)
        slope = np.zeros(2)
        height = lambda p: scan.at(on_scan(fit, p, side), name) + (p[:, :2] - middle) @ slope
        middle = within[:, :2].mean(0)
        if name == "horizontal":  # stretching made it steeper than in the scan: this takes it back
            on = within[np.abs(height(within)) < 3]
            now = np.linalg.lstsq(np.column_stack([on[:, :2], np.ones(len(on))]), on[:, 2], rcond=None)[0][:2]
            up_ = scan.sheet[name][1][2]
            slope = now + TILT * up_[:2] / up_[2]
        fa, fb, fi, ba, bb, bi = height(a), height(b), height(within), bend(a), bend(b), bend(within)

        def miss(c):
            return np.concatenate([np.maximum(1.5 - fa - ba @ c, 0) * 4 / np.sqrt(len(a)), np.maximum(1.5 + fb + bb @ c, 0) * 4 / np.sqrt(len(b)),
                                   [((1 / (1 + np.exp(-(fi + bi @ c) / 2))).mean() - share) * SHARE[name == "horizontal"]], c[:1] * STIFF[0], c[1:4] * STIFF[1] * (4 if name == "horizontal" else 1), c[4:] * STIFF[2]])

        c = least_squares(miss, np.zeros(10)).x
        f = (height(space.grid.reshape(-1, 3)) + bend(space.grid.reshape(-1, 3)) @ c).reshape(space.shape).astype(np.float32)
        f = space.push(f, a, 1.5)
        f = -space.push(-f, b, 1.5)
        f = ndimage.gaussian_filter(f, 2.5 / VOXEL)
        q, w = f[space.index(a)], f[space.index(b)]
        print(f"  {name} fissure: moved by {np.abs(bi @ c)[np.abs(fi) < 5].mean():.0f} mm on average, upper part {100 * (f[inside] > 0).mean():.0f}% (normal {100 * share:.0f}%),",
              f"bronchi on the wrong side {100 * np.r_[q < 0, w > 0].mean():.1f}%")
        out[name] = f
    r, m, l = out["right oblique"], out["horizontal"], out["left oblique"]
    return {"RUL": meet(r, m), "RML": meet(r, -m), "RLL": -r, "LUL": l, "LLL": -l}


def places(space, depth):
    """Coordinates of a lung: h from top to base, v from front to back, s from the inner to the outer side, each 0 to 1."""
    lung = depth > 0
    x, y, z = np.moveaxis(space.grid, -1, 0)
    top, base = np.percentile(z[lung], [99.9, 0.1])
    front, back = np.percentile(y[lung], [0.1, 99.9])
    with np.errstate(all="ignore"):
        some = lung.any(0)
        first, last = (np.where(some, f(np.where(lung, np.abs(x), fill), axis=0), 0) for f, fill in ((np.min, 1e9), (np.max, -1e9)))
    near = tuple(ndimage.distance_transform_edt(~some, return_distances=False, return_indices=True))
    first, last = (ndimage.gaussian_filter(q[near], 6 / VOXEL) for q in (first, last))
    s = np.clip((np.abs(x) - first) / np.maximum(last - first, 10), 0, 1)
    return np.stack([(top - z) / (top - base), (y - front) / (back - front), s]).astype(np.float32)


def ways(space, inside, box, seeds, veins):
    """Length of the shortest way from each segment's bronchi and arteries, mm; a way across a vein counts as longer."""
    k = max(1, round(3.2 / VOXEL))  # a coarser grid is enough
    near = space.away(veins)[box][::k, ::k, ::k] if len(veins) else np.full(inside[::k, ::k, ::k].shape, 99.0)
    toll = np.where(ndimage.binary_dilation(inside, iterations=k)[::k, ::k, ::k], 1 + VEIN[0] * np.exp(-(near / VEIN[1]) ** 2), 30.0)
    out = []
    for p in seeds:
        starts = np.argwhere(space.mark(p)[box])
        starts = np.unique(np.minimum(starts // k, np.array(toll.shape) - 1), axis=0)
        found = MCP_Geometric(toll).find_costs([tuple(q) for q in starts])[0] * VOXEL * k
        at = np.meshgrid(*(np.arange(n) / k for n in inside.shape), indexing="ij")
        out.append(ndimage.map_coordinates(np.minimum(found, 300), at, order=1, mode="nearest"))
    return np.stack(out).astype(np.float32)


def prepare(body, space, depth, lobe):
    """What `divide` needs for each lobe; does not depend on RULES."""
    where = {side: places(space, depth[side]) for side in "RL"}
    ready = {}
    for name, members in LOBES.items():
        field = meet(depth[name[0]], lobe[name])
        box = tuple(slice(max(q.min() - 6, 0), q.max() + 7) for q in np.nonzero(field > 0))
        cost = ways(space, field[box] > 0, box, [body.of([s], "tree", FAN[s]) for s in members], np.vstack([body.veins[s] for s in members]))
        beside = np.stack([space.away(body.of([s], "air", FAN[s]))[box] for s in members])
        ready[name] = field[box], box, cost, beside, where[name[0]][(slice(None), *box)]
    return ready


def divide(ready, name, rules, fine=False):
    """Depth of every point inside each segment of one lobe, mm; fine: depth in the lobe and distance from the border, for carve()."""
    members, (field, box, way, beside, place) = LOBES[name], ready[name]
    cost, free = way.copy(), np.clip((beside - 3) / LOOSE[name], 0, 1)  # right beside its own branches a segment is never moved
    for k, s in enumerate(members):
        for *planes, weight in rules.get(s, ()):
            planes = planes if isinstance(planes[0], (tuple, list)) else [planes]  # several: only where all of them are passed
            beyond = np.minimum.reduce([np.tensordot(axis, place, 1) - limit for *axis, limit in planes])
            cost[k] += 100 * weight * np.maximum(beyond, 0) * free[k]
    never = np.zeros_like(cost)
    for k, s in enumerate(members):
        if s in NEVER:
            *axis, limit = NEVER[s]
            never[k] = np.clip((np.tensordot(axis, place, 1) - limit) * 20, 0, 1)
    want = np.array([WANTED[s] for s in members])
    soft = smooth_borders(cost, beside, field, want / want.sum(), never)
    # the borders themselves are smoothed once more, inside the lobe only: no steps from single cubes or bronchi
    # and more at the surface, where a single branch close by would give a border a bump that nobody has
    inside, soft = (field > -2).astype(np.float32), np.maximum(soft, -8)
    deep = np.clip((field - 2) / SKIN, 0, 1)
    tight, wide = (np.stack([ndimage.gaussian_filter(s * inside, mm / VOXEL) for s in soft]) / np.maximum(ndimage.gaussian_filter(inside, mm / VOXEL), 1e-3)
                   for mm in (EVENLY, OUTSIDE))
    soft = deep * tight + (1 - deep) * wide
    out = {}
    for k, s in enumerate(members):
        edge = soft[k] - np.delete(soft, k, 0).max(0)
        edge /= np.maximum(np.sqrt(sum(g ** 2 for g in np.gradient(edge, VOXEL))), 0.01)  # about mm from the border
        out[s] = (field, np.clip(edge, -6, 6)) if fine else meet(field, np.clip(edge, -6, 6)) - GAP
    return out


def carve(field, edge):
    """One segment as a surface, on cubes of half the size, so that its edges come out as even lines. Returns points and triangles."""
    near = np.argwhere(np.minimum(field, edge) > -2)
    low, high = np.maximum(near.min(0) - 3, 0), near.max(0) + 4
    box = tuple(slice(a, b) for a, b in zip(low, high))
    field, edge = (ndimage.zoom(ndimage.gaussian_filter(np.clip(f[box], -6, 12), 0.6), 2, order=1, grid_mode=False) for f in (field, edge))
    scale = (np.array(field.shape) - 1) / (np.array([s.stop - s.start for s in box]) - 1)
    body = ndimage.gaussian_filter(meet(field, edge, ROUNDED), 1.0) - GAP
    lab, n = ndimage.label(body > 0)
    if n > 1:
        body = np.where((lab == 1 + np.argmax(np.bincount(lab.ravel())[1:])) | (body <= 0), body, -GAP)
    v, f, _, _ = marching_cubes(np.pad(body, 1, constant_values=-6.0), 0)
    return ((v - 1) / scale + low) * VOXEL, f


def main(folder, scan, out):
    body, scan, space = Body(folder), Scan(Path(scan)), Space()
    depth, fit = surface(body, scan, space)
    ready = prepare(body, space, depth, fissures(body, scan, fit, space, depth))
    made = {}
    for name in LOBES:
        corner = space.lo + VOXEL * np.array([b.start for b in ready[name][1]])
        made |= {s: (d, corner) for s, d in divide(ready, name, RULES, fine=True).items()}
    scene = trimesh.Scene()
    for s in SEGMENTS:
        fields, corner = made[s]
        v, f = carve(*fields)
        v = v + corner
        mesh = trimesh.Trimesh(np.column_stack([v[:, 0], v[:, 2], -v[:, 1]]), f, process=True)
        mesh = max(mesh.split(only_watertight=True), key=lambda q: abs(q.volume))
        trimesh.smoothing.filter_taubin(mesh, iterations=10)
        full = mesh
        for count in range(FACES, 2 * FACES, 500):  # now and then the simpler surface has a hole: then keep a little more
            v, f = fast_simplification.simplify(full.vertices.astype(np.float32), full.faces, target_count=min(count, len(full.faces) - 1))
            mesh = trimesh.Trimesh(v, f, process=True)
            if mesh.is_watertight:
                break
        if mesh.volume < 0:
            mesh = trimesh.Trimesh(mesh.vertices, mesh.faces[:, ::-1], process=False)
        volume = mesh.volume
        mesh = trimesh.graph.smooth_shade(mesh, angle=np.radians(38))  # crisp edges, smooth faces
        mesh.vertex_normals  # make sure smooth normals are exported
        scene.add_geometry(mesh, node_name=f"region_{s}", geom_name=f"region_{s}")
        print(f"{s:6s} {volume / 1000:5.0f} mL")
    Path(out).write_bytes(scene.export(file_type="glb", include_normals=True))


if __name__ == "__main__":
    main(*sys.argv[1:4])
