"""Replay the same five DeepSeek episodes through the existing RxR Codex controller."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from contextlib import ExitStack
from statistics import mean

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[3]
PREVIOUS = PROJECT / "outputs" / "agent_recovery/rxr_harness_v001/run_20261202_deepseek_highspl5_01"


def read(p):
    return json.loads(p.read_bytes())


def save(p, data):
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n")
    tmp.replace(p)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rxr-root", type=Path, required=True)
    parser.add_argument("--gpu", type=int, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--case-worker", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    ref = args.rxr_root.resolve()
    if args.case_worker:
        sys.path.insert(0, str(ref))
        from scripts.run_rxr_checkpoint_recovery import run_worker
        run_worker(args.case_worker, args.gpu)
        return

    sys.path.insert(0, str(PROJECT / "scripts"))
    from evaluate import check_gpu
    from core.paths import model_environment, model_python, model_root
    check_gpu(args.gpu, 10000, False)
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    selected = read(PREVIOUS / "selection.json")
    snapshot = out / "source"
    snapshot.mkdir()
    hashes = {}
    for src in [Path(__file__), *[ref / "scripts" / name for name in (
            "run_rxr_recovery.py", "run_rxr_checkpoint_recovery.py", "run_rxr30_ablation.py",
            "vlnverse_robot_mcp.py")], model_root("streamvln") / "config/vln_rxr.yaml"]:
        shutil.copyfile(src, snapshot / src.name)
        hashes[src.name] = hashlib.sha256(src.read_bytes()).hexdigest()
    save(out / "manifest.json", dict(source_sha256=hashes, previous=str(PREVIOUS), selection=selected,
         model="deepseek-flash", controller="codex exec --no-daemon", seed=100,
         codex_home="/mnt/nas/gezuhao/PengTianxiang/codex-deepseek/home", gpu=args.gpu,
         git={str(p): subprocess.check_output(["git", "-C", str(p), "rev-parse", "HEAD"], text=True).strip()
              for p in (PROJECT, ref)}, utc=datetime.now(timezone.utc).isoformat()))
    env = model_environment("streamvln")
    env.pop("CUDA_VISIBLE_DEVICES", None)
    env["CUDA_DEVICE_ORDER"] = "PCI_BUS_ID"
    workers = {}
    with ExitStack() as logs:
        try:
            for slot, (case, row) in enumerate(selected.items()):
                src = Path(row["reference"])
                dest = out / case
                dest.mkdir()
                plan = read(src / "plan.json")
                if (plan["task"]["episode_id"], plan["seed"], plan["movement_budget"],
                    plan["handoff_frame"]) != (row["episode_id"], 100, 300, row["handoff"]):
                    raise ValueError(f"Input episode mismatch for {case}")
                save(dest / "plan.json", dict(plan, model="deepseek-flash", effort="medium", cpu_pair=slot, gpu=args.gpu))
                for name in ("prompt.txt", "checkpoings.json"):
                    shutil.copyfile(src / name, dest / name)
                log = logs.enter_context((dest / "worker.log").open("xb"))
                cmd = [str(model_python("streamvln")), "-Bu", __file__, "--rxr-root", str(ref),
                       "--output", str(out), "--gpu", str(args.gpu), "--case-worker", str(dest)]
                workers[case] = subprocess.Popen(cmd, cwd=model_root("streamvln"), env=env,
                                                 stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT)
            pids = {k: p.pid for k, p in workers.items()}
            save(out / "workers.json", pids)
            print("Habitat workers", pids, flush=True)
            codes = {k: p.wait() for k, p in workers.items()}
        finally:
            for p in workers.values():
                if p.poll() is None:
                    p.terminate()
            for p in workers.values():
                p.wait()
    scores = {}
    for case, code in codes.items():
        if code == 0:
            s = read(out / case / "result.json")
            direct = read(PREVIOUS / case / "result.json")
            if not (s["episode_id"] == direct["episode_id"] == selected[case]["episode_id"]
                    and direct["seed"] == 100 and s["original"] == direct["original"]):
                raise ValueError(f"Unpaired result for {case}")
            scores[case] = dict(codex_deepseek=s, direct_deepseek=direct, baseline=s["original"],
                                codex_astra=selected[case]["codex"])
    paired = {}
    if scores:
        for name in next(iter(scores.values())):
            paired[name] = dict(successes=sum(int(r[name]["success"]) for r in scores.values()),
                                scored=len(scores), mean_spl=mean(r[name]["spl"] for r in scores.values()))
    save(out / "summary.json", dict(episodes=scores, paired=paired, exit_codes=codes, seed=100))
    print("worker exits", codes, "paired", paired, flush=True)
    return int(any(codes.values()))


if __name__ == "__main__":
    sys.exit(main())
