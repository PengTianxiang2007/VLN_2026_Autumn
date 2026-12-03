"""Time five parallel max-effort workers replaying the previous Tool v2 run."""
import argparse
from contextlib import ExitStack
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
from statistics import mean
import subprocess
import sys
import time


HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[3]
PREVIOUS = PROJECT / "outputs/agent_recovery/rxr_harness_v001/run_20261202_codex_deepseek_tool_v2_highspl5_01"
RUNTIME = PREVIOUS / "tool_v2_source"


def read(path):
    return json.loads(path.read_bytes())


def save(path, value):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n")
    tmp.replace(path)


def utc():
    return datetime.now(timezone.utc).isoformat()


def recovery_seconds(folder):
    return (folder.joinpath("result.json").stat().st_mtime_ns
            - folder.joinpath("placement.json").stat().st_mtime_ns) / 1e9


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--gpu", type=int, required=True)
    parser.add_argument("--retry-case", help="Retry one technically interrupted case in a fresh output directory.")
    parser.add_argument("--worker", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        sys.path.insert(0, str(RUNTIME))
        from scripts.run_rxr_checkpoint_recovery import run_worker
        run_worker(args.worker, args.gpu)
        return

    sys.path.insert(0, str(PROJECT / "scripts"))
    from evaluate import check_gpu
    from core.paths import model_environment, model_python, model_root
    check_gpu(args.gpu, 10000, False)
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    version = read(PREVIOUS / "tool_version.json")
    cases = list(read(PREVIOUS / "cases/workers.json"))
    assert len(cases) == 5 and version["gpu"] == args.gpu
    if args.retry_case:
        if args.retry_case not in cases:
            parser.error("Unknown case in the frozen five-episode group")
        cases = [args.retry_case]
    for case in cases:
        src, dest = PREVIOUS / "cases" / case, out / case
        dest.mkdir()
        old = read(src / "plan.json")
        assert old["effort"] == "medium" and old["model"] == "deepseek-flash"
        save(dest / "plan.json", dict(old, effort="max"))
        for name in ("prompt.txt", "checkpoings.json"):
            shutil.copyfile(src / name, dest / name)
    shutil.copyfile(__file__, out / "run.py.snapshot")
    save(out / "manifest.json", dict(reference=str(PREVIOUS), runtime=str(RUNTIME),
         tool_version=version["tool_version"], source_sha256=version["sha256"],
         launcher_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
         git=subprocess.check_output(["git", "-C", str(PROJECT), "rev-parse", "HEAD"], text=True).strip(),
         seed=100, gpu=args.gpu, effort="max", model="deepseek-flash", cases=list(cases)))

    env = model_environment("streamvln")
    env.pop("CUDA_VISIBLE_DEVICES", None)
    env["CUDA_DEVICE_ORDER"] = "PCI_BUS_ID"
    workers, starts, timing, ends = {}, {}, {}, {}
    with ExitStack() as logs:
        try:
            for c in cases:
                d = out / c
                log = logs.enter_context((d / "worker.log").open("xb"))
                cmd = [str(model_python("streamvln")), "-Bu", __file__,
                       "--worker", str(d), "--gpu", str(args.gpu), "--output", str(out)]
                timing[c] = dict(started_utc=utc())
                starts[c] = time.monotonic()
                workers[c] = subprocess.Popen(cmd, env=env, cwd=model_root("streamvln"),
                                              stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT)
            save(out / "workers.json", {c:p.pid for c,p in workers.items()})
            print("Started", {c:p.pid for c,p in workers.items()}, flush=True)
            while len(ends) < len(workers):
                for c,proc in workers.items():
                    if c in ends:
                        continue
                    scored = (out / c / "result.json").is_file()
                    if not scored and proc.poll() is None:
                        continue
                    ends[c] = time.monotonic()
                    timing[c].update(ended_utc=utc(), wall_s=ends[c] - starts[c], scored=scored)
                    if scored:
                        timing[c].update(recovery_s=recovery_seconds(out / c),
                                         previous_recovery_s=recovery_seconds(PREVIOUS / "cases" / c))
                    save(out / c / "timing.json", timing[c])
                    print(c, timing[c], flush=True)
                if len(ends) < len(workers):
                    time.sleep(0.25)
            codes = {c:p.wait() for c,p in workers.items()}
        finally:
            for p in workers.values():
                if p.poll() is None:
                    p.terminate()
            for p in workers.values():
                p.wait()
    comparison = {}
    for c in cases:
        if not timing[c]["scored"]:
            continue
        current = read(out / c / "result.json")
        previous = read(PREVIOUS / "cases" / c / "result.json")
        assert current["episode_id"] == previous["episode_id"] and current["original"] == previous["original"]
        comparison[c] = dict(current=current, previous=previous, baseline=current["original"])
    paired = {key:dict(scored=len(comparison), successes=sum(int(r[key]["success"]) for r in comparison.values()),
                       mean_spl=mean(r[key]["spl"] for r in comparison.values()))
              for key in ("current","previous","baseline")} if comparison else {}
    save(out / "summary.json", dict(timing=timing, batch_wall_s=max(ends.values()) - min(starts.values()),
         paired=paired, cases=comparison, exit_codes=codes))
    return int(any(codes.values()))


if __name__ == "__main__":
    sys.exit(main())
