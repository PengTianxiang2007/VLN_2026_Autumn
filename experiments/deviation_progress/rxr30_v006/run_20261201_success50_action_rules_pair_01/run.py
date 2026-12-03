"""Queue the frozen RxR success cohort after the paired RxR30 review."""
import json
import os
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
from time import perf_counter, sleep

from experiments.crossing_checkpoint.rxr_qwen_direct.run_20261201_rxr30_keep_previous_01 import run as nodes
from ..run_20261201_action_rules_pair30_01 import run as review

HERE = Path(__file__).resolve().parent
ROOT = review.ROOT
OUT = ROOT / "outputs" / HERE.relative_to(ROOT / "experiments")
COHORT = OUT.parent / "run_20261128_success50_three_01"
PREVIOUS = review.OUT
VARIANTS = ("no_rules", "with_rules")
read, save = review.read, review.save


def state(phase, **fields):
    temp = OUT / "status.tmp"
    save(temp, dict(phase=phase, pid=os.getpid(), **fields))
    temp.replace(OUT / "status.json")


def wait_for_previous():
    old_pid = 1580918
    while not (PREVIOUS / "summary.json").exists():
        try:
            cmdline = Path(f"/proc/{old_pid}/cmdline").read_bytes()
        except FileNotFoundError:
            cmdline = b""
        if review.HERE.name.encode() not in cmdline and not (PREVIOUS / "summary.json").exists():
            raise RuntimeError("Predecessor exited without a batch summary")
        sleep(5)
    for variant in VARIANTS:
        s = read(PREVIOUS / variant / "summary.json")
        if s["planned"] != 30 or s["completed"] + s["technical_skips"] != 30:
            raise ValueError("Predecessor has not finished all assigned cases")


def metrics(cases):
    completed = [r for r in cases.values() if r["status"] == "completed"]
    alarms = sum(r["deviated"] for r in completed)
    return dict(planned=len(cases), completed=len(completed), technical_skips=len(cases)-len(completed),
                alarms=alarms, success_trajectory_alarm_rate=alarms/len(completed) if completed else None,
                first_segment_alarms=sum(r["deviated"] and r["calls"] == 1 for r in completed))


def main():
    selected = read(COHORT / "selection.json")
    ids = list(map(str, selected["episode_ids"]))
    assert len(ids) == len(set(ids)) == 50
    archive = Path(read(COHORT / "manifest.json")["image_root"])
    score_file = archive / "result.json"
    scores = {str(r["episode_id"]): r for r in nodes.rows(score_file)}
    tasks = []
    for index, eid in enumerate(ids, 1):
        r = scores[eid]
        capture = archive / r["capture"]
        assert r["success"] == 1 and str(read(capture / "episode.json")["episode_id"]) == eid
        tasks.append(dict(case=f"S{index:02d}", episode_id=eid, capture=str(capture), terminal=r["frames"]-1,
                          baseline_success=r["success"], baseline_spl=r["spl"]))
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
        predecessor=str(PREVIOUS), variants=VARIANTS))
    state("queued", predecessor=str(PREVIOUS))
    wait_for_previous()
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
                r.update(gpu=gpu, episode_id=task["episode_id"])
                save(folder/"result.json",r)
                results[v][case]=r
        return results

    with ThreadPoolExecutor(max_workers=2) as pool:
        parts=list(pool.map(worker,[0,1]))
    summary={}
    for v in VARIANTS:
        cases=dict(sorted({k:r for part in parts for k,r in part[v].items()}.items()))
        summary[v]=metrics(cases)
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
