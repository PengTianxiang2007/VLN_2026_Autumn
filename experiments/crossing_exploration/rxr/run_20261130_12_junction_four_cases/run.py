"""Match every observation in the four same-scene failed trajectories to a frozen atlas."""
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
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))
import encode_rxr_crossing_images as encoder
import match_rxr_crossing_image as matcher

OUT = ROOT / "outputs/crossing_exploration/rxr" / Path(__file__).parent.name
CASES = {"C04": 6858, "C14": 7076, "C22": 3237, "C24": 10243}


def read_observations(scene):
    manifest = ROOT / "experiments/recovery_ablation/rxr30/run_20261127_01/manifest.json"
    source = json.loads(manifest.read_bytes())
    dataset = Path(source["dataset"])
    index = json.loads((dataset / "index.json").read_bytes())
    frames = []
    for eid in index["episode_ids"]:
        case = json.loads((dataset / f"{eid}.json").read_bytes())
        if case["scene"] != scene:
            continue
        label = f"C{int(case['case_number']):02d}"
        assert CASES[label] == int(eid)
        assert [f["frame"] for f in case["frames"]] == list(range(len(case["frames"])))
        assert case["frames"][-1]["terminal"]
        for frame in case["frames"]:
            path = Path(index["image_root"]) / frame["path"]
            if hashlib.sha256(path.read_bytes()).hexdigest() != frame["image"]:
                raise ValueError(f"Frame differs from the frozen manifest: {path}")
            frames.append(dict(case=label, episode_id=int(eid), frame=frame["frame"],
                               terminal=frame["terminal"], query=frame["path"]))
    assert len(frames) == 423 and {f["case"] for f in frames} == set(CASES)
    return Path(index["image_root"]), frames


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bank", type=Path, default=OUT / "bank")
    parser.add_argument("--output", type=Path, default=OUT)
    parser.add_argument("--catalog-sha256", default="e62728d6c77ed7b8f8a8f526e1c9204af297f8d4be139205dbacdaf82406b530")
    args = parser.parse_args()
    bank, out = args.bank.resolve(), args.output.resolve()
    info = json.loads((bank / "summary.json").read_bytes())
    assert info["catalog_sha256"] == args.catalog_sha256
    root, records = read_observations(info["scene"])
    with (bank / "per_image_timings.csv").open() as stream:
        refs = list(csv.DictReader(stream))
    out.mkdir(parents=True, exist_ok=True)
    with (out / "run.py").open("x") as stream:
        stream.write(Path(__file__).read_text())
    shutil.copy2(matcher.__file__, out / Path(matcher.__file__).name)
    shutil.copy2(encoder.__file__, out / Path(encoder.__file__).name)
    node_rows = []
    for size, cfg in info["models"].items():
        matrix = np.load(bank / f"{size}.npy", allow_pickle=False)
        rows = sorted((r for r in refs if r["model"] == size), key=lambda r: int(r["row"]))
        assert [int(r["row"]) for r in rows] == list(range(len(matrix))) and len(matrix) == info["image_count"]
        assert len({r["checkpoint"] for r in rows}) == info["checkpoints"]
        processor = AutoImageProcessor.from_pretrained(cfg["model"], local_files_only=True)
        model = AutoModel.from_pretrained(cfg["model"], dtype=torch.bfloat16, local_files_only=True).eval().to("cuda")
        for _ in range(5):
            matcher.query_once(root / records[0]["query"], processor, model, matrix)
        for rec in records:
            scores, order, times = matcher.query_once(root / rec["query"], processor, model, matrix)
            if not np.isfinite(scores).all():
                raise ValueError(f"Invalid scores in {size}, {rec['query']}")
            best = {}
            for idx in order:
                best.setdefault(rows[idx]["checkpoint"], int(idx))
            first, second = list(best.values())[:2]
            for key, value in dict(node=rows[first]["checkpoint"], cosine=float(scores[first]),
                                   runner_up=rows[second]["checkpoint"], margin=float(scores[first]-scores[second]),
                                   reference=rows[first]["image_path"], **times).items():
                rec[f"{size}_{key}"] = value
            node_rows.append(dict(case=rec["case"], episode_id=rec["episode_id"], frame=rec["frame"],
                                  model=size, **{n: float(scores[best[n]]) for n in sorted(best)}))
            if rec["terminal"]:
                print(size, rec["case"], rec["frame"]+1, "frames matched", flush=True)
        del model
        torch.cuda.empty_cache()
    for rec in records:
        rec["same_node"] = rec["base_node"] == rec["large_node"]
    matcher.write_csv(out / "matches.csv", records)
    matcher.write_csv(out / "node_scores.csv", node_rows)
    for case in CASES:
        selected = [r for r in records if r["case"] == case]
        matcher.write_csv(out / f"{case}.csv", selected)
        print(case, sum(r["same_node"] for r in selected), "/", len(selected), "agree")


if __name__ == "__main__":
    main()
