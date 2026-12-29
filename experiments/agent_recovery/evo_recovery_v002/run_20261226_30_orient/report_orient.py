"""Report all pre-declared outcomes and the technically distinct reused arms."""
from collections import Counter
from statistics import mean
import math
from prepare_orient import HERE,BASE,OUT,SOURCE,ORACLE,R2,ARMS,read,digest,folder
from run_orient import SHA
from paired import compact,describe,compare,dump,table

OPTIONS=('native','no_turn_warm','cold','steer_warm','steer_cold','steer_repeat','reference_warm')


def adjust(s):
    result={}
    for k in ('p_episode','p_scene'):
        a,b=sorted((s[c][k],c) for c in ('no_turn_warm','cold'))
        result[k]={a[1]:min(1.,a[0]*2),b[1]:min(1.,max(b[0],a[0]*2))}
    return result


def old(e,st,a):
    d=folder(SOURCE,e)
    s=read(d/'scored.json')
    key=st+'_'+a
    v=read(d/(s['alias'].get(key,key)+'.json'))
    assert s['success'][key]==v['success'] and v['episode_id']==e
    return v


def collect():
    source=OUT/'cases.json'
    assert digest(source)==SHA
    tasks=read(source)
    assert all((folder(OUT,r['eid'])/'scored.json').exists() for r in tasks if r['reuse']=='new')
    result=[]
    for r in tasks:
        e=r['eid']
        n=read(R2/f'episode-{e}/result.json')
        assert n['seed']==100 and n['episode_id']==e and n['instruction']==r['instruction']
        v=dict(native=n,no_turn_warm=old(e,'off','prefix'),cold=old(e,'off','original'),
               reference_warm=old(e,'heading','prefix'))
        row={k:r[k] for k in ('eid','scene','t','moving','start','end','turn','ending','reuse','reference')}
        row.update(seed=100,takeovers=1,moves=len(r['turn']),sol_full=None,sol_full_spl=None,
                   sol_full_moves=None,sol_full_seconds=None)
        points=[]
        for a,k in [('prefix','steer_warm'),('original','steer_cold'),('repeat','steer_repeat')]:
            if r['reuse']=='new':
                d=folder(OUT,e)
                q=read(d/(a+'.json'))
                assert q['success']==read(d/'scored.json')['results'][a] and q['turn']==r['turn']
                assert q['ending']==r['ending']
            else:
                q=old(e,r['reuse'],a)
                assert q['prelude']==r['before']+['SFLR'.index(a) for a in r['turn']]
            assert q['prefix_hashes']==r['hashes'] and q['slots']==r['slots']
            assert q['h']==r['t']+len(r['turn'])
            points.append(q['point'])
            v[k]=q
        assert all(x==points[0] for x in points)
        row['drift']=math.dist(points[0]['xyz'],r['initial']['xyz'])
        assert row['drift']<1e-5
        for k in OPTIONS:
            x=v[k]
            assert x['episode_id']==e and x['scene']==r['scene']
            row[k]=x['success']
            row[k+'_spl']=x['spl']
            if k=='native':continue
            steps=x['h']+len(x['actions'])
            assert steps<=500
            row[k+'_steps']=steps
            row[k+'_elapsed']=x['elapsed']
            row[k+'_takeover_seconds']=x.get('since_takeover')
            row[k+'_orientation_seconds']=x.get('orientation_seconds')
            row[k+'_first']=''.join(a[0].upper() for a in x['initial'])
        result.append(row)
    return result


def summarize(rr):
    if not rr:return dict(n=0)
    scores={k:describe(rr,k) for k in OPTIONS}
    diffs={k:compare(rr,k,'steer_warm',ci=k in ('no_turn_warm','cold')) for k in OPTIONS if k!='steer_warm'}
    return dict(scores,n=len(rr),paired=diffs,holm=adjust(diffs),average_turns=mean(r['moves'] for r in rr),
         worst_drift=max(r['drift'] for r in rr),reuse=Counter(r['reuse'] for r in rr),
         first={k:Counter(r[k+'_first'][0] for r in rr) for k in OPTIONS if k!='native'})


def main():
    rows=collect()
    assert len(rows)==60
    active=[r for r in rows if r['moving']]
    s=dict(moving=summarize(active),all=summarize(rows),near=summarize([r for r in rows if not r['moving']]),
         closer=summarize([r for r in active if r['end']<r['start']]),
         others=summarize([r for r in active if r['end']>=r['start']]))
    for group in ('moving','all'):
        print(group,*(k+' '+compact(s[group][k]) for k in OPTIONS),s[group]['holm'])
    dump(HERE/'summary.json',s)
    table(HERE/'paired.csv',rows)


if __name__=='__main__':main()
