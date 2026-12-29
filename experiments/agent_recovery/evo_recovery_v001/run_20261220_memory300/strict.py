"""OpenNav-100. No temporal records or free access to earlier RGB in recovery."""
from copy import deepcopy
from launch import (os, sys, signal, terminate, full, h, HERE, MODEL, EFFORT, mask, Path,
                    local_server, urlsplit, check_gpu, SimpleNamespace, shutil, subprocess,
                    spawn, close)


def policy():
    v=h.configure('responses',MODEL,EFFORT)
    b=v.base
    v.SolEpisode.version+='-no-temporal-v2'
    b.TOOLS=deepcopy(b.TOOLS)
    for spec in b.TOOLS:
        if spec['name']=='observe':
            spec['description']=('Empty frames returns the current view and selected branch/progress evidence. '
                'Explicit frames must be current or listed in available_frames (max 8).')
        elif spec['name']=='memory':
            spec['description']='Read spatial and progress memory only. Past interpretations may be wrong.'
    b.PROMPT=b.PROMPT.replace("this route's memory and earlier views","available branch and progress evidence")
    return v


def install(b):
    mask.install(b,'temporal')
    class Restricted(b.Alarm):
        def allowed(self):
            m=self.ep.monitor.memory
            ids={self.t.frame,*m['progress']['proof']}
            for f in m['spatial']:
                ids.add(f['at'])
                if f['choice']:
                    ids.add(f['via'])
            return sorted(i for i in ids if type(i) is int and 0<=i<=self.t.frame)

        def state(self):
            result=super().state()
            result['available_frames']=self.allowed()
            return result

        def dispatch(self,name,args):
            if name=='observe' and self.final is None:
                allowed=self.allowed()
                ids=args['frames']
                if not ids:
                    m=self.ep.monitor.memory
                    ids=[self.t.frame]
                    if m['spatial']:
                        f=m['spatial'][-1]
                        ids.append(f['at'])
                        if f['choice']:
                            ids.append(f['via'])
                    ids.extend(m['progress']['proof'][-1:])
                    ids=list(dict.fromkeys(ids))
                if any(type(i) is not int or i not in allowed for i in ids):
                    raise ValueError(f'Only current and spatial/progress evidence frames available: {allowed}')
                return self.state(),self.images(ids)
            # move retains immediate feedback from the actions executed in this call.
            return super().dispatch(name,args)
    b.Alarm=Restricted


def prepare(ids,attempt,workers):
    name=HERE.name+('_temporal' if not attempt else '_fill_temporal_'+str(attempt))
    os.environ['RECOVERY_API_KEY']='offline-config-only'
    try:
        args=SimpleNamespace(backend='responses',model=MODEL,effort=EFFORT,ids=ids,
                             gpus=workers[:len(ids)],supervisor_gpu=0,run_id=name)
        root,cfg=h.prepare(args)
        v=policy()
        full.update(root/'policy.json',dict(prompt=v.base.PROMPT,tools=v.base.TOOLS))
        v.base.TOOLS=deepcopy(h.CONTRACT['tools'])
        cfg.update(policy=v.SolEpisode.version,layer='temporal',label='福利分组2',rgb='current+proof+fork')
    finally:
        os.environ.pop('RECOVERY_API_KEY',None)
    for name in ('launch.py','mask.py','strict.py'):
        cfg['source'][str((HERE/name).relative_to(h.ROOT))]=full.digest(HERE/name)
        shutil.copyfile(HERE/name,root/'source'/name)
    full.update(root/'launch.json',cfg)
    return root


def pool(root, key):
    cfg = full.read(root/'launch.json')
    jobs = []
    service = root/'service'
    try:
        for gpu in cfg['workers']:
            env = h.model_environment('streamvln',gpu)
            env['CUDA_VISIBLE_DEVICES'] = subprocess.check_output(
                ['nvidia-smi','-i',str(gpu),'--query-gpu=uuid','--format=csv,noheader'], text=True).strip()
            with (root/f'gpu{gpu}.log').open('xb') as log:
                spawn([str(h.model_python('streamvln')), '-Bu', __file__, 'worker', str(root), str(gpu)],
                      key,jobs,env=env,cwd=h.model_root('streamvln'),stdout=log,stderr=subprocess.STDOUT)
        codes=[p.wait() for p in jobs]
    finally:
        close(jobs)
    wanted=set(cfg['ids'])
    scored={f.parent.name[8:] for f in (root/'episodes').glob('*/scored.json')}
    full.update(root/'exit.json',dict(utc=full.now(),codes=codes,scored=len(scored),
              missing=sorted(wanted-scored),complete=not any(codes) and scored==wanted))
    print(full.now(),root.name,codes,len(scored))
    if not scored and any(codes):
        raise RuntimeError('All workers failed before scoring')


def worker(root,gpu,key):
    cfg = full.read(root/'launch.json')
    assert cfg['isolation']=={'responses':h.connection('responses')}
    assert (cfg['backend'],cfg['model'],cfg['effort']) == ('responses', MODEL, EFFORT)
    full.OUT,full.SERVICE = root,root/'service'
    def configure():
        # The local Qwen reader has already started without the recovery key.
        os.environ['RECOVERY_API_KEY']=key
        v=policy()
        install(v.base)
        return v
    full.policy=configure
    full.read_counter=lambda:None
    full.navigate(gpu)



def main(key):
    workers=[4,6]
    for gpu in workers:
        check_gpu(gpu,30000)
    check_gpu(0,37000)
    ids=h.BASE['ids']
    assert len(set(ids))==100
    root=prepare(ids,0,workers)
    print(full.now(),'strict temporal starting',len(ids))
    with local_server(0,'route53-qwen27b',root/'service',max_seqs=14,
                      kv_bytes=5*1024**3,eager_read=True) as url:
        for attempt in range(4):
            if attempt:
                root=prepare(ids,attempt,workers)
            (root/'service'/'port').write_text(str(urlsplit(url).port))
            print(full.now(),root.name,'ready')
            try:
                pool(root,key)
            except RuntimeError:
                if not (root/'exit.json').exists():
                    raise
            ids=full.read(root/'exit.json')['missing']
            if not ids:
                return
    raise RuntimeError(f'Missing {ids}')


if __name__=='__main__':
    signal.signal(signal.SIGTERM,terminate)
    key=sys.stdin.readline().strip()
    if not key: raise ValueError('Expected credential on stdin')
    if sys.argv[1]=='worker':
        worker(Path(sys.argv[2]),int(sys.argv[3]),key)
    else:
        main(key)
