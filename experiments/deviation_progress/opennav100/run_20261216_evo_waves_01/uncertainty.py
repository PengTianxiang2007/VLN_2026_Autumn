"""Paired, route-level sensitivity of the held-out estimates. Scoring only."""
from collections import defaultdict
import random
from paired import load
from score import D,dump


def metric(row,mode,what):
    if what=="before_stop":
        return row[mode+"_early"]
    return int(row[mode] is not None)


def quantile(a,p):
    x=(len(a)-1)*p
    i=int(x)
    return a[i]+(a[min(i+1,len(a)-1)]-a[i])*(x-i)


def compute(mode,success,what,baseline="v11",method="v31"):
    ref,curr=load("C",baseline),load("C",method)
    assert len(ref)==50 and ref.keys()==curr.keys()
    grouped=defaultdict(list)
    for k,row in curr.items():
        assert all(row[f]==ref[k][f] for f in ("episode","expert","scene","success","seed"))
        grouped[row["episode"]].append(k)
    assert len(grouped)==25 and all(len(v)==2 for v in grouped.values())
    pairs=[]
    gained=lost=0
    for episode in sorted(grouped):
        keys=[k for k in grouped[episode] if curr[k]["success"]==success]
        a=[metric(ref[k],mode,what) for k in keys]
        b=[metric(curr[k],mode,what) for k in keys]
        gained+=sum(i<j for i,j in zip(a,b))
        lost+=sum(i>j for i,j in zip(a,b))
        pairs.append((len(keys),sum(a),sum(b)))
    n,x,y=map(sum,zip(*pairs))
    rng=random.Random(20261216)
    rate=[];delta=[]
    for _ in range(10000):
        total,old,new=map(sum,zip(*rng.choices(pairs,k=len(pairs))))
        if total:
            rate.append(100*new/total)
            delta.append(100*(new-old)/total)
    rate.sort()
    delta.sort()
    return dict(mode=mode,outcome="success" if success else "failure",what=what,n=n,
        baseline=baseline,method=method,base_count=x,method_count=y,
        base_only=lost,method_only=gained,rate_pct=round(100*y/n,2),
        low_pct=round(quantile(rate,.025),2),high_pct=round(quantile(rate,.975),2),
        change_pp=round(100*(y-x)/n,2),low_pp=round(quantile(delta,.025),2),
        high_pp=round(quantile(delta,.975),2),draws=len(rate))


if __name__=="__main__":
    results=[compute(mode,ok,what) for mode in ("strict","broad")
             for ok in (0,1) for what in ("any","before_stop")]
    dump(D/"C_paired_uncertainty.csv",results)
    for r in results:
        print(("{mode} {outcome} {what} {method_count}/{n} {rate_pct} [{low_pct}, {high_pct}] "
               "vs v11 {change_pp} pp [{low_pp}, {high_pp}]").format(**r))

