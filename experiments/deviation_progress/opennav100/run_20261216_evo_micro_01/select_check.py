"""Offline stratification, before opening any new model answers."""
from pathlib import Path
import hashlib
import csv
import json
import itertools
from datetime import datetime,timezone
D=Path(__file__).resolve().parent
O=D.parents[3]/"outputs"/D.relative_to(D.parents[2])
old=O.parent/"run_20261216_evo_v001_01"
with (D.parent/"run_20261215_moon_mia_01"/"paired.csv").open(encoding="utf-8-sig") as f:
    index={r["backbone"]+"-"+r["episode_id"]:r for r in csv.DictReader(f) if r["seed"]=="100"}
data={r["key"]:r for r in json.loads((old/"cases.json").read_bytes())}
known=json.loads((old/"progress.json").read_bytes())["done"]
reject={index[d["key"]]["scene"] for d in json.loads((O/"inputs.json").read_bytes())}
pools={k:[] for k in ("01","00","10","11")}
for key,info in index.items():
    if not key.startswith("asena-") or info["scene"] in reject:
        continue
    other=key.replace("asena-","streamvln-")
    if key in known or other in known or any(data[k]["actions"][-1]!=0 for k in (key,other)):
        continue
    assert data[key]["instruction"]==data[other]["instruction"] and info["scene"]==index[other]["scene"]
    pools[info["success"]+index[other]["success"]].append((key,other))
for pairs in pools.values():
    pairs.sort(key=lambda row:hashlib.sha256(("opennav100-seed100-"+row[0]).encode()).hexdigest())
chosen=next(combo for combo in itertools.product(*pools.values())
            if len({index[k]["scene"] for k,_ in combo})==4)
keys=sorted(itertools.chain.from_iterable(chosen),
            key=lambda k:hashlib.sha256(("queue-"+k).encode()).hexdigest())
sample=[{field:data[k][field] for field in ("key","instruction","actions","capture")} for k in keys]
raw=json.dumps(sample,indent=1).encode()
sha=lambda b:hashlib.sha256(b).hexdigest()
meta=dict(time=datetime.now(timezone.utc).isoformat(),version='v10',
          runner=sha((D/"runner_v10.py").read_bytes()),inputs=sha(raw),keys=keys,
          prior_scenes=sorted(reject),test_scenes=sorted(set(index[k]["scene"] for k in keys)))
for path,blob in [(O/"check_inputs.json",raw),(D/"check_selection.json",json.dumps(meta,indent=2).encode())]:
    with path.open("xb") as f:
        f.write(blob)
print(meta, [len(c['actions']) for c in sample])
