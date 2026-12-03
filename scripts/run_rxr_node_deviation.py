"""Prepare or replay causal Base checkpoint deviation reviews on recorded RxR frames."""
import argparse
import base64
import csv
from dataclasses import asdict
from hashlib import sha256
import json
import math
from pathlib import Path
import sys
from time import perf_counter
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core.codex_client import save
from core.rxr_node_deviation import ArrivalDetector, ProgressTracker, uniform_eight

RUNS = ROOT / "outputs/crossing_exploration/rxr"
MATCHES = RUNS / "run_20261130_15_dense_four_cases"
DATA = ROOT / "experiments/recovery_ablation/rxr30/run_20261127_01/manifest.json"
PROMPT = ROOT / "core/rxr_node_deviation_en.txt"


def load_map(bank):
    summary = json.loads((bank / "summary.json").read_bytes())
    raw = Path(summary["catalog"]).read_bytes()
    if sha256(raw).hexdigest() != summary["catalog_sha256"]:
        raise ValueError("Catalog does not match the embedding bank")
    catalog = json.loads(raw)
    nodes = {}
    for key, point in catalog["checkpoints"].items():
        positions = [obs["pose"]["xyz"][::2] for obs in point["observations"]]
        center = min(positions, key=lambda p: sum(math.dist(p, q) for q in positions))
        branches = {f"B{i}": text for i, text in enumerate(point["branches"], 1)}
        nodes[f"P{int(key):02d}"] = dict(xz_metres=center, landmark=point["landmark"], branches=branches)
    return dict(scene=catalog["scene"], nodes=nodes)


class BaseMatcher:
    """Load only ViT-B/16 once, then score each incoming RGB against its bank."""
    def __init__(self, bank):
        import numpy as np
        import torch
        from transformers import AutoImageProcessor, AutoModel
        from match_rxr_crossing_image import query_once

        self.query = query_once
        self.matrix = np.load(bank / "base.npy", allow_pickle=False)
        with (bank / "per_image_timings.csv").open() as stream:
            rows = sorted((r for r in csv.DictReader(stream) if r["model"] == "base"),
                          key=lambda r: int(r["row"]))
        if [int(r["row"]) for r in rows] != list(range(len(self.matrix))):
            raise ValueError("Invalid Base bank row index")
        self.nodes = [r["checkpoint"] for r in rows]
        name = json.loads((bank / "summary.json").read_bytes())["models"]["base"]["model"]
        self.processor = AutoImageProcessor.from_pretrained(name, local_files_only=True)
        self.model = AutoModel.from_pretrained(name, local_files_only=True, dtype=torch.bfloat16).eval().to("cuda")

    def __call__(self, image):
        scores, order, _ = self.query(image, self.processor, self.model, self.matrix)
        return self.nodes[order[0]], float(scores[order[0]])


def ask_local(context, images, model, endpoint):
    prompt = PROMPT.read_text()
    content = [dict(type="text", text=json.dumps(context, ensure_ascii=False, separators=(",", ":")))]
    for path in images:
        encoded = base64.b64encode(path.read_bytes()).decode("ascii")
        content.append(dict(type="image_url", image_url=dict(url="data:image/png;base64," + encoded)))
    branch = ""
    if context["A"] != "START":
        choices = "|".join(context["node_map"]["nodes"][context["A"]]["branches"])
        branch = "(?:" + choices + r")\|"
    pattern = r"(?:偏航|未偏航\|" + branch + r"[^|\r\n]{1,160})"
    body = dict(model=model, temperature=0, seed=2, max_tokens=96,
                chat_template_kwargs={"enable_thinking": False}, structured_outputs={"regex": pattern},
                messages=[dict(role="system", content=prompt), dict(role="user", content=content)])
    req = urllib.request.Request(endpoint.rstrip("/") + "/chat/completions",
                                 data=json.dumps(body, ensure_ascii=False).encode(),
                                 headers={"Content-Type": "application/json"})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(req, timeout=120) as res:
        choice = json.load(res)["choices"][0]
    if choice["finish_reason"] != "stop":
        raise ValueError("Incomplete model reply")
    return choice["message"]["content"].strip()


def replay(case, rows, image_root, node_map, output, *, judge=None, matcher=None):
    frames = case["frames"]
    if len(frames) != len(rows) or case["scene"] != node_map["scene"]:
        raise ValueError("Episode or scene mismatch")
    detector = ArrivalDetector()
    tracker = ProgressTracker(case["instruction_en"], node_map)
    events = []
    for i, (row, frame) in enumerate(zip(rows, frames)):
        if (int(row["frame"]) != i or frame["frame"] != i or row["query"] != frame["path"]
                or int(row["episode_id"]) != int(case["episode_id"])):
            raise ValueError("Base match and RGB disagree")
        node, score = (matcher(image_root / frame["path"]) if matcher else
                       (row["base_node"], float(row["base_cosine"])))
        if node not in node_map["nodes"] or not math.isfinite(score):
            raise ValueError("Invalid Base prediction")
        arrival = detector.push(i, node, score)
        if arrival is None:
            continue
        if judge is None:
            start = events[-1]["frame"] if events else 0
            events.append(dict(**asdict(arrival), sampled_frames=uniform_eight(start, i)))
            continue

        def review(context):
            evidence = [frames[idx] for idx in context["frames"]]
            paths = [image_root / f["path"] for f in evidence]
            if any(sha256(p.read_bytes()).hexdigest() != f["image"] for p, f in zip(paths, evidence)):
                raise ValueError("Sampled RGB differs from the recorded observation")
            stem = output / f"F{i:04d}"
            save(stem.with_suffix(".request.json"), dict(context=context, images=[f["path"] for f in evidence]))
            started = perf_counter()
            answer = judge(context, paths)
            save(stem.with_suffix(".reply.json"), dict(text=answer, seconds=perf_counter() - started))
            return answer

        before = tracker.anchor
        answer = tracker.review(arrival, review)
        events.append(dict(A=before.node, B=arrival.node, frame=i, answer=answer))
        if tracker.deviated:
            break
    return events


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["prepare", "review"])
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--matches", type=Path, default=MATCHES)
    parser.add_argument("--data", type=Path, default=DATA)
    parser.add_argument("--endpoint", help="Local vLLM OpenAI-compatible /v1 endpoint")
    parser.add_argument("--review-model", default="route53-qwen27b")
    parser.add_argument("--encode-rgb", action="store_true", help="Recompute Base matches from incoming RGB")
    args = parser.parse_args()
    if args.mode == "review" and not args.endpoint:
        parser.error("review requires --endpoint")
    if args.mode == "prepare" and args.encode_rgb:
        parser.error("prepare only reads cached Base scores")
    node_map = load_map(args.matches / "bank")
    data = json.loads(args.data.read_bytes())
    with (args.matches / "matches.csv").open() as stream:
        rows = list(csv.DictReader(stream))
    args.output.mkdir(parents=True, exist_ok=False)
    save(args.output / "node_map.json", node_map)
    (args.output / "prompt_en.txt").write_bytes(PROMPT.read_bytes())
    matcher = BaseMatcher(args.matches / "bank") if args.encode_rgb else None
    judge = None
    if args.mode == "review":
        def judge(context, paths):
            return ask_local(context, paths, args.review_model, args.endpoint)
    results = {}
    for label in sorted({r["case"] for r in rows}):
        selected = [r for r in rows if r["case"] == label]
        case = json.loads((Path(data["dataset"]) / (selected[0]["episode_id"] + ".json")).read_bytes())
        folder = args.output / label
        if judge is not None:
            folder.mkdir()
        results[label] = replay(case, selected, Path(data["image_root"]), node_map, folder,
                                judge=judge, matcher=matcher)
        print(label, len(results[label]), "arrivals" if judge is None else "reviews")
    save(args.output / ("arrival_plan.json" if judge is None else "results.json"), results)


if __name__ == "__main__":
    main()
