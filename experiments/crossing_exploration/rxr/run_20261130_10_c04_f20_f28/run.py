"""Identify original catalog nodes for an inclusive range of offline RxR frames."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import shutil
import sys

import numpy as np
import torch
from transformers import AutoImageProcessor, AutoModel

ROOT = Path(__file__).resolve().parents[4]
RUNS = ROOT / "outputs/crossing_exploration/rxr"
REFERENCE = RUNS / "run_20261130_08_single_query"
sys.path.insert(0, str(REFERENCE))
from match_rxr_crossing_image import query_once, write_csv


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--episode", type=int, default=6858)
    parser.add_argument("--case", type=int, default=4)
    parser.add_argument("--frames", type=int, nargs=2, default=(20, 28), metavar=("FIRST", "LAST"))
    parser.add_argument("--output-run", default=Path(__file__).parent.name)
    args = parser.parse_args()
    first, last = args.frames
    if not 0 <= first <= last:
        parser.error("expected 0 <= FIRST <= LAST")
    bank_dir = RUNS / "run_20261130_07_dinov3_bf16"
    info = json.loads((bank_dir / "summary.json").read_text())
    manifest = ROOT / "experiments/recovery_ablation/rxr30/run_20261127_01/manifest.json"
    source = json.loads(manifest.read_text())
    case = json.loads((Path(source["dataset"]) / f"{args.episode}.json").read_text())
    frames = [f for f in case["frames"] if first <= f["frame"] <= last]
    assert int(case["case_number"]) == args.case and case["scene"] == info["scene"]
    assert [f["frame"] for f in frames] == list(range(first, last + 1))
    paths = [Path(source["image_root"]) / f["path"] for f in frames]
    for f, path in zip(frames, paths):
        assert hashlib.sha256(path.read_bytes()).hexdigest() == f["image"]
    with (bank_dir / "per_image_timings.csv").open() as stream:
        metadata = list(csv.DictReader(stream))
    output = RUNS / args.output_run
    output.mkdir(exist_ok=False)
    shutil.copy2(__file__, output / "run.py")
    predictions, rankings, node_scores = [], [], []
    for size, config in info["models"].items():
        matrix = np.load(bank_dir / f"{size}.npy", allow_pickle=False)
        rows = sorted((r for r in metadata if r["model"] == size), key=lambda r: int(r["row"]))
        assert [int(r["row"]) for r in rows] == list(range(len(matrix))) and len(matrix) == 260
        processor = AutoImageProcessor.from_pretrained(config["model"], local_files_only=True)
        model = AutoModel.from_pretrained(config["model"], dtype=torch.bfloat16, local_files_only=True).eval().to("cuda")
        for _ in range(5):
            query_once(paths[0], processor, model, matrix)
        for frame, path in zip(frames, paths):
            scores, order, times = query_once(path, processor, model, matrix)
            assert np.isfinite(scores).all()
            best_by_node = {}
            for rank, idx in enumerate(order, 1):
                row = rows[idx]
                hit = dict(frame=frame["frame"], model=size, rank=rank, node=row["checkpoint"],
                           cosine=float(scores[idx]), bank_row=int(idx), image_path=row["image_path"],
                           kind=row["kind"], branch=row["branch"])
                rankings.append(hit)
                best_by_node.setdefault(hit["node"], hit)
            winner, runner_up = list(best_by_node.values())[:2]
            node_scores.append(dict(frame=frame["frame"], model=size,
                                    **{n: best_by_node[n]["cosine"] for n in sorted(best_by_node)}))
            predictions.append(dict(frame=frame["frame"], model=size, node=winner["node"],
                                    cosine=winner["cosine"], runner_up=runner_up["node"],
                                    runner_up_cosine=runner_up["cosine"],
                                    margin=winner["cosine"] - runner_up["cosine"],
                                    best_reference=winner["image_path"], query=frame["path"], **times))
        print(size, [(p["frame"], p["node"]) for p in predictions if p["model"] == size], flush=True)
        del model
        torch.cuda.empty_cache()
    write_csv(output / "predictions.csv", predictions)
    write_csv(output / "ranking.csv", rankings)
    write_csv(output / "node_scores.csv", node_scores)


if __name__ == "__main__":
    main()
