"""Join pieces of vessels and heart into ONE smooth surface, then hand out the parts by name.

The source gives every vessel in many pieces that end inside or beside each other. Drawn one by one they look like
pipes stuck together. Here all pieces of one circulation are first joined: the hollow corners where they meet are filled
with a rounding of a given radius, everything else stays as it is. The joined body gets one skin of triangles, and only
this skin is cut into the named parts. So neighbours share the same edge and the same shading: no slit, no step.
Used by build_heart.py and build_vessels.py. All lengths in mm; x left, y back, z up from the carina.
"""
from concurrent.futures import ThreadPoolExecutor

import fast_simplification
import numpy as np
import trimesh
from scipy import ndimage, sparse
from scipy.spatial import cKDTree
from skimage.measure import marching_cubes

FAR = -6.0  # depth outside, away from everything


def measure(mesh):
    """Depth of any point inside a closed mesh (negative outside), measured to its surface."""
    p, f = trimesh.sample.sample_surface(mesh, int(mesh.area / 0.12) + 200, seed=0)
    normal, tree = mesh.face_normals[f] * np.sign(mesh.volume), cKDTree(np.asarray(p))

    def depth(x):
        d, i = tree.query(x, k=4, workers=-1)
        side = np.einsum("ijk,ijk->ij", x[:, None] - tree.data[i], normal[i]).mean(1)
        return np.where(side < -0.3 * d[:, 0], d[:, 0], -d[:, 0])  # beside a needle-sharp tip the side is unclear: outside
    return depth, np.asarray(p)


class Joined:
    def __init__(self, low, high, step):
        self.step, self.lo = step, np.array(low, float) - 6
        self.shape = np.ceil((np.array(high, float) + 6 - self.lo) / step).astype(int)
        self.depth = np.full(self.shape, FAR, np.float32)  # depth inside the nearest piece
        self.pieces = {}  # key: (lowest corner, highest corner, function that gives the depth at any point)

    def box(self, low, high, room=6.0):
        a = np.maximum(((np.array(low) - room - self.lo) / self.step).astype(int), 0)
        b = np.minimum(((np.array(high) + room - self.lo) / self.step).astype(int) + 2, self.shape)
        return tuple(slice(i, j) for i, j in zip(a, b))

    def grid(self, box):
        return np.stack(np.meshgrid(*(self.lo[k] + self.step * np.arange(box[k].start, box[k].stop) for k in range(3)), indexing="ij"), -1)

    def value(self, field, at):
        return ndimage.map_coordinates(field, ((at - self.lo) / self.step).T, order=1, mode="nearest")

    def add_mesh(self, key, mesh, limit=None):
        """One closed piece. `limit`: a function of the points that cuts it where it is negative."""
        depth, p = measure(mesh)
        box = self.box(mesh.bounds[0], mesh.bounds[1])
        at = self.grid(box)
        rough = np.zeros(at.shape[:3], bool)
        rough[tuple(np.clip(np.rint((p - at[0, 0, 0]) / self.step).astype(int), 0, np.array(rough.shape) - 1).T)] = True
        near = ndimage.distance_transform_edt(~rough, sampling=self.step)
        inside = ndimage.binary_erosion(ndimage.binary_fill_holes(ndimage.binary_dilation(rough)))
        band = near < 5
        d = np.where(inside, near, -near).clip(FAR, 20).astype(np.float32)
        d[band] = depth(at[band])
        self.depth[box] = np.maximum(self.depth[box], d if limit is None else np.minimum(d, limit(at)).clip(FAR, 20))
        self.pieces[key] = mesh.bounds[0], mesh.bounds[1], depth

    def add_depth(self, key, low, high, depth, side=None):
        """A piece given as a function of the points. `side`: it gets the name only where this is positive."""
        box = self.box(low, high)
        at = self.grid(box)
        self.depth[box] = np.maximum(self.depth[box], depth(at.reshape(-1, 3)).reshape(at.shape[:3]).clip(FAR, 20))
        self.add_name(key, low, high, depth if side is None else lambda x: np.minimum(depth(x), side(x)))

    def add_name(self, key, low, high, depth):
        self.pieces[key] = np.array(low, float), np.array(high, float), depth

    def fill_corners(self, radius, where=None):
        """Round every hollow corner with this radius, everywhere or only `where` this is 1."""
        full, pad, size = self.depth.copy(), int((2 * radius + 3) / self.step) + 3, 72

        def tile(low):  # small blocks, and only where there is something
            box = tuple(slice(max(a - pad, 0), min(a + size + pad, n)) for a, n in zip(low, self.shape))
            solid = self.depth[box] > 0
            if not solid.any() or solid.all():
                return
            room = [(max(pad - a, 0), max(a + size + pad - n, 0)) for a, n in zip(low, self.shape)]  # nothing beyond the block
            grown = ndimage.distance_transform_edt(~np.pad(solid, room), sampling=self.step) <= radius
            back = np.full(grown.shape, 3.0) if grown.all() else ndimage.distance_transform_edt(grown, sampling=self.step) - radius
            back = ndimage.gaussian_filter(np.clip(back, FAR, 3).astype(np.float32), 1.0) - 0.25 * self.step  # the cubes' steps must not show
            back = back[tuple(slice(a, a + n) for (a, _), n in zip(room, solid.shape))]
            if where is not None:  # fade out towards the border of the region
                back = back - 2 * radius * (1 - np.clip(where[box], 0, 1))
            own = tuple(slice(a, min(a + size, n)) for a, n in zip(low, self.shape))
            full[own] = np.maximum(self.depth[own], back[tuple(slice(o.start - b.start, o.stop - b.start) for o, b in zip(own, box))])

        with ThreadPoolExecutor(4) as pool:
            list(pool.map(tile, [tuple(size * k for k in t) for t in np.ndindex(*(-(-n // size) for n in self.shape))]))
        self.depth = full

    def even(self, amount, where=1.0):
        """Smooth the surface a little."""
        soft = ndimage.gaussian_filter(np.clip(self.depth, FAR, 8), amount / self.step)
        self.depth = np.where(np.abs(self.depth) < 3, self.depth + np.clip(where, 0, 1) * (soft - self.depth), self.depth).astype(np.float32)

    def thick(self, around):
        """Half the width of the widest vessel within this distance."""
        few = max(int(1.6 / self.step), 1)  # coarse cubes are enough
        size = tuple(-(-n // few) for n in self.shape)
        full = np.full([n * few for n in size], FAR, np.float32)
        full[tuple(slice(0, n) for n in self.shape)] = self.depth
        small = full.reshape(size[0], few, size[1], few, size[2], few).max((1, 3, 5))
        small = ndimage.gaussian_filter(ndimage.maximum_filter(small, 2 * int(around / (few * self.step)) + 1), 1.0)
        return small.repeat(few, 0).repeat(few, 1).repeat(few, 2)[tuple(slice(0, n) for n in self.shape)]

    def field(self, low, high, depth):
        """The depth in something else, given as a function of the points, on the same cubes."""
        out, box = np.full(self.shape, FAR, np.float32), self.box(low, high, 0)
        at = self.grid(box)
        out[box] = depth(at.reshape(-1, 3)).reshape(at.shape[:3]).clip(FAR, 20)
        return out

    def carve(self, field):
        self.depth = np.minimum(self.depth, field)

    def inside(self, meshes):
        """Depth inside other closed meshes, on the same cubes."""
        other = Joined(self.lo + 6, self.lo + 6, self.step)
        other.shape, other.depth = self.shape, np.full(self.shape, FAR, np.float32)
        for k, m in enumerate(meshes):
            if (m.bounds[1] > self.lo).all() and (m.bounds[0] < self.lo + self.step * self.shape).all():
                other.add_mesh(k, m)
        return other.depth

    def skin(self, faces):
        """The whole surface with about this many triangles: points, triangles, direction of the surface at each point."""
        lab, n = ndimage.label(self.depth > 0, np.ones((3, 3, 3)))
        size = np.bincount(lab.ravel())
        dust = (size * self.step ** 3 < 4)[lab]
        v, f, _, _ = marching_cubes(np.pad(np.where(dust, -0.1, self.depth), 1, constant_values=FAR), 0)
        full, best = ((v - 1) * self.step + self.lo).astype(np.float32), None
        for more in np.arange(1, 1.13, 0.012):  # the thinning may pinch two folds together along an edge: take the cleanest
            m = trimesh.Trimesh(*fast_simplification.simplify(full, f, target_count=int(more * faces), agg=7), process=True)
            _, i, twice = np.unique(np.sort(m.faces, 1), axis=0, return_inverse=True, return_counts=True)
            m.update_faces(twice[i.ravel()] == 1)  # two triangles back to back enclose nothing
            pinched = (np.unique(np.sort(m.edges, 1), axis=0, return_counts=True)[1] != 2).sum()
            if best is None or pinched < best[0]:
                best = pinched, m
            if pinched == 0:
                break
        m = best[1]
        if m.volume < 0:
            m.invert()
        v = np.array(m.vertices)
        for _ in range(2):  # back onto the true surface, which the thinning has left a little
            v += self.outward(v) * np.clip(self.value(self.depth, v), -0.15, 0.15)[:, None]
        return v, np.array(m.faces), self.outward(v)

    def outward(self, at):
        out = -np.stack([self.value(self.depth, at + self.step * e) - self.value(self.depth, at - self.step * e) for e in np.eye(3)], 1)
        return out / np.maximum(np.linalg.norm(out, axis=1), 1e-6)[:, None]

    def claims(self, v):
        """For every point of the skin the depth in each piece: the deepest one gives the name."""
        keys, out = list(self.pieces), np.full((len(v), len(self.pieces)), -20.0, np.float32)
        for k, (low, high, depth) in enumerate(self.pieces.values()):
            near = ((v > low - 10) & (v < high + 10)).all(1)
            if near.any():
                out[near, k] = depth(v[near]).clip(-20, 20)
        return keys, out


def even_out(f, claim, times=2):
    """Smooth the claims along the skin, so that the border between two names is an even line."""
    n, e = len(claim), np.vstack([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]])
    near = sparse.coo_matrix((np.ones(2 * len(e)), (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), (n, n)).tocsr()
    near = sparse.diags(0.5 / np.maximum(np.asarray(near.sum(1)).ravel(), 1)) @ near
    claim = np.clip(claim, -3, 3)
    for _ in range(times):
        claim = 0.5 * claim + near @ claim
    # specks: a few points of one name in the middle of another
    first = claim.argmax(1)
    same = first[e[:, 0]] == first[e[:, 1]]
    _, group = sparse.csgraph.connected_components(sparse.coo_matrix((np.ones(same.sum()), e[same].T), (n, n)), directed=False)
    size = np.bincount(group)
    biggest = np.zeros(claim.shape[1], int)
    np.maximum.at(biggest, first, size[group])
    speck = (size[group] < 12) & (size[group] < biggest[first])
    claim[speck, first[speck]] = -4
    return claim


def seams(v, f, normal, claim, use=None):
    """Divide the skin among all names at once: every point goes to the strongest claim, triangles across a border are split there.
    So neighbours share exactly the same border points. Returns points, directions, triangles, the name of each triangle, and the
    claims at all points. Only the first `use` claims count."""
    own = claim[:, :use].argmax(1)
    kinds = own[f]
    whole = (kinds == kinds[:, :1]).all(1)
    out, label, points, normals, claims, new = [f[whole]], [kinds[whole, 0]], [v], [normal], [claim], {}
    count = len(v)

    def add(point, direction, claimed):
        nonlocal count
        claims.append(claimed[None])
        points.append(point[None])
        normals.append((direction / max(np.linalg.norm(direction), 1e-6))[None])
        count += 1
        return count - 1

    def between(a, b):
        a, b = min(a, b), max(a, b)
        if (a, b) not in new:
            i, j = own[a], own[b]
            here, there = claim[a, i] - claim[a, j], claim[b, j] - claim[b, i]
            t = np.clip(here / max(here + there, 1e-6), 0.03, 0.97)  # never on top of an old point
            new[a, b] = add(v[a] + t * (v[b] - v[a]), normal[a] + t * (normal[b] - normal[a]), claim[a] + t * (claim[b] - claim[a]))
        return new[a, b]

    more, names = [], []
    for tri in f[~whole]:
        k = own[tri]
        if len(set(k)) == 2:  # one corner stands alone
            n = next(i for i in range(3) if (k == k[i]).sum() == 1)
            a, b, c = np.roll(tri, -n)
            p, q = between(a, b), between(a, c)
            more += [(a, p, q), (p, b, c), (p, c, q)]
            names += [own[a], own[b], own[b]]
        else:
            m = add(v[tri].mean(0), normal[tri].sum(0), claim[tri].mean(0))
            for a, b, c in (tri, np.roll(tri, -1), np.roll(tri, -2)):
                more += [(a, between(a, b), m), (a, m, between(a, c))]
                names += [own[a]] * 2
    if more:
        out.append(np.array(more))
        label.append(np.array(names))
    return np.vstack(points), np.vstack(normals), np.vstack(out), np.concatenate(label), np.vstack(claims)


def lids(v, f, normal):
    """One part of the skin, closed where it was cut."""
    # close the open ends: a fan from the middle of each ring, shaded like the skin around it, so that it does not show
    way = {}
    edges = {(a, b) for t in f for a, b in zip(t, np.roll(t, -1))}
    for a, b in edges:
        if (b, a) not in edges:
            way.setdefault(b, []).append(a)
    lid_v, lid_f, lid_n = [], [], []
    while way:
        start = next(iter(way))
        ring, at = [start], way[start].pop()
        while at != start and at in way and way[at]:
            ring.append(at)
            at = way[at].pop()
        way = {a: b for a, b in way.items() if b}
        if len(ring) >= 3 and at == start:
            lid_f.append((ring, v[ring].mean(0)))
    faces, base = [f], len(v)
    for ring, middle in lid_f:
        n = np.cross(v[ring] - middle, v[np.roll(ring, -1)] - middle).sum(0)
        lid_v.append(middle[None])
        lid_n.append((n / max(np.linalg.norm(n), 1e-9))[None])
        faces.append(np.column_stack([ring, np.roll(ring, -1), np.full(len(ring), base)]))
        base += 1
    return np.vstack([v, *lid_v]), np.vstack([normal, *lid_n]), np.vstack(faces)


def part(v, normal, f):
    """In the coordinates of the app."""
    _, place = np.unique(v.round(4), axis=0, return_inverse=True)
    t = place.ravel()[f]
    f = f[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 2] != t[:, 0])]  # no triangles of zero size
    used, f = np.unique(f, return_inverse=True)
    app = lambda x: np.column_stack([x[:, 0], x[:, 2], -x[:, 1]])
    return trimesh.Trimesh(app(v[used]), f.reshape(-1, 3), vertex_normals=app(normal[used]), process=False)


def grouped(keys, claim, names):
    """One claim for each name: the strongest of its pieces."""
    order = list(dict.fromkeys(names[k] for k in keys))
    of = np.array([order.index(names[k]) for k in keys])
    return order, np.stack([claim[:, of == i].max(1) for i in range(len(order))], 1)


def share_out(v, f, normal, keys, claim, names, chamber=None):
    """Cut the skin into parts. `names`: name of the part for each piece. `chamber`: a part that another file has already cut off
    against all others together; it is cut off here in the same way first, so that the seam is the same."""
    order, all_claims = grouped(keys, claim, names)
    if chamber:
        two, claim = grouped(keys, claim, {k: k if k == chamber else "vessels" for k in keys})
        both = np.hstack([even_out(f, claim), all_claims])
        v, normal, f, label, both = seams(v, f, normal, both, use=len(two))
        f = f[label != two.index(chamber)]
        k = order.index(chamber)
        order, all_claims = order[:k] + order[k + 1:], np.delete(both[:, len(two):], k, 1)
    v, normal, f, label, _ = seams(v, f, normal, even_out(f, all_claims))
    return {n: part(*lids(v, f[label == i], normal)) for i, n in enumerate(order)}


def closed(mesh):
    """No open edge. Two folds may touch along an edge, so an edge can have two or four triangles."""
    _, same = np.unique(np.asarray(mesh.vertices).round(5), axis=0, return_inverse=True)
    return (np.unique(np.sort(same.ravel()[mesh.faces][:, [[0, 1], [1, 2], [2, 0]]].reshape(-1, 2), 1), axis=0, return_counts=True)[1] % 2 == 0).all()


def named(file):
    scene = trimesh.load(file)
    return {n: scene.geometry[scene.graph[n][1]] for n in scene.graph.nodes_geometry}


def upright(mesh):
    """From the coordinates of the app back to mm, x left, y back, z up."""
    v = mesh.vertices
    return trimesh.Trimesh(np.column_stack([v[:, 0], -v[:, 2], v[:, 1]]), mesh.faces, process=True)
