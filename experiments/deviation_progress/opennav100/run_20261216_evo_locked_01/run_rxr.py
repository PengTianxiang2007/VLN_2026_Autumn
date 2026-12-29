"""Read the reserved English Guide observations from locally archived PNGs.

Uses the locked policy, observation schedule, forward RGB and STOP protocol.
Neither the old supervisors' decisions nor any metrics enter this module.
"""
import base64
import concurrent.futures as cf
from functools import lru_cache
from pathlib import Path
import json
import time

from lock import VERSION, check
from reserve import ROOT, HERE, WAVES, RXR, INDEX, OUT, PREV, TARS, read, sha, stamp, put_once
from replay import ReplayReader, base, module
from rest import windows


def reserve_inputs():
    plan=read(HERE/"reserved.json")
    assert sha((INDEX/"cohort500.json").read_bytes())==plan["cohort_digest"]
    pool={c["key"]:c for c in read(RXR/"cases.json")}
    assert len(pool)==500
    volumes={v["name"]:v for v in read(RXR/"verified.json")}
    sources={name:ref for ref,name in (line.split() for line in (INDEX/"SHA256SUMS").read_text().splitlines())}
    archive={}
    cases=[]
    for row in plan["rxr"]:
        key=row["case"]
        c=pool[key]
        assert str(c["episode_id"])==str(row["episode_id"])
        digest=c.pop("digest")
        assert sha(json.dumps(c,sort_keys=True).encode())==digest
        part=c["part"]
        assert c["tar_sha256"]==volumes[part]["sha256"]==sources[part]
        assert (TARS/part).stat().st_size==volumes[part]["size"]
        assert len(c["frames"])==len(c["actions"])+1
        assert set(c["actions"][:-1]) <= {1,2,3} and c["actions"][-1] in (0,1,2,3)
        assert c["instruction"] and c["instruction"].strip()==c["instruction"]
        archive[key]=(TARS/part,c["frames"],digest)
        cases.append(dict(key=key,actions=c["actions"],instruction=c["instruction"],
                          capture="archive/"+key))
    assert len(cases)==len(archive)==100
    return cases,archive


def load_rgb(index):
    @lru_cache(maxsize=96)
    def image(path):
        k=path.parent.name
        f,locations,_=index[k]
        t=int(path.stem)
        start,size=locations[t]
        with f.open("rb") as archive:
            archive.seek(start)
            data=archive.read(size)
        assert len(data)==size and data.startswith(b"\x89PNG\r\n\x1a\n")
        return "data:image/png;base64," + base64.b64encode(data).decode()
    return image


def run():
    cfg=check()
    group="RxR"
    cases,archive=reserve_inputs()
    folder=OUT/VERSION/group
    folder.mkdir(parents=True,exist_ok=True)
    if not (OUT/"RxR.json").exists():
        put_once(OUT/"RxR.json",cases)
    assert read(OUT/"RxR.json")==cases
    runner=Path(__file__).read_bytes()
    manifest=dict(version=VERSION,group=group,keys=[c["key"] for c in cases],
                  inputs=sha((OUT/"RxR.json").read_bytes()),cache_from=[],
                  model=base.MODEL,locked=sha((HERE/"locked.json").read_bytes()),
                  clients_per_card=cfg["clients_per_card"],reader=sha(runner),
                  archive={k:data[2] for k,data in archive.items()})
    p=folder/"manifest.json"
    if not p.exists():
        (folder/"run_rxr.py").write_bytes(runner)
        put_once(p, dict(manifest,started=stamp()))
    stored=read(p)
    assert all(stored[k]==v for k,v in manifest.items())
    urls=read(PREV/"ports.json")
    assert set(urls)=={"4","6"}
    base.image=load_rgb(archive)
    base.times=windows
    policy=module(WAVES/(VERSION+".py"),VERSION).run

    def trial(card,c):
        key=c["key"]
        log=folder/(key+".jsonl")
        if log.is_file():
            log.rename(log.with_suffix(".partial."+str(time.time_ns())))
        reader=ReplayReader(card,urls[card],c,log,[])
        started=time.monotonic()
        observed=[]
        for w in policy(reader):
            assert w["start"]==(observed[-1]["end"] if observed else 0)
            assert w["end"]==reader.end
            base.log(log,dict(window=w))
            observed.append(w)
        assert [(w["start"],w["end"],w["stop"]) for w in observed]==list(windows(c["actions"]))
        assert observed and not reader.cached
        result=dict(key=key,version=VERSION,group=group,gpu=card,windows=observed,calls=reader.calls,
                    cached=reader.cached,elapsed=time.monotonic()-started,ended=stamp())
        for name,threshold in cfg["levels"].items():
            result[name]=next((w["end"] for w in observed
                if max(w["route_level"],w["stop_level"])>=threshold),None)
        base.write(folder/(key+".json"),result)
        print(stamp(),"complete",key,card,reader.calls,flush=True)

    # Length affects only queue assignment, never the policy or eligibility.
    from queue import Queue, Empty
    q=Queue()
    for c in sorted(cases,key=lambda r:-len(r["actions"])):
        if not (folder/(c["key"]+".json")).is_file():
            q.put(c)
    def worker(card):
        while True:
            try:
                case=q.get_nowait()
            except Empty:
                return
            trial(card,case)
    n=cfg["clients_per_card"]
    with cf.ThreadPoolExecutor(max_workers=2*n) as pool:
        jobs=[pool.submit(worker,card) for _ in range(n) for card in ("4","6")]
        for job in jobs:
            job.result()
    assert all((folder/(c["key"]+".json")).exists() for c in cases)
    print(stamp(),"finished; missing []",flush=True)


if __name__=="__main__":
    run()

