"""Check the four selected-feedback updates and compare each trial to the same native ID."""
import csv
from design import (OUT,HERE,BASE,SOURCE,read,digest,task,BLOCKS,utc,checkpoint,empty,observations,controller,
                    update,choose_rows,hash_json,table,dump,Counter)
from paired import describe,compact
from statistics import mean


def certify():
    assert read(OUT/'launch.json')['protocol']['positions']==digest(OUT/'positions.json')
    items=read(OUT/'positions.json')
    strategy=empty()
    trace=[]
    for k in range(BLOCKS):
        assert read(checkpoint(k))==strategy
        rows=[r for r in items if r['block']==k]
        assigned=choose_rows(rows,k,strategy)
        file=OUT/f'choices-{k}.json'
        assert read(file)==dict(stage=k,policy=strategy,labels=assigned)
        assert digest(file)==read(OUT/f'published-{k}.json')['payload']
        events=observations(k,assigned)
        before=hash_json(strategy)
        update(strategy,events)
        q=dict(generation=k+1,from_policy=before,policy=hash_json(strategy),observations=len(events),
               digest=hash_json(events),**controller(strategy))
        assert read(OUT/f'update{k+1}.json')==q and read(checkpoint(k+1))==strategy
        assert read(OUT/f'released-{k+1}.json')['policy']==q['policy']
        trace.append(dict(q,counts=read(checkpoint(k+1)),utc=read(OUT/f'released-{k+1}.json')['utc']))
    return strategy,trace


def gather():
    strategy,trace=certify()
    assert digest(SOURCE/'paired.csv')==read(OUT/'manifest.json')['baseline']
    with (SOURCE/'paired.csv').open() as f:prior={r['eid']:r for r in csv.DictReader(f)}
    data=[]
    for k in range(BLOCKS):
        published=read(OUT/f'published-{k}.json')['utc']
        release=trace[k]['utc']
        ledger=read(OUT/f'choices-{k}.json')
        bank=ledger['policy']
        for a in ledger['labels']:
            e=a['eid']
            old=prior[e]
            d=task(k,e)
            s=read(d/'scored.json')
            assert published<=s['started']<=s['ended']<=release
            assert s['commit']==digest(d/'commit.json') and s['feedback']==digest(d/'feedback.json')
            assert read(d/'commit.json')==dict(assignment=a,policy=hash_json(bank))
            v=s['result']
            assert (v['episode_id'],v['scene'],v['seed'],e)==(e,old['scene'],100,old['eid'])
            assert (v['sector'],v['angle'],v['arm'],v['state'])==(a['sector'],a['angle'],a['arm'],a['state'])
            assert read(d/'feedback.json')==[v['sector'],v['arm'],v['success']]
            data.append(dict(a,scene=old['scene'],matched35=int(old['matched']),seed=100,route=old['route'],explore=int(v['arm']!=controller(bank)['choices'][v['sector']]),
                 native=int(old['native']),native_spl=float(old['native_spl']),chosen=v['success'],chosen_spl=v['spl'],
                 sol_full=None,sol_full_spl=None,sol_full_moves=None,sol_full_seconds=None,
                 takeovers=1,moves=v['moves'],total_moves=v['moves'],t=v['t'],handback=v['handback'],
                 since_takeover=v['since_takeover'],seconds=v['elapsed'],steps=v['handback']+len(v['actions']),
                 failures=len(list(d.glob('failure-*.json')))))
    assert len(data)==len({q['eid'] for q in data})==len(read(OUT/'positions.json'))
    return data,trace


def totals(rows):
    if not rows:return {'n':0}
    x=[r['chosen']-r['native'] for r in rows]
    count=Counter((r['sector'],r['arm']) for r in rows)
    return dict(n=len(rows),native=describe(rows,'native'),selected=describe(rows,'chosen'),win=x.count(1),loss=x.count(-1),
                matched35=sum(r['matched35'] for r in rows),buildings=len(set(r['scene'] for r in rows)),moves=sum(r['moves'] for r in rows),
                assignments={'/'.join(k):v for k,v in count.items()},repeat_attempts=sum(r['failures'] for r in rows),
                elapsed=sum(r['seconds'] for r in rows),handback_seconds=sum(r['since_takeover'] for r in rows))


def main():
    rows,log=gather()
    summary={'generations':log,'all':totals(rows)}
    for i,g in enumerate(log):
        key='group'+str(i)
        d=summary[key]=totals([q for q in rows if q['stage']==i])
        if d['n']:print(key,compact(d['native']),compact(d['selected']),g['choices'],g['counts'])
    print('all',compact(summary['all']['native']),compact(summary['all']['selected']))
    table(HERE/'paired.csv',rows)
    dump(HERE/'summary.json',summary)


if __name__=='__main__':main()
