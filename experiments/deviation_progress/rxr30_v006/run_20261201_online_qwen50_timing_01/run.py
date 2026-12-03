"""Measure observed waiting overhead in online StreamVLN navigation."""
from argparse import Namespace
from datetime import datetime, timezone
import fcntl
import json
import math
import os
from pathlib import Path
import select
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OUT = ROOT / "outputs" / HERE.relative_to(ROOT / "experiments")
sys.path.insert(0, str(ROOT / "scripts"))
from evaluate import build_command, check_gpu
from run_rxr_rgb_subset import write_json


def read(path):
    return json.loads(path.read_bytes())


def state(phase, **fields):
    write_json(OUT / "status.json", dict(phase=phase, pid=os.getpid(), planned=50,
               updated_at=datetime.now(timezone.utc).isoformat(), **fields))


def aggregate(episodes, output=OUT):
    dest = output / "online"
    rows = [json.loads(line) for line in (dest/"result.json").read_text().splitlines()]
    if len(rows) != len(episodes) or {str(r["episode_id"]) for r in rows} != set(episodes):
        raise ValueError("Incomplete or duplicate online episode IDs")
    cases = []
    for row in rows:
        review = read(dest / row["capture"] / "qwen_supervision/result.json")
        action, terminal = review["action_wait_s"], review["terminal_wait_s"]
        wall = row["navigation_wall_s"]
        if not (0 <= action + terminal < wall and review["max_lead_frames"] <= 12):
            raise ValueError(f"Invalid timing or lead for {row['episode_id']}")
        cases.append(dict(episode_id=str(row["episode_id"]), total_s=wall, action_wait_s=action,
                          terminal_wait_s=terminal, wait_s=action+terminal))
    n = len(cases)
    means = {k:sum(r[k] for r in cases)/n for k in ("total_s","action_wait_s","terminal_wait_s","wait_s")}
    total, wait = means["total_s"], means["wait_s"]
    scored = [r for r in rows if all(math.isfinite(r[k]) for k in ("success","spl","ne","os","ndtw"))]
    return dict(completed=n, means=means, wait_increase_pct=100*wait/(total-wait),
                wait_share_pct=100*wait/total, episodes=cases, scored=len(scored),
                successes=sum(int(r["success"]) for r in scored),
                mean_spl=sum(r["spl"] for r in scored)/len(scored) if scored else None)


def run():
    dest = OUT / "online"
    manifest = OUT / "episodes.json"
    episodes = [str(t["episode_id"]) for t in read(manifest)["episodes"]]
    if len(set(episodes)) != len(episodes) or len(episodes) != 50:
        raise ValueError("Expected 50 distinct episodes")
    if not (dest/"summary.json").is_file():
        if len(sys.argv) == 3 and sys.argv[1] == "--adopt-worker":
            pid = int(sys.argv[2])
            fd = os.pidfd_open(pid)
            try:
                argv = Path("/proc",str(pid),"cmdline").read_bytes().split(bytes([0]))
                if os.fsencode(dest) not in argv or b"torch.distributed.run" not in argv:
                    raise ValueError("Worker does not match this online run")
                state("online", worker_pid=pid, original_arm="cancelled")
                poll = select.poll()
                poll.register(fd, select.POLLIN)
                poll.poll()
            finally:
                os.close(fd)
            if not (dest/"summary.json").is_file():
                raise RuntimeError("Existing online worker exited before completion")
        else:
            pilot = read(OUT.parent/"run_20261201_online_qwen2_01"/"plan.json")
            os.environ.setdefault("STREAMVLN_VENV",str(Path(pilot["command"][0]).parent.parent))
            check_gpu(1,22000)
            dest.mkdir(exist_ok=True)
            args = Namespace(backbone="streamvln",benchmark="rxr",gpu=1,sim_gpu=None,mode="physical",
                             resume=None,episodes=0,output=str(dest))
            cmd, env, cwd, _ = build_command(args)
            cmd[cmd.index("streamvln/streamvln_eval_rxr.py")] = str(OUT/"source/streamvln_eval_rxr.py")
            cmd.extend(["--capture_manifest",str(manifest),"--paired_timing_seed","100","--qwen_supervision",str(OUT/"config.json")])
            env["PYTHONPATH"] = str(OUT/"source/runtime") + os.pathsep + env["PYTHONPATH"]
            with (dest/"run.log").open("a") as log:
                proc = subprocess.Popen(cmd,env=env,cwd=cwd,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT)
                state("online",worker_pid=proc.pid,original_arm="cancelled")
                if proc.wait():
                    raise RuntimeError("Online worker failed; see online/run.log")
    summary = aggregate(episodes)
    write_json(OUT/"wait_summary.json",summary)
    a=summary["means"]
    with (HERE/"README.md").open("a") as doc:
        doc.write(f"\n完成 {summary['completed']}/50。每条总耗时 {a['total_s']:.2f} 秒，合计等待 {a['wait_s']:.2f} 秒，等待使耗时增加 {summary['wait_increase_pct']:.2f}%，占总时间 {summary['wait_share_pct']:.2f}%。\n")
    state("completed", completed=summary["completed"], means=a, wait_increase_pct=summary["wait_increase_pct"], original_arm="cancelled")


if __name__ == "__main__":
    with open("/tmp/vln_2026_gpu_1.lock","a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX | fcntl.LOCK_NB)
        if read(OUT/"status.json").get("phase") == "completed":
            raise SystemExit("Already completed")
        try:
            run()
        except Exception as exc:
            state("failed",error=f"{type(exc).__name__}: {exc}")
            raise
