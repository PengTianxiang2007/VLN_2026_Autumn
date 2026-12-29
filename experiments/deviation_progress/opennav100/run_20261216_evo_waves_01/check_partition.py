"""Aggregate split hygiene. No RGB, action judgments or labels are loaded here."""
import json
import re
from datetime import datetime
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OUT = ROOT / "outputs" / HERE.relative_to(ROOT / "experiments")


def read(path):
    return json.loads(path.read_bytes())


def fingerprint(value):
    return sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def identities(case):
    meta = read(ROOT / case["capture"] / "episode.json")
    scene = meta["scene_id"]
    return {
        "episode": str(meta["episode_id"]),
        "trajectory": (scene, str(meta["trajectory_id"])),
        "reference": fingerprint([scene, meta["reference_locations"]]),
        "text": fingerprint(re.findall(r"[a-z0-9]+", meta["instruction"].lower())),
        "scene": scene,
    }


def partition():
    plan = read(HERE / "plan.json")
    lock = read(HERE / "candidate.json")
    started = read(OUT / lock["version"] / "C" / "manifest.json")["started"]
    assert datetime.fromisoformat(plan["created"]) < datetime.fromisoformat(lock["selected_at"]) < datetime.fromisoformat(started)
    rows = {}
    for group in ("A", "B", "long", "rest", "C"):
        path = OUT / (group + ".json")
        if group == "C":
            assert lock["validation"]["sha256"] == sha256(path.read_bytes()).hexdigest() == plan["waves"]["C"]["sha256"]
        for c in read(path):
            expert, eid = c["key"].split("-")
            meta = identities(c)
            assert meta["episode"] == eid and expert in ("asena", "streamvln")
            pair = rows.setdefault(eid, dict(meta, group=group, experts=set()))
            assert group == pair["group"] and all(meta[k] == pair[k] for k in meta) and expert not in pair["experts"]
            pair["experts"].add(expert)
    assert len(rows) == 100 and all(len(p["experts"]) == 2 for p in rows.values())
    held = {i for i, p in rows.items() if p["group"] == "C"}
    pilot = set(plan["waves"]["pilot"]["ids"])
    stress = set(plan["waves"]["stress"]["ids"])
    dev = {i for i, p in rows.items() if p["group"] in ("A", "B", "long")}
    assert held == set(plan["waves"]["C"]["ids"]) and len(held) == 25 and not held & (dev | pilot | stress)
    def values(ids, key):
        return {rows[i][key] for i in ids}
    def overlap(ids):
        return {k: len(values(held, k) & values(ids, k)) for k in ("episode", "trajectory", "reference", "text", "scene")}
    reserved = {i for i in held if rows[i]["scene"] not in values(dev | pilot, "scene")}
    assert reserved == set(plan["unobserved_scenes"])
    versions = sorted(p.parent.name for p in OUT.glob("v*/C") if p.is_dir())
    return dict(split_at=plan["created"], locked_at=lock["selected_at"], first_candidate_start=started,
                heldout_ids=len(held), heldout_trajectories=len(held) * 2,
                distinct_heldout_paths=len(values(held, "trajectory")),
                distinct_heldout_references=len(values(held, "reference")),
                overlap_with_pilot_and_development=overlap(pilot | dev),
                overlap_with_all_other_cases=overlap(set(rows) - held),
                heldout_ids_in_unseen_development_scenes=len(reserved),
                scenes_absent_from_pilot_and_development=len(values(reserved, "scene")),
                scenes_absent_even_after_initial_attempts=len(values(held, "scene") - values(dev | pilot | stress, "scene")),
                versions_with_heldout_replays=versions)


if __name__ == "__main__":
    print(json.dumps(partition(), ensure_ascii=False, indent=2))

