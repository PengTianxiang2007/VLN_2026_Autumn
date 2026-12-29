"""Descriptive paired counts. No review labels or inferred spatial merges."""
import csv
import json
import statistics
import sys
import time
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
RUN = ROOT / 'outputs' / HERE.relative_to(ROOT/'experiments') / 'full'
BASE = HERE.with_name('run_20261227_qwen4_gguf_01')
def read(p):
    return json.loads(p.read_bytes())

def table(p):
    with p.open() as f:
        return list(csv.DictReader(f))

def label(x):
    return x['group']+'_'+x['key']

def brief():
    d=read(RUN/'status.json')
    labels={label(row):row for row in table(BASE/'paired.csv')}
    done=list((RUN/'fork_frames').glob('*/result.json'))
    keys={p.parent.name for p in done}
    paired=[labels[k] for k in keys]
    assert len(keys)==len(paired)==len(done) and all(int(r['seed'])==100 for r in paired)
    workers=[read(p) for p in RUN.glob('worker-*/worker.json')]
    calls=sum(w['calls'] for w in workers)
    elapsed=time.time()-min(float(p.parent.name.split('-')[1])/1e9 for p in RUN.glob('worker-*/launch.json'))
    print(d['phase'],d['utc'],'done',len(paired),'calls',calls,'active',sum(len(w['active']) for w in workers),
          'errors',sum(w['errors'] for w in workers),'elapsed',int(elapsed),'workers',len(d.get('workers',[])))
    if paired:
        k=sum(int(r['success']) for r in paired)
        print('Both SR %d/%d %.2f%% SPL %.6f'%(k,len(paired),100*k/len(paired),statistics.mean(float(r['spl']) for r in paired)))
    if d['phase']=='interrupted':print(d['error'][-1200:])

def summarize(rows):
    n=len(rows)
    counts=[int(r['forks']) for r in rows]
    successes=[r for r in rows if int(r['success'])]
    failures=[r for r in rows if not int(r['success'])]
    def alarms(group,key):return sum(int(r[key]) for r in group)
    nonempty=sum(v>0 for v in counts)
    result=dict(n=n,success=len(successes),failures=len(failures),
        sr=len(successes)/n,spl=statistics.mean(float(r['spl']) for r in rows),
        forks=sum(counts),mean_forks=sum(counts)/n,median_forks=statistics.median(counts),
        with_forks=nonempty,zero=n-nonempty,mean_if_nonempty=sum(counts)/nonempty if nonempty else None,
        choice=sum(int(r['choices']) for r in rows),with_choice=sum(int(r['with_choice']) for r in rows))
    for key in ('alarm','early'):
        hit=alarms(failures,key)
        false=alarms(successes,key)
        result[key]=dict(detected=hit,missed=len(failures)-hit,recall=hit/len(failures),
                         false_alarms=false,false_positive_rate=false/len(successes))
    return result

def report():
    assert read(RUN/'status.json')['phase']=='complete'
    labels={label(row):row for row in table(BASE/'paired.csv')}
    split=read(HERE/'split.json')
    q=table(HERE/'full/paired.csv')
    paired={v:{r['tag']:r for r in q if r['variant']==v} for v in ('original','fork_frames')}
    assert len(q)==1000 and len(labels)==500 and set(labels)==set(split['all'])==set(paired['original'])==set(paired['fork_frames'])
    for k,r in labels.items():
        for version in paired:
            row=paired[version][k]
            assert int(r['seed'])==100 and all(float(r[c])==float(row[c]) for c in ('success','spl'))
        assert all(r['fixed10_'+c]==paired['original'][k][c] for c in ('alarm','early'))
    panels={'all':list(labels),'open':[k for k in labels if k.startswith('open_')],'F':[k for k in labels if k.startswith('F_')],
            'outside_dev':[k for k in labels if k not in split['development']]}
    assert list(map(len,panels.values()))==[500,200,300,476]
    stats={}
    for panel,ids in panels.items():
        part={v:summarize([rows[k] for k in ids]) for v,rows in paired.items()}
        for key in ('alarm','early'):
            for val,group in ((0,'failed'),(1,'successful')):
                changes=Counter((int(paired['original'][k][key]),int(paired['fork_frames'][k][key]))
                                for k in ids if int(labels[k]['success'])==val)
                part.setdefault('paired_delta',{})[key+'_'+group]={'new_alarms':changes[0,1],'removed_alarms':changes[1,0]}
        stats[panel]=part
    stats['histogram_fork_frames']=dict(sorted(Counter(int(r['forks']) for r in paired['fork_frames'].values()).items()))
    (HERE/'results.json').write_text(json.dumps(stats,indent=2)+'\n')
    print(json.dumps(stats['all'],indent=2))
    print('outside_dev',stats['outside_dev']['fork_frames'])

if __name__=='__main__':
    if '--progress' in sys.argv:brief()
    else:report()
