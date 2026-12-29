"""Paired audit after predictions. Labels and scene IDs are never used by the supervisor."""
from assess_memory import OUT,save
from trials import panel,folder
from collections import Counter
from statistics import mean
import json,csv

def get(name):
    return list(csv.DictReader((OUT/name).open()))

def audit(phase):
    dev=phase=='dev'
    keys={(g,k) for g,k,c in panel(dev)}
    others={(g,k) for g,k,c in panel(not dev)}
    assert not keys & others
    labels={(r['group'],r['key']):r for r in get('../run_20261217_flow_01/pairs.csv') if r['mode']=='diff'}
    raw=get(phase+'_pairs.csv')
    all_results={(r['group'],r['key'],r['version']):r for r in raw}
    assert len(all_results)==len(raw)
    pairs=[]
    for g,k,c in panel(dev):
        meta=labels[g,k]
        r=dict(group=g,key=k,episode=meta['episode'],expert=meta['expert'],scene=meta['scene'],
               success=int(meta['success']),spl=float(meta['spl']))
        for v in ('M13-simple','M15','M16'):
            z=all_results[g,k,v]
            assert int(z['success'])==r['success']
            r[v]=int(z['alarm'])
            r[v+'_early']=int(z['early'])
            r[v+'_first']=z['first']
        r['checkpoints']=int(z['calls'])
        r['stop']=int(z['stop'])
        r['joint_calls']=r['checkpoints']-int(r['stop'] and r['checkpoints']>1)
        r['M16_stop']=int(z['terminal'])
        r['M16_tokens']=int(z['tokens'])
        r['M15_tokens']=int(all_results[g,k,'M15']['tokens'])
        r['M16_gain_vs_M15']=r['M16']-r['M15']
        r['M16_gain_vs_simple']=r['M16']-r['M13-simple']
        r['stop_only']=int(r['stop'] and r['checkpoints']==1)
        assert r['M16_early']==r['M15_early']
        assert not r['M16'] or r['M16_early'] or r['M16_stop']
        if not r['stop']:assert r['M16']==r['M15']
        records=json.loads((folder(dev,g,k)/'result.json').read_text())['memory']['temporal']
        r['forks_before_stop']=sum(len(x['forks']) for x in records if not x['stop'])
        r['peak_progress']=max([len(x['proof']) for x in records if not x['stop']] or [0])
        pairs.append(r)
    assert set(Counter((r['group'],r['episode']) for r in pairs).values())=={2}
    save(OUT/(phase+'_aligned.csv'),pairs)
    print(phase,len(pairs),'scenes',len({r['scene'] for r in pairs}),
          'calls',sum(r['checkpoints'] for r in pairs),'joint',sum(r['joint_calls'] for r in pairs))
    for outcome in (0,1):
        a=[x for x in pairs if x['success']==outcome]
        print(outcome,len(a),'vs M15',Counter(r['M16_gain_vs_M15'] for r in a),
              'vs simple',Counter(r['M16_gain_vs_simple'] for r in a))
    return pairs

if __name__=='__main__':
    import sys
    a=audit('dev')
    if 'dev' not in sys.argv:
        b=audit('test')
        print('shared scenes',len({r['scene'] for r in a}&{r['scene'] for r in b}))
