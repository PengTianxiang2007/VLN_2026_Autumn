"""Analyze paired offline results. Never imported by the supervisor."""
import argparse
from collections import Counter
import csv
from pathlib import Path
import statistics

from score import D, LEVELS, dump, show, summaries


def load(group,version):
    with (D/f"{group}_{version}_cases.csv").open() as f:
        rows=list(csv.DictReader(f))
    for r in rows:
        for key in r.keys()-{"group","version","key","expert","episode","scene"}:
            r[key]=None if r[key]=="" else (float(r[key]) if key in ("spl","elapsed","max_dist","strict_meters","broad_meters") else int(r[key]))
        assert r["version"]==version and r["group"]==group
    return {r["key"]:r for r in rows}


def changes(a,b):
    assert a.keys()==b.keys()
    for k,x in a.items():
        y=b[k]
        assert all(x[m]==y[m] for m in ("episode","key","scene","seed","first_over","terminal","success","spl"))
        for mode in LEVELS:
            old,new=x[mode],y[mode]
            if old==new:
                continue
            change=("new" if old is None else "removed" if new is None else "earlier" if old>new else "later")
            yield dict(group=x["group"],key=k,success=x["success"],mode=mode,
                       before=x["version"],after=y["version"],change=change,old=old,new=new,
                       first_over=x["first_over"],old_distance=x[mode+"_meters"],new_distance=y[mode+"_meters"],
                       terminal=x["terminal"],old_early=x[mode+"_early"],new_early=y[mode+"_early"])


def compare(groups,base,candidate,save,verbose):
    a={};b={}
    for g in groups:
        for ver,dest in [(base,a),(candidate,b)]:
            piece=load(g,ver)
            assert not piece.keys() & dest.keys()
            dest.update(piece)
    diff=list(changes(a,b))
    if verbose:
        for x in diff:
            print(x["key"],x["success"],x["mode"],x["old"],"->",x["new"],"over",x["first_over"],"T",x["terminal"])
    print("changes by [mode, original success, type]",dict(Counter((r["mode"],r["success"],r["change"]) for r in diff)))
    combined=[]
    for rows in (list(a.values()),list(b.values())):
        stats=summaries(rows)
        combined.extend(stats)
        if verbose:
            show(rows,False)
        else:
            for d in stats[:2]:
                print("{version} {mode} {fail_alarm}/{failures} ({fail_early} early) {success_alarm}/{success} ({success_early} early) {first_at_over}/{ever_over} ({any_early_over} early over) {calls} calls".format(**d))
    if save:
        stem="-".join(groups)+"_"+base+"_"+candidate
        if diff:
            dump(D/(stem+"_changes.csv"),diff)
        dump(D/(stem+"_paired.csv"),combined)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("groups",help="A or A,B or B,C")
    p.add_argument("base")
    p.add_argument("candidate")
    p.add_argument("--save",action="store_true")
    p.add_argument("--verbose",action="store_true")
    o=p.parse_args()
    compare(o.groups.split(","),o.base,o.candidate,o.save,o.verbose)

