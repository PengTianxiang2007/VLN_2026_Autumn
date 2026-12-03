"""Review a frozen snapshot of completed RGB300 trajectories with the 180-case protocol."""
import json
import os
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from time import perf_counter

from ..run_20261201_remaining180_action_rules_gpu0_01 import run as historical

nodes, review = historical.nodes, historical.review
read, save = historical.read, historical.save
ROOT = historical.ROOT
HERE = Path(__file__).resolve().parent
OUT = ROOT / "outputs" / HERE.relative_to(ROOT / "experiments")


def state(phase, **fields):
    temp = OUT / "status.tmp"
    save(temp, dict(phase=phase, pid=os.getpid(), updated_at=datetime.now(timezone.utc).isoformat(), **fields))
    temp.replace(OUT / "status.json")


def evaluate(task, cfg, node_prompts, prompt):
    case = task["case"]
    folder = OUT / "no_rules" / case
    folder.mkdir()
    try:
        result = nodes.run_case(case, task["episode_id"], Path(task["capture"]), cfg,
                                node_prompts, output_root=OUT / "nodes")
        terminal = task["terminal"]
        if result["frames"] != terminal + 1:
            raise ValueError("Recorded terminal differs from the frozen manifest")
        scheduled = dict(task, nodes=sorted((set(result["retained"]) | {terminal}) - {0}))
        save(OUT / "nodes" / case / "scheduled.json", scheduled)
        verdict = review.run_case(scheduled, cfg, prompt, folder)
        if verdict["deviated"]:
            alarm = json.loads((folder / "calls.jsonl").read_text().splitlines()[-1])
            verdict.update(alarm_A=alarm["A"], alarm_B=alarm["B"])
    except (OSError, ValueError, AssertionError) as exc:
        verdict = dict(status="technical_skip", error=f"{type(exc).__name__}: {exc}")
    verdict.update(gpu=0, episode_id=task["episode_id"], baseline_success=task["baseline_success"])
    temp = folder / "result.tmp"
    save(temp, verdict)
    temp.replace(folder / "result.json")
    return case, verdict


def run():
    start = perf_counter()
    selection = read(HERE / "selection.json")
    tasks = selection["tasks"]
    protocol = read(historical.OUT / "plan.json")
    resident = read(review.NEW_SERVER)
    endpoint = f"http://127.0.0.1:{resident['port']}/v1/chat/completions"
    assert resident["gpu"] == 0 and endpoint in protocol["endpoints"]
    cfg = dict(gpu=0, variant="no_rules", model=protocol["model"], seed=protocol["seed"], endpoint=endpoint)
    frozen = historical.OUT / "source"
    hashes = protocol["source_sha256"]
    prompt_key = next(key for key in hashes if key.endswith("/no_rules.txt"))
    prompt_keys = [str(p.relative_to(ROOT)) for p in (nodes.previous.SELECT, nodes.previous.COMPARE)]
    node_prompts = [(frozen / k).read_text() for k in prompt_keys]
    prompt = (frozen / prompt_key).read_text()
    source_hashes = {}
    files = [Path(m.__file__) for m in (historical, nodes, nodes.previous, review, review.prior, review.prior.rxr_node_deviation)]
    snapshots = [(p, str(p.relative_to(ROOT))) for p in files + [Path(__file__), HERE / "selection.json"]]
    snapshots.extend((frozen / key, key) for key in [*prompt_keys, prompt_key])
    for src, key in snapshots:
        target = OUT / "source" / key
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, target)
        digest = sha256(target.read_bytes()).hexdigest()
        if key in hashes and hashes[key] != digest:
            raise ValueError(f"Source differs from previous review: {key}")
        source_hashes[key] = digest
    save(OUT / "plan.json", dict(**cfg, tasks=tasks, protocol_source=str(historical.OUT),
         selection_frozen_at=selection["frozen_at"], habitat_seed=selection["habitat_seed"],
         sample_seed=selection["sample_seed"], worker_gpus=[0, 0], source_sha256=source_hashes,
         git_head=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip()))
    for name in ("nodes", "no_rules"):
        (OUT / name).mkdir()
    state("running", planned=len(tasks), gpu=0)
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = dict(pool.map(lambda task: evaluate(task, cfg, node_prompts, prompt), tasks))
    summary = historical.metrics(results)
    summary["by_original_outcome"] = {
        name: historical.metrics({c:r for c,r in results.items() if r["baseline_success"] == flag})
        for name, flag in (("success", 1), ("failure", 0))
    }
    save(OUT / "no_rules/summary.json", dict(summary, cases=results))
    save(OUT / "summary.json", dict(variants=dict(no_rules=summary), wall_s=perf_counter()-start))
    state("completed", **summary)
    with (HERE / "README.md").open("a") as doc:
        doc.write(f"\n已完成评审 {summary['completed']}/{len(tasks)} 条，技术跳过 {summary['technical_skips']} 条。")
        for name, label in (("success", "原成功"), ("failure", "原失败")):
            group = summary["by_original_outcome"][name]
            doc.write(f"{label}报警 {group['alarms']}/{group['completed']}。")
        doc.write("\n")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=False)
    try:
        run()
    except Exception as exc:
        state("failed", error=f"{type(exc).__name__}: {exc}")
        raise
