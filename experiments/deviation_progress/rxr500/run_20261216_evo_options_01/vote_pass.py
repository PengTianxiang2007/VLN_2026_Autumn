"""Separate the structured JSON pass, Yes/No pass, and four-token pass."""
import json
import queue
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from cohorts import HERE, OUT, ROOT, SAMPLE, read, sha, now
from inputs import base, windows
from probe import Judge, spread
from stage import stage
from runtime import Monitor
from integrity import affected


def selected(group):
    if group=='validation':
        return ['repeat','global','near','far','local','trail','progress','destination','endpoint','stage_stop']
    frozen=read(HERE/'frozen.json')
    assert group=='paired' and sha(SAMPLE)==frozen['plan']
    for name,h in frozen['sources'].items():
        assert sha(ROOT/name)==h,name
    return frozen['features']


def reset_log(log):
    if log.exists():
        log.rename(log.with_suffix('.partial.'+str(time.time_ns())))


def process(k,c,original,folder,phase,slot,url,features):
    log=folder/(k+'.jsonl')
    reset_log(log)
    history=original['windows']
    tick=time.monotonic()
    if phase=='stage':
        result=[]
        if history[-1]['stop'] and 'stage_stop' in features:
            t=history[-1]['end']
            result.append(stage(c,base.image,url,log,t,spread(c['actions'][:t],t)))
        extra={'stage':result}
    else:
        assert phase=='binary'
        judge=Judge(url,base.image,log)
        def ask(ids,t,name,prompt,context):
            assert 0<=min(ids)<=max(ids)==t<=current
            return judge.ask(c,ids,t,name,prompt,context)
        monitor=Monitor(c['instruction'],set(features)-{'stage_stop'},ask)
        records={r['t']:r for r in original['extra']['repeat']}
        for w in history:
            current=w['end']
            monitor.advance(w,c['actions'][w['start']:current],records.get(current))
        extra=monitor.extra
        assert extra['repeat']==original['extra']['repeat']
    base.write(folder/(k+'.json'),dict(key=k,card=slot,elapsed=time.monotonic()-tick,extra=extra))


def run(group,phase):
    features=selected(group)
    seal=read(HERE/(group+'_sealed.json'))
    assert sha(SAMPLE)==seal['plan']
    clients=read(OUT/'ports.json')
    assert set(clients)<=set('12346')
    dest=OUT/phase
    dest.mkdir(exist_ok=True,parents=True)
    assert not (set(affected(OUT/'json_pass')) & set(seal['front']))
    todo=[]
    for k,digest in seal['front'].items():
        assert (OUT/'json_pass'/(k+'.json')).exists()
        if (dest/(k+'.json')).is_file():
            continue
        src=OUT/'rgb'/(k+'.json')
        assert sha(src)==digest
        c=read(src)
        assert set(c)=={'instruction','capture','key','actions'}
        todo.append(c)
    print(now(),group,phase,'start',len(todo),features,sorted(clients),flush=True)
    work=queue.Queue()
    for c in sorted(todo,key=lambda c:-len(c['actions'])):
        work.put(c)
    def worker(slot,url):
        while True:
            try:
                c=work.get_nowait()
            except queue.Empty:
                return
            k=c['key']
            original=read(OUT/'json_pass'/(k+'.json'))
            assert original['key']==k
            try:
                process(k,c,original,dest,phase,slot,url,features)
                print(now(),phase,'done',k,slot,flush=True)
            except Exception as exc:
                print(now(),phase,'error',k,slot,repr(exc),flush=True)
    with ThreadPoolExecutor(3*len(clients)) as pool:
        jobs=[pool.submit(worker,*args) for _ in range(3) for args in clients.items()]
        for j in as_completed(jobs):
            j.result()
    assert all((dest/(k+'.json')).exists() for k in seal['front'])
    print(now(),phase,'finished',len(seal['front']),flush=True)


def merge(group):
    seal=read(HERE/(group+'_sealed.json'))
    features=selected(group)
    target=OUT/'readings'
    target.mkdir(exist_ok=True,parents=True)
    for k in seal['front']:
        parts=['json_pass','binary']+(['stage'] if 'stage_stop' in features else [])
        text,bin_data,*rest=[read(OUT/p/(k+'.json')) for p in parts]
        assert all(r['key']==k for r in [text,bin_data,*rest])
        extra=bin_data['extra']
        assert extra['repeat']==text['extra']['repeat']
        if rest:
            extra.update(rest[0]['extra'])
        assert not extra.get('stage') or extra['stage'][0]['t']==text['windows'][-1]['end']
        c = read(OUT/'rgb'/(k+'.json'))
        assert [(w['start'],w['end'],w['stop']) for w in text['windows']]==list(windows(c['actions']))
        base.write(target/(k+'.json'),dict(key=k,windows=text['windows'],extra=extra,
                   elapsed=sum(r['elapsed'] for r in [text,bin_data,*rest]),phases=parts))
    print(now(),'merged',group,len(seal['front']))


if __name__=='__main__':
    group=sys.argv[1]
    for arg in sys.argv[2:]:
        if arg=='merge':
            merge(group)
        else:
            run(group,arg)
