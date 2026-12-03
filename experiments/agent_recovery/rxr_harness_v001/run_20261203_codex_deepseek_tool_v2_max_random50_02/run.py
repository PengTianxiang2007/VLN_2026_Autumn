"""Select 50 new RxR alarms and run the native Codex scheduler with Tool v2."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import random
import shutil
import signal
import subprocess
import sys
import time
import traceback


RECORD = Path(__file__).resolve().parent
PROJECT = RECORD.parents[3]
OUT = PROJECT / "outputs" / RECORD.relative_to(PROJECT / "experiments") if "experiments" in RECORD.parts else None
EXCLUDE = {"R032", "R383", "R393", "R109", "R311", "R165"}
SAMPLE_SEED = 20261202


def read(p):
    return json.loads(p.read_bytes())


def save(p, value):
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n")
    tmp.replace(p)


def utc():
    return datetime.now(timezone.utc).isoformat()


def prepare(ref):
    sys.path.insert(0, str(PROJECT / "scripts"))
    from evaluate import check_gpu
    check_gpu(1, 10000, False)
    history = ref / "outputs/recovery_ablation/rxr_online500"
    by_id = {}
    for scorefile in sorted(history.glob("run_20261202_astra_medium*/full/*/score.json")):
        score = read(scorefile)
        if "spl" not in score:
            continue
        eid = score["episode_id"]
        src = scorefile.parent / f"attempt_{score['attempt']:02d}"
        if eid in by_id and by_id[eid] != src:
            raise ValueError(f"Ambiguous historical source for {eid}")
        by_id[eid] = src
    pool = sorted((eid for eid, p in by_id.items() if p.parent.name not in EXCLUDE), key=int)
    assert len(by_id) == 126 and len(pool) == 120
    sample = random.Random(SAMPLE_SEED).sample(pool, 50)
    OUT.mkdir(parents=True, exist_ok=False)
    previous = PROJECT / "outputs/agent_recovery/rxr_harness_v001/run_20261202_codex_deepseek_tool_v2_highspl5_01"
    runtime = OUT / "source"
    for package in ("scripts", "core"):
        shutil.copytree(previous / "tool_v2_source" / package, runtime / package,
                        ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copyfile(Path(__file__).resolve(), runtime / "run.py")
    scheduler = ref / "scripts/run_rxr_paired_checkpoint_recovery.py"
    shutil.copyfile(scheduler, runtime / "scripts" / scheduler.name)
    cases = []
    for slot, eid in enumerate(sample):
        src = by_id[eid]
        plan = read(src / "plan.json")
        c = plan["task"]["case"]
        assert (plan["task"]["episode_id"], plan["seed"], plan["movement_budget"], plan["arm"]) == (eid, 100, 300, "full")
        assert c == src.parent.name and read(src / "checkpoings.json")["alarm"]["available_at"] == plan["handoff_frame"]
        d = OUT / "full" / c
        d.mkdir(parents=True)
        save(d / "plan.json", dict(plan, model="deepseek-flash", effort="max", cpu_pair=slot, gpu=1))
        for name in ("prompt.txt", "checkpoings.json"):
            shutil.copyfile(src / name, d / name)
        cases.append(dict(case=c, episode_id=eid, handoff_frame=plan["handoff_frame"],
                          scene=plan["task"]["scene"], original=dict(success=plan["task"]["baseline_success"],
                          spl=plan["task"]["baseline_spl"]), reference=str(src)))
    selection = dict(selection_seed=SAMPLE_SEED, eligible=126, excluded=sorted(EXCLUDE), pool=len(pool), cases=cases)
    save(RECORD / "selection.json", selection)
    version = read(previous / "tool_version.json")
    hashes = {str(p.relative_to(runtime)):hashlib.sha256(p.read_bytes()).hexdigest()
              for p in runtime.rglob("*.py")}
    assert hashes["scripts/vlnverse_robot_mcp.py"] == version["sha256"]["scripts/vlnverse_robot_mcp.py"]
    save(OUT / "manifest.json", dict(selection, arms=["full"], slots_per_arm=50, experiment=str(RECORD),
         model="deepseek-flash", effort="max", tools="Tool v2", gpu=1, seed=100, budget=300, code_sha256=hashes,
         git_head=subprocess.check_output(["git", "-C", str(PROJECT), "rev-parse", "HEAD"], text=True).strip(),
         created_utc=utc()))
    return runtime


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("launch", "supervise", "worker"))
    parser.add_argument("path", type=Path)
    args = parser.parse_args()
    path = args.path.resolve()
    if args.command == "launch":
        runtime = prepare(path)
        with (OUT / "supervisor.log").open("xb") as log:
            proc = subprocess.Popen([sys.executable, "-Bu", str(runtime / "run.py"), "supervise", str(OUT)],
                                    cwd=PROJECT, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                    start_new_session=True)
        print("Supervisor", proc.pid, "output", OUT, flush=True)
        return
    # In the worker, start timing before the Habitat and recovery imports.
    start, started = time.monotonic(), utc()
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from scripts import run_rxr_paired_checkpoint_recovery as batch
    if args.command == "worker":
        def terminate(sig, _frame):
            raise SystemExit(128 + sig)
        signal.signal(signal.SIGTERM, terminate)
        try:
            batch.pilot.run_worker(path, 1)
        except BaseException:
            save(path / "technical.json", dict(utc=utc(), error=traceback.format_exc()))
            raise
        finally:
            timing = dict(started_utc=started, ended_utc=utc(), worker_wall_s=time.monotonic()-start)
            if (path / "result.json").is_file():
                timing["recovery_s"] = ((path / "result.json").stat().st_mtime_ns
                                        - (path / "placement.json").stat().st_mtime_ns) / 1e9
            save(path / "timing.json", timing)
        return
    batch.schedule(path, worker_script=str(Path(__file__).resolve()))
    final = read(path / "status.json")["arms"]["full"]
    save(path / "summary.json", dict(started_utc=started, ended_utc=utc(), batch_wall_s=time.monotonic()-start,
         paired_current=final["current"], paired_original=final["original"], technical_skips=final["technical_skips"]))


if __name__ == "__main__":
    main()
