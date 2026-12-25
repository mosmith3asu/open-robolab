# Decision log

Add a new row at the end. Don't edit an old decision: mark it `Replaced by D-…` and add a new row.

| ID | Date | Decision | Reason | Status |
|---|---|---|---|---|
| D-001 | 2026-12-23 | Design an original arm, larger and somewhat stronger than the SO-101 | Owner's choice | Accepted |
| D-002 | 2026-12-23 | Target about 550 mm reach and 0.75 kg payload | Smallest option that is clearly beyond the SO-101 | Replaced by D-031 |
| D-003 | 2026-12-23 | 6 joints plus gripper, with a connector that can later take a 7th | Common industrial layout, and it tests modularity | Accepted |
| D-004 | 2026-12-23 | Swap modules with the power off and edit a config file | Simplest and cheapest option | Accepted |
| D-005 | 2026-12-23 | Parts for one arm with one gripper stay under $400 | Within student reach | Replaced by D-020 |
| D-006 | 2026-12-23 | First demos are teleoperation, VLA and digital twin | They cover robot learning and human-robot interaction with one data path | Accepted |
| D-007 | 2026-12-23 | Use a small leader arm without force feedback | Standard way to collect demonstrations | Accepted |
| D-008 | 2026-12-23 | Simulation runs on any laptop, with ROS 2 as an optional layer | Most people will only try the simulation | Accepted |
| D-009 | 2026-12-23 | Use MuJoCo for physics | Named in the project goal, and lighter than Isaac Sim | Accepted |
| D-010 | 2026-12-23 | Build the simulation before the hardware | Gives an early public release | Accepted |
| D-011 | 2026-12-23 | If the arm release runs late, move the date and keep the specs | Owner's choice | Accepted |
| D-012 | 2026-12-23 | Parts fit a 220 mm bed in PLA or PETG | Any entry-level printer can make them | Accepted |
| D-013 | 2026-12-23 | Ship two grippers and a mock force sensor | Shows the connector's use without building a sensor | Accepted |
| D-014 | 2026-12-23 | Apache 2.0 for code, CC BY 4.0 for designs | Wide reuse with credit | Accepted |
| D-015 | 2026-12-23 | Get torque from gearing. Prefer direct or geared drives to belts, and print gears where feasible | Lower parts cost and a compact arm | Accepted, with a printed planetary gearbox as first candidate |
| D-016 | 2026-12-24 | Allow servos in end effectors | Owner's choice | Accepted |
| D-017 | 2026-12-24 | The wiring harness may run outside the arm | Bypasses the gearboxes and simplifies the design | Accepted |
| D-018 | 2026-12-24 | Emergency stop, speed and joint limits, and defined power-loss behavior are the safety minimum | Basic protection for people and the arm | Accepted |
| D-019 | 2026-12-24 | SI units and radians in code, millimeters in CAD | Common robotics practice, avoids unit mistakes | Set during repository setup, open to change |
| D-020 | 2026-12-24 | The whole testbed costs about $400, including the leader arm, cameras, lighting and mounts | Owner's choice | Replaced by D-043 |
| D-021 | 2026-12-24 | Documentation is under CC BY 4.0, like the designs | One license for everything that isn't code | Accepted |
| D-022 | 2026-12-24 | Contributors open an issue before changing a requirement, then a pull request to `main` | Settles requirements before work is done | Accepted |
| D-023 | 2026-12-25 | Joint order is base turn, shoulder, elbow, forearm roll, wrist pitch, tool roll, with the last three axes crossing at one point and no offsets | Common industrial layout, and joint angles can be solved directly | Set during the arm concept phase, open to change |
| D-024 | 2026-12-25 | Link lengths and joint limits are those in the [joint layout](joint-layout.md) | Gives 550 mm reach, and the best straight-down range of the link splits compared | Replaced by D-033 |
| D-025 | 2026-12-25 | The 0.75 kg payload is the held object only. The gripper's weight comes on top | It is what a user can pick up, and the harder reading of the requirement | Set during the arm concept phase, open to change |
| D-026 | 2026-12-25 | Size the joints for a tool speed of 0.25 m/s and 1 m/s² with the full payload. If NEMA-17 falls short, move slower with heavy loads | The spec sets no speed, and motors can't be chosen without one | Accepted by the owner |
| D-027 | 2026-12-25 | First gearbox to test is a printed two-stage planetary at the shoulder and elbow, with a split-ring planetary as the alternative | Least power lost among compact printed types, and the shoulder is short of power | Accepted for the arm concept, to be confirmed by the one-joint test |
| D-028 | 2026-12-25 | One connector size everywhere, with the ISO 9409-1-50-4-M6 face | Carries the shoulder load, fits the wrist, and takes commercial tools | Set during the arm concept phase, open to change |
| D-029 | 2026-12-25 | Every connector passes 24 V, ground and one two-wire data bus, and each moving module has its own driver or controller | A new module needs no new wires in the arm | Set during the arm concept phase, open to change. D-032 makes 24 V enough for the shoulder. D-034 keeps the elbow on 24 V |
| D-030 | 2026-12-25 | Size the connector for 40 N·m bending and 20 N·m twisting | Twice the worst calculated load with a 7th joint and mock sensor | Set during the arm concept phase, open to change |
| D-031 | 2026-12-25 | Target about 500 mm reach and 0.75 kg payload. 400 mm is an acceptable fallback | Owner's choice, to ease the load on the motors. The payload is unchanged | Accepted |
| D-032 | 2026-12-25 | Allow one NEMA-23 at the shoulder. The other joints keep the NEMA-17 rule | Owner's choice. One NEMA-17 can't drive the shoulder on 24 V with enough margin, and a NEMA-23 can | Accepted. D-034 names the motor |
| D-033 | 2026-12-25 | Upper arm and forearm are 175 mm each, for 500 mm reach. The other lengths and the joint limits in the [joint layout](joint-layout.md) stay | Equal links give the widest straight-down range, and the motors and gripper need the other lengths | Set during the arm concept phase, to be checked by part design |
| D-034 | 2026-12-25 | Motors and ratios are those in [motors and gearing](motor-choice.md): one 23HE22-2804S at the shoulder, NEMA-17 at J1, J3 and J4, pancake NEMA-17 at J5 and J6, all on 24 V | Meets the target margin at every joint except the elbow, which reaches it at 0.18 to 0.22 m/s with the full payload, and uses the motors on hand | Set during the arm concept phase, to be confirmed by the one-joint test |
| D-035 | 2026-12-25 | Limit the motor current to about 85% at the shoulder and 80% at the elbow, and make their last-stage teeth about 30 mm wide | A blocked NEMA-23 at full current could overload the printed teeth and the connector | Set during the arm concept phase, open to change |
| D-036 | 2026-12-25 | When power is lost, short the shoulder and elbow motor windings so that the arm sinks slowly. A brake is the fallback | Costs a relay instead of $33 or more for a brake | Proposed, to be tested on one joint |
| D-037 | 2026-12-25 | The testbed fits a 1200 × 600 mm desk, with positions in the [desk layout](desk-layout.md). The arm and leader arm face the same way, away from the operator, and the task area is 300 × 140 mm | Teleoperation isn't mirrored, the arm reaches the whole task area, and the base can be clamped at the front edge | Set during the testbed phase, open to change |
| D-038 | 2026-12-25 | On this desk, the arm uses the narrower working limits in the [desk layout](desk-layout.md#working-limits), set in the config file | The full joint limits would let it reach the operator and the emergency stop | Set during the testbed phase, open to change |
| D-039 | 2026-12-25 | Two 1080p USB cameras: a scene camera on a post in the rear left corner, and a wrist camera on the gripper's mounting face, as in [the cameras](cameras.md). Four reference tags on the desk tie the pictures to the arm | One fixed camera covers the task area for the VLA and digital twin, from the one free corner the arm can't reach. The wrist camera sees what the arm hides, and is the first to drop if the budget is short | Set during the testbed phase, open to change |
| D-040 | 2026-12-25 | The supporting hardware and its positions are those in [supporting hardware](supporting-hardware.md): supply under the desk, two C-clamps on the arm's base, one on the leader arm, and a lamp at the rear right | Fits the desk and stays clear of both arms | Set during the testbed phase, open to change |
| D-041 | 2026-12-25 | The emergency stop button switches a relay that cuts the arm's 24 V. Releasing it does not restart the arm; a separate start button does | The button can't switch the arm's full current, and the arm must not move by surprise | Set during the testbed phase, circuit still to be designed and tested |
| D-042 | 2026-12-25 | On this desk, J6 stays within ±120° instead of ±180° | The wrist camera would hit the forearm at 180°. A two-finger gripper loses no grasp direction | Set during the testbed phase, open to change |
| D-043 | 2026-12-25 | The whole testbed costs about $670 before shipping and tax, split as in the [budget](supporting-hardware.md#budget) | Owner's choice. The parts for all three first demos don't fit $400 | Accepted |
| D-044 | 2026-12-25 | The testbed is split into the 38 [modules](modules.md) listed there. The arm splits at the connectors in the upper arm, forearm and tool, so its joints travel in pairs | Gives each job one owner, and matches how the arm is designed and swapped | Set during the testbed phase, open to change |
| D-045 | 2026-12-25 | Modules exchange only the signals in [module inputs and outputs](module-io.md), at the rates given there. Every motion target goes through motion control (S6), and each moving arm has its own copy of it | Gives every input a source, and keeps the limits in one place whichever demo or tool moves the arm | Set during the testbed phase, open to change |
| D-046 | 2026-12-25 | The joint firmware has the full joint limits built in, and gets narrower ones for the desk from the config file at each start | The arm must keep to the desk's limits even if the computer fails, and another desk needs others | Set during the testbed phase, to be confirmed with the driver choice |
| D-047 | 2026-12-25 | The computer and monitor are supplied by the user. They are not sourced, bought or counted in the budget | Set by the project owner | Accepted |
| D-048 | 2026-12-25 | Simulated and real arms share the Python class and rules in the [robot interface](robot-interface.md). It adds an *on* state before homing and a mark for unknown joint angles, and a cleared fault always leads to a new start and homing | One set of tests can check every arm, and no program trusts angles from before homing | Set during the arm simulation phase, to be confirmed with the driver choice |
