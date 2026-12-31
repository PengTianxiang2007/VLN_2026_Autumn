"""Bounded interventions followed by independent, supervised native RxR policy segments."""
import copy
import json
import math
import os
from pathlib import Path
import random
import shutil
import sys
from types import SimpleNamespace

from core import recovery_harness
from core.paths import model_root, resource_root
from core.recovery_responses import ResponsesTools
from core.seeding import episode_rng


MAX_INTERVENTIONS = 3
PROMPT = """Current navigation instruction
{instruction}

At frame {frame} the supervisor suspects a deviation. The alert may be wrong.
Observe the current front view, read the retained checkpoints, and inspect at least
one earlier frame if available. Check the supervisor's tentative progress against
the views before and after each relevant junction and the current instruction.
Decide whether to correct from here or physically return to a junction.

As soon as you confirm that the robot is on the correct instructed branch or path,
call handoff(instruction). If the alert was false, you can hand back immediately.
If you corrected a wrong turn, actually enter the correct path and check the resulting
view. Seeing or facing its entrance is insufficient. Do not drive on to another
landmark once you can hand back. Only declare arrival if already at the final goal.

Write the remaining instruction for a fresh StreamVLN starting at the current pose.
Reuse the original wording wherever it still applies. Remove completed movements,
adjust directions relative to the current heading, and preserve the remaining
landmarks in order, the final goal and its exact stopping condition. Use the same
language as the instruction. Describe navigation only. StreamVLN has no earlier
memory. You have {budget} movements left in the shared episode budget."""
ACTIONS = ("finish_return", "forward", "turn_left", "turn_right")


def save(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n")


class SegmentView:
    """Expose only frames experienced since the last policy reset."""
    def __init__(self, robot, origin, checkpoints):
        self.robot, self.origin, self.checkpoints = robot, origin, checkpoints
        self.next_instruction = None

    @property
    def frame(self):
        return self.robot.frame - self.origin

    @property
    def remaining(self):
        return self.robot.remaining

    @property
    def finished(self):
        return self.robot.finished

    def image(self, frame):
        if not 0 <= frame <= self.frame:
            raise ValueError("Frame outside the current task.")
        return self.robot.image(self.origin + frame)

    def step(self, action):
        self.robot.step(action)

    def status(self):
        return dict(self.robot.status(), frame_id=self.frame, movements=self.frame)


def load_policy(gpu, seed):
    import torch
    from streamvln_eval_rxr import StreamVLNForCausalLM, VLNEvaluator, transformers
    checkpoint = str(resource_root() / "models/StreamVLN_R2R_v1_3")
    torch.cuda.set_device(gpu)
    random.seed(seed)
    tokenizer = transformers.AutoTokenizer.from_pretrained(checkpoint, model_max_length=4096, padding_side="right")
    model = StreamVLNForCausalLM.from_pretrained(checkpoint, attn_implementation="flash_attention_2",
                                                torch_dtype=torch.bfloat16, low_cpu_mem_usage=False,
                                                config=transformers.AutoConfig.from_pretrained(checkpoint))
    model.model.num_history = 8
    model.requires_grad_(False).to(torch.device("cuda", gpu)).eval()
    model.reset(1)
    cfg = str(model_root("streamvln") / "config/vln_rxr.yaml")
    return VLNEvaluator(cfg, split="val_unseen", model=model, tokenizer=tokenizer,
                        args=SimpleNamespace(save_video=False, num_history=8, num_future_steps=4, num_frames=32, seed=seed))


def observations(env, episode):
    obs = env.sim.get_observations_at()
    obs.update(env.task.sensor_suite.get_observations(observations=obs, episode=episode, task=env.task))
    return obs


def retain_frame(robot, folder, frame):
    # Both paths refer to one observation. Local numbering restarts at every handback.
    os.link(robot.image(robot.frame), folder / f"{frame:04d}.png")


class NewAlarm(Exception):
    """Leave the supervisor at a live action boundary, draining its own workers."""


def checkpoint_record(folder, frame, case, episode_id):
    checkpoints = []
    for event in map(json.loads, (folder / "qwen_supervision/events.jsonl").read_text().splitlines()):
        if event["kind"] != "verdict":
            continue
        deviated = event["deviated"]
        node = min(event["B"], frame)  # A proposed STOP has the same pose/view as its preceding frame.
        row = dict(frame=node, available_at=min(event["robot_frame"], frame),
                   review_verdict="OFF_ROUTE" if deviated else "ON_ROUTE",
                   estimated_completed_instruction=None if deviated else event["committed_progress"])
        if deviated:
            row["prior_progress"] = dict(frame=event["A"], estimated_completed_instruction=event["progress_at_A"])
        if checkpoints and checkpoints[-1]["frame"] == node:
            checkpoints[-1] = row
        else:
            checkpoints.append(row)
        if deviated:
            return dict(case=case, episode_id=episode_id, checkpoints=checkpoints,
                        alarm=dict(A=event["A"], B=node, available_at=frame))
    raise RuntimeError("Supervisor alarm has no matching causal verdict.")


def native_segment(policy, env, obs, instruction, seed, *, prompt_rng=None):
    """Start with fresh local history for an initial leg or a handback."""
    if hasattr(policy, "start_segment"):
        return policy.start_segment(env, obs, instruction)
    policy.model.reset_for_env(0)
    if prompt_rng is None:
        prompt_rng = episode_rng(seed, env.current_episode.episode_id)
    intrinsic = policy.get_intrinsic_matrix(policy.sim_sensors_config.rgb_sensor)
    return policy.policy_segment(env, obs, instruction, 0, intrinsic, prompt_rng=prompt_rng)


def follow(robot, policy, instruction, folder, config, can_intervene, seed, *, prompt_rng=None):
    from core.rxr_qwen_supervision import QwenSupervision
    from habitat_sim.utils.common import quat_to_coeffs

    env = robot.env
    origin = robot.frame
    state = env.sim.get_agent_state()
    episode = copy.copy(env.current_episode)
    episode.start_position = state.position.tolist()
    episode.start_rotation = quat_to_coeffs(state.rotation).tolist()
    save(folder / "episode.json", dict(instruction=instruction, origin_global_frame=origin,
         position=episode.start_position, rotation=episode.start_rotation, memory_reset=True))
    native = native_segment(policy, env, observations(env, episode), instruction, seed, prompt_rng=prompt_rng)
    frame = 0
    try:
        with QwenSupervision(folder, config) as monitor:
            monitor.arrived(0)
            retain_frame(robot, folder, 0)
            monitor.observed(0, False)
            while True:
                action = next(native) if frame == 0 else native.send(observations(env, episode))
                monitor.before_action(frame)
                if can_intervene and monitor.alarm and robot.remaining:
                    raise NewAlarm()
                if action == 0 or not robot.remaining:
                    # Review the terminal observation before committing an irreversible native STOP.
                    monitor.arrived(frame + 1)
                    retain_frame(robot, folder, frame + 1)
                    monitor.observed(frame + 1, True)
                    for _, ack in monitor.pending:
                        ack.result()
                    if can_intervene and monitor.alarm and robot.remaining:
                        raise NewAlarm()
                    if action == 0:
                        robot.step("finish_return")
                    return None
                robot.step(ACTIONS[action])
                frame += 1
                monitor.arrived(frame)
                retain_frame(robot, folder, frame)
                monitor.observed(frame, robot.finished)
                if robot.finished:
                    return None
    except NewAlarm:
        ck = checkpoint_record(folder, frame, robot.checkpoints["case"], env.current_episode.episode_id)
        save(folder / "alarm.json", ck)
        return ck
    finally:
        native.close()


def replay_first_handoff(robot, folder, source, args, seed):
    """Continue after a failed policy load without repeating completed API decisions."""
    manifest = json.loads((source / "manifest.json").read_bytes())
    if (manifest["episode_id"], manifest["seed"], manifest["model"], manifest["reasoning_effort"],
        manifest["budget"], manifest["case"]) != (robot.env.current_episode.episode_id, seed, args.model,
                                                  args.effort, robot.remaining, str(args.case)):
        raise ValueError("First handoff belongs to a different frozen run.")
    if (source / "streamvln_01").exists() or not (source / "error.json").is_file():
        raise ValueError("Expected a technical interruption before the first native segment.")
    intervention = source / "intervention_01"
    hand = json.loads((intervention / "handoff.json").read_bytes())
    for line in (source / "actions.jsonl").read_text().splitlines():
        row = json.loads(line)
        if row["action"] not in ACTIONS[1:]:
            raise ValueError("Unexpected terminal action before handoff")
        robot.step(row["action"])
        actual = robot.env.sim.get_agent_state()
        from habitat_sim.utils.common import quat_to_coeffs
        q = quat_to_coeffs(actual.rotation)
        if (math.dist(actual.position, row["after"]["xyz"]) > 0.001
                or abs(sum(a*b for a,b in zip(q, row["after"]["quaternion_xyzw"]))) < 0.99999):
            raise ValueError("Replayed correction diverged from its recorded pose")
    if (robot.frame, robot.remaining) != (hand["global_frame"], hand["remaining_movements"]):
        raise ValueError("First handoff budget mismatch")
    shutil.copytree(intervention, folder / "intervention_01")
    save(folder / "resume.json", dict(source=str(source), frame=robot.frame, original_score=None))
    events = map(json.loads, (intervention / "context.jsonl").read_text().splitlines())
    return hand["remaining_instruction"], sum("assistant" in event for event in events)


def setup_supervision(folder, config, snapshot_sources=True, backbone="streamvln"):
    import core
    runtime = config.parent / "source/runtime"
    if str(runtime / "core") not in core.__path__:
        core.__path__.append(str(runtime / "core"))
    if str(runtime) not in sys.path:
        sys.path.insert(0, str(runtime))
    if not snapshot_sources:
        return
    snapshot = folder / "source"
    shutil.copyfile(__file__, snapshot / "rxr_handoff.py")
    sources = ("rsi.py", "evaluation.py", "vlnverse/adapter.py") if backbone == "asenavln" else ("streamvln/streamvln_eval_rxr.py",)
    for name in sources:
        shutil.copyfile(model_root(backbone) / name, snapshot / Path(name).name)
    shutil.copytree(runtime, snapshot / "supervision_runtime", ignore=shutil.ignore_patterns("__pycache__"))
    for name in ["config.json", *json.loads(config.read_bytes())["prompts"].values()]:
        shutil.copyfile(config.parent / name, snapshot / name)


def run(robot, instruction, folder, args, key, seed):
    config = args.handoff_supervision
    setup_supervision(folder, config)
    checkpoints, origin, turns = robot.checkpoints, 0, 0
    policy = getattr(args, "resident_policy", None)
    prompt_rng = None
    for number in range(1, MAX_INTERVENTIONS + 1):
        if number == 1 and args.resume_first_handoff:
            instruction, turns = replay_first_handoff(robot, folder, args.resume_first_handoff, args, seed)
            origin = robot.frame
        else:
            intervention = folder / f"intervention_{number:02d}"
            intervention.mkdir()
            view = SegmentView(robot, origin, checkpoints)
            save(intervention / "checkpoints.json", checkpoints)
            prompt = PROMPT.format(instruction=instruction, frame=view.frame, budget=view.remaining)
            controller = getattr(args, "handoff_controller", None)
            if controller is None:
                turns += recovery_harness.recover(view, prompt, intervention, key, args.model, args.effort,
                                                  ResponsesTools(args.responses_endpoint), handback=True)
            else:
                turns += controller(view, prompt, intervention)
            if not view.next_instruction:
                break
            origin, instruction = robot.frame, view.next_instruction
            save(intervention / "handoff.json", dict(global_frame=origin, remaining_instruction=instruction,
                                                     remaining_movements=robot.remaining))
        if policy is None:
            policy = load_policy(0, seed)
            if args.keep_streamvln:
                args.resident_policy = policy
        segment = folder / f"streamvln_{number:02d}"
        segment.mkdir()
        if prompt_rng is None and not hasattr(policy, "start_segment"):
            prompt_rng = episode_rng(seed, robot.env.current_episode.episode_id)
        checkpoints = follow(robot, policy, instruction, segment, config, number < MAX_INTERVENTIONS,
                             seed, prompt_rng=prompt_rng)
        if checkpoints is None:
            break
    return turns
