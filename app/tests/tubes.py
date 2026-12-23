"""The large bronchi of model.glb are divided into named pieces. Some checks need the whole tube of one side again."""
import trimesh

SIDE = {"trunk_right": ("right_main", "right_upper", "intermedius", "middle_lobe", "right_lower", "right_basal"),
        "trunk_left": ("left_main", "left_upper", "left_upper_division", "left_lower", "left_basal")}


def whole(tree):
    """The same parts, plus trunk_right and trunk_left: main bronchus, lobar bronchi and basal trunk as one surface."""
    out = dict(tree)
    for name, pieces in SIDE.items():
        m = trimesh.util.concatenate([trimesh.Trimesh(tree[f"trunk_{p}"].vertices, tree[f"trunk_{p}"].faces, process=False) for p in pieces])
        m.merge_vertices()
        out[name] = max(m.split(only_watertight=False), key=lambda part: len(part.faces))
    return out
