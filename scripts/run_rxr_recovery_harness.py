"""Run the standalone recovery loop from a frozen RxR checkpoint-recovery case."""
import argparse
from datetime import datetime, timezone
import getpass
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys

from evaluate import PROJECT, check_gpu
from core.paths import model_environment, model_python, model_root


def read(path):
    return json.loads(path.read_bytes())


def save(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n")
    tmp.replace(path)


def pose(env):
    from habitat_sim.utils.common import quat_to_coeffs
    state = env.sim.get_agent_state()
    return dict(xyz=state.position.tolist(), quaternion_xyzw=quat_to_coeffs(state.rotation).tolist())


class RecoveryRobot:
    """Public robot tools backed by the original Habitat episode and observed RGB history."""
    def __init__(self, env, folder, checkpoints, prefix, capture, budget, rgb, resume=False, record_rgbd=False):
        from PIL import Image
        self.env, self.folder, self.capture = env, folder, capture
        self.record_rgbd = record_rgbd
        self.checkpoints, self.prefix = checkpoints, prefix
        self.handoff = self.frame = checkpoints["alarm"]["available_at"]
        self.moves, self.remaining, self.finished = 0, budget, False
        (folder / "frames").mkdir(exist_ok=resume)
        if not resume:
            Image.fromarray(rgb).save(self.image(self.frame))

    def replay_actions(self):
        """Restore simulator and native metrics up to a committed stage boundary."""
        path = self.folder / "actions.jsonl"
        if not path.exists():
            return
        ids = {"forward": 1, "turn_left": 2, "turn_right": 3}
        for line in path.read_text().splitlines():
            row = json.loads(line)
            self.env.step(ids[row["action"]])
            self.frame += 1
            self.moves += 1
            self.remaining -= 1
            if self.frame != row["frame_id"] or self.remaining != row["remaining"]:
                raise ValueError("Inconsistent saved action sequence")
        actual = pose(self.env)
        dot = sum(a*b for a,b in zip(actual["quaternion_xyzw"],row["after"]["quaternion_xyzw"]))
        if math.dist(actual["xyz"], row["after"]["xyz"]) > .001 or abs(dot) < .99999:
            raise ValueError("Stage replay did not restore the saved pose")

    def image(self, frame):
        if frame < self.handoff:
            return self.capture / self.prefix[frame]["rgb"]
        return self.folder / "frames" / f"{frame:05d}.png"

    def status(self):
        return dict(frame_id=self.frame, movements=self.moves, remaining=self.remaining,
                    status="finished" if self.finished else "ready" if self.remaining else "budget_exhausted")

    def step(self, action):
        from PIL import Image
        before = pose(self.env)
        action_id = {"forward": 1, "turn_left": 2, "turn_right": 3, "finish_return": 0}[action]
        obs = self.env.step(action_id)
        if action_id:
            self.frame += 1
            self.moves += 1
            self.remaining -= 1
            Image.fromarray(obs["rgb"][:, :, :3]).save(self.image(self.frame))
        self.finished = self.env.episode_over
        row = dict(action=action, before=before, after=pose(self.env), **self.status())
        if self.record_rgbd:
            import numpy as np
            from scripts.run_rxr_roundtrip import pose as sensor_pose
            suffix = "" if action_id else "-stop"
            stem = f"{self.frame:05d}{suffix}"
            rgb_path = self.folder/"frames"/(stem+".png")
            if not action_id:
                Image.fromarray(obs["rgb"][:,:,:3]).save(rgb_path)
            depth_path = self.folder/"frames"/(stem+".depth.npy")
            np.save(depth_path,obs["depth"],allow_pickle=False)
            row.update(rgb=str(rgb_path.relative_to(self.folder)),depth=str(depth_path.relative_to(self.folder)),
                       camera=sensor_pose(self.env.sim.get_agent_state().sensor_states["rgb"]))
        with (self.folder / "actions.jsonl").open("a") as log:
            log.write(json.dumps(row) + "\n")


def run(args, key):
    import habitat
    import numpy as np
    from PIL import Image
    from core import recovery_harness

    src, out = args.case, args.output
    plan = read(src / "plan.json")
    ck = read(src / "checkpoings.json")
    task = plan["task"]
    eid, frame, budget = task["episode_id"], plan["handoff_frame"], plan["movement_budget"]
    if (ck["case"], ck["episode_id"], ck["alarm"]["available_at"]) != (task["case"], eid, frame):
        raise ValueError("Checkpoint and case IDs or alarm boundaries differ.")
    if not all(0 <= c["frame"] <= c["available_at"] <= frame for c in ck["checkpoints"]):
        raise ValueError("Checkpoint history crosses the alarm boundary.")
    capture = Path(task["capture"])
    prefix = []
    with (capture / "trace.jsonl").open() as stream:
        for line in stream:
            row = json.loads(line)
            if row["step"] != len(prefix):
                raise ValueError("Non-contiguous capture.")
            prefix.append(row)
            if row["step"] == frame:
                break
    if frame < 0 or len(prefix) != frame + 1:
        raise ValueError("Missing handoff in capture.")
    config = Path(plan.get("habitat_config", model_root("streamvln") / "config/vln_rxr.yaml"))
    snapshot = out / "source"
    resume = getattr(args, "resume_stage", False)
    transport = None
    if not resume:
        snapshot.mkdir()
        hashes = {}
        transport = None
        extra_files = []
        if args.responses_endpoint:
            from core import recovery_responses
            transport = recovery_responses.ResponsesTools(args.responses_endpoint)
            extra_files.append(Path(recovery_responses.__file__))
        for path in (Path(__file__), Path(recovery_harness.__file__), config, src / "plan.json",
                     src / "prompt.txt", src / "checkpoings.json", *extra_files):
            shutil.copyfile(path, snapshot / path.name)
            hashes[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
        save(out / "manifest.json", dict(case=str(src), episode_id=eid, handoff=frame,
             budget=budget, seed=plan["seed"], model=args.model, reasoning_effort=args.effort, gpu=args.gpu, source_sha256=hashes,
             endpoint=getattr(args, "codex_launcher", None) or args.responses_endpoint or "https://api.deepseek.com/chat/completions",
             git=subprocess.check_output(["git", "-C", str(PROJECT), "rev-parse", "HEAD"], text=True).strip(),
             utc=datetime.now(timezone.utc).isoformat()))
    if plan.get("backbone") == "asenavln":
        from backbone.asenavln.rsi import opennav_config
        cfg = opennav_config(config)
    else:
        import rxr_dataset  # registers the original RxR English dataset
        from habitat_extensions import measures  # registers RxR measurements
        from habitat_baselines.config.default import get_config
        cfg = get_config(str(config))
    with habitat.config.read_write(cfg):
        cfg.habitat.simulator.habitat_sim_v0.gpu_device_id = 0 if args.handoff_supervision else args.gpu
        cfg.habitat.environment.max_episode_steps = sum(r["action_id"] != 0 for r in prefix[1:]) + budget + 1
    ds = habitat.make_dataset(cfg.habitat.dataset.type, config=cfg.habitat.dataset)
    episode, = [ep for ep in ds.episodes if str(ep.episode_id) == str(eid)]
    ds.episodes = [episode]
    env = habitat.Env(config=cfg, dataset=ds)
    try:
        env.seed(plan["seed"])
        env.current_episode = episode
        env.reset()
        for r in prefix[1:]:
            if r["action_id"]:
                env.step(r["action_id"])
            elif r["step"] != frame:
                raise ValueError("Unexpected STOP in replay prefix.")
        target = prefix[-1]["pose"]
        if math.dist(pose(env)["xyz"], target["xyz"]) > 0.01:
            raise RuntimeError("Prefix does not reproduce the handoff location.")
        env.sim.set_agent_state(target["xyz"], target["quaternion_xyzw"])
        rgb = env.sim.get_sensor_observations()["rgb"][:, :, :3]
        actual = pose(env)
        with Image.open(capture / prefix[-1]["rgb"]) as original:
            mae = float(np.abs(rgb.astype(float) - np.asarray(original.convert("RGB"))).mean())
        if (mae > 5 or math.dist(actual["xyz"], target["xyz"]) > 0.001
                or abs(np.dot(actual["quaternion_xyzw"], target["quaternion_xyzw"])) < 0.99999):
            raise RuntimeError("Handoff pose or rendered image differs from capture.")
        if not resume:
            save(out / "placement.json", dict(frame=frame, pose=actual, image_mean_absolute_difference=mae))
        robot = RecoveryRobot(env, out, ck, prefix, capture, budget, rgb, resume=resume, record_rgbd=plan.get("record_rgbd",False))
        if resume:
            robot.replay_actions()
        if getattr(args, "stage_handler", None):
            turns = args.stage_handler(robot)
            if turns is None:
                return
        elif args.handoff_supervision:
            from core import rxr_handoff
            instruction = read(capture / "episode.json")["instruction"]
            turns = rxr_handoff.run(robot, instruction, out, args, key, plan["seed"])
        else:
            turns = recovery_harness.recover(robot, (src / "prompt.txt").read_text(), out, key, args.model, args.effort, transport)
        metrics = env.get_metrics()
        score = dict(case=task["case"], episode_id=eid, seed=plan["seed"], moves=robot.moves,
                     turns=turns, stop_reason="finish_return" if getattr(env.task, "is_stop_called", False) else "budget",
                     success=float(metrics["success"]), spl=float(metrics["spl"]),
                     distance=float(metrics["distance_to_goal"]),
                     original={"success": task["baseline_success"], "spl": task["baseline_spl"]})
        save(out / "result.json", score)
        print(json.dumps(score), flush=True)
    finally:
        env.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", type=Path, required=True, help="Frozen full-arm case with plan, prompt and checkpoints.")
    parser.add_argument("--output", type=Path, required=True, help="A new output directory.")
    parser.add_argument("--gpu", type=int, required=True)
    parser.add_argument("--model", default="deepseek-flash")
    parser.add_argument("--effort", choices=("low", "high", "xhigh", "max"), help="Requested model reasoning effort.")
    parser.add_argument("--responses-endpoint", help="Use this HTTPS Responses endpoint with RECOVERY_API_KEY.")
    parser.add_argument("--handoff-supervision", type=Path, metavar="CONFIG",
                        help="Enable handback with the frozen online Qwen supervision bundle.")
    parser.add_argument("--resume-first-handoff", type=Path, help="Reuse a recorded first correction interrupted before native navigation.")
    parser.add_argument("--keep-streamvln", action="store_true", help="Retain loaded policy weights after closing Habitat.")
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    args.case, args.output = args.case.resolve(strict=True), args.output.resolve()
    if (args.keep_streamvln or args.resume_first_handoff) and not args.handoff_supervision:
        parser.error("Retention and first-handoff resume apply only to handback runs")
    if args.resume_first_handoff:
        args.resume_first_handoff = args.resume_first_handoff.resolve(strict=True)
    if args.handoff_supervision:
        args.handoff_supervision = args.handoff_supervision.resolve(strict=True)
        if not args.responses_endpoint:
            parser.error("Handback requires --responses-endpoint")
    if not args.worker:
        check_gpu(args.gpu, 22000 if args.handoff_supervision else 2000, False)
        env = model_environment("streamvln")
        if args.handoff_supervision:
            env["CUDA_VISIBLE_DEVICES"] = str(args.gpu)
        else:
            env.pop("CUDA_VISIBLE_DEVICES", None)
        env["CUDA_DEVICE_ORDER"] = "PCI_BUS_ID"
        python = str(model_python("streamvln"))
        command = [python, "-Bu", str(Path(__file__).resolve()), "--worker", "--case", str(args.case),
                   "--output", str(args.output), "--gpu", str(args.gpu), "--model", args.model]
        if args.handoff_supervision:
            command.extend(("--handoff-supervision", str(args.handoff_supervision)))
        if args.keep_streamvln:
            command.append("--keep-streamvln")
        if args.resume_first_handoff:
            command.extend(("--resume-first-handoff", str(args.resume_first_handoff)))
        if args.effort:
            command.extend(("--effort", args.effort))
        if args.responses_endpoint:
            command.extend(("--responses-endpoint", args.responses_endpoint))
        os.chdir(model_root("streamvln"))
        os.execve(python, command, env)
    key_name = "RECOVERY_API_KEY" if args.responses_endpoint else "DEEPSEEK_API_KEY"
    key = os.environ.pop(key_name, "") or getpass.getpass("Recovery endpoint API key: ")
    if not key:
        parser.error("A recovery endpoint API key is required.")
    args.output.mkdir(parents=True, exist_ok=False)
    try:
        run(args, key)
    except Exception as exc:
        save(args.output / "error.json", {"type": type(exc).__name__, "message": str(exc)})
        raise
    finally:
        if getattr(args, "resident_policy", None) is not None:
            import signal
            args.resident_policy.model.reset_for_env(0)
            save(args.output / "resident.json", dict(pid=os.getpid(), physical_gpu=args.gpu,
                 model="StreamVLN_R2R_v1_3", state="weights_retained", simulation_closed=True,
                 scored=(args.output / "result.json").is_file()))
            print("StreamVLN weights retained; simulation closed.", flush=True)
            while True:
                signal.pause()


if __name__ == "__main__":
    main()
