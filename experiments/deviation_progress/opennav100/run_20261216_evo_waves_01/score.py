"""Offline report. Report by expert and count each route/expert at most once."""
import argparse
import csv
import json
import statistics
from collections import Counter
from pathlib import Path

D=Path(__file__).resolve().parent
O=D.parents[3]/"outputs"/D.relative_to(D.parents[2])
REF="run_20261215_moon_mia_01"
LEVELS={"strict":2,"broad":1}


def read(path):
    return json.loads(path.read_bytes())


def dump(path, rows):
    tmp=path.with_suffix(".tmp")
    with tmp.open("w",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    tmp.replace(path)


def inspect(group,version,partial=False):
    with (D.parent/REF/"paired.csv").open(encoding="utf-8-sig") as f:
        labels={r["backbone"]+"-"+r["episode_id"]:r for r in csv.DictReader(f) if r["seed"]=="100"}
    distances=read(O.parent/REF/"distances.json")
    folder=O/version/group
    cases=read(O/(group+".json"))
    assert {c["key"] for c in cases}==set(read(folder/"manifest.json")["keys"])
    result=[]
    for c in cases:
        k=c["key"]
        f=folder/(k+".json")
        if partial and not f.exists():
            continue
        x=read(f)
        assert (x["key"],x["version"],x["group"])==(k,version,group)
        ref=labels[k]
        windows=x["windows"]
        has_stop=c["actions"][-1]==0
        terminal=len(c["actions"])-int(has_stop)
        ds=distances[k]["distances"]
        assert len(ds)==len(c["actions"])+1
        if has_stop:
            assert terminal==windows[-1]["end"] and windows[-1]["stop"]
        else:
            assert terminal==500 and windows[-1]["end"]<=terminal
            assert all(not w["stop"] and not w["stop_level"] for w in windows)
        assert all(w["end"]>prior["end"] for prior,w in zip(windows,windows[1:]))
        assert all(max(w["views"])==w["end"] for w in windows)
        onset=next((t for t,v in enumerate(ds[:terminal+1]) if v>2),None)
        assert (onset is None and not ref["first_over_2m"]) or str(onset)==ref["first_over_2m"]
        row=dict(group=group,version=version,key=k,expert=ref["backbone"],episode=ref["episode_id"],
                 scene=ref["scene"],seed=100,success=int(ref["success"]),spl=float(ref["spl"]),
                 terminal=terminal,first_over=onset,max_dist=round(max(ds),3),
                 windows=len(windows),calls=x["calls"],new_calls=x["calls"]-x["cached"],
                 elapsed=round(x["elapsed"],2))
        for mode,limit in LEVELS.items():
            hits=[w for w in windows if max(w["route_level"],w["stop_level"])>=limit]
            t=hits[0]["end"] if hits else None
            assert x[mode]==t
            route=next((w["end"] for w in windows if w["route_level"]>=limit),None)
            before=t is not None and (not has_stop or t<terminal)
            row.update({mode:t,mode+"_early":int(before),mode+"_lead":terminal-t if has_stop and before else None,
                        mode+"_route":route,mode+"_stop":int(windows[-1]["stop_level"]>=limit),
                        mode+"_meters":round(ds[t],3) if t is not None else None,
                        mode+"_at_over":int(t is not None and ds[t]>2),
                        mode+"_during":int(any((not has_stop or w["end"]<terminal) and ds[w["end"]]>2 for w in hits)),
                        mode+"_delta":t-onset if t is not None and onset is not None else None})
        assert row["strict"] is None or row["broad"]<=row["strict"]
        result.append(row)
    return result


def summaries(rows):
    assert len({r["key"] for r in rows})==len(rows)
    out=[]
    for expert in ("all","asena","streamvln"):
        data=[r for r in rows if expert=="all" or r["expert"]==expert]
        if not data:
            continue
        ok=[r for r in data if r["success"]]
        fail=[r for r in data if not r["success"]]
        over=[r for r in data if r["first_over"] is not None]
        for mode in LEVELS:
            alarm=lambda subset:sum(r[mode] is not None for r in subset)
            early=lambda subset:sum(r[mode+"_early"] for r in subset)
            lead=[r[mode+"_lead"] for r in fail if r[mode+"_lead"] is not None]
            out.append(dict(group="+".join(sorted({r["group"] for r in data})),
                version="+".join(sorted({r["version"] for r in data})),expert=expert,mode=mode,n=len(data),
                failures=len(fail),fail_alarm=alarm(fail),fail_early=early(fail),fail_at_stop=alarm(fail)-early(fail),
                success=len(ok),success_alarm=alarm(ok),success_early=early(ok),
                success_at_stop=alarm(ok)-early(ok),lead_median=statistics.median(lead) if lead else None,
                ever_over=len(over),first_at_over=sum(r[mode+"_at_over"] for r in data),
                any_early_over=sum(r[mode+"_during"] for r in data),
                success_never_over=sum(r["first_over"] is None for r in ok),
                success_never_over_alarm=alarm([r for r in ok if r["first_over"] is None]),
                fail_ever_over=sum(r["first_over"] is not None for r in fail),
                fail_ever_over_early=early([r for r in fail if r["first_over"] is not None]),
                calls=sum(r["calls"] for r in data),new_calls=sum(r["new_calls"] for r in data),
                windows=sum(r["windows"] for r in data),sr=round(len(ok)/len(data),4),
                spl=round(statistics.mean(r["spl"] for r in data),4)))
    return out


def show(rows,verbose):
    if verbose:
        for r in rows:
            print(r["key"],r["success"],r["terminal"],r["first_over"],r["strict"],r["broad"],
                  r["strict_meters"],r["broad_meters"],r["calls"],r["new_calls"])
    for x in summaries(rows):
        print(("{group} {version} {expert} {mode} n={n} fail={fail_alarm}/{failures} early={fail_early} "
              "ok={success_alarm}/{success} early={success_early} geo={first_at_over}/{ever_over} "
              "early_over={any_early_over} lead={lead_median} calls={calls} new={new_calls} "
              "sr={sr} spl={spl}").format(**x))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("group")
    p.add_argument("versions",nargs="+")
    p.add_argument("--partial",action="store_true")
    p.add_argument("--cases",action="store_true")
    p.add_argument("--save",action="store_true")
    a=p.parse_args()
    if a.save and a.partial:
        p.error("only complete waves can be saved")
    for v in a.versions:
        rows=inspect(a.group,v,a.partial)
        show(rows,a.cases)
        if a.save:
            name=a.group+"_"+v
            dump(D/(name+"_cases.csv"),rows)
            dump(D/(name+"_summary.csv"),summaries(rows))

