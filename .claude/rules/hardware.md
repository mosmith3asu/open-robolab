---
paths:
  - "hardware/**"
---
# Hardware rules

- Every printed part fits a 220 mm bed and prints in PLA. Keep it clear of hot motors, see D-180.
- NEMA-17 is the main motor. One NEMA-23 is allowed at the shoulder. Smaller steppers are allowed on smaller joints, and servos in end effectors.
- Get torque from gearing. Prefer direct or geared drives, printed where feasible. A belt needs a reason in `docs/decisions.md`.
- Every module uses the common connector. Swaps happen with the power off, using common bolts and plugs.
- The wiring harness is one tidy bundle that may run outside the arm. It must clear every joint's full range.
- Commit the editable CAD source with each exported print file.
- Update the parts list and cost with every part change. The budget is about $670 for the whole testbed before shipping and tax, including the leader arm and cameras.
