"""Apply keep-current deduplication to recorded checkpoint comparisons."""
import argparse
from hashlib import sha256
import json
from pathlib import Path


def reduce_pairs(frames, pairs):
    if len(pairs) != max(0, len(frames) - 1):
        raise ValueError("Expected one comparison per selected frame after the first")
    retained = frames[:1]
    decisions = []
    for current, row in zip(frames[1:], pairs):
        previous = retained[-1]
        if (row["previous"], row["current"]) != (previous, current):
            raise ValueError(f"Comparison does not match F{previous} → F{current}")
        verdict = row["answer"]
        if verdict == "same":
            retained[-1] = current
        elif verdict == "different":
            retained.append(current)
        else:
            raise ValueError(f"Unknown comparison: {verdict}")
        decisions.append(dict(previous=previous, current=current, verdict=verdict, retained=retained.copy()))
    return retained, decisions


if __name__ == "__main__":
    here = Path(__file__).resolve().parent
    root = here.parents[3]
    destination = root / "outputs" / here.relative_to(root / "experiments")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=destination.with_name("run_20261130_c04_pair_only_01"))
    parser.add_argument("--output", type=Path, default=destination)
    args = parser.parse_args()
    plan_path, calls_path = args.source / "plan.json", args.source / "calls.jsonl"
    plan = json.loads(plan_path.read_text())
    rows = [json.loads(line) for line in calls_path.read_text().splitlines()]
    retained, decisions = reduce_pairs(plan["frames"], rows)
    result = dict(case=plan["case"], episode_id=plan["episode_id"], original=plan["frames"], retained=retained,
                  decisions=decisions, comparison_source=str(args.source),
                  sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in (Path(__file__),plan_path,calls_path)})
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output/"result.json").write_text(json.dumps(result, indent=2)+"\n")
    print(retained)
