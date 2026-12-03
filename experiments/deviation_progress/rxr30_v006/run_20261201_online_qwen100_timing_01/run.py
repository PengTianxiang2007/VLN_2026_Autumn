"""Continue the original 50-case online timing run with 50 new episodes on the same GPU."""
from argparse import Namespace
from datetime import datetime, timezone
import fcntl
import os
from pathlib import Path
import subprocess

from ..run_20261201_online_qwen50_timing_01 import run as first

HERE = Path(__file__).resolve().parent
OUT = first.OUT.with_name(HERE.name)
read, save = first.read, first.write_json


def status(phase, **details):
    save(OUT / "status.json", dict(phase=phase, pid=os.getpid(), planned=100,
         batch_sizes=[50, 50], updated_at=datetime.now(timezone.utc).isoformat(), **details))


def run_second():
    dest = OUT / "online"
    if (dest / "summary.json").is_file():
        return
    pilot = read(OUT.parent / "run_20261201_online_qwen2_01/plan.json")
    os.environ.setdefault("STREAMVLN_VENV", str(Path(pilot["command"][0]).parent.parent))
    first.check_gpu(1, 22000)
    dest.mkdir(exist_ok=True)
    args = Namespace(backbone="streamvln", benchmark="rxr", gpu=1, sim_gpu=None, mode="physical",
                     resume=None, episodes=0, output=str(dest))
    cmd, env, cwd, _ = first.build_command(args)
    cmd[cmd.index("streamvln/streamvln_eval_rxr.py")] = str(first.OUT / "source/streamvln_eval_rxr.py")
    cmd.extend(["--capture_manifest", str(OUT / "episodes.json"), "--paired_timing_seed", "100",
                "--qwen_supervision", str(first.OUT / "config.json")])
    env["PYTHONPATH"] = str(first.OUT / "source/runtime") + os.pathsep + env["PYTHONPATH"]
    with (dest / "run.log").open("a") as log:
        proc = subprocess.Popen(cmd, cwd=cwd, env=env, stdout=log, stderr=subprocess.STDOUT,
                                stdin=subprocess.DEVNULL)
        status("online_second50", first_completed=50, worker_pid=proc.pid, command=cmd)
        if proc.wait():
            raise RuntimeError(f"Second batch stopped; see {dest/'run.log'}")


def finish(old, new):
    cases = old["episodes"] + new["episodes"]
    expected = {r["episode_id"] for r in read(OUT/"cohort100.json")["episodes"]}
    if len(cases) != 100 or {r["episode_id"] for r in cases} != expected or len(expected) != 100:
        raise ValueError("Expected one timing result for every episode in cohort100.json")
    means = {k:sum(row[k] for row in cases)/len(cases)
             for k in ("total_s", "action_wait_s", "terminal_wait_s", "wait_s")}
    wait, total = means["wait_s"], means["total_s"]
    scored = old["scored"] + new["scored"]
    spl_sum = sum(s["scored"] * s["mean_spl"] for s in (old,new) if s["scored"])
    result = dict(completed=len(cases), means=means, wait_increase_pct=100*wait/(total-wait),
                  wait_share_pct=100*wait/total, scored=scored, successes=old["successes"]+new["successes"],
                  mean_spl=spl_sum/scored if scored else None)
    from .success_no_alarm import summarize
    group = summarize([first.OUT, OUT])
    save(OUT / "wait_summary.json", dict(result, episodes=cases, successful_no_alarm=group))
    status("completed", **result)
    with (HERE / "README.md").open("a") as f:
        f.write(f"\n完成 100/100。每条总时长 {total:.2f} 秒，行进等待 {means['action_wait_s']:.2f} 秒、终点等待 {means['terminal_wait_s']:.2f} 秒，合计等待 {wait:.2f} 秒。等待增加耗时 {result['wait_increase_pct']:.2f}%，占总时长 {result['wait_share_pct']:.2f}%。\n")


def main():
    # The first coordinator holds this same GPU lock until its final summary has been written.
    status("queued_after_first50", predecessor=str(first.OUT))
    with open("/tmp/vln_2026_gpu_1.lock", "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if read(first.OUT / "status.json").get("phase") != "completed":
            raise RuntimeError("First batch released GPU 1 without completing; see its status.json")
        old = read(first.OUT / "wait_summary.json")
        ids = [r["episode_id"] for r in read(OUT / "episodes.json")["episodes"]]
        if len(ids) != len(set(ids)) or len(ids) != 50 or set(ids) & {r["episode_id"] for r in old["episodes"]}:
            raise ValueError("Additional manifest must contain 50 distinct new episodes")
        run_second()
        new = first.aggregate(ids, output=OUT)
        save(OUT / "additional50_summary.json", new)
        finish(old, new)


if __name__ == "__main__":
    with (OUT / "queue.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if (OUT / "wait_summary.json").exists():
            raise SystemExit("Already completed")
        try:
            main()
        except Exception as exc:
            status("failed", error=f"{type(exc).__name__}: {exc}")
            raise
