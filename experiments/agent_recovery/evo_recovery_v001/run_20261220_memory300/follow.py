"""Run strict spatial and progress ablations after temporal."""
import time
from copy import deepcopy
from launch import (os, sys, signal, terminate, full, h, HERE, MODEL, EFFORT, Path,
                    local_server, urlsplit, check_gpu, SimpleNamespace, shutil, subprocess,
                    spawn, close)

LAYERS=('temporal','spatial','progress')
CONTROL='run_20261219_stream_t2_codebot_sol_high_02b'


def project(m,layer):
    assert layer in ('spatial','progress')
    out={k:deepcopy(m[k]) for k in ('capture','handoffs','unreviewed') if k in m}
    out['temporal']=[]
    # Free-form facts can include both branch decisions and completed requirements.
    for row in m['temporal']:
        keys=['start','end','stop','executed','views','observed_at','decided_at','during_recovery']
        if layer=='spatial':
            keys+=['proof','approach_views']
        else:
            keys+=['forks']
        if layer=='spatial' or not row['stop']:
            keys+=['alarm','verdict','reason']
        out['temporal'].append({k:deepcopy(row[k]) for k in keys if k in row})
    if layer=='progress':
        out['spatial']=deepcopy(m['spatial'])
    else:
        p=m['progress']
        out['progress']={k:deepcopy(p[k]) for k in ('instruction','goals','proof','current')}
        if p.get('arrival'):
            out['progress']['arrival']={k:p['arrival'][k] for k in
                ('frame','verdict','stage','assessment','views','approach_views') if k in p['arrival']}
    return out


def install(b,layer):
    class Removed(b.Alarm):
        def state(self):
            state=super().state()
            m=project(self.ep.monitor.memory,layer)
            state['last_checks']=m['temporal'][-2:]
            state['prior_recoveries']=[pair[:2] for pair in state['prior_recoveries']]
            if layer=='progress':
                for k in ('goals','proof','arrival'):
                    state.pop(k,None)
            else:
                state['arrival']=m['progress'].get('arrival')
            return state

        def dispatch(self,name,args):
            if self.final is None and name=='observe' and not args['frames']:
                m=project(self.ep.monitor.memory,layer)
                m.setdefault('progress',{'proof':[]})
                m.setdefault('spatial',[])
                for row in m['temporal']:
                    row['fact']=''
                return self.state(),self.images(b.evidence_views(m,self.t.frame,self.moves))
            result,images=super().dispatch(name,args)
            if name=='memory' and 'memory' in result:
                result['memory']=project(result['memory'],layer)
            return result,images
    b.Alarm=Removed


def policy(layer):
    v=h.configure('responses',MODEL,EFFORT)
    if layer=='control':
        return v
    b=v.base
    v.SolEpisode.version+='-no-'+layer+'-v2'
    b.TOOLS=deepcopy(b.TOOLS)
    retained='progress' if layer=='spatial' else 'spatial'
    for spec in b.TOOLS:
        if spec['name']=='memory':
            spec['description']=f'Read temporal and {retained} memory plus executed actions. Records can be incomplete.'
    b.PROMPT=b.PROMPT.replace("this route's memory and earlier views","available evidence and earlier views")
    return v


def prepare(layer,ids,workers,card):
    name=HERE.name+'_'+layer
    if layer=='control' or (h.OUTPUT/name).exists():
        name=HERE.name+'_fill_'+layer+'_'+str(time.time_ns())
    os.environ['RECOVERY_API_KEY']='offline-config-only'
    try:
        args=SimpleNamespace(backend='responses',model=MODEL,effort=EFFORT,ids=ids,
                             gpus=workers[:len(ids)],supervisor_gpu=card,run_id=name)
        root,cfg=h.prepare(args)
        if layer=='temporal':
            import strict
            v=strict.policy()
        else:
            v=policy(layer)
        full.update(root/'policy.json',dict(prompt=v.base.PROMPT,tools=v.base.TOOLS))
        v.base.TOOLS=deepcopy(h.CONTRACT['tools'])
        cfg.update(policy=v.SolEpisode.version,layer=layer,label='普通分组2')
    finally:
        os.environ.pop('RECOVERY_API_KEY',None)
    for name in ('launch.py','mask.py','follow.py','repair.py','strict.py'):
        cfg['source'][str((HERE/name).relative_to(h.ROOT))]=full.digest(HERE/name)
        shutil.copyfile(HERE/name,root/'source'/name)
    full.update(root/'launch.json',cfg)
    return root


def pool(root,key):
    from repair import pool as independent
    independent(root,key)


def worker(root,gpu,key):
    cfg = full.read(root/'launch.json')
    assert cfg['isolation']=={'responses':h.connection('responses')}
    assert (cfg['backend'],cfg['model'],cfg['effort']) == ('responses', MODEL, EFFORT)
    full.OUT,full.SERVICE = root,root/'service'
    def configure():
        # The local Qwen reader has already started without the recovery key.
        os.environ['RECOVERY_API_KEY']=key
        v=policy(cfg['layer'])
        if cfg['layer']!='control':
            install(v.base,cfg['layer'])
        return v
    full.policy=configure
    full.read_counter=lambda:None
    full.navigate(gpu)



def missing(layer):
    base=CONTROL if layer=='control' else HERE.name+'_'+layer
    roots=[h.OUTPUT/base,*h.OUTPUT.glob(HERE.name+'_fill_'+layer+'_*')]
    scored={p.parent.name[8:] for root in roots for p in root.glob('episodes/episode-*/scored.json')}
    return [k for k in h.BASE['ids'] if k not in scored]


def cards():
    while True:
        free=[]
        for i in [0,4,6,5,7,1,2,3]:
            try:
                free.append(check_gpu(i,30000))
            except RuntimeError:
                continue
        if len(free)>=3:
            for info in free:
                if info['free_mib']>=37000:
                    return info['gpu'],[g['gpu'] for g in free if g!=info][:3]
        time.sleep(30)


def main(key):
    assert len(set(h.BASE['ids']))==100
    print(full.now(),'queued after mem300-strict',[(k,len(missing(k))) for k in LAYERS])
    while subprocess.run(['tmux','-L','peng-vln','has-session','-t','=mem300-strict'],
                         stderr=subprocess.DEVNULL).returncode==0:
        time.sleep(15)
    for cycle in range(4):
        if not any(missing(k) for k in LAYERS):
            break
        card,workers=cards()
        service=h.OUTPUT/(HERE.name+'_service_follow_'+str(time.time_ns()))
        service.mkdir()
        print(full.now(),'starting Qwen',card,'StreamVLN',workers)
        try:
            with local_server(card,'route53-qwen27b',service,max_seqs=14,
                              kv_bytes=5*1024**3,eager_read=True) as url:
                for layer in LAYERS:
                    ids=missing(layer)
                    if not ids:
                        continue
                    root=prepare(layer,ids,workers,card)
                    (root/'service'/'port').write_text(str(urlsplit(url).port))
                    print(full.now(),root.name,'ready',len(ids))
                    try:
                        pool(root,key)
                    except RuntimeError:
                        if not (root/'exit.json').exists():
                            raise
                    subprocess.run([sys.executable,'-B',str(HERE/'efficiency.py')])
        except (RuntimeError,BlockingIOError) as exc:
            print(full.now(),'pool failed',type(exc).__name__,str(exc)[:200])
            time.sleep(30)
    remaining={k:missing(k) for k in LAYERS}
    print(full.now(),'missing',remaining)
    if any(remaining.values()):
        raise SystemExit(1)


if __name__=='__main__':
    signal.signal(signal.SIGTERM,terminate)
    key=sys.stdin.readline().strip()
    if not key: raise ValueError('Expected credential on stdin')
    if sys.argv[1]=='worker':
        worker(Path(sys.argv[2]),int(sys.argv[3]),key)
    else:
        main(key)
