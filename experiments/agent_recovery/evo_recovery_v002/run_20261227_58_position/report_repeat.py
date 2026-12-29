"""Test the contribution of history content at the two previously reported locations."""
import csv
import importlib.util
import math
from statistics import mean,median
from repeat import HERE,BASE,PAIR,BEFORE,OUT,ROOT,POSITIONS,read,digest,validate,settings
from prepare_pair import source
from subgoal import target,score
from paired import describe,compare,table,dump

spec=importlib.util.spec_from_file_location('crossed',BASE/'run_20261226_04_crossed'/'report.py')
cross=importlib.util.module_from_spec(spec)
spec.loader.exec_module(cross)
ARMS=('C','H','R')
CONTRASTS=('HR','RC','HC')


def angle(points,i):
    if not 0<i<len(points)-1:return None
    a,b,c=points[i-1:i+2]
    u,v=([r[j]-q[j] for j in (0,2)] for q,r in ((a,b),(b,c)))
    if min(math.hypot(*u),math.hypot(*v))<=1e-8:return None
    return math.degrees(math.atan2(abs(u[0]*v[1]-u[1]*v[0]),u[0]*v[0]+u[1]*v[1]))


def classify(row):
    vals=[row[k+'_angle'] for k in POSITIONS]
    if None in vals:return 'unknown'
    if max(vals)<=45:return 'straight'
    if min(vals)>45:return 'turn'
    return 'mixed'


def task(q,m,ref,ep,fg,zs):
    e=q['eid']
    orig=ref.get('outcomes',{}).get('A',ref)
    assert m['eid']==e==orig['episode_id'] and int(m['seed'])==ref['seed']==100
    assert q['scene']==m['scene'] and q['original']==ref['instruction']
    assert int(m['native'])==orig['success'] and float(m['native_spl'])==orig['spl']
    left=500-max(p['h'] for p in q['points'].values())
    t=q['t']
    assert t==int(m['t']) and left==int(m['common_budget'])
    row=dict(eid=e,seed=100,scene=m['scene'],group=q['group'],t=t,common_budget=left,
             native=orig['success'],native_spl=orig['spl'],any_cap=0)
    first={}
    times=[]
    for s in POSITIONS:
        p=q['points'][s]
        h=p['h']
        v=validate(q,s,zs[s])
        assert int(m[s+'_h'])==h and 1<=h-t<=64
        assert orig['actions'][:t]==''.join('SFLR'[a] for a in p['actions'][:t])
        r=v['R']
        assert first.setdefault('hashes',r['prefix_hashes'])==r['prefix_hashes']
        assert first.setdefault('path',r['xyz'][:t+1])==r['xyz'][:t+1]
        assert first.setdefault('rng',r['point']['rng'])==r['point']['rng']
        row[s+'_h']=h
        row[s+'_goal']=r['point']['goal_dist']
        row[s+'_angle']=angle(ep['reference_path'],p['node'])
        z=target(ep,fg,r['xyz'][h],p['node'])
        row[s+'_type']=z['status']
        assert m[s+'_type']==z['status'] and 'target' in z
        for key in ARMS:
            a=v[key]
            col=s+'_'+key
            step=len(a['actions'])
            assert 1<=step<=500-h
            score(row,ep,h,z,col,a)
            row[col+'_common']=int(step<=left and a['success'])
            row[col+'_common_spl']=a['spl'] if step<=left else 0.
            row[col+'_first']='SFLR'[a['actions'][0]]
            row[col+'_forward']=int(a['actions'][0]==1)
            row[col+'_cap']=int(h+step==500)
            row['any_cap'] |= row[col+'_cap']
            if key!='R':
                old=s+'_'+a['label']+'_full'
                for suffix in ('','_spl','_common','_common_spl','_32','_first'):
                    value=m[old+suffix]
                    assert row[col+suffix]==(value if suffix=='_first' else float(value))
            times.append(dict(eid=e,seed=100,scene=m['scene'],group=q['group'],position=s,arm=key,
                experiment=58 if key=='R' else 38,t=t,h=h,takeovers=1,moves=h-t,total_moves=h-t,
                since_takeover=a['intervention_seconds'],since_handback=a['handback_seconds'],elapsed=a['elapsed'],
                steps=h+step,native=row['native'],native_spl=row['native_spl'],success=a['success'],spl=a['spl'],
                sol_full=None,sol_full_spl=None,sol_full_moves=None,sol_full_seconds=None))
        for x,y in CONTRASTS:
            for suffix in ('','_spl','_common','_common_spl','_32','_forward'):
                row[s+'_'+x+y+suffix]=row[s+'_'+x+suffix]-row[s+'_'+y+suffix]
    row['angles']=classify(row)
    return row,times


def gather():
    design=digest(HERE/'design.json')
    spec=settings()
    assert read(HERE/'design.json')['config']==spec
    assert read(OUT/'launch.json')['protocol']==dict(spec,seal=design)
    cases=read(BEFORE/'cases.json')
    assert len(cases)==len(set(q['eid'] for q in cases))==86
    path=lambda e:OUT/'episodes'/('episode-'+e)
    assert all((path(q['eid'])/'scored.json').is_file() for q in cases)
    with (PAIR/'paired.csv').open() as f:old={a['eid']:a for a in csv.DictReader(f)}
    with (PAIR/'selection.csv').open() as f:meta={a['eid']:a for a in csv.DictReader(f)}
    assert len(old)==86 and len(meta)==406
    db,fg=source()
    result,times=[],[]
    for q in cases:
        e=q['eid']
        note=read(path(e)/'scored.json')
        assert (note['seed'],note['eid'],note['scene'],note['seal'])==(100,e,q['scene'],design)
        f=ROOT/meta[e]['source']
        assert digest(f)==meta[e]['sha']
        zs={s:read(path(e)/(s+'.json')) for s in POSITIONS}
        row,trial=task(q,old[e],read(f),db[e],fg,zs)
        result.append(row)
        times.extend(trial)
    assert len(times)==516 and len(set(r['scene'] for r in result))==9
    return result,times


def stats(rows):
    d=dict(n=len(rows))
    if not rows:return d
    d.update(native=describe(rows,'native'),any_cap=sum(row['any_cap'] for row in rows))
    for s in POSITIONS:
        g={}
        for a in ARMS:
            col=s+'_'+a
            g[a]=describe(rows,col)
            g[a].update({suffix:sum(r[col+'_'+suffix] for r in rows)
                         for suffix in ['forward','32','cap','common']})
        for x,y in CONTRASTS:g[x+y]=compare(rows,s+'_'+y,s+'_'+x)
        d[s]=g
    for key in CONTRASTS:
        x,y='late_'+key,'early_'+key
        d[key]=cross.crossover(rows,x,y)
        d[key]['common']=cross.crossover(rows,x+'_common',y+'_common')
        for suffix in ['32','forward']:
            d[key][suffix]=mean(r[x+'_'+suffix]-r[y+'_'+suffix] for r in rows)
    for field in ('delta_sr','delta_spl','32','forward'):
        assert math.isclose(d['HC'][field],d['HR'][field]+d['RC'][field],abs_tol=1e-9)
    return d


if __name__=='__main__':
    rows,times=gather()
    summary={'all':stats(rows)}
    ref=read(BASE/'analysis'/'late.json')['fixed_commands']['full']
    for k in ('delta_sr','delta_spl','p_scene','p_episode'):
        assert math.isclose(summary['all']['HC'][k],ref[k],abs_tol=1e-10)
    for name in ('straight','turn','mixed','unknown'):
        summary[name]=stats([r for r in rows if r['angles']==name])
    new=[r for r in times if r['experiment']==58]
    assert len(new)==172
    summary['new']=dict(n=len(new),steps=sum(r['moves'] for r in new),
                        seconds=sum(r['since_takeover'] for r in new),
                        median_seconds=median(r['since_takeover'] for r in new))
    table(HERE/'paired.csv',rows)
    table(HERE/'trials.csv',times)
    dump(HERE/'summary.json',summary)
    print(summary['all']['HR'],summary['new'])
    for k,g in summary.items():
        if k=='new' or not g['n']:continue
        print(k,g['n'],[(s,[g[s][key]['success'] for key in ARMS]) for s in POSITIONS])
