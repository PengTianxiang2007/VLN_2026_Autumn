"""Two simultaneous Habitat views for DualVLN, with the standard V3-B world clock."""
from copy import deepcopy
from math import radians
from pathlib import Path

from core.paths import model_root, resource_root
from scripts.v3b_pool.sessions import Navigation as PooledNavigation


def cohort(args):
    import habitat
    from omegaconf import open_dict
    from backbone.streamvln.streamvln import rxr_dataset  # noqa: F401, register RxR English Guide
    from backbone.streamvln.streamvln.habitat_extensions import measures  # noqa: F401, oracle metrics

    paths = {'opennav100': 'opennav100/rand100.json.gz',
             'r2r': 'r2r/{split}/{split}.json.gz',
             'rxr': 'rxr/{split}/{split}_guide.json.gz'}
    assets = resource_root() / 'assets/StreamVLN'
    name = 'rxr' if args.benchmark == 'rxr' else 'r2r'
    cfg = habitat.get_config(str(model_root('streamvln') / 'config' / f'vln_{name}.yaml'))
    with habitat.config.read_write(cfg):
        h = cfg.habitat
        h.seed = args.seed
        h.environment.max_episode_steps = args.budget
        h.dataset.split = 'val_unseen'
        h.dataset.scenes_dir = str(assets)
        h.dataset.data_path = str(assets / paths[args.benchmark])
        h.simulator.habitat_sim_v0.gpu_device_id = 0
        sensors = h.simulator.agents.main_agent.sim_sensors
        # Habitat's LookDown rotates the sensor around local +X by a negative
        # angle. Both views share the same optical centre, captured in one tick.
        down = deepcopy(sensors.rgb_sensor)
        with open_dict(down):
            down.uuid = 'rgb_down'
        down.orientation = [-radians(30), 0.0, 0.0]
        sensors.rgb_down_sensor = down
        del sensors.depth_sensor  # nextdit_async's visual tower consumes only RGB

    ds = habitat.make_dataset(h.dataset.type, config=h.dataset)
    ids = [str(i) for i in args.ids]
    selected = {str(e.episode_id): e for e in ds.episodes}
    missing = set(ids) - selected.keys()
    if missing or len(ids) != len(set(ids)):
        raise ValueError(f'Duplicate or missing {args.benchmark} episode IDs: {sorted(missing)}')
    ds.episodes = [selected[i] for i in ids]
    for scene in {Path(e.scene_id) for e in ds.episodes}:
        if not scene.is_file() or not scene.with_suffix('.navmesh').is_file():
            raise FileNotFoundError(scene)
    return cfg, ds


class RemoteSession:
    """Delegate lease ownership, trace events and idempotent close to V3-B."""
    def __init__(self, session):
        self.session = session

    def propose(self, obs, frame):
        s = self.session
        if s.closed:
            raise RuntimeError('Use after release')
        position = s.factory.env.sim.get_agent_state().position
        payload = {key: obs[key] for key in ('rgb', 'rgb_down')}
        return s.remote.propose(s.token, payload, position, None, frame)

    def close(self, recovery=False):
        self.session.close(recovery=recovery)


class Navigation(PooledNavigation):
    def open(self, instruction, history, trace):
        return RemoteSession(super().open(instruction, history, trace))
