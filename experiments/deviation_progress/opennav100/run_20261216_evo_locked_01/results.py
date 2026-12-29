"""Score only a complete, single-pass test cohort. No partial performance reports."""
import argparse
from collections import Counter, defaultdict
import csv
import statistics
import math
from lock import check, VERSION
from reserve import HERE, OUT, WAVES, RXR, read, sha
from score import dump, LEVELS, summaries, REF
from audit import check_case
from rest import windows as time_windows


def reference(group):
    if group == "C":
        src = WAVES.parent / REF / "paired.csv"
        with src.open(encoding="utf-8-sig") as f:
            raw = {r["backbone"] + "-" + r["episode_id"]:r for r in csv.DictReader(f) if r["seed"]=="100"}
        positions = read(OUT.parent / REF / "distances.json")
        return {k:dict(expert=r["backbone"],scene=r["scene"],episode=r["episode_id"],
                       success=int(r["success"]),spl=float(r["spl"]),
                       distances=positions[k]["distances"]) for k,r in raw.items()}
    src = WAVES.parent.parent / "rxr500" / REF / "paired.csv"
    with src.open(encoding="utf-8-sig") as f:
        raw = {r["case"]:r for r in csv.DictReader(f)}
    positions = read(RXR / "distances.json")
    cohort = {r["case"]:r for r in read(HERE / "reserved.json")["rxr"]}
    result = {}
    for k,m in cohort.items():
        r = raw[k]
        assert r["episode_id"]==str(m["episode_id"]) and r["scene_id"]==m["scene"]
        assert r["trajectory_id"]==str(m["trajectory_id"])
        result[k] = dict(expert="streamvln",scene=m["scene"],episode=r["episode_id"],
               success=int(float(r["success"])) if r["success"] else None,
               spl=float(r["spl"]) if r["spl"] else None,distances=positions[k])
    return result


def observations(group):
    lock = check()
    folder = OUT / VERSION / group
    manifest = read(folder / "manifest.json")
    raw = OUT / (group+".json")
    assert manifest["inputs"]==sha(raw.read_bytes()) and manifest["version"]==VERSION
    assert not manifest.get("cache_from")
    selection = read(HERE/"reserved.json")
    if group=="C":
        assert manifest["inputs"]==selection["c_digest"]
        expected = {b+"-"+n for b in ("asena","streamvln") for n in selection["c_ids"]}
    else:
        expected = {r["case"] for r in selection["rxr"]}
    cases = read(raw)
    assert len(cases)==len(expected) and expected==set(manifest["keys"])=={c["key"] for c in cases}
    assert manifest["started"] >= lock["locked"]
    files = {c["key"]:folder/(c["key"]+".json") for c in cases}
    missing = sum(not p.exists() for p in files.values())
    if missing:
        raise SystemExit(f"{missing} unfinished test trajectories, no scoring")
    requests = Counter()
    times = []
    elapsed = []
    output = []
    for c in cases:
        p = files[c["key"]]
        d = read(p)
        assert (d["version"],d["key"],d["group"])==(VERSION,c["key"],group)
        a = c["actions"]
        assert all(x in (1,2,3) for x in a[:-1])
        assert list(time_windows(a)) == [(w["start"],w["end"],w["stop"]) for w in d["windows"]]
        assert all(0<=w[k]<=2 for w in d["windows"] for k in ("route_level","stop_level"))
        counts,latency,_,duration=check_case(p,c)
        assert not counts["reused"] and not d["cached"]
        assert counts["segment_progress"]==sum("segment" in w for w in d["windows"])
        assert counts["neighborhood"]==sum("neighborhood" in w for w in d["windows"])
        requests.update(counts)
        times.extend(latency)
        elapsed.append(duration)
        output.append((c,d))
    assert requests["attempts"]==len(times)
    timing = dict(group=group,complete=len(output),calls=len(times),
                  model_responses=len(times)-requests["retries"],retries=requests["retries"],
                  reused=requests["reused"],calls_per_route=round(len(times)/len(cases),2),
                  request_p50=round(statistics.median(times),2),
                  request_p95=round(sorted(times)[math.ceil(len(times)*.95)-1],2),
                  route_p50=round(statistics.median(elapsed),2),
                  route_p95=round(sorted(elapsed)[math.ceil(len(elapsed)*.95)-1],2),
                  started=manifest["started"],finished=max(d["ended"] for _,d in output))
    return output,timing,requests


def assemble(group, outputs, targets):
    rows=[]
    for case,d in outputs:
        k = case["key"]
        a = case["actions"]
        stop = a[-1]==0
        last = len(a)-int(stop)
        t=targets[k]
        dist=t["distances"]
        assert len(dist)==len(a)+1
        assert t["success"] in (0,1,None)
        if t["success"] is not None:
            assert t["spl"] is not None and 0<=t["spl"]<=1
        positions=[i for i,x in enumerate(dist[:last+1]) if x is not None and x>2]
        regular=[w for w in d["windows"] if not w["stop"]]
        first_eligible=next((w["end"] for w in regular if dist[w["end"]]>2),None)
        row=dict(group=group,version=VERSION,key=k,expert=t["expert"],episode=t["episode"],
                 scene=t["scene"],seed=100,success=t["success"],spl=t["spl"],proposed_stop=int(stop),
                 terminal=last,first_over=positions[0] if positions else None,first_eligible=first_eligible,
                 windows=len(d["windows"]),calls=d["calls"],new_calls=d["calls"],elapsed=round(d["elapsed"],3))
        for label,cut in LEVELS.items():
            alarms = [w for w in d["windows"] if max(w["route_level"],w["stop_level"])>=cut]
            first = alarms[0]["end"] if alarms else None
            assert d[label]==first
            early = bool(alarms) and not alarms[0]["stop"]
            active = next((w["end"] for w in alarms if not w["stop"] and dist[w["end"]]>2),None)
            row.update({label:first,label+"_early":int(early),
                        label+"_lead":last-first if stop and early else None,
                        label+"_at_over":int(first is not None and dist[first]>2),
                        label+"_during":int(active is not None),
                        label+"_early_over":int(early and dist[first]>2),
                        label+"_meters":round(dist[first],3) if first is not None else None,
                        label+"_motion_at_over":active})
        assert row["strict"] is None or (row["broad"] is not None and row["broad"]<=row["strict"])
        rows.append(row)
    return rows


def scores(rows):
    usable=[r for r in rows if r["success"] is not None]
    for s in summaries(usable):
        expert=s["expert"]
        data=[r for r in usable if expert in ("all",r["expert"])]
        skipped=[r for r in rows if expert in ("all",r["expert"]) and r["success"] is None]
        m=s["mode"]
        s.update(unscored=len(skipped),unscored_alerts=sum(r[m] is not None for r in skipped),
                 n_routes=len(set(r["episode"] for r in data)),n_scenes=len(set(r["scene"] for r in data)),
                 n_stops=sum(r["proposed_stop"] for r in data),alarms=s["fail_alarm"]+s["success_alarm"],
                 early=s["fail_early"]+s["success_early"],
                 early_at_over=sum(r[m+"_early_over"] for r in data),
                 observable=sum(r["first_eligible"] is not None for r in data),
                 failure_coverage_pct=round(100*s["fail_alarm"]/s["failures"],2) if s["failures"] else None,
                 success_alarm_pct=round(100*s["success_alarm"]/s["success"],2) if s["success"] else None,
                 failure_early_pct=round(100*s["fail_early"]/s["failures"],2) if s["failures"] else None,
                 success_early_pct=round(100*s["success_early"]/s["success"],2) if s["success"] else None)
        yield s


def run(group):
    outputs,timing,requests=observations(group)
    data=assemble(group,outputs,reference(group))
    summary=list(scores(data))
    if group=="C":
        counts=Counter(r["episode"] for r in data)
        assert len(counts)==25 and set(counts.values())=={2}
        assert len(data)==50 and all(r["success"] is not None for r in data)
    else:
        assert len(data)==100 and len({r["episode"] for r in data})==100
    dump(HERE/(group+"_cases.csv"),data)
    dump(HERE/(group+"_scores.csv"),summary)
    dump(HERE/(group+"_timing.csv"),[timing])
    dump(HERE/(group+"_requests.csv"),[dict(name=k,count=v) for k,v in sorted(requests.items())])
    print(timing)
    for s in summary:
        print(("{group} {mode} {expert} n={n} unscored={unscored} "
               "fail {fail_alarm}/{failures} ({fail_early} early) success {success_alarm}/{success} "
               "({success_early} early), SR {success}/{n}={sr}, SPL {spl}, "
               "motion over 2m {any_early_over}/{observable}").format(**s))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("group",choices=("C","RxR"))
    run(parser.parse_args().group)

