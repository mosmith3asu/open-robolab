"""The tasks that the VLA learns: typed commands, numbered scenes, and when a task is done.

    scene = task_scene(7)
    arm.place_objects(scene.poses())       # a PhysicsArm made with desk=TASK_DESK
    motion.reset(arm.reset_scene)
    print(scene.command)
    ...
    if not scene.missing(arm.object_poses(), arm.latest_state().finger_opening_m):
        print("done")

A number always gives the same scene, on every computer. Explained in docs/vla-tasks.md. Units are SI and
radians, in the arm's base frame.
"""

import difflib
import math
import re
from dataclasses import dataclass

FIRST_TEST_SCENE = 1000  # never record these, so that they show what a model does in scenes it hasn't seen

# A 3 inch sticky note. Its middle is the middle of the task area
SQUARE_CENTER_M, SQUARE_SIDE_M = (0.220, 0.0), 0.076

HEIGHTS_M = {"green_block": 0.040, "blue_cylinder": 0.060}  # as in the MuJoCo file
# Where the middle of an object may start, on either side of the square, and how far it may be turned.
# Inside the task area, and far enough from the square for the open fingers to fit between
START_X_M, START_Y_M, START_TURN_RAD = (0.180, 0.260), (0.090, 0.120), 0.17

RAISED_M, TILTED_RAD = 0.003, 0.09  # more than this isn't standing on the desk
LET_GO_M = 0.060  # finger opening. Both objects are 50 mm wide
PUSHED_M = 0.010  # how far the other object may move


@dataclass(frozen=True)
class Task:
    command: str  # what the operator types, and what is saved with a recording
    moves: str  # the object


TASKS = (
    Task("put the green block on the yellow square", "green_block"),
    Task("put the blue cylinder on the yellow square", "blue_cylinder"),
)


# Words that a command may have besides those of the known one
FILLERS = {"please", "now", "move", "place", "set", "onto", "to", "in", "into", "your", "my", "a", "an", "of", "middle"}
LEAST_ALIKE = 0.8  # for a misspelled word, from 0 to 1


def understand(text: str) -> tuple[Task | None, str]:
    """The task that a typed text means, or None and why not.

    The model knows only the exact sentences of its recordings, so other wording is replaced by one of them. A text
    that may mean something else is refused, because the model would do one of its tasks anyway.
    """
    can = "I can only: " + ", or ".join(task.command for task in TASKS)
    exact = {task: task.command.split() for task in TASKS}
    known = {word for words in exact.values() for word in words}
    # The words of one task only, such as "red", and those of the place, which all tasks share
    names = {task: set(words).difference(*(other for one, other in exact.items() if one != task))
             for task, words in exact.items()}
    place = set(TASKS[0].command.rpartition(" the ")[2].split())

    words = []
    for word in re.findall(r"\w+(?:['\u2019]\w+)?", text.lower()):
        if word not in known | FILLERS:
            alike = [] if word in {"black"} else difflib.get_close_matches(word, known, 1, LEAST_ALIKE)  # not "block"
            if not alike:
                return None, f'I don\'t know "{word}". {can}'
            word = alike[0]
        words.append(word)
    meant = [task for task in TASKS if names[task] & set(words)]
    if len(meant) != 1:
        return None, ("Name only one object. " if meant else "Name the object. ") + can
    object_at = max(at for at, word in enumerate(words) if word in names[meant[0]])
    place_at = [at for at, word in enumerate(words) if word in place]
    if not place_at:
        return None, f"Say where to put it. {can}"
    if place_at[0] < object_at:  # "put the yellow square on the green block"
        return None, can
    return meant[0], ""


@dataclass(frozen=True)
class TaskScene:
    number: int
    task: Task
    places: dict  # object name: x, y in m and turn in rad

    @property
    def command(self) -> str:
        return self.task.command

    def poses(self) -> dict:
        """Position and quaternion (w, x, y, z) of each object at the start, as PhysicsArm.place_objects takes them."""
        return {name: ((x, y, HEIGHTS_M[name] / 2), (math.cos(turn / 2), 0.0, 0.0, math.sin(turn / 2)))
                for name, (x, y, turn) in self.places.items()}

    def missing(self, object_poses: dict, finger_opening_m: float) -> str:
        """What is still to do, in words, or "" if the task is done.

        object_poses: as PhysicsArm.object_poses gives them.
        """
        start = self.poses()
        for name, (position, quaternion) in object_poses.items():
            text = name.replace("_", " ")
            if name != self.task.moves:
                if math.dist(position, start[name][0]) > PUSHED_M:
                    return f"the {text} was pushed away"
                continue
            if max(abs(position[0] - SQUARE_CENTER_M[0]), abs(position[1] - SQUARE_CENTER_M[1])) > SQUARE_SIDE_M / 2:
                return f"the {text} isn't on the yellow square"
            upright = 1 - 2 * (quaternion[1] ** 2 + quaternion[2] ** 2)  # cosine of the tilt
            if abs(position[2] - start[name][0][2]) > RAISED_M or upright < math.cos(TILTED_RAD):
                return f"the {text} doesn't stand on the desk"
        if finger_opening_m < LET_GO_M:
            return "the fingers aren't open"
        return ""


def task_scene(number: int) -> TaskScene:
    """Scene `number`, from 0. Any four in a row have both commands, each with the green block left and right."""
    if number < 0:
        raise ValueError("scene numbers start at 0")
    shares = iter(_spread(number, 3 * len(HEIGHTS_M)))
    red_side = 1 if number // 2 % 2 == 0 else -1  # 1 is left

    def between(low, high):
        return round(low + (high - low) * next(shares), 4)  # rounded, to be the same on every computer

    places = {name: (between(*START_X_M), side * between(*START_Y_M), between(-START_TURN_RAD, START_TURN_RAD))
              for name, side in (("green_block", red_side), ("blue_cylinder", -red_side))}
    return TaskScene(number, TASKS[number % len(TASKS)], places)


def _spread(number, count):
    """`count` values from 0 to 1. Over many numbers they cover the range more evenly than random ones.

    This is the R sequence: each value grows by a fixed step per number and wraps around at 1.
    """
    root = 1.0
    for _ in range(60):  # solves root ** (count + 1) = root + 1
        root = (1 + root) ** (1 / (count + 1))
    return [(0.5 + number * root ** -(k + 1)) % 1 for k in range(count)]
