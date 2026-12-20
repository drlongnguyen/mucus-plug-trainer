"""Centreline tree of an airway outline. Positions are in mm: +R patient's right, +A front, +S head."""
import networkx as nx
import nibabel as nib
import numpy as np
from scipy import ndimage
from skimage.morphology import skeletonize


def load_mask(path):
    """The airway outline in standard orientation, largest connected part only."""
    img = nib.as_closest_canonical(nib.load(path))
    mask = np.asarray(img.dataobj) > 0
    lab, n = ndimage.label(mask, np.ones((3, 3, 3)))
    return lab == 1 + np.argmax(ndimage.sum(mask, lab, range(1, n + 1))), img


def build_tree(mask, img):
    """Returns (tree, root node, node positions in mm, node radii in mm). Short side spurs are removed."""
    size = np.array(img.header.get_zooms()[:3])
    box = ndimage.find_objects(mask.astype(np.uint8))[0]
    offset = np.array([s.start for s in box]) - 1
    crop = np.pad(mask[box], 1)
    inside = ndimage.distance_transform_edt(crop, sampling=size)
    p = np.argwhere(skeletonize(crop))
    index = {tuple(q): k for k, q in enumerate(p)}
    steps = [(a, b, c) for a in (-1, 0, 1) for b in (-1, 0, 1) for c in (-1, 0, 1) if (a, b, c) > (0, 0, 0)]
    g = nx.Graph()
    g.add_nodes_from(range(len(p)))
    for q, k in index.items():
        for d in steps:
            other = index.get((q[0] + d[0], q[1] + d[1], q[2] + d[2]))
            if other is not None:
                g.add_edge(k, other, w=float(np.linalg.norm(np.array(d) * size)))
    g = g.subgraph(max(nx.connected_components(g), key=len)).copy()
    pos, radius = nib.affines.apply_affine(img.affine, p + offset), inside[tuple(p.T)]
    tree = nx.minimum_spanning_tree(g, weight="w")
    root = max((k for k in tree if tree.degree(k) == 1), key=lambda k: pos[k][2])
    for _ in range(3):
        dist = nx.single_source_dijkstra_path_length(tree, root, weight="w")
        parent = dict(nx.bfs_predecessors(tree, root))
        spurs = []
        for k in [k for k in tree if tree.degree(k) == 1 and k != root]:
            path = [k]
            while path[-1] in parent and tree.degree(parent[path[-1]]) == 2:
                path.append(parent[path[-1]])
            fork = parent.get(path[-1])
            if fork is not None and tree.degree(fork) > 2 and dist[k] - dist[fork] < radius[fork] + 2.5:
                spurs += path
        if not spurs:
            break
        tree.remove_nodes_from(spurs)
    return tree, root, pos, radius


def branches(tree, root):
    """The tree as a list of {id, parent, nodes, children}; a branch runs from one fork to the next."""
    children = {}
    for k, v in dict(nx.bfs_predecessors(tree, root)).items():
        children.setdefault(v, []).append(k)
    out, todo = [], [(root, None)]
    while todo:
        node, up = todo.pop()
        nodes = [node]
        while len(children.get(nodes[-1], [])) == 1:
            nodes.append(children[nodes[-1]][0])
        out.append(dict(id=len(out), parent=up, nodes=nodes, children=[]))
        if up is not None:
            out[up]["children"].append(out[-1]["id"])
        todo += [(c, out[-1]["id"]) for c in children.get(nodes[-1], [])]
    return out
