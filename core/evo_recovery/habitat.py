"""Private Habitat boundary. No metrics, reference or pose in monitor/agent prompts."""
from pathlib import Path

from core.paths import model_root, resource_root


def cohort(args):
    import habitat
    name = "rxr" if args.benchmark == "rxr" else "r2r"
    source = str(model_root("streamvln") / "config" / f"vln_{name}.yaml")
    if args.expert == "asenavln":
        from backbone.asenavln.evaluation import habitat_config
        cfg = habitat_config(source)
    else:
        from streamvln_eval_rxr import get_habitat_config
        cfg = get_habitat_config(source)
    with habitat.config.read_write(cfg):
        h = cfg.habitat
        h.dataset.split = "val_unseen"
        h.seed = args.seed
        h.environment.max_episode_steps = args.budget
        h.simulator.habitat_sim_v0.gpu_device_id = 0
        if args.benchmark == "opennav100":
            h.dataset.data_path = str(resource_root() / "assets/StreamVLN/opennav100/rand100.json.gz")
    ds = habitat.make_dataset(h.dataset.type, config=h.dataset)
    selected = {str(e.episode_id): e for e in ds.episodes if str(e.episode_id) in args.ids}
    if set(selected) != set(args.ids):
        raise ValueError("Missing episode IDs: " + str(set(args.ids)-set(selected)))
    ds.episodes = [selected[e] for e in args.ids]
    for episode in ds.episodes:
        scene = Path(episode.scene_id)
        if not scene.is_file() or not scene.with_suffix(".navmesh").is_file():
            raise FileNotFoundError(scene)
    return cfg, ds


class World:
    def __init__(self, env, episode, seed):
        self.env, self.episode, self.seed = env, episode, seed
        self.instruction = episode.instruction.instruction_text

    def reset(self):
        self.env.seed(self.seed)
        self.env.current_episode = self.episode
        self.obs = self.env.reset()

    def image(self):
        from PIL import Image
        return Image.fromarray(self.obs["rgb"][..., :3]).convert("RGB")

    def step(self, action):
        self.obs = self.env.step(action)

    @property
    def done(self):
        return self.env.episode_over

    def score(self):
        m = self.env.get_metrics()
        return dict(episode_id=str(self.episode.episode_id), scene=Path(self.episode.scene_id).stem,
                    success=int(m["success"]), spl=float(m["spl"]))
