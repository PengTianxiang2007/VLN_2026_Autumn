"""Finish an unscored RxR ID on a parked lane using its original, verified code."""
import os,runpy,sys
from pathlib import Path
from types import SimpleNamespace

def main():
    root=Path(__file__).resolve().parents[4]
    old=root/'experiments/agent_recovery/api_branch_v001/run_20261230_v3b_rxr_de_01'
    g,tag,lane,q,mode=sys.argv[1:]
    script=old/'handover/pipeline.py'
    sys.argv=[str(script),'--root',str(old),'--worker',tag,'--group',g,'--lane',lane]
    sys.path.insert(0,str(script.parent))
    ctx=runpy.run_path(str(script),run_name='tail_worker')
    job,workers=ctx['job'],ctx['workers']
    out=job.OUT/g
    assert job.ROOT.name=='worker_source'
    job.register(job.HERE/g,out)
    workers.connect=ctx['sessions'].connect=ctx['resolve']
    job.v3b_api_pool.configure(job.CAP)
    workers.PooledAgent=job.routes.Agent
    p=job.read(out/'launch.json')['protocol']
    directory=Path(os.environ['V3B_POOL_RUNTIME'])
    pool=ctx['connect'](directory,'broker')
    ctx['resolve'](directory,tag)
    if mode=='check':return 0
    ids=[i for i in p['ids'] if not (out/'episodes'/i/'scored.json').is_file()]
    if not ids:return 0
    args=SimpleNamespace(group=g,worker=tag,lane=lane,qwen_gpu=int(q))
    cfg=SimpleNamespace(mode='online',ids=ids,**{k:p[k] for k in ('expert','seed','benchmark','budget','max_interventions')})
    return workers.drive(args,out,cfg,p['navigation_prompts'],pool,directory)

if __name__=='__main__':sys.exit(main())
