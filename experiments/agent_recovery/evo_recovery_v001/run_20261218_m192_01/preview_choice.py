"""Compare selector wording at the same development observation and pending actions."""
from replay import HERE, OUT, key, save
from preview import load
from pairs import events, EXPERTS
from types import SimpleNamespace
from concurrent.futures import ThreadPoolExecutor
from core.evo_recovery.structured_replay import prediction
from jsonschema import Draft202012Validator, ValidationError
import sys

def preview(task):
    folder, event = task
    ids,data = event['frames'],event['data']
    fmt=dict(schema=mod.obj(cue=mod.TEXT, evidence=mod.INT, valid=dict(type='boolean'),
                            choice=dict(enum=data['allowed']), effect=mod.TEXT),fixed_spacing=True)
    trace=SimpleNamespace(image=lambda i:folder/'rgb'/f'{i:04d}.png')
    assert ids[-1]==event['frame'] and not data['external_since_alarm']
    address=key(trace,'choose',ids,data,mod.SELECT,fmt)
    p=dest/(address+'.json')
    if p.exists():
        return
    query=prediction(port,folder/'rgb',mod.SELECT,**fmt)
    for i in range(2):
        try:
            reply=query(ids,data)
            Draft202012Validator(fmt['schema']).validate(reply['answer'])
            break
        except (ValueError,ValidationError):
            if i: raise
    save(p,{k:reply[k] for k in ('frames','data','answer')})
    def label(r):
        a=r['answer']
        return a['choice']+('' if a['evidence'] in ids else '?')+('' if a['valid'] else '!')
    print(folder.parent.name,folder.name,event['frame'],label(event),label(reply),reply['answer']['cue'],flush=True)

if __name__=='__main__':
    panel,name,server=sys.argv[1:]
    assert panel in ('pilot','expand')
    mod=load(HERE/(name+'_control.py'))
    port=int((OUT/server/'port').read_text())
    dest=OUT/(name+'-answers')
    dest.mkdir(exist_ok=True)
    tasks=[]
    for expert in EXPERTS:
        for episode in (HERE/(panel+'.txt')).read_text().split():
            folder=OUT/('h4-dev-'+expert)/('episode-'+episode)
            if not (folder/'result.json').exists():continue
            for e in events(folder):
                if e['kind']=='inference' and e['job']=='choose':
                    tasks.append((folder,e))
                    break
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(preview,tasks))
