"""Pack the meshes for the 3D viewer: writes viewer/parts.json, with points in 0.1 mm, and viewer/wires.json.

    uv run --with trimesh --with numpy --with scipy python hardware/simple-arm/viewer/build_viewer.py

Run simple_arm_model.py first. To look at it, serve this folder: python -m http.server
Add --zigzag for the zigzag arm, which gets its own folder, zigzag/viewer/, with a copy of the page.
"""

import json
import math
import sys
from pathlib import Path

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import wires  # noqa: E402
from which_arm import FOLDER, SIZES, ZIGZAG  # noqa: E402

HERE = Path(__file__).resolve().parent
MESHES, OUT = FOLDER / "meshes", FOLDER / "viewer"
COLORS = {"base": "#c3ccd6", "turning base": "#d3dae1", "upper arm": "#8fbfe6", "elbow housing": "#8fbfe6", "shoulder wire cover": "#76a9d4", "neck cover": "#76a9d4", "elbow wire cover": "#8bbd95", "forearm": "#a4d0ac", "forearm roll housing": "#a4d0ac",
          "forearm roll": "#efc682", "hand": "#f0a868"}
KINDS = {"gearbox": "#b9cf86", "motor": "#4a5460", "wire": "#e8761e", "plug": "#f4d35e", "servo": "#3c4650", "connector": "#d6486a", "bearing": "#7f8b98", "ring": "#d3202c", "gripper": "#cdb8e8"}

if ZIGZAG:
    COLORS = {p: "#eef0f2" for p in ("base", "turning base", "upper arm", "forearm", "forearm roll housing", "hand", "gripper")} | {p: "#dde1e5" for p in ("upper arm cover", "shoulder cap", "elbow cap")} \
        | {p: "#23272c" for p in ("shoulder motor cover", "elbow motor cover", "wrist fork", "wrist servo cover", "tool connector, arm side", "tool connector, module side", "left finger", "right finger")}

out = []
for p in json.loads((MESHES / "parts.json").read_text()):
    if p["name"].endswith("loop"):                 # the page draws these, because they move
        continue
    mesh = trimesh.load(MESHES / p["file"])
    out.append({"name": p["name"], "link": p["link"], "kind": p["kind"], "color": COLORS.get(p["name"], KINDS.get(p["kind"], "#cccccc")),
                "v": np.round(mesh.vertices * 10).astype(int).ravel().tolist(), "f": mesh.faces.ravel().tolist()})
OUT.mkdir(exist_ok=True)
(OUT / "parts.json").write_text(json.dumps(out, separators=(",", ":")))
sizes, layout = SIZES, json.loads((HERE.parents[1] / "joint-layout/layout.json").read_text())
limits = {j["name"]: sizes["limits_deg"].get(j["name"], [round(math.degrees(j[k])) for k in ("min_rad", "max_rad")]) for j in layout["joints"]}
loops = {name: spec | {"size": wires.loop_size(spec, limits[name], wires.SENSE[name])[0], "sense": wires.SENSE[name]} for name, spec in sizes["wires"]["loops"].items()}
(OUT / "wires.json").write_text(json.dumps({"zigzag": ZIGZAG, "limits": limits, "loops": loops, "wrist_loop": sizes["wires"].get("wrist_loop")}, indent=1) + "\n")
print(f"{len(out)} parts, {(OUT / 'parts.json').stat().st_size / 1e6:.1f} MB")
if ZIGZAG:
    page = (HERE / "index.html").read_text(encoding="utf-8").replace("slim Open RoboLab arm with its motors outside", "zigzag Open RoboLab arm with both big motors on one side").replace("Slim robot arm", "Zigzag robot arm")
    (OUT / "index.html").write_text(page, encoding="utf-8", newline="\n")
