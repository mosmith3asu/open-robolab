# Collision check

Tells a program whether the arm would touch the desk, its clamps or itself, before the arm moves there. [Motion control](motion-control.md) (S6) asks it before every joint command. It only does geometry, so it works for the simulated and the real arm, and without a running simulation. The arm's sizes are estimates, and nothing has been compared with real hardware.

## Result

- **It agrees with the physics model.** Both found the same touching parts in all 100,000 random poses tried.
- **It fits in one update.** Checking a motion at full speed took 0.08 ms in the middle case and 0.9 ms at most, on a cloud computer. An update has 5 ms. No laptop was timed.
- **The gripper can stay as wide as planned.** See [the open fingers](#the-open-fingers).

## Use it

```python
from open_robolab.collisions import CollisionCheck
from open_robolab.settings import load_settings

check = CollisionCheck(load_settings())
parked = [0, -0.175, 1.920, 0, 1.396, 0]
lying_forward = [0, 1.7, 0.4, 0, 0, 0]
print(check.pose(parked))                   # None: clear
print(check.motion(parked, lying_forward))  # names the two parts, and about how far apart they are
```

- **`pose`** checks one set of joint angles, in rad. Add the finger opening in meters. Without it, the fingers count as fully open.
- **`motion`** checks the whole way between two poses, with all joints moving in proportion. It looks often enough that nothing can be jumped over.
- **Out of a tight spot:** parts that are already too close at the start of a motion may move apart, but not closer. So the arm can always be driven out again.
- **Check the joint limits first.** Links that meet at a joint aren't compared with each other, because only the limits keep those apart.
- **Each thread needs its own `CollisionCheck`.**

## How close is too close

Each part gets a skin all around it. Two parts are too close when their skins touch, so the smallest gap is the sum of both.

| Part | Skin | Why |
|---|---|---|
| Arm, gripper body, base plate, clamps, table, walls, brace | 5 mm | Our choice. Two links of the arm stay 10 mm apart, and the arm stays 5 mm off the desk |
| Fingers | 1 mm | They end 2 mm above the desk at the [lowest grasp](desk-layout.md) |
| Desk | 0 mm | The other part's skin is enough |

The skins must also cover how far the real arm is from where it should be. That is unknown until it is measured, so expect to change them. They are `skin_m` and `finger_skin_m` of `CollisionCheck`.

## What it knows

- **Arm and gripper:** the same [simple shapes](physics-model.md) as in the simulation, read from the same files. Another gripper file is used with `CollisionCheck(settings, gripper=path)`.
- **Pegboard, table, walls, brace, base plate and the arm's two clamps:** from the [testbed settings](settings.md). Change them there if yours are elsewhere.

What it leaves out:

- **Objects,** both held and lying on the desk. A held object can hit the desk without warning.
- **The wrist camera,** which isn't in the gripper's model yet. It is included once it is added there.
- **Everything else on the desk.** The [working limits](desk-layout.md#working-limits) keep the arm at least 30 mm away from it. With wider limits, nothing does.
- **Wiring and people.**

## The open fingers

The [joint layout](joint-layout.md#how-it-was-checked) and desk layout checks assumed a hand of 40 mm radius, but the open fingers reach 50 mm to each side. Checked again with the gripper's shapes:

- **Nothing on the desk has to move.** The gripper and arm stay at least 30 mm from every item on and under the desk, as the layout asks.
- **The arm can touch its own base or shoulder** in under 1% of the poses that the layout check allows. This check refuses those poses.
- **The task area stays usable.** With the gripper straight down and turned any way, only one place is refused: at the nearest edge, 150 mm from the base axis, fully open fingers that point at the base come too close to its plate. Turn the gripper or open it 60 mm instead of 80.

## How it was checked

```
pytest software/tests/test_collisions.py
```

It passed on 2026-12-25 on Linux, with MuJoCo 4.2.0. Windows is untested. The tests cover:

- **The physics model:** the same touching parts in random poses, over the working limits and the full joint range. The clamps aren't in the simulated scene, so they are only in the next test.
- **Distances measured another way,** between points on the shapes' surfaces. No pair that was too close was missed, also not in a longer run with 19,200 poses.
- **Motions:** random ones that were called clear never touched anything in between, and a 2 mm wall wasn't jumped over.

**The version of MuJoCo matters.** In the same test, versions 3.4 to 3.8 and 4.0.0 missed a few parts that overlapped by 5 mm or more, and 3.3 got some gaps wrong by over 2 mm. So the package needs 4.2 or newer. Run these tests again before relying on a newer version.
