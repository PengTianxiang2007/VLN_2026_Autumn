"""ASENA front-RGB policy and matching Habitat configuration for online handbacks."""
import json

import habitat

from backbone.asenavln.evaluation import NavigationAgent, habitat_config
from core.paths import resource_root


def opennav_config(path):
    # Both the initial segment and the replayed simulator must render the same camera.
    config = habitat_config(path)
    with habitat.config.read_write(config):
        config.habitat.dataset.data_path = str(resource_root() / "assets/StreamVLN/opennav100/rand100.json.gz")
        config.habitat.seed = 100
        config.habitat.simulator.habitat_sim_v0.gpu_device_id = 0
        config.habitat.environment.max_episode_steps = 500
    return config


class SegmentAgent(NavigationAgent):
    def start_segment(self, env, obs, instruction):
        self.reset()
        try:
            while True:
                # Identical to the standalone controller. Only its stuck check uses position.
                position = env.sim.get_agent_state().position.tolist()
                action, detail = self.step(obs["rgb"], instruction, position)
                if detail["generated"]:
                    print(json.dumps(dict(episode_id=env.current_episode.episode_id,
                                          segment_frame=len(self.frames)-1, **detail)), flush=True)
                obs = yield int(action)
        finally:
            self.reset()


def load_agent():
    checkpoint = resource_root() / "models/asenavln-4b"
    agent = SegmentAgent(checkpoint)
    print(f"ASENA-VLN-4B ready on cuda:0 from {checkpoint}", flush=True)
    return agent
