"""Build and run the tests of the joint firmware on this computer. Needs Python and a C++ compiler."""

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
CORE = HERE.parent / "core"


def build(source: Path, folder: Path) -> Path:
    """Compile one program together with the joint logic, and return its path."""
    compiler = next((found for name in (os.environ.get("CXX"), "g++", "clang++") if name and (found := shutil.which(name))),
                    None)
    if compiler is None:
        sys.exit("No C++ compiler found. Install g++ or clang++, or set CXX.")
    program = folder / (source.stem + (".exe" if os.name == "nt" else ""))
    subprocess.run([compiler, "-std=c++17", "-O1", "-Wall", "-Wextra", f"-I{CORE}", f"-I{HERE}",
                    *map(str, sorted(CORE.glob("*.cpp"))), str(source), "-o", str(program), "-pthread"], check=True)
    return program


if __name__ == "__main__":
    argparse.ArgumentParser(description=__doc__).parse_args()
    with tempfile.TemporaryDirectory() as folder:
        sys.exit(subprocess.run([str(build(HERE / "test_joint.cpp", Path(folder)))]).returncode)
