"""Check that the modules' inputs and outputs fit together.

Reads module_io.json and docs/modules.md. Needs only Python.
Run from the repository root:

    python docs/module-io/check_module_io.py          # check
    python docs/module-io/check_module_io.py --write  # also refresh the tables in docs/module-io.md
"""

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DOC = HERE.parent / "module-io.md"
MODULES_DOC = HERE.parent / "modules.md"
FIELDS = ("name", "type", "units", "rate")


def sources(data, signal):
    parties = {**data["modules"], **data["outside"]}
    return [p for p, io in parties.items() if signal in io["out"]]


def users(data, signal):
    parties = {**data["modules"], **data["outside"]}
    return [p for p, io in parties.items() if signal in io["in"] + io.get("optional_in", [])]


def setup_modules(data, setup):
    found = set(setup["modules"])
    for group in setup["groups"]:
        found |= set(data["groups"][group])
    return found


def check_signals(data, names):
    """Every input has a source, every output has a use, and shared outputs are explained."""
    errors = []
    signals, modules = data["signals"], data["modules"]
    if set(modules) != set(names):
        errors.append(f"modules differ from modules.md: {sorted(set(modules) ^ set(names))}")
    for party, io in {**modules, **data["outside"]}.items():
        used = io["in"] + io.get("optional_in", []) + io["out"]
        errors += [f"{party} uses unknown signal {s}" for s in used if s not in signals]
        if party in modules and not (io["in"] and io["out"]):
            errors.append(f"{party} has no input or no output")
    for key, signal in signals.items():
        errors += [f"{key} has no {f}" for f in FIELDS if not signal.get(f)]
        made_by, used_by = sources(data, key), users(data, key)
        if not made_by:
            errors.append(f"{key} {signal['name']} is an input without a source")
        if not used_by:
            errors.append(f"{key} {signal['name']} is an output without a use")
        explained = "why_several_sources" in signal
        if len(made_by) > 1 and not explained:
            errors.append(f"{key} {signal['name']} comes from {made_by} without a reason")
        if len(made_by) < 2 and explained:
            errors.append(f"{key} explains several sources but has only {made_by}")
    return errors


def check_setups(data):
    """In each setup, every required input has a source, and something starts every motion."""
    errors = []
    outside = {s for io in data["outside"].values() for s in io["out"]}
    for setup in data["setups"]:
        present = setup_modules(data, setup)
        for key, signal in data["signals"].items():
            made_by = present & set(sources(data, key))
            if made_by and made_by <= set(signal.get("only_copied_by", [])):
                errors.append(f"{setup['demo']}, {setup['side']}, {setup['setup']}: "
                              f"{key} {signal['name']} is only copied by {sorted(made_by)}, nothing starts it")
        made = outside | set(setup["files_from_earlier"])
        for module in present:
            made |= set(data["modules"][module]["out"])
        for module in sorted(present):
            for signal in data["modules"][module]["in"]:
                if signal not in made:
                    name = data["signals"][signal]["name"]
                    errors.append(f"{setup['demo']}, {setup['side']}, {setup['setup']}: "
                                  f"{module} gets no {signal} {name}")
    return errors


def check_demo_table(data, text):
    """The setups use the same modules as the demo table in modules.md."""
    errors = []
    for demo in dict.fromkeys(s["demo"] for s in data["setups"] if s["side"] != "extra"):
        row = re.search(rf"^\| {demo} \|(.*)\|(.*)\|$", text, re.M)
        if not row:
            errors.append(f"{demo} is not in the demo table of modules.md")
            continue
        for side, cell in zip(("real", "simulation"), row.groups()):
            listed = set(data["groups"]["always"]) | set(re.findall(r"\b[HFS]\d+\b", cell))
            for kind, first, last in re.findall(r"\b([HFS])(\d+) to [HFS](\d+)", cell):
                listed |= {f"{kind}{n}" for n in range(int(first), int(last) + 1)}
            if "Real arm" in cell:
                listed |= set(data["groups"]["real_arm"])
            used = set()
            for setup in data["setups"]:
                if (setup["demo"], setup["side"]) == (demo, side):
                    used |= setup_modules(data, setup)
            if listed != used:
                errors.append(f"{demo}, {side}: differs from modules.md in {sorted(listed ^ used)}")
    return errors


def make_tables(data, names):
    signals = data["signals"]
    tables = {}
    for kind in "PWC":
        rows = ["| ID | Signal | From | To | Data type | Units | Rate |", "|---|---|---|---|---|---|---|"]
        for key, s in signals.items():
            if key[0] == kind:
                rows.append(f"| {key} | {s['name']} | {', '.join(sources(data, key))} | "
                            f"{', '.join(users(data, key))} | {s['type']} | {s['units']} | {s['rate']} |")
        tables[f"signals-{kind}"] = rows

    def cell(module, keys, parties, optional=()):
        out = []
        for key in keys:
            others = [p for p in parties(data, key) if p != module]
            mark = ", optional" if key in optional else ""
            out.append(f"{key} {signals[key]['name']} ({', '.join(others)}{mark})")
        return "<br>".join(out)

    rows = ["| Module | Inputs (from) | Outputs (to) | ROS 2 node |", "|---|---|---|---|"]
    for module, io in data["modules"].items():
        inputs = cell(module, io["in"] + io["optional_in"], sources, io["optional_in"])
        node = data["ros2_nodes"].get(module)
        rows.append(f"| **{module}** {names[module]} | {inputs} | {cell(module, io['out'], users)} | "
                    f"{f'`{node}`' if node else 'None'} |")
    tables["modules"] = rows

    rows = ["| Signal | ROS 2 message |", "|---|---|"]
    rows += [f"| {k} {s['name']} | {s['ros2_type']} |" for k, s in signals.items() if "ros2_type" in s]
    tables["ros2"] = rows

    rows = ["| Signal | Sources | Why this isn't an overlap |", "|---|---|---|"]
    rows += [f"| {k} {s['name']} | {', '.join(sources(data, k))} | {s['why_several_sources']} |"
             for k, s in signals.items() if "why_several_sources" in s]
    tables["shared"] = rows
    return {k: "\n".join(v) for k, v in tables.items()}


def fill(text, tables):
    for name, table in tables.items():
        pattern = rf"(<!-- table:{name} -->\n).*?(<!-- end -->)"
        text, count = re.subn(pattern, lambda m: m[1] + table + "\n" + m[2], text, flags=re.S)
        if count != 1:
            raise SystemExit(f"module-io.md needs exactly one place for table {name}")
    return text


def main():
    data = json.loads((HERE / "module_io.json").read_text(encoding="utf-8"))
    modules_text = MODULES_DOC.read_text(encoding="utf-8")
    names = dict(re.findall(r"^\| ([HFS]\d+) \| ([^|]+?) \|", modules_text, re.M))

    errors = check_signals(data, names)
    if not errors:
        errors = check_setups(data) + check_demo_table(data, modules_text)
    if not errors:
        old = DOC.read_text(encoding="utf-8")
        new = fill(old, make_tables(data, names))
        if "--write" in sys.argv:
            DOC.write_text(new, encoding="utf-8", newline="\n")
        elif new != old:
            errors.append("tables in module-io.md are out of date. Run again with --write")
    for error in errors:
        print("FAIL", error)
    if errors:
        raise SystemExit(1)
    print(f"All checks passed: {len(data['modules'])} modules, {len(data['signals'])} signals, "
          f"{len(data['setups'])} setups")


if __name__ == "__main__":
    main()
