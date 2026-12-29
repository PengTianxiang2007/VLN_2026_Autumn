"""Read-only join to hidden outcomes and distances, with per-backbone denominators."""
import csv
import json
from collections import Counter
from statistics import mean,median
from math import ceil
from prepare import HERE,OLD,OUT,CFG,sha


def metrics(xs):
    xs=sorted(xs)
    return dict(mean=mean(xs),median=median(xs),p25=xs[ceil(.25*len(xs))-1],
                p75=xs[ceil(.75*len(xs))-1],p95=xs[ceil(.95*len(xs))-1]) if xs else {}


def write(name, rows):
    if not rows:
        return
    path=OUT/(name+".csv")
    tmp=path.with_suffix(".csv.tmp")
    with tmp.open("w", newline="",encoding="utf-8-sig") as f:
        w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
        w.writeheader()
        w.writerows(rows)
    tmp.replace(path)


def main():
    progress=json.loads((OUT/"progress.json").read_bytes())
    meta=json.loads((HERE/"inputs.json").read_bytes())
    assert meta["source_sha256"]==sha((OLD/"cases.json").read_bytes())
    assert meta["sha256"]==sha((OUT/"cases.json").read_bytes())
    old=HERE.parent/OLD.name
    with (old/"paired.csv").open(encoding="utf-8-sig") as f:
        index={r["backbone"]+"-"+r["episode_id"]:r for r in csv.DictReader(f)}
    distances=json.loads((OLD/"distances.json").read_bytes())
    previous=OUT.parent/"run_20261216_evo_v001_01"
    assert sha((previous/"cases.json").read_bytes())==meta["sha256"]
    v1=json.loads((previous/"progress.json").read_bytes())["done"]
    development=json.loads((OUT/"v001_diagnosis.json").read_bytes())["done"]
    gates=Counter()
    pairs=[]
    rows, costs, stops, memory = [],[],[],[]
    arms = ("strict","broad")
    tables={k:[] for k in arms}
    for key, oldrow in index.items():
        info=progress["done"].get(key)
        base={k:oldrow[k] for k in ("backbone","episode_id","scene","seed","steps","success","spl")}
        if not info:
            rows.append(dict(**base,status="active" if key in progress["active"] else
                             "technical" if key in progress["errors"] else "pending"))
            continue
        path=OUT/"attempts"/info["attempt"]
        obj=json.loads((path/"result.json").read_bytes())
        assert obj["input_sha256"]==meta["sha256"] and obj["key"]==key
        d=distances[key]["distances"]
        assert len(d)==int(base["steps"])+1==obj["frames"]+int(obj["stop"])
        onset=next((i for i,x in enumerate(d) if x>2),None)
        reviews=obj["reviews"]
        assert obj["version"]==CFG["version"]
        gates.update(r["gate"] for r in reviews)
        verdicts=[r["verdict"] for r in reviews]
        last=reviews[-1]
        row=dict(**base,status="done",first_over_2m=onset,has_stop=obj["stop"],
                 diagnosis=key in development, raw_strict=obj["raw_strict"],raw_broad=obj["raw_broad"],
                 qwen=oldrow["qwen"],moon=oldrow["moon"],mia=oldrow["mia"])
        stop=dict(**base,terminal_reason=last["reason"],last_verdict=last["verdict"],goal=last["goal"])
        for label in arms:
            alarms=[r for r in reviews if r["alarm_verdict"] in CFG[label]]
            t=alarms[0]["observed_at"] if alarms else None
            assert t==obj[label]
            only=bool(alarms and alarms[0]["reason"]=="stop")
            delta=t-onset if t is not None and onset is not None else None
            tag=("none" if t is None else "never_over" if onset is None else "before" if t<onset
                 else "over" if d[t]>2 else "returned")
            row.update({label:t,label+"_when":tag,label+"_distance":None if t is None else d[t],
                        label+"_delta":delta,label+"_only_stop":only})
            stop[label+"_only_stop"]=only
            if key in v1:
                prev_frame=v1[key][label]
                pairs.append(dict(**base,diagnosis=key in development,criterion=label,v001=prev_frame,
                        raw=obj["raw_"+label],v002=t,added=prev_frame is None and t is not None,
                        removed=prev_frame is not None and t is None,
                        shift=t-prev_frame if prev_frame is not None and t is not None else None))
            tables[label].append(dict(**base,alarm=t is not None,first=t,first_over_2m=onset,
                        distance=row[label+"_distance"],delta_steps=delta,when=tag,stop_only=only,
                        before_stop=t if not only else None,
                        consistent_later=any(r["verdict"]=="consistent" and t is not None
                                             and r["observed_at"]>t for r in reviews)))
        assert obj["strict"] is None or obj["broad"]<=obj["strict"]
        costs_row=dict(**base,gpu=obj["gpu"],seconds=obj["elapsed"],calls=len(obj["calls"]))
        for job in ("split","monitor","verify"):
            calls=[s for j,s in obj["calls"] if j==job]
            costs_row[job+"_calls"]=len(calls)
            costs_row[job+"_seconds"]=sum(calls)
        costs_row["monitor_images"]=sum(map(len,obj["history"]))
        costs.append(costs_row)
        prev=set()
        undo=incomplete=0
        images=0
        with (path/"events.jsonl").open() as f:
            for line in f:
                event=json.loads(line)
                if event["kind"]=="progress":
                    current={r["id"] for r in event["clauses"] if r["status"]=="confirmed"}
                    undo+=len(prev-current)
                    prev=current
                elif event["kind"]=="inference":
                    images+=len(event["frames"])
                elif event["kind"]=="incomplete":
                    incomplete+=1
        costs_row["images"]=images
        costs_row["incomplete"]=incomplete
        memory.append(dict(**base,clauses=obj["clauses"],effective_nodes=len(obj["nodes"]),
                 reviews=len(reviews),ignored_updates=obj["ignored_updates"],revoked=undo,
                 verified=sum(r["verification"] is not None for r in reviews),
                 validated_conflict=sum(r["alarm_verdict"]=="conflict" for r in reviews),
                 validated_uncertain=sum(r["alarm_verdict"]=="uncertain" for r in reviews),
                 history_gt_6=sum(max(ids)-min(ids)>=6 for ids in obj["history"]),
                 uncertain=verdicts.count("uncertain"),conflict=verdicts.count("conflict"),
                 uncertain_then_conflict=sum(v=="uncertain" and "conflict" in verdicts[i+1:]
                                             for i,v in enumerate(verdicts)),
                 uncertain_then_consistent=sum(v=="uncertain" and "consistent" in verdicts[i+1:]
                                               for i,v in enumerate(verdicts))))
        stops.append(stop)
        rows.append(row)
    summary=[]
    for name in ("streamvln","asena"):
        group=[r for r in rows if r["backbone"]==name and r["status"]=="done"]
        times=[r["seconds"] for r in costs if r["backbone"]==name]
        if not group:continue
        for label in arms:
            for include in (True,False):
                alarms=[r for r in group if r[label] is not None and (include or not r[label+"_only_stop"])]
                delays=[r[label+"_delta"] for r in alarms if r[label+"_delta"] is not None]
                changes=[r for r in group if r["qwen"]!=""]
                count=lambda tag:sum(r[label+"_when"]==tag for r in alarms)
                summary.append(dict(backbone=name,criterion=label,include_stop=include,
                    scored=len(group),alarms=len(alarms),failures=sum(r["success"]=="0" for r in group),
                    failure_alarms=sum(r["success"]=="0" for r in alarms),successes=sum(int(r["success"]) for r in group),
                    success_alarms=sum(int(r["success"]) for r in alarms),
                    ever_over_2m=sum(r["first_over_2m"] is not None for r in group),
                    alarm_in_ever_over=len(delays),first_over=count("over"),before=count("before"),
                    returned=count("returned"),never_over=count("never_over"),
                    only_stop=sum(r[label+"_only_stop"] for r in alarms),
                    added_vs_qwen=sum(r["qwen"]=="" for r in alarms),
                    removed_vs_qwen=sum(r not in alarms for r in changes),
                    **{"offset_"+k:v for k,v in metrics(delays).items()},
                    **{"time_"+k:v for k,v in metrics(times).items()}))
    write("gates",[dict(reason=k,windows=v) for k,v in sorted(gates.items())])
    write("v001_pairs",pairs)
    for name,table in dict(paired=rows,summary=summary,memory_analysis=memory,
                           timing=costs,stop_analysis=stops,**tables).items():
        write(name,table)
    print(json.dumps(dict(completed=len(costs),summary=summary),indent=2))


if __name__=="__main__":
    main()
