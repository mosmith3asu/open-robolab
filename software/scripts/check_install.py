"""Check that the package installs and works on this computer, without the rest of the repository.

    python software/scripts/check_install.py

It builds the package, installs it in a new temporary environment, and from there runs the tests, moves
every simulated joint while timing the updates, and starts the viewer. Your own Python packages stay
unchanged. It needs internet for the downloads and takes about two minutes. The exit code is 1 if a step
failed. With --allow-slow, a computer that can't keep up 200 updates per second is reported but isn't a
failure, which suits shared test machines. With --record, it also installs LeRobot, which downloads up to
some gigabytes, and tests recording. That needs Python 3.12 to 3.14.
"""

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import venv
from pathlib import Path

SOFTWARE = Path(__file__).resolve().parents[1]
TOO_SLOW = 3  # exit code of check_arm


def main():
    parser = argparse.ArgumentParser(prog="python software/scripts/check_install.py")
    parser.add_argument("--allow-slow", action="store_true", help="only report a computer that is too slow")
    parser.add_argument("--record", action="store_true", help="also install and test what recording needs")
    options = parser.parse_args()
    allow_slow = options.allow_slow
    environment = {name: value for name, value in os.environ.items() if name != "PYTHONPATH"}
    failed = []

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        folder = Path(folder).resolve()

        def run(name, *command, accepted=(0,)):
            print(f"\n--- {name}", flush=True)
            code = subprocess.run([str(part) for part in command], cwd=folder, env=environment).returncode
            if code not in accepted:
                failed.append(name)
                print(f"FAILED: {name} (exit code {code})", flush=True)
            return code == 0

        # Build from a copy, so that leftovers of earlier builds can't get into the package
        shutil.copytree(SOFTWARE, folder / "source", ignore=shutil.ignore_patterns("build", "dist", "*.egg-info"))
        venv.create(folder / "new", with_pip=True)
        python = folder / "new" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        pip = [python, "-m", "pip", "--disable-pip-version-check", "--quiet"]
        if run("Build the package", *pip, "wheel", "--no-deps", "--wheel-dir", folder, folder / "source"):
            shutil.rmtree(folder / "source")
            [wheel] = folder.glob("*.whl")
            if run("Install it", *pip, "install", f"{wheel}[record]" if options.record else wheel, "pytest"):
                run("Find it in the new environment", python, "-c",
                    "import open_robolab, sys; print(open_robolab.__file__); "
                    "sys.exit(not open_robolab.__file__.startswith(sys.prefix))")
                # An empty pythonpath makes the tests use the installed package instead of the repository's
                run("Run the tests", python, "-m", "pytest", "-q", "--durations=3", "-p", "no:cacheprovider",
                    "-o", "pythonpath=", SOFTWARE)
                run("Move the arm and time it", python, "-m", "open_robolab.sim.check_arm",
                    accepted=(0, TOO_SLOW) if allow_slow else (0,))
                run("Start the viewer", python, "-m", "open_robolab.viewer", "--seconds", "3", "--no-browser")

    print("\n" + (f"FAILED: {', '.join(failed)}" if failed else "The package installs and works here."))
    return int(bool(failed))


if __name__ == "__main__":
    sys.exit(main())
