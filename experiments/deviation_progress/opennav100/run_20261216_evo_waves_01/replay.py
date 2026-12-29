"""Prefix-only offline replay. No ground-truth files are opened by this entry point."""
import argparse
import concurrent.futures as cf
import hashlib
import importlib.util
import json
import queue
import sys
import time
import traceback
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/"outputs"/HERE.relative_to(ROOT/"experiments")
BASE=HERE.parent/"run_20261216_evo_micro_01"/"methods.py"
ROOT_HASH="b92a01ec779ba39614b5077679f3fa70f78ad0f94ba25ddfd2d53e3742f985eb"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def module(path,name):
    spec=importlib.util.spec_from_file_location(name,path)
    mod=importlib.util.module_from_spec(spec)
    sys.modules[name]=mod
    spec.loader.exec_module(mod)
    return mod


assert digest(BASE.read_bytes())==ROOT_HASH
base=module(BASE,"methods")
base.OUT=OUT


def key_for(job,end,prompt,data,ids):
    return json.dumps([job,end,prompt,data,ids],sort_keys=True)


class ReplayReader(base.Reader):
    def __init__(self,card,url,case,log_file,parents):
        super().__init__(card,url,case,log_file,{})
        self.records={}
        for folder in parents:
            path=folder/log_file.name
            if not path.is_file():
                continue
            for line in path.read_text().splitlines():
                if not line.strip():
                    continue
                r=json.loads(line)
                if "job" in r and "error" not in r and r.get("finish")=="stop":
                    k=key_for(r["job"],r["end"],r["prompt"],r["data"],r["ids"])
                    self.records.setdefault(k,(folder.parent.name,r))

    def ask(self,job,prompt,data,ids,schema):
        if ids:
            assert len(ids)<=8 and ids==sorted(set(ids)) and ids[0]>=0 and ids[-1]==self.end
        pair=self.records.get(key_for(job,self.end,prompt,data,ids))
        if pair:
            version,r=pair
            row=json.loads(r["raw"])
            if row.keys()==schema.keys() and all(row[k] in v.get("enum",[row[k]]) for k,v in schema.items()):
                self.calls+=1
                self.cached+=1
                base.log(self.log,dict(r,cached_from=version))
                return row
        return super().ask(job,prompt,data,ids,schema)


def run(group,version,parents,per_gpu):
    plan_file="long_plan.json" if group=="long" else "plan.json"
    plan=json.loads((HERE/plan_file).read_bytes())["waves"][group]
    blob=(OUT/(group+".json")).read_bytes()
    assert digest(blob)==plan["sha256"]
    cases=json.loads(blob)
    assert len({c["key"] for c in cases})==len(cases)==2*len(plan["ids"])
    assert all(v.startswith("v") and v[1:].isdigit() for v in [version]+parents)
    assert version not in parents
    folder=OUT/version/group
    folder.mkdir(parents=True,exist_ok=True)
    paths=[BASE,Path(__file__)]
    if version=="v11":
        policy=base.v11
    else:
        paths.append(HERE/(version+".py"))
        policy=module(paths[-1],version).run
    sources={p.name:digest(p.read_bytes()) for p in paths}
    run_id=dict(group=group,version=version,model=base.MODEL,inputs=digest(blob),
                sources=sources,cache_from=parents,clients_per_card=per_gpu)
    manifest=folder/"manifest.json"
    if manifest.exists():
        old=json.loads(manifest.read_bytes())
        assert all(old[k]==v for k,v in run_id.items())
    else:
        for p in paths:
            (folder/p.name).write_bytes(p.read_bytes())
        base.write(manifest,dict(run_id,started=base.now(),keys=[r["key"] for r in cases]))
    urls=json.loads((OUT/"ports.json").read_bytes())
    assert set(urls)=={"4","6"}
    tasks=queue.Queue()
    for case in cases:
        if not (folder/(case["key"]+".json")).exists():
            tasks.put(case)
    refs=[OUT/parent/group for parent in parents]
    def worker(card):
        while True:
            try:
                case=tasks.get_nowait()
            except queue.Empty:
                return
            name=case["key"]
            print(base.now(),"start",name,card,flush=True)
            path=folder/(name+".jsonl")
            try:
                if path.is_file():
                    path.rename(path.with_suffix(".partial."+str(time.time_ns())))
                reader=ReplayReader(card,urls[card],case,path,refs)
                windows=[]
                start=time.monotonic()
                for w in policy(reader):
                    assert w["end"]==reader.end and w["start"]==(windows[-1]["end"] if windows else 0)
                    assert w["stop"]==(case["actions"][reader.end]==0)
                    base.log(path,dict(window=w))
                    windows.append(w)
                assert windows[-1]["stop"] and windows[-1]["end"]==len(case["actions"])-1
                result=dict(key=name,group=group,version=version,gpu=card,windows=windows,
                            elapsed=time.monotonic()-start,calls=reader.calls,cached=reader.cached,ended=base.now())
                for label,limit in (("strict",2),("broad",1)):
                    result[label]=next((r["end"] for r in windows if max(r["route_level"],r["stop_level"])>=limit),None)
                base.write(folder/(name+".json"),result)
                print(base.now(),"done",name,card,reader.calls,reader.cached,result["strict"],result["broad"],flush=True)
            except Exception:
                print(base.now(),"error",name,flush=True)
                traceback.print_exc()
    with cf.ThreadPoolExecutor(2*per_gpu) as pool:
        jobs=[pool.submit(worker,card) for _ in range(per_gpu) for card in ("4","6")]
        for j in jobs:
            j.result()
    missing=[r["key"] for r in cases if not (folder/(r["key"]+".json")).exists()]
    print(base.now(),"finished; missing",missing,flush=True)
    if missing:
        raise SystemExit(1)


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("group",choices=["A","B","C","stress","long"])
    ap.add_argument("version")
    ap.add_argument("--reuse",nargs="*",default=[])
    ap.add_argument("--clients",type=int,choices=[1,2,3],default=3)
    opts=ap.parse_args()
    run(opts.group,opts.version,opts.reuse,opts.clients)
