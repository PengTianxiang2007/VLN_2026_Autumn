"""Separate terminal failure, in-motion evidence and opportunities to observe."""
import argparse
import statistics
from collections import Counter
from paired import load
from score import D,O,REF,LEVELS,read,dump,summaries


def selected(group,version,subgroup=None):
    scores=load(group,version)
    paths={r["key"]:r["actions"] for r in read(O/(group+".json"))}
    for key,r in scores.items():
        if subgroup is not None and r["episode"] not in subgroup:
            continue
        r["proposed_stop"]=int(paths[key][-1]==0)
        yield r


def metrics(rows,distances,label):
    lookup={}
    for r in rows:
        ds=distances[r["key"]]["distances"]
        path=O/r["version"]/r["group"]/(r["key"]+".json")
        w=read(path)["windows"]
        available=[p for p in w if not p["stop"]]
        seen=[p for p in available if ds[p["end"]]>2]
        lookup[r["key"]]=dict(observable=int(bool(seen)),at=seen[0]["end"] if seen else None,
            checks=len(available),positive_checks=len(seen),windows=available,ds=ds)
    out=[]
    for m in summaries(rows):
        group=[r for r in rows if m["expert"] in (r["expert"],"all")]
        is_alarm=lambda r:r[m["mode"]] is not None
        early=lambda r:r[m["mode"]+"_early"]
        ok=[r for r in group if r["success"]]
        fail=[r for r in group if not r["success"]]
        visible=[r for r in group if lookup[r["key"]]["observable"]]
        m["set"]=label
        m["paired_instructions"]=len({r["episode"] for r in group})
        m["scenes"]=len({r["scene"] for r in group})
        m["has_stop"]=sum(r["proposed_stop"] for r in group)
        m["cap_failures"]=sum(1-r["proposed_stop"] for r in fail)
        m["cap_alarm"]=sum(is_alarm(r) for r in fail if not r["proposed_stop"])
        m["alarms"]=sum(is_alarm(r) for r in group)
        m["early"]=sum(early(r) for r in group)
        m["first_early_over"]=sum(early(r) and r[m["mode"]+"_at_over"] for r in group)
        m["observable"]=len(visible)
        m["observable_fail"]=sum(not r["success"] for r in visible)
        m["observable_ok"]=sum(r["success"] for r in visible)
        m["early_over_fail"]=sum(r[m["mode"]+"_during"] for r in fail)
        m["early_over_ok"]=sum(r[m["mode"]+"_during"] for r in ok)
        m["early_ok_never_over"]=sum(early(r) for r in ok if r["first_over"] is None)
        m["motion_windows"]=sum(lookup[r["key"]]["checks"] for r in group)
        m["over_checks"]=sum(lookup[r["key"]]["positive_checks"] for r in group)
        wait=[]
        for r in visible:
            obj=lookup[r["key"]]
            hit=next((p["end"] for p in obj["windows"] if p["route_level"]>=LEVELS[m["mode"]]
                      and obj["ds"][p["end"]]>2),None)
            if hit is not None:
                wait.append(hit-obj["at"])
        assert len(wait)==m["any_early_over"]
        m["delay_from_first_possible_median"]=statistics.median(wait) if wait else None
        m["full_per_route"]=round(m["calls"]/len(group),2)
        out.append(m)
    return out


def combined(groups,v):
    rows=[r for g in groups for r in selected(g,v)]
    assert len({r["key"] for r in rows})==len(rows)
    return rows


def main():
    p=argparse.ArgumentParser()
    p.add_argument("groups")
    p.add_argument("versions",nargs="+")
    p.add_argument("--save",action="store_true")
    args=p.parse_args()
    gs=args.groups.split(",")
    dist=read(O.parent/REF/"distances.json")
    held=set(read(D/"plan.json")["unobserved_scenes"])
    rows=[]
    for v in args.versions:
        cohort=combined(gs,v)
        tag="+".join(gs)
        out=metrics(cohort,dist,tag)
        if gs==["C"]:
            subset=[r for r in cohort if r["episode"] in held]
            assert len(subset)==2*len(held)
            out+=metrics(subset,dist,"C-new-scenes")
        if len(cohort)==200:
            assert len({r['episode'] for r in cohort})==100
            assert all(n==2 for n in Counter(r['episode'] for r in cohort).values())
            assert sum(r['proposed_stop'] for r in cohort)==197
            if args.save:
                dump(D/("all_"+v+"_cases.csv"),cohort)
        for x in out:
            if x["expert"]=="all":
                print(("{set} {version} {mode} n={n} fail {fail_alarm}/{failures} early {fail_early}, "
                       "ok {success_alarm}/{success} early {success_early}, "
                       "first >2m {first_at_over}/{alarms}, early >2m {first_early_over}/{early}, "
                       "any >2m in motion {any_early_over}/{observable} ({early_over_fail}/{observable_fail} fail), "
                       "calls {calls} avg {full_per_route}, SR {sr} SPL {spl}").format(**x))
        rows+=out
    if args.save:
        dump(D/("-".join(gs)+"_"+"_".join(args.versions)+"_diagnostic.csv"),rows)


if __name__=="__main__":
    main()

