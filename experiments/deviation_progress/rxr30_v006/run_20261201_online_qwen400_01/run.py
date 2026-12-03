"""Run the frozen 400 new RxR trajectories and summarize the 400 and 500 cohorts."""
from argparse import Namespace
from datetime import datetime, timezone
import fcntl
import json
import math
import os
from pathlib import Path
import subprocess

from ..run_20261201_online_qwen50_timing_01 import run as baseline

HERE = Path(__file__).resolve().parent
OUT = baseline.OUT.with_name(HERE.name)
PREVIOUS = OUT.with_name("run_20261201_online_qwen100_timing_01")
read, save = baseline.read, baseline.write_json


def state(phase, **fields):
    save(OUT / "status.json", dict(phase=phase, pid=os.getpid(), planned=400,
         updated_at=datetime.now(timezone.utc).isoformat(), **fields))


def navigate():
    dest = OUT / "online"
    if (dest / "summary.json").is_file():
        return
    pilot = read(OUT.parent / "run_20261201_online_qwen2_01/plan.json")
    os.environ.setdefault("STREAMVLN_VENV", str(Path(pilot["command"][0]).parent.parent))
    dest.mkdir(exist_ok=True)
    args = Namespace(backbone="streamvln", benchmark="rxr", gpu=1, sim_gpu=None,
                     mode="physical", resume=None, episodes=0, output=str(dest))
    cmd, env, cwd, _ = baseline.build_command(args)
    frozen = baseline.OUT
    cmd[cmd.index("streamvln/streamvln_eval_rxr.py")] = str(frozen/"source/streamvln_eval_rxr.py")
    cmd.extend(["--capture_manifest", str(OUT/"episodes.json"), "--paired_timing_seed", "100",
                "--qwen_supervision", str(frozen/"config.json")])
    env["PYTHONPATH"] = str(frozen/"source/runtime") + os.pathsep + env["PYTHONPATH"]
    for attempt in (1, 2):
        baseline.check_gpu(1, 22000)
        with (dest/"run.log").open("a") as log:
            proc = subprocess.Popen(cmd, env=env, cwd=cwd, stdin=subprocess.DEVNULL,
                                    stdout=log, stderr=subprocess.STDOUT)
            state("running", worker_pid=proc.pid, attempt=attempt, command=cmd)
            if proc.wait() == 0:
                return
    raise RuntimeError("Native online evaluation failed twice; see online/run.log")


def measurements(batch):
    dest = batch / "online"
    with (dest/"result.json").open() as f:
        for row in map(json.loads, f):
            q = read(dest / row["capture"] / "qwen_supervision/result.json")
            wall, action, terminal = row["navigation_wall_s"], q["action_wait_s"], q["terminal_wait_s"]
            if row["steps"] != q["terminal"] or q["max_lead_frames"] > 12 or not 0 <= action+terminal < wall:
                raise ValueError(f"Invalid timing or frame boundary in {row['episode_id']}")
            valid = all(math.isfinite(row[k]) for k in ("success","spl","os","ne","ndtw"))
            yield dict(episode_id=str(row["episode_id"]), success=int(row["success"]) if valid else None,
                       spl=row["spl"] if valid else None, first_alarm=q["first_alarm"], total_s=wall,
                       action_wait_s=action, terminal_wait_s=terminal, wait_s=action+terminal)


def timing(rows):
    n = len(rows)
    if not n:
        return dict(count=0, means=None, wait_increase_pct=None, wait_share_pct=None)
    means = {k:sum(r[k] for r in rows)/n for k in ("total_s","wait_s","action_wait_s","terminal_wait_s")}
    wait, total = means["wait_s"], means["total_s"]
    return dict(count=n, means=means, wait_increase_pct=100*wait/(total-wait), wait_share_pct=100*wait/total)


def report(rows, manifest, target):
    ids = {str(r["episode_id"]) for r in read(manifest)["episodes"]}
    if len(rows) != target or len(ids) != target or {r["episode_id"] for r in rows} != ids:
        raise ValueError(f"Expected exactly {target} frozen episodes")
    scored = [r for r in rows if r["success"] is not None]
    wins = [r for r in scored if r["success"]]
    groups = {}
    for label,flag in (("success",1),("failure",0),("unscored",None)):
        group = [r for r in rows if r["success"] == flag]
        alarms = sum(r["first_alarm"] is not None for r in group)
        groups[label] = dict(count=len(group), alarms=alarms, rate=alarms/len(group) if group else None)
    return dict(completed=target, scored=len(scored), successes=len(wins),
                sr=len(wins)/len(scored) if scored else None,
                mean_spl=sum(r["spl"] for r in scored)/len(scored) if scored else None,
                technical_score_skips=target-len(scored), alarms_by_outcome=groups, all_timing=timing(rows),
                successful_no_alarm=timing([r for r in wins if r["first_alarm"] is None]), episodes=rows)


def main():
    with open("/tmp/vln_2026_gpu_1.lock", "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if (OUT/"summary500.json").exists():
            raise SystemExit("Already complete")
        navigate()
    rows = list(measurements(OUT))
    recent = report(rows, OUT/"episodes.json", 400)
    save(OUT/"summary400.json", recent)
    all_rows = list(measurements(baseline.OUT))+list(measurements(PREVIOUS))+rows
    combined = report(all_rows, HERE/"cohort500.json", 500)
    save(OUT/"summary500.json", combined)
    with (HERE/"README.md").open("a") as f:
        for r in (recent,combined):
            t=r["all_timing"]
            f.write(f"\n完成 {r['completed']} 条，SR {r['successes']}/{r['scored']}、平均 SPL {r['mean_spl']}。平均等待 {t['means']['wait_s']:.2f} 秒/条，增幅 {t['wait_increase_pct']:.2f}%。\n")
    state("completed", completed=400, combined_completed=500)


if __name__ == "__main__":
    with (OUT/"queue.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            main()
        except Exception as exc:
            state("failed", error=f"{type(exc).__name__}: {exc}")
            raise
