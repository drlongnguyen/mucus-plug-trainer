"""Build app/public/data/heart.glb: the four chambers of the heart and the great vessels, in the place of the source body.

Usage: build_heart.py <BodyParts3D folder, as for build_model.py> <out.glb>      (after build_model.py)
Build model.glb first: it is read from the output folder. Needs numpy, scipy, scikit-image, trimesh, fast-simplification.
Data: BodyParts3D, (c) The Database Center for Life Science, CC Attribution 4.0 International.

The source has the four cavities and the walls of the two atria, but NO WALLS OF THE VENTRICLES. They are rebuilt:
the coronary vessels of the source run on the outer surface, their inner side about 9 mm from the left cavity and
3.8 mm from the right one, so the walls get this thickness. The muscle then weighs what it does in healthy people.
Five small corrections, because pieces of the source run through each other, stop too early or do not fit:
- where a bronchus of model.glb touches the heart, the heart gives way (since RB7 was turned, see build_model.py, by very little),
- in the source the arch of the azygos vein runs through the right main bronchus: it is moved up and to the side, just
  far enough to pass over it, as it does in the body,
- the upper, tubular part of the right atrium is counted as superior vena cava,
- a few lung veins of the source run through the wall of the right atrium or the left ventricle: these stretches are
  moved out to its surface,
- the aorta keeps its course but not its width: in the source the arch and the descending part are two pieces, 25 and
  17 mm wide, with a step between them; here the width falls evenly, as in healthy men.
Each circulation is one smooth surface, divided by name afterwards (blend.py): right atrium with the caval veins, right
ventricle with the pulmonary arteries, left atrium with the pulmonary veins, left ventricle with the aorta.
The branches of the aortic arch are cut 15 mm above it. The heart is shown at rest in a lying person.
"""
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import trimesh
from scipy import ndimage
from scipy.spatial import cKDTree
from skimage.graph import MCP_Geometric

from blend import Joined, closed, named, share_out, upright
from build_lungs import Body
from build_model import CENTRAL, PIECES, SEGMENTS, TRUNKS, on_left, read_obj

LEFT_WALL, RIGHT_WALL = 9.0, 3.8  # mm
CAVITY = {"left_ventricle": "FJ2422", "right_ventricle": "FJ2423", "left_atrium": "FJ2425", "right_atrium": "FJ2424"}
WALL = {"left_atrium": "FJ2438", "right_atrium": "FJ2439"}
AORTA = ["FJ3413", "FJ3411", "FJ1931"]  # ascending, arch, descending
STUMPS = {"brachiocephalic_artery": "FJ3417", "left_common_carotid": "FJ3483", "left_subclavian": "FJ3479"}
CAVAL = {"brachiocephalic_vein_right": "FJ3583", "brachiocephalic_vein_left": "FJ3482"}
SVC, IVC, AZYGOS = "FJ3645", "FJ3441", "FJ3416"
STUMP = 15.0  # mm
JUMP = -21.0  # mm from the carina: above this the right atrium of the source is only as wide as the vein that enters it
LOWEST = -192.0  # mm: vessels are cut here, just below the lungs
RISE = -50.0, -15.0  # mm from the carina: over this height the azygos vein leaves its old course for the new arch
# Width of the aorta, mm, at the root, at the top of the arch, where the descending part begins (level of the carina) and at
# the lower end. Healthy men: 26.7 +- 3.9 ascending, 20.6 +- 2.8 and 17.6 +- 2.6 descending (Kawel-Boehm 2025, table 64);
# the ascending piece of the source is 24 to 25 mm wide.
WIDTH = 25.0, 23.0, 21.0, 17.6
AWAY = 1.5  # mm between a bronchus and the wall of the heart
# mm: how widely the corners are rounded where great vessels meet the heart and each other, where the arch gives off its
# branches, where the azygos vein enters, and where the lung vessels meet the heart
CORNER, BRANCH, SMALL = 9.0, 4.0, 3.0
# The same for the lung vessels: (radius, half the width that the vessel must have there to get it). Wide joints for the
# wide vessels at the heart, small ones for the branches in the lungs.
CORNERS = (1.0, 0.0), (2.2, 2.0), (4.5, 4.2)
STEP, FINE = 0.8, 0.6  # mm, cubes for the great vessels and for the lung vessels
FACES = {"aorta": 14000, "caval": 17000, "artery": 48000, "vein": 42000}  # triangles of each skin
SKINS = {"artery": "skin-arteries.npz", "vein": "skin-veins.npz"}  # for build_vessels.py, in the source folder
# FMA codes of the lung vessels in the source
ARTERIES = {
    "RB1": "68662 68665", "RB2": "68670 68673", "RB3": "68677 68683 8620", "RB4": "68690 68691", "RB5": "68693 68694",
    "RB6": "68706 68709 68712", "RB8": "68723 68725", "RB9": "68728", "RB10": "68735 68738 68741",
    "LB1_2": "8634 8635", "LB3": "13279", "LB4": "8639", "LB5": "8640", "LB6": "8642", "LB7_8": "8644 8645", "LB9": "8646", "LB10": "8647"}
VEINS = {
    "RB1": "8681 68880 68921", "RB2": "8663", "RB3": "8662 68926 68928", "RB4": "68944 68945", "RB5": "68982 68983",
    "RB6": "8670", "RB7": "9422", "RB8": "8673", "RB9": "9425", "RB10": "9428",
    "LB1_2": "9437 9438", "LB3": "8667", "LB4": "8668", "LB5": "8669", "LB7_8": "8678", "LB9": "9450", "LB10": "9451"}


class Block:
    """A box of small cubes around some points."""

    def __init__(self, points, step, room=14):
        self.step, self.lo = step, points.min(0) - room
        self.shape = np.ceil((points.max(0) + room - self.lo) / step).astype(int)

    def mark(self, points):
        g = np.zeros(self.shape, bool)
        q = np.rint((points - self.lo) / self.step).astype(int)
        g[tuple(q[((q >= 0) & (q < self.shape)).all(1)].T)] = True
        return g

    def solid(self, points):
        """The inside of a closed surface given by dense points."""
        return ndimage.binary_erosion(ndimage.binary_fill_holes(ndimage.binary_dilation(self.mark(points))), iterations=1)

    def depth(self, mask):
        """mm inside (positive) or outside (negative) a shape."""
        out = ndimage.distance_transform_edt(~mask, sampling=self.step) if not mask.all() else np.zeros(self.shape)
        return (ndimage.distance_transform_edt(mask, sampling=self.step) - out).astype(np.float32)

    def height(self):
        return self.lo[2] + self.step * np.arange(self.shape[2])[None, None, :]


def least(*fields):
    out = fields[0]
    for f in fields[1:]:
        out = np.minimum(out, f)
    return out


def middle_line(block, solid, start, step=4.0):
    """The middle line of a bent tube, from its end nearest to `start` to the other end."""
    inside = np.argwhere(solid)
    first = inside[np.linalg.norm(inside * block.step + block.lo - start, axis=1).argmin()]
    way = MCP_Geometric(np.where(solid, 1.0, 1e6)).find_costs([tuple(first)])[0][tuple(inside.T)] * block.step
    p = inside * block.step + block.lo
    line = np.array([p[np.abs(way - a) < step].mean(0) for a in np.arange(step, way[way < 1e5].max() - step, step)])
    return ndimage.gaussian_filter1d(line, 2, axis=0, mode="nearest")


def even_tube(block, line, width):
    """A tube around a line with the given widths; returns depth, mm."""
    fine = np.linspace(0, len(line) - 1, 12 * len(line))
    q = np.column_stack([np.interp(fine, np.arange(len(line)), line[:, k]) for k in range(3)])
    w = np.interp(fine, np.arange(len(line)), width)
    grid = np.stack(np.meshgrid(*(block.lo[k] + block.step * np.arange(block.shape[k]) for k in range(3)), indexing="ij"), -1)
    d, i = cKDTree(q).query(grid.reshape(-1, 3))
    return (w[i] / 2 - d).reshape(block.shape).astype(np.float32)


def source(body, *elements):
    """Closed pieces of the source, mm from the carina."""
    return [trimesh.Trimesh(m.vertices - body.carina, m.faces, process=True) for m in (read_obj(body.files[e]) for e in elements)]


def central(body, name):
    """The pieces of a vessel between heart and lung (the mesh that carries the code itself, not its branches)."""
    return [e for c in CENTRAL[name].split() for e in body.by_id[f"FMA{c}"]
            if f"Concept ID : FMA{c}\n" in body.files[e].read_text(encoding="utf8")[:900]]


# the pieces of the right and of the left stem in model.glb
LARGE = [{name for piece in PIECES for name in piece[:2] if on_left(piece[0]) == left} for left in (False, True)]


def airways(body):
    return np.vstack([body.trunk, *(body.air[s] for s in SEGMENTS)])


def aorta_line(body, ventricle, block):
    """Middle line and width of the aorta, from the aortic valve to the lower end."""
    cloud = lambda *e: body.cloud(list(e), 0.45)
    v = Block(cloud(*AORTA), 0.8, 18)
    solid = ndimage.binary_closing(np.logical_or.reduce([v.solid(cloud(e)) for e in AORTA]), iterations=4)
    root = cloud(AORTA[0])
    line = middle_line(v, solid, root[root[:, 2] < root[:, 2].min() + 3].mean(0))
    # it begins at the valve: where the line leaves the cavity of the left ventricle
    inside = ndimage.map_coordinates(ventricle, ((line - block.lo) / block.step).T, order=1, mode="nearest")
    line = line[max(int(np.argmax(inside < 1)), 0):]
    top = line[:, 2].argmax()
    turn = top + np.argmin(np.abs(line[top:, 2]))
    long = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
    width = ndimage.gaussian_filter1d(np.interp(long, long[[0, top, turn, -1]], WIDTH), 4, mode="nearest")
    ends = np.vstack([line, line[-1] + 3 * (line[-1] - line[-2])])
    return ends, np.r_[width, width[-1]]


def chambers(body):
    """Depth inside the four chambers, mm, on one block of cubes. The ventricles get walls, the atria have their own."""
    cloud = lambda *e: body.cloud(list(e), 0.45)
    cavity = {c: cloud(e) for c, e in CAVITY.items()}
    wall = {c: cloud(e) for c, e in WALL.items()}
    b = Block(np.vstack([*cavity.values(), *wall.values()]), 1.0)
    inner = {c: b.depth(b.solid(p)) for c, p in cavity.items()}
    line, width = aorta_line(body, inner["left_ventricle"], b)
    aorta = even_tube(b, line, width)
    arteries = b.depth(b.solid(np.vstack([cloud(*central(body, n)) for n in CENTRAL if n.startswith("artery")])))
    lv, rv = inner["left_ventricle"], inner["right_ventricle"]
    atrium = {c: b.depth(b.solid(wall[c]) | (inner[c] > 0)) for c in WALL}
    la = least(atrium["left_atrium"], -lv, -rv)
    ra = least(atrium["right_atrium"], -lv, -rv, -la)
    # a pocket between the walls of the two atria (0.4 mL) would become an island of the right atrium inside the left one
    lab, _ = ndimage.label(ra > 0)
    island = (lab > 0) & (lab != 1 + np.argmax(np.bincount(lab.ravel())[1:]))
    la = np.maximum(la, b.depth(ndimage.binary_dilation(island, iterations=2)))  # nothing else moves
    ra = least(ra, -la)
    septum = ((lv + LEFT_WALL) - (rv + RIGHT_WALL)) / 2
    bronchi = (ndimage.distance_transform_edt(~b.solid(airways(body)), sampling=b.step) - AWAY - 1).astype(np.float32)
    depth = {"left_ventricle": least(lv + LEFT_WALL, -la, -ra, septum), "right_ventricle": least(rv + RIGHT_WALL, -la, -ra, -septum, -aorta),
             "left_atrium": least(la, -aorta, -arteries), "right_atrium": least(ra, -aorta)}
    depth = {c: ndimage.gaussian_filter(np.clip(least(d, bronchi), -12, 12), 1.0) for c, d in depth.items()}
    return b, depth, (line, width)


def segmental(body):
    """Names of the pieces of each segmental artery and vein, as the source gives them."""
    parts = {}
    for kind, table, word in (("artery", ARTERIES, "arter"), ("vein", VEINS, "vein")):
        for s in SEGMENTS:
            elements = list(dict.fromkeys(e for c in table.get(s, "").split() for e in body.by_id[f"FMA{c}"] if e not in body.stray))
            assert all(word in body.files[e].read_text(encoding="utf8")[:900].lower() for e in elements), (kind, s)
            if elements:
                parts[f"{kind}_{s}"] = elements
    return parts


def bounds(*meshes):
    return np.min([m.bounds[0] for m in meshes], 0), np.max([m.bounds[1] for m in meshes], 0)


def azygos(body):
    """The azygos vein, its arch moved over the right main bronchus by the smallest move up and to the right."""
    vein = source(body, AZYGOS)[0]
    p = body.cloud([AZYGOS], 0.6)
    airway = cKDTree(np.vstack([airways(body), body.trachea]))
    tube = Block(np.vstack([body.trunk, body.trachea]), 1.0)
    within = tube.solid(np.vstack([body.cloud([e for n, e in TRUNKS.items() if n != "trunk_trachea"], 0.45), body.cloud([TRUNKS["trunk_trachea"]], 0.45)]))

    def along(z):
        a = np.clip((z - RISE[0]) / (RISE[1] - RISE[0]), 0, 1)
        return a * a * (3 - 2 * a)

    some = p[::5]
    for _, up, side in sorted((np.hypot(up, side), up, side) for up in range(0, 26) for side in range(0, 13)):
        q = some + np.outer(along(some[:, 2]), [-side, 0, up])
        k = np.rint((q - tube.lo) / tube.step).astype(int)
        ok = ((k >= 0) & (k < tube.shape)).all(1)
        if not within[tuple(k[ok].T)].any() and airway.query(q)[0].min() > 1.2:
            break
    else:
        raise ValueError("no way for the azygos vein over the right main bronchus")
    vein.vertices = vein.vertices + np.outer(along(vein.vertices[:, 2]), [-side, 0, up])
    print(f"azygos arch moved up by {up} mm and to the right by {side} mm; its top is now {vein.vertices[:, 2].max():.0f} mm above the carina")
    return vein


class Chamber:
    """The depth inside one chamber, at any point."""

    def __init__(self, block, depth):
        self.lo, self.step, self.depth = block.lo, block.step, depth
        self.low, self.high = block.lo + 8, block.lo + block.step * block.shape - 8

    def __call__(self, x):
        return ndimage.map_coordinates(self.depth, ((x - self.lo) / self.step).T, order=1, mode="nearest")


def aside(pieces, chambers):
    """In the source a few lung veins run inside the wall of the heart. Move these stretches just out of it, all pieces
    together, so that the way of a vein stays smooth and nothing comes apart."""
    before = {e: m.vertices.copy() for e, m in pieces.items()}
    for _ in range(12):
        p = np.vstack([np.vstack([m.vertices, m.sample(int(m.area / 2) + 20, seed=0)]) for m in pieces.values()])
        push = np.zeros_like(p)
        for c in chambers:
            deep = c(p) + 0.5
            deep = np.where(((p > c.low) & (p < c.high)).all(1), deep, 0)
            out = -np.stack([c(p + e) - c(p - e) for e in np.eye(3) * 1.5], 1)
            out /= np.maximum(np.linalg.norm(out, axis=1), 1e-6)[:, None]
            push += np.maximum(deep, 0)[:, None] * out
        size = np.linalg.norm(push, axis=1)
        if size.max() < 0.4:
            break
        hot = size > 0.05
        tree, size, push = cKDTree(p[hot]), size[hot], push[hot]
        for m in pieces.values():
            d, i = tree.query(m.vertices, k=min(40, hot.sum()), distance_upper_bound=16)
            i = np.minimum(i, hot.sum() - 1)
            weight = np.where(np.isfinite(d), np.exp(-(np.where(np.isfinite(d), d, 0) / 6) ** 2) * (size[i] + 1e-3) ** 2, 0)
            total = weight.sum(1)
            near = np.where(np.isfinite(d[:, 0]), np.exp(-(np.where(np.isfinite(d[:, 0]), d[:, 0], 0) / 6) ** 2), 0)
            m.vertices = m.vertices + near[:, None] * (weight[..., None] * push[i]).sum(1) / np.maximum(total, 1e-9)[:, None]
    for e, m in pieces.items():
        way = np.linalg.norm(m.vertices - before[e], axis=1).max()
        if way > 1:
            print(f"  {e} moved out of the wall of the heart, by up to {way:.1f} mm")


def apart(joined, others):
    """The rounding must not grow into the other chambers."""
    for c in others:
        joined.carve(-joined.field(c.low, c.high, c))


def left_side(body, chamber, others, line, width, air):
    """Left ventricle, aorta and the first part of its three branches."""
    j = Joined(np.minimum(line.min(0) - 14, chamber.low), np.maximum(line.max(0) + [14, 14, 32], chamber.high), STEP)
    fine = np.linspace(0, len(line) - 1, 12 * len(line))
    path = cKDTree(np.column_stack([np.interp(fine, np.arange(len(line)), line[:, k]) for k in range(3)]))
    half = np.interp(fine, np.arange(len(line)), width) / 2
    first = (line[1] - line[0]) / np.linalg.norm(line[1] - line[0])

    def aorta(x):
        d, i = path.query(x, workers=-1)
        below = np.where(i < 120, (x - line[0]) @ first + 1, 20)  # nothing below the valve, but the descending part goes on
        return least(half[i] - d, below, x[:, 2] - LOWEST)

    def stump(x):  # up to 15 mm from the wall of the arch
        return STUMP - path.query(x, workers=-1)[0] + half.max()

    j.add_depth("great_aorta", line.min(0) - 14, line.max(0) + 14, aorta)
    j.add_depth("heart_left_ventricle", chamber.low, chamber.high, chamber)
    for n, e in STUMPS.items():
        j.add_mesh(f"great_{n}", source(body, e)[0], limit=stump)
    j.fill_corners(BRANCH)
    j.even(0.8)
    apart(j, others)
    j.carve(-j.inside(air) - 1)
    return finish(j, FACES["aorta"], {k: k for k in j.pieces})


def right_side(body, chamber, others, aorta, air):
    """Right atrium, caval veins, brachiocephalic veins and azygos vein."""
    pieces = {"great_svc": source(body, SVC)[0], "great_ivc": source(body, IVC)[0], **{f"great_{n}": source(body, e)[0] for n, e in CAVAL.items()}}
    vein, whole = azygos(body), lambda x: x[..., 2] - LOWEST
    low, high = bounds(vein, *pieces.values())
    j = Joined(np.minimum(np.maximum(low, [-1e9, -1e9, LOWEST - 4]), chamber.low), np.maximum(high, chamber.high), STEP)
    for n, m in pieces.items():
        j.add_mesh(n, m, limit=whole)
    # the tubular top of the atrium gets the name of the superior vena cava; the surface itself has no cut there.
    # The atrial appendage, further to the left, reaches higher and keeps its name.
    p = pieces["great_svc"].vertices
    edge = p[p[:, 2] < p[:, 2].min() + 6][:, 0].max() + 4
    top = lambda x: np.minimum(x[:, 2] - JUMP, edge - x[:, 0])
    j.add_depth("heart_right_atrium", chamber.low, chamber.high, chamber, side=lambda x: -top(x))
    j.add_name("top", chamber.low, chamber.high, lambda x: np.minimum(chamber(x), top(x)))
    before = j.depth.copy()
    j.fill_corners(CORNER)
    j.even(1.0)
    lung = j.inside([m for n in CENTRAL for m in source(body, *central(body, n))])
    j.depth = np.maximum(np.minimum(j.depth, -lung - 0.3), before)  # the rounding leaves room for the lung vessels
    j.add_mesh("great_azygos", vein, limit=whole)
    j.fill_corners(SMALL)
    apart(j, others)
    j.carve(-j.inside(aorta) - 0.3)
    j.carve(-j.inside(air) - 1)
    return finish(j, FACES["caval"], {**{k: k for k in j.pieces}, "top": "great_svc"})


def lung_side(body, name, chamber, others, kind, aorta, air, folder):
    """All lung arteries with the right ventricle, or all lung veins with the left atrium. Leaves the skin for build_vessels.py."""
    elements = [e for n, p in segmental(body).items() if n.startswith(kind) for e in p]
    elements += [e for n in CENTRAL if n.startswith(kind) for e in central(body, n)]
    pieces = dict(zip(elements, source(body, *elements)))
    if kind == "vein":
        aside(pieces, others)
    low, high = bounds(*pieces.values())
    j = Joined(np.minimum(low, chamber.low), np.maximum(high, chamber.high), FINE)
    for e, m in pieces.items():
        j.add_mesh(e, m)
    vessels = j.depth.copy()
    j.add_depth(name, chamber.low, chamber.high, chamber)
    for radius, half in CORNERS:
        j.fill_corners(radius, where=j.thick(2 * radius) - half + 0.5 if half else None)
    j.even(1.2, where=j.thick(3) - 4)  # flat ends of small branches just show through the wall of the wide vessels
    around = np.max([j.inside(aorta) + 0.3, j.inside(air) + 0.5, *(j.field(c.low, c.high, c) for c in others)], 0)
    j.carve(np.maximum(-around, vessels))  # but nothing is cut from a vessel of the source
    v, f, n = j.skin(FACES[kind])
    keys, claim = j.claims(v)
    lost = [e for e, m in pieces.items() if (j.value(j.depth, m.sample(400, seed=0)) < -0.5).mean() > 0.05]
    assert not lost, f"pieces of the source are missing: {lost}"
    np.savez(Path(folder) / SKINS[kind], points=v, triangles=f, direction=n, pieces=np.array(keys), claim=claim)
    return {name: share_out(v, f, n, keys, claim, {k: k if k == name else "vessels" for k in keys})[name]}


def finish(joined, faces, names):
    v, f, n = joined.skin(faces)
    return share_out(v, f, n, *joined.claims(v), names)


def main(folder, out):
    body = Body(folder)
    b, depth, (line, width) = chambers(body)
    room = {c: Chamber(b, d) for c, d in depth.items()}
    tree = {n: m for n, m in named(Path(out).parent / "model.glb").items() if n != "trunk_trachea"}
    tubes = [upright(trimesh.util.concatenate([m for n, m in tree.items() if n in names])) for names in LARGE]  # one piece is open where the next begins
    air = [part for t in tubes for part in t.split(only_watertight=False) if len(part.faces) > 20] + [upright(m) for n, m in tree.items() if n not in LARGE[0] | LARGE[1]]
    others = {c: [r for k, r in room.items() if k != c] for c in room}
    made = left_side(body, room["left_ventricle"], others["left_ventricle"], line, width, air)
    left = [upright(m) for m in made.values()]
    with ProcessPoolExecutor(3) as pool:
        jobs = [pool.submit(right_side, body, room["right_atrium"], others["right_atrium"], left, air),
                pool.submit(lung_side, body, "heart_right_ventricle", room["right_ventricle"], others["right_ventricle"], "artery", left, air, folder),
                pool.submit(lung_side, body, "heart_left_atrium", room["left_atrium"], others["left_atrium"], "vein", left, air, folder)]
        for job in jobs:
            made |= job.result()
    scene = trimesh.Scene()
    for n, m in made.items():
        print(f"{n:34s} {m.volume / 1000:6.1f} mL {len(m.faces):6d} triangles{'' if closed(m) else '   NOT CLOSED'}")
        scene.add_geometry(m, node_name=n, geom_name=n)
    Path(out).write_bytes(scene.export(file_type="glb", include_normals=True))
    print(f"{Path(out).stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main(*sys.argv[1:3])
