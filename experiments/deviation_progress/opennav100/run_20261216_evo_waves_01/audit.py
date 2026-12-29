"""Audit provenance, causal frame boundaries and retry-adjusted request counts."""
import argparse
from collections import Counter,defaultdict
import json
import math
import statistics

from replay import digest,key_for,BASE
from score import D,O,read,dump


def commands(actions):
    return "".join("SFLR"[x] for x in actions)


def check_case(p,case):
    result=read(p)
    windows=result["windows"]
    actions=case["actions"]
    tmax=len(actions)-int(actions[-1]==0)
    frames={w["end"]:w for w in windows}
    assert len(frames)==len(windows)
    count=Counter()
    times=[]
    requests={}
    reviews=[]
    pending=set()
    seen=-1
    for line in p.with_suffix(".jsonl").read_text().splitlines():
        r=json.loads(line)
        if "window" in r:
            reviews.append(r["window"])
            continue
        name=r["job"]
        data=r["data"]
        ids=r["ids"]
        t=r["end"]
        assert t in frames and seen<=t<=tmax
        seen=t
        assert not ({"scene","episode_id","success","spl","distance","pose","seed","capture",
                     "goal_position","reference_locations","terminal","episode","key"} & data.keys())
        if ids:
            assert 1<=len(ids)<=8 and ids==sorted(set(ids)) and 0<=ids[0]<=ids[-1]==t
        else:
            assert name in ("target_room","relation")
        for field in ("instruction","original"):
            if field in data:
                assert data[field]==case["instruction"]
        for field in ("current","end","final"):
            if field in data:
                assert data[field]==t
        if "commands" in data:
            assert data["commands"]==commands(actions[:t])
        if "executed" in data:
            assert data["executed"]==commands(actions[data.get("start",0):t])
        if name=="hypothesis":
            assert data["recent_commands"]==commands(actions[data["recent_start"]:t])
            assert all(s["frame"]<=t and s.get("through",0)<=t for s in data["observations"])
        if name=="movement":
            assert data["start"]==frames[t]["start"] and ids==frames[t]["views"]
            assert data["proposed_stop"]==frames[t]["stop"]==(t<len(actions) and actions[t]==0)
            assert len(data["prior"])<=3 and all(q["frame"]<t for q in data["prior"])
        count["attempts"]+=1
        if "cached_from" in r:
            count["reused"]+=1
        else:
            times.append(r["seconds"])
        if "error" in r:
            count["retries"]+=1
            pending.add((name,t))
            continue
        assert r["finish"]=="stop"
        pending.discard((name,t))
        count[name]+=1
        if name=="movement":
            assert json.loads(r["raw"])==frames[t]["read"]
        sig=key_for(name,t,r["prompt"],data,ids)
        requests[sig]=json.loads(r["raw"])
    assert not pending
    assert count["attempts"]==result["calls"]
    assert count["reused"]==result["cached"]
    assert count["movement"]==len(windows) and reviews==windows
    assert count["endpoint"]==int(actions[-1]==0)
    return count,times,requests,result["elapsed"]


def stats(group,v,items):
    counts=sum((s[0] for s in items),Counter())
    latencies=sorted(z for s in items for z in s[1])
    return dict(group=group,version=v,n=len(items),attempts=counts["attempts"],
        actual=len(latencies),reused=counts["reused"],retries=counts["retries"],
        movements=counts["movement"],stop_proposals=counts["endpoint"],
        room=sum(counts[j] for j in ("place","relation","target_room")),
        branch=sum(counts[j] for j in ("hypothesis","trace_event")),
        terminal_reviews=sum(counts[j] for j in ("endpoint","proximity","final_review","boundary",
                                                   "turn_order","spatial","local_area")),
        trend=sum(counts[j] for j in ("trend","wait_review","visible_now")),
        request_p50_s=round(statistics.median(latencies),2) if latencies else None,
        request_p95_s=round(latencies[math.ceil(0.95*len(latencies))-1],2) if latencies else None,
        route_p50_s=round(statistics.median(s[3] for s in items),2))


def main():
    p=argparse.ArgumentParser()
    p.add_argument("groups")
    p.add_argument("--save",action="store_true")
    args=p.parse_args()
    groups=args.groups.split(",")
    lock=read(D/"candidate.json")
    for name,h in lock["sources"].items():
        assert digest((BASE if name=="methods.py" else D/name).read_bytes())==h
    versions=[lock["version"],*lock["ablations"],lock["baseline"]]
    data=[];overlaps=[];seen=set()
    for group in groups:
        raw=(O/(group+".json")).read_bytes()
        cases=json.loads(raw)
        assert not seen.intersection(r["key"] for r in cases)
        seen.update(r["key"] for r in cases)
        all_records={}
        for v in versions:
            folder=O/v/group
            m=read(folder/"manifest.json")
            assert m["inputs"]==digest(raw) and m["model"]==lock["served_name"]
            assert set(m["keys"])=={r["key"] for r in cases}
            for f,h in m["sources"].items():
                old=(v=="v11" and group in ("A","B") and f=="replay.py")
                assert (lock["early_v11_AB_runner"] if old else lock["sources"][f])==h
                assert digest((folder/f).read_bytes())==h
            records=[check_case(folder/(c["key"]+".json"),c) for c in cases]
            result=stats(group,v,records)
            assert sum(result[k] for k in ("movements","room","branch","terminal_reviews","trend","retries"))==result["attempts"]
            print(group,v,len(records),"full",result["attempts"],"new",result["actual"],"retried",result["retries"])
            data.append(result)
            all_records[v]=records
        for v in versions[1:]:
            counts=Counter()
            for main,other in zip(all_records[versions[0]],all_records[v]):
                a,b=main[2],other[2]
                common=a.keys()&b.keys()
                counts["both"]+=len(common)
                counts["candidate_only"]+=len(a)-len(common)
                counts["other_only"]+=len(b)-len(common)
                counts["different_response"]+=sum(a[x]!=b[x] for x in common)
                for u,vv in ((a,b),(b,a)):
                    counts["nonidentical_primary"]+=sum(json.loads(x)[0]=="movement" and
                        (x not in vv or u[x]!=vv[x]) for x in u)
            overlaps.append(dict(group=group,candidate=versions[0],other=v,**counts))
            print(group,v,dict(counts))
    if args.save:
        stem="-".join(groups)
        dump(D/(stem+"_requests.csv"),data)
        dump(D/(stem+"_overlap.csv"),overlaps)


if __name__=="__main__":
    main()

