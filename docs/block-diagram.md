# Block diagram

How the 38 [modules](modules.md) of the testbed fit together: an overview, six pictures with every module's purpose, scope, inputs and outputs, and one picture per demo. This is a plan. None of it has been built.

The pictures are narrow so that they can be read on a phone.

![Overview of the eight groups of modules and what they send each other](images/block-diagram-0-overview.png)

## How to read the pictures

- **Each module has a box:** its ID and name, its job, and what it *covers*. What a module leaves to others is in the [module list](modules.md).
- **Each arrow is a signal,** with its ID and name. Its data type, units and rate are in the [signal tables](module-io.md#signals).
- **Also in, Also out** in a box are its connections that have no arrow in that picture, with the module at the other end.
- **A dashed box** is a person, something outside the testbed, or a module that another picture explains.
- **Later** marks modules that come after the first two releases.

## The modules

### 1. Arm and power

![H1 to H7, the power supply and the emergency stop](images/block-diagram-1-arm-and-power.png)

### 2. Moving the real or simulated arm

![Motion control, the real arm driver, the firmware and the simulated testbed](images/block-diagram-2-motion.png)

### 3. Operator controls

![The computer, leader arm, gamepad input and viewer](images/block-diagram-3-operator.png)

### 4. Cameras and objects

![The lamp, task set, cameras, camera input and tag tracking](images/block-diagram-4-cameras.png)

### 5. Demos and learning

![The recorder, VLA, digital twin, ROS 2 layer, agentic and classical control](images/block-diagram-5-demos.png)

### 6. Setup and start

![Settings, calibration and the demo launcher](images/block-diagram-6-setup.png)

## The demos

Each picture follows one demo from start to end, on the real testbed and in simulation. To keep them short, *Real arm* stands for the chain that the teleoperation picture shows in full.

### 7. Teleoperation

![Teleoperation, step by step](images/block-diagram-7-teleoperation.png)

### 8. VLA

![VLA, step by step](images/block-diagram-8-vla.png)

### 9. Digital twin

![Digital twin, step by step](images/block-diagram-9-digital-twin.png)

### 10. Agentic control

![Agentic control, step by step](images/block-diagram-10-agentic-control.png)

### 11. Classical control

![Classical control, step by step](images/block-diagram-11-classical-control.png)

## Redraw it

The texts and signals come from [`modules.md`](modules.md) and [`module_io.json`](module-io/module_io.json). Change them there, then run this from the repository root. The boxes and arrows of each picture are listed at the top of the script.

```
pip install matplotlib
python docs/block-diagram/draw_block_diagram.py
```

The script fails if:

- a module is missing from the overview or the detail pictures, or is drawn twice
- an arrow isn't in `module_io.json`, with the same signal, sender and receiver
- a demo picture shows a module that the demo doesn't use, or leaves one out without naming it

It passed on 2026-12-25 on Linux. It doesn't check that every input of a demo's modules is drawn in that demo's picture, and it can't see overlapping text. After a change, look at the pictures.
