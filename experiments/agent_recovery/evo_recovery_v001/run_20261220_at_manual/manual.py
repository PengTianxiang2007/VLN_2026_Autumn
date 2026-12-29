"""Spatial-AT + MemoryBank 说明版. Isolated tool documentation for the AT-only spatial T2 harness."""
from pathlib import Path
import os, sys, time, signal, subprocess, shutil
from types import SimpleNamespace
from urllib.parse import urlsplit

HERE=Path(__file__).resolve().parent
SHARED=HERE.parent/'run_20261220_memory300'
sys.path.insert(0,str(SHARED))
import launch as l
import repair, fork_at

h,full=l.h,l.full
LABEL='Spatial-AT + MemoryBank 说明版'
GROUP=sys.argv[1]
COHORTS={n+'_'+GROUP:b for n,b in [('opennav100','opennav100'),('extra200','r2r')]}
BASE=h.BASE.copy()
original=h.configure


def configure(*args,**kwargs):
    v=original(*args,**kwargs)
    v.SolEpisode.version+='-spatial-at-manual-v1'
    return v


def register():
    assert h.modes.base.TOOLS==h.CONTRACT['tools']
    for tools in (h.modes.base.TOOLS,h.CONTRACT['tools']):
        for spec in tools:
            if spec['name'] in ('memory','observe'):
                spec['description']=(HERE/(spec['name']+'.txt')).read_text().strip()
    h.configure=configure
    fork_at.f.policy=lambda layer: configure('responses',l.MODEL,l.EFFORT)
    fork_at.f.install=fork_at.install


def pending(name):
    ids=(HERE/(name+'.txt')).read_text().split()
    done={p.parent.name[8:] for root in h.OUTPUT.glob(HERE.name+'_'+name+'_*')
          for p in root.glob('episodes/episode-*/scored.json')}
    return [i for i in ids if i not in done]


def prepare(name,ids,card,workers):
    path=HERE/(name+'.txt')
    h.BASE=dict(BASE,ids=path.read_text().split(),benchmark=COHORTS[name],manifest_sha256=full.digest(path))
    run_id=HERE.name+'_'+name+'_'+str(time.time_ns())
    args=SimpleNamespace(backend='responses',model=l.MODEL,effort=l.EFFORT,ids=ids,
                         gpus=workers[:len(ids)],supervisor_gpu=card,run_id=run_id)
    os.environ['RECOVERY_API_KEY']='offline-config-only'
    try:
        root,cfg=h.prepare(args)
    finally:
        os.environ.pop('RECOVERY_API_KEY',None)
    for entry in [Path(__file__).resolve(),HERE/'memory.txt',HERE/'observe.txt',path,
                  *(SHARED/f for f in ('launch.py','strict.py','follow.py','mask.py','repair.py','fork_at.py'))]:
        cfg['source'][str(entry.relative_to(h.ROOT))]=full.digest(entry)
        shutil.copyfile(entry,root/'source'/entry.name)
    cfg.update(label=LABEL,api_group='普通分组2',layer='fork_at',spatial_fields=['at'],cohort=name)
    (root/'label.txt').write_text(LABEL+'\n')
    full.update(root/'policy.json',h.CONTRACT)
    full.update(root/'launch.json',cfg)
    return root


def start(root,gpu,key,jobs):
    env=h.model_environment('streamvln',gpu)
    env['CUDA_VISIBLE_DEVICES']=subprocess.check_output(
       ['nvidia-smi','-i',str(gpu),'--query-gpu=uuid','--format=csv,noheader'],text=True).strip()
    with (root/f'restart-{gpu}-{time.time_ns()}.log').open('xb') as log:
        l.spawn([str(h.model_python('streamvln')),'-Bu',str(Path(__file__).resolve()),'worker',str(root),str(gpu)],
                key,jobs,env=env,cwd=h.model_root('streamvln'),stdout=log,stderr=subprocess.STDOUT)
    print(full.now(),'started',gpu,jobs[-1].pid)
    return jobs[-1]


def cards():
    while True:
        free=[]
        for i in {'a':[1,0,4,6],'b':[2,3,5,7]}[GROUP]:
            try:free.append(l.check_gpu(i,30000))
            except RuntimeError:continue
        free.sort(key=lambda x:-x['free_mib'])
        if len(free)>=2 and free[0]['free_mib']>=38000:
            return free[0]['gpu'],[x['gpu'] for x in free[1:4]]
        time.sleep(20)


def main(key):
    repair.start=start
    print(full.now(),LABEL,'普通分组2',[(n,len(pending(n))) for n in COHORTS])
    for cycle in range(5):
        if not any(pending(n) for n in COHORTS):break
        card,workers=cards()
        service=h.OUTPUT/(HERE.name+'_service_'+str(time.time_ns()))
        service.mkdir()
        print(full.now(),'Qwen',card,'StreamVLN',workers)
        try:
            with l.local_server(card,'route53-qwen27b',service,max_seqs=14,
                                kv_bytes=5*1024**3,eager_read=True) as url:
                for name in COHORTS:
                    ids=pending(name)
                    if not ids:continue
                    root=prepare(name,ids,card,workers)
                    (root/'service'/'port').write_text(str(urlsplit(url).port))
                    print(full.now(),root.name,'ready',len(ids))
                    repair.pool(root,key)
        except (RuntimeError,BlockingIOError) as exc:
            print(full.now(),type(exc).__name__,str(exc)[:160])
            time.sleep(20)
    missing={n:pending(n) for n in COHORTS}
    print(full.now(),'missing',missing)
    if any(missing.values()):raise SystemExit(1)


if __name__=='__main__':
    signal.signal(signal.SIGTERM,l.terminate)
    key=sys.stdin.readline().strip()
    if not key:raise ValueError('Missing credential')
    register()
    if sys.argv[1]=='worker':
        repair.worker(Path(sys.argv[2]),int(sys.argv[3]),key)
    else:
        main(key)
