---
paths:
  - "software/**"
---
# Software rules

- The simulation must install with Python and run on Windows, Mac and Linux.
- Nothing outside the ROS 2 layer may import ROS 2.
- The simulated and real arm share one robot interface. Demo code never checks which one it is using.
- Every demo has a simulated version.
- The VLA must run on a GPU with 8 GB of memory.
- MuJoCo provides the physics.
- Every module has tests that run without hardware.
