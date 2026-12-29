"""Pair only officially scored episodes, with the same seed and W7 memory."""
import argparse
import csv
import json
from pathlib import Path
from statistics import mean

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OUT = ROOT / "outputs" / HERE.relative_to(ROOT / "experiments")
HISTORY = OUT.parent / "run_20261212_asena_rsi6"
BASELINE = ROOT / "outputs/reproduction/asenavln_opennav100/run_20261212_01/result.json"


def read(p):
    return json.loads(p.read_bytes())


def pair():
    baseline = {str(r["episode_id"]):r for r in map(json.loads,BASELINE.read_text().splitlines())}
    cohort = read(OUT/"cohort.json") if (OUT/"cohort.json").exists() else read(OUT.parent/"run_20261213_terra_w7_frozen3_01/trial_1/cohort.json")
    records = {r["case"]:r for r in cohort["cases"]}
    assert len(baseline)==len(records)==100
    bank = read(HISTORY/"banks/W7/revision.json")["sha256"]
    assert read(OUT/"launch.json")["sha256"]==bank
    imported = read(OUT/"imported.json")["selected"]
    rows = []
    for score in (OUT/"round_8").glob("episode-*/score.json"):
        cur = read(score)
        case = score.parent.name
        eid = cur["episode_id"]
        old = HISTORY/"round_8"/case
        ref = read(old/"score.json")
        base = baseline[eid]
        assert cur["case"]==ref["case"]==case and records[case]["episode_id"]==eid==ref["episode_id"]
        assert cur["seed"]==ref["seed"]==base["seed"]==100
        assert base["episode_instruction"]==records[case]["instruction"]
        assert cur["original"]==ref["original"]==dict(success=base["success"],spl=base["spl"])
        row = dict(episode_id=eid,seed=100,bank="W7",source=imported.get(case,"shared"))
        for label, r in [("asena",base),("custom_w7",cur),("codex_w7",ref)]:
            assert r["success"] in (0,1) and 0<=r["spl"]<=1.000001
            row[label+"_success"] = int(r["success"])
            row[label+"_spl"] = r["spl"]
        for folder,r in [(score.parent,cur),(old,ref)]:
            if r["interventions"]:
                revision = read(folder/r["attempt"]/"bank.json")
                assert (revision["bank"],revision["sha256"])==("W7",bank)
        rows.append(row)
    assert len(rows)==len({r["episode_id"] for r in rows})
    return sorted(rows,key=lambda r:int(r["episode_id"]))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--final",action="store_true")
    args=parser.parse_args()
    rows=pair()
    for version in ["asena","custom_w7","codex_w7"]:
        print(version,sum(r[version+"_success"] for r in rows),len(rows),mean(r[version+"_spl"] for r in rows))
    if args.final:
        assert len(rows)==100 and read(OUT/"status.json")["phase"]=="completed"
        assert not (OUT/"banks/W8").exists()
        with (OUT/"paired_w7.csv").open("w",newline="",encoding="utf-8-sig") as stream:
            writer = csv.DictWriter(stream,fieldnames=rows[0].keys())
            writer.writeheader()
            writer.writerows(rows)
