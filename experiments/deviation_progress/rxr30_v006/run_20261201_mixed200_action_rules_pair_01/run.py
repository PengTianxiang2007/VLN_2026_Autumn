"""Evaluate two frozen deviation prompts on the mixed random 200-episode cohort."""
import json
import os
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
from time import perf_counter

from experiments.crossing_checkpoint.rxr_qwen_direct.run_20261201_rxr30_keep_previous_01 import run as nodes
from ..run_20261201_action_rules_pair30_01 import run as review

HERE = Path(__file__).resolve().parent
ROOT = review.ROOT
OUT = ROOT / "outputs" / HERE.relative_to(ROOT / "experiments")
COHORT = HERE
PREVIOUS = review.OUT
VARIANTS = ("no_rules", "with_rules")
read, save = review.read, review.save


def state(phase, **fields):
    temp = OUT / "status.tmp"
    save(temp, dict(phase=phase, pid=os.getpid(), **fields))
    temp.replace(OUT / "status.json")


def metrics(cases):
    completed = [r for r in cases.values() if r["status"] == "completed"]
    alarms = sum(r["deviated"] for r in completed)
    return dict(planned=len(cases), completed=len(completed), technical_skips=len(cases)-len(completed),
                alarms=alarms, trajectory_alarm_rate=alarms/len(completed) if completed else None,
                first_segment_alarms=sum(r["deviated"] and r["calls"] == 1 for r in completed))


def main():
    selected = read(COHORT / "selection.json")
    tasks = selected["tasks"]
    assert len(tasks) == len({task["episode_id"] for task in tasks}) == 200
    score_file = selected["scoring_source"]
    prev_plan = read(PREVIOUS / "plan.json")
    prompt_root = PREVIOUS / "source" / review.HERE.relative_to(ROOT)
    paths = {v: prompt_root / (v+".txt") for v in VARIANTS}
    prompts = {v: p.read_text() for v,p in paths.items()}
    selection = [nodes.previous.SELECT, nodes.previous.COMPARE]
    node_prompts = [p.read_text() for p in selection]
    assert all(p.isascii() for p in prompts.values())
    hashes = {}
    for src in [Path(__file__),Path(review.__file__),Path(nodes.__file__),Path(nodes.previous.__file__),
                Path(review.prior.__file__),Path(review.prior.rxr_node_deviation.__file__),*paths.values(),
                *selection, COHORT/"selection.json", PREVIOUS/"plan.json"]:
        rel = src.relative_to(ROOT)
        dest = OUT / "source" / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src,dest)
        hashes[str(rel)] = sha256(dest.read_bytes()).hexdigest()
    save(OUT/"plan.json",dict(tasks=tasks, source_sha256=hashes,
        git_head=subprocess.check_output(["git","rev-parse","HEAD"],text=True,cwd=ROOT).strip(),
        scoring_source=str(score_file), model=prev_plan["model"], seed=prev_plan["seed"],
        habitat_seed=prev_plan["habitat_seed"], cohort_seed=selected["seed"], endpoints=prev_plan["endpoints"],
        protocol_source=str(PREVIOUS), variants=VARIANTS))
    state("running")
    start=perf_counter()
    for name in ("nodes", *VARIANTS):
        (OUT/name).mkdir()

    def worker(gpu):
        cfg = dict(model=prev_plan["model"],seed=prev_plan["seed"],gpu=gpu,endpoint=prev_plan["endpoints"][gpu])
        results = {v:{} for v in VARIANTS}
        for index, task in enumerate(tasks[gpu::2]):
            case = task["case"]
            order = VARIANTS if (index+gpu)%2 == 0 else VARIANTS[::-1]
            try:
                n = nodes.run_case(case,task["episode_id"],Path(task["capture"]),cfg,node_prompts,output_root=OUT/"nodes")
                if n["frames"] != task["terminal"]+1:
                    raise ValueError("Terminal frame differs from source capture")
                scheduled = dict(task,nodes=sorted((set(n["retained"])|{task["terminal"]})-{0}))
                save(OUT/"nodes"/case/"scheduled.json",scheduled)
                node_error = None
            except (OSError,ValueError,AssertionError) as exc:
                node_error=f"Checkpoint preparation: {type(exc).__name__}: {exc}"
            for v in order:
                folder=OUT/v/case
                folder.mkdir()
                if node_error is not None:
                    r=dict(status="technical_skip",error=node_error)
                else:
                    try:
                        r=review.run_case(scheduled,dict(cfg,variant=v),prompts[v],folder)
                        if r["deviated"]:
                            last=json.loads((folder/"calls.jsonl").read_text().splitlines()[-1])
                            r.update(alarm_A=last["A"],alarm_B=last["B"])
                    except (OSError,ValueError) as exc:
                        r=dict(status="technical_skip",error=f"{type(exc).__name__}: {exc}")
                r.update(gpu=gpu, episode_id=task["episode_id"], baseline_success=task["baseline_success"])
                save(folder/"result.json",r)
                results[v][case]=r
        return results

    with ThreadPoolExecutor(max_workers=2) as pool:
        parts=list(pool.map(worker,[0,1]))
    summary={}
    for v in VARIANTS:
        cases=dict(sorted({k:r for part in parts for k,r in part[v].items()}.items()))
        summary[v]=metrics(cases)
        summary[v]["by_original_outcome"] = {
            label: metrics({k:r for k,r in cases.items() if r["baseline_success"] == flag})
            for label, flag in (("success", 1), ("failure", 0))
        }
        save(OUT/v/"summary.json",dict(summary[v], cases=cases))
    save(OUT/"summary.json",dict(variants=summary,wall_s=perf_counter()-start))
    state("completed",variants=summary)


if __name__=="__main__":
    OUT.mkdir(parents=True,exist_ok=False)
    try:
        main()
    except Exception as exc:
        state("failed",error=f"{type(exc).__name__}: {exc}")
        raise
