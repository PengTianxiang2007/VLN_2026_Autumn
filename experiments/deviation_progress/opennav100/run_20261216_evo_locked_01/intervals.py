"""Descriptive resampling by original instruction, keeping experts together."""
import csv
import random
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent


def interval(ordered):
    def at(alpha):
        x=(len(ordered)-1)*alpha
        i=int(x)
        return round(ordered[i]+(x-i)*(ordered[min(i+1,len(ordered)-1)]-ordered[i]),1)
    return at(.025),at(.975)


def tally(records):
    return [len(records)] + [
        sum(int(r[m+"_early"]) if early else int(r[m]!="") for r in records)
        for m in ("strict","broad") for early in (False,True)
    ]


def estimate(rows,group):
    pairs=defaultdict(list)
    for r in rows:
        if r["success"] in ("0","1"):
            pairs[r["episode"]].append(r)
    if group=="C":
        assert len(pairs)==25 and all(len(rs)==2 for rs in pairs.values())
    else:
        assert all(len(rs)==1 for rs in pairs.values())
    for ok in ("0","1"):
        records=[tally([r for r in rs if r["success"]==ok]) for rs in pairs.values()]
        rng=random.Random(20261216)
        paths=[[] for _ in range(4)]
        for _ in range(10000):
            n,*counts=map(sum,zip(*rng.choices(records,k=len(records))))
            if n:
                for path,count in zip(paths,counts):
                    path.append(100*count/n)
        size,*initial=map(sum,zip(*records))
        for j,path in enumerate(paths):
            if not path:
                continue
            low,high=interval(sorted(path))
            yield dict(group=group,original="success" if ok=="1" else "failure",
                       mode=("strict","broad")[j//2],when=("any","before_stop")[j%2],
                       count=initial[j],total=size,percent=round(100*initial[j]/size,1),
                       low=low,high=high,draws=len(path),unit="episode",clusters=len(records))


def main(group):
    assert group in ("C","RxR")
    with (HERE/(group+"_cases.csv")).open() as f:
        rows=list(csv.DictReader(f))
    assert len(rows)==(50 if group=="C" else 100)
    output=list(estimate(rows,group))
    with (HERE/(group+"_intervals.csv")).open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(output[0]))
        w.writeheader()
        w.writerows(output)


if __name__=="__main__":
    main(sys.argv[1])

