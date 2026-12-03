"""Time one offline RGB query against every row of a saved crossing image bank."""

import argparse
import csv
import hashlib
import json
import shutil
from pathlib import Path
from time import perf_counter_ns

import numpy as np
import torch
from transformers import AutoImageProcessor, AutoModel

import encode_rxr_crossing_images as encoder


def write_csv(path, rows):
    with path.open("x", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def query_once(path, processor, model, bank):
    start = perf_counter_ns()
    vector, phases = encoder.encode_one(path, processor, model)
    encoded = perf_counter_ns()
    scores = bank @ vector
    scored = perf_counter_ns()
    order = np.argsort(-scores, kind="stable")
    ranked = perf_counter_ns()
    times = dict(forward_ms=phases["forward_ms"], encode_ms=(encoded - start) / 1e6,
                 cosine_ms=(scored - encoded) / 1e6, sort_ms=(ranked - scored) / 1e6,
                 match_ms=(ranked - encoded) / 1e6, total_ms=(ranked - start) / 1e6)
    return scores, order, times


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--query", required=True, type=Path)
    parser.add_argument("--bank", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    bank_info = json.loads((args.bank / "summary.json").read_text())
    with (args.bank / "per_image_timings.csv").open() as stream:
        bank_rows = list(csv.DictReader(stream))
    args.output.mkdir(parents=True, exist_ok=False)
    for src in (__file__, encoder.__file__):
        shutil.copy2(src, args.output)
    summary = dict(query=str(args.query.resolve()), query_sha256=hashlib.sha256(args.query.read_bytes()).hexdigest(),
                   bank=str(args.bank.resolve()), device=torch.cuda.get_device_name(), warmups=5, repeats=30, models={})
    rankings, timings = [], []
    for size, info in bank_info["models"].items():
        bank = np.load(args.bank / f"{size}.npy", allow_pickle=False)
        rows = sorted((r for r in bank_rows if r["model"] == size), key=lambda r: int(r["row"]))
        if [int(r["row"]) for r in rows] != list(range(len(bank))):
            raise ValueError(f"Invalid bank row index for {size}")
        processor = AutoImageProcessor.from_pretrained(info["model"], local_files_only=True)
        model = AutoModel.from_pretrained(info["model"], local_files_only=True,
                                          dtype=torch.bfloat16).eval().to("cuda")
        torch.cuda.synchronize()
        for _ in range(summary["warmups"]):
            query_once(args.query, processor, model, bank)
        measured = []
        for trial in range(1, summary["repeats"] + 1):
            scores, order, times = query_once(args.query, processor, model, bank)
            measured.append(times)
            timings.append(dict(model=size, trial=trial, **times))
        if not np.isfinite(scores).all():
            raise ValueError(f"Nonfinite cosine scores for {size}")
        ranking = []
        for rank, idx in enumerate(order, start=1):
            meta = {key: rows[idx][key] for key in
                    ("row", "checkpoint", "branch", "kind", "view", "image_path")}
            ranking.append(dict(model=size, rank=rank, cosine=float(scores[idx]), **meta))
        rankings.extend(ranking)
        summary["models"][size] = dict(shape=list(bank.shape), top1=ranking[0],
                                       timings=encoder.timing_summary(measured))
        del model
        torch.cuda.empty_cache()
        print(size, summary["models"][size]["top1"], flush=True)
    write_csv(args.output / "ranking.csv", rankings)
    write_csv(args.output / "timings.csv", timings)
    (args.output / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
