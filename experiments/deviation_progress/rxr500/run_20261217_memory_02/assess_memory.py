"""Reconstruct every deployed question, then score the same prefixes for each version."""
import csv
import json
from statistics import mean
import sys

from trials import OUT, ROOT, panel, records, folder, simple, structured, sources
from core.evo_recovery import arrival
from replay_simple import replay
from probe import WHOLE

def save(path,rows):
    with path.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

def predict(dev, g, k, c, version):
    logs=records(dev,g,k)
    actions=c['actions']
    expected=list(simple.checkpoints(actions))
    assert len(expected)==len(logs)
    memory=structured.new_memory(c['instruction'])
    seen=[]
    def local(ids,data):
        r=logs[len(seen)]
        assert ids==r['frames'] and data==r['data']
        seen.append(('joint',r['usage']['completion_tokens']))
        return r['answer']
    def endpoint(*args):
        assert len(seen)+1==len(expected)
        if version=='M16':
            instruction,ids,prompt,context=args
            assert prompt==WHOLE and instruction==c['instruction']
            events=sources.events(sources.DATA[g]/'binary'/(k+'.jsonl'))
            r=next(x for x in events if x['job']=='global' and x['end']==ids[-1] and 'error' not in x)
            assert r['ids']==ids and r['context']==context
            seen.append(('arrival',1))
            return round(r['lp'].get('No',r['floor'])-r['lp'].get('Yes',r['floor']),5)
        ids,data=args
        path=OUT/(version+('_dev' if dev else '_test'))/(g+'_'+k)
        r=json.loads((path/'requests.jsonl').read_text())
        assert ids==r['frames'] and data==r['data']
        seen.append(('arrival',r['usage']['completion_tokens']))
        return r['answer']
    if version=='M15':
        rows=list(structured.monitor(memory,actions,local))
        source=json.loads((folder(dev,g,k)/'result.json').read_text())['memory']
        if not dev:assert rows==source['temporal']
    else:
        rows=list(arrival.monitor(memory,actions,local,endpoint,version))
    assert len(seen)==len(expected)==len(rows)
    assert all(min(row['views'])>=0 and max(row['views'])==row['end'] and len(row['views'])<=8 for row in rows)
    assert ' '.join(memory['progress']['goals']).split()==c['instruction'].split()
    for f in memory['spatial']:
        assert not f['choice'] or 1 in actions[f['at']:f['via']]
    return rows, memory, sum(n for _,n in seen)

def infer(dev,versions):
    result=[]
    for g,k,c in panel(dev):
        common=replay(sources.DATA[g],k,c)
        first=None
        for version in ['M13-simple']+versions:
            if version=='M13-simple':
                rows,m,tokens=common,None,len(common)
            else:
                rows,m,tokens=predict(dev,g,k,c,version)
                if first is None:first=[row for row in rows if not row['stop']]
                else:assert first==[row for row in rows if not row['stop']]
            assert [r['end'] for r in rows]==[r['end'] for r in common]
            first_hit=next((r['end'] for r in rows if r['alarm']),'')
            result.append(dict(group=g,key=k,expert=sources.expert(k),version=version,
                 calls=len(rows),tokens=tokens,first=first_hit,alarm=int(first_hit!=''),
                 early=int(any(r['alarm'] and not r['stop'] for r in rows)),
                 stop=int(rows[-1]['stop']),terminal=int(rows[-1]['alarm'] and rows[-1]['stop']),
                 forks=len(m['spatial']) if m else 0,steps=len(m['progress']['goals']) if m else 0,
                 proof=len(m['progress']['proof']) if m else 0,
                 unclear=sum(r.get('verdict')=='unclear' for r in rows),
                 revised=sum(len(y['proof'])<len(x['proof']) for x,y in zip(rows,rows[1:])) if m else 0))
    return result

def results(dev,versions):
    phase='dev' if dev else 'test'
    predictions=infer(dev,versions)
    labels={(r['group'],r['key']):r for r in csv.DictReader(
        (OUT.parent/'run_20261217_simple_01/pairs.csv').open())}
    for x in predictions:
        r=labels[x['group'],x['key']]
        assert x['calls']==int(r['calls']) and x['expert']==r['expert']
        if x['version']=='M13-simple':
            assert x['first']==(int(r['first']) if r['first'] else '')
        x.update(success=int(r['success']),spl=float(r['spl']))
    save(OUT/(phase+'_pairs.csv'),predictions)
    summary=[]
    for sub in ['all','open','E','asena','streamvln']:
        for v in ['M13-simple']+versions:
            xs=[p for p in predictions if p['version']==v and sub in ('all',p['group'],p['expert'])]
            r=dict(group=sub,version=v,n=len(xs),spl=round(mean(p['spl'] for p in xs),6))
            for y,kind in enumerate(['fail','success']):
                a=[p for p in xs if p['success']==y]
                r[kind]=len(a)
                for col in ('alarm','early','terminal','stop'):
                    r[col+'_'+kind]=sum(p[col] for p in a)
                r['all_proof_'+kind]=sum(p['steps']==p['proof'] and p['steps']>0 for p in a)
            for col in ('calls','tokens','steps','proof','forks','unclear','revised'):
                r[col]=sum(p[col] for p in xs)
            summary.append(r)
            if sub in ('all','open','E'):
                print(phase, sub,v,*[r[f] for f in ('alarm_fail','fail','alarm_success','success','early_fail','early_success','all_proof_fail','tokens')])
    save(OUT/(phase+'_summary.csv'),summary)

if __name__=='__main__':
    results(sys.argv[1]=='dev',sys.argv[2:])
