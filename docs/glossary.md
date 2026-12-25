# Glossary

| Term | Meaning here |
|---|---|
| Testbed | The whole desk setup: arm, leader arm, cameras, task area, computer, power and emergency stop |
| Arm | The 6-joint robot arm that does the work |
| Leader arm | A small arm a person moves by hand. The main arm copies it. |
| End effector | The tool at the end of the arm, such as a gripper |
| Module | A part of the testbed with one job and defined inputs and outputs. Hardware modules can be swapped. Listed in [modules](modules.md) |
| Connector | The common mechanical and electrical joint between hardware modules |
| Mock sensor | A dummy module that shows where a force sensor would go. It measures nothing. |
| Digital twin | A simulation linked live to the real arm and tracked objects, in both directions |
| VLA | Vision-language-action model: it takes camera images and a text command, and outputs robot actions |
| Robot interface | The one set of commands and readings shared by the simulated and real arm. Set in [robot interface](robot-interface.md) |
| Reach | Farthest distance from the shoulder axis to the gripper's grasp point (working definition) |
| Slack | Free movement in a gearbox before the output turns, also called backlash |
