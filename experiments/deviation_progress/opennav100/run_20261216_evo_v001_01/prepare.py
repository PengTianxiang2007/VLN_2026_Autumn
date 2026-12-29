"""Freeze inference-only replay inputs from the aligned OpenNav100 archive."""
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OUT = ROOT/"outputs"/HERE.relative_to(ROOT/"experiments")
OLD = OUT.parent/"run_20261215_moon_mia_01"
CFG = json.loads((HERE/"config.json").read_bytes())


def sha(data):
    return hashlib.sha256(data).hexdigest()


def freeze():
    data = (OLD/"cases.json").read_bytes()
    assert sha(data) == json.loads((OLD/"inputs.json").read_bytes())["sha256"]
    asena = {}
    log = ROOT/"outputs/reproduction/asenavln_opennav100/run_20261212_01/run.log"
    for line in log.open():
        if line.startswith('{"episode_id":') and '"generated": true' in line:
            r = json.loads(line)
            asena[r["episode_id"], r["step"]] = r
    records = {}
    for r in json.loads(data):
        record = {k:r[k] for k in ("key","episode_id","seed","backbone","instruction","capture","actions")}
        assert record["seed"] == CFG["navigation_seed"]
        proposals = []
        actual = []
        for i, actions in r["plans"]:
            assert len(actual) == i and actions
            extra = {}
            if r["backbone"] == "asena":
                plan = asena[r["episode_id"],i]
                stuck = plan.get("reason") == "stuck"
                assert actions == ([0] if stuck else plan["actions"] or [0])
                assert max(plan["frame_ids"]) <= i
                extra = dict(frames=plan["frame_ids"],waypoints=plan["waypoints"],
                             predicted_stop=plan["stop"],decoded=plan["actions"],
                             stop_source="stuck" if stuck else "native" if plan["actions"] else "empty")
            proposals.append(dict(step=i,actions=actions,**extra))
            actual.extend(actions)
        assert actual[:r["steps"]] == r["actions"] and 0 not in r["actions"][:-1]
        assert r["steps"] == 500 or r["actions"][-1] == 0
        record["proposals"] = proposals
        records[r["key"]] = record
    assert len(records) == 200
    ids = [r["episode_id"] for r in records.values() if r["backbone"] == "asena"]
    assert len(set(ids)) == 100
    # Shortest paired prefix check first. Neither selection nor queue priority uses labels.
    by_id = lambda eid: [records[f"{name}-{eid}"] for name in ("asena","streamvln")]
    ids.sort(key=lambda i: (sum(len(x["actions"]) for x in by_id(i)), i))
    for i in ids:
        a,b = by_id(i)
        assert a["instruction"] == b["instruction"]
    cases = [case for eid in ids[:1]+ids[:0:-1] for case in by_id(eid)]
    payload = json.dumps(cases, ensure_ascii=False).encode()
    meta = dict(source_sha256=sha(data),sha256=sha(payload),count=len(cases),
                frames=sum(len(x["actions"])+1 for x in cases),
                pilot=[c["key"] for c in cases[:2]],plans=sum(len(x["proposals"]) for x in cases))
    for path,raw in [(OUT/"cases.json",payload),(HERE/"inputs.json",json.dumps(meta,indent=2).encode())]:
        if path.exists():
            assert path.read_bytes()==raw
        else:
            path.write_bytes(raw)
    print(meta)


if __name__ == "__main__":
    freeze()
