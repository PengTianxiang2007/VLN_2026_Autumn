"""Run five paired RSI rounds against the two existing Qwen services."""
import argparse
import fcntl
import os
import shutil
import subprocess
import sys
import time

from prepare import BASE, COHORT, HERE, OUT, ROOT, ROUNDS, digest, read, save

DEPS = BASE / "envs/runtime/rxr-rsi-deps"
sys.path[:0] = [str(DEPS), str(ROOT / "scripts"), str(ROOT)]
from core.paths import model_environment, model_root
from rounds import evolve, initial_bank, now, report


def launch_worker(lane, gpu, generation):
    uuid = subprocess.check_output(["nvidia-smi", "-i", str(gpu), "--query-gpu=uuid",
                                    "--format=csv,noheader"], text=True).strip()
    env = model_environment("streamvln", gpu)
    env.update(CUDA_VISIBLE_DEVICES=uuid, CUDA_DEVICE_ORDER="PCI_BUS_ID",
               PYTHONPATH=os.pathsep.join([str(DEPS), str(ROOT / "scripts"), env["PYTHONPATH"]]))
    with (OUT / f"navigation_gpu{gpu}.log").open("ab") as log:
        cmd = [str(BASE / "envs/streamvln/bin/python"), "-Bu", str(HERE / "run.py"),
               "worker", "--lane", str(lane), "--gpus", str(gpu)]
        return subprocess.Popen(cmd, cwd=model_root("streamvln"), env=env, stdin=subprocess.DEVNULL,
                                stdout=log, stderr=log, start_new_session=True)


def supervise(gpus):
    cases = read(HERE / "selection.json")["cases"]
    if len({r["episode_id"] for r in cases}) != COHORT or len(set(gpus)) != 2:
        raise ValueError("Expected four cases and two distinct navigation GPUs")
    with (OUT / "queue.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if (OUT / "status.json").exists() and read(OUT / "status.json")["phase"] == "completed":
            return
        paths = list(sorted(HERE.glob("*.py"))) + [HERE / "selection.json", ROOT / "core/rxr_handoff.py",
                ROOT / "core/recovery_harness.py", ROOT / "scripts/run_rxr_recovery_harness.py",
                ROOT / "backbone/streamvln/streamvln/streamvln_eval_rxr.py"]
        protocol = dict(cases=[r["case"] for r in cases], rounds=ROUNDS, seed=100, budget=300, max_interventions=3,
                        model="gpt-6.2-sol", effort="low", nav_gpus=gpus,
                        supervision=[read(OUT / f"supervision_{i}/config.json") for i in range(2)],
                        git=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),
                        sha256={str(p.relative_to(ROOT)):digest(p) for p in paths})
        manifest = OUT / "protocol.json"
        if manifest.is_file() and read(manifest) != protocol:
            raise RuntimeError("Protocol differs from the registered run")
        if not manifest.exists():
            for p in paths:
                dst = OUT / "source" / p.relative_to(ROOT)
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(p,dst)
            save(manifest,protocol)
        initial_bank()
        workers = {}
        tries = [0, 0]
        try:
            for lane,gpu in enumerate(gpus):
                workers[lane] = launch_worker(lane,gpu,1)
            for number in range(1, ROUNDS + 1):
                rd = OUT / f"round_{number}"
                rd.mkdir(exist_ok=True)
                while True:
                    active = {}
                    for lane,gpu in enumerate(gpus):
                        rc = workers[lane].poll()
                        if rc is not None and rc != 0:
                            if tries[lane] >= 2:
                                raise RuntimeError(f"GPU {gpu} worker exited with {rc}; see navigation log")
                            tries[lane] += 1
                            workers[lane] = launch_worker(lane,gpu,tries[lane]+1)
                        lp = OUT / f"lane_{gpu}.json"
                        if lp.is_file():
                            active[str(gpu)] = read(lp)
                    status = report(rd,cases,"running",active)
                    if status["current"]["scored"] == COHORT:
                        break
                    if all(p.poll() == 0 for p in workers.values()):
                        raise RuntimeError("Navigation workers exited before completing all scores")
                    time.sleep(5)
                if number < ROUNDS:
                    report(rd,cases,"improving")
                    for attempt in range(3):
                        try:
                            evolve(number,rd,cases)
                            break
                        except RuntimeError:
                            if attempt == 2:
                                raise
                            time.sleep(15)
            report(rd,cases,"completed")
        except BaseException as exc:
            previous = read(OUT / "status.json") if (OUT / "status.json").is_file() else {}
            save(OUT / "status.json",dict(previous, phase="interrupted",error=str(exc),updated=now()))
            for proc in workers.values():
                if proc.poll() is None:
                    proc.terminate()
            raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action",choices=("supervise","worker"))
    parser.add_argument("--lane",type=int,choices=(0,1))
    parser.add_argument("--gpus",nargs="+",type=int,required=True)
    args = parser.parse_args()
    if args.action == "supervise":
        supervise(args.gpus)
    else:
        from rounds import evaluate_batch
        evaluate_batch(args.gpus[0], OUT / f"supervision_{args.lane}/config.json", args.lane)
