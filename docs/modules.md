# Modules

Every hardware and software [module](glossary.md) of the full testbed: its one job, what it covers, and what it leaves to others. What goes in and out of each one is in [module inputs and outputs](module-io.md), and the [block diagram](block-diagram.md) draws them together. The [spec](spec.md#testbed-system) asks for this list before the simulation is built. None of these modules exists yet.

## Result

- **38 modules:** 16 hardware (H), 3 firmware (F) and 19 software (S).
- **Every demo is covered,** on the real arm and in simulation. See [which demo uses what](#which-demo-uses-what).
- **Each job has one owner.** The *Leaves out* column names who does the neighboring job.

**First used** in the tables: *Sim* is the simulation release, *Arm* is the arm release, *Later* comes after both.

## Hardware modules

| ID | Module | Job | Covers | Leaves out | First used |
|---|---|---|---|---|---|
| H1 | Base and shoulder | Holds the arm to the desk and moves J1 and J2 | Base plate, two clamps, J1 and J2 drives, upper arm up to its connector | Elbow (H2). Making or cutting power (H9, H10) | Arm |
| H2 | Elbow and forearm | Moves J3 and J4 | Rest of the upper arm, J3 and J4 drives, forearm up to its connector | Wrist (H3) | Arm |
| H3 | Wrist | Moves J5 and J6 and carries the tool | Rest of the forearm, J5 and J6 drives, arm side of the tool connector, resistor at the arm end of the data bus | Gripping (H4, H5) | Arm |
| H4 | First gripper | Holds objects | Fingers, servo, small board and voltage converter | Camera (H13) | Arm |
| H5 | Second gripper | Holds objects in another way, in place of H4 | Same connector as H4. Its type is not chosen yet | Being fitted together with H4 | Arm |
| H6 | Mock sensor | Shows where a force sensor would go. It is a mock-up | Dummy body, straight-through power and data cable | Any measurement. It has no working electronics | Arm |
| H7 | 7th joint | Adds one more turning axis | Drive, housing and a connector on both ends | The other six joints (H1 to H3) | Later |
| H8 | Arm data link | Connects the computer to the arm's data bus | USB-to-CAN adapter and its cable | What the messages mean (S4) | Arm |
| H9 | Power supply | Turns mains power into fused 24 V | 24 V supply, mains inlet, fuses, cover | Switching the arm off in an emergency (H10). Other voltages, made where they are used | Arm |
| H10 | Emergency stop | Cuts the arm's 24 V, and restores it only when someone presses start | Button, cutoff relay, start button | Slowing the arm's fall (H1, H2). Software limits (S6, F1) | Arm |
| H11 | Leader arm | Senses the operator's hand movement | Small arm with a sensor on each joint and the grip, its board, its clamp | Motors and force feedback. Moving the main arm (S8, S6) | Arm |
| H12 | Scene camera | Films the whole task area | Webcam, wall bracket, cable | The view beside the gripper (H13). Finding objects (S10) | Arm |
| H13 | Wrist camera | Films what the gripper is about to hold | Small camera, bracket on the gripper's mounting face, its own cable | The whole scene (H12) | Arm |
| H14 | Task set | Gives the arm something to handle, at known places | Objects, tags on the objects, four reference tags on the desk, a printed sheet for the lens correction | Reading the tags (S10) | Arm |
| H15 | Lamp | Lights the task area evenly | Lamp, bulb and its own clamp | Camera exposure (S9) | Arm |
| H16 | Computer | Runs all S modules and takes the operator's input | PC or laptop, screen, keyboard, optional gamepad. Not in the budget | Real-time motor control (F1) | Sim |

- **Where the arm splits:** at the connectors in the upper arm, in the forearm and at the tool, in the [places that have room](connector-requirements.md#where-it-can-go). So J1 and J2, J3 and J4, and J5 and J6 travel in pairs.
- **H1 to H7 use the common connector.** The desk modules, H8 to H16, use ordinary plugs and clamps. H13 bolts on with the gripper but has its own USB cable.
- **Inside H1 to H3:** each drive has its motor, gearing, driver and position sensing. The shoulder and elbow also have the relay that makes the arm [sink slowly without power](motor-choice.md#when-power-is-lost).
- **H5 and H6 aren't in the [budget table](supporting-hardware.md#budget),** which counts one gripper, as the spec does.

## Firmware modules

| ID | Module | Job | Covers | Leaves out | First used |
|---|---|---|---|---|---|
| F1 | Joint firmware | Moves each joint to its commanded position | Motor control, homing after a restart, refusing commands beyond the joint's limits, what to do when messages stop. The full limits are built in, and narrower ones for this desk arrive from S4 at each start | Coordinating joints (S6). Cutting power (H10) | Arm |
| F2 | Gripper firmware | Opens and closes the gripper as commanded | Servo control, grip limit, what to do when messages stop | Deciding when to grip (the demo) | Arm |
| F3 | Leader arm firmware | Reads the leader arm's sensors and sends the raw readings | Sensor reading, USB messages | Turning readings into joint angles (S8) | Arm |

**Open: where F1 runs.** The [provisional drivers](../hardware/parts-to-buy.md#drivers) come with their maker's firmware. We haven't checked that it can do everything F1 has to. If it can't, F1 needs our own code or a [separate control board](supporting-hardware.md#budget). The driver choice settles this, and F1's job stays the same.

## Software modules

| ID | Module | Job | Covers | Leaves out | First used |
|---|---|---|---|---|---|
| S1 | Testbed settings | Holds the one description of this testbed | Config file, fitted modules, link lengths, limits, desk and camera positions, and a check for mistakes | Measuring any of these values (S16) | Sim |
| S2 | Demo launcher | Starts a demo with one command | Choice of real or simulated arm, starting and stopping modules, switching on and homing the arm, resetting the simulated scene, starting and ending recordings, passing on the typed command | What the demo does (S7, S8, S13, S15, S18, S19) | Sim |
| S3 | Simulated testbed | Stands in for the real arm, objects and cameras | MuJoCo physics, a mode without physics, simulated camera pictures | Showing it to a person (S11) | Sim |
| S4 | Real arm driver | Makes the real arm look like the simulated one to all other modules | Messages to F1 and F2 through H8, passing on the limits from S1, connection and fault reports | Planning motion (S6) | Arm |
| S5 | Kinematics | Converts between joint angles and gripper position | Both directions, for the fitted modules | Timing and limits (S6) | Sim |
| S6 | Motion control | Turns a target from any demo into smooth, allowed joint commands | Speed and range limits, keeping clear of the desk, clamps and operator, stopping when the arm lags too far, one source in command at a time. Each moving arm, real or simulated, has its own copy | Choosing targets (the demo). Paths around objects (S19). The last check on the arm itself (F1) | Sim |
| S7 | Gamepad and keyboard input | Turns buttons and sticks into motion targets | Gamepad and keyboard | The leader arm (S8) | Sim |
| S8 | Leader arm input | Turns leader arm readings into motion targets | Reading F3, matching leader joints to arm joints | Finding the leader's zero positions (S16). The lag stop (S6) | Arm |
| S9 | Camera input | Delivers timed pictures from the real cameras | Both cameras, fixed focus, exposure and white balance | Simulated pictures (S3). Understanding pictures (S10, S13) | Arm |
| S10 | Tag tracking | Finds where tagged objects are | Reading tags, locating the camera from the desk tags, last known position when an object is hidden | Objects without tags | Arm |
| S11 | Viewer | Shows the arm and objects to a person | Live 3D view that runs without physics | Changing anything it shows | Sim |
| S12 | Session recorder | Saves sessions as training data and plays them back | Commands, readings, pictures and text, in LeRobot format. Playback goes through S6 like any demo | Judging or training on them (S14) | Sim |
| S13 | VLA runner | Turns pictures and a typed command into motion targets | Preparing pictures, running the model on an 8 GB card | Training (S14) | Sim |
| S14 | VLA training | Tunes the VLA model on recorded sessions | Session quality check, training run, saved model | Running the model live (S13) | Sim |
| S15 | Digital twin | Keeps the real and simulated testbeds matched | Real to simulated, simulated to real, tracked objects placed in the simulation | Physics (S3). Finding objects (S10) | Arm |
| S16 | Calibration | Measures this testbed's own offsets and saves them in S1 | Zero positions of the arm and leader arm, lens correction, a repeat check | Moving the arm (S7). Homing at each start (F1). Camera position during use (S10) | Arm |
| S17 | ROS 2 layer | Lets standard ROS 2 tools see and move the arm | Optional nodes around the other modules, on Linux | Any function of its own | Arm |
| S18 | Agentic control | Lets a language model finish a task by calling simple actions | Offering the actions, checking each result, choosing the next step | Moving the arm directly from pictures (S13) | Later |
| S19 | Classical control | Moves objects with planned paths and sensor feedback, without a learned model | Path planning around objects, grasp planning, correcting from tracked positions | Smooth joint motion (S6) | Later |

- **Limits are checked twice on purpose.** S6 plans motion that stays inside them. F1 refuses anything outside them, even if the computer fails.
- **S3 and S4 answer to the same [robot interface](robot-interface.md),** so only S2 knows which one is running.

## Shared rules, not modules

These are agreements that modules follow. None of them runs or is swapped by itself.

- **[Connector](connector-requirements.md):** how H1 to H7 join.
- **Robot interface:** the commands and readings that S3 and S4 share.
- **Wiring harness:** each arm module carries its own section, and the sections meet at the connectors.

## Which demo uses what

S1, S2, S5, S6 and H16 are part of every demo. S6 needs S5 even for joint targets, to keep the arm clear of the desk and clamps. *Real arm* below means H1 to H4, H8 to H10, F1, F2 and S4. H5 can take the place of H4.

| Demo | On the real testbed | In simulation |
|---|---|---|
| Teleoperation | Real arm, H11, F3, S8, S12. Or S7 in place of the leader arm | S3, S11, S7 or the leader arm (H11, F3, S8), S12 |
| VLA | Real arm, H12 to H15, S9, S13. Before it: H11, F3, S8, S12, S14 | S3, S11, S13. Before it: S7, S12, S14 |
| Digital twin | Real arm, H12, H14, H15, S9, S10, S15, S3, S11, and S7 or the leader arm (H11, F3, S8) to move one of the arms | Two copies of S3, one in place of the real arm, with S10, S15, S11, S7 |
| Agentic control | Real arm, H12, H14, H15, S9, S10, S18 | S3, S10, S11, S18 |
| Classical control | Real arm, H12, H14, H15, S9, S10, S19 | S3, S10, S11, S19 |
| Module swap | Real arm, with H5, H6 or H7 fitted, S7 | S3 with the same change in S1, S11, S7 |

- **S16** runs once before the real demos, with S7 to move the arm. **S17** is optional for all of them.
- **Sessions recorded for the VLA** need the cameras, even when the leader arm is what drives the arm.

## How it was checked

Checked on 2026-12-25 by reading and with a short script. Nothing was built or run.

- Each module is used by at least one demo, the calibration step or the ROS 2 layer.
- All five demos in the spec have a real and a simulated chain of modules.
- Every row of the budget belongs to a hardware module ([`budget.csv`](../hardware/supporting-hardware/budget.csv)).
- No two modules share a job. The [inputs and outputs](module-io.md#overlaps) test this: wherever several modules send the same signal, the reason is written down. Whether a reason is good enough is a judgment.
