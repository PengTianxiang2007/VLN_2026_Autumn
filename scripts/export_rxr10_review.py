"""Overlay frozen Astra deviation reviews on the existing 30-episode replay."""
import json
import os
from pathlib import Path
import shutil

root = Path(__file__).resolve().parents[1]
base = root / "outputs/crossing_analysis/rxr_seed2_400/run_20261123_01/exports/sampler_v002_active_20261127_01"
run = root / "outputs/deviation_progress/rxr30_v006/run_20261127_04_astra62_10"
dest = run / "exports/review_map_20261127_01"
cases = json.loads((base / "cases.js").read_text().split("=", 1)[1].strip().rstrip(";"))
selected = set(json.loads((run / "manifest.json").read_text())["cases"])
assert len(selected) == 10 and selected <= {case["id"] for case in cases}
for case in cases:
    if case["id"] not in selected:
        continue
    folder = run / case["id"]
    outcome = json.loads((folder / "outcome.json").read_text())
    result = json.loads((folder / "review/result.json").read_text())
    reviews = result["deviation_reviews"]
    last = reviews[-1]
    target = outcome["rollback_target"]
    assert outcome["interval"] == [last["previous_frame"], last["current_frame"]]
    assert bool(target) == (last["answer"]["verdict"] == "deviated")
    assert not target or target == last["previous_id"]
    case["review"] = {
        "target": target, "terminal": bool(last.get("terminal_node")),
        "from": last["previous_frame"], "to": last["current_frame"],
        "ready": outcome["alarm_available_frame"],
        "nodes": [{"id": n["id"], "frame": n["index"]} for n in result["review_nodes"]],
        "turns": [{k: t[k] for k in ("previous_frame", "current_frame", "answer")} for t in reviews],
    }

dest.mkdir(parents=True, exist_ok=False)
shutil.copytree(base / "assets", dest / "assets", copy_function=os.link)
shutil.copyfile(base / "online_manifest.json", dest / "online_manifest.json")
(dest / "cases.js").write_text("const CASES = " + json.dumps(cases, ensure_ascii=False) + ";\n")
template = (root / "core/rxr_branch_replay.html").read_text()
(dest / "index.html").write_text(template.replace("原版 StreamVLN · 80 条明确错选中随机抽取 30 条", "30 条 StreamVLN 原版轨迹 · 其中 10 条有 GPT-6.2 Astra 偏航评审").replace("Original StreamVLN · 30 randomly sampled from 80 confirmed wrong-branch failures", "30 original StreamVLN trajectories · 10 reviewed for deviation by GPT-6.2 Astra"))
