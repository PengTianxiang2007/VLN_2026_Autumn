"""Check equivalence of observed inputs for masked and direct-choice development policies."""
import os,sys
from types import SimpleNamespace
from pairs import OUT,events,read
from development import controller

os.environ['M192_TRIAL']='h10'
direct=sys.modules[controller().__module__]
total=0
for folder in OUT.glob('hidden-dev-*/episode-*'):
    if not (folder/'result.json').is_file():continue
    r=read(folder/'result.json')
    tr=SimpleNamespace(left=0,frame=0)
    options=('B','C','D') if r['expert']=='asenavln' else ('B','C')
    h=direct.Recovery(SimpleNamespace(trace=tr),None,SimpleNamespace(options=options),24)
    for e in events(folder):
        if e['kind']=='proposal' and e['option']=='native':
            plan=e['plan']
        if e['kind']=='inference' and e['job']=='review':
            row=e['answer']
            h.first=row,e['frames'],row['evidence'] in e['frames'] and 1<=row['goal']<=len(e['data']['goals']) and bool(row['test'].strip())
        if e['kind']=='inference' and e['job']=='choose':
            assert not e['data']['external_since_alarm']
            tr.frame=e['frame'];tr.left=r['budget']-tr.frame
            def ask(t,job,ids,data,*args,**kw):
                assert ids==e['frames'] and data==e['data']
                return e
            h.ask=ask
            h.context=lambda *args:(e['frames'],{k:v for k,v in e['data'].items() if k not in ('options','allowed')})
            draft=h.draft(plan,None,None,[])
        if e['kind']=='selection':
            assert draft['selected']==e['option']
            assert draft['requested']==([e['option']] if e['option'] in options else [])
            total+=1
print('Identical visible options and choices',total)
