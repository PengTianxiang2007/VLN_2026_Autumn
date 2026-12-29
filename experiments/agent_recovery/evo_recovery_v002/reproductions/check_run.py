"""Compare a one-policy CLI run with the published selected runs only."""
from pathlib import Path
import sys
import json
import csv

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
ROOT=BASE.parents[2]
OUT=ROOT/'outputs'/BASE.relative_to(ROOT/'experiments')
sys.path[:0]=[str(ROOT),str(BASE)]
from paired import read,table
from core.evo_turnback import arc,choice
from core.evo_reconsider import policy
from copy import deepcopy

MATCH={'angle':36,'release':45,'interface':55}


def compare(name):
    folder=OUT/'reproductions'/name
    run=read(folder/'launch.json')['protocol']
    kind=run['controller']
    assert run['controls'] is None and run['seed']==100 and run['budget']==500
    ref,=BASE.glob('run_*_'+str(MATCH[kind])+'_*')
    assert (ref/'summary.json').is_file(),'Only compare following full evaluation.'
    root=OUT/ref.name/'open/episodes'
    with (ref/'paired.csv').open() as f:
        paired={r['eid']:r for r in csv.DictReader(f) if r['block']=='open'}
    assert len(paired)==100
    state=read(folder/'state.json')
    samples=[]
    learning=[]
    for e in run['episodes']:
        a=folder/'episodes'/('episode-'+e)
        left=read(a/'scored.json')
        right=read(root/a.name/'scored.json')
        assert len(left['outcomes'])==1 and not left.get('aliases')
        q=left['outcomes']['live']
        r=right['live'] if kind=='interface' else right['outcomes']['live']
        mismatch=[]
        for k in ('eid','seed','instruction','prefix_actions','prefix','checks','t','b','alarm','plan'):
            if left.get(k)!=right.get(k):mismatch.append(k)
        for k in ('success','spl','scene','actions','moves','handback','steps','slots','start_hash',
                  'selected','initial','source_frames','source_hashes'):
            if q.get(k)!=r.get(k):mismatch.append('live.'+k)
        entry=paired[e]
        assert int(entry['live'])==r['success'] and float(entry['live_spl'])==r['spl']
        unit=dict(eid=e,seed=100,matched=int(not mismatch),difference=' '.join(mismatch),success=q['success'],
                  spl=q['spl'],steps=q['steps'],physical=q['moves'],early=entry['native'],early_spl=entry['native_spl'])
        if run.get('expire_rgb'):
            unit['png']=json.dumps(left['scratch_png'],sort_keys=True,separators=(',',':'))
        samples.append(unit)
        event=read(a/('actions_only.json' if kind=='angle' else 'terminal.json'))
        if event is not None:
            if kind=='angle':event=arc.experience(**event)
            else:assert event['success']==q['success']
            learning.append(event)
    if kind=='interface':
        changed=deepcopy(state)
        choice.update(changed,((q['context'],q['choice'],q['success']) for q in learning))
    else:
        changed=(arc if kind=='angle' else policy).update(state,learning)
    assert changed==read(folder/'next.json') and state==run['state']==read(folder/'state.json')
    table(folder/'agreement.csv',samples)
    print(name,kind,'matches',sum(q['matched'] for q in samples),'/',len(samples),'feedback',len(learning))
    for q in samples:print(q['eid'],q['difference'],q.get('png',''))
    assert all(q['matched'] for q in samples)


if __name__=='__main__':
    for run_name in sys.argv[1:]:compare(run_name)
