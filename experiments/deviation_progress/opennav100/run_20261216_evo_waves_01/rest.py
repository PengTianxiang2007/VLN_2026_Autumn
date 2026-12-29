"""Complete the 100 pairs after selection. End of capture never proposes STOP."""
import argparse
import concurrent.futures as cf
import json
import time
from pathlib import Path

from replay import HERE, OUT, BASE, ReplayReader, base, module, digest

GROUP="rest"
MICRO=OUT.parent/"run_20261216_evo_micro_01"/"v11"
normal_schedule=base.times


def read(path):
    return json.loads(path.read_bytes())


def prepare():
    plan=read(HERE/"plan.json")
    pools=plan["waves"]
    done=[x for g in ("A","B","C") for x in pools[g]["ids"]]
    done+=read(HERE/"long_plan.json")["waves"]["long"]["ids"]
    assert len(done)==len(set(done))==87
    rows=[]
    for g in ("pilot","stress"):
        raw=(OUT/(g+".json")).read_bytes()
        assert digest(raw)==pools[g]["sha256"]
        rows.extend(r for r in json.loads(raw) if r["key"].split("-")[1] not in done)
    ids=sorted({r["key"].split("-")[1] for r in rows})
    keys=[r["key"] for r in rows]
    assert len(ids)==13 and len(set(ids+done))==100
    assert sorted(keys)==sorted(b+"-"+i for b in ("asena","streamvln") for i in ids)
    rows.sort(key=lambda r:-len(r["actions"]))
    caps=[c["key"] for c in rows if c["actions"][-1]!=0]
    assert len(caps)==3
    for c in rows:
        a=c["actions"]
        assert 0 not in a[:-1] and (a[-1]==0 or len(a)==500)
    raw=json.dumps(rows,indent=1).encode()
    lock=dict(ids=ids,n=len(rows),no_stop=caps,sha256=digest(raw),steps=sum(len(c["actions"]) for c in rows))
    with (OUT/(GROUP+".json")).open("xb") as f:
        f.write(raw)
    with (HERE/"rest_plan.json").open("x") as f:
        json.dump(dict(created=base.now(),waves={GROUP:lock}),f,indent=2)
    print(lock)


def windows(actions):
    if actions[-1]==0:
        yield from normal_schedule(actions)
        return
    # Same time boundaries as regular monitoring. Do not add a last short
    # window if the observation stream ends while waiting for another action.
    start=moved=0
    for t,act in enumerate(actions,1):
        assert act in (1,2,3)
        moved+=int(act==1)
        if moved>=5 or (t-start>=12 and moved>0) or t-start>=18:
            yield start,t,False
            start,moved=t,0


def run(v,parents):
    assert all(x.startswith("v") and x[1:].isdigit() for x in [v]+parents)
    assert v not in parents
    inputs=(OUT/(GROUP+".json")).read_bytes()
    spec=read(HERE/"rest_plan.json")["waves"][GROUP]
    assert digest(inputs)==spec["sha256"]
    cases=json.loads(inputs)
    folder=OUT/v/GROUP
    folder.mkdir(parents=True,exist_ok=True)
    sources=[BASE,HERE/"replay.py",Path(__file__)]
    # This process is used only for the remainder, separate from normal replay.
    base.times=windows
    if v=="v11":
        method=base.v11
    else:
        sources.append(HERE/(v+".py"))
        method=module(sources[-1],v).run
    folders=[OUT/p/GROUP for p in parents]+[MICRO/g for g in ("dev","holdout","check")]
    identity=dict(version=v,group=GROUP,inputs=digest(inputs),model=base.MODEL,
        keys=[c["key"] for c in cases],sources={s.name:digest(s.read_bytes()) for s in sources},
        cache_from=[str(p.relative_to(OUT.parent)) for p in folders],clients_per_card=3)
    manifest=folder/"manifest.json"
    if manifest.exists():
        stored=read(manifest)
        assert all(stored[k]==val for k,val in identity.items())
    else:
        for s in sources:
            (folder/s.name).write_bytes(s.read_bytes())
        base.write(manifest,dict(identity,started=base.now()))
    urls=read(OUT/"ports.json")
    assert set(urls)=={"4","6"}

    def replay_one(card,case):
        key=case["key"]
        target=folder/(key+".json")
        if target.exists():
            return
        print(base.now(),"start",key,card,flush=True)
        log=folder/(key+".jsonl")
        if log.exists():
            log.rename(log.with_suffix(".partial."+str(time.time_ns())))
        reader=ReplayReader(card,urls[card],case,log,folders)
        result=[]
        then=time.monotonic()
        for w in method(reader):
            assert w["end"]==reader.end and w["start"]==(result[-1]["end"] if result else 0)
            base.log(log,dict(window=w))
            result.append(w)
        schedule=[(w["start"],w["end"],w["stop"]) for w in result]
        assert schedule==list(windows(case["actions"]))
        assert result[-1]["stop"]==(key not in spec["no_stop"])
        row=dict(key=key,group=GROUP,version=v,gpu=card,windows=result,calls=reader.calls,
                 cached=reader.cached,elapsed=time.monotonic()-then,ended=base.now())
        for level,bound in (("strict",2),("broad",1)):
            row[level]=next((w["end"] for w in result if max(w["route_level"],w["stop_level"])>=bound),None)
        base.write(target,row)
        print(base.now(),"done",key,card,reader.calls,reader.cached,row["strict"],row["broad"],flush=True)

    # Assign the longest captures first and balance the number of actions.
    cards={card:0 for card in urls}
    with cf.ThreadPoolExecutor(3) as four,cf.ThreadPoolExecutor(3) as six:
        pools={"4":four,"6":six}
        jobs=[]
        for case in cases:
            if (folder/(case["key"]+".json")).exists():
                continue
            card=min(cards,key=cards.get)
            cards[card]+=len(case["actions"])
            jobs.append(pools[card].submit(replay_one,card,case))
        for job in jobs:
            job.result()
    assert all((folder/(k+".json")).exists() for k in identity["keys"])
    print(base.now(),"finished; missing []",flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("version",help="prepare once or give a version number such as v11")
    p.add_argument("--reuse",nargs="*",default=[])
    a=p.parse_args()
    if a.version=="prepare":
        prepare()
    else:
        run(a.version,a.reuse)

