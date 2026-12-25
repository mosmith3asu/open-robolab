"""Pictures from the simulated cameras (part of signal C12), for the recorder.

    cameras = SimulatedCameras(arm)           # a PhysicsArm
    moment = cameras.capture()                # quick: only notes where everything is
    pictures = cameras.painter()(moment)      # slow: draws one picture per camera

Drawing takes too long for the arm's loop, so the recorder captures there and draws later, in another
program. The cameras are the ones in the MuJoCo model, "scene" and "wrist", placed as in docs/cameras.md.
"""

import mujoco

WIDTH_PX, HEIGHT_PX = 640, 360  # a third of the real cameras' 1920 x 1080, so the view is the same


class SimulatedCameras:
    """arm: a PhysicsArm. names: cameras in its model."""

    def __init__(self, arm, names=("scene", "wrist"), width_px=WIDTH_PX, height_px=HEIGHT_PX):
        known = [arm.model.camera(i).name for i in range(arm.model.ncam)]
        for name in names:
            if name not in known:
                raise ValueError(f"the model has no camera {name!r}, only: {', '.join(known) or 'none'}")
        self.names, self.width_px, self.height_px = tuple(names), width_px, height_px
        self._arm = arm

    def capture(self):
        return self._arm.scene_position()

    def painter(self):
        return ScenePainter(self._arm.model, self.names, self.width_px, self.height_px)


class ScenePainter:
    """Draws captured moments. Can be sent to another program, and must then stay in one thread there."""

    def __init__(self, model, names, width_px, height_px):
        self._model, self._names, self._size = model, names, (height_px, width_px)
        self._renderer = None

    def __call__(self, moment) -> dict:
        """One height x width x 3 array of 8-bit color per camera name."""
        if self._renderer is None:
            self._data = mujoco.MjData(self._model)
            self._renderer = mujoco.Renderer(self._model, *self._size)
            self._options = mujoco.MjvOption()
            self._options.sitegroup[:] = 0  # hide marks that a real camera wouldn't see, such as the grasp point
        self._data.qpos[:] = moment
        mujoco.mj_forward(self._model, self._data)
        pictures = {}
        for name in self._names:
            self._renderer.update_scene(self._data, name, self._options)
            pictures[name] = self._renderer.render()
        return pictures
