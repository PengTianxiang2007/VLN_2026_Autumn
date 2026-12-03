"""Rescore the three recorded budget endings against the original Habitat evaluator."""
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sys
from types import SimpleNamespace
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT)]
from core.paths import model_environment, model_python, model_root

OUT = ROOT / "outputs" / HERE.relative_to(ROOT / "experiments")
HISTORY = OUT.parent / "run_20261203_direct_deepseek_max20_01"
CASES = ("R500", "R498", "R252")


def read(path):
    return json.loads(path.read_bytes())


def replay(case):
    from core import recovery_harness
    from run_rxr_recovery_harness import run, save

    old = HISTORY / "full" / case / "attempt_02"
    dest = OUT / case
    dest.mkdir()
    events = [json.loads(line) for line in (old / "context.jsonl").read_text().splitlines()]
    decisions = {r["turn"]: r["assistant"] for r in events if "assistant" in r}
    actions = [json.loads(line) for line in (old / "actions.jsonl").read_text().splitlines()]
    error = read(old / "error.json")["message"]
    terminal_turn = int(re.fullmatch(r"Incomplete .+ tool decision on turn (\d+): stop", error)[1])
    assert set(decisions) == set(range(1, terminal_turn))
    assert len(actions) == 300 and actions[-1]["remaining"] == 0
    real_recover = recovery_harness.recover
    turn = 0

    def recorded_reply(*_):
        nonlocal turn
        turn += 1
        if turn == terminal_turn:
            return {"choices": [{"finish_reason": "stop", "message": {"content": None}}]}
        return {"choices": [{"finish_reason": "tool_calls", "message": decisions[turn]}]}

    distances = []

    def recorded_recovery(robot, prompt, folder, key, model, effort, _transport):
        step = robot.step
        distances.append(float(robot.env.get_metrics()["distance_to_goal"]))

        def checked_step(action):
            expected = actions[robot.moves]
            assert expected["action"] == action and action != "finish_return"
            step(action)
            from run_rxr_recovery_harness import pose
            actual = pose(robot.env)
            assert expected["frame_id"] == robot.frame
            assert math.dist(expected["after"]["xyz"], actual["xyz"]) <= 0.001
            assert abs(sum(a*b for a,b in zip(expected["after"]["quaternion_xyzw"], actual["quaternion_xyzw"]))) >= 0.99999
            distances.append(float(robot.env.get_metrics()["distance_to_goal"]))

        robot.step = checked_step
        n = real_recover(robot, prompt, folder, key, model, effort, recorded_reply)
        assert n == terminal_turn and robot.moves == len(actions) and robot.remaining == 0
        return n

    args = SimpleNamespace(case=old / "source", output=dest, gpu=1, model="deepseek-flash",
                           effort="max", responses_endpoint=None)
    with patch.object(recovery_harness, "recover", recorded_recovery):
        run(args, "")
    result = read(dest / "result.json")
    assert result["stop_reason"] == "budget"
    return dict(result, history=str(old), handoff_distance=distances[0], closest_distance=min(distances),
                closest_at_move=distances.index(min(distances)), turns_in_place=sum(
                    a["action"].startswith("turn_") for a in actions))


def metrics(rows):
    return dict(scored=len(rows), successes=sum(int(r["success"]) for r in rows),
                mean_spl=sum(r["spl"] for r in rows)/len(rows))


if __name__ == "__main__":
    if sys.argv[1:] != ["--worker"]:
        from evaluate import check_gpu
        check_gpu(1, 2000, False)
        env = model_environment("streamvln")
        env.pop("CUDA_VISIBLE_DEVICES", None)
        env["CUDA_DEVICE_ORDER"] = "PCI_BUS_ID"
        os.chdir(model_root("streamvln"))
        python = str(model_python("streamvln"))
        os.execve(python, [python, "-Bu", str(Path(__file__).resolve()), "--worker"], env)
    from run_rxr_recovery_harness import save
    OUT.mkdir(parents=True, exist_ok=False)
    save(OUT / "manifest.json", dict(mode="recorded_tool_replay", cases=CASES, source=str(HISTORY),
         attempt=2, seed=100, gpu=1, api_requests=0, replay_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()))
    three = [replay(case) for case in CASES]
    old_scores = list(read(HISTORY / "summary.json")["results"].values())
    all_scores = old_scores + three
    expected = {r["episode_id"] for r in read(HISTORY / "manifest.json")["cases"]}
    assert len(all_scores) == len(expected) == 20 and {r["episode_id"] for r in all_scores} == expected
    summary = dict(replayed=three, current=metrics(all_scores), original=metrics([r["original"] for r in all_scores]))
    save(OUT / "summary.json", summary)
    print(json.dumps(summary), flush=True)
