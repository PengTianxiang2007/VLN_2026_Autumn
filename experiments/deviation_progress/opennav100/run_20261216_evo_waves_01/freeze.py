"""Lock matched route pools before looking at new outcomes. No navigation scores here."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OUT = ROOT / "outputs" / HERE.relative_to(ROOT / "experiments")
OLD = OUT.parent / "run_20261216_evo_micro_01"
FIRST = OUT.parent / "run_20261216_evo_v001_01"
SECOND = OUT.parent / "run_20261216_evo_v002_01"


def digest(b):
    return hashlib.sha256(b).hexdigest()


def freeze():
    sources = json.loads((FIRST/"cases.json").read_bytes())
    rows = {r["key"]: r for r in sources}
    assert len(rows) == 200 and {int(r["seed"]) for r in sources} == {100}
    old = [r for f in ("inputs.json", "check_inputs.json") for r in json.loads((OLD/f).read_bytes())]
    earlier = {r["key"].split("-")[1] for r in old}
    used = {f.name.split("-")[1] for d in (FIRST, SECOND) for f in (d/"attempts").iterdir()}
    seen_scenes = {Path(r["capture"]).parts[-3] for r in old}
    pools = {k: [] for k in ("available", "scene", "previous", "pilot")}
    def order(r):
        return digest(("evo-wave-20261216-" + r).encode())
    scenes = {}
    for rid in sorted({k.split("-")[1] for k in rows}, key=order):
        duo = [rows[name+"-"+rid] for name in ("asena", "streamvln")]
        assert duo[0]["instruction"] == duo[1]["instruction"]
        s = {Path(r["capture"]).parts[-3] for r in duo}
        assert len(s) == 1
        scene = scenes[rid] = s.pop()
        if rid in earlier:
            group = "pilot"
        elif rid in used:
            group = "previous"
        elif scene not in seen_scenes:
            group = "scene"
        else:
            group = "available"
        pools[group].append(rid)
    clean = pools.pop("available")
    assert len(clean) >= 40
    waves = {"A":clean[:20], "B":clean[20:40], "C":clean[40:]+pools["scene"],
             "stress":pools["previous"], "pilot":pools["pilot"]}
    assert len({rid for ids in waves.values() for rid in ids}) == 100
    plan = dict(created=datetime.now(timezone.utc).isoformat(), input_sha256=digest((FIRST/"cases.json").read_bytes()),
                algorithm="SHA256(evo-wave-20261216- + episode_id), paired, exclude prior attempt IDs",
                unobserved_scenes=pools["scene"], prior_scenes=sorted(seen_scenes), waves={})
    for name, ids in waves.items():
        cases = [{k:rows[b+"-"+rid][k] for k in ("key","instruction","actions","capture")}
                 for rid in ids for b in ("asena","streamvln")]
        if name != "pilot":
            assert all(r["actions"][-1] == 0 and 0 not in r["actions"][:-1] for r in cases)
        blob = json.dumps(cases,indent=1).encode()
        plan["waves"][name] = dict(ids=ids, scenes=sorted(set(scenes[i] for i in ids)), sha256=digest(blob))
        with (OUT/(name+".json")).open("xb") as f:
            f.write(blob)
        print(name,len(cases),len(plan["waves"][name]["scenes"]),sum(len(x["actions"]) for x in cases))
    with (HERE/"plan.json").open("x") as f:
        json.dump(plan,f,indent=2)
    with (OUT/"ports.json").open("xb") as f:
        f.write((OLD/"ports.json").read_bytes())


if __name__ == "__main__":
    freeze()
