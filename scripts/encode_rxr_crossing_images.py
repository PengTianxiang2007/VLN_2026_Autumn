"""Encode the RGB views in a crossing catalog, measuring each model/image pair."""

import argparse
import csv
import hashlib
import json
import os
import shutil
from collections import Counter
from pathlib import Path
from time import perf_counter_ns

import numpy as np
import torch
import transformers
from PIL import Image
from torch.nn.functional import normalize
from transformers import AutoImageProcessor, AutoModel


MODELS = {
    "base": "dinov3-vitb16-pretrain-lvd1689m",
    "large": "dinov3-vitl16-pretrain-lvd1689m",
}
PHASES = ("decode_ms", "preprocess_ms", "h2d_ms", "forward_ms", "postprocess_ms")


def image_rows(catalog):
    rows = []
    for key in sorted(catalog["checkpoints"], key=int):
        for obs in catalog["checkpoints"][key]["observations"]:
            for image in obs["images"]:
                rows.append(dict(row=len(rows), scene=catalog["scene"],
                                 checkpoint=f"P{int(key):02d}", kind=obs["kind"],
                                 branch=obs["branch"], action_index=obs["action_index"],
                                 view=image["view"], image_path=image["path"]))
    paths = [row["image_path"] for row in rows]
    if not paths or len(set(paths)) != len(paths):
        raise ValueError("The catalog must contain unique image paths")
    return rows


@torch.inference_mode()
def encode_one(path, processor, model):
    # The preceding call has already synchronized. Model setup also synchronizes.
    start = perf_counter_ns()
    with Image.open(path) as image:
        rgb = image.convert("RGB")
    decoded = perf_counter_ns()
    inputs = processor(images=rgb, return_tensors="pt")["pixel_values"]
    preprocessed = perf_counter_ns()
    inputs = inputs.to(device="cuda", dtype=model.dtype)
    torch.cuda.synchronize()
    uploaded = perf_counter_ns()
    hidden = model(pixel_values=inputs).last_hidden_state
    torch.cuda.synchronize()
    forwarded = perf_counter_ns()
    vector = normalize(hidden[:, 0, :].float(), dim=1)[0].cpu().numpy()
    torch.cuda.synchronize()
    finished = perf_counter_ns()
    bounds = (start, decoded, preprocessed, uploaded, forwarded, finished)
    times = {phase: (right - left) / 1e6
             for phase, left, right in zip(PHASES, bounds, bounds[1:])}
    times["total_ms"] = (finished - start) / 1e6
    return vector, times


def timing_summary(records):
    summary = {}
    for metric in records[0]:
        values = [record[metric] for record in records]
        summary[metric] = dict(mean=float(np.mean(values)), p50=float(np.median(values)),
                               p95=float(np.percentile(values, 95)))
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True, help="Run containing catalog/index.json")
    parser.add_argument("--output", type=Path, required=True, help="New output directory")
    parser.add_argument("--models", type=Path, default=Path("/mnt/nas/gezuhao/shared_dataset/Resource_Peng/models"))
    args = parser.parse_args()
    index = args.source / "catalog/index.json"
    catalog_bytes = index.read_bytes()
    catalog = json.loads(catalog_bytes)
    rows = image_rows(catalog)
    args.output.mkdir(parents=True, exist_ok=False)
    shutil.copyfile(__file__, args.output / "encoder.py")
    summary = dict(scene=catalog["scene"], catalog=str(index.resolve()),
                   catalog_sha256=hashlib.sha256(catalog_bytes).hexdigest(),
                   image_count=len(rows), checkpoints=len(catalog["checkpoints"]),
                   counts_by_kind=dict(Counter(row["kind"] for row in rows)), batch_size=1,
                   embedding="final-layer CLS, BF16 forward, L2-normalized in FP32",
                   gpu=torch.cuda.get_device_name(), cuda_visible_devices=os.getenv("CUDA_VISIBLE_DEVICES"),
                   torch=torch.__version__, transformers=transformers.__version__, models={})
    with (args.output / "per_image_timings.csv").open("x", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=["model", *rows[0], *PHASES, "total_ms"])
        writer.writeheader()
        for size, name in MODELS.items():
            model_path = args.models / name
            processor = AutoImageProcessor.from_pretrained(str(model_path), local_files_only=True)
            model = AutoModel.from_pretrained(str(model_path), dtype=torch.bfloat16,
                                              local_files_only=True).eval().to("cuda")
            torch.cuda.synchronize()
            # Warm the model with an archived view. This view is measured again in normal order.
            warmups = [encode_one(args.source / rows[0]["image_path"], processor, model)[1]
                       for _ in range(5)]
            print(f"{size}: warm-up complete", flush=True)
            records = []
            vectors = []
            for row in rows:
                vector, times = encode_one(args.source / row["image_path"], processor, model)
                if not np.isclose(np.linalg.norm(vector), 1.0, atol=1e-5, rtol=0):
                    raise ValueError(f"{size} row {row['row']}: invalid norm for {row['image_path']}")
                writer.writerow(dict(model=size, **row, **times))
                records.append(times)
                vectors.append(vector)
                if len(records) % 64 == 0:
                    stream.flush()
                    print(f"{size}: {len(records)}/{len(rows)}", flush=True)
            stream.flush()
            matrix = np.stack(vectors)
            if matrix.shape != (len(rows), model.config.hidden_size) or not np.allclose(
                    np.linalg.norm(matrix, axis=1), 1.0, atol=1e-5, rtol=0):
                raise ValueError(f"Invalid {size} embeddings")
            np.save(args.output / f"{size}.npy", matrix, allow_pickle=False)
            summary["models"][size] = dict(model=str(model_path), shape=list(matrix.shape),
                                           dtype=str(matrix.dtype), processor=type(processor).__name__,
                                           processor_config=json.loads((model_path / "preprocessor_config.json").read_text()),
                                           warmups=warmups,
                                           timings=timing_summary(records))
            del model
            torch.cuda.empty_cache()
            print(f"{size}: saved {matrix.shape}", flush=True)
    (args.output / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
