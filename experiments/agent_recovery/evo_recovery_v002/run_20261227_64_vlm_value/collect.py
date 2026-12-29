"""Two independently reset rollouts per ID. All outcome analysis runs separately."""
from prepare import HERE,ROOT,OUT,BASE,write,object_id,events,sha,read
import argparse
import sys
import os
from pathlib import Path
import tempfile
import tarfile
import time
from types import SimpleNamespace

sys.path.insert(0,str(ROOT))
from scripts.evo_workers import enter,freeze,resident,claim,save,utc
from core.evo_recovery.m192_client import LocalReader
from mechanical import Mechanical

CFG=dict(mode='online',expert='streamvln',benchmark='opennav100',seed=100,
         budget=500,max_interventions=3,max_moves=24)
CARDS=(3,4,5,7)

def protocol():
    common=OUT/'common.json'
    q=read(common)
    assert len(q['ids'])==len(set(q['ids']))==100 and set(q['ids'])==set(q['tapes'])
    assert sha(common)==read(HERE/'sources.json')['common']
    files=[HERE/v for v in ['mechanical.py','prepare.py','collect.py','checks.py','start.sh','serve.py']]
    files += [ROOT/'core/evo_handoff/recovery.py',ROOT/'core/evo_handoff/stream.py',
              ROOT/'core/evo_continuation/reentry.py',ROOT/'scripts/evo_workers.py',
              ROOT/'core/rxr_handoff.py',ROOT/'backbone/streamvln/streamvln/streamvln_eval_rxr.py']
    files+=sorted((ROOT/'core/evo_recovery').glob('*.py'))
    cfg=dict(**CFG,supervisor='Qwen3.8-27B-FP8',monitor='M192',monitor_seed=2,
             cards=list(CARDS),monitor_gpu=1,arms=['B','C'],order='alternate over manifest',
             inputs=sha(common),refs=sha(HERE/'sources.json'),ids=q['ids'],
             code={str(p.relative_to(ROOT)):sha(p) for p in files})
    return cfg,files,q

def seal():
    cfg,files,q=protocol()
    assert all(sha(OUT/'tapes'/(e+'.json'))==q['tapes'][e] for e in q['ids'])
    write(HERE/'design.json',cfg)
    print('sealed',utc(),sha(HERE/'design.json'))

def archive(local,folder,arm,token,events_):
    # Keep the selected images from post-alarm decisions. The original archive supplies all pre-alarm RGB.
    keep=set()
    for r in events_:
        if r['kind']=='inference' and r.get('cached')!='common':keep.update(r['frames'])
        if r['kind']=='adopt':keep.update(r['history']+[r['frame']])
        if r['kind']=='takeover':keep.add(r['frame'])
    dest=folder/f'trace-{arm}-{token}.tar'
    tmp=dest.with_suffix('.part')
    with tarfile.open(tmp,'w') as tar:
        for i in sorted(keep):
            name=f'rgb/{i:04d}.png'
            tar.add(local/name,arcname=name,recursive=False)
    tmp.replace(dest)
    return dict(file=dest.name,frames=sorted(keep),bytes=dest.stat().st_size)

def one(arm,make,expert,online,folder,e,checksum,shared,gpu):
    from mechanical import MatchedReader
    import torch
    tape=OUT/'tapes'/(e+'.json')
    assert sha(tape)==checksum
    reader=MatchedReader(read(tape),online,shared)
    start=utc()
    token=f'{os.getpid()}-{time.time_ns()}'
    with tempfile.TemporaryDirectory(dir='/tmp',prefix='m192-64-') as td:
        p=Path(td)
        assert expert.slots==set(range(3))
        test=Mechanical(p,make(e),expert,reader,SimpleNamespace(**CFG),arm)
        r=test.run()
        assert expert.slots==set(range(3))
        assert r['episode_id']==e and r['seed']==100 and r['budget']==500
        assert r['steps']<=500 and r['takeovers']==len(r['decisions'])<=3
        checked=reader.audit()
        assert r['model_calls']==checked['post_shared']+checked['post_live']+checked['calls']
        assert len(test.trace.rows)==r['steps']+1
        ended=utc()
        hist=events(p)
        data=archive(p,folder,arm,token,hist)
        logs={}
        for filename in ('events.jsonl','memory.json'):
            dest=folder/f'{arm}-{token}-{filename}'
            blob=(p/filename).read_bytes()
            with dest.open('xb') as f:f.write(blob)
            logs[filename]=dict(name=dest.name,sha=sha(dest))
        r.update(arm=arm,started=start,ended=ended,device=gpu,pid=os.getpid(),checked=checked,
            tape=checksum,terminal_hash=test.trace.prefix.hexdigest(),archive=data,logs=logs,
            actions=''.join(s['executed'][0].upper() for s in test.trace.rows[1:]))
        save(folder/(arm+'.json'),r)
        del test
        torch.cuda.empty_cache()
        return r

def compare(a,b):
    assert a['tape']==b['tape']
    for v in ['episode_id','scene','instruction','seed','budget']:assert a[v]==b[v]
    if a['decisions']:
        d=a['decisions'][0]
        y=b['decisions'][0]
        for field in ('prefix','effective_at','mechanical','handoff_at','moves','current_depth','release_prefix'):
            assert d[field]==y[field], (a['episode_id'],field)
        assert a['actions'][:d['handoff_at']]==b['actions'][:d['handoff_at']]
    else:
        assert not b['decisions'] and a['terminal_hash']==b['terminal_hash'] and a['actions']==b['actions']

def run(args):
    assert args.gpu in CARDS and args.service.startswith('service') and args.service.isalnum()
    enter(HERE/'collect.py',args)
    desc=HERE/'design.json'
    cfg,files,common=protocol()
    assert sha(desc)==args.seal and read(desc)==cfg
    freeze(OUT,files+[desc,HERE/'sources.json'],dict(cfg,seal=args.seal))
    dest=OUT/args.service/'status.json'
    status=read(dest)
    assert status['phase']=='ready' and status['gpu']==1
    qpy=str(ROOT.parents[2]/'envs/qwen27b-vllm/bin/python')
    with resident(args,common['ids'],OUT) as (make,expert,progress),LocalReader(qpy,status['port']) as reader:
        for i,e in enumerate(common['ids']):
            folder=OUT/'episodes'/('episode-'+e)
            if (folder/'scored.json').is_file():continue
            with claim(folder) as active:
                if not active:continue
                attempts=list(folder.glob('failure-*.json'))
                if len(attempts)>=2:raise RuntimeError('Needs review after repeated technical failure: '+e)
                order='BC' if i%2==0 else 'CB'
                write(folder/'assigned.json',dict(eid=e,seed=100,order=order,seal=args.seal,tape=common['tapes'][e]))
                shared={}
                results={}
                for arm in order:
                    progress('running',eid=e,arm=arm,service=args.service)
                    target=folder/(arm+'.json')
                    if not target.exists():
                        started=time.monotonic()
                        try:
                            one(arm,make,expert,reader,folder,e,common['tapes'][e],shared,args.gpu)
                        except BaseException as exc:
                            save(folder/f'failure-{os.getpid()}-{time.time_ns()}.json',
                                 dict(utc=utc(),type=type(exc).__name__,eid=e,arm=arm,
                                      seconds=time.monotonic()-started,error=repr(exc)[:350]))
                            raise
                    results[arm]=read(target)
                compare(results['B'],results['C'])
                save(folder/'scored.json',dict(eid=e,utc=utc(),gpu=args.gpu,pid=os.getpid(),seal=args.seal,
                      assignment=sha(folder/'assigned.json'),arms={k:sha(folder/(k+'.json')) for k in 'BC'}))
                print('SCORED',e,flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('mode',choices=['run','seal'])
    p.add_argument('--gpu',type=int)
    p.add_argument('--service')
    p.add_argument('--seal')
    p.add_argument('--worker',action='store_true')
    p.set_defaults(expert='streamvln')
    args=p.parse_args()
    if args.mode=='seal':seal()
    else:run(args)
