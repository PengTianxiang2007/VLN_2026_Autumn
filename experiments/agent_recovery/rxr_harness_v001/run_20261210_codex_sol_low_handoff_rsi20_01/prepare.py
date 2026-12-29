"""Freeze the paired cohort and restore only its original alarm captures."""
import csv
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import random
import shutil
import sys
import tarfile
import tempfile
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
BASE = ROOT.parents[2]
ONLINE = ROOT / "experiments/reproduction/streamvln_rxr/online500_20261201"
FULL = HERE.parent / "run_20261203_sol_xhigh_full126_01"
OUT = ROOT / "outputs" / HERE.relative_to(ROOT / "experiments")
ASSETS = BASE / "resources/assets/RxR-CE-Online500-20261201"
RUNTIME = BASE / "envs/runtime/rxr-online"
ARCHIVE = BASE / "codex/worktrees/vln-rxr-online-e3c1c5b"


def read(path):
    return json.loads(path.read_bytes())


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n")
    tmp.replace(path)


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(4 << 20), b""):
            h.update(block)
    return h.hexdigest()


def selection():
    baseline = {x["episode_id"]: x for x in read(ONLINE / "summary500.json")["episodes"]}
    controls = read(FULL / "summary.json")["results"]
    frozen = read(FULL / "selection.json")["cases"]
    with (ONLINE / "capture_index.csv").open() as stream:
        pool = [r for r in csv.DictReader(stream) if baseline[r["episode_id"]]["success"] == 0
                and baseline[r["episode_id"]]["first_alarm"] and r["case"] in controls]
    rows = sorted(random.Random(100).sample(sorted(pool, key=lambda r: r["case"]), 20), key=lambda r: r["case"])
    for row in rows:
        case, eid = row["case"], row["episode_id"]
        control, score = controls[case], baseline[eid]
        assert control["episode_id"] == eid and control["seed"] == 100
        assert control["original"] == {"success": score["success"], "spl": score["spl"]}
        row.update(alarm=score["first_alarm"], baseline=control["original"],
                   checkpoints_sha256=frozen[case]["sha256"]["checkpoings.json"],
                   full_control={k: control[k] for k in ("success", "spl", "moves", "timing")})
    return dict(cohort=500, eligible_failures_with_alarm=79, with_scored_full_control=len(pool),
                sampling_seed=100, order="Random sample of case-sorted eligible records, then case order",
                source_sha256={p.name + ":" + p.parent.name: digest(p) for p in
                               (ONLINE / "summary500.json", ONLINE / "capture_index.csv",
                                FULL / "selection.json", FULL / "summary.json")}, cases=rows)


def restore(item, checksums):
    import requests
    name, cases = item
    archive = ASSETS / name
    if not archive.exists():
        url = "https://www.modelscope.cn/api/v1/datasets/TianxiangPeng/RxR-CE-Online500-20261201/repo"
        token = os.environ.get("MODELSCOPE_API_TOKEN")
        for attempt in range(3):
            try:
                with tempfile.NamedTemporaryFile(dir=ASSETS, prefix=name + ".", delete=False) as tmp:
                    temp = Path(tmp.name)
                    try:
                        with requests.get(url, params={"Revision": "master", "FilePath": name},
                                          headers={"Authorization": "Bearer " + token} if token else {},
                                          stream=True, timeout=(15, 120)) as response:
                            response.raise_for_status()
                            for chunk in response.iter_content(2 << 20):
                                tmp.write(chunk)
                        tmp.flush()
                        if digest(temp) != checksums[name]:
                            raise ValueError("Invalid dataset checksum: " + name)
                        if not archive.exists():
                            os.link(temp, archive)
                    finally:
                        temp.unlink(missing_ok=True)
                break
            except (requests.RequestException, OSError) as exc:
                if attempt == 2:
                    raise RuntimeError("Could not restore " + name) from exc
                time.sleep(3 * (attempt + 1))
    elif digest(archive) != checksums[name]:
        raise ValueError("Existing archive differs from recorded checksum: " + name)
    prefixes = tuple(r["capture_path"] + "/" for r in cases)
    with tarfile.open(archive) as tar:
        for info in tar:
            if not info.isfile() or not info.name.startswith(prefixes):
                continue
            if ".." in Path(info.name).parts:
                raise ValueError("Invalid capture path")
            dst = ASSETS / info.name
            if not dst.exists() or dst.stat().st_size != info.size:
                dst.parent.mkdir(parents=True, exist_ok=True)
                with tempfile.NamedTemporaryFile(dir=dst.parent, delete=False) as out, tar.extractfile(info) as src:
                    shutil.copyfileobj(src, out)
                Path(out.name).replace(dst)
    print("Restored", name, [r["case"] for r in cases], flush=True)


def prepare():
    import fcntl
    from experiments.recovery_ablation.rxr_online500.run_20261202_astra_medium50_01.run import alarm_checkpoints
    from core.rxr_handoff import PROMPT
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / "prepare.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        selected = selection()
        manifest = HERE / "selection.json"
        if manifest.exists() and read(manifest) != selected:
            raise ValueError("Source selection changed")
        if not manifest.exists():
            save(manifest, selected)
        if (OUT / "inputs.json").is_file() and read(OUT / "inputs.json")["selection_sha256"] == digest(manifest):
            return
        groups = defaultdict(list)
        for row in selected["cases"]:
            groups[row["part"]].append(row)
        sums = {s.split()[1]: s.split()[0] for s in (ONLINE / "SHA256SUMS").read_text().splitlines()}
        with ThreadPoolExecutor(max_workers=3) as pool:
            list(pool.map(lambda pair: restore(pair, sums), groups.items()))
        guidance = read(RUNTIME / "frozen-R500/checkpoings.json")["checkpoint_guidance"]
        inputs = {}
        for row in selected["cases"]:
            case, eid = row["case"], row["episode_id"]
            folder = ASSETS / row["capture_path"]
            ep = read(folder / "episode.json")
            frame = row["alarm"]["robot_frame"]
            assert str(ep["episode_id"]) == eid
            ck = alarm_checkpoints(folder, case, eid, row["alarm"], guidance)
            dest = OUT / "inputs" / case
            dest.mkdir(parents=True, exist_ok=True)
            checkpoints = dest / "checkpoings.json"
            checkpoints.write_text(json.dumps(ck, indent=2, ensure_ascii=False))
            if digest(checkpoints) != row["checkpoints_sha256"]:
                raise ValueError("Frozen checkpoint differs from full-arm reference: " + case)
            plan = dict(seed=100, movement_budget=300, arm="handoff", handoff_frame=frame,
                        task=dict(case=case, episode_id=eid, scene=ep["scene_id"], capture=str(folder),
                                  terminal=int(row["frames"]) - 1, baseline_success=0, baseline_spl=0.0))
            save(dest / "plan.json", plan)
            (dest / "prompt.txt").write_text(PROMPT.format(instruction=ep["instruction"], frame=frame, budget=300))
            inputs[case] = {f.name: digest(f) for f in dest.iterdir() if f.is_file()}
        save(OUT / "inputs.json", dict(selection_sha256=digest(manifest), files=inputs))


if __name__ == "__main__":
    sys.path[:0] = [str(ARCHIVE), str(ROOT)]
    # Use the current handoff code, and the archived case builder from the original capture.
    import core
    core.__path__.insert(0, str(ROOT / "core"))
    prepare()
