"""Report all registered physical states once the complete disjoint set is available."""
from collections import Counter
import csv
from statistics import mean
import sys,math,importlib.util
from run import ROOT,HERE,OUT,INPUT,SPLIT,read,digest,ARMS,STATES,sample_before,spin
from paired import compact,compare,describe,dump,table
spec=importlib.util.spec_from_file_location('crossed',HERE.parent/'run_20261226_04_crossed/report.py')
cross=importlib.util.module_from_spec(spec)
spec.loader.exec_module(cross)


def holm(pair):
    lo,hi=sorted(pair,key=pair.get)
    a=min(1.,2*pair[lo])
    return {lo:a,hi:max(a,pair[hi])}


def labels(seq):
    return ''.join('SFLR'[a] for a in seq)


def tasks():
    path=INPUT/'prefixes.json'
    assert digest(path)==read(OUT/'launch.json')['protocol']['matched']
    cases=read(path)
    with (HERE.parent/SPLIT/'eval.csv').open() as f:meta={x['eid']:x for x in csv.DictReader(f)}
    assert len(meta)==200 and len(cases)==len(set(x['eid'] for x in cases))==sum(m['status']=='ready' for m in meta.values())
    assert all((OUT/'episodes'/('episode-'+r['eid'])/'scored.json').exists() for r in cases)
    return cases,meta


def verify():
    cases,meta=tasks()
    checks=[]
    for r in cases:
        e=r['eid']
        p=INPUT/'eval'/('episode-'+e)
        assert (p/'scored.json').is_file()
        d=read(p/'commit.json')
        sealed=read(p/'scored.json')
        source=sealed['aliases'].get('full','full')
        if source!='full':assert source=='cut' and d['readout']['suffix']==r['original']
        a=sealed['trials'][source]
        assert a==read(p/(source+'.json')) and a['arm']==source
        b=read(OUT/'episodes'/('episode-'+e)/'restored_original.json')
        assert e==a['episode_id']==b['episode_id']==d['eid']
        q={k:d['point'][k] for k in b['point']}
        checks.append(dict(eid=e,seed=100,scene=r['scene'],same_point=q==b['point'],
             same_rgb=q['rgb']==b['point']['rgb'],same_depth=q['depth']==b['point']['depth'],
             same_rng=q['rng']==b['point']['rng'],same_initial=a['initial']==b['initial'],
             same_moves=a['actions']==labels(b['prelude']+b['actions']),
             same_sr=a['success']==b['success'],same_spl=abs(a['spl']-b['spl'])<1e-7))
    out={k:sum(int(q[k]) for q in checks) for k in checks[0] if k.startswith('same_')}
    print(len(checks),out)
    table(HERE/'independent_cold.csv',checks)
    dump(HERE/'independent_cold.json',dict(n=len(cases),**out))


def collect():
    cases,meta=tasks()
    outcomes=[]
    rows=[]
    for r in cases:
        e=r['eid']
        m=meta[e]
        assert m['status']=='ready' and m['scene']==r['scene']
        source=ROOT/m['source']
        assert digest(source)==m['sha']
        s=read(source)
        assert s['seed']==100 and s['eid']==e and s['instruction']==r['original']
        native=s['outcomes']['A']
        t=r['t']
        assert native['actions'].startswith(labels(r['actions'][:t]))
        folder=OUT/'episodes'/('episode-'+e)
        z=read(folder/'scored.json')
        assert z['eid']==e and z['seed']==100
        row=dict(eid=e,scene=r['scene'],seed=100,group=m['group'],native=native['success'],native_spl=native['spl'],
                 t=t,h=r['h'],dt=float(m['dt']),dh=float(m['dh']),turn_steps=len(spin(r)),goal=r['goal_dist'],
                 cap=0,common=500-r['h'],aliases=len(z['alias']))
        for st in STATES:
            for a in ARMS:
                k=st+'_'+a
                actual=z['alias'].get(k,k)
                q=read(folder/(actual+'.json'))
                h=q['h']
                assert (q['scene'],q['episode_id'],q['label'])==(r['scene'],e,a)
                assert actual==q['state']+'_'+a and z['success'][k]==q['success']
                assert q['prelude']==(r['actions'] if st=='restored' else r['actions'][:t]+(spin(r) if st=='heading' else []))
                assert h==len(q['prelude']) and len(q['xyz'])==h+len(q['actions'])+1
                assert len(q['actions'])<=500-h and 0 not in q['actions'][:-1]
                if a=='original':
                    ref=q
                    row[st+'_goal']=ref['point']['goal_dist']
                if st=='off' and a=='original':base=q
                if st=='heading' and a=='original':
                    row['turn_drift_m']=max(math.dist(q['xyz'][t],xyz) for xyz in q['xyz'][t:h+1])
                    assert row['turn_drift_m']<1e-5
                assert q['point']==ref['point'] and q['xyz'][:h+1]==ref['xyz'][:h+1]
                assert q['point']['rng']==base['point']['rng'] and q['xyz'][:t+1]==base['xyz'][:t+1]
                assert q['prefix_hashes']==base['prefix_hashes'] and q['slots']==sample_before(t)
                assert q['observed_hashes']==([] if a=='original' else base['prefix_hashes'] if a=='prefix' else [q['point']['rgb']]*8)
                row[k]=q['success']
                row[k+'_spl']=q['spl']
                row[k+'_first']=labels(q['actions'][:1])
                row[k+'_steps']=h+len(q['actions'])
                row['cap']|=int(row[k+'_steps']==500)
                assert (not q['success']) or q['actions'][-1]==0
                ok=len(q['actions'])<=row['common']
                row['c_'+k]=int(q['success'] and ok)
                row['c_'+k+'_spl']=q['spl'] if ok else 0.
                outcomes.append(dict(eid=e,seed=100,scene=r['scene'],group=m['group'],state=st,arm=a,
                        reused=actual if actual!=k else '',takeovers=1,t=t,moves=h-t,total_moves=h-t,steps=row[k+'_steps'],
                        since_takeover=q['intervention_seconds'],since_handback=q['handback_seconds'],elapsed=q['elapsed'],
                        success=q['success'],spl=q['spl'],common_success=row['c_'+k],common_spl=row['c_'+k+'_spl'],
                        native=row['native'],native_spl=row['native_spl'],sol_full=None,sol_full_spl=None,
                        sol_full_moves=None,sol_full_seconds=None))
            for p in ('','c_'):
                for c in ('original','repeat'):
                    for mtr in ('','_spl'):
                        row[p+st+'_gain_'+c+mtr]=row[p+st+'_prefix'+mtr]-row[p+st+'_'+c+mtr]
        assert abs(row['off_goal']-row['heading_goal'])<.001
        assert abs(row['goal']-row['restored_goal'])<.01
        rows.append(row)
    table(HERE/'timing.csv',outcomes)
    table(HERE/'paired.csv',rows)
    return rows,Counter(m['group']+'_'+m['status'] for m in meta.values())


def aggregate(rows,p=''):
    if not rows:return dict(n=0)
    out=dict(n=len(rows),native=describe(rows,'native'),scenes=len(set(x['scene'] for x in rows)),
             capped=sum(x['cap'] for x in rows),aliases=sum(x['aliases'] for x in rows),
             drift=max(x['turn_drift_m'] for x in rows),spin=mean(x['turn_steps'] for x in rows),
             moves=mean(x['h']-x['t'] for x in rows),forward={},comparisons={})
    for st in STATES:
        for arm in ARMS:
            k=st+'_'+arm
            out[k]=describe(rows,p+k)
            out['forward'][k]=sum(x[k+'_first']=='F' for x in rows)
            if arm!='prefix':out['comparisons'][k]=compare(rows,p+k,p+st+'_prefix')
    for a,b in [('restored','off'),('heading','off'),('restored','heading')]:
        pair=a+'_minus_'+b
        for ctrl in ('original','repeat'):
            key=pair+'_vs_'+ctrl
            out[key]=cross.crossover(rows,p+a+'_gain_'+ctrl,p+b+'_gain_'+ctrl)
        out['comparisons'][pair]={c:compare(rows,p+b+'_'+c,p+a+'_'+c) for c in ARMS}
    out['holm']={metric:holm({s:out[s+'_minus_off_vs_original'][metric] for s in ('restored','heading')})
                 for metric in ('p_scene','p_episode')}
    return out


def main():
    rows,counts=collect()
    moving=[x for x in rows if x['goal']>=3.]
    groups=dict(all=rows,moving=moving,strict=[x for x in moving if x['off_goal']>=3.],
                turned=[x for x in moving if x['turn_steps']],uncapped=[x for x in moving if not x['cap']],
                transfer=[x for x in moving if x['group']=='transfer'],holdout=[x for x in moving if x['group']=='holdout'])
    out={k:aggregate(v) for k,v in groups.items()}
    out.update(eligibility=counts,common=aggregate(moving,'c_'))
    dump(HERE/'summary.json',out)
    print(counts)
    for k in ('moving','common','all'):
        d=out[k]
        print(k,compact(d['native']))
        for st in STATES:print(st,*(a+' '+compact(d[st+'_'+a]) for a in ARMS))
        print(d['holm'])
    for st in ('restored','heading'):print(out['moving'][st+'_minus_off_vs_original'])


if __name__=='__main__':
    verify() if '--verify' in sys.argv else main()
