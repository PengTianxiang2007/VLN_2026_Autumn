"""Report time per complete replay separately from multi-client throughput."""
import csv
import json
from datetime import datetime
from statistics import mean, median
import sys
from lock import check, VERSION
from score import dump
from reserve import read, HERE, OUT


def measurements(group):
    check()
    directory=OUT/VERSION/group
    manifest=read(directory/"manifest.json")
    with (HERE/(group+"_cases.csv")).open() as f:
        cases=list(csv.DictReader(f))
    assert len(cases)==len(manifest["keys"]) and {r["key"] for r in cases}==set(manifest["keys"])
    timeline=[]
    for r in cases:
        f=directory/(r["key"]+".json")
        result=read(f)
        assert result["calls"]==int(r["calls"]) and result["cached"]==0
        events=[json.loads(l) for l in f.with_suffix(".jsonl").read_text().splitlines()]
        calls=[item["seconds"] for item in events if "job" in item]
        assert len(calls)==result["calls"]
        timeline.append((r["expert"],result["elapsed"],calls,datetime.fromisoformat(result["ended"])))
    total=(max(r[3] for r in timeline)-datetime.fromisoformat(manifest["started"])).total_seconds()
    for label in ["all",*sorted({r[0] for r in timeline})]:
        batch=[r for r in timeline if label in ("all",r[0])]
        durations=[r[1] for r in batch]
        requests=[t for r in batch for t in r[2]]
        yield dict(group=group,expert=label,n=len(batch),requests=len(requests),
             calls_per_trajectory=round(len(requests)/len(batch),2),
             seconds_per_request=round(mean(requests),2),
             mean_trajectory_seconds=round(mean(durations),2),
             median_trajectory_seconds=round(median(durations),2),
             batch_seconds=total if label=="all" else None,
             batch_seconds_per_trajectory=round(total/len(batch),2) if label=="all" else None)


if __name__=="__main__":
    group=sys.argv[1]
    assert group in ("C","RxR")
    rows=list(measurements(group))
    dump(HERE/(group+"_means.csv"),rows)
    print(*rows,sep="\n")

