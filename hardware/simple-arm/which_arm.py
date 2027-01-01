"""Which arm a script works on: the fork arm in this folder, or the zigzag arm in zigzag/ when called with --zigzag."""

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ZIGZAG = "--zigzag" in sys.argv
FOLDER = HERE / "zigzag" if ZIGZAG else HERE
SIZES = json.loads((FOLDER / ("zigzag_arm.json" if ZIGZAG else "simple_arm.json")).read_text())
