"""The simulated arm with physics: MuJoCo moves it, with weight, contact and limited motors.

    with PhysicsArm(load_settings().arm_description()) as arm:
        make_ready(arm)

It stands in for the motor drivers of the real arm. Between the commands it plans how fast each joint
moves, and it weakens each motor as its joint turns faster. Explained in docs/simulated-control.md.
"""

import copy

import mujoco
import numpy as np

from open_robolab.robot import ArmDescription, ArmState, JointState
from open_robolab.sim.scene import DESK, PARK_POSE_RAD, load_scene
from open_robolab.sim.simulated_arm import SimulatedArm

RAMP_TIME_S = 0.25  # from standstill to top speed, as in docs/joint-loads.md
LARGEST_LEAD_RAD = 0.01  # how far a joint's set position may be from the joint. 0.003 already gives full torque
LONGEST_CATCH_UP_S = 0.1  # after a longer pause of the program, the arm just stands still for the rest
NO_LIMIT_NM = 1e6
FINGER_SPEED_M_S = 0.1  # only used when the model has no gripper. Made up


class PhysicsArm(SimulatedArm):
    """Runs in real time, or as fast as the computer can if `real_time` is false.

    model: a MuJoCo model with the joints and actuators of arm.xml, and maybe the "gripper" actuator.
        Without one, it is the arm with its gripper, the desk and the objects.
    desk: MuJoCo file of the desk and objects, if no model is given.
    start_rad: joint angles at the start. Without them, the arm is parked.
    """

    def __init__(self, description: ArmDescription, model=None, start_rad=PARK_POSE_RAD, real_time: bool = True,
                 desk=DESK):
        super().__init__(description, real_time)
        if model is None:
            self.model, self._data = load_scene(desk=desk)
        else:
            self.model = copy.deepcopy(model)  # the torque limits in it change all the time
            self._data = mujoco.MjData(self.model)
        model, names = self.model, description.joint_names
        joints = [model.joint(name) for name in names]
        self._motors = np.array([model.actuator(name).id for name in names])
        self._at = np.array([joint.qposadr[0] for joint in joints])
        self._speed_at = np.array([joint.dofadr[0] for joint in joints])
        gripper = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_ACTUATOR, "gripper")
        self._gripper = gripper if gripper >= 0 else None
        loose = model.jnt_bodyid[model.jnt_type == mujoco.mjtJoint.mjJNT_FREE]
        self._objects = {model.body(body).name: body for body in loose}

        self._low_speed_torque = model.actuator_forcerange[self._motors, 1].copy()
        self._full_speed_torque = model.numeric("full_speed_torque_nm").data.copy()
        self._full_speed = model.numeric("full_speed_rad_s").data.copy()
        # A position actuator's force is kp * (target - angle) - kv * speed. Aiming ahead by
        # kv / kp * speed cancels the last part, so a moving joint doesn't trail behind.
        self._kp, self._kv = model.actuator_gainprm[self._motors, 0], -model.actuator_biasprm[self._motors, 2]
        self._lead_s = self._kv / self._kp
        self._inertia = np.zeros((len(names), len(names)))
        self._acceleration = description.max_velocity_rad_s / RAMP_TIME_S

        self._period_s = 1.0 / description.update_rate_hz
        self._substeps = max(1, round(self._period_s / model.opt.timestep))
        if abs(self._substeps * model.opt.timestep - self._period_s) > 1e-9:
            raise ValueError(f"the model's time step of {model.opt.timestep} s doesn't fit "
                             f"{description.update_rate_hz} updates per second")

        start = np.array(start_rad, dtype=float)
        if start.shape != (description.joint_count,):
            raise ValueError(f"start_rad needs {description.joint_count} values")
        self._data.qpos[self._at] = start
        mujoco.mj_forward(self.model, self._data)
        self._start = copy.copy(self._data)  # everything, so that each reset gives exactly the same scene
        self._put_back()
        self._set_velocity = np.zeros(len(start))
        self._frozen = None  # the last reading before a fault

    def _put_back(self):
        self._data = copy.copy(self._start)
        self._set_position = self._data.qpos[self._at]
        self._opening = 0.0  # only used when the model has no gripper
        self._torque = np.zeros(len(self._at))  # N*m in the last physics step
        self._new_for = 0  # updates for which the last command still counts as new
        self._previous_velocity = np.zeros(len(self._at))  # from the command before it

    def place_objects(self, poses: dict) -> None:
        """Where these objects start from now on. It shows at the next `reset_scene`.

        poses: position in meters and quaternion (w, x, y, z) by object name, as `object_poses` returns them.
            Objects that it leaves out keep their start. Any thread may call this.
        """
        unknown = set(poses) - set(self._objects)
        if unknown:
            raise ValueError(f"the scene has no {', '.join(sorted(unknown))}, only: {', '.join(self._objects)}")
        with self._lock:
            start = copy.copy(self._start)
            for name, (position, quaternion) in poses.items():
                at = self.model.jnt_qposadr[self.model.body_jntadr[self._objects[name]]]
                start.qpos[at:at + 3], start.qpos[at + 3:at + 7] = position, quaternion
            # Only the places. A full update would carry over a little from the start before, and then the
            # same places wouldn't give exactly the same scene
            mujoco.mj_kinematics(self.model, start)
            self._start = start

    def place_arm(self, position_rad, finger_opening_m: float) -> None:
        """Where the arm and its fingers start from now on. It shows at the next `reset_scene`.

        Any thread may call this.
        """
        position = np.array(position_rad, dtype=float)
        if position.shape != (self.description.joint_count,):
            raise ValueError(f"position_rad needs {self.description.joint_count} values")
        with self._lock:
            start = copy.copy(self._start)
            start.qpos[self._at] = start.ctrl[self._motors] = position
            if self._gripper is not None:
                for name in ("left_finger", "right_finger"):
                    start.joint(name).qpos[0] = finger_opening_m / 2
                start.ctrl[self._gripper] = finger_opening_m
            mujoco.mj_fwdPosition(self.model, start)  # also how far the fingers are open
            self._start = start

    def copy_scene(self) -> mujoco.MjData:
        """The whole simulated scene at this moment, to draw with `model`. Any thread may call this."""
        with self._lock:
            return copy.copy(self._data)

    def scene_position(self) -> np.ndarray:
        """Where everything in the scene is, as MuJoCo's `qpos`. Much quicker than `copy_scene`.

        Any thread may call this.
        """
        with self._lock:
            return self._data.qpos.copy()

    def object_poses(self) -> dict:
        """Every loose object's position in meters and unit quaternion (w, x, y, z), in the arm's base frame.

        Any thread may call this.
        """
        with self._lock:
            return {name: (self._data.xpos[body].copy(), self._data.xquat[body].copy())
                    for name, body in self._objects.items()}

    def _reading(self):
        position, velocity, opening = self._frozen or self._measure()
        return JointState(self._time_s, position, velocity, opening,
                          position_known=self._state is ArmState.READY,
                          finger_opening_measured=self._gripper is not None)

    def _measure(self):
        if self._gripper is not None:
            self._opening = float(self._data.actuator_length[self._gripper])
        return self._data.qpos[self._at], self._data.qvel[self._speed_at], self._opening

    def _state_changed(self):
        self._set_velocity = np.zeros(self.description.joint_count)
        self._frozen = None
        if self._state is ArmState.FAULT:
            position, _, opening = self._measure()
            self._frozen = position.copy(), self._set_velocity, opening

    def _send_command(self, command):
        with self._lock:
            self._previous_velocity = (self._command.velocity_rad_s if self._command and self._new_for > 0
                                       else np.zeros(len(self._lead_s)))
            super()._send_command(command)
            self._new_for = 2  # updates. One more than needed, in case the next command is a little late

    def _move(self, step_s):
        for _ in range(max(1, round(min(step_s, LONGEST_CATCH_UP_S) / self._period_s))):
            powered = self._state not in (ArmState.OFF, ArmState.FAULT)
            before = self._set_position
            self._weigh()
            if powered:
                self._plan()
            for k in range(1, self._substeps + 1):
                if powered:  # spread the change over the physics steps, because the joints are stiff
                    self._step(before + (self._set_position - before) * k / self._substeps)
                else:
                    self._sink()

    def _plan(self):
        """Move each joint's set position toward the target, for one update.

        On its own, it speeds up no faster than the ramp allows and slows down in time to stop at the
        target. While new commands keep coming, their velocities set the pace instead.
        """
        moved = self._set_position
        if self._command is not None:
            distance = self._command.position_rad - self._set_position
            way, left = np.sign(distance), np.abs(distance)
            paced = passing = np.zeros(len(way))
            if self._new_for > 0:
                passing = np.maximum(0.0, way * self._command.velocity_rad_s)
                paced = np.maximum(passing, way * self._previous_velocity)
            self._new_for -= 1
            ramp = self._acceleration * self._period_s
            speed = np.minimum.reduce([
                self.description.max_velocity_rad_s,
                left / self._period_s,  # never past the target
                np.maximum(paced, np.sqrt(passing**2 + 2 * self._acceleration * left)),
                np.maximum(paced, way * self._set_velocity) + ramp,
            ])
            moved = moved + way * speed * self._period_s
        # Wait for a joint that can't keep up. Otherwise it would later rush to catch up and overshoot.
        position = self._data.qpos[self._at]
        moved = np.clip(moved, position - LARGEST_LEAD_RAD, position + LARGEST_LEAD_RAD)
        self._set_velocity = (moved - self._set_position) / self._period_s
        self._set_position = moved

        if self._gripper is not None and self._command is not None:
            self._data.ctrl[self._gripper] = self._command.finger_opening_m
        elif self._command is not None:
            reach_m = FINGER_SPEED_M_S * self._period_s
            self._opening += float(np.clip(self._command.finger_opening_m - self._opening, -reach_m, reach_m))

    def _step(self, set_position):
        """One physics step with the motors on."""
        model, data = self.model, self._data
        limit = self.torque_limit(data.qvel[self._speed_at])
        low, high = model.actuator_ctrlrange[self._motors].T
        target = np.clip(set_position + self._lead_s * self._set_velocity, low, high)
        speed = data.qvel[self._speed_at]
        wanted = self._kp * (target - data.qpos[self._at]) - self._kv * speed
        held = self._at_limit(wanted, limit)
        data.ctrl[self._motors] = target
        model.actuator_forcerange[self._motors, 0] = np.where(held, held * limit, -NO_LIMIT_NM)
        model.actuator_forcerange[self._motors, 1] = np.where(held, held * limit, NO_LIMIT_NM)
        mujoco.mj_step(model, data)
        change = data.qvel[self._speed_at] - speed
        self._torque = np.where(held, held * limit, wanted - self._kv * change)

    def _at_limit(self, wanted, limit):
        """Which motors reach their torque limit in the next step: 1 or -1, by direction, and 0 for the others.

        The joints are so stiff that the torque wanted at the start of a step says little: it can drop to a
        fraction as the joint gathers speed. MuJoCo allows for that, but not in a motor at its limit, and
        then a light joint shakes. So this predicts the torque at the end of the step, as MuJoCo would, and
        the limit is only applied to the motors that need it.
        """
        data, step_s = self._data, self.model.opt.timestep
        load = (data.qfrc_passive + data.qfrc_constraint - data.qfrc_bias)[self._speed_at]
        held = np.zeros(len(wanted))
        for _ in held:
            free = held == 0
            push = np.where(free, wanted, held * limit)
            change = np.linalg.solve(self._inertia + np.diag(step_s * self._kv * free), step_s * (push + load))
            torque = wanted - self._kv * change
            over = free & (np.abs(torque) > limit)
            if not over.any():
                break
            held[over] = np.sign(torque[over])
        return held

    def _weigh(self):
        """Update the inertia that the joints feel. It changes slowly, so once per update is enough."""
        column, unit = np.zeros(self.model.nv), np.zeros(self.model.nv)
        for k, dof in enumerate(self._speed_at):
            unit[dof] = 1.0
            mujoco.mj_mulM(self.model, self._data, column, unit)
            unit[dof] = 0.0
            self._inertia[k] = column[self._speed_at]

    def _sink(self):
        """One physics step without power. Only the actuators' damping is left, so the arm sinks slowly."""
        self._set_position = self._data.qpos[self._at].copy()
        if self._gripper is not None:
            self._data.ctrl[self._gripper] = self._data.actuator_length[self._gripper]
        self._step(self._set_position)

    def torque_limit(self, speed_rad_s) -> np.ndarray:
        """The most torque (N*m) each motor gives at these joint speeds, after its gearbox.

        A straight line from the low-speed value to the one at full speed, and constant power beyond.
        A motor that would get stronger with speed keeps its low-speed value.
        """
        part = np.abs(speed_rad_s) / self._full_speed
        at_full = np.minimum(self._full_speed_torque, self._low_speed_torque)
        slower = self._low_speed_torque + (at_full - self._low_speed_torque) * np.minimum(part, 1.0)
        return slower / np.maximum(part, 1.0)
