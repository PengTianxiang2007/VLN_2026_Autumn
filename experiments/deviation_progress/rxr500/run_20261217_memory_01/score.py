"""Score only completed recordings. Supervision has no access to these labels."""
import csv
import json
from pathlib import Path
from statistics import mean
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs/deviation_progress/rxr500'/HERE.name
sys.path.insert(0,str(ROOT))
FROZEN = '--frozen' in sys.argv
PREFIX = 'frozen_' if FROZEN else ''
if FROZEN:
    from importlib.util import spec_from_file_location, module_from_spec
    spec=spec_from_file_location('core.evo_recovery.frozen',HERE/'frozen/structured.py')
    frozen=module_from_spec(spec)
    spec.loader.exec_module(frozen)
    new_memory,monitor=frozen.new_memory,frozen.monitor
else:
    from core.evo_recovery.structured import new_memory, monitor
from core.evo_recovery.simple import checkpoints

def read(p):
    return json.loads(p.read_text())

def save(p, rows):
    with p.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

def replay_one(parent, group, key, label):
    folder=parent/(group+'_'+key)
    if not FROZEN and parent.name in ('test','ablate'):
        updated=OUT/('checked_'+parent.name)
        if [group,key] in read(updated/'manifest.json'):
            folder=updated/folder.name
    result=read(folder/'result.json')
    memory=result['memory']
    rows=memory['temporal']
    calls=[json.loads(l) for l in (folder/'requests.jsonl').read_text().splitlines()]
    assert len(rows)==len(calls)==int(label['calls'])
    actions=''.join(r['executed'] for r in rows)
    encoded=['SFLR'.index(c) for c in actions]+([0] if rows[-1]['stop'] else [])
    assert list(checkpoints(encoded))==[(r['start'],r['end'],r['stop']) for r in rows]
    # Validate the precise context and images that led to each logged answer.
    pending=iter(calls)
    m=new_memory(memory['progress']['instruction'])
    def ask(frames,data):
        c=next(pending)
        assert frames==c['frames'] and data==c['data']
        assert frames==sorted(set(frames)) and 0<=frames[0] and frames[-1]==data['end'] and len(frames)<=8
        return c['answer']
    final=list(monitor(m,encoded,ask,read=result['read']))
    if parent.name!='dev02':
        assert final==rows and m['spatial']==memory['spatial'] and m['progress']==memory['progress']
    first=next((r for r in final if r['alarm']),None)
    if parent.name!='dev02':
        assert first==result['first']
        if first:
            prefix=read(folder/'first_alarm_context.json')['temporal']
            assert prefix==final[:final.index(first)+1]
    spatial=memory['spatial']
    progress=memory['progress']
    assert ' '.join(progress['goals']).split()==progress['instruction'].split()
    fork_reads=proof_reads=0
    for c in calls:
        prior=c['data'].get('prior')
        if not prior:continue
        if prior['latest_fork']:
            fork=prior['latest_fork']
            assert fork['at'] in c['frames'] and (not fork['choice'] or fork['via'] in c['frames'])
            fork_reads+=1
        if prior['proof']:
            assert prior['proof'][-1] in c['frames']
            proof_reads+=1
    assert sum('prior' in q['data'] for q in calls)==(len(rows)-1 if result['read'] else 0)
    return dict(group=group,key=key,expert=label['expert'],success=int(label['success']),spl=float(label['spl']),
        base=int(label['alarm']),base_early=int(label['early']),alarm=int(bool(first)),
        early=int(bool(first and not first['stop'])),first=first['end'] if first else '',
        first_kind=first['reason'] if first else '',single=int(any(r['verdict']=='off' for r in rows)),
        calls=len(calls),elapsed=round(result['elapsed'],3),tokens=sum(c['usage']['completion_tokens'] for c in calls),
        steps=len(progress['goals']),proof=len(progress['proof']),forks=len(spatial),
        choices=sum(bool(f['choice']) for f in spatial),
        turn_only=sum(bool(f['choice']) and 'F' not in actions[f['at']:f['via']] for f in spatial),
        fork_reads=fork_reads,proof_reads=proof_reads,
        corrected=sum(len(x['proof'])>len(y['proof']) for x,y in zip(rows,rows[1:])),
        flagged=sum(bool(r['errors']) for r in rows),
        unclear=sum(r['verdict']=='unclear' for r in rows))

def summarize(rows, label):
    result=dict(panel=label,n=len(rows),success=sum(r['success'] for r in rows),
                mean_spl=round(mean(r['spl'] for r in rows),6))
    for s, name in enumerate(('fail','success')):
        sub=[r for r in rows if r['success']==s]
        result['n_'+name]=len(sub)
        for field in ['base','alarm','base_early','early','single']:
            result[field+'_'+name]=sum(r[field] for r in sub)
        result['added_'+name]=sum(r['alarm']>r['base'] for r in sub)
        result['removed_'+name]=sum(r['alarm']<r['base'] for r in sub)
    for field in ['calls','tokens','steps','proof','forks','choices','turn_only','fork_reads','proof_reads',
                  'corrected','flagged','unclear']:
        result[field]=sum(r[field] for r in rows)
    for field in ('proof','forks','choices','fork_reads','proof_reads'):
        result[field+'_episodes']=sum(bool(r[field]) for r in rows)
    result['avg_seconds']=round(mean(r['elapsed'] for r in rows),3)
    return result

def panel(name,labels):
    folder=OUT/name
    manifest=read(folder/'manifest.json')
    assert len({tuple(x) for x in manifest})==len(manifest)
    result=[replay_one(folder,g,k,labels[g,k]) for g,k in manifest]
    save(OUT/(PREFIX+name+'_pairs.csv'),result)
    return result

def main():
    with (OUT.parent/'run_20261217_simple_01/pairs.csv').open() as f:
        labels={(r['group'],r['key']):r for r in csv.DictReader(f)}
    dev=panel('dev02',labels)
    stats=[summarize(dev,'dev')]
    if 'dev' not in sys.argv:
        test=panel('test',labels)
        assert not {r['key'] for r in test}&{r['key'] for r in dev}
        stats.append(summarize(test,'test'))
        for field in ['group','expert']:
            for v in sorted({r[field] for r in test}):
                stats.append(summarize([r for r in test if r[field]==v],v))
        if 'test' not in sys.argv:
            ablated=panel('ablate',labels)
            target={(r['group'],r['key']):r for r in test}
            aligned=[target[r['group'],r['key']] for r in ablated]
            assert len(ablated)==20
            stats.extend([summarize(aligned,'read'),summarize(ablated,'no_read')])
            save(OUT/(PREFIX+'read_comparison.csv'),[dict(group=a['group'],key=a['key'],success=a['success'],
                 full=a['alarm'],masked=b['alarm'],full_early=a['early'],masked_early=b['early'],
                 full_first=a['first'],masked_first=b['first']) for a,b in zip(aligned,ablated)])
    save(OUT/(PREFIX+'summary.csv'),stats)
    for x in stats:
        print(x['panel'],x['n'],'fail hits',x['base_fail'],x['alarm_fail'],x['n_fail'],
            'success alarms',x['base_success'],x['alarm_success'],x['n_success'],'forks',x['forks'],'calls',x['calls'])

if __name__=='__main__': main()
