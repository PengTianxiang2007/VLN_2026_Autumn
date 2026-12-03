"""Evaluate the frozen RxR30 front-view traces, keeping the earlier checkpoint on same."""
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
from time import perf_counter

from ..run_20261130_c01_c03_keep_current_01 import run as previous

HERE = Path(__file__).resolve().parent
ROOT = previous.ROOT
OUT = previous.OUT.with_name(HERE.name)


def rows(path):
    return [json.loads(line) for line in path.read_text().splitlines()] if path.is_file() else []


def record(handle, row):
    handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    handle.flush()


def old_calls(case):
    if case in ("C01", "C02", "C03"):
        return (previous.OUT/case/"selection.jsonl", previous.OUT/case/"comparisons.jsonl")
    if case == "C04":
        return tuple(OUT.with_name(folder)/"calls.jsonl" for folder in
                     ("run_20261130_c04_rules2_en6_02", "run_20261130_c04_pair_only_01"))
    return ()


def run_case(case, eid, capture, config, prompts, *, output_root=None):
    folder = (OUT if output_root is None else output_root) / case
    folder.mkdir(exist_ok=True)
    selections, pairs = folder/"selection.jsonl", folder/"comparisons.jsonl"
    cached_windows, cached_pairs = {}, {}
    for path, cache, keys in zip(old_calls(case), (cached_windows, cached_pairs),
                                 (("frames",), ("previous", "current"))):
        for row in rows(path):
            key = tuple(row["frames"]) if len(keys) == 1 else tuple(row[k] for k in keys)
            cache[key] = dict(row, origin=str(path.relative_to(ROOT)))
    saved_windows = {tuple(r["frames"]): r for r in rows(selections)}
    saved_pairs = {(r["previous"], r["current"]): r for r in rows(pairs)}
    trace = rows(capture/"trace.jsonl")
    frames = [r["step"] for r in trace]
    assert frames == list(range(len(trace))) and trace[-1]["terminal"]
    assert str(json.loads((capture/"episode.json").read_text())["episode_id"]) == eid
    candidates, retained, same = [], [], []
    with selections.open("a") as sel, pairs.open("a") as cmp:
        for i in range(0, len(frames), 6):
            window = frames[i:i+6]
            key = tuple(window)
            if key in saved_windows:
                row = saved_windows[key]
            else:
                row = cached_windows.get(key)
                if row is None:
                    labels = [str(j) for j in range(1, len(window)+1)]
                    row = previous.ask(config, prompts[0], capture,
                                       [(f"Photo {j}", f) for j, f in enumerate(window, 1)], labels+["NONE"])
                    row.update(origin="live", frames=window,
                               selected_frame=None if row["answer"] == "NONE" else window[int(row["answer"])-1])
                record(sel, row)
            current = row["selected_frame"]
            if current is None:
                continue
            candidates.append(current)
            if retained:
                prior = retained[-1]
                pair = (prior, current)
                if pair in saved_pairs:
                    comparison = saved_pairs[pair]
                else:
                    comparison = cached_pairs.get(pair)
                    if comparison is None:
                        comparison = previous.ask(config, prompts[1], capture, [("PREVIOUS",prior),("CURRENT",current)], ["same","different"])
                        comparison.update(previous=prior, current=current, origin="live")
                    record(cmp, comparison)
                if comparison["answer"] == "same":
                    same.append(pair)
                    continue
                assert comparison["answer"] == "different"
            retained.append(current)
    result = dict(case=case, episode_id=eid, frames=len(frames), windows=(len(frames)+5)//6,
                  candidates=candidates, retained=retained, same_pairs=same)
    previous.save(folder/"result.json", result)
    print(f"{case} {eid}  candidates={len(candidates)}  nodes={len(retained)}", flush=True)
    return result


def main():
    ids = json.loads(previous.COHORT.read_text())["episode_ids"]
    assert len(ids) == len(set(ids)) == 30
    config = json.loads((OUT.with_name("run_20261130_c04_rules2_en6_02")/"plan.json").read_text())
    archive = Path(json.loads((ROOT/"outputs/recovery_ablation/rxr30/run_20261127_01/manifest.json").read_text())["image_root"])
    scores = {str(r["episode_id"]): r for r in rows(archive/"result.json")}
    assert all(scores[eid]["success"] == 0 for eid in ids)
    captures = {eid: str(archive/scores[eid]["capture"]) for eid in ids}
    OUT.mkdir(parents=True, exist_ok=True)
    if (OUT/"summary.json").exists():
        raise FileExistsError("The run is complete")
    config_keys = {k:config[k] for k in ("model","endpoint","seed")}
    sources = [Path(__file__), Path(previous.__file__), previous.SELECT, previous.COMPARE, previous.COHORT]
    plan = dict(episodes=ids, captures=captures, habitat_seed=100, **config_keys,
                sha256={str(p.relative_to(ROOT)):sha256(p.read_bytes()).hexdigest() for p in sources})
    if (OUT/"plan.json").exists():
        original = json.loads((OUT/"plan.json").read_text())
        assert all(original[k] == v for k,v in plan.items())
    else:
        for p in sources:
            dest = OUT/"source"/p.relative_to(ROOT)
            dest.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(p,dest)
        previous.save(OUT/"plan.json", dict(plan, started=datetime.now(timezone.utc).isoformat(),
                      git_head=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip()))
    prompts = [p.read_text() for p in (previous.SELECT, previous.COMPARE)]
    start = perf_counter()
    results = [run_case(f"C{i:02d}", eid, Path(captures[eid]), config, prompts) for i,eid in enumerate(ids,1)]
    previous.save(OUT/"summary.json", dict(results=results, completed=datetime.now(timezone.utc).isoformat(),
                                          invocation_seconds=perf_counter()-start))


if __name__ == "__main__":
    main()
