"""Run the official ASENA-VLN policy with the project's Habitat datasets and metrics."""
import argparse
import gzip
import json
from pathlib import Path
from statistics import mean

import habitat
from asena_vln.run_r2r_episode import (CAMERA_HEIGHT, FORWARD_M, MAX_ACTIONS,
                                      SENSOR_HFOV, SENSOR_SIZE, TURN_DEG)
from backbone.asenavln.vlnverse.adapter import NavigationAgent
from backbone.streamvln.streamvln import rxr_dataset  # Register English Guide episodes.
from backbone.streamvln.streamvln.habitat_extensions import measures  # Register oracle metrics.
from backbone.streamvln.streamvln.rxr_capture import EpisodeCapture
from backbone.streamvln.streamvln.rxr_metrics import normalized_dtw
from core.paths import resource_root


def habitat_config(path, split="val_unseen"):
    config = habitat.get_config(str(path))
    with habitat.config.read_write(config):
        config.habitat.dataset.split = split
        config.habitat.environment.max_episode_steps = MAX_ACTIONS
        sim = config.habitat.simulator
        sim.forward_step_size, sim.turn_angle = FORWARD_M, int(TURN_DEG)
        sim.habitat_sim_v0.allow_sliding = True
        agent = sim.agents.main_agent
        agent.height, agent.radius = 1.5, 0.1
        rgb = agent.sim_sensors.rgb_sensor
        rgb.width = rgb.height = SENSOR_SIZE
        rgb.hfov = int(SENSOR_HFOV)
        rgb.position = [0.0, CAMERA_HEIGHT, 0.0]
        del agent.sim_sensors["depth_sensor"]
    return config


def run_episode(env, episode, agent, reference, capture=None):
    env.current_episode = episode
    obs = env.reset()
    agent.reset()
    instruction = episode.instruction.instruction_text
    positions = [env.sim.get_agent_state().position.tolist()]
    steps = 0
    if capture:
        capture.frame(0, None, obs, env)
    while not env.episode_over:
        action, detail = agent.step(obs["rgb"], instruction, positions[-1])
        if detail["generated"]:
            print(json.dumps(dict(episode_id=episode.episode_id, step=steps, **detail)))
        obs = env.step(action)
        steps += 1
        if capture:
            capture.frame(steps, action, obs, env)
        position = env.sim.get_agent_state().position.tolist()
        if position != positions[-1]:
            positions.append(position)
    metrics = env.get_metrics()
    result = dict(scene_id=Path(episode.scene_id).stem, episode_id=episode.episode_id,
                  episode_instruction=instruction, steps=steps, success=float(metrics["success"]),
                  spl=float(metrics["spl"]), os=float(metrics["oracle_success"]),
                  ne=float(metrics["distance_to_goal"]))
    if reference is not None:
        result.update(ndtw=normalized_dtw(positions, reference), language=episode.info.get("language", "en"))
    if capture:
        result.update(capture=capture.relative_path, frames=steps + 1)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model_path", type=Path, required=True)
    parser.add_argument("--habitat_config_path", type=Path, required=True)
    parser.add_argument("--benchmark", choices=("r2r", "rxr", "opennav100"), required=True)
    parser.add_argument("--eval_split", default="val_unseen")
    parser.add_argument("--episode_limit", type=int, default=0)
    parser.add_argument("--output_path", type=Path, required=True)
    args = parser.parse_args()

    config = habitat_config(args.habitat_config_path, args.eval_split)
    source = config.habitat.dataset
    opennav = args.benchmark == "opennav100"
    if opennav:
        base = resource_root() / "assets/StreamVLN/opennav100"
        with habitat.config.read_write(config):
            source.data_path = str(base / "rand100.json.gz")
            config.habitat.seed = 100
            config.habitat.environment.max_episode_steps = 500
    data = habitat.make_dataset(source.type, config=source)
    keys = dict(sucs_all="success", spls_all="spl", oss_all="os", ones_all="ne")
    gt = None
    if args.benchmark == "rxr" or opennav:
        gt_path = source.data_path.format(split=source.split).replace(".json.gz", "_gt.json.gz")
        with gzip.open(gt_path, "rt") as stream:
            gt = json.load(stream)
        if opennav:
            manifest = json.loads((base / "episodes.json").read_text())["episodes"]
            expected = {str(row["episode_id"]) for row in manifest}
            ids = {str(ep.episode_id) for ep in data.episodes}
            if not (len(expected) == len(data.episodes) == len(manifest) == 100 and expected == ids == set(gt)):
                raise ValueError("OpenNav100 manifest, episodes and ground truth must match.")
        keys["ndtws_all"] = "ndtw"
        data.episodes.sort(key=lambda ep: ep.scene_id)
    elif args.episode_limit:
        data.episodes.sort(key=lambda ep: (ep.scene_id, ep.episode_id))
    else:
        data.episodes.sort(key=lambda ep: ep.scene_id)
    if args.episode_limit:
        data.episodes = data.episodes[:args.episode_limit]

    agent = NavigationAgent(args.model_path)
    results = []
    with habitat.Env(config=config, dataset=data) as env, (args.output_path / "result.json").open("x") as log:
        for episode in data.episodes:
            reference = gt[str(episode.episode_id)]["locations"] if gt is not None else None
            capture = (EpisodeCapture(args.output_path, Path(episode.scene_id).stem, episode, reference)
                       if opennav else None)
            result = run_episode(env, episode, agent, reference, capture)
            if opennav:
                result["seed"] = config.habitat.seed
            print(json.dumps(result, allow_nan=False), file=log, flush=True)
            results.append(result)
    summary = {name: mean(row[key] for row in results) for name, key in keys.items()}
    summary["length"] = len(results)
    (args.output_path / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
