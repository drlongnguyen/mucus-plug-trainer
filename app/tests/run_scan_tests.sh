#!/bin/sh
cd "$(dirname "$0")" && exec uv run -q --no-project --python 3.12 --with numpy,scipy,trimesh,rtree,networkx,shapely,embreex,pillow python -m unittest "$@" ${MODULES:-test_scan test_lungs test_vessels test_joints test_heart}
