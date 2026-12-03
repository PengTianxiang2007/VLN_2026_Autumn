"""Export the four recorded trajectories with the selected atlas and per-frame scores."""
import argparse
import base64
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import re

from PIL import Image


HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p / "AGENTS.md").is_file())
MATCHES = ROOT / "outputs" / HERE.parents[1].relative_to(ROOT / "experiments")
JUNCTION = MATCHES.parent / "run_20261130_09_junction"
ATLAS = JUNCTION / "exports/atlas_20261130_02/index.html"
DEST = MATCHES / "exports" / HERE.name
MODELS = ("base", "large")


def read_csv(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def rgb_uri(raw):
    with Image.open(io.BytesIO(raw)) as src:
        buf = io.BytesIO()
        src.convert("RGB").save(buf, format="WEBP", quality=87, method=4)
    return "data:image/webp;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def build():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--matches", type=Path, default=MATCHES)
    parser.add_argument("--atlas", type=Path, default=ATLAS)
    parser.add_argument("--reference-catalog", type=Path,
                        help="Use a new capture of the same landmarks for marker positions and matched photos")
    parser.add_argument("--destination", type=Path, default=DEST)
    args = parser.parse_args()
    catalog_run = args.atlas.resolve().parents[2]
    atlas = json.loads(re.search(r'<script id="catalog" type="application/json">(.*?)</script>',
                                 args.atlas.read_text(), re.DOTALL).group(1))
    nodes = {n["id"]: dict(xz=n["xyz"][::2], name=n["name"]) for n in atlas["nodes"]}
    photo_count = sum(len(g["images"]) for n in atlas["nodes"] for g in n["groups"])
    catalog_paths = {}
    if args.reference_catalog:
        catalog_raw = args.reference_catalog.read_bytes()
        bank = json.loads((args.matches / "bank/summary.json").read_bytes())
        assert hashlib.sha256(catalog_raw).hexdigest() == bank["catalog_sha256"]
        catalog = json.loads(catalog_raw)
        catalog_run = args.reference_catalog.resolve().parents[1]
        assert catalog["scene"] == atlas["scene"] == bank["scene"]
        checkpoints = {f"P{int(key):02}": point for key, point in catalog["checkpoints"].items()}
        assert checkpoints.keys() == nodes.keys()
        for node, point in checkpoints.items():
            shots = point["observations"]
            positions = [shot["pose"]["xyz"][::2] for shot in shots]
            nodes[node]["xz"] = min(positions, key=lambda p: sum(math.dist(p, q) for q in positions))
            for shot in shots:
                for photo in shot["images"]:
                    catalog_paths[photo["path"]] = node
        photo_count = len(catalog_paths)
        assert photo_count == bank["image_count"]
    manifest = json.loads((ROOT / "experiments/recovery_ablation/rxr30/run_20261127_01/manifest.json").read_bytes())
    dataset, images = Path(manifest["dataset"]), Path(manifest["image_root"])
    winners = read_csv(args.matches / "matches.csv")
    by_frame = {(r["case"], int(r["frame"])): r for r in winners}
    rank_rows = read_csv(args.matches / "node_scores.csv")
    assert set(rank_rows[0]) == set(nodes) | {"case","episode_id","frame","model"}
    scores = {(r["case"], int(r["frame"]), r["model"]): r for r in rank_rows}
    ref_ids, media, cases = {}, {}, []
    for label, episode in (("C04", 6858), ("C14", 7076), ("C22", 3237), ("C24", 10243)):
        record = json.loads((dataset / f"{episode}.json").read_bytes())
        episode_path = (images / record["frames"][0]["path"]).parent / "episode.json"
        native = json.loads(episode_path.read_bytes())
        assert str(episode) == str(native["episode_id"]) and record["scene"] == atlas["scene"]
        reference = [xyz[::2] for xyz in native["reference_locations"]]
        assert len(reference) >= 2
        frames = []
        for i, f in enumerate(record["frames"]):
            assert i == f["frame"]
            result = by_frame[label, i]
            assert result["query"] == f["path"] and str(episode) == result["episode_id"]
            raw = (images / f["path"]).read_bytes()
            assert hashlib.sha256(raw).hexdigest() == f["image"]
            key = f["image"]
            if key not in media:
                media[key] = rgb_uri(raw)
            qx, qy, qz, qw = f["pose"]["quaternion_xyzw"]
            frame = dict(step=i, xz=f["pose"]["xyz"][::2], heading=[-2*(qx*qz+qw*qy), 2*(qx*qx+qy*qy)-1],
                         photo=key)
            for model in MODELS:
                row = scores[label, i, model]
                winner = result[model+"_node"]
                # Stable ties follow the actual nearest-image result from the matcher.
                ranking = sorted(((n,float(row[n])) for n in nodes), key=lambda x: (-x[1], x[0] != winner, x[0]))
                assert ranking[0] == (winner, float(result[model+"_cosine"]))
                path = result[model+"_reference"]
                if args.reference_catalog:
                    assert catalog_paths[path] == winner
                if path not in ref_ids:
                    raw_ref = (catalog_run / path).read_bytes()
                    ref_ids[path] = hashlib.sha256(raw_ref).hexdigest()
                    key_ref = ref_ids[path]
                    media[key_ref] = rgb_uri(raw_ref) if args.reference_catalog else atlas["media"][key_ref]
                ref = ref_ids[path]
                frame[model] = dict(ranking=ranking, reference=ref)
            frames.append(frame)
        cases.append(dict(id=label, episode=episode, reference=reference, frames=frames))
    count = sum(len(c["frames"]) for c in cases)
    assert len(winners) == len(by_frame) == count == 423 and len(rank_rows) == len(scores) == 2*count
    payload = dict(scene=atlas["scene"], nodes=nodes, floor=atlas["floor"], cases=cases, media=media)
    data = json.dumps(payload, ensure_ascii=False, separators=(",",":"), allow_nan=False).replace("<","\\u003c")
    html = (HERE / "replay.html").read_text().replace("__NODE_COUNT__", str(len(nodes)))
    html = html.replace("__PHOTO_COUNT__", str(photo_count)).replace("/*__REPLAY__*/", data)
    args.destination.mkdir(parents=True, exist_ok=False)
    (args.destination / "index.html").write_text(html)
    print(args.destination / "index.html", count, "frames;", {c["id"]:len(c["reference"]) for c in cases}, "reference positions")


if __name__ == "__main__":
    build()
