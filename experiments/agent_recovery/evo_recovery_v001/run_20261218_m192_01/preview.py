"""Inspect the first proposed edits on developer prefixes. No outcomes or later frames."""
import os, sys, json, importlib.util
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace
from replay import HERE, OUT, native_folder
from core.evo_recovery.structured_replay import prediction
from core.evo_recovery.memory import save
from jsonschema import Draft202012Validator, ValidationError

def load(path):
    spec=importlib.util.spec_from_file_location('core.evo_recovery.candidate',path)
    m=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def preview(k):
    e,eid=k.split('-')
    sample=OUT/'frozen'/k
    if not (sample/'validated.json').exists() or (dst/(k+'.json')).exists():
        return
    task=json.loads((sample/'result.json').read_bytes())
    if not task['first']:
        return
    current=task['first']['end']
    folder=native_folder(e,eid)
    trace=SimpleNamespace(frame=current,left=500-current,rows=[],image=lambda i:folder/'rgb'/f'{i:04d}.png')
    events=[]
    trace.event=lambda kind,**kw:events.append(dict(kind=kind,**kw))
    for line in (folder/'events.jsonl').open():
        r=json.loads(line)
        if r['kind']=='observation':
            trace.rows.append(r)
        elif r['kind']=='proposal' and r['frame']==current:
            plan=r['plan']
            break
    def ask(t,job,frames,data,system,**fmt):
        assert max(frames)==current
        q=prediction(port,folder/'rgb',system,**fmt)
        for count in range(2):
            try:
                reply=q(frames,data)
                Draft202012Validator(fmt['schema']).validate(reply['answer'])
                events.append(dict(job=job,**reply))
                return reply
            except (ValueError,ValidationError) as exc:
                events.append(dict(invalid=str(exc)))
                if count:
                    raise
    ctrl=mod.Recovery(SimpleNamespace(trace=trace,memory=task['memory']),ask,SimpleNamespace(
        options=('B','C','D') if e=='asenavln' else ('B','C')), 24)
    locked=ctrl.lock(plan,[])
    draft={} if locked['release'] else ctrl.draft(plan,[],locked['target'],[])
    save(dst/(k+'.json'),dict(events=events,locked=locked,draft=draft))
    print(k,locked['release'],draft.get('requested',[]),flush=True)


if __name__=='__main__':
    panel,name,srv=sys.argv[1:]
    assert panel in ('pilot','expand')
    mod=load(HERE/(name+'_control.py'))
    port=int((OUT/srv/'port').read_text())
    dst=OUT/(name+'-preview')
    dst.mkdir(exist_ok=True)
    keys=[e+'-'+i for i in (HERE/(panel+'.txt')).read_text().split() for e in ('asenavln','streamvln')]
    with ThreadPoolExecutor(2) as pool:
        jobs=[pool.submit(preview,k) for k in keys]
        for task in jobs:task.result()
