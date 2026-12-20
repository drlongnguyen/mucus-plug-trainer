#!/bin/sh
cd "$(dirname "$0")" && exec uv run -q --no-project --python 3.12 --with numpy,scipy,scikit-image,trimesh,rtree,networkx,fast-simplification python -m unittest "$@" test_model
