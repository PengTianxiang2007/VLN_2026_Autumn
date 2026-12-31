"""Shared ASENA policy for the RGB service and Habitat evaluation."""
import math
import time

from PIL import Image
from asena_vln import ASENAVLN, waypoints_to_actions
from asena_vln.run_r2r_episode import STUCK_QUERIES
from asena_vln.tokens import ACT_STOP


class NavigationAgent:
    def __init__(self, checkpoint):
        self.model = ASENAVLN.from_pretrained(str(checkpoint), device="cuda:0")
        self.calls = 0
        self.reset()

    def reset(self):
        self.frames = []
        self.pending = []
        self.last_position = None
        self.still = 0

    def step(self, rgb, instruction, position=None):
        # Include the intermediate views while the walker executes a plan.
        self.frames.append(Image.fromarray(rgb[..., :3]).convert("RGB"))
        detail = dict(generated=False, input_modalities=["rgb"])
        if not self.pending:
            started = time.monotonic()
            prediction = self.model.predict(self.frames, instruction)
            self.calls += 1
            actions = waypoints_to_actions(prediction.waypoints, prediction.stop)
            detail.update(generated=True, generation_seconds=time.monotonic() - started,
                          frame_ids=prediction.frame_ids, head=prediction.head,
                          waypoints=prediction.waypoints.tolist(), stop=prediction.stop,
                          actions=actions)
            # Only the Habitat controller has odometry. Never pass it to the model.
            if position is not None:
                if self.last_position is not None and math.dist(position, self.last_position) < 1e-3:
                    self.still += 1
                else:
                    self.still, self.last_position = 0, tuple(position)
            if self.still > STUCK_QUERIES:
                detail["reason"] = "stuck"
                return ACT_STOP, detail
            self.pending = list(actions) or [ACT_STOP]
        return self.pending.pop(0), detail
