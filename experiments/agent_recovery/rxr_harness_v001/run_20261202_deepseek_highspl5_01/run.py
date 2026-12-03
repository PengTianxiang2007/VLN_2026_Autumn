"""Run the five frozen high-SPL cases concurrently using the existing single-episode harness."""
import argparse
import getpass
import json
import os
from pathlib import Path
import subprocess
import sys
from contextlib import ExitStack

RECORD = Path(__file__).resolve().parent
PROJECT = RECORD.parents[3]
sys.path.insert(0, str(PROJECT / "scripts"))
from evaluate import check_gpu
from core.paths import model_environment, model_python, model_root


BATCH = "run_20261202_astra_medium"
CASES = {"R383": "50_01", "R393": "50_01", "R109": "50_01",
         "R311": "_remaining64_30_01", "R165": "50_01"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--gpu", type=int, required=True)
    args = parser.parse_args()
    out = args.output.resolve()
    selected = {}
    for case, batch in CASES.items():
        src = args.reference.resolve() / (BATCH + batch) / "full" / case
        score = json.loads((src / "score.json").read_bytes())
        attempt = src / f"attempt_{score['attempt']:02d}"
        plan = json.loads((attempt / "plan.json").read_bytes())
        if not (score["success"] == score["spl"] == 1 and score["moves"] > 0
                and plan["seed"] == 100 and plan["task"]["episode_id"] == score["episode_id"]):
            raise ValueError(f"Historical score or plan mismatch: {case}")
        selected[case] = dict(reference=str(attempt), episode_id=score["episode_id"],
                              handoff=plan["handoff_frame"], codex=score)
    key = os.environ.pop("DEEPSEEK_API_KEY", "") or getpass.getpass("DeepSeek API key: ")
    if not key:
        raise ValueError("Empty API key")
    check_gpu(args.gpu, 10000, False)
    env = model_environment("streamvln")
    env.pop("CUDA_VISIBLE_DEVICES", None)
    env.update(CUDA_DEVICE_ORDER="PCI_BUS_ID", DEEPSEEK_API_KEY=key)
    out.mkdir(parents=True, exist_ok=False)
    (out / "selection.json").write_text(json.dumps(selected, indent=2) + "\n")
    workers = {}
    with ExitStack() as logs:
        try:
            for case, row in selected.items():
                log = logs.enter_context((out / (case + ".log")).open("xb"))
                cmd = [str(model_python("streamvln")), "-Bu", str(PROJECT / "scripts/run_rxr_recovery_harness.py"),
                       "--worker", "--case", row["reference"], "--output", str(out / case),
                       "--gpu", str(args.gpu), "--model", "deepseek-flash"]
                workers[case] = subprocess.Popen(cmd, env=env, cwd=model_root("streamvln"),
                                                 stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT)
            pids = {c: p.pid for c, p in workers.items()}
            (out / "workers.json").write_text(json.dumps(pids, indent=2) + "\n")
            print("Started", pids, flush=True)
            codes = {c: p.wait() for c, p in workers.items()}
        finally:
            for p in workers.values():
                if p.poll() is None:
                    p.terminate()
            for p in workers.values():
                p.wait()
    print("Worker exit codes", codes, flush=True)
    return int(any(codes.values()))


if __name__ == "__main__":
    sys.exit(main())
