"""Score the outstanding episodes from the frozen 15-case handback cohort."""
import argparse
import getpass
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from statistics import mean
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT)]
import run_rxr_recovery_harness as harness
from core.paths import model_environment, model_python, model_root
from evaluate import check_gpu

BASE = ROOT / "outputs" / HERE.parent.relative_to(ROOT / "experiments")
OUT = BASE / HERE.name
FROZEN = BASE / "run_20261203_sol_xhigh_parallel15_01"
PILOT = BASE / "run_20261203_sol_handoff_r500_02"
CONFIG = Path("/mnt/nas/gezuhao/PengTianxiang/.codex/worktrees/3112/VLN_2026_Autumn/outputs/deviation_progress/rxr30_v006/run_20261201_online_qwen50_timing_01/config.json")
read, save = harness.read, harness.save


def admit():
    resident = read(PILOT / "resident.json")
    pid = resident["pid"]
    cmdline = Path(f"/proc/{pid}/cmdline").read_bytes().split(b"\0")
    if str(PILOT).encode() not in cmdline or b"--keep-streamvln" not in cmdline:
        raise RuntimeError("Retained worker identity changed")
    info = check_gpu(1, 22000, allow_shared=True)
    if {int(row.split(",")[-1]) for row in info["existing_processes"]} != {pid}:
        raise RuntimeError("GPU 1 occupancy changed")


def verify(score, case, rows):
    row = rows[case]
    if (score["case"], score["episode_id"], score["seed"], score["original"]) != (
            case, row["episode_id"], 100, row["baseline"]):
        raise ValueError(f"Unmatched official score for {case}")


def metrics(rows):
    return dict(successes=int(sum(row["success"] for row in rows)), scored=len(rows),
                sr=mean(row["success"] for row in rows), mean_spl=mean(row["spl"] for row in rows))


def run():
    import torch
    from core.rxr_handoff import load_policy
    key = sys.stdin.readline().strip()
    if not key:
        raise ValueError("Missing recovery endpoint credential")
    cases = read(FROZEN / "manifest.json")["cases"]
    assert len(cases) == len({row["episode_id"] for row in cases.values()}) == 15
    results = {"R500": read(PILOT / "result.json")}
    verify(results["R500"], "R500", cases)
    pending = [c for c in cases if c not in results]
    skipped = {}

    def status(phase, active=None):
        rows = list(results.values())
        report = dict(phase=phase, pid=os.getpid(), active=active, pending=list(pending),
                      technical_skips=skipped, current=metrics(rows),
                      original=metrics([r["original"] for r in rows]), results=results)
        save(OUT / "status.json", report)
        if phase == "completed":
            save(OUT / "summary.json", report)
            save(HERE / "summary.json", report)
            with (HERE / "README.md").open("a") as log:
                for label, group in (("移交版", report["current"]), ("配对原版", report["original"])):
                    log.write(f'\n{label} SR {group["successes"]}/{group["scored"]}（{group["sr"]:.2%}），平均 SPL {group["mean_spl"]:.4f}。\n')
                log.write(f"\n技术跳过 {len(skipped)} 条。[最终汇总](summary.json)。\n")

    status("loading")
    admit()
    # Cap this worker's allocator below the verified free memory, leaving space for Habitat.
    torch.cuda.set_per_process_memory_fraction(0.46, 0)
    policy = load_policy(0, 100)
    args = SimpleNamespace(handoff_supervision=CONFIG, keep_streamvln=False,
                           resume_first_handoff=None, resident_policy=policy,
                           gpu=1, model="gpt-6.2-sol", effort="xhigh",
                           responses_endpoint="https://cf.api.fan/v1/responses")
    while pending:
        case = pending.pop(0)
        args.case = FROZEN / "inputs" / case
        for name, digest in cases[case]["sha256"].items():
            if hashlib.sha256((args.case / name).read_bytes()).hexdigest() != digest:
                raise ValueError(f"Frozen input changed: {case}/{name}")
        for attempt in (1, 2):
            args.output = OUT / case / f"attempt_{attempt:02d}"
            args.output.mkdir(parents=True)
            status("running", dict(case=case, attempt=attempt))
            try:
                harness.run(args, key)
                score = read(args.output / "result.json")
                verify(score, case, cases)
                score["attempt"] = attempt
                score["recovery_s"] = ((args.output / "result.json").stat().st_mtime_ns -
                                       (args.output / "placement.json").stat().st_mtime_ns) / 1e9
                results[case] = score
                break
            except Exception as err:
                error = dict(type=type(err).__name__, message=str(err).replace(key, "[redacted]"))
                save(args.output / "error.json", error)
                if attempt == 2:
                    skipped[case] = error
            finally:
                policy.model.reset_for_env(0)
                torch.cuda.empty_cache()
    status("completed")


def submit():
    admit()
    key = getpass.getpass("Recovery endpoint API key: ")
    OUT.mkdir()
    shutil.copyfile(__file__, OUT / "queue.py.snapshot")
    save(OUT / "manifest.json", dict(selection=str(FROZEN / "manifest.json"), pilot=str(PILOT),
         git=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT,text=True).strip(),
         seed=100, budget=300, intervention_limit=3, config=str(CONFIG), gpu=1))
    env = model_environment("streamvln", 1)
    env["CUDA_DEVICE_ORDER"] = "PCI_BUS_ID"
    with (OUT / "worker.log").open("xb") as log:
        worker = subprocess.Popen([str(model_python("streamvln")), "-Bu", __file__, "--worker"],
                                  cwd=model_root("streamvln"), env=env, stdin=subprocess.PIPE,
                                  stdout=log, stderr=log, start_new_session=True)
    worker.stdin.write((key+"\n").encode())
    worker.stdin.close()
    print("Worker PID", worker.pid)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--worker", action="store_true")
    if parser.parse_args().worker:
        try:
            run()
        except Exception as e:
            save(OUT / "failure.json", dict(error=type(e).__name__, message=str(e)))
            raise
    else:
        submit()
