# Open RoboLab

An open-source, low-cost desktop robotics testbed: an original 3D-printed 6-joint arm with interchangeable modules, a matching simulation, and demos you can run with or without the hardware.

**Status:** early development. The arm exists only in simulation. You can already steer it and pick up objects.

**Try it:** follow the [quick start](docs/quick-start.md). You need only a Windows or Linux computer.

## Planned demos

- Teleoperation with a small leader arm, gamepad or keyboard
- Vision-language-action (VLA) models
- Digital twin
- Agentic control and classical control, in later releases

## Repository layout

| Folder | Contents |
|---|---|
| `software/` | Python package: simulation, control, teleoperation, demos |
| `firmware/` | Code that runs on the arm's control board |
| `hardware/` | CAD, print files, wiring and parts lists |
| `docs/` | Spec, decisions, glossary and guides |

To see what the project aims for, read the [spec](docs/spec.md). To propose a change, read the [contributing guide](CONTRIBUTING.md).

## License

Code is under [Apache 2.0](LICENSE). Hardware designs and documentation are under [CC BY 4.0](LICENSE-DESIGNS).
