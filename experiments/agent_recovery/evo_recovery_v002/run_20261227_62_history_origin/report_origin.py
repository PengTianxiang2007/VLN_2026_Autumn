"""Audit all visual controls only after 318 new continuations have finished."""
import csv
import gzip
import math
import sys
import json
from importlib.util import spec_from_file_location,module_from_spec
from origin import (ROOT,HERE,OUT,BASE,DATA,ADDED,EXISTING,OLD,SEAL,read,tasks,
                    assignment,design,digest,old_file,assert_old)
from paired import compare,describe,table,dump,compact
from geometry import Walker
sys.path.insert(0,str(BASE/'run_20261227_49_stopping'))
from stopping import measure,letters
spec=spec_from_file_location('diff_origin',BASE/'run_20261226_04_crossed/report.py')
stats=module_from_spec(spec)
spec.loader.exec_module(stats)
ALL='CHSFXR'
TESTS=('HF','HS','SX','XR')

def summarize(rows):
    tests={a+b:compare(rows,b,a,ci=True) for a,b in TESTS}
    for which in ('p_scene','p_episode'):
        floor=0.
        for i,(p,key) in enumerate(sorted((r[which],key) for key,r in tests.items())):
            floor=max(floor,min(1.,(len(tests)-i)*p))
            tests[key][which+'_holm']=floor
    for v in rows:
        for suffix in ('','_spl'):
            for a,b in ('HF','SX'):
                v[a+b+suffix]=v[a+suffix]-v[b+suffix]
    act={k:{m:sum(v[k+'_'+m] for v in rows) for m in ['immediate_translation','ok1','ok16','exit_after_entry','capped']} for k in ALL}
    return dict(n=len(rows),scores={a:describe(rows,a) for a in ('native',*ALL)},contrasts=tests,
                interaction=stats.crossover(rows,'HF','SX'),behaviour=act)

def main():
    data=tasks()
    assert all((OUT/'episodes'/('episode-'+m['eid'])/'scored.json').is_file() for m in data)
    assert read(SEAL)['protocol']==design() and read(SEAL)['assignment']==assignment(data)
    assert read(OUT/'launch.json')['protocol']['seal']==digest(SEAL)
    with gzip.open(DATA,'rt') as f:
        db={str(v['episode_id']):v for v in json.load(f)['episodes']}
    with (OLD/'paired.csv').open() as f:prior={r['eid']:r for r in csv.DictReader(f)}
    old49=BASE/'run_20261227_49_stopping/followup_paired.csv'
    with old49.open() as f:details={q['eid']:q for q in csv.DictReader(f)}
    roster={v['eid']:v for v in data}
    scores=[]
    arms=[]
    w=Walker(ROOT)
    for key in read(SEAL)['assignment']:
        e,d=key['eid'],key['donor']
        r=roster[e]
        root=OUT/'episodes'/('episode-'+e)
        s=read(root/'scored.json')
        assert (s['eid'],s['donor'],s['seed'],s['seal'])==(e,d,100,digest(SEAL))
        q0=prior[e]
        h,t=r['h'],r['t']
        base=dict(key,seed=100,h=h,near=int(r['goal_dist']<3),goal=r['goal_dist'],takeovers=1,moves=h-t,
            total_moves=h-t,native=int(q0['native']),native_spl=float(q0['native_spl']),
            sol_full=None,sol_full_spl=None,sol_full_moves=None,sol_full_seconds=None)
        assert q0['scene']==r['scene'] and float(q0['goal'])==r['goal_dist']
        rec=dict(base,donor_seconds=s['donor_seconds'],run_seconds=s['elapsed'])
        old=read(old_file(e))
        other=read(old_file(d))
        for a in ALL:
            if a in EXISTING:
                q=read(old_file(e,a))
                assert q['label']==EXISTING[a] and q['scene']==base['scene']
                assert q['success']==int(q0['restored_'+EXISTING[a]])
                assert all(q[k]==old[k] for k in ('scene','episode_id','h','prelude','command','point','slots','prefix_hashes'))
                assert q['xyz'][:h+1]==old['xyz'][:h+1]
                expected=[] if a=='C' else q['prefix_hashes'] if a=='H' else [q['point']['rgb']]*8
                assert q['observed_hashes']==expected
                source=e
                address=[] if a=='C' else q['slots'] if a=='H' else [h]*8
            else:
                path=root/(a+'.json')
                assert digest(path)==s['hashes'][a]
                q=read(path)
                assert_old(q,old,r,other,roster[d],a)
                source,address=q['source'],q['addresses']
            seq=letters(q['prelude']+q['actions'])
            v=measure(w,db[e],r,seq,q)
            if a in EXISTING:
                label='cold' if a=='C' else EXISTING[a]
                assert int(details[e][label])==v['success'] and float(details[e][label+'_spl'])==v['spl']
            assert q['elapsed']>=q['intervention_seconds']>=q['handback_seconds']>0
            arm=dict(base,arm=a,experiment=37 if a in EXISTING else 62,
                donor_eid=source,slots=' '.join(map(str,q['slots'] if a!='C' else [])),
                sources=' '.join(map(str,address)),distinct=len(set(q['observed_hashes'])),
                elapsed=q['elapsed'],since_takeover=q['intervention_seconds'],after_return=q['handback_seconds'],**v)
            arms.append(arm)
            for k in ('spl','steps','elapsed','since_takeover','distinct','ok1','ok16','exit_after_entry','capped','immediate_translation'):
                rec[a+'_'+k]=arm[k]
            rec[a]=arm['success']
        scores.append(rec)
    assert len(arms)==636 and len(scores)==106 and sum(v['near'] for v in scores)==43
    report={}
    for group,rows in [('near',[r for r in scores if r['near']]),('moving',[r for r in scores if not r['near']]),('all',scores)]:
        report[group]=v=summarize(rows)
        print(group,*(k+' '+compact(info) for k,info in v['scores'].items()))
        print('delta,holm',[(k,x['win']-x['loss'],round(x['p_scene_holm'],5)) for k,x in v['contrasts'].items()])
    report['additional']=dict(arms=318,cost=sum(r['elapsed'] for r in arms if r['arm'] in ADDED),
        moves=sum(r['moves'] for r in arms if r['arm'] in ADDED),
        donor_replay=sum(v['donor_seconds'] for v in scores))
    table(HERE/'paired.csv',scores)
    table(HERE/'arms.csv',arms)
    dump(HERE/'summary.json',report)
if __name__=='__main__':main()
