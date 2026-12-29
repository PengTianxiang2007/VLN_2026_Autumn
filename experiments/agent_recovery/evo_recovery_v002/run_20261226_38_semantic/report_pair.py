"""Each route enters each contrast once, irrespective of twelve physical trials."""
import csv,sys,math,importlib.util
from statistics import mean
from collections import Counter
from execute import ROOT,HERE,OUT,read,digest,HIST,WORDS,POSITIONS,physical
from prepare_pair import BASE,CROSS,source
from subgoal import target,score
from paired import describe,compact,table,dump,compare
spec=importlib.util.spec_from_file_location('crossed',BASE/CROSS/'report.py')
cross=importlib.util.module_from_spec(spec)
spec.loader.exec_module(cross)


def collect():
    cases=OUT/'cases.json'
    assert digest(cases)==read(OUT/'launch.json')['protocol']['sha']
    data=read(cases)
    assert all((OUT/'episodes'/('episode-'+q['eid'])/'scored.json').is_file() for q in data)
    with (HERE/'selection.csv').open() as f:meta={q['eid']:q for q in csv.DictReader(f)}
    assert len(meta)==406 and len(data)==len({q['eid'] for q in data})==sum(v['status']=='ready' for v in meta.values())
    db,fg=source()
    times,rows=[],[]
    for q in data:
        e=q['eid']
        m=meta[e]
        folder=OUT/'episodes'/('episode-'+e)
        v=read(folder/'scored.json')
        assert v['seed']==100 and (v['eid'],v['scene'])==(e,m['scene'])
        f=ROOT/m['source']
        assert digest(f)==m['sha']
        ref=read(f)
        orig=ref.get('outcomes',{}).get('A',ref)
        assert ref['seed']==100 and orig['episode_id']==e and ref['instruction']==q['original']
        t=q['t']
        left=500-max(a['h'] for a in q['points'].values())
        ep=db[e]
        row=dict(eid=e,seed=100,scene=m['scene'],group=q['group'],t=t,dt=float(m['dt']),
                 old=q['group'].startswith('old_'),native=orig['success'],native_spl=orig['spl'],
                 common_budget=left,any_cap=0)
        first={}
        for pos in POSITIONS:
            p=q['points'][pos]
            h=p['h']
            assert 'S' not in orig['actions'][:t] and orig['actions'][:t]==''.join('SFLR'[a] for a in p['actions'][:t])
            same={}
            row[pos+'_h']=h
            row[pos+'_cut']=p['cut']
            for hist in HIST:
                for cmd in WORDS:
                    name=f'{pos}_{hist}_{cmd}'
                    a=read(folder/(name+'.json'))
                    assert v['success'][name]==a['success'] and a['episode_id']==e
                    assert a['prelude']==p['actions'] and a['h']==h
                    assert a['command']==(q['original'] if cmd=='full' else q['points'][cmd]['text'])
                    assert a['label']==hist and a['slots']==physical.sample_before(t)
                    assert a['point']==same.setdefault('point',a['point']) and a['point']['goal_dist']>=3.
                    assert a['prefix_hashes']==first.setdefault('hashes',a['prefix_hashes'])
                    assert a['observed_hashes']==(a['prefix_hashes'] if hist=='prefix' else [])
                    z=target(ep,fg,a['xyz'][h],p['node'])
                    assert z['status']==same.setdefault('target',z['status'])
                    row[pos+'_type']=z['status']
                    score(row,ep,h,z,name,a)
                    ok=len(a['actions'])<=left
                    row[name+'_common']=int(ok and a['success'])
                    row[name+'_common_spl']=a['spl'] if ok else 0.
                    row[name+'_first']='SFLR'[a['actions'][0]]
                    row['any_cap']|=int(h+len(a['actions'])==500)
                    times.append(dict(eid=e,scene=m['scene'],seed=100,group=q['group'],position=pos,history=hist,
                        command=cmd,t=t,h=h,moves=h-t,total_moves=h-t,takeovers=1,steps=h+len(a['actions']),
                        since_takeover=a['intervention_seconds'],since_handback=a['handback_seconds'],elapsed=a['elapsed'],
                        native=row['native'],native_spl=row['native_spl'],success=a['success'],spl=a['spl'],
                        sol_full=None,sol_full_moves=None,sol_full_seconds=None,sol_full_spl=None))
        for history in HIST:
            for mode,key in [('paired',POSITIONS),('swapped',POSITIONS[::-1]),('full',('full','full'))]:
                for metric in ('','_common','_spl','_common_spl','_32'):
                    labels=[f'{s}_{history}_{c}{metric}' for s,c in zip(POSITIONS,key)]
                    if all(x in row for x in labels):
                        row[history+'_'+mode+metric]=mean(row[x] for x in labels)
            for metric in ('','_spl','_common','_common_spl'):
                row[history+'_gain'+metric]=row[history+'_paired'+metric]-row[history+'_swapped'+metric]
        rows.append(row)
    table(HERE/'trials.csv',times)
    table(HERE/'paired.csv',rows)
    return rows


def assess(rows):
    if not rows:return dict(n=0)
    stats=dict(n=len(rows),native=describe(rows,'native'),cap=sum(r['any_cap'] for r in rows))
    both=[q for q in rows if 'prefix_paired_32' in q]
    for h in HIST:
        d={}
        for mode in ('paired','swapped','full'):
            k=h+'_'+mode
            d[mode]=dict(n=2*len(rows),success=int(2*sum(r[k] for r in rows)),sr=mean(r[k] for r in rows),
                         spl=mean(r[k+'_spl'] for r in rows),hits32=int(2*sum(r[k+'_32'] for r in both)),terms32=2*len(both))
        d['interaction']=cross.crossover(rows,h+'_paired',h+'_swapped')
        d['vs_full']=cross.crossover(rows,h+'_paired',h+'_full')
        d['common']=cross.crossover(rows,h+'_paired_common',h+'_swapped_common')
        for pos in POSITIONS:
            for c in WORDS:
                k=pos+'_'+h+'_'+c
                d[pos+'_'+c]=describe(rows,k)
        stats[h]=d
    stats['interaction_difference']=cross.crossover(rows,'prefix_gain','original_gain')
    stats['common_difference']=cross.crossover(rows,'prefix_gain_common','original_gain_common')
    stage={}
    for kind in ('middle','final','all'):
        for h in HIST:
            for mode,pair in [('paired',POSITIONS),('swapped',POSITIONS[::-1]),('full',('full','full'))]:
                vals=[r[s+'_'+h+'_'+c+'_32'] for r in rows for s,c in zip(POSITIONS,pair)
                      if kind in ('all',r[s+'_type']) and s+'_'+h+'_'+c+'_32' in r]
                stage[kind+'_'+h+'_'+mode]=dict(n=len(vals),hit=sum(vals))
    stats['subgoals']=stage
    return stats


if __name__=='__main__':
    rows=collect()
    summary=dict(all=assess(rows),previous04=assess([r for r in rows if r['old']]),
                      other=assess([r for r in rows if not r['old']]))
    dump(HERE/'summary.json',summary)
    for k,d in summary.items():
        if d['n']:
            print(k,compact(d['native']))
            for h in HIST:print(h,d[h]['paired'],d[h]['swapped'],d[h]['interaction'])
