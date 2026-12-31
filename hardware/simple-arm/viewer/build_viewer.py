"""Pack the meshes for the 3D viewer: writes viewer/parts.json, with points in 0.1 mm.

    uv run --with trimesh --with numpy python hardware/simple-arm/viewer/build_viewer.py

Run simple_arm_model.py first. To look at it, serve this folder: python -m http.server
"""

import json
from pathlib import Path

import numpy as np
import trimesh

HERE = Path(__file__).resolve().parent
MESHES = HERE.parent / "meshes"
COLORS = {"base": "#c3ccd6", "turning base": "#d3dae1", "upper arm": "#8fbfe6", "elbow housing": "#8fbfe6", "forearm": "#a4d0ac", "forearm roll housing": "#a4d0ac",
          "forearm roll": "#efc682", "hand": "#f0a868"}
KINDS = {"gearbox": "#b9cf86", "motor": "#737b84", "servo": "#3c4650", "connector": "#d6486a", "bearing": "#7f8b98", "gripper": "#cdb8e8"}

out = []
for p in json.loads((MESHES / "parts.json").read_text()):
    mesh = trimesh.load(MESHES / p["file"])
    out.append({"name": p["name"], "link": p["link"], "kind": p["kind"], "color": COLORS.get(p["name"], KINDS.get(p["kind"], "#cccccc")),
                "v": np.round(mesh.vertices * 10).astype(int).ravel().tolist(), "f": mesh.faces.ravel().tolist()})
(HERE / "parts.json").write_text(json.dumps(out, separators=(",", ":")))
print(f"{len(out)} parts, {(HERE / 'parts.json').stat().st_size / 1e6:.1f} MB")
