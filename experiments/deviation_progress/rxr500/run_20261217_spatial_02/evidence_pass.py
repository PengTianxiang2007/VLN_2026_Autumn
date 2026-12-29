"""F only. Collect frozen v106 prefix questions and keyframes without searching over outcomes."""
import json,sys,time,os,queue,threading
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor,as_completed
from functools import lru_cache
from context_api import sources,cohort,base,read,ROOT
from base_pass import endpoint
from lock_panel import check
from adapter import Monitor,requirements,decide
from policy_runtime import BASE
from probe import Judge,spread
from stage import stage
from inputs import windows
from extract import sample_frames,Encoder,read_front
import numpy as np

OUT=cohort.OUT


def write(path,data):
    path.parent.mkdir(exist_ok=True,parents=True)
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data,ensure_ascii=False,allow_nan=False,separators=(',',':')))
    tmp.replace(path)


def cases(phase):
    seal=cohort.HERE/'paired_sealed.json'
    ready=read(seal)['front'] if seal.exists() else None
    for p in sorted((OUT/'rgb').glob('*.json')):
        if ready:assert cohort.sha(p)==ready[p.stem]
        if phase!='features' and not (OUT/'json_pass'/p.name).is_file():continue
        done=OUT/phase/(p.stem+('.npz' if phase=='features' else '.json'))
        if done.exists():continue
        c=read(p)
        assert set(c)=={'key','instruction','capture','actions'} and c['key']==p.stem
        yield c


def features(items):
    """Each SigLIP descriptor sees only one front RGB. Store no joint context."""
    if not items:return
    model=Encoder()
    dest=OUT/'features'
    dest.mkdir(exist_ok=True)
    with ThreadPoolExecutor(8) as pool:
        def inputs(c):
            acts=c['actions']
            selected=sorted({i for s,t,_ in windows(acts) for i in sample_frames(acts,s,t)})
            keys=set(selected)
            batch=[pool.submit(read_front,ROOT/c['capture'],i,i in keys) for i in range(selected[-1]+1)]
            return c['key'],selected,batch
        def save(work):
            k,ids,batch=work
            data=[job.result() for job in batch]
            vectors=model([rgb for gray,rgb in data if rgb is not None])
            temp=dest/(k+'.tmp')
            with temp.open('wb') as f:
                np.savez(f,ids=ids,gray=np.stack([gray for gray,rgb in data]),features=vectors)
            temp.replace(dest/(k+'.npz'))
        pending=[]
        for i,c in enumerate(items,1):
            pending.append(inputs(c))
            if len(pending)>=5:save(pending.pop(0))
            if i%25==0:print(cohort.now(),'feature queue',i,flush=True)
        for batch in pending:save(batch)


def entry(c,phase,url):
    key=c['key']
    expert=sources.expert(key)
    profile=BASE[expert]
    src=read(OUT/'json_pass'/(key+'.json'))
    assert src['key']==key
    records=src['windows']
    a=c['actions']
    assert [(w['start'],w['end'],w['stop']) for w in records]==list(windows(a))
    path=OUT/phase
    log=path/(key+'.jsonl')
    if log.exists():log.rename(path/(key+f'.incomplete-{time.time_ns()}'))
    t=records[-1]['end']
    if phase=='stage':
        data=None
        if records[-1]['stop'] and 'stage_stop' in requirements(profile):
            data=stage(c,base.image,url,log,t,spread(a[:t],t))
        write(path/(key+'.json'),dict(stage=data))
        return
    assert phase=='binary'
    judge=Judge(url,base.image,log)
    # Archive each actually asked question once, but meter the two policies
    # independently. A cache hit must agree on the entire prompt and frames.
    cache={}
    current=0
    uses={}
    for mode in ('full','local'):
        used=[]
        def ask(ids,t,job,prompt,text):
            assert max(ids)==t<=current and min(ids)>=0
            item=(t,job)
            if item not in cache:
                value=judge.ask(c,ids,t,job,prompt,text)
                cache[item]=dict(ids=ids,t=t,job=job,prompt=prompt,text=text,margin=value)
            v=cache[item]
            assert v['ids']==ids and v['prompt']==prompt and v['text']==text
            assert item not in used
            used.append(item)
            return v['margin']
        m=Monitor(c['instruction'],requirements(profile)-{'stage_stop'},ask)
        reps={x['t']:x for x in src['extra']['repeat']}
        for w in records:
            current=w['end']
            rep=reps.get(current)
            if rep and mode=='local':rep=dict(rep,revisit=255,anchor=None)
            m.advance(w,a[w['start']:current],rep)
        uses[mode]=used
    write(path/(key+'.json'),dict(requests=list(cache.values()),uses=uses))


def process(phase,slots,items):
    (OUT/phase).mkdir(exist_ok=True)
    assert slots and len(set(slots))==len(slots)
    clients={s:endpoint(s) for s in slots}
    if not all(clients.values()):raise RuntimeError('Unavailable endpoint')
    # Mixing different token masks inside the structured generation pass
    # would invalidate the historical reader. Explicitly separate jobs.
    if any((OUT/f'structured-{s}').exists() for s in slots):
        raise RuntimeError('Finish the structured pass on these slots first')
    q=queue.Queue()
    for c in sorted(items,key=lambda x:-len(x['actions'])):q.put(c)
    def work(slot):
        while True:
            try:c=q.get_nowait()
            except queue.Empty:return
            try:
                entry(c,phase,clients[slot])
                print(cohort.now(),phase,'done',c['key'],slot,flush=True)
            except Exception as e:
                print(cohort.now(),phase,'failed',c['key'],repr(e)[:250],flush=True)
    with ThreadPoolExecutor(3*len(slots)) as pool:
        for f in as_completed([pool.submit(work,s) for _ in range(3) for s in slots]):f.result()
    assert all((OUT/phase/(c['key']+'.json')).is_file() for c in items)


if __name__=='__main__':
    check()
    phase=sys.argv[1]
    if phase not in ('features','binary','stage'):raise ValueError(phase)
    todo=list(cases(phase))
    print(cohort.now(),phase,'pending',len(todo),flush=True)
    if phase=='features':features(todo)
    else:process(phase,sys.argv[2],todo)
    print(cohort.now(),phase,'complete',len(todo),flush=True)
