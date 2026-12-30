# Cameras

Which cameras the [testbed](glossary.md) uses, where they go, and what they see, for the [desk layout](desk-layout.md) on a 1200 × 600 mm desk. All results are calculated for an ideal lens. Nothing has been built, filmed or measured.

The numbers for code are in [`cameras.json`](../hardware/cameras/cameras.json), in meters and radians. If you change them, update the tables here too.

## Result

- **Two 1080p USB cameras:** a scene camera on a post in the rear left corner, and a wrist camera beside the gripper.
- **The scene camera sees all the demos need.** The whole task area, the gripper and four reference tags are in view, and a 40 mm tag is large enough to read anywhere in the task area.
- **The arm sometimes blocks the view.** A waiting object is visible in 88% of working poses on average, and in 67% at the worst place. With the arm parked, everything is visible.
- **The two cost about $97 at full price,** before shipping and tax. If that is too much, drop the wrist camera first. The scene camera alone is about $59.

![The scene camera's position and coverage, and both simulated views](images/cameras.png)

## What each demo needs

| Demo | Needs | Scene camera | Wrist camera |
|---|---|---|---|
| VLA | The task area, gripper and objects, in pictures shrunk to a few hundred pixels | Required | Recommended |
| Digital twin | Tags on the objects, readable anywhere in the task area, tied to the arm's position | Required | Not used |
| Teleoperation | Nothing live. Recorded sessions need the same views as the VLA | As for the VLA | As for the VLA |

Why a wrist camera for the VLA:

- **It is a common setup.** [SmolVLA](https://arxiv.org/html/2506.01844v1), a small open VLA, was tested with top and wrist cameras on one low-cost arm, and with top and side cameras on another. So a wrist camera helps but isn't the only way.
- **It sees what the arm hides.** In [one small real-robot test](https://arxiv.org/html/2509.15717v1), adding a wrist camera raised success from 3 to 8 out of 10.

## Positions

Positions are in the arm's base frame, as in the desk layout: x forward, y left, z up, from the desk under the J1 axis.

### Scene camera

| Item | Value |
|---|---|
| Lens | x 440, y 390, z 750 mm |
| Aims at | x 260, y 0 mm, on the desk |
| Angle | 60° below level |
| Post | x 470, y 420 mm, clamped to the desk's rear left corner |
| Mount | Ball head on a clamp stand. A webcam without a tripod thread also needs a small printed cradle |
| Arm to post, arm to camera | 77 mm, 233 mm |

**Why that corner:** the arm can't reach it, so a plain straight post is enough. Other places compare like this:

| Scene camera at | Waiting object visible: average, worst place | Drawback |
|---|---|---|
| **Rear left corner, 750 mm** | 88%, 67% | |
| Rear left corner, 450 mm | 88%, 64% | Closer to the arm |
| Rear right corner, 750 mm | 88%, 66% | Next to the screen |
| Middle of the rear edge, 780 mm | 92%, 79% | A straight post there would be hit by the arm, so it needs a side arm |
| Straight above, 800 mm | 89%, 72% | Needs a long side arm, which shakes more |

### Wrist camera

| Item | Value |
|---|---|
| Lens | 80 mm to the side of the tool axis, 10 mm past the tool connector's face |
| Side | Away from the base when J6 is at 0 |
| Angle | 45° to the tool axis, aimed at the grasp point 113 mm away |
| Mount | Printed bracket fixed to the gripper's mounting face, so it turns with J6 |
| Space assumed | A 90 mm sphere around the lens, 100 g with bracket and cable |

- **J6 must stay within ±120°.** At 180° the camera would hit the forearm. This is now a [working limit](desk-layout.md#working-limits).
- **It loads the elbow a little.** 100 g adds 0.25 N·m, or 6%, to the holding torque in the working area. The elbow is already [the weakest joint](motor-choice.md#elbow).
- **Its cable runs outside the arm** with the harness, because the [connector](connector-requirements.md) carries only power and one data bus. It needs slack at J6.
- **The software must keep it off the desk.** With the gripper tilted, the camera can be lower than the fingers.

## Tags

- **On objects:** [AprilTags](https://april.eecs.umich.edu/pdfs/wang2016iros.pdf), family 36h11, 40 mm across the black square. With a white border the paper is 50 mm, so tagged objects need a flat top about that big.
- **On the desk:** four 40 mm reference tags outside the task area's corners, centered at x 130 and 325 mm, y ±195 mm. They tell the software where the camera is, so a bumped camera can correct itself.
- **Size:** we ask for at least 5 pixels per tag cell, from [one author's tests on synthetic images](https://iotdigitaltwinplm.com/how-to-localize-a-robot-with-apriltags-step-by-step-fiducial-marker-size-camera-calibration-pnp-accuracy-ros-2-2026/). The smallest here is 5.2. The tags need full 1080p.
- **Accuracy:** a simulation gives 0.8 mm typical error in an object's position, and 1.8 mm in the worst 5%. It assumes 0.5 px of noise, tags placed within about 0.5 mm, and a perfectly corrected lens. Expect worse in practice, and measure it.
- **When the arm hides an object,** the digital twin should keep its last known position, or move it with the gripper if it is held.
- **To see everything,** park the arm at J2 −10°, J3 110°, J5 80°, and the other joints at 0.

## Assumed webcam

The scene camera on hand is assumed to be a [Logitech C920S](../hardware/parts-on-hand.md#cameras-and-sensors), which lists the same 78° diagonal view. Any webcam that passes the checks below can take its place. The calculation uses the published values of a [Logitech C920e](https://support.logi.com/hc/en-ca/articles/16186962732567-Specification-C920e-Business-Webcam): 70.4° × 43.3° (78° diagonal), 1080p at 30 frames per second.

### Check a webcam you own

| Check | How | Scene camera | Wrist camera |
|---|---|---|---|
| Field of view | At 1080p, view a ruler 500 mm from the lens and read the visible width | 580 to 795 mm | At least 580 mm |
| Focus | Read a printed page at the working distance | Sharp from 0.6 to 1.1 m | Sharp at 110 mm |
| Focus lock | Turn off autofocus in the camera settings | Must stay off | Must stay off |
| Speed | Read the frame rate at 1080p | 30 per second | 30 per second |
| Size and weight | Without the clip | Any | Fits a 90 mm sphere, under about 70 g |
| Mount | Look for a 1/4 inch tripod thread | Helps, otherwise print a cradle | Not needed |

- **A wider scene camera** still works with bigger object tags: 43 mm at 90° diagonal, 61 mm at 110°.
- **A narrower one,** under 67° diagonal, cuts off part of the scene. The post would have to be higher.
- **Most webcams won't suit the wrist.** They are often too big, or blurry at 110 mm. The C920e, for example, weighs 162 g.

## Cost

Prices were read from shop pages in December 2026, or from saved copies up to two months old, in US dollars before shipping and tax. Parts already on hand still count at full price. Nothing has been ordered or tested.

| Part | Count | Price | Notes |
|---|---|---|---|
| Scene webcam, such as the [EMEET C950][c950] | 1 | $23.99 | 70° diagonal, [sharpest at 80 to 100 cm][c950s], no tripod thread |
| [Clamp stand][stand], 274 to 787 mm | 1 | $23.99 | Ball head, 1/4 inch screw, desks up to 50 mm thick |
| [USB extension, 10 ft][usb] | 1 | $10.99 | Not needed if the camera's cable reaches the computer |
| **Scene camera** | | **$58.97** | |
| [32 × 32 mm camera board][board] | 1 | $26.22 | 130° view. The [SO-101 wrist mount][so101] uses this type and says its focus is set by turning the lens |
| Printed bracket and screws | 1 | about $1 | Estimate |
| [USB extension, 10 ft][usb] | 1 | $10.99 | |
| **Wrist camera** | | **about $38** | |
| **Total** | | **about $97** | |

To spend less:

- **Use a homemade post:** a wooden or metal tube with a printed clamp, about $6 instead of $24 (estimate). Check that it doesn't shake.
- **Put the computer close enough** to do without the extensions, which saves up to $22.
- **Leave out the wrist camera,** which saves about $38. The digital twin loses nothing. The VLA then relies on one view, which the arm blocks at times.

[c950]: https://emeet.com/products/webcam-c950
[c950s]: https://emeet.com/pages/webcam-c950-support
[stand]: https://www.walmart.com/ip/AILIGHT-Camera-Desk-stand-10-8-31-1-Height-Adjustable-Webcam-Stand-C-Clamp-360-Ball-Head-Free-Locking-Desk-Mount-DSLR-Ring-Light-GoPro-Logitech-Anker/18167250428
[usb]: https://www.staples.com/monoprice-10-usb-2-0-male-to-female-extension-cable-black/product_1253933
[board]: https://www.ebay.com/p/4090430276
[so101]: https://github.com/TheRobotStudio/SO-ARM100/blob/main/Optional/Wrist_Cam_Mount_32x32_UVC_Module/README.md

## Using the pictures

- **For the VLA, crop first, then shrink.** A square of about 660 px around the task area and gripper makes a 40 mm object at least 36 px across at 512 × 512, or 16 px at 224 × 224.
- **In simulation,** use the same positions and a vertical field of view of 43.3°, so both releases see the same scene.
- **Lock focus, exposure and white balance** before recording.
- **Light matters.** At 0.25 m/s, the object moves 2.5 mm during a 1/100 s exposure, which blurs tags.

## How it was checked

Run the check from the repository root. It takes about 10 seconds and also redraws the picture.

```
pip install numpy matplotlib
python hardware/cameras/check_cameras.py
```

All checks passed on 2026-12-25 on Linux. They cover what is in frame, tag size, what the arm hides over the task area, and the clearances of the post and both cameras.

What the check leaves out:

- **Lens distortion, blur, glare and lighting.**
- **The wide lens on the example wrist camera.** The check uses the assumed webcam's narrower view. A wide lens sees more, with more distortion.
- **Real shapes.** The arm is made of rounded cylinders of estimated size. The gripper isn't designed yet, so fingertips 80 mm apart are an assumption, and a wide held object can block the wrist camera.
- **Gripper poses other than straight down,** for what the arm hides.
