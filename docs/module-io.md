# Module inputs and outputs

What goes into and comes out of each of the 38 [modules](modules.md): the data type, units, rate, and the ROS 2 node if it has one. This is a design. None of it has been built or timed.

The data for code is in [`module_io.json`](module-io/module_io.json). The tables here are made from it, so change that file and [run the check](#how-it-was-checked).

## Result

- **Everything connects.** Every input has a source and every output has a use, in each demo on the real testbed and in simulation.
- **No two modules share a job.** Several modules can send the same signal, but each case has a [reason](#overlaps).
- **Every way of moving the arm ends in S6.** Eight modules can send a motion target. S6 obeys one at a time.
- **11 modules can run as ROS 2 nodes.** None of them needs ROS 2 otherwise.

## Rules for every signal

- **Units:** SI and radians.
- **Frame:** positions are in the [arm's base frame](joint-layout.md#joints).
- **Joint angles:** at the joint, after the gearing, in the order and direction of the [joint layout](joint-layout.md#joints). A 7th joint adds one value.
- **Pose:** a position x, y, z in meters and a direction as a quaternion w, x, y, z, the order [MuJoCo uses][mujoco]. ROS 2 uses x, y, z, w, and only S17 converts.
- **Finger opening:** the gap between the fingertips in meters. A second gripper without fingers would need its own meaning.
- **Time:** every message from C7 to C15 carries the time it was made, in seconds. All S modules read the same clock on the computer. A picture is stamped when it arrives.

## Inputs and outputs of each module

*Optional* means that the module also works without that input. Some demos don't have it.

<!-- table:modules -->
| Module | Inputs (from) | Outputs (to) | ROS 2 node |
|---|---|---|---|
| **H1** Base and shoulder | P3 Switched supply (H10)<br>W1 Motor current (F1) | P4 Common connector (H2, H3, H4, H5, H6, H7)<br>W2 Motor angle and home sensor (F1) | None |
| **H2** Elbow and forearm | P4 Common connector (H1, H3, H6, H7)<br>W1 Motor current (F1) | P4 Common connector (H3, H4, H5, H6, H7)<br>W2 Motor angle and home sensor (F1) | None |
| **H3** Wrist | P4 Common connector (H1, H2, H6, H7)<br>W1 Motor current (F1) | P4 Common connector (H2, H4, H5, H6, H7)<br>W2 Motor angle and home sensor (F1) | None |
| **H4** First gripper | P4 Common connector (H1, H2, H3, H6, H7)<br>W3 Servo signal (F2) | P9 Grip (H14) | None |
| **H5** Second gripper | P4 Common connector (H1, H2, H3, H6, H7)<br>W3 Servo signal (F2) | P9 Grip (H14) | None |
| **H6** Mock sensor | P4 Common connector (H1, H2, H3, H7) | P4 Common connector (H2, H3, H4, H5, H7) | None |
| **H7** 7th joint | P4 Common connector (H1, H2, H3, H6)<br>W1 Motor current (F1) | P4 Common connector (H2, H3, H4, H5, H6)<br>W2 Motor angle and home sensor (F1) | None |
| **H8** Arm data link | P5 USB power (H16)<br>W6 Arm messages, computer side (S4)<br>W8 Arm replies, arm side (F1, F2) | W7 Arm messages, arm side (F1, F2)<br>W9 Arm replies, computer side (S4) | None |
| **H9** Power supply | P1 Mains power (Wall socket) | P2 Fused supply (H10) | None |
| **H10** Emergency stop | P2 Fused supply (H9)<br>P7 Stop and start presses (Operator) | P3 Switched supply (H1) | None |
| **H11** Leader arm | P5 USB power (H16)<br>P6 Hand on the leader arm (Operator) | W4 Leader sensor signals (F3) | None |
| **H12** Scene camera | P5 USB power (H16)<br>P11 Scene in view (H14)<br>W11 Camera controls (S9) | W10 Camera video (S9) | None |
| **H13** Wrist camera | P5 USB power (H16)<br>P11 Scene in view (H14)<br>W11 Camera controls (S9) | W10 Camera video (S9) | None |
| **H14** Task set | P10 Light (H15)<br>P9 Grip (H4, H5, optional) | P11 Scene in view (H12, H13) | None |
| **H15** Lamp | P1 Mains power (Wall socket) | P10 Light (H14) | None |
| **H16** Computer | P1 Mains power (Wall socket)<br>P8 Keys, sticks and typing (Operator)<br>W14 Text for the operator (S2, S14, S16)<br>W15 3D view (S11, optional) | P5 USB power (H8, H11, H12, H13)<br>P12 Screen (Operator)<br>W12 Keys and sticks (S7)<br>W13 Typed text (S2, S14, S16) | None |
| **F1** Joint firmware | W2 Motor angle and home sensor (H1, H2, H3, H7)<br>W7 Arm messages, arm side (H8) | W1 Motor current (H1, H2, H3, H7)<br>W8 Arm replies, arm side (H8) | None |
| **F2** Gripper firmware | W7 Arm messages, arm side (H8) | W3 Servo signal (H4, H5)<br>W8 Arm replies, arm side (H8) | None |
| **F3** Leader arm firmware | W4 Leader sensor signals (H11) | W5 Leader raw readings (S8, S16) | None |
| **S1** Testbed settings | C2 Settings file (Operator)<br>C3 Measured offsets (S16, optional) | C1 Settings (S2, S3, S4, S5, S6, S7, S8, S9, S10, S11, S12, S13, S15, S16, S17, S18, S19) | None |
| **S2** Demo launcher | W13 Typed text (H16)<br>C1 Settings (S1)<br>C10 Arm status (S3, S4)<br>C11 Motion status (S6)<br>C20 Task progress (S18, S19, optional) | W14 Text for the operator (H16)<br>C4 Arm request (S3, S4)<br>C5 Start and stop (S3, S4, S6, S7, S8, S9, S10, S11, S12, S13, S15, S17, S18, S19)<br>C6 Task text (S12, S13, S17, S18, S19) | None |
| **S3** Simulated testbed | C1 Settings (S1)<br>C4 Arm request (S2)<br>C5 Start and stop (S2)<br>C8 Joint command (S6)<br>C15 Mirrored scene (S15, optional) | C9 Joint state (S6, S12, S13, S15, S16, S17, S18, S19)<br>C10 Arm status (S2, S6, S17)<br>C12 Pictures (S10, S12, S13, S16, S17)<br>C14 Simulated scene (S11) | `sim_arm` |
| **S4** Real arm driver | C1 Settings (S1)<br>C4 Arm request (S2)<br>C5 Start and stop (S2)<br>C8 Joint command (S6)<br>W9 Arm replies, computer side (H8) | C9 Joint state (S6, S12, S13, S15, S16, S17, S18, S19)<br>C10 Arm status (S2, S6, S17)<br>W6 Arm messages, computer side (H8) | `arm_driver` |
| **S5** Kinematics | C1 Settings (S1)<br>C16 Kinematics question (S6, S19) | C17 Kinematics answer (S6, S19) | None |
| **S6** Motion control | C1 Settings (S1)<br>C5 Start and stop (S2)<br>C7 Motion target (S7, S8, S12, S13, S15, S17, S18, S19)<br>C9 Joint state (S3, S4)<br>C10 Arm status (S3, S4)<br>C17 Kinematics answer (S5) | C8 Joint command (S3, S4, S12)<br>C11 Motion status (S2, S17, S18, S19)<br>C16 Kinematics question (S5) | `motion_control` |
| **S7** Gamepad and keyboard input | C1 Settings (S1)<br>C5 Start and stop (S2)<br>W12 Keys and sticks (H16) | C7 Motion target (S6) | `gamepad_input` |
| **S8** Leader arm input | C1 Settings (S1)<br>C5 Start and stop (S2)<br>W5 Leader raw readings (F3) | C7 Motion target (S6) | `leader_input` |
| **S9** Camera input | C1 Settings (S1)<br>C5 Start and stop (S2)<br>W10 Camera video (H12, H13) | C12 Pictures (S10, S12, S13, S16, S17)<br>W11 Camera controls (H12, H13) | `camera_input` |
| **S10** Tag tracking | C1 Settings (S1)<br>C5 Start and stop (S2)<br>C12 Pictures (S3, S9) | C13 Object positions (S15, S17, S18, S19) | `tag_tracking` |
| **S11** Viewer | C1 Settings (S1)<br>C5 Start and stop (S2)<br>C14 Simulated scene (S3) | W15 3D view (H16) | None |
| **S12** Session recorder | C1 Settings (S1)<br>C5 Start and stop (S2)<br>C6 Task text (S2)<br>C8 Joint command (S6)<br>C9 Joint state (S3, S4)<br>C12 Pictures (S3, S9, optional) | C7 Motion target (S6)<br>C18 Recorded sessions (S14) | None |
| **S13** VLA runner | C1 Settings (S1)<br>C5 Start and stop (S2)<br>C6 Task text (S2)<br>C9 Joint state (S3, S4)<br>C12 Pictures (S3, S9)<br>C19 VLA model (S14, Model library) | C7 Motion target (S6) | `vla_runner` |
| **S14** VLA training | W13 Typed text (H16)<br>C18 Recorded sessions (S12)<br>C19 VLA model (Model library) | C19 VLA model (S13)<br>W14 Text for the operator (H16) | None |
| **S15** Digital twin | C1 Settings (S1)<br>C5 Start and stop (S2)<br>C9 Joint state (S3, S4)<br>C13 Object positions (S10) | C7 Motion target (S6)<br>C15 Mirrored scene (S3) | `digital_twin` |
| **S16** Calibration | C1 Settings (S1)<br>C9 Joint state (S3, S4)<br>C12 Pictures (S3, S9)<br>W5 Leader raw readings (F3)<br>W13 Typed text (H16) | C3 Measured offsets (S1)<br>W14 Text for the operator (H16) | None |
| **S17** ROS 2 layer | C1 Settings (S1)<br>C5 Start and stop (S2)<br>C9 Joint state (S3, S4)<br>C10 Arm status (S3, S4)<br>C11 Motion status (S6)<br>C6 Task text (S2, optional)<br>C12 Pictures (S3, S9, optional)<br>C13 Object positions (S10, optional)<br>C20 Task progress (S18, S19, optional)<br>C24 ROS 2 messages in (ROS 2 tools, optional) | C7 Motion target (S6)<br>C23 ROS 2 messages out (ROS 2 tools) | None |
| **S18** Agentic control | C1 Settings (S1)<br>C5 Start and stop (S2)<br>C6 Task text (S2)<br>C9 Joint state (S3, S4)<br>C11 Motion status (S6)<br>C13 Object positions (S10)<br>C22 Language model reply (Language model) | C7 Motion target (S6)<br>C20 Task progress (S2, S17)<br>C21 Language model prompt (Language model) | `agentic_control` |
| **S19** Classical control | C1 Settings (S1)<br>C5 Start and stop (S2)<br>C6 Task text (S2)<br>C9 Joint state (S3, S4)<br>C11 Motion status (S6)<br>C13 Object positions (S10)<br>C17 Kinematics answer (S5) | C7 Motion target (S6)<br>C16 Kinematics question (S5)<br>C20 Task progress (S2, S17) | `classical_control` |
<!-- end -->

## Signals

### Power and physical

<!-- table:signals-P -->
| ID | Signal | From | To | Data type | Units | Rate |
|---|---|---|---|---|---|---|
| P1 | Mains power | Wall socket | H9, H15, H16 | AC voltage | 120 or 230 V | Constant |
| P2 | Fused supply | H9 | H10 | DC voltage, one pair of wires | 24 V, up to 10 A | Constant |
| P3 | Switched supply | H10 | H1 | DC voltage, one pair of wires | 24 V, up to 10 A | Constant until the stop is pressed |
| P4 | Common connector | H1, H2, H3, H6, H7 | H2, H3, H4, H5, H6, H7 | Bolted face, 24 V and the data bus, all passed on to the next module | N·m, V, A | Constant |
| P5 | USB power | H16 | H8, H11, H12, H13 | DC voltage, inside each USB cable | 5 V | Constant |
| P6 | Hand on the leader arm | Operator | H11 | Movement of 6 joints and the grip | rad | Continuous |
| P7 | Stop and start presses | Operator | H10 | Two buttons, on or off | None | On press |
| P8 | Keys, sticks and typing | Operator | H16 | Presses and stick movement | None | On press |
| P9 | Grip | H4, H5 | H14 | Finger force and movement on the held object | N, m | Continuous |
| P10 | Light | H15 | H14 | Light on the task area | lux | Constant |
| P11 | Scene in view | H14 | H12, H13 | What the lens sees: objects, tags, calibration sheet | m | Continuous |
| P12 | Screen | H16 | Operator | Picture and text | px | 60 per second |
<!-- end -->

In P4, each arm module joins only the one before it: H1, H2, H3, then a gripper. H6 and H7 can go in between. The arm's data messages (W7 and W8) enter at H1 and travel through the same connectors.

The desk clamps and the [camera mounts](cameras.md) are left out, because nothing is exchanged through them.

### Cables and firmware

<!-- table:signals-W -->
| ID | Signal | From | To | Data type | Units | Rate |
|---|---|---|---|---|---|---|
| W1 | Motor current | F1 | H1, H2, H3, H7 | 2 phase currents per motor | A | Continuous, set by the driver |
| W2 | Motor angle and home sensor | H1, H2, H3, H7 | F1 | 1 angle and 1 on/off value per joint | rad | Continuous, read by the driver |
| W3 | Servo signal | F2 | H4, H5 | Pulse length | s | 50 per second |
| W4 | Leader sensor signals | H11 | F3 | 7 voltages: 6 joints and the grip | V | Continuous |
| W5 | Leader raw readings | F3 | S8, S16 | 7 integers and a count that shows lost messages | Sensor counts | 100 per second |
| W6 | Arm messages, computer side | S4 | H8 | USB messages: per joint a position, a speed, and at start its limits. Also C4 | rad, rad/s, m | 200 per second |
| W7 | Arm messages, arm side | H8 | F1, F2 | The same as CAN messages | rad, rad/s, m | 200 per second |
| W8 | Arm replies, arm side | F1, F2 | H8 | CAN messages: per joint a position, a speed and a state (homed, limit, blocked, fault) | rad, rad/s, m | 200 per second |
| W9 | Arm replies, computer side | H8 | S4 | The same as USB messages | rad, rad/s, m | 200 per second |
| W10 | Camera video | H12, H13 | S9 | Compressed 1920 × 1080 color video over USB | px | 30 per second |
| W11 | Camera controls | S9 | H12, H13 | Focus, exposure and white balance, all fixed | Camera's focus steps, s, K | At start |
| W12 | Keys and sticks | H16 | S7 | On/off per button, −1 to 1 per stick axis | None | 50 per second |
| W13 | Typed text | H16 | S2, S14, S16 | Text | None | On enter |
| W14 | Text for the operator | S2, S14, S16 | H16 | Text: state, faults and what to do next | None | On change |
| W15 | 3D view | S11 | H16 | Color picture, in a window | px | 60 per second |
<!-- end -->

W5 assumes a leader arm board that sends whole numbers. Its design may change that.

### Between programs on the computer

<!-- table:signals-C -->
| ID | Signal | From | To | Data type | Units | Rate |
|---|---|---|---|---|---|---|
| C1 | Settings | S1 | S2, S3, S4, S5, S6, S7, S8, S9, S10, S11, S12, S13, S15, S16, S17, S18, S19 | Named values: fitted modules, lengths, limits, positions, speeds, lens values | m, rad, m/s, rad/s, kg, s | At start |
| C2 | Settings file | Operator | S1 | Text file edited by hand | As C1 | Before a start |
| C3 | Measured offsets | S16 | S1 | Zero angle per joint, lens values per camera | rad, px | Once per calibration |
| C4 | Arm request | S2 | S3, S4 | One of: switch on, home, clear a fault, switch off | None | On request |
| C5 | Start and stop | S2 | S3, S4, S6, S7, S8, S9, S10, S11, S12, S13, S15, S17, S18, S19 | One of: start, stop, reset the scene, begin, keep or drop a recording | None | On request |
| C6 | Task text | S2 | S12, S13, S17, S18, S19 | Text, such as "pick up the red block" | None | On request |
| C7 | Motion target | S7, S8, S12, S13, S15, S17, S18, S19 | S6 | One of: joint angles, gripper pose, gripper velocity. Plus the finger opening and the sender's name | rad, m, m/s, rad/s | 30 to 100 per second when steering, or once per move |
| C8 | Joint command | S6 | S3, S4, S12 | Position and speed per joint, and the finger opening | rad, rad/s, m | 200 per second |
| C9 | Joint state | S3, S4 | S6, S12, S13, S15, S16, S17, S18, S19 | Position and speed per joint, whether the position is known, the finger opening, and whether that opening was measured | rad, rad/s, m | 200 per second |
| C10 | Arm status | S3, S4 | S2, S6, S17 | State (off, on, homing, ready, fault) and the reason, for the arm and per joint | None | 10 per second and on change |
| C11 | Motion status | S6 | S2, S17, S18, S19 | Sender in command, and moving, arrived, slowed, or stopped with the reason | None | 10 per second and on change |
| C12 | Pictures | S3, S9 | S10, S12, S13, S16, S17 | 1920 × 1080 × 3 array of 8-bit color per camera, with camera name and lens values | px | 30 per second |
| C13 | Object positions | S10 | S15, S17, S18, S19 | Per tagged object: name, pose, and the time it was last seen | m, s | 30 per second |
| C14 | Simulated scene | S3 | S11 | Joint angles, finger opening and the pose of every object in the simulation | rad, m | 60 per second |
| C15 | Mirrored scene | S15 | S3 | Joint angles, finger opening and object poses to copy into the simulation | rad, m | 60 per second |
| C16 | Kinematics question | S6, S19 | S5 | Joint angles, or a gripper pose | rad, m | On request, up to 200 per second |
| C17 | Kinematics answer | S5 | S6, S19 | Gripper pose, or joint angles, or "can't be reached" | m, rad | On request, up to 200 per second |
| C18 | Recorded sessions | S12 | S14 | LeRobot dataset: C8, C9, C12 and C6 on one clock, and a copy of C1 | rad, rad/s, m, px, s | 30 rows per second, saved per session |
| C19 | VLA model | S14, Model library | S13, S14 | Model file | None | At start |
| C20 | Task progress | S18, S19 | S2, S17 | Text: current step, done or failed | None | On change |
| C21 | Language model prompt | S18 | Language model | Text: the task, allowed actions and last result | None | Once per step |
| C22 | Language model reply | Language model | S18 | Text: the next action | None | Once per step |
| C23 | ROS 2 messages out | S17 | ROS 2 tools | The messages in the ROS 2 table | As the source | As the source |
| C24 | ROS 2 messages in | ROS 2 tools | S17 | C7 from a ROS 2 tool | As C7 | As C7 |
<!-- end -->

## Why these rates

All rates are targets.

- **200 per second for the arm** is the rate that the [data bus estimate](connector-requirements.md#data-estimate) used. Eight drives need about half of the bus.
- **30 per second for pictures** is what the [assumed webcam](cameras.md#assumed-webcam) delivers. Recordings, the VLA and tag tracking follow it.
- **100 per second for the leader arm** and **50 for the gamepad** are our choice. S6 fills in the steps between targets.
- **60 per second for the viewer** matches an ordinary screen.

## How the modules behave together

- **When the emergency stop is pressed,** nothing tells the computer directly. The drivers lose power, S4 stops getting replies and reports a fault (C10), and S6 stops. After the start button is pressed, S2 has to home the arm again (C4). S6 must not go back to its old target.
- **When the computer stops sending,** F1 and F2 notice that W7 has stopped and act on their own.
- **Limits reach the arm twice.** S6 reads them from S1. S4 also sends them to F1 at each start. F1 may only accept limits narrower than its built-in ones.
- **In the digital twin,** S15 copies the real arm into the simulation with C15. In the other direction it sends C7 to the real arm's S6, so the usual limits hold. S7 or S8 moves the arm that leads. If that is the simulated one, it has its own S6.

## Overlaps

These signals come from more than one module:

<!-- table:shared -->
| Signal | Sources | Why this isn't an overlap |
|---|---|---|
| P4 Common connector | H1, H2, H3, H6, H7 | Each arm module passes the chain on to the next one |
| P9 Grip | H4, H5 | H5 takes the place of H4, never beside it |
| W2 Motor angle and home sensor | H1, H2, H3, H7 | Each module reports only its own joints |
| W8 Arm replies, arm side | F1, F2 | F1 answers for the joints, F2 for the gripper |
| W10 Camera video | H12, H13 | Two cameras with different views, told apart by name |
| W14 Text for the operator | S2, S14, S16 | Each program prints its own messages |
| C7 Motion target | S7, S8, S12, S13, S15, S17, S18, S19 | Every demo has its own way of choosing targets. S6 obeys one sender at a time |
| C9 Joint state | S3, S4 | S3 and S4 stand in for each other behind the robot interface |
| C10 Arm status | S3, S4 | As C9 |
| C12 Pictures | S3, S9 | S3 makes them in simulation, S9 on the real testbed |
| C16 Kinematics question | S6, S19 | Both ask the same library |
| C19 VLA model | S14, Model library | A published model is the start, and S14 makes the tuned one |
| C20 Task progress | S18, S19 | S18 and S19 belong to different demos |
<!-- end -->

Defining the signals also showed gaps in the module list. They are fixed there:

| Gap | Fix |
|---|---|
| Nothing moved an arm in the digital twin | S7 or the leader arm is part of the demo |
| No route for this desk's limits to reach F1 | S4 sends them at each start |
| Nobody asked the arm to switch on and home, or started a recording | S2 does |
| Playing back a session, and ROS 2 tools, also move the arm | Both go through S6 |
| S6 can't check for the desk and clamps without S5 | S5 is part of every demo |
| Lens correction needs something to film | H14 has a printed sheet |

## ROS 2

S17 holds all the nodes and passes messages between ROS 2 and the modules. The node names are in the [module table](#inputs-and-outputs-of-each-module).

<!-- table:ros2 -->
| Signal | ROS 2 message |
|---|---|
| C1 Settings | ROS 2 parameters, and `std_msgs/String` for the robot description |
| C4 Arm request | `std_srvs/Trigger`, one service for each |
| C5 Start and stop | ROS 2 launch file |
| C6 Task text | `std_msgs/String` |
| C7 Motion target | `trajectory_msgs/JointTrajectory`, `geometry_msgs/PoseStamped` or `geometry_msgs/TwistStamped` |
| C8 Joint command | `trajectory_msgs/JointTrajectory` |
| C9 Joint state | `sensor_msgs/JointState` |
| C10 Arm status | `diagnostic_msgs/DiagnosticArray` |
| C11 Motion status | `diagnostic_msgs/DiagnosticArray` |
| C12 Pictures | `sensor_msgs/CompressedImage` and `sensor_msgs/CameraInfo` |
| C13 Object positions | `vision_msgs/Detection3DArray` |
| C20 Task progress | `std_msgs/String` |
<!-- end -->

- **Modules without a node:** S1 becomes parameters and S2 a launch file. S5 is a library. S11, S12, S14 and S16 run without ROS 2, which has its own viewer and recorder.
- **ROS 2 tools send C7, never C8,** so they can't get around S6.
- **The message types** are from [common_interfaces][ci] and [vision_msgs][vm]. Path planners often use the [FollowJointTrajectory action][jtc] instead of a plain message. The ROS 2 layer decides whether to add it.

## Still open

- **The gripper may not report its position.** The shop page of the [servo in the budget](supporting-hardware.md#budget) doesn't say that it can. Until the gripper is designed, F2 reports the opening it was told, and C9 marks it as not measured. Then the VLA and the recordings can't tell a held object from closed fingers, except in the pictures. F2 also can't sense how hard it grips.
- **Where F1 runs,** and so whether it can take limits at each start, depends on the [driver choice](modules.md#firmware-modules).
- **How long to wait** before a missing message counts as a stop, for S6, F1 and F2.
- **What S6 does when a target starts far away,** such as a leader arm in a different pose. It should approach slowly or refuse, and not jump.
- **Whether a laptop keeps up** with 200 updates per second in Python on all three systems. Hosted Linux and Windows machines do, and [hosted Macs don't](simulated-control.md#windows-and-mac). No laptop was tried. If one can't, the smooth steps between targets must move to F1.

## How it was checked

Run the check from the repository root. It needs only Python. `--write` also refreshes the tables on this page.

```
python docs/module-io/check_module_io.py
python docs/module-io/check_module_io.py --write
```

It passed on 2026-12-25 on Linux. It tests that:

- Every module in the [module list](modules.md) has inputs and outputs, and every signal has a type, units and a rate.
- Every input has a source, and every output has a use.
- In each of 23 setups, covering every demo on the real testbed and in simulation, no required input is missing. Something other than the digital twin, which only copies, moves the arm.
- The demos use the same modules as the [demo table](modules.md#which-demo-uses-what).
- Every signal with several sources has a written reason.

It can't tell whether a data type, rate or reason is right. Those were judged by reading.

[mujoco]: https://github.com/google-deepmind/mujoco/blob/main/doc/modeling.rst
[ci]: https://github.com/ros2/common_interfaces
[vm]: https://github.com/ros-perception/vision_msgs
[jtc]: https://github.com/ros-controls/ros2_controllers/blob/master/joint_trajectory_controller/doc/userdoc.rst
