"""Sample by route metadata only. Never read predictions or benchmark scores."""
import csv
import hashlib
import gzip
import json
import os
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OUT = ROOT / "outputs" / HERE.relative_to(ROOT / "experiments")
WAVES = HERE.parent / "run_20261216_evo_waves_01"
PREV = OUT.parent / WAVES.name
INDEX = ROOT / "experiments/reproduction/streamvln_rxr/online500_20261201"
RXR = ROOT / "outputs/deviation_progress/rxr500/run_20261215_moon_mia_01"
RESOURCES = Path(os.environ.get("VLN_RESOURCE_ROOT", ROOT.parents[2] / "resources"))
TARS = RESOURCES / "assets/RxR-CE-Online500-20261201"


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def stamp():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def read(path):
    return json.loads(path.read_bytes())


def put_once(path, obj):
    with path.open("x") as f:
        json.dump(obj,f,ensure_ascii=False,indent=2)
        f.write("\n")


def choose():
    split = read(WAVES / "plan.json")
    previous = split["waves"]["C"]
    assert len(previous["ids"]) == 25
    for group in ("A","B","long","rest"):
        train_ids = {row["key"].split("-")[-1] for row in read(PREV / (group + ".json"))}
        assert not train_ids.intersection(previous["ids"])
    r2r = RESOURCES / "assets/StreamVLN/opennav100/rand100.json.gz"
    with gzip.open(r2r) as f:
        origin = json.load(f)["episodes"]
    assert len(origin) == 100
    excluded = {(Path(ep["scene_id"]).stem,str(ep["trajectory_id"])) for ep in origin}
    archive = read(INDEX / "cohort500.json")["episodes"]
    with (INDEX / "capture_index.csv").open() as f:
        order = {r["episode_id"]: r["case"] for r in csv.DictReader(f)}
    assert len(archive) == len(order) == 500
    salt = "evo-independent-rxr-20261216-"
    def rank(e):
        return sha((salt+str(e["episode_id"])).encode())
    hold = []
    picked = set()
    for e in sorted(archive,key=rank):
        ident = (e["scene"],str(e["trajectory_id"]))
        if not e["language"].startswith("en") or ident in excluded or ident in picked:
            continue
        picked.add(ident)
        hold.append(dict(case=order[str(e["episode_id"])],**e))
        if len(hold) == 100:
            break
    assert len(picked) == 100
    assert len({e["case"] for e in hold}) == 100
    frozen = dict(created=stamp(),groups=["C","RxR"],selection="sha256(salt + episode_id), English, first distinct scene and trajectory, exclude original R2R geometry identifiers",
                  salt=salt,origin_digest=sha(r2r.read_bytes()),cohort_digest=sha((INDEX/"cohort500.json").read_bytes()),
                  c_digest=previous["sha256"],c_ids=previous["ids"],rxr=hold,
                  drop_unscored=False,development_protocol=sha((WAVES / "selection.md").read_bytes()))
    put_once(HERE/"reserved.json", frozen)
    print("reserved",len(hold),"from",len({e["scene"] for e in hold}),"scenes,",sha((HERE/"reserved.json").read_bytes()))


if __name__ == "__main__":
    choose()

