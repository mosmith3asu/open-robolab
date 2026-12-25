# Contributing to Open RoboLab

The project is in early development. The simulation runs: try it with the [quick start](docs/quick-start.md), and [install it with its tests](software/README.md#install) to work on the code. The [README](README.md) describes the project, and the [glossary](docs/glossary.md) defines its terms.

## Propose a change

1. **Check what is already settled.** Read the parts of the [spec](docs/spec.md) your change touches, and search the [decision log](docs/decisions.md).
2. **Ask first if you would change a requirement or reopen a decision.** Open an issue with your reason and any numbers. The project owner must approve a change to the spec before you make it.
3. **Work on a branch.** Use a fork if you can't push to this repository. Keep the branch to one task.
4. **Open a pull request to `main`.** Say what changed, why, what you tested and what you didn't.

If you use a coding agent, have it follow [CLAUDE.md](CLAUDE.md). It opens a pull request only when you ask.

## Where files go

Read the rules for an area before you change it.

| Folder | What goes there | Rules |
|---|---|---|
| [`software/`](software/README.md) | Simulation, control, teleoperation and demo code, with its tests | [Software](.claude/rules/software.md) |
| [`firmware/`](firmware/README.md) | Code for the arm's control board | [Firmware](.claude/rules/firmware.md) |
| [`hardware/`](hardware/README.md) | CAD sources, print files, wiring and parts lists | [Hardware](.claude/rules/hardware.md) |
| `docs/` | Spec, decisions, glossary and guides | [Documentation](.claude/rules/docs.md) |

Leave out model weights and other large generated files.

## Rules for every contribution

- **Test honestly.** Never present an estimate as a measurement.
- **Record lasting choices.** Add a row at the end of the [decision log](docs/decisions.md) with the date, reason and status. If it replaces an older decision, only mark that row `Replaced by D-…`.
- **Use the project's units.** Use SI units and radians in code and data, and millimeters in CAD. Put the unit in a name when it isn't obvious, such as `reach_m`.
- **Call the force sensor module a mock-up.** It has no working electronics.
- **Keep private information out.** Files and commit messages must not contain personal details, credentials or private notes.
- **Stay safe.** Never flash or move real hardware without its owner present and agreeing.

## License

Code is under [Apache 2.0](LICENSE). Hardware designs and documentation are under [CC BY 4.0](LICENSE-DESIGNS). Submit only work that you have the right to share under these licenses.
