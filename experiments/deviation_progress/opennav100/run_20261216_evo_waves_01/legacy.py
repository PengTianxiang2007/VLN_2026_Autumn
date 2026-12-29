"""Post-hoc comparison with the December 13 Qwen monitor. Never used for replay."""
import argparse
from collections import Counter
import csv
import json
import statistics

from diagnostic import combined
from score import D,O,REF,read,dump


def history(row,reference,distances):
    key=row["key"]
    path=O.parent/("run_20261213_"+row["expert"]+"_replay_01")/row["episode"]
    done=read(path/"done.json")
    ref=reference[key]
    assert int(done["seed"])==row["seed"]==100
    assert int(done["success"])==row["success"]
    assert abs(float(done["spl"])-row["spl"])<1e-5
    assert int(done["frames"])==int(ref["steps"])+1
    p=path/done["attempt"]/"qwen_supervision"/"events.jsonl"
    counts=Counter()
    first=None
    for line in p.read_text().splitlines():
        event=json.loads(line)
        counts[event["kind"]]+=1
        if event["kind"]=="verdict" and event["deviated"] and first is None:
            first=event
    assert bool(first)==bool(ref["qwen"])==bool(int(done["alarm"]))
    out=dict(key=key,expert=row["expert"],episode=row["episode"],seed=100,
             success=row["success"],proposed_stop=row["proposed_stop"],end=row["terminal"],
             selections=counts["selection"],dedup=counts["dedup"],judgments=counts["verdict"])
    if first:
        assert first["B"]==int(ref["qwen_node"]) and first["window_end"]==int(ref["qwen"])
        assert first["B"]<=first["window_end"]<=first["robot_frame"]<=int(ref["steps"])
    for name in ("B","window_end","robot_frame"):
        t=first[name] if first else None
        out[name]=t
        out[name+"_meters"]=round(distances[key]["distances"][t],4) if first else None
    return out


def summarize(rows,name,moment,get_time,distances):
    result=[]
    for expert in ("all","asena","streamvln"):
        group=[r for r in rows if expert=="all" or r["expert"]==expert]
        items=[]
        for r in group:
            t=get_time(r)
            stage=("none" if t is None else
                   "early" if not r["proposed_stop"] or t<r["terminal"] else
                   "proposed" if t==r["terminal"] else "executed")
            items.append((r["success"],stage,t is not None and distances[r["key"]]["distances"][t]>2))
        summary=dict(method=name,time=moment,expert=expert,n=len(group))
        for ok,key in ((0,"failure"),(1,"success")):
            events=[s for success,s,over in items if success==ok]
            summary[key]=len(events)
            summary[key+"_alert"]=len(events)-events.count("none")
            for stage in ("early","proposed","executed"):
                summary[key+"_"+stage]=events.count(stage)
        summary["first_over"]=sum(x for _,_,x in items)
        summary["early_over"]=sum(x and s=="early" for _,s,x in items)
        result.append(summary)
    return result


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("groups")
    parser.add_argument("--save",action="store_true")
    args=parser.parse_args()
    groups=args.groups.split(",")
    with (D.parent/REF/"paired.csv").open(encoding="utf-8-sig") as f:
        refs={r["backbone"]+"-"+r["episode_id"]:r for r in csv.DictReader(f) if r["seed"]=="100"}
    distances=read(O.parent/REF/"distances.json")
    cohort=combined(groups,"v31")
    old={r["key"]:history(r,refs,distances) for r in cohort}
    result=[]
    for moment in ("B","window_end","robot_frame"):
        result+=summarize(cohort,"2026-12-13",moment,lambda r:old[r["key"]][moment],distances)
    for v in ("v11","v30","v31"):
        rows=combined(groups,v)
        for m in ("strict","broad"):
            result+=summarize(rows,v+"_"+m,"window_end",lambda r:r[m],distances)
            for r in rows:
                old[r["key"]][v+"_"+m]=r[m]
    lag=[r["robot_frame"]-r["window_end"] for r in old.values() if r["B"] is not None]
    print("old alarms",len(lag),"positive lag",sum(t>0 for t in lag),
          "median lag",statistics.median(lag) if lag else None)
    for item in result:
        if item["expert"]=="all":
            print(("{method} {time} failure {failure_alert}/{failure} early {failure_early} proposed "
                   "{failure_proposed} after {failure_executed}, success {success_alert}/{success} "
                   "early {success_early} proposed {success_proposed} after {success_executed}, "
                   "first over {first_over} early over {early_over}").format(**item))
    if args.save:
        stem="-".join(groups)+"_legacy"
        dump(D/(stem+"_cases.csv"),list(old.values()))
        dump(D/(stem+"_summary.csv"),result)


if __name__=="__main__":
    main()

