"""Attribute v17 changes without assuming that an additional review is a new sample."""
import argparse
from itertools import product
from paired import load
from score import D, O, LEVELS, REF, dump, read, summaries


MODULES=("path_check","local_check","order_check")


def attribute(group):
    a,b=load(group,"v11"),load(group,"v17")
    assert a.keys()==b.keys()
    dist=read(O.parent/REF/"distances.json")
    # The three checks never alter future model inputs. path_check only runs
    # before STOP. order_check only runs at STOP. local_check affects only STOP.
    masks=list(product([False,True],repeat=len(MODULES)))
    batches={mask:[] for mask in masks}
    for key in a:
        case=read(O/"v17"/group/(key+".json"))
        windows=case["windows"]
        t=a[key]["terminal"]
        ds=dist[key]["distances"]
        n=sum(k in w for w in windows for k in MODULES)
        assert b[key]["calls"]==a[key]["calls"]+n, "inspect retries before attributing calls"
        for mask in masks:
            enabled={k for k,x in zip(MODULES,mask) if x}
            item=dict(a[key])
            item["version"]="v11"+"".join("+"+k.split("_")[0] for k in MODULES if k in enabled)
            item["calls"]+=sum(k in w for w in windows for k in enabled)
            item["new_calls"]=0
            levels=[]
            for w in windows:
                route,stop=w["route_level"],w["stop_level"]
                assert not ("order_check" in w and "path_check" in w)
                for k in MODULES:
                    if k not in enabled and k in w:
                        if k=="local_check":
                            stop=w[k]["previous"]
                        else:
                            route=w[k]["previous"]
                levels.append((w["end"],max(route,stop)))
            for mode,limit in LEVELS.items():
                alarms=[i for i,s in levels if s>=limit]
                first=alarms[0] if alarms else None
                if not enabled:
                    assert first==a[key][mode]
                if len(enabled)==len(MODULES):
                    assert first==b[key][mode]
                early=first is not None and first<t
                item.update({mode:first,mode+"_early":int(early),mode+"_lead":t-first if early else None,
                    mode+"_at_over":int(first is not None and ds[first]>2),
                    mode+"_during":int(any(i<t and ds[i]>2 for i in alarms))})
            batches[mask].append(item)
    return batches


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("groups",help="one group or comma-delimited list")
    p.add_argument("--save",action="store_true")
    opts=p.parse_args()
    groups=opts.groups.split(",")
    sets=[attribute(g) for g in groups]
    stats=[]
    for mask in sets[0]:
        rows=[row for part in sets for row in part[mask]]
        summary=summaries(rows)
        stats.extend(summary)
        s,w=summary[:2]
        print(s["version"],s["calls"],"strict fail/early/success",s["fail_alarm"],s["fail_early"],s["success_alarm"],
              "broad",w["fail_alarm"],w["fail_early"],w["success_alarm"])
    if opts.save:
        dump(D/("-".join(groups)+"_v17_ablation.csv"),stats)

