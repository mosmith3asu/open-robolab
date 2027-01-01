# Testbed diagram

The full [testbed](glossary.md) on its pegboard with walls on three sides: arm, leader arm, cameras, task area, monitor, lamp, power and emergency stop. This is a plan. Nothing has been built or measured, and the shapes of both arms are estimates.

![The testbed from the front right, with every part named](images/testbed-overview.png)

The orange dashed lines run from the scene camera to the corners of the task area. The pale blue area is where the arm can move, seen from above. The right wall is only outlined, and the holes aren't drawn.

## Dimensions

All dimensions are in millimeters. Positions are measured from the arm's base axis, the + in both views.

![Top and front views with dimensions](images/testbed-dimensions.png)

- **Exact positions and sizes** are in the tables of the [desk layout](desk-layout.md#positions-and-sizes), [cameras](cameras.md#positions) and [supporting hardware](supporting-hardware.md#positions-and-sizes). Those pages also give the reasons and the clearances.
- **The monitor is your own.** It is drawn to show the space it needs, and isn't in the budget or parts list. The same goes for the computer.
- **The computer isn't drawn.** It goes on the floor to the right, and has no set position.
- **Cables aren't drawn.** They haven't been routed yet.
- **Some shapes are only for looks:** the base plate's thickness, the monitor's neck, the scene camera's body and mount and the leader arm's joints.

## Redraw it

The script reads the same JSON files as the layout checks, so change the numbers there and run it again from the repository root. It takes a few seconds.

```
pip install numpy matplotlib
python hardware/testbed-diagram/draw_testbed.py
```

It also compares the positions and sizes in the three pages' tables with the JSON files, and fails if they differ. On 2027-01-01, on Linux, all 160 numbers matched to within 1 mm, which is rounding in the tables. The tag positions and the wrist camera's position are drawn from the JSON file but aren't part of that comparison. The script does not check that a new layout works. Run the checks on the three pages for that.

Labels are placed for this layout. After a large change, look at both pictures for overlapping text.
