"""Measure local single-window processing with actual RGB and cached Qwen responses.

Select ten paired OpenNav routes and ten paired E routes by SHA-256 before timing.
Model loading and warm-up are separate. Timing includes local resizing/IO and
lookup of cached judge replies, never simulator execution or an HTTP wait.
"""
import hashlib,csv,time
import numpy as np
from statistics import mean,median
from PIL import Image
from context_api import ROOT,cohort,sources
from adapter import Responses,requirements,Monitor,decide
from extract import Encoder,sample_frames,read_front
from run_supported import SupportedOnline
from support_report import verify
from cues import BASE
from analysis_io import save
from collections import Counter
from time import perf_counter as clock


def sample(g):
    entries=dict(sources.fronts(g))
    pairs={}
    with open(cohort.HERE/f'support_cases_{g}.csv') as f:
        for r in csv.DictReader(f):
            if r['version']!='M12':continue
            pairs.setdefault(r['episode'],{})[r['expert']]=r
    order=sorted(pairs,key=lambda e:hashlib.sha256(('memory-load-v1-'+g+'-'+e).encode()).hexdigest())
    for ep in order[:10]:
        for ex in ('asena','streamvln'):
            r=pairs[ep][ex]
            yield g,r['key'],entries[r['key']],ex,r


def single(g,k,c,ex,ref,encoder):
    history=sources.source(g,k)
    replies=Responses(g,k)
    old=Responses(g,k)
    monitor=Monitor(c['instruction'],requirements(BASE[ex]),old.ask,classify=old.stage)
    repeats={x['t']:x for x in history['extra']['repeat']}
    root=ROOT/c['capture']
    def thumb(t):
        assert 0<=t<=replies.active
        with Image.open(root/f'{t:04d}.png') as im:
            return np.asarray(im.convert('RGB').resize((48,36),Image.Resampling.BOX),dtype=np.float32)
    agent=SupportedOnline(c['instruction'],ex,500 if g=='open' or ex=='streamvln' else 200,
                          'M12',replies.ask,replies.stage)
    times=Counter()
    first=None
    n=0
    nkeys=0
    for w in history['windows']:
        n+=1
        s,t=w['start'],w['end']
        old.active=replies.active=t
        executed=c['actions'][s:t]
        start=clock()
        x=monitor.advance(w,executed,repeats.get(t))
        decide(x,{'v106':BASE[ex]})
        times['baseline_rules_s']+=clock()-start
        tick=clock()
        selected=set(sample_frames(c['actions'][:t],s,t))
        images={i:read_front(root,i,i in selected) for i in range(len(agent.bank.frames),t+1)}
        keys=[i for i,item in images.items() if item[1] is not None]
        nkeys+=len(keys)
        times['decode_s']+=clock()-tick
        tick=clock()
        features=dict(zip(keys,encoder([images[i][1] for i in keys]))) if keys else {}
        times['encode_s']+=clock()-tick
        def image(i,embed):
            return images[i][0],features[i] if embed else None
        tick=clock()
        result=agent.advance(w,executed,image,thumb)
        times['bank_rules_s']+=clock()-tick
        if first is None and result['alarm']:first=t
    assert ref['first']==('' if first is None else str(first)),(k,first,ref['first'])
    times['local_s']=sum(times[q] for q in ('decode_s','encode_s','bank_rules_s'))
    return dict(group=g,expert=ex,key=k,frames=len(agent.bank.frames),keyframes=nkeys,
                windows=n,Qwen_requests=int(ref['requests']),historical_Qwen_s=float(ref['service_s']),
                **{k:round(v,6) for k,v in times.items()})


if __name__=='__main__':
    verify()
    jobs=[x for g in ('open','E') for x in sample(g)]
    print(cohort.now(),'selected',len(jobs),flush=True)
    t0=clock()
    encoder=Encoder()
    load=clock()-t0
    t1=clock()
    encoder([np.zeros((384,384,3),dtype=np.uint8)])
    warm=clock()-t1
    print(cohort.now(),'load and warmup',load,warm,flush=True)
    rows=[]
    for task in jobs:
        record=single(*task,encoder)
        rows.append(record)
        if len(rows)%5==0:print(cohort.now(),len(rows),flush=True)
    save(cohort.HERE/'local_cost.csv',rows)
    out=[]
    for g in ('open','E'):
        for expert in ('both','asena','streamvln'):
            items=[x for x in rows if x['group']==g and expert in ('both',x['expert'])]
            keys=['frames','keyframes','windows','decode_s','encode_s','bank_rules_s','baseline_rules_s',
                  'local_s','Qwen_requests','historical_Qwen_s']
            rec=dict(group=g,expert=expert,n=len(items),
                     **{k:round(mean(x[k] for x in items),5) for k in keys},
                     local_median=round(median(x['local_s'] for x in items),5),
                     local_p90=round(float(np.quantile([x['local_s'] for x in items],.9)),5))
            out.append(rec)
            if expert=='both':print(rec,flush=True)
    save(cohort.HERE/'local_means.csv',out)
