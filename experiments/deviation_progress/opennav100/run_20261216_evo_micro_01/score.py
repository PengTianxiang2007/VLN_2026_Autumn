"""Join only finished results to frozen, offline navigation metrics after inference."""
import argparse
import csv
import hashlib
import json
import statistics
from pathlib import Path

D=Path(__file__).resolve().parent
O=D.parents[3]/"outputs"/D.relative_to(D.parents[2])
A="run_20261215_moon_mia_01"


def dump(name,rows):
    if not rows:
        return
    with (D/name).open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def summarize(version,group):
    split=json.loads((O/"inputs.json").read_bytes())
    cases=split[:8] if group=="dev" else split[8:]
    if group=="check":
        cases=json.loads((O/"check_inputs.json").read_bytes())
    with (D.parent/A/"paired.csv").open(encoding="utf-8-sig") as f:
        truth={r["backbone"]+"-"+r["episode_id"]:r for r in csv.DictReader(f) if r["seed"]=="100"}
    dist=json.loads((O.parent/A/"distances.json").read_bytes())
    prior=json.loads((O/"reference.json").read_bytes())
    rows=[]
    for case in cases:
        key=case["key"]
        if version in ("v1","v2"):
            info=prior[key][version]
            if not info:
                continue
            suffix="001" if version=="v1" else "002"
            result=json.loads((O.parent/("run_20261216_evo_v"+suffix+"_01")/"attempts"/info["attempt"]/"result.json").read_bytes())
            assert result["key"]==key
            calls=len(result["calls"])
            cached=calls
            w=result["reviews"]
            end=w[-1]["observed_at"]
            get=lambda e: info[e]
        else:
            folder=O/version/group
            if not (folder/(key+".json")).exists():
                continue
            result=json.loads((folder/(key+".json")).read_bytes())
            assert result["key"]==key
            calls=result["calls"]
            cached=result.get("cached",0)
            w=result["windows"]
            end=w[-1]["end"]
            get=lambda e: result[e]
        d=dist[key]["distances"]
        assert end==len(case["actions"])-1 and len(d)==end+2
        first=next((i for i,x in enumerate(d) if x>2),None)
        strict,broad=get("strict"),get("broad")
        assert strict is None or broad<=strict
        row=dict(version=version,group=group,key=key,seed=100,success=int(truth[key]["success"]),
                 spl=float(truth[key]["spl"]),first_over=first,terminal=end,strict=strict,broad=broad,
                 strict_before_stop=strict is not None and strict<end,
                 broad_before_stop=broad is not None and broad<end,
                 distance_at_strict=round(d[strict],3) if strict is not None else None,
                 distance_at_broad=round(d[broad],3) if broad is not None else None,
                 windows=len(w),calls=calls,new_calls=calls-cached,elapsed=round(result["elapsed"],2))
        rows.append(row)
    return rows


def summary(rows):
    out=[]
    for group in ("strict","broad"):
        alarms=[r for r in rows if r[group] is not None]
        out.append(dict(version=rows[0]["version"],sample=rows[0]["group"],criterion=group,n=len(rows),
            failures=sum(1-r["success"] for r in rows),failure_alarm=sum(1-r["success"] for r in alarms),
            successes=sum(r["success"] for r in rows),success_alarm=sum(r["success"] for r in alarms),
            ever_over=sum(r["first_over"] is not None for r in rows),
            first_alarm_over=sum(r["distance_at_"+group]>2 for r in alarms),
            before_stop=sum(r[group+"_before_stop"] for r in rows),
            only_stop=sum(r[group]==r["terminal"] for r in alarms),
            failure_before_stop=sum((not r["success"]) and r[group+"_before_stop"] for r in alarms),
            success_before_stop=sum(r["success"] and r[group+"_before_stop"] for r in alarms),
            calls=sum(r["calls"] for r in rows),
            new_calls=sum(r["new_calls"] for r in rows),
            sr=round(statistics.mean(r["success"] for r in rows),4),
            spl=round(statistics.mean(r["spl"] for r in rows),4)))
    return out


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("versions",nargs="+")
    ap.add_argument("--group",default="dev",choices=["dev","holdout","check","all"])
    ap.add_argument("--save",action="store_true")
    args=ap.parse_args()
    total,results=[],[]
    for v in args.versions:
        sets=["dev","holdout","check"] if args.group=="all" else [args.group]
        rows=[r for subset in sets for r in summarize(v,subset)]
        if len({r["key"] for r in rows})!=len(rows):
            raise RuntimeError("Duplicate trajectory")
        for r in rows:
            print(v,r["key"],r["success"],"over",r["first_over"],"end",r["terminal"],"strict",r["strict"],"broad",r["broad"])
        if not rows:
            continue
        total+=rows
        s=summary(rows)
        for z in s:
            z["sample"]=args.group
        results+=s
        for z in s:
            print(*list(z.values()))
        if args.save:
            assert len(rows)==dict(dev=8,holdout=2,check=8,all=18)[args.group]
    if args.save:
        dump(args.group+"_cases.csv",total)
        dump(args.group+"_summary.csv",results)

