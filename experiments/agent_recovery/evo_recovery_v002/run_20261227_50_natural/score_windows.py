"""Reproducibility and memory cutoff in autonomous rewinds. Reads completed records only."""
import csv
from collections import Counter
from importlib.util import spec_from_file_location,module_from_spec
import math
from statistics import mean
from window import (ROOT,HERE,BASE,EARLIER,OUT,OLD_TABLE,VIEWS,ARMS,MAP,
                    inputs,digest,read,sources,check,letters)
from paired import project,compact,describe,dump,table

module=spec_from_file_location('crossed_experiment',BASE/'run_20261226_04_crossed/report.py')
cross=module_from_spec(module)
module.loader.exec_module(cross)


def mark(left,right,old_left,old_right):
    original=old_right-old_left
    new=right-left
    return dict(before=int(original!=0),after=int(new!=0),same=int(original!=0 and original==new),
                reversed=int(original!=0 and original==-new),lost=int(original!=0 and new==0),
                gained=int(original==0 and new!=0))


def outcomes(rows):
    if not rows:return dict(n=0)
    data=dict(n=len(rows),buildings=len({r['scene'] for r in rows}),native=describe(rows,'native'),arms={})
    data['sampling']=dict(short=sum(x['b']<8 for x in rows),after_arrival=sum(x['samples_late'] for x in rows),
                          unchanged_direction=sum(x['arrival_C_moves']==x['restore_C_moves'] for x in rows))
    for v in VIEWS:
        data[v]={k:describe(rows,v+'_'+k) for k in ARMS}
    for a in ARMS:
        data['arms'][a]=dict(success=sum(r[v+'_'+a] for r in rows for v in VIEWS),n=len(rows)*2,
                             sr=mean(r[a] for r in rows),spl=mean(r[a+'_spl'] for r in rows),
                             forwards=sum(r[v+'_'+a+'_forward'] for r in rows for v in VIEWS),
                             progress=sum(r[v+'_'+a+'_advance'] for r in rows for v in VIEWS),
                             unique_rgb=mean(r[v+'_'+a+'_unique'] for r in rows for v in VIEWS))
    comparisons={k:cross.crossover(rows,'B',k) for k in ('R','T','H','C')}
    for name in ('p_scene','p_episode'):
        best=0.
        for i,(p,k) in enumerate(sorted((comparisons[k][name],k) for k in ('R','T','H'))):
            best=max(best,min((3-i)*p,1.))
            comparisons[k][name+'_holm']=best
    data['comparisons']=comparisons
    data['paired_replay']=dict(denominator=4*len(rows),**{k:sum(r[v+'_'+a+'_'+k]
        for r in rows for v in VIEWS for a in ('C','B')) for k in ('same_plan','same_actions','same_outcome','same_spl')})
    data['agreement']={k:dict(views=sum(r[v+'_'+k] for r in rows for v in VIEWS),
                    tasks=sum(any(r[v+'_'+k] for v in VIEWS) for r in rows)) for k in mark(0,0,0,0)}
    for k in ('R','T','H'):
        data[k+'_flip']=sum(any(r[v+'_'+k]!=r[v+'_B'] for v in VIEWS) for r in rows)
    return data


def gather():
    entries=inputs()
    dest=lambda e:OUT/'episodes'/('episode-'+e)
    assert all((dest(q['eid'])/'scored.json').exists() for q in entries),'Incomplete'
    assert read(OUT/'launch.json')['protocol']['source_sha']==sources()[1]
    assert digest(EARLIER/'paired.csv')==OLD_TABLE
    with (EARLIER/'paired.csv').open() as f:old={r['eid']:r for r in csv.DictReader(f) if r['possible']=='1'}
    assert set(old)=={r['eid'] for r in entries}
    from assess_alignment import physical,task_list,Walker
    database=task_list()[0]
    walker=Walker(ROOT)
    paired,arms=[],[]
    for r in entries:
        e=r['eid']
        ep=database[e]
        earlier=physical(r)
        ancestor=old[e]
        assert ancestor['block']==r['block'] and ancestor['seed']=='100'
        stage='dev' if r['block'] in ('first','second') else r['block']
        base=dict(eid=e,seed=100,scene=ancestor['scene'],block=stage,t=r['t'],b=r['b'],
                  native=int(ancestor['A']),native_spl=float(ancestor['A_spl']),
                  sol_full=None,sol_full_spl=None,sol_full_moves=None,sol_full_seconds=None)
        row=base.copy()
        events=read(dest(e)/'scored.json')
        assert events['eid']==e and events['seed']==100 and len(events['hashes'])==10
        row['technical_retries']=len(list(dest(e).glob('failure-*.json')))
        row['technical_seconds']=sum(read(p)['seconds'] for p in dest(e).glob('failure-*.json'))
        for v in VIEWS:
            start=None
            for a in ARMS:
                key=v+'_'+a
                source=dest(e)/(key+'.json')
                assert digest(source)==events['hashes'][key]
                q=read(source)
                check(q,r,v,a)
                if start is None:start=q['point']
                assert start==q['point'] and q['scene']==base['scene']
                xyz=walker.replay(ep,q['actions'],q)
                t,h=r['t'],q['handback']
                assert math.dist(xyz[h],q['point']['xyz'])<1e-5
                route=ep['reference_path']
                dist,arc=project(xyz[h],route)
                before=project(xyz[t],route)[0]
                remain=walker.geodesic(xyz[h])
                eligible=int(before>1 and dist<=1 and remain>=3)
                assert eligible==int(ancestor['stationary' if v=='restore' else 'alternative'])
                assert row.setdefault(v+'_eligible',eligible)==eligible
                row[v+'_near']=int(before>1 and dist<=1 and remain<3)
                advance=int(any(d<=1 and u-arc>=1 for d,u in (project(x,route) for x in xyz[h+1:h+17]))
                            or (len(xyz)-h-1<=16 and q['success']))
                detail=dict(base,view=v,arm=a,h=h,dt=before,dh=dist,goal=remain,eligible=eligible,
                            moves=q['moves'],total_moves=q['moves'],takeovers=1,steps=len(q['actions']),
                            calls=q['calls'],since_takeover=q['elapsed'],total_seconds=q['total_seconds'],
                            expert_seconds=q['expert_seconds'],success=q['success'],spl=q['spl'],
                            sources=' '.join(map(str,q['sources'])),unique=len(set(q['hashes'])),
                            first=letters(q['initial']),forward=int(q['actions'][h]=='F'),advance=advance)
                if v=='restore' and a=='H':
                    row['samples_late']=int(max(q['sources'])>r['t']+len(r['arrival']))
                if a in MAP[v]:
                    tag=MAP[v][a]
                    prev=earlier[tag]
                    assert prev['success']==int(ancestor[tag]) and prev['spl']==float(ancestor[tag+'_spl'])
                    assert all(q['point'][k]==prev['point'][k] for k in ('prefix','xyz','rgb','depth','rng'))
                    if 'rotation' in prev['point']:assert prev['point']['rotation']==q['point']['rotation']
                    assert prev['actions'][:h]==q['actions'][:h] and prev['handback']==h and prev['slots']==q['slots']
                    flags=dict(same_plan=int(prev['initial']==q['initial']),same_actions=int(prev['actions']==q['actions']),
                        same_outcome=int(prev['success']==q['success']),same_spl=int(abs(prev['spl']-q['spl'])<1e-7))
                    detail.update(flags,previous_success=prev['success'],previous_spl=prev['spl'])
                    row.update({key+'_'+n:x for n,x in flags.items()})
                row[key]=q['success']
                row[key+'_spl']=q['spl']
                for tag in ('unique','advance','forward','moves'):
                    row[key+'_'+tag]=detail[tag]
                arms.append(detail)
            changes=mark(row[v+'_C'],row[v+'_B'],earlier[MAP[v]['C']]['success'],earlier[MAP[v]['B']]['success'])
            row.update({v+'_'+n:x for n,x in changes.items()})
        for a in ARMS:
            for suffix in ('','_spl'):
                row[a+suffix]=mean(row[v+'_'+a+suffix] for v in VIEWS)
        row['eligible']=int(all(row[v+'_eligible'] for v in VIEWS))
        row['near']=int(all(row[v+'_near'] for v in VIEWS))
        assert row['eligible']+row['near']<=1
        paired.append(row)
    assert len(arms)==790 and len(paired)==79
    return paired,arms


def main():
    rr,arms=gather()
    response={}
    for name,full,go in [('all',79,47),('dev',26,13),('open',32,20),('transfer',21,14)]:
        selected=[r for r in rr if name in ('all',r['block'])]
        eligible=[r for r in selected if r['eligible']]
        assert len(selected)==full and len(eligible)==go
        response[name]=dict(all=outcomes(selected),eligible=outcomes(eligible),
                            near=outcomes([r for r in selected if r['near']]))
        q=response[name]['eligible']
        print(name,compact(q['native']),{a:q['arms'][a]['success'] for a in ARMS},q['agreement']['same'])
    response['cost']={k:sum(x[k] for x in arms) for k in ('takeovers','moves','steps','calls','since_takeover','total_seconds')}
    response['cost'].update({k:sum(r[k] for r in rr) for k in ('technical_seconds','technical_retries')})
    table(HERE/'paired.csv',rr)
    table(HERE/'arms.csv',arms)
    dump(HERE/'summary.json',response)


if __name__=='__main__':main()
