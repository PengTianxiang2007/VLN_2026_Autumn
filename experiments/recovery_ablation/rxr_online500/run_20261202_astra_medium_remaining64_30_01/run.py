"""Resume only the unscored RxR online alarms using the previous run's frozen worker."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
PARENT = ROOT / "outputs" / HERE.parent.relative_to(ROOT / "experiments")
FIRST = PARENT / "run_20261202_astra_medium50_01"
PREVIOUS = PARENT / "run_20261202_astra_medium_remaining76_01"
OUT = PARENT / HERE.name
DRIVER = PREVIOUS / "source/scripts/run_rxr_paired_checkpoint_recovery.py"


def read(path):
    return json.loads(path.read_bytes())


def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def launch():
    previous = read(PREVIOUS / "manifest.json")
    scored = set()
    for run in (FIRST, PREVIOUS):
        for path in run.glob("full/*/score.json"):
            episode = str(read(path)["episode_id"])
            if episode in scored:
                raise ValueError(f"Duplicate score for episode {episode}")
            scored.add(episode)
        for path in run.glob("full/*/attempt_*/result.json"):
            if not (path.parent.parent / "score.json").is_file():
                raise RuntimeError(f"Uncollected result at {path}")
    cases = [row for row in previous["cases"] if str(row["episode_id"]) not in scored]
    if len(scored) != 62 or len(cases) != len({str(row["episode_id"]) for row in cases}) or len(cases) != 64:
        raise RuntimeError("The frozen 62 scored / 64 pending split has changed")
    if hashlib.sha256(DRIVER.read_bytes()).hexdigest() != previous["code_sha256"]["scripts/run_rxr_paired_checkpoint_recovery.py"]:
        raise RuntimeError("Frozen worker checksum mismatch")
    OUT.mkdir(exist_ok=False)
    for row in cases:
        source = PREVIOUS / "full" / row["case"]
        dest = OUT / "full" / row["case"]
        dest.mkdir(parents=True)
        for filename in ("plan.json", "checkpoings.json", "prompt.txt"):
            shutil.copyfile(source / filename, dest / filename)
    save(HERE / "selection.json", {"excluded_scored": len(scored), "cases": cases})
    manifest = {k: previous[k] for k in ("arms", "gpu", "budget", "seed", "model", "effort", "source_run", "source_summary_sha256", "proxy", "code_sha256", "git_head")}
    manifest.update(cases=cases, slots_per_arm=30, experiment=str(HERE), resume_from=str(PREVIOUS),
                    frozen_source=str(PREVIOUS / "source"), excluded_scored=len(scored),
                    launch_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    save(OUT / "manifest.json", manifest)
    with (OUT / "supervisor.log").open("xb") as log:
        proc = subprocess.Popen([sys.executable, "-Bu", str(DRIVER), "supervise", str(OUT)],
                                cwd=ROOT, stdin=subprocess.DEVNULL, stdout=log,
                                stderr=subprocess.STDOUT, start_new_session=True)
    print(f"Supervisor {proc.pid}, 30 slots, {len(cases)} cases, {OUT}", flush=True)


if __name__ == "__main__":
    launch()
