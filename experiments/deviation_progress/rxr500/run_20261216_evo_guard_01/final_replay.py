"""Uninterrupted single-pass shadow replay of the reserved StreamVLN front views."""
import concurrent.futures as cf
import queue,threading,time,json,os,sys
from functools import lru_cache
from plan import ROOT,HERE,OUT,read,now,sha
from inputs import examples,base,windows,sp,transfer
from probe import Judge
from engine import Reader,run
from online import Frontier
from operating import risk
from stage import stage

def check():
    frozen=read(HERE/'locked.json')
    for p,h in frozen['sources'].items():
        assert sha(ROOT/p)==h,p
    assert sha(HERE/'independent.json')==frozen['plan']==read(HERE/'seals.json')['plan']
    assert read(HERE/'seals.json')['front']==sha(OUT/'front.json')
    return frozen

def task(c,card,url,image,folder,frozen):
    from PIL import Image
    import numpy as np
    k=c['key']
    log=folder/(k+'.jsonl')
    if log.exists():log.rename(log.with_suffix('.partial.'+str(time.time_ns())))
    reader=Reader(card,url,c,log)
    reader.http=transfer.LongAnswer(reader.http)
    judge=Judge(url,image,log)
    @lru_cache(3)
    def thumb(t):
        assert 0<=t<=reader.end
        with Image.open(ROOT/c['capture']/f'{t:04d}.png') as im:
            return np.asarray(im.convert('RGB').resize((48,36),Image.Resampling.BOX),dtype=np.float32)
    def ask(ids,t,job,prompt,context):
        assert 0<=t<=reader.end and (t==reader.end or job in ('track','exit'))
        return judge.ask(c,ids,t,job,prompt,context)
    def ask_stage(t,ids):
        assert t==reader.end
        return stage(c,image,url,log,t,ids)
    policy=Frontier(ask,thumb,set(frozen['features']),ask_stage)
    tic=time.monotonic()
    observed=[]
    for w in run(reader):
        s,t=w['start'],w['end']
        assert t==reader.end and s==(observed[-1]['end'] if observed else 0)
        x=policy.advance(w,c['actions'][s:t])
        decisions={}
        for config in frozen['settings']:
            version=config['version']
            score=risk(x,version) if version!=58 else x['base']
            decisions[config['name']]=dict(score=score,alarm=score>=config['terminal' if w['stop'] else 'early'])
        w['decisions']=decisions
        base.log(log,dict(window=w))
        observed.append(w)
    assert [(w['start'],w['end'],w['stop']) for w in observed]==list(windows(c['actions']))
    assert not reader.cached
    base.write(folder/(k+'.json'),dict(key=k,windows=observed,extra=policy.extra,elapsed=time.monotonic()-tic,
        card=card,baseline_calls=reader.calls,ended=now()))
    return k

def main():
    frozen=check()
    cases,image,_=examples('final')
    assert all(set(c)=={'key','capture','actions','instruction'} for c in cases.values())
    folder=OUT/'base'
    folder.mkdir(exist_ok=True,parents=True)
    ports=read(OUT/'ports.json')
    assert set(ports)<=set('12346')
    print(now(),'start',len(cases),sorted(ports),sha(HERE/'locked.json'))
    q=queue.Queue()
    for k in sorted(cases,key=lambda k:-len(cases[k]['actions'])):
        if not (folder/(k+'.json')).exists():q.put(cases[k])
    lock=threading.Lock()
    def worker(card,url):
        while True:
            try:c=q.get_nowait()
            except queue.Empty:return
            k=task(c,card,url,image,folder,frozen)
            with lock:print(now(),card,k,'complete',flush=True)
    with cf.ThreadPoolExecutor(3*len(ports)) as pool:
        jobs=[pool.submit(worker,*item) for _ in range(3) for item in ports.items()]
        for job in cf.as_completed(jobs):job.result()
    assert all((folder/(k+'.json')).exists() for k in cases)
    print(now(),'finished',len(cases),flush=True)
if __name__=='__main__':main()
