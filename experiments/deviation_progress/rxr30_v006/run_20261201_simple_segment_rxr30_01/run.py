"""Batch the frozen RxR30 trajectories with the existing short-prompt reviewer."""
import json
import shutil
import subprocess
from hashlib import sha256
from pathlib import Path
from time import perf_counter, sleep
from urllib.error import HTTPError, URLError

from ..run_20261201_simple_segment_c19_c23_01 import run as review

HERE = Path(__file__).resolve().parent
ROOT = review.prior.ROOT
OUT = ROOT / "outputs" / HERE.relative_to(ROOT / "experiments")
NODES = review.prior.NODES
PROMPT = review.HERE / "prompt_en.txt"
read = review.prior.read
save = review.prior.save


def judge(config, prompt, instruction, progress, capture, frames):
    for retry in (False, True):
        try:
            row = review.judge(config, prompt, instruction, progress, capture, frames)
            return dict(row, retried=retry)
        except (URLError, TimeoutError) as error:
            transient = not isinstance(error, HTTPError) or error.code in (429, 502, 503, 504)
            if retry or not transient:
                raise
            sleep(2)


def run_case(task, config, prompt):
    case = task["case"]
    folder = OUT / case
    folder.mkdir()
    capture = Path(task["capture"])
    instruction = read(capture / "episode.json")["instruction"].strip()
    save(folder / "instruction.json", instruction)
    previous, progress = 0, ""
    start = perf_counter()
    terminal = task["terminal"]
    print(f"START {case} episode={task['episode_id']} planned_intervals={len(task['nodes'])}", flush=True)
    with (folder / "calls.jsonl").open("x") as log:
        for count, current in enumerate(task["nodes"], 1):
            frames = list(dict.fromkeys(review.prior.rxr_node_deviation.uniform_eight(previous, current)))
            row = judge(config, prompt, instruction, progress, capture, frames)
            row.update(A=previous, B=current, terminal=current == terminal,
                       available_at=min((current // 6) * 6 + 5, terminal))
            log.write(json.dumps(row, ensure_ascii=False) + "\n")
            log.flush()
            if row["deviated"]:
                break
            previous, progress = current, row["committed_progress"]
    return dict(status="completed", calls=count, last_B=current, deviated=row["deviated"],
                terminal_reviewed=current == terminal, case_wall_s=perf_counter() - start)


def main():
    frozen = read(NODES / "plan.json")
    results = read(NODES / "summary.json")["results"]
    if len(results) != 30 or [row["episode_id"] for row in results] != frozen["episodes"]:
        raise ValueError("Expected all 30 frozen episodes in case order")
    tasks = []
    for row in results:
        terminal = row["frames"] - 1
        tasks.append(dict(case=row["case"], episode_id=row["episode_id"], terminal=terminal,
                          nodes=sorted(set(row["retained"] + [terminal]) - {0}),
                          capture=frozen["captures"][row["episode_id"]]))
    config = {k: frozen[k] for k in ("model", "endpoint", "seed", "habitat_seed")}
    OUT.mkdir(parents=True, exist_ok=False)
    sources = {}
    for source in (Path(__file__), PROMPT, Path(review.__file__), Path(review.prior.__file__),
                   Path(review.prior.rxr_node_deviation.__file__), NODES/"plan.json", NODES/"summary.json"):
        rel = source.relative_to(ROOT)
        target = OUT / "source" / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        sources[str(rel)] = sha256(target.read_bytes()).hexdigest()
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    save(OUT / "plan.json", dict(config, tasks=tasks, git_head=revision, source_sha256=sources))
    prompt = PROMPT.read_text()
    start = perf_counter()
    cases = {}
    for task in tasks:
        case = task["case"]
        try:
            result = run_case(task, config, prompt)
        except (OSError, ValueError) as error:
            result = dict(status="technical_skip", error=f"{type(error).__name__}: {error}")
        save(OUT / case / "result.json", result)
        cases[case] = result
        print(f"DONE {case} {result}", flush=True)
    summary = dict(cases=cases, wall_s=perf_counter()-start, planned=len(tasks),
                   completed=sum(r["status"] == "completed" for r in cases.values()),
                   technical_skips=sum(r["status"] == "technical_skip" for r in cases.values()))
    save(OUT / "summary.json", summary)


if __name__ == "__main__":
    main()
